"""Picture to 3D: one finished picture of a room becomes a 3D relief you can look at from nearby camera positions in the Room viewer.
A depth model (Depth Anything V2 small, about 100 MB, fetched the first time, runs on this computer through ONNX Runtime, on the graphics card when it can) estimates how far each pixel is.
Each pixel becomes a point in space seen from the camera that took the picture, neighbouring points become triangles coloured from the picture, and triangles that stretch across a big jump in depth are dropped
(so edges of furniture are not smeared into the wall). It only knows what the picture shows: small moves (turn, step forward, shift sideways, a lower or higher eye) work, a view from the other side of the room does not.
Metres are not known from one picture: you give the room's depth (distance to the far wall) and the lens, and the nearest and farthest points are spread over that."""
import math
import os

import numpy as np

URL = "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx"
FILE = "depth_anything_v2_small.onnx"
SIZE_NEED = 90_000_000
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def model_path():
    import mot_studio_render as M
    d = os.path.join(M.DATA_DIR, "models_misc")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, FILE)


def have_model():
    p = model_path()
    return os.path.isfile(p) and os.path.getsize(p) > SIZE_NEED


def fetch_model(progress=None):
    """Downloads the depth model once (to a .part file first, so a broken download is never taken for the model)."""
    import urllib.request
    p = model_path()
    if have_model():
        return p
    req = urllib.request.Request(URL, headers={"User-Agent": "MOT-Studio-Render"})
    with urllib.request.urlopen(req, timeout=60) as r, open(p + ".part", "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        got = 0
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
            got += len(b)
            if progress and total:
                progress("Fetching the depth model (one time): %d of %d MB" % (got // 1000000, total // 1000000))
    if os.path.getsize(p + ".part") < SIZE_NEED:
        os.remove(p + ".part")
        raise RuntimeError("The depth model download was cut short; try again.")
    os.replace(p + ".part", p)
    return p


def disparity(path, progress=None):
    """Relative inverse depth of the picture (bigger = nearer) as a float array the size of the picture, and the picture as RGB uint8."""
    try:
        import onnxruntime as ort
    except Exception:
        raise RuntimeError("ONNX Runtime is missing in this install, so the depth model cannot run. It is part of the next installer build; until then use a 3D model or the block-out.")
    from PIL import Image
    im = Image.open(path).convert("RGB")
    W0, H0 = im.size
    s = 518.0 / max(W0, H0)
    w, h = max(14, int(round(W0 * s / 14.0)) * 14), max(14, int(round(H0 * s / 14.0)) * 14)
    x = (np.asarray(im.resize((w, h), Image.BICUBIC), dtype=np.float32) / 255.0 - MEAN) / STD
    x = x.transpose(2, 0, 1)[None].astype(np.float32)
    if progress:
        progress("Estimating depth...")
    prov = [p for p in ("CUDAExecutionProvider", "DmlExecutionProvider") if p in ort.get_available_providers()] + ["CPUExecutionProvider"]
    sess = ort.InferenceSession(fetch_model(progress), providers=prov)
    out = sess.run(None, {sess.get_inputs()[0].name: x})[0]
    d = np.asarray(out, dtype=np.float32).reshape(out.shape[-2], out.shape[-1])
    d = np.asarray(Image.fromarray(d).resize((W0, H0), Image.BILINEAR), dtype=np.float32)
    return d, np.asarray(im, dtype=np.uint8)


BASE_URL = "https://huggingface.co/onnx-community/depth-anything-v2-base/resolve/main/onnx/model.onnx"
BASE_FILE = "depth_anything_v2_base.onnx"
BASE_NEED = 350_000_000


def base_path():
    return os.path.join(os.path.dirname(model_path()), BASE_FILE)


def have_base():
    p = base_path()
    return os.path.isfile(p) and os.path.getsize(p) > BASE_NEED


def fetch_base(progress=None):
    """The larger Depth Anything V2 (base, about 390 MB, fetched once): finer edges and steadier distances than the small one."""
    import urllib.request
    p = base_path()
    if have_base():
        return p
    req = urllib.request.Request(BASE_URL, headers={"User-Agent": "MOT-Studio-Render"})
    with urllib.request.urlopen(req, timeout=60) as r, open(p + ".part", "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        got = 0
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            f.write(b)
            got += len(b)
            if progress and total:
                progress("Fetching the finer depth model (one time): %d of %d MB" % (got // 1000000, total // 1000000))
    if os.path.getsize(p + ".part") < BASE_NEED:
        os.remove(p + ".part")
        raise RuntimeError("The depth model download was cut short; try again.")
    os.replace(p + ".part", p)
    return p


_SESS = {}


def _session(progress=None, base=True):
    """An ONNX session of the best depth model that can be had (base, else small)."""
    try:
        import onnxruntime as ort
    except Exception:
        raise RuntimeError("ONNX Runtime is missing in this install, so the depth model cannot run.")
    path = None
    if base:
        try:
            path = fetch_base(progress)
        except Exception:
            path = None
    if path is None:
        path = fetch_model(progress)
    if path not in _SESS:
        prov = [p for p in ("CUDAExecutionProvider", "DmlExecutionProvider") if p in ort.get_available_providers()] + ["CPUExecutionProvider"]
        _SESS.clear()
        _SESS[path] = ort.InferenceSession(path, providers=prov)
    return _SESS[path]


def _infer(sess, im):
    """Relative inverse depth of a PIL picture at its own size (the model sees it at 518 px on the long side)."""
    from PIL import Image
    W0, H0 = im.size
    s = 518.0 / max(W0, H0)
    w, h = max(14, int(round(W0 * s / 14.0)) * 14), max(14, int(round(H0 * s / 14.0)) * 14)
    x = (np.asarray(im.resize((w, h), Image.BICUBIC), dtype=np.float32) / 255.0 - MEAN) / STD
    x = x.transpose(2, 0, 1)[None].astype(np.float32)
    out = sess.run(None, {sess.get_inputs()[0].name: x})[0]
    d = np.asarray(out, dtype=np.float32).reshape(out.shape[-2], out.shape[-1])
    return np.asarray(Image.fromarray(d).resize((W0, H0), Image.BICUBIC), dtype=np.float32)


def _fit(src, ref):
    """Scale and shift so that src matches ref (robust least squares, two passes: outliers are thrown out)."""
    a = src.ravel()[::7].astype(np.float64)
    b = ref.ravel()[::7].astype(np.float64)
    keep = np.ones(a.shape, bool)
    sc, sh = 1.0, 0.0
    for _ in range(2):
        if keep.sum() < 50:
            break
        sc, sh = np.polyfit(a[keep], b[keep], 1)
        r = np.abs(sc * a + sh - b)
        keep = r < max(1e-6, 2.5 * float(np.median(r)))
    return float(sc), float(sh)


def refine_edges(d, rgb, r=None, eps=2e-4, mix=0.85):
    """Snaps the depth to the real outlines of the picture (a guided filter at full size): every blade of grass, leaf and branch edge in the picture becomes an edge in the depth."""
    import cv2
    H, W = d.shape
    r = int(r or max(2, round(max(W, H) / 600.0)))
    lo, hi = float(np.percentile(d, 0.5)), float(np.percentile(d, 99.5))
    t = np.clip((d - lo) / max(1e-6, hi - lo), 0.0, 1.0).astype(np.float32)
    guide = (cv2.cvtColor(np.ascontiguousarray(rgb), cv2.COLOR_RGB2GRAY).astype(np.float32)) / 255.0

    def m(a):
        return cv2.boxFilter(a, -1, (2 * r + 1, 2 * r + 1), borderType=cv2.BORDER_REPLICATE)
    mi, mp = m(guide), m(t)
    cov = m(guide * t) - mi * mp
    var = m(guide * guide) - mi * mi
    a = cov / (var + eps)
    b = mp - a * mi
    q = np.clip(m(a) * guide + m(b), 0.0, 1.0)
    out = mix * q + (1.0 - mix) * t
    return (lo + out * (hi - lo)).astype(np.float32)


def disparity_fine(path, progress=None, n=3):
    """Relative inverse depth with much finer detail than one pass: the picture is also read in n x n overlapping tiles (each at the model's full resolution, so n=3 sees it at 2x and n=5 at 3x),
    every tile is fitted to the whole-picture pass so the distances agree, the overlaps are blended, and the result is snapped to the picture's own edges. Returns (disparity, rgb uint8)."""
    from PIL import Image
    im = Image.open(path).convert("RGB")
    W, H = im.size
    if progress:
        progress("Estimating depth (whole picture)...")
    sess = _session(progress, base=True)
    g = _infer(sess, im)
    if n > 1:
        f = 2.0 / (n + 1)
        tw, th = max(64, int(W * f)), max(64, int(H * f))
        xs = np.linspace(0, W - tw, n).astype(int)
        ys = np.linspace(0, H - th, n).astype(int)
        wy, wx = np.hanning(th + 2)[1:-1], np.hanning(tw + 2)[1:-1]
        win = np.maximum(np.outer(wy, wx), 0.02).astype(np.float32)
        acc = np.zeros((H, W), np.float32)
        ws = np.zeros((H, W), np.float32)
        k = 0
        for y in ys:
            for x in xs:
                k += 1
                if progress:
                    progress("Estimating depth detail: tile %d of %d..." % (k, n * n))
                d = _infer(sess, im.crop((int(x), int(y), int(x) + tw, int(y) + th)))
                sc, sh = _fit(d, g[y:y + th, x:x + tw])
                acc[y:y + th, x:x + tw] += win * (sc * d + sh)
                ws[y:y + th, x:x + tw] += win
        g = acc / np.maximum(ws, 1e-6)
    rgb = np.asarray(im, dtype=np.uint8)
    if progress:
        progress("Snapping the depth to the edges of the picture...")
    return refine_edges(g, rgb), rgb


def to_depth(disp, near, far):
    """Metres from the relative depth: the 2nd to 98th percentile of the nearness is spread over 1/far .. 1/near (so a straight wall stays straight and far things bunch up as they do in a photo)."""
    lo, hi = np.percentile(disp, 2), np.percentile(disp, 98)
    t = np.clip((disp - lo) / max(1e-6, hi - lo), 0.0, 1.0)
    inv = (1.0 / far) + t * ((1.0 / near) - (1.0 / far))
    return 1.0 / inv


def build(depth, rgb, mm=24.0, eye_h=1.4, cells=256, tear=1.12):
    """(soup, eye): the relief as triangles in the viewer's world (camera at x 0, y 0, height eye_h, looking north, x east, z up). `cells` = points across the picture."""
    H, W = depth.shape
    gw = int(min(cells, W))
    gh = max(2, int(round(gw * H / float(W))))
    ys = np.linspace(0, H - 1, gh).astype(int)
    xs = np.linspace(0, W - 1, gw).astype(int)
    z = depth[np.ix_(ys, xs)].astype(np.float64)
    col = rgb[np.ix_(ys, xs)]
    f = (W / 2.0) / (18.0 / max(8.0, mm))                                  # pixels: half the width over tan(half the horizontal field of view) = 18 / mm
    px = (xs[None, :] + 0.5 - W / 2.0) * np.ones((gh, 1))
    py = (H / 2.0 - ys[:, None] - 0.5) * np.ones((1, gw))
    X, Y, Zc = px / f * z, py / f * z, z                                   # camera space: x right, y up, z forward
    V = np.stack([X, Zc, Y + eye_h], axis=-1).reshape(-1, 3)               # world: x east, y north (forward), z up
    idx = np.arange(gh * gw).reshape(gh, gw)
    a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel()
    F = np.concatenate([np.stack([a, c, b], axis=1), np.stack([b, c, d], axis=1)])
    zf = z.reshape(-1)
    zt = zf[F]
    keep = (zt.max(axis=1) / np.maximum(zt.min(axis=1), 1e-6)) < tear
    F = F[keep].astype(np.int32)
    C = col.reshape(-1, 3)[F[:, 0]]
    return (V.astype(np.float32), F, np.ascontiguousarray(C, dtype=np.uint8)), (0.0, 0.0, eye_h, 0.0, mm)


def make(path, mm=24.0, far=5.0, near=1.2, eye_h=1.4, cells=256, progress=None):
    """(soup, eye, info) for a picture."""
    disp, rgb = disparity(path, progress)
    if progress:
        progress("Building the 3D relief...")
    depth = to_depth(disp, near, far)
    soup, eye = build(depth, rgb, mm, eye_h, cells)
    return soup, eye, "3D relief from one picture: %d triangles, depth %.1f to %.1f m" % (len(soup[1]), near, far)
