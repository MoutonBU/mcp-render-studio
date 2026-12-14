"""MOT Face Fix nodes: crop a tracked face out of a video, hand the crop to the model, and paste the redrawn face back with a soft edge.
Our own versions of the crop / paste-back / mask-to-latent steps, so the face fix does not depend on other people's node packs.
All plain torch; nothing here loads a model."""
import torch
import torch.nn.functional as F


def _to_batch_mask(masks):
    m = masks
    if m.dim() == 2:
        m = m.unsqueeze(0)
    if m.dim() == 4:
        m = m[..., 0] if m.shape[-1] in (1, 3) else m[:, 0]
    return m.float()


def _box_per_frame(masks, pad):
    """(T, 4) boxes x0, y0, x1, y1 in pixels around the mask of every frame; frames with no mask get the nearest frame's box."""
    T, H, W = masks.shape
    boxes = [None] * T
    for t in range(T):
        ys, xs = torch.where(masks[t] > 0.5)
        if ys.numel() > 16:
            boxes[t] = [float(xs.min()), float(ys.min()), float(xs.max()) + 1.0, float(ys.max()) + 1.0]
    known = [i for i, b in enumerate(boxes) if b is not None]
    if not known:
        return None
    for t in range(T):
        if boxes[t] is None:
            n = min(known, key=lambda k: abs(k - t))
            boxes[t] = list(boxes[n])
    b = torch.tensor(boxes, dtype=torch.float32)
    return b


def _smooth(vals, radius):
    """Moving average of a 1-D tensor over +-radius frames (edges repeat)."""
    if radius <= 0 or vals.numel() < 2:
        return vals
    k = 2 * radius + 1
    x = F.pad(vals.view(1, 1, -1), (radius, radius), mode="replicate")
    return F.avg_pool1d(x, k, stride=1).view(-1)


class MOTFaceCrop:
    """Follows the face mask through the clip and cuts a steady window around it (same size for every frame, a multiple of 32), zoomed by 'zoom'."""
    @classmethod
    def INPUT_TYPES(s):
        return {"required": {
            "images": ("IMAGE",),
            "masks": ("MASK",),
            "zoom": ("FLOAT", {"default": 1.6, "min": 1.0, "max": 4.0, "step": 0.05, "tooltip": "How much of the surroundings is kept around the face (1 = tight)."}),
            "smooth_frames": ("INT", {"default": 8, "min": 0, "max": 60, "tooltip": "The window is averaged over this many frames each side, so it does not jitter."}),
            "multiple": ("INT", {"default": 32, "min": 8, "max": 64, "step": 8}),
            "size": ("INT", {"default": 640, "min": 128, "max": 2048, "step": 32, "tooltip": "Edge of the square crop the model redraws (the window is scaled to this; a small face is enlarged)."}),
        }}

    RETURN_TYPES = ("IMAGE", "MASK", "MOT_FACE_BOXES", "STRING")
    RETURN_NAMES = ("cropped_images", "cropped_masks", "boxes", "info")
    FUNCTION = "run"
    CATEGORY = "MOT Studio/Face"

    def run(self, images, masks, zoom, smooth_frames, multiple, size):
        T, H, W, _ = images.shape
        m = _to_batch_mask(masks)
        if m.shape[0] != T:                                           # a track shorter or longer than the clip: repeat the last frame
            idx = torch.clamp(torch.arange(T), max=m.shape[0] - 1)
            m = m[idx]
        if m.shape[-2:] != (H, W):
            m = F.interpolate(m.unsqueeze(1), size=(H, W), mode="bilinear", align_corners=False)[:, 0]
        b = _box_per_frame(m, 0)
        if b is None:
            raise RuntimeError("MOT Face Crop: the tracker found no face in this clip. Try a clearer face or a lower detection threshold.")
        cx = _smooth((b[:, 0] + b[:, 2]) / 2.0, smooth_frames)
        cy = _smooth((b[:, 1] + b[:, 3]) / 2.0, smooth_frames)
        side = _smooth(torch.maximum(b[:, 2] - b[:, 0], b[:, 3] - b[:, 1]), smooth_frames)
        side = float(side.max()) * float(zoom)                        # one window size for the whole clip
        side = max(64.0, min(side, float(min(H, W))))
        out = max(multiple, int(round(float(size) / multiple)) * multiple)
        boxes = []
        crops, mcrops = [], []
        half = side / 2.0
        for t in range(T):
            x0 = min(max(float(cx[t]) - half, 0.0), W - side)
            y0 = min(max(float(cy[t]) - half, 0.0), H - side)
            x0i, y0i, si = int(round(x0)), int(round(y0)), int(round(side))
            si = min(si, W - x0i, H - y0i)
            boxes.append([x0i, y0i, si, si])
            im = images[t:t + 1, y0i:y0i + si, x0i:x0i + si, :].permute(0, 3, 1, 2)
            crops.append(F.interpolate(im, size=(out, out), mode="bicubic", align_corners=False).clamp(0, 1).permute(0, 2, 3, 1))
            mk = m[t:t + 1, y0i:y0i + si, x0i:x0i + si].unsqueeze(1)
            mcrops.append(F.interpolate(mk, size=(out, out), mode="bilinear", align_corners=False)[:, 0])
        info = "face window %dx%d px in the source -> %dx%d, %d frames" % (int(side), int(side), out, out, T)
        return (torch.cat(crops, 0), torch.cat(mcrops, 0), {"boxes": boxes, "size": (H, W)}, info)


class MOTFaceUncrop:
    """Puts the redrawn face crops back into the original frames. The edge is feathered; 'color_match' takes the crop to the tone of the frame under it."""
    @classmethod
    def INPUT_TYPES(s):
        return {"required": {
            "cropped_images": ("IMAGE",),
            "original_images": ("IMAGE",),
            "boxes": ("MOT_FACE_BOXES",),
            "feather": ("INT", {"default": 40, "min": 0, "max": 400, "tooltip": "Soft edge, in pixels of the crop."}),
            "color_match": ("FLOAT", {"default": 0.6, "min": 0.0, "max": 1.0, "step": 0.05, "tooltip": "How much the redrawn face is moved to the colour and brightness of the original around it."}),
        }, "optional": {
            "cropped_masks": ("MASK",),
        }}

    RETURN_TYPES = ("IMAGE",)
    RETURN_NAMES = ("images",)
    FUNCTION = "run"
    CATEGORY = "MOT Studio/Face"

    def run(self, cropped_images, original_images, boxes, feather, color_match, cropped_masks=None):
        T = original_images.shape[0]
        n = cropped_images.shape[0]
        out = original_images.clone()
        bx = boxes["boxes"]
        h = cropped_images.shape[1]
        w = cropped_images.shape[2]
        yy = torch.linspace(0, 1, h).view(h, 1)
        xx = torch.linspace(0, 1, w).view(1, w)
        f = max(0.0, float(feather)) / float(max(h, w))
        if f > 0:
            edge = torch.minimum(torch.minimum(xx, 1 - xx), torch.minimum(yy, 1 - yy))
            soft = (edge / f).clamp(0, 1)
            soft = soft * soft * (3 - 2 * soft)                       # smoothstep
        else:
            soft = torch.ones(h, w)
        for t in range(T):
            x0, y0, sw, sh = bx[min(t, len(bx) - 1)]
            crop = cropped_images[min(t, n - 1)]
            a = soft
            if cropped_masks is not None:
                mk = cropped_masks[min(t, cropped_masks.shape[0] - 1)]
                if mk.shape != (h, w):
                    mk = F.interpolate(mk.view(1, 1, *mk.shape), size=(h, w), mode="bilinear", align_corners=False)[0, 0]
                a = a * (0.35 + 0.65 * mk.clamp(0, 1))                  # the face area pasted firmly, the surroundings softly
            cr = F.interpolate(crop.permute(2, 0, 1).unsqueeze(0), size=(sh, sw), mode="bicubic", align_corners=False)[0].permute(1, 2, 0).clamp(0, 1)
            al = F.interpolate(a.view(1, 1, h, w), size=(sh, sw), mode="bilinear", align_corners=False)[0, 0].unsqueeze(-1)
            under = out[t, y0:y0 + sh, x0:x0 + sw, :]
            if color_match > 0:
                ring = (al < 0.5).float()                               # the frame's own colour is read in the soft ring only
                cnt = ring.sum().clamp(min=1.0)
                mu_o = (under * ring).sum((0, 1)) / cnt
                mu_c = (cr * ring).sum((0, 1)) / cnt
                cr = (cr + float(color_match) * (mu_o - mu_c)).clamp(0, 1)
            out[t, y0:y0 + sh, x0:x0 + sw, :] = under * (1 - al) + cr * al
        return (out,)


class MOTMaskToVideoLatent:
    """Turns a face mask video into a mask the size of the video latent (spatial /32, time /8 for H3), widened a little so the redrawn area blends in."""
    @classmethod
    def INPUT_TYPES(s):
        return {"required": {
            "masks": ("MASK",),
            "spatial": ("INT", {"default": 32, "min": 8, "max": 64, "step": 8}),
            "temporal": ("INT", {"default": 8, "min": 1, "max": 16}),
            "grow_cells": ("INT", {"default": 1, "min": 0, "max": 8}),
        }}

    RETURN_TYPES = ("MASK",)
    RETURN_NAMES = ("mask",)
    FUNCTION = "run"
    CATEGORY = "MOT Studio/Face"

    def run(self, masks, spatial, temporal, grow_cells):
        m = _to_batch_mask(masks)                                     # (T, H, W)
        T, H, W = m.shape
        h, w = max(1, H // spatial), max(1, W // spatial)
        x = F.adaptive_max_pool2d(m.unsqueeze(1), (h, w))              # (T,1,h,w)
        tl = 1 + (T - 1 + temporal - 1) // temporal                     # first frame alone, then groups of 'temporal'
        v = x[:, 0].unsqueeze(0).unsqueeze(0)                           # (1,1,T,h,w)
        first = v[:, :, :1]
        rest = v[:, :, 1:]
        if rest.shape[2] > 0:
            pad = (-rest.shape[2]) % temporal
            if pad:
                rest = torch.cat([rest, rest[:, :, -1:].expand(-1, -1, pad, -1, -1)], 2)
            rest = rest.view(1, 1, -1, temporal, h, w).amax(3)
        lat = torch.cat([first, rest], 2) if rest.shape[2] > 0 else first
        lat = lat[:, :, :tl]
        if grow_cells > 0:
            k = 2 * grow_cells + 1
            lat = F.max_pool3d(lat, (1, k, k), stride=1, padding=(0, grow_cells, grow_cells))
        return (lat[0, 0].clamp(0, 1),)


NODE_CLASS_MAPPINGS = {"MOTFaceCrop": MOTFaceCrop, "MOTFaceUncrop": MOTFaceUncrop, "MOTMaskToVideoLatent": MOTMaskToVideoLatent}
NODE_DISPLAY_NAME_MAPPINGS = {"MOTFaceCrop": "MOT Face Crop", "MOTFaceUncrop": "MOT Face Paste Back", "MOTMaskToVideoLatent": "MOT Mask to Video Latent"}
