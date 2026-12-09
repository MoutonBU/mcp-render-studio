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
