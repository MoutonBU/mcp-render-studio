"""A lens blur made like a real lens: every pixel is spread into the SHAPE OF THE APERTURE (a polygon with the chosen number of blades), bright points become bright blade-shaped discs, and what is
nearer than the focus plane covers what is behind it, never the other way round. The depth map says how far each pixel is from the focus plane (the circle of confusion).
Works on float images, uses only numpy and OpenCV (both already in the app)."""
import math

import cv2
import numpy as np


def kernel(radius, blades=0, roundness=0.0, rot=0.0, edge=0.0, aniso=0.0, shape=None, cat_ang=None, cat_off=0.5):
    """The aperture as a blur kernel (sums to 1). blades < 3: a perfect circle. roundness 0..1: 0 = straight blade edges, 1 = circle. edge 0..1: brighter rim (like a lens with spherical aberration)."""
    r = max(0.0, float(radius))
    if shape is not None and r >= 0.6:                        # a picture of the opening (cat-eye, heart, cinema iris...): white = light passes
        n0 = int(math.ceil(r)) * 2 + 1
        k = cv2.resize(shape.astype(np.float32), (n0, n0), interpolation=cv2.INTER_AREA)
        s0 = float(k.sum())
        return (k / s0).astype(np.float32) if s0 > 0 else np.ones((1, 1), np.float32)
    if r < 0.6:
        k = np.zeros((1, 1), np.float32)
        k[0, 0] = 1.0
        return k
    ss = 4                                                    # drawn at 4x and shrunk, so the edges are smooth
    n = int(math.ceil(r)) + 2
    ax = (np.arange(-n * ss, n * ss + 1, dtype=np.float32) + 0.0) / ss
    xx, yy = np.meshgrid(ax, ax)
    if aniso:                                                 # anamorphic: the opening is stretched sideways (+) or up and down (-), area kept
        sx = math.exp(float(aniso) * 0.7)
        xx, yy = xx / sx, yy * sx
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
    if cat_ang is not None:                                   # cat's eye: the lens barrel cuts the opening from the two sides that face along the line to the frame centre -> a lemon whose long axis runs across that line
        ox, oy = math.cos(cat_ang) * cat_off * r, math.sin(cat_ang) * cat_off * r
        R2 = (r * 1.02) ** 2
        inside = inside * (((xx - ox) ** 2 + (yy - oy) ** 2 <= R2) & ((xx + ox) ** 2 + (yy + oy) ** 2 <= R2)).astype(np.float32)
    if edge > 0:
        inside = inside * (1.0 + edge * 2.0 * np.clip(rr / np.maximum(lim, 1e-3), 0, 1) ** 4)          # centre bias +: brighter rim (ring)
    elif edge < 0:
        inside = inside * (1.0 + (-edge) * 3.0 * (1.0 - np.clip(rr / np.maximum(lim, 1e-3), 0, 1)) ** 2)   # centre bias -: brighter middle
    k = cv2.resize(inside, (2 * n + 1, 2 * n + 1), interpolation=cv2.INTER_AREA)
    s = float(k.sum())
    return (k / s).astype(np.float32) if s > 0 else np.ones((1, 1), np.float32)


def _conv(a, k):
    if k.shape[0] == 1:
        return a
    import gpu
    return gpu.filter2d(a, k)


def lens_blur(rgb, coc, near, blades=7, roundness=0.25, rot=0.0, highlight=1.5, thr=0.82, edge=0.15, max_layers=14, aniso=0.0, shape=None, cat=0.0):
    """rgb: HxWx3 float32 0..255. coc: HxW blur radius in pixels (>= 0). near: HxW bool, True where the surface is NEARER than the focus plane.
    Returns the blurred picture, float32 0..255."""
    H, W = coc.shape
    lin = np.power(np.clip(rgb, 0, 255) / 255.0, 2.2).astype(np.float32)
    lum = lin[:, :, 0] * 0.2126 + lin[:, :, 1] * 0.7152 + lin[:, :, 2] * 0.0722
    # bright points inside the blurred part get brighter, so they come out as real discs instead of grey smudges
    ramp = np.clip((lum - thr ** 2.2) / max(1e-3, 1.0 - thr ** 2.2), 0, 1)
    ramp = ramp * ramp * (3 - 2 * ramp)
    surround = cv2.GaussianBlur(lum, (0, 0), max(2.0, 0.012 * W))
    spot = np.clip((lum - surround * 1.35 - 0.05) / 0.25, 0, 1)                      # only a small point much brighter than what is round it counts: a lit wall or a white duvet is not a highlight
    ramp = ramp * spot
    blurred = np.clip((coc - 0.6) / 2.4, 0, 1)
    gain = 1.0 + float(highlight) * 1.6 * ramp * blurred
    lin = lin * gain[:, :, None]

    top = float(coc.max())
    if top < 0.6:
        return np.clip(rgb, 0, 255)
    # GATHER blur: the whole picture is blurred at a ladder of circle sizes, every pixel then blends between the two sizes that bracket its own circle (smooth, no seams, no bands).
    # A neighbour only lends its colour if it is itself blurred about as much as the pixel being worked out, so a sharp object does not smear into the soft area round it.
    nb = int(max(2, min(max_layers, round(top / 1.5))))
    radii = np.array([0.0] + [top * (i / float(nb)) for i in range(1, nb + 1)], np.float32)
    pos = np.interp(coc, radii, np.arange(len(radii), dtype=np.float32)).astype(np.float32)
    lo = np.floor(pos).astype(np.int32)
    fr = (pos - lo).astype(np.float32)
    out = np.zeros_like(lin)
    cache = {}

    cat = float(cat or 0.0)
    if cat > 0:                                               # per pixel: how much the barrel clips (grows towards the corners) and which way the clip points
        yy_, xx_ = np.mgrid[0:H, 0:W].astype(np.float32)
        dx_, dy_ = xx_ - W / 2.0, yy_ - H / 2.0
        rho = np.sqrt(dx_ * dx_ + dy_ * dy_) / max(1.0, math.hypot(W, H) / 2.0)
        tcat = np.clip(cat * 1.7 * rho - 0.1, 0, 1).astype(np.float32)
        ph = np.mod(np.arctan2(dy_, dx_), math.pi) / (math.pi / 4.0)            # lemon looks the same turned 180 degrees: 4 orientations are enough
        j0 = np.floor(ph).astype(np.int32) % 4
        wf = (ph - np.floor(ph)).astype(np.float32)
        wts = [np.where(j0 == j, 1 - wf, 0) + np.where((j0 + 1) % 4 == j, wf, 0) for j in range(4)]

    def gather(rad, **kw):
        k = kernel(rad, blades, roundness, rot, edge, aniso, shape, **kw)
        s_q = np.clip(coc / max(rad, 1e-3), 0.0, 1.0) ** 1.5 + 1e-3
        num = _conv(lin * s_q[:, :, None], k)
        den = _conv(s_q, k)
        return num / np.maximum(den, 1e-4)[:, :, None]

    def blurred(i):
        if i in cache:
            return cache[i]
        if i == 0:
            r = lin
        else:
            rad = float(radii[i])
            r = gather(rad)
            if cat > 0 and rad >= 2.5:
                cut = sum(gather(rad, cat_ang=math.pi * j / 4.0) * wts[j][:, :, None] for j in range(4))     # the two clipping circles sit along the line to the frame centre
                r = r * (1 - tcat)[:, :, None] + cut * tcat[:, :, None]
        cache[i] = r
        return r

    for i in range(len(radii) - 1):
        m = (lo == i)
        m2 = (lo >= len(radii) - 1) if i == len(radii) - 2 else None
        w0 = np.where(m, 1.0 - fr, 0.0)
        w1 = np.where(m, fr, 0.0)
        if m2 is not None:
            w1 = w1 + m2.astype(np.float32)
        if float(w0.max()) > 0:
            out += blurred(i) * w0[:, :, None]
        if float(w1.max()) > 0:
            out += blurred(i + 1) * w1[:, :, None]
        if i > 0:
            cache.pop(i - 1, None)
    k = 0.85                                                  # soft shoulder: boosted highlights roll off instead of clipping flat white
    hi = np.maximum(out - k, 0.0)
    out = np.where(out > k, k + (1.0 - k) * (1.0 - np.exp(-hi / (1.0 - k))), out)
    res = np.power(np.clip(out, 0, 1), 1 / 2.2) * 255.0
    return res.astype(np.float32)
