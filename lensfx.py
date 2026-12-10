"""Lens effects after the picture is made, in the way of V-Ray's LensFX: BLOOM (a soft glow round bright light), GLARE (rays from the aperture blades round bright light, with lens scratches and dust
that break the rays up) and FLARE (ghost images of the bright lights across the frame). Everything works on the light only: the picture underneath is never moved or redrawn.
numpy + OpenCV only."""
import math

import cv2
import gpu
import numpy as np

GLARE_GAIN = 12.0
DEFAULTS = dict(on=False, depth=1, weight=0.4, intensity=1.0, threshold=0.8, size=12.0, bloom=0.5, sides=6, rot=0.0, streak=0.3,
                sat=0.0, warm=True, flare=0.0, seed=1, disp=0.25,
                grate=False, g_dens=0.5, g_len=0.5, g_zoom=0.5, g_slope=0.0, g_str=0.6,
                occl=False, o_pct=0.3, o_sym=True, o_rot=0.0, o_arc=0.0,
                scratch=0.0, s_pat="random", s_streaks=3, s_dens=0.5, s_len=0.5, s_slope=0.3, s_wid=0.3, s_zoom=0.5, s_rot=0.0, s_sym=True,
                dust=0.0, d_pat="random", d_dens=0.5, d_rad=0.5, d_jit=0.5, d_zoom=0.5, d_rot=0.0,
                obst="", ob_zoom=1.0, ob_rot=0.0, ob_str=1.0, filt="")


def merged(p):
    d = dict(DEFAULTS)
    d.update(p or {})
    return d


def _lin(rgb):
    return np.power(np.clip(rgb, 0, 255) / 255.0, 2.2).astype(np.float32)


AP = 256            # the aperture is drawn at 256 px; its diffraction pattern (what a real lens does to a point of light) is the glare filter
FFT = 1024


def _rot_pts(x, y, deg):
    c, s_ = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return x * c - y * s_, x * s_ + y * c


def _lines(rng, pat, count, length, slope, wid, zoom, rot, sym, streaks):
    """Scratch pattern in the aperture plane: 0..1, 1 where a scratch is."""
    L = np.zeros((AP, AP), np.float32)
    c = AP / 2.0
    th = max(1, int(round(1 + 3.0 * wid)))
    ln = length * AP * 0.9
    if pat == "random":
        n = int(4 + count * 24)
        for _ in range(n):
            x0, y0 = rng.uniform(-0.6, 0.6, 2) * AP * 0.5 + c
            ang = math.radians(rot + 90.0 + (rng.rand() - 0.5) * slope * 180.0)
            for j in range(int(max(1, streaks))):
                off = (j - (streaks - 1) / 2.0) * (2 + wid * 3)
                dx, dy = math.cos(ang) * ln / 2, math.sin(ang) * ln / 2
                ox, oy = -math.sin(ang) * off, math.cos(ang) * off
                t = max(1, int(round(th * (1 + (rng.rand() - 0.5) * wid))))
                for sg in ((1,) if not sym else (1, -1)):
                    cv2.line(L, (int(c + sg * (x0 - c + ox) - dx), int(c + sg * (y0 - c + oy) - dy)), (int(c + sg * (x0 - c + ox) + dx), int(c + sg * (y0 - c + oy) + dy)), 1.0, t)
    else:
        sets = {"stripes": (0.0,), "square": (0.0, 90.0), "hex": (0.0, 60.0, 120.0)}.get(pat, (0.0,))
        sp = max(4.0, AP * (0.5 - 0.42 * zoom) * 0.5)
        for base in sets:
            ang = math.radians(base + rot)
            nx, ny = -math.sin(ang), math.cos(ang)
            tx, ty = math.cos(ang), math.sin(ang)
            for k in range(-int(AP / sp), int(AP / sp) + 1):
                if count < 1.0 and rng.rand() > 0.35 + count * 0.65:
                    continue
                px, py = c + nx * k * sp, c + ny * k * sp
                a_ = ang + (rng.rand() - 0.5) * slope * 0.5
                dx, dy = math.cos(a_) * ln, math.sin(a_) * ln
                cv2.line(L, (int(px - dx), int(py - dy)), (int(px + dx), int(py + dy)), 1.0, th)
    return np.clip(cv2.GaussianBlur(L, (0, 0), 0.8), 0, 1)


def _dots(rng, pat, dens, radvar, jit, zoom, rot):
    D = np.zeros((AP, AP), np.float32)
    c = AP / 2.0
    base = max(1.5, AP * (0.012 + 0.03 * zoom))
    if pat == "random":
        n = int(8 + dens * 120)
        for _ in range(n):
            x, y = rng.rand(2) * AP
            cv2.circle(D, (int(x), int(y)), int(max(1, base * (1 + (rng.rand() - 0.5) * 2 * radvar))), 1.0, -1)
    else:
        sp = base * (3.0 + (1.0 - dens) * 6.0)
        n = int(AP / sp) + 2
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                x = i * sp + (0.5 * sp if (pat == "hex" and j % 2) else 0.0)
                y = j * sp * (0.866 if pat == "hex" else 1.0)
                x += (rng.rand() - 0.5) * jit * sp
                y += (rng.rand() - 0.5) * jit * sp
                xr, yr = _rot_pts(x, y, rot)
                cv2.circle(D, (int(c + xr), int(c + yr)), int(max(1, base * (1 + (rng.rand() - 0.5) * 2 * radvar))), 1.0, -1)
    return np.clip(cv2.GaussianBlur(D, (0, 0), 0.7), 0, 1)


def _load_gray(path):
    try:
        g = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
        return None if g is None else g.astype(np.float32) / 255.0
    except Exception:
        return None


def aperture(p):
    """The lens opening as a picture (1 = open, 0 = blocked): blades, then occlusion, grating, scratches, dust and an obstacle image on top."""
    import lensblur
    k = lensblur.kernel(AP / 2 - 3, int(p["sides"]) if p["sides"] >= 3 else 0, 0.0, float(p["rot"]), 0.0)
    m = (k > 0).astype(np.float32)
    ap = np.zeros((AP, AP), np.float32)
    n = min(AP, m.shape[0])
    o = (AP - n) // 2
    ap[o:o + n, o:o + n] = m[:n, :n]
    yy, xx = np.mgrid[0:AP, 0:AP].astype(np.float32)
    x, y = (xx - AP / 2) / (AP / 2), (yy - AP / 2) / (AP / 2)
    rng = np.random.RandomState(int(p["seed"]))
    if p["occl"]:                                                                  # part of the opening is blocked: a straight edge, or an arc (like the edge of another lens)
        u, w = _rot_pts(x, y, float(p["o_rot"]))
        cut = 1.0 - float(p["o_pct"])
        curve = float(p["o_arc"]) * 0.9 * w * w
        ap = ap * ((u + curve) < cut)
        if p["o_sym"]:
            ap = ap * ((-u + curve) < cut)
    if p["grate"]:                                                                 # grating along the sides: fine lines that make a halo of rays round the lights
        u, w = _rot_pts(x, y, float(p["g_slope"]) * 90.0)
        freq = 6.0 + 60.0 * float(p["g_zoom"])
        bars = (np.sin(u * freq * math.pi) > (1.0 - 2.0 * float(p["g_dens"])))
        rr = np.sqrt(x * x + y * y)
        band = np.clip((rr - (1.0 - 0.5 * float(p["g_len"]))) / 0.15, 0, 1)
        ap = ap * (1.0 - float(p["g_str"]) * bars * band)
    if p["scratch"] > 0:
        L = _lines(rng, p["s_pat"], float(p["s_dens"]), float(p["s_len"]), float(p["s_slope"]), float(p["s_wid"]), float(p["s_zoom"]), float(p["s_rot"]), bool(p["s_sym"]), int(p["s_streaks"]))
        ap = ap * (1.0 - float(p["scratch"]) * L)
    if p["dust"] > 0:
        D = _dots(rng, p["d_pat"], float(p["d_dens"]), float(p["d_rad"]), float(p["d_jit"]), float(p["d_zoom"]), float(p["d_rot"]))
        ap = ap * (1.0 - float(p["dust"]) * D)
    if p["obst"]:
        g = _load_gray(p["obst"])
        if g is not None:
            z = max(0.2, float(p["ob_zoom"]))
            g = cv2.resize(g, (AP, AP), interpolation=cv2.INTER_AREA)
            M = cv2.getRotationMatrix2D((AP / 2, AP / 2), float(p["ob_rot"]), z)
            g = cv2.warpAffine(g, M, (AP, AP), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=1.0)
            st = float(np.clip(p["ob_str"], 0, 1))
            ap = ap * ((1.0 - st) + st * g)
    return ap


def _psf(p):
    """Diffraction pattern of the aperture: |FFT|^2. A real lens spreads every point of light into exactly this (rays, halos, the effect of scratches and dust). Returns the 1024 px pattern."""
    ap = aperture(p)
    big = np.zeros((FFT, FFT), np.float32)
    o = (FFT - AP) // 2
    big[o:o + AP, o:o + AP] = ap
    f = np.fft.fftshift(np.fft.fft2(big))
    return (np.abs(f) ** 2).astype(np.float32)


def _fit(img, K):
    """img resized to K x K (K odd) round its centre."""
    h = img.shape[0]
    cr = min(h, max(8, int(K * 1.0)))
    o = (h - cr) // 2
    a = img[o:o + cr, o:o + cr]
    return cv2.resize(a, (K, K), interpolation=cv2.INTER_AREA)


def glare_kernels(R, p):
    """The glare filter(s), one per colour when dispersion is on (red is spread a little wider than blue, as in glass). Each sums to 1."""
    R = int(max(8, min(R, 400)))
    K = 2 * R + 1
    if p["filt"]:
        g = _load_gray(p["filt"])
        if g is not None:
            k = cv2.resize(g, (K, K), interpolation=cv2.INTER_AREA)
            k = k / max(1e-6, float(k.sum()))
            return [k.astype(np.float32)]
    P = _psf(p)
    P = np.minimum(P / max(1e-9, float(P.max())), 0.015)                           # the raw pattern has a huge dynamic range: cap the bright core (that is the bloom's job) so the long rays show
    P = np.power(P / 0.015, 0.8)
    ks = []
    chans = [1.0] if p["disp"] <= 0.02 else [1.0 + 0.10 * float(p["disp"]), 1.0, 1.0 - 0.10 * float(p["disp"])]
    for sc in chans:
        # the pattern is scaled about its centre: a larger scale = the rays reach further
        Ks = int(K / sc) | 1
        k = _fit(P, Ks)
        if Ks != K:
            out = np.zeros((K, K), np.float32)
            o = abs(K - Ks) // 2
            if Ks > K:
                out = k[o:o + K, o:o + K]
            else:
                out[o:o + Ks, o:o + Ks] = k
            k = out
        if p["streak"] > 0:                                                        # streak blur: the rays spread over a small angle
            a = float(p["streak"]) * 12.0
            acc = np.zeros_like(k)
            for t in np.linspace(-a, a, 7):
                M = cv2.getRotationMatrix2D((K / 2, K / 2), t, 1.0)
                acc += cv2.warpAffine(k, M, (K, K), flags=cv2.INTER_LINEAR)
            k = acc / 7.0
        yy, xx = np.mgrid[0:K, 0:K].astype(np.float32)
        r = np.sqrt((xx - R) ** 2 + (yy - R) ** 2)
        k = k * np.clip((R - r) / (0.2 * R), 0, 1)
        ks.append((k / max(1e-9, float(k.sum()))).astype(np.float32))
    return ks


def bloom_layer(src, R):
    """Soft glow with a long tail (several gaussian sizes added up, like the glow round a light in a real lens)."""
    acc = np.zeros_like(src)
    wsum = 0.0
    for f, w in ((0.05, 1.0), (0.12, 0.55), (0.26, 0.3), (0.5, 0.16)):
        sg = max(1.0, R * f)
        acc += gpu.gauss(src, sg) * w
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
        g = gpu.filter2d(g, k, cv2.BORDER_CONSTANT)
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


def apply(rgb, p, work=960, sharp=None, coc=None, dof=None):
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
    focus_w = None
    if sharp is not None and coc is not None and p.get("depth", 1):                  # depth aware: the lights are found in the SHARP picture and spread by the same blur circle the depth map gave the lens blur
        try:
            sm = cv2.resize(sharp, (w, h), interpolation=cv2.INTER_AREA) if sharp.shape[:2] != (h, w) else sharp
            cw = cv2.resize(coc.astype(np.float32), (w, h), interpolation=cv2.INTER_AREA) * (w / float(coc.shape[1]))
            focus_w = 1.0 / (1.0 + (cw / max(1.5, 0.008 * w)) ** 2)               # 1 = in focus, 0 = far out of focus
            ls = _lin(sm)
            lm = ls[:, :, 0] * 0.2126 + ls[:, :, 1] * 0.7152 + ls[:, :, 2] * 0.0722
            sp = np.clip((lm - cv2.GaussianBlur(lm, (0, 0), max(3.0, 0.03 * math.hypot(*lm.shape))) * 1.2) / 0.25, 0, 1)
            t_ = float(p["threshold"]) ** 2.2
            gt = np.clip((lm - t_) / max(1e-3, 1.0 - t_), 0, 1)
            gt = gt * gt * (3 - 2 * gt)
            s8 = np.clip(ls * (gt * (0.1 + 0.9 * sp))[:, :, None], 0, 1) ** (1 / 2.2) * 255.0
            import lensblur
            d_ = dof or {}
            bl = lensblur.lens_blur(s8.astype(np.float32), cw, np.zeros(cw.shape, bool), blades=int(d_.get("blades", 7)), roundness=float(d_.get("round", 0.25)),
                                    rot=float(d_.get("rot", 0.0)), highlight=0.0, edge=float(d_.get("edge", 0.15)), aniso=float(d_.get("aniso", 0.0)))
            spread = _lin(bl)
            extra = spread
        except Exception:
            focus_w = None
            extra = None
    else:
        extra = None
    thr = float(p["threshold"]) ** 2.2
    lum = lin[:, :, 0] * 0.2126 + lin[:, :, 1] * 0.7152 + lin[:, :, 2] * 0.0722
    gate = np.clip((lum - thr) / max(1e-3, 1.0 - thr), 0, 1)
    gate = gate * gate * (3 - 2 * gate)
    spot = np.clip((lum - cv2.GaussianBlur(lum, (0, 0), max(3.0, 0.03 * math.hypot(*lum.shape))) * 1.2) / 0.25, 0, 1)    # lights stand out from what is round them: a big lit wall is not a light
    src = lin * (gate * (0.12 + 0.88 * spot))[:, :, None] * float(p["intensity"])        # a lit duvet or wall only glows a little; real lights glow fully
    srcg = lin * (gate * (0.15 + 0.85 * spot))[:, :, None] * float(p["intensity"])        # rays come from compact lights, not from big lit surfaces
    if extra is not None:
        src = np.maximum(src, extra * float(p["intensity"]))
        srcg = np.maximum(srcg, extra * float(p["intensity"])) * (0.25 + 0.75 * focus_w)[:, :, None]      # rays are sharpest from lights in focus; defocused lights give soft, weak rays
    R = max(6.0, float(p["size"]) / 100.0 * diag)
    mix = float(np.clip(p["bloom"], 0, 1))
    layer = np.zeros_like(lin)
    if mix > 0:
        layer += bloom_layer(src, R) * mix * 2.6
    if mix < 1:
        ks = glare_kernels(R, p)
        if len(ks) == 1:
            gl = gpu.filter2d(srcg, ks[0], cv2.BORDER_CONSTANT)
        else:
            gl = np.stack([gpu.filter2d(np.ascontiguousarray(srcg[:, :, c]), ks[c], cv2.BORDER_CONSTANT) for c in range(3)], axis=2)
        layer += gl * (1 - mix) * GLARE_GAIN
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
    blm = base[:, :, 0] * 0.2126 + base[:, :, 1] * 0.7152 + base[:, :, 2] * 0.0722
    room = 1.0 - 0.75 * np.clip((blm - 0.35) / 0.4, 0, 1)                         # surfaces that are already bright (sunlit linen) take little added glow, so they keep their texture instead of burning out
    out = base + layer * float(p["weight"]) * room[:, :, None]
    out = np.where(out < 0.8, out, 0.8 + 0.2 * np.tanh((out - 0.8) / 0.2))          # bright parts roll off softly instead of clipping flat
    return (np.power(np.clip(out, 0, 1), 1 / 2.2) * 255.0).astype(np.float32)


def apply_file(path, p, out_path=None, sharp_path=None, coc=None, dof=None):
    from PySide6.QtGui import QImage
    im = QImage(path).convertToFormat(QImage.Format.Format_RGB888)
    W, H = im.width(), im.height()
    a = np.frombuffer(im.constBits(), dtype=np.uint8).reshape(H, im.bytesPerLine())[:, :W * 3].reshape(H, W, 3).astype(np.float32)
    sh = None
    if sharp_path and coc is not None:
        si = QImage(sharp_path).convertToFormat(QImage.Format.Format_RGB888)
        if si.width() == W and si.height() == H:
            sh = np.frombuffer(si.constBits(), dtype=np.uint8).reshape(H, si.bytesPerLine())[:, :W * 3].reshape(H, W, 3).astype(np.float32)
    out = apply(a, p, sharp=sh, coc=coc, dof=dof).astype(np.uint8)
    res = QImage(np.ascontiguousarray(out).data, W, H, 3 * W, QImage.Format.Format_RGB888).copy()
    import os
    out_path = out_path or (os.path.splitext(path)[0] + "_fx.png")
    res.save(out_path, "PNG")
    return out_path
