"""SAM 3 on a still picture: type what to find ("the lawn", "trees") and get an exact outline of it back as a black and white mask.

It runs on this computer's own ComfyUI with the same SAM 3 file the video editor uses (no cloud credits). ComfyUI's SAM 3 nodes work on clips, so the picture goes in
as a clip of one frame. Used by Redo Region (name the part instead of drawing a box); other cards can call `sam_mask` too.
"""
import os
import random
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

SAM3_FILE = "sam3.1_multiplex_fp16.safetensors"


def sam_wf(name, subject, seed=0):
    """The ComfyUI workflow (API format): the picture `name` (already uploaded), the words `subject`; the answer is one black and white picture, white = found."""
    return {
        "1": {"class_type": "LoadImage", "inputs": {"image": name}},
        "2": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": SAM3_FILE}},
        "3": {"class_type": "CLIPTextEncode", "inputs": {"text": subject, "clip": ["2", 1]}},
        "4": {"class_type": "ImageScaleToTotalPixels", "inputs": {"image": ["1", 0], "upscale_method": "area", "megapixels": 1.0, "resolution_steps": 1}},
        "5": {"class_type": "SAM3_VideoTrack", "inputs": {"images": ["4", 0], "model": ["2", 0], "conditioning": ["3", 0], "detection_threshold": 0.5, "max_objects": 12, "detect_interval": 1}},
        "6": {"class_type": "SAM3_TrackToMask", "inputs": {"track_data": ["5", 0], "object_indices": ""}},
        "7": {"class_type": "MaskToImage", "inputs": {"mask": ["6", 0]}},
        "8": {"class_type": "SaveImage", "inputs": {"images": ["7", 0], "filename_prefix": "rs_sam_%d" % seed}},
    }


def sam_mask(c, path, subject, prog, folder_out):
    """Finds `subject` in the picture at `path`. Returns (path of the mask PNG, share of the picture it covers 0..1). Raises RuntimeError with a plain message."""
    import mot_studio_render as M
    import model_kits
    from comfy_client import ComfyClient, ComfyError
    subject = (subject or "").strip()
    if not subject:
        raise RuntimeError("Type what to find, for example: the lawn.")
    url, folder = M.comfy_target()
    prog("Starting the engine...")
    msg = M.ensure_comfy(url, folder)
    if msg:
        raise RuntimeError(msg)
    cl = ComfyClient(url)
    seed = random.randint(0, 2 ** 31 - 1)
    name = cl.upload("rs_sam_%d.png" % int(time.time()), open(path, "rb").read() if path.lower().endswith(".png") else _as_png(path))
    wf = sam_wf(name, subject, seed)
    missing = model_kits.ensure_files(wf, prog, lambda: c._stopped)
    if missing:
        raise RuntimeError("SAM 3 is missing and I do not know where to get it: %s." % ", ".join(missing[:3]))
    pid = cl.queue(wf)

    def tick(sec):
        if c._stopped:
            cl.interrupt()
            raise ComfyError("Stopped.")
        prog("SAM 3 is finding '%s'...  %ds" % (subject[:30], sec))
    info = cl.wait(pid, tick, timeout=900)[0]
    img = QImage.fromData(cl.fetch_image(info))
    if img.isNull():
        raise RuntimeError("SAM 3 sent no picture back.")
    share = coverage(img)
    if share < 0.0005:
        raise RuntimeError("SAM 3 did not find '%s' in the picture. Try another word (for example: grass, tree, car)." % subject)
    os.makedirs(folder_out, exist_ok=True)
    out = os.path.join(folder_out, "sam_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
    img.convertToFormat(QImage.Format.Format_Grayscale8).save(out, "PNG")
    return out, share


def _as_png(path):
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    ba = QByteArray()
    b = QBuffer(ba)
    b.open(QIODevice.OpenModeFlag.WriteOnly)
    QImage(path).save(b, "PNG")
    return bytes(ba)


def coverage(img):
    """Share of the mask picture that is white (0..1), looked at on a small copy."""
    s = img.convertToFormat(QImage.Format.Format_Grayscale8).scaled(64, 64, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    n = 0
    for y in range(s.height()):
        for x in range(s.width()):
            if (s.pixel(x, y) & 0xFF) > 127:
                n += 1
    return n / float(s.width() * s.height())


def tint(base, mask, rgb, strength=0.55):
    """`base` (QImage) with the white part of `mask` tinted the colour `rgb`; no extra packages needed, only Qt drawing."""
    from PySide6.QtGui import QColor, QPainter
    out = base.convertToFormat(QImage.Format.Format_ARGB32)
    w, h = out.width(), out.height()
    m = mask.convertToFormat(QImage.Format.Format_Grayscale8).scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    layer = QImage(w, h, QImage.Format.Format_ARGB32)
    layer.fill(QColor(rgb[0], rgb[1], rgb[2]))
    layer.setAlphaChannel(m)
    p = QPainter(out)
    p.setOpacity(strength)
    p.drawImage(0, 0, layer)
    p.end()
    return out


def soft_mask(mask_img, w, h, grow=0.012):
    """The SAM mask made the size of the picture, a little bigger and with a soft edge, for pasting a redone part back: returns a grey QImage."""
    from PySide6.QtGui import QPainter
    m = mask_img.convertToFormat(QImage.Format.Format_Grayscale8).scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    k = max(2, int(min(w, h) * grow * 3))
    sw, sh = max(8, w // k), max(8, h // k)
    for _ in range(2):                                   # shrink and grow back: a cheap soft blur
        m = m.scaled(sw, sh, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).scaled(
            w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    m = m.convertToFormat(QImage.Format.Format_Grayscale8)
    p = QPainter(m)                                      # add the picture to itself: the edge is lifted, so the mask grows a little and the paste hides any seam
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Plus)
    p.drawImage(0, 0, m.copy())
    p.end()
    return m


def groups(mask, min_share=0.0015, edge=160):
    """The separate pieces of a mask (each tree, each patch of shrubs): a list of dicts with the box (x0, y0, x1, y1 as 0..1 of the picture), the centre and the share of the picture it covers, biggest first.
    Found on a small copy, so it is fast and needs no extra packages."""
    g = mask.convertToFormat(QImage.Format.Format_Grayscale8)
    sc = edge / float(max(g.width(), g.height()))
    w, h = max(8, int(g.width() * sc)), max(8, int(g.height() * sc))
    g = g.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    on = [[(g.pixel(x, y) & 0xFF) > 127 for x in range(w)] for y in range(h)]
    seen = [[False] * w for _ in range(h)]
    out = []
    for y0 in range(h):
        for x0 in range(w):
            if not on[y0][x0] or seen[y0][x0]:
                continue
            st = [(x0, y0)]
            seen[y0][x0] = True
            n = 0
            bx0, by0, bx1, by1, sx, sy = x0, y0, x0, y0, 0, 0
            while st:
                x, y = st.pop()
                n += 1
                sx += x
                sy += y
                bx0, bx1, by0, by1 = min(bx0, x), max(bx1, x), min(by0, y), max(by1, y)
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if 0 <= nx < w and 0 <= ny < h and on[ny][nx] and not seen[ny][nx]:
                        seen[ny][nx] = True
                        st.append((nx, ny))
            share = n / float(w * h)
            if share >= min_share:
                out.append(dict(box=(bx0 / float(w), by0 / float(h), (bx1 + 1) / float(w), (by1 + 1) / float(h)), cx=sx / float(n) / w, cy=sy / float(n) / h, share=share))
    out.sort(key=lambda d: -d["share"])
    return out[:14]


def plant_sheet(orig, items, limit=2048, bg=(214, 214, 210)):
    """A sheet of cut-out plants: `items` is [(label, mask QImage, box (x0, y0, x1, y1) as 0..1)]. Each plant is cut out of the original picture (its own pixels, nothing redrawn) on a plain grey, with its label under it.
    The sheet is laid out to be as sharp as possible inside `limit` pixels (pictures sent to the image model are capped at 2048 px, so it is never shrunk again), and a plant is never enlarged beyond its own pixels.
    Returns a QImage or None."""
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QColor, QFont, QPainter
    if not items:
        return None
    W, H = orig.width(), orig.height()
    n = len(items)
    pad, lab = 10, 30
    best = (0, 1)
    for cols in range(1, n + 1):
        rows = (n + cols - 1) // cols
        t = min((limit - pad * (cols + 1)) // cols, (limit - pad * (rows + 1)) // rows - lab)
        if t > best[0]:
            best = (t, cols)
    tile, cols = min(best[0], 1000), best[1]
    rows = (n + cols - 1) // cols
    sheet = QImage(cols * (tile + pad) + pad, rows * (tile + lab + pad) + pad, QImage.Format.Format_RGB32)
    sheet.fill(QColor(*bg))
    p = QPainter(sheet)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    f = QFont("Arial")
    f.setBold(True)
    f.setPixelSize(20)
    p.setFont(f)
    for i, (name, mask, box) in enumerate(items):
        x0, y0, x1, y1 = box
        r = QRect(int(x0 * W), int(y0 * H), max(2, int((x1 - x0) * W)), max(2, int((y1 - y0) * H))).intersected(QRect(0, 0, W, H))
        if r.width() < 2 or r.height() < 2:
            continue
        m = mask.convertToFormat(QImage.Format.Format_Grayscale8).scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).copy(r)
        crop = orig.convertToFormat(QImage.Format.Format_ARGB32).copy(r)
        crop.setAlphaChannel(m)
        if crop.width() > tile or crop.height() > tile:                  # only ever shrink
            crop = crop.scaled(tile, tile, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        cx, cy = pad + (i % cols) * (tile + pad), pad + (i // cols) * (tile + lab + pad)
        p.drawImage(cx + (tile - crop.width()) // 2, cy + (tile - crop.height()), crop)
        p.setPen(QColor(20, 20, 20))
        p.drawText(cx, cy + tile + 2, tile, lab, int(Qt.AlignmentFlag.AlignCenter), name)
    p.end()
    return sheet
