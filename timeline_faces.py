"""Face close-ups for Upscale clip. In a wide shot a person is small, and a whole photo of them gives the model little to copy for the face. ComfyUI's own SAM 3 (already used for
'Hold people still') finds the faces in your reference pictures, and a tight crop of each face is sent as an extra reference picture, so the faces match your photos closely."""
import io
import json
import time

MAX_CROPS = 3


def detect_workflow(image_name, text="human face"):
    sam = "sam"
    return {
        "1": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "2": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "sam3.1_multiplex_fp16.safetensors"}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": text, "clip": ["2", 1]}},
        "4": {"class_type": "ImageScaleToTotalPixels", "inputs": {"image": ["1", 0], "upscale_method": "area", "megapixels": 1.0, "resolution_steps": 1}},
        "5": {"class_type": "SAM3_VideoTrack", "inputs": {"images": ["4", 0], "model": ["2", 0], "conditioning": ["3", 0], "detection_threshold": 0.5, "max_objects": 6, "detect_interval": 1}},
        "6": {"class_type": "SAM3_TrackToMask", "inputs": {"track_data": ["5", 0], "object_indices": ""}},
        "7": {"class_type": "MaskToImage", "inputs": {"mask": ["6", 0]}},
        "8": {"class_type": "SaveImage", "inputs": {"images": ["7", 0], "filename_prefix": "RenderStudio/face_mask"}},
    }


def boxes_from_mask(mask_png, max_boxes=MAX_CROPS):
    """Bounding boxes (x0, y0, x1, y1 as fractions of the picture) of the separate white blobs in a mask picture, biggest first."""
    from PIL import Image
    im = Image.open(io.BytesIO(mask_png)).convert("L")
    w, h = im.size
    sm = im.resize((96, max(1, round(96 * h / w))), Image.BILINEAR)
    W, H = sm.size
    px = list(sm.getdata())                                   # plain Python: no numpy needed on the user's computer
    a = [[px[y * W + x] > 127 for x in range(W)] for y in range(H)]
    seen = [[False] * W for _ in range(H)]
    out = []
    for y in range(H):
        for x in range(W):
            if a[y][x] and not seen[y][x]:
                stack, pts = [(y, x)], []
                seen[y][x] = True
                while stack:
                    cy, cx = stack.pop()
                    pts.append((cy, cx))
                    for ny, nx in ((cy + 1, cx), (cy - 1, cx), (cy, cx + 1), (cy, cx - 1)):
                        if 0 <= ny < H and 0 <= nx < W and a[ny][nx] and not seen[ny][nx]:
                            seen[ny][nx] = True
                            stack.append((ny, nx))
                if len(pts) >= max(3, 0.0008 * H * W):
                    ys, xs = [p[0] for p in pts], [p[1] for p in pts]
                    out.append((len(pts), (min(xs) / W, min(ys) / H, (max(xs) + 1) / W, (max(ys) + 1) / H)))
    out.sort(key=lambda t: -t[0])
    return [b for _n, b in out[:max_boxes]]


def crop_face(png, box, grow=0.9, min_side=160):
    """A tight, square-ish crop around a face box (grown to take in hair and neck), as PNG bytes; None when it would be tiny."""
    from PIL import Image
    im = Image.open(io.BytesIO(png)).convert("RGB")
    w, h = im.size
    x0, y0, x1, y1 = box[0] * w, box[1] * h, box[2] * w, box[3] * h
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    side = max(x1 - x0, y1 - y0) * (1 + grow)
    side = min(side, w, h)
    if side < min_side:
        return None
    l = max(0, min(w - side, cx - side / 2))
    t = max(0, min(h - side, cy - side / 2))
    out = io.BytesIO()
    im.crop((int(l), int(t), int(l + side), int(t + side))).save(out, "PNG")
    return out.getvalue()


def face_crops(cl, pngs, prog=None, stopped=lambda: False, max_total=MAX_CROPS):
    """Close-up crops of the faces found in the reference pictures `pngs` (PNG bytes). Returns (crops, notes). Never raises: when SAM 3 is not there, there are simply no close-ups."""
    crops, notes = [], []
    try:
        import model_kits
        for i, png in enumerate(pngs):
            if len(crops) >= max_total or stopped():
                break
            if prog:
                prog("Looking for faces in reference picture %d..." % (i + 1))
            name = cl.upload("rs_face_%d_%d.png" % (int(time.time()), i), png)
            wf = detect_workflow(name)
            missing = model_kits.ensure_files(wf, prog or (lambda *_: None), stopped)
            if missing:
                notes.append("The face finder (SAM 3) is not installed, so no face close-ups.")
                break
            pid = cl.queue(wf)
            info = cl.wait(pid, None, timeout=300, want="image")[0]
            mask = cl.fetch_image(info)
            for b in boxes_from_mask(mask, max_total - len(crops)):
                cr = crop_face(png, b)
                if cr:
                    crops.append((i, cr))
    except Exception as ex:
        notes.append("Face close-ups skipped (%s)." % str(ex)[:80])
    return crops, notes


MATERIALS = ("roof", "stone wall", "wooden beam")


def material_crops(cl, pngs, prog=None, stopped=lambda: False, max_total=3):
    """Close-up crops of the main materials (roof, stone wall, timber) found in the reference pictures, so the refine can copy the real texture instead of inventing one.
    Returns (crops, notes) like face_crops. Never raises."""
    crops, notes = [], []
    try:
        import model_kits
        for i, png in enumerate(pngs[:2]):
            name = None
            for txt in MATERIALS:
                if len(crops) >= max_total or stopped():
                    return crops, notes
                if prog:
                    prog("Looking for %s in reference picture %d..." % (txt, i + 1))
                if name is None:
                    name = cl.upload("rs_mat_%d_%d.png" % (int(time.time()), i), png)
                wf = detect_workflow(name, txt)
                missing = model_kits.ensure_files(wf, prog or (lambda *_: None), stopped)
                if missing:
                    notes.append("SAM 3 is not installed, so no material close-ups.")
                    return crops, notes
                pid = cl.queue(wf)
                info = cl.wait(pid, None, timeout=300, want="image")[0]
                for b in boxes_from_mask(cl.fetch_image(info), 1):
                    cr = crop_face(png, b, grow=0.15, min_side=256)
                    if cr:
                        crops.append((i, cr))
    except Exception as ex:
        notes.append("Material close-ups skipped (%s)." % str(ex)[:80])
    return crops, notes
