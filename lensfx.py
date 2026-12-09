"""Lens effects after the picture is made, in the way of V-Ray's LensFX: BLOOM (a soft glow round bright light), GLARE (rays from the aperture blades round bright light, with lens scratches and dust
that break the rays up) and FLARE (ghost images of the bright lights across the frame). Everything works on the light only: the picture underneath is never moved or redrawn.
numpy + OpenCV only."""
import math

import cv2
import numpy as np

DEFAULTS = dict(on=False, weight=0.4, intensity=1.0, threshold=0.8, size=12.0, bloom=0.5, sides=6, rot=0.0, streak=0.3,
                sat=0.0, warm=True, scratch=0.0, dust=0.0, flare=0.0, seed=1)


def merged(p):
    d = dict(DEFAULTS)
    d.update(p or {})
    return d


def _lin(rgb):
    return np.power(np.clip(rgb, 0, 255) / 255.0, 2.2).astype(np.float32)


def glare_kernel(R, sides, rot, streak, scratch, dust, seed):
    """The glare filter: bright rays from the centre, one per blade edge (an odd number of blades gives twice as many rays), fading with distance."""
    R = int(max(8, min(R, 420)))
    n = 2 * R + 1
    ax = np.arange(-R, R + 1, dtype=np.float32)
    xx, yy = np.meshgrid(ax, ax)
    r = np.sqrt(xx * xx + yy * yy) + 1e-3
    th = np.arctan2(yy, xx)
    rays = sides if sides >= 3 and sides % 2 == 0 else (2 * sides if sides >= 3 else 4)
    seg = 2 * math.pi / rays
    d = np.abs(np.mod(th - math.radians(rot) + seg / 2, seg) - seg / 2)           # angle to the nearest ray
    perp = r * np.sin(np.minimum(d, math.pi / 2))
    wd = max(0.8, 0.006 * R) * (1.0 + 7.0 * streak)                                # the ray widens with distance when streak is up
    spread = wd * (1.0 + streak * r / max(R, 1) * 3.0)
    ray = np.exp(-(perp / spread) ** 2) / (1.0 + r / (0.04 * R)) ** 1.15
    rng = np.random.RandomState(int(seed))
    if scratch > 0:                                                                # scratches: some rays brighter, some missing, fine extra streaks
        m = 720
        noise = rng.rand(m).astype(np.float32)
        noise = np.convolve(np.concatenate([noise[-8:], noise, noise[:8]]), np.ones(5, np.float32) / 5.0, mode="same")[8:-8]
        noise = (noise - noise.min()) / max(1e-6, noise.max() - noise.min())
        ang = (th + math.pi) / (2 * math.pi) * (m - 1)
        mod = np.interp(ang, np.arange(m), noise).astype(np.float32)
        ray = ray * (1.0 - scratch * (1.0 - mod)) + scratch * 0.35 * mod * np.exp(-r / (0.4 * R)) * (1.0 / (1.0 + r / (0.05 * R)))
    if dust > 0:                                                                   # dust: tiny dots that break the glow up
        dots = (rng.rand(n // 6 + 1, n // 6 + 1) > 0.985).astype(np.float32)
        dots = cv2.resize(cv2.GaussianBlur(dots, (0, 0), 1.0), (n, n), interpolation=cv2.INTER_CUBIC)
        dots = np.clip(dots * 6, 0, 1)
        ray = ray * (1.0 - dust * 0.9 * dots)
    ray = ray * np.clip((R - r) / (0.25 * R), 0, 1)
    s = float(ray.sum())
    return (ray / s).astype(np.float32) if s > 0 else ray


def bloom_layer(src, R):
    """Soft glow with a long tail (several gaussian sizes added up, like the glow round a light in a real lens)."""
    acc = np.zeros_like(src)
    wsum = 0.0
    for f, w in ((0.05, 1.0), (0.12, 0.55), (0.26, 0.3), (0.5, 0.16)):
        sg = max(1.0, R * f)
        acc += cv2.GaussianBlur(src, (0, 0), sg) * w
        wsum += w
    return acc / wsum


def flare_layer(src, diag, sides, rot, amount):
    """Ghosts: copies of the bright lights, flipped through the centre of the frame and scaled, each with its own colour, softened by the aperture shape."""
    H, W = src.shape[:2]
    cx, cy = W / 2.0, H / 2.0
    out = np.zeros_like(src)
    tints = [(0.55, 0.9, 1.2), (1.2, 0.8, 0.55), (0.9, 0.6, 1.2), (0.7, 1.1, 0.7)]
    for i, s in enumerate((-0.62, -0.32, 0.42, 1.55)):
        M = np.float32([[s, 0, cx * (1 - s)], [0, s, cy * (1 - s)]])
        g = cv2.warpAffine(src, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
        rad = max(2.0, diag * (0.012 + 0.01 * i))
        k = _disc(rad, sides, rot)
        g = cv2.filter2D(g, -1, k, borderType=cv2.BORDER_CONSTANT)
        t = np.array(tints[i], np.float32)
        out += g * t[None, None, :] * (1.6 / (1.0 + i * 0.6))
    # ghosts fade towards the edge of the frame
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rr = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2)
    out *= np.clip(1.25 - rr, 0, 1)[:, :, None]
    return out * amount


def _disc(r, sides, rot):
    try:
        import lensblur
        return lensblur.kernel(r, int(sides) if sides >= 3 else 0, 0.1, rot, 0.4)
    except Exception:
        n = int(r) * 2 + 1
        k = np.zeros((n, n), np.float32)
        cv2.circle(k, (n // 2, n // 2), int(r), 1.0, -1)
        return k / k.sum()


def apply(rgb, p, work=960):
    """rgb: HxWx3 float32 0..255 -> same with the lens effects added. The effects are made at about `work` px wide and laid over the full-size picture."""
    p = merged(p)
    H, W = rgb.shape[:2]
    if not p["on"] or p["weight"] <= 0:
        return np.clip(rgb, 0, 255)
    ws = min(1.0, float(work) / W)
    small = cv2.resize(rgb, (max(8, int(W * ws)), max(8, int(H * ws))), interpolation=cv2.INTER_AREA) if ws < 1 else rgb
    h, w = small.shape[:2]
    diag = math.hypot(w, h)
    lin = _lin(small)
    thr = float(p["threshold"]) ** 2.2
    lum = lin[:, :, 0] * 0.2126 + lin[:, :, 1] * 0.7152 + lin[:, :, 2] * 0.0722
    gate = np.clip((lum - thr) / max(1e-3, 1.0 - thr), 0, 1)
    gate = gate * gate * (3 - 2 * gate)
    spot = np.clip((lum - cv2.GaussianBlur(lum, (0, 0), max(3.0, 0.03 * math.hypot(*lum.shape))) * 1.2) / 0.25, 0, 1)    # lights stand out from what is round them: a big lit wall is not a light
    src = lin * (gate * (0.7 + 0.3 * spot))[:, :, None] * float(p["intensity"])
    R = max(6.0, float(p["size"]) / 100.0 * diag)
    mix = float(np.clip(p["bloom"], 0, 1))
    layer = np.zeros_like(lin)
    if mix > 0:
        layer += bloom_layer(src, R) * mix * 2.6
    if mix < 1:
        k = glare_kernel(R, int(p["sides"]), float(p["rot"]), float(p["streak"]), float(p["scratch"]), float(p["dust"]), int(p["seed"]))
        layer += cv2.filter2D(src, -1, k, borderType=cv2.BORDER_CONSTANT) * (1 - mix) * 16.0
    if p["flare"] > 0:
        layer += flare_layer(src, diag, int(p["sides"]), float(p["rot"]), float(p["flare"]))
    if p["sat"] > 0:                                                              # tint the light cold or warm; 0 keeps the colour of the light it came from
        lum = (layer[:, :, 0] * 0.2126 + layer[:, :, 1] * 0.7152 + layer[:, :, 2] * 0.0722)[:, :, None]
        tint = np.array((1.25, 0.95, 0.7) if p["warm"] else (0.75, 0.95, 1.25), np.float32)[None, None, :]
        s = min(1.0, float(p["sat"]))
        layer = layer * (1 - s) + lum * tint * s
    if ws < 1:
        layer = cv2.resize(layer, (W, H), interpolation=cv2.INTER_CUBIC)
    base = _lin(rgb)
    out = base + layer * float(p["weight"])
    out = np.where(out < 0.8, out, 0.8 + 0.2 * np.tanh((out - 0.8) / 0.2))          # bright parts roll off softly instead of clipping flat
    return (np.power(np.clip(out, 0, 1), 1 / 2.2) * 255.0).astype(np.float32)


def apply_file(path, p, out_path=None):
    from PySide6.QtGui import QImage
    im = QImage(path).convertToFormat(QImage.Format.Format_RGB888)
    W, H = im.width(), im.height()
    a = np.frombuffer(im.constBits(), dtype=np.uint8).reshape(H, im.bytesPerLine())[:, :W * 3].reshape(H, W, 3).astype(np.float32)
    out = apply(a, p).astype(np.uint8)
    res = QImage(np.ascontiguousarray(out).data, W, H, 3 * W, QImage.Format.Format_RGB888).copy()
    import os
    out_path = out_path or (os.path.splitext(path)[0] + "_fx.png")
    res.save(out_path, "PNG")
    return out_path
