"""A lens blur made like a real lens: every pixel is spread into the SHAPE OF THE APERTURE (a polygon with the chosen number of blades), bright points become bright blade-shaped discs, and what is
nearer than the focus plane covers what is behind it, never the other way round. The depth map says how far each pixel is from the focus plane (the circle of confusion).
Works on float images, uses only numpy and OpenCV (both already in the app)."""
import math

import cv2
import numpy as np


def kernel(radius, blades=0, roundness=0.0, rot=0.0, edge=0.0):
    """The aperture as a blur kernel (sums to 1). blades < 3: a perfect circle. roundness 0..1: 0 = straight blade edges, 1 = circle. edge 0..1: brighter rim (like a lens with spherical aberration)."""
    r = max(0.0, float(radius))
    if r < 0.6:
        k = np.zeros((1, 1), np.float32)
        k[0, 0] = 1.0
        return k
    ss = 4                                                    # drawn at 4x and shrunk, so the edges are smooth
    n = int(math.ceil(r)) + 2
    ax = (np.arange(-n * ss, n * ss + 1, dtype=np.float32) + 0.0) / ss
    xx, yy = np.meshgrid(ax, ax)
    rr = np.sqrt(xx * xx + yy * yy)
    if blades >= 3:
        th = np.arctan2(yy, xx) - math.radians(rot)
        seg = 2 * math.pi / blades
        a = np.mod(th, seg) - seg / 2.0
        poly = math.cos(math.pi / blades) / np.maximum(np.cos(a), 1e-3)        # boundary distance of a regular polygon, 1 at the middle of each blade
        lim = r * (poly * (1.0 - roundness) + roundness * 1.0)
        # the polygon's corners reach r / cos(pi/n); scale so the AREA stays like a circle of radius r (same brightness of blur)
        corner = 1.0 / math.cos(math.pi / blades)
        lim = lim * (1.0 / (1.0 + (corner - 1.0) * (1.0 - roundness) * 0.5))
    else:
        lim = np.full_like(rr, r)
    inside = (rr <= lim).astype(np.float32)
    if edge > 0:
        inside = inside * (1.0 + edge * 2.0 * np.clip(rr / np.maximum(lim, 1e-3), 0, 1) ** 4)
    k = cv2.resize(inside, (2 * n + 1, 2 * n + 1), interpolation=cv2.INTER_AREA)
    s = float(k.sum())
    return (k / s).astype(np.float32) if s > 0 else np.ones((1, 1), np.float32)


def _conv(a, k):
    if k.shape[0] == 1:
        return a
    return cv2.filter2D(a, -1, k, borderType=cv2.BORDER_REFLECT)


def lens_blur(rgb, coc, near, blades=7, roundness=0.25, rot=0.0, highlight=1.5, thr=0.82, edge=0.15, max_layers=9):
    """rgb: HxWx3 float32 0..255. coc: HxW blur radius in pixels (>= 0). near: HxW bool, True where the surface is NEARER than the focus plane.
    Returns the blurred picture, float32 0..255."""
    H, W = coc.shape
    lin = np.power(np.clip(rgb, 0, 255) / 255.0, 2.2).astype(np.float32)
    lum = lin[:, :, 0] * 0.2126 + lin[:, :, 1] * 0.7152 + lin[:, :, 2] * 0.0722
    # bright points inside the blurred part get brighter, so they come out as real discs instead of grey smudges
    ramp = np.clip((lum - thr ** 2.2) / max(1e-3, 1.0 - thr ** 2.2), 0, 1)
    ramp = ramp * ramp * (3 - 2 * ramp)
    blurred = np.clip((coc - 0.6) / 2.4, 0, 1)
    gain = 1.0 + float(highlight) * 4.0 * ramp * blurred
    lin = lin * gain[:, :, None]

    top = float(coc.max())
    if top < 0.6:
        return np.clip(rgb, 0, 255)
    # the circle sizes used: spread over what the picture needs
    nb = int(max(2, min(max_layers, round(top / 1.2))))
    radii = [0.0] + [top * (i / float(nb)) ** 1.35 for i in range(1, nb + 1)]
    radii = sorted(set(max(0.0, r) for r in radii))
    radii_a = np.array(radii, np.float32)
    pos = np.interp(coc, radii_a, np.arange(len(radii_a), dtype=np.float32)).astype(np.float32)

    def layer_weight(i, side):
        w = np.clip(1.0 - np.abs(pos - i), 0, 1)
        return w * (near if side == "near" else ~near) if i > 0 else w                # the in-focus layer belongs to both sides

    # order: farthest first. Far side: biggest circle first; then the sharp layer; then the near side: smallest circle first
    far_ids = list(range(len(radii) - 1, 0, -1))
    out = None
    farw = np.zeros((H, W), np.float32)                        # share of every pixel that belongs to the far layers handled so far
    steps = [(i, "far") for i in far_ids] + [(0, "mid")] + [(i, "near") for i in range(1, len(radii))]
    for i, side in steps:
        if side == "mid":
            wgt = np.clip(1.0 - np.abs(pos - 0), 0, 1)
        else:
            wgt = layer_weight(i, side)
        if float(wgt.max()) < 0.01:
            continue
        wgt = wgt.astype(np.float32)
        k = kernel(radii[i], blades, roundness, rot, edge)
        c = _conv(lin * wgt[:, :, None], k)
        a = _conv(wgt, k)
        if side == "far":
            # what stands in front of this layer hides part of it: fill those holes with the layer's own average colour, so no dark ring appears round a sharp object in front
            farw = farw + wgt
            hole = np.clip(1.0 - farw, 0, 1).astype(np.float32)
            col = c / np.maximum(a, 1e-4)[:, :, None]
            ah = _conv(hole, k)
            c = c + col * ah[:, :, None]
            a = a + ah
        al = np.clip(a, 0, 1)
        out = c if out is None else out * (1.0 - al[:, :, None]) + c
    if out is None:
        return np.clip(rgb, 0, 255)
    res = np.power(np.clip(out, 0, 1), 1 / 2.2) * 255.0
    return res.astype(np.float32)
