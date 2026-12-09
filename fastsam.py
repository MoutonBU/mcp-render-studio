"""Instant click-to-select: MobileSAM (small ONNX models, runs on the CPU in the program itself, no engine to start).
The picture is read once when the marking window opens (about a second); after that every click or mouse-over gives the outline of the object under the pointer at once.
The two model files (about 45 MB) are downloaded the first time."""
import os
import threading

import numpy as np

BASE = "https://huggingface.co/Acly/MobileSAM/resolve/main/"
FILES = ("mobile_sam_image_encoder.onnx", "sam_mask_decoder_multi.onnx")
_LOCK = threading.Lock()
_SESS = {}
_EMB = {}


def model_dir():
    import site_guide as S
    return S.cache_dir("mobilesam")


def have_models():
    d = model_dir()
    return all(os.path.exists(os.path.join(d, f)) and os.path.getsize(os.path.join(d, f)) > 1_000_000 for f in FILES)


def ensure_models(prog=lambda t: None):
    """Downloads the model files once. Raises RuntimeError with a plain message when it cannot."""
    d = model_dir()
    os.makedirs(d, exist_ok=True)
    import urllib.request
    for f in FILES:
        p = os.path.join(d, f)
        if os.path.exists(p) and os.path.getsize(p) > 1_000_000:
            continue
        tmp = p + ".part"
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE + f, headers={"User-Agent": "MOT-Studio-Render"}), timeout=90) as r, open(tmp, "wb") as o:
                total = int(r.headers.get("Content-Length") or 0)
                got = 0
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    o.write(b)
                    got += len(b)
                    prog("Downloading the selection model (first time only)... %d%%" % (100 * got // total if total else 0))
            os.replace(tmp, p)
        except Exception as ex:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise RuntimeError("Could not download the selection model (%s). Download %s%s and the other file listed in %s into %s" % (str(ex)[:90], BASE, f, BASE, d))


def _session(name):
    import onnxruntime as ort
    if name not in _SESS:
        so = ort.SessionOptions()
        so.intra_op_num_threads = max(2, (os.cpu_count() or 4) - 1)
        _SESS[name] = ort.InferenceSession(os.path.join(model_dir(), name), so, providers=["CPUExecutionProvider"])
    return _SESS[name]


def _rgb_array(qimg):
    from PySide6.QtGui import QImage
    im = qimg.convertToFormat(QImage.Format.Format_RGB888)
    w, h = im.width(), im.height()
    return np.frombuffer(im.constBits(), dtype=np.uint8).reshape(h, im.bytesPerLine())[:, :w * 3].reshape(h, w, 3).copy()


class Prepared:
    """One picture, read by the encoder: ready for instant clicks."""

    def __init__(self, qimg):
        from PySide6.QtCore import Qt
        from PySide6.QtGui import QImage
        self.W, self.H = qimg.width(), qimg.height()
        self.scale = 1024.0 / max(self.W, self.H)
        nw, nh = max(1, int(round(self.W * self.scale))), max(1, int(round(self.H * self.scale)))
        self.nw, self.nh = nw, nh                                           # masks are made at this size (fast), and enlarged when saved
        small = qimg.scaled(nw, nh, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        arr = _rgb_array(small).astype(np.float32)
        with _LOCK:
            self.emb = _session(FILES[0]).run(None, {"input_image": arr})[0]

    def masks(self, points, labels=None):
        """points: [(x, y)] in 0..1 of the picture. Returns (list of 3 boolean masks (about 1024 px on the long side) from small part to whole object, index of the best one)."""
        pts = [(x * self.W * self.scale, y * self.H * self.scale) for x, y in points]
        lab = list(labels or [1] * len(pts))
        pts.append((0.0, 0.0))
        lab.append(-1)                                                      # the padding point SAM expects when there is no box
        pc = np.array([pts], dtype=np.float32)
        pl = np.array([lab], dtype=np.float32)
        with _LOCK:
            out = _session(FILES[1]).run(None, {"image_embeddings": self.emb, "point_coords": pc, "point_labels": pl,
                                                "mask_input": np.zeros((1, 1, 256, 256), np.float32), "has_mask_input": np.zeros(1, np.float32),
                                                "orig_im_size": np.array([self.nh, self.nw], dtype=np.float32)})
        m, iou = out[0][0], out[1][0]
        ms = [(m[i] > 0.0) for i in range(1, min(4, m.shape[0]))]          # 0 is the single-output token; 1..3 are small, medium and whole
        sc = [float(iou[i]) for i in range(1, min(4, m.shape[0]))]
        return ms, int(np.argmax(sc)) if sc else 0


def mask_to_gray(mask, size=None):
    """A grey picture of the mask; size=(W, H) enlarges it smoothly to the picture's own size."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    h, w = mask.shape
    data = (mask.astype(np.uint8) * 255).tobytes()
    im = QImage(data, w, h, w, QImage.Format.Format_Grayscale8).copy()
    if size and (size[0], size[1]) != (w, h):
        im = im.scaled(size[0], size[1], Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).convertToFormat(QImage.Format.Format_Grayscale8)
    return im
