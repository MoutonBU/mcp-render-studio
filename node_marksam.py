"""Click-to-select for the Mark the picture window: click the floor, a chair, the duvet or a lamp and SAM 3 outlines exactly that object.
SAM 3 finds things by name, so the click is turned into a name first (typed by the person, or read off the picture by the assistant), SAM 3 outlines everything of that name,
and the piece the click landed on is kept. Runs in its own thread so the window never freezes."""
import os
import time

from PySide6.QtCore import QPointF, Qt, QThread, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen

_MASKS = {}

NAME_SYSTEM = ("You name the single object or surface that a red dot sits on in an interior or architectural picture, so a segmentation model can outline it. "
               "Answer with ONLY 1 to 4 plain English words, no punctuation: the most specific whole object under the dot, for example 'wood floor', 'armchair', 'bed duvet', 'table lamp', "
               "'curtain', 'wardrobe doors', 'side table', 'window glass', 'wall', 'ceiling', 'rug'. Not a part of the object and not the whole room.")


def mask_image(path):
    if path not in _MASKS:
        _MASKS[path] = QImage(path).convertToFormat(QImage.Format.Format_Grayscale8)
    return _MASKS[path]


def paint_region(p, W, H, m, col):
    """The selected area as a tint over the picture, with a clean outline."""
    path = m.get("mask") or ""
    if not path or not os.path.exists(path):
        return
    mk = mask_image(path).scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    layer = QImage(W, H, QImage.Format.Format_ARGB32)
    layer.fill(QColor(col))
    a = mk.convertToFormat(QImage.Format.Format_Grayscale8)
    for_alpha = QImage(a)
    layer.setAlphaChannel(for_alpha)
    p.save()
    p.setOpacity(0.42)
    p.drawImage(0, 0, layer)
    p.restore()


def pick_piece(mask, x, y, edge=360):
    """The connected piece of the mask that the click (x, y in 0..1) landed on, or the nearest piece when it landed just beside; returns a Grayscale8 QImage of the original size, or None."""
    import numpy as np
    g = mask.convertToFormat(QImage.Format.Format_Grayscale8)
    W, H = g.width(), g.height()
    sc = edge / float(max(W, H))
    w, h = max(8, int(W * sc)), max(8, int(H * sc))
    s = g.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    buf = s.constBits()
    arr = np.frombuffer(buf, dtype=np.uint8).reshape(h, s.bytesPerLine())[:, :w] > 127
    cx, cy = min(w - 1, max(0, int(x * w))), min(h - 1, max(0, int(y * h)))
    if not arr[cy, cx]:
        ys, xs = np.nonzero(arr)
        if not len(xs):
            return None
        d = (xs - cx) ** 2 + (ys - cy) ** 2
        i = int(d.argmin())
        if d[i] > (0.08 * max(w, h)) ** 2:
            return None
        cx, cy = int(xs[i]), int(ys[i])
    seen = np.zeros_like(arr)
    st = [(cx, cy)]
    seen[cy, cx] = True
    while st:
        px, py = st.pop()
        for nx, ny in ((px + 1, py), (px - 1, py), (px, py + 1), (px, py - 1), (px + 1, py + 1), (px - 1, py - 1), (px + 1, py - 1), (px - 1, py + 1)):
            if 0 <= nx < w and 0 <= ny < h and arr[ny, nx] and not seen[ny, nx]:
                seen[ny, nx] = True
                st.append((nx, ny))
    data = (seen.astype(np.uint8) * 255).tobytes()
    out = QImage(data, w, h, w, QImage.Format.Format_Grayscale8).copy()
    return out.scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).convertToFormat(QImage.Format.Format_Grayscale8)


def dot_png(img, x, y):
    """The picture with a red dot where the person clicked, as PNG bytes for the assistant."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    base = img.scaled(1100, 1100, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation).convertToFormat(QImage.Format.Format_RGB32)
    p = QPainter(base)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    r = max(8, base.width() // 70)
    p.setPen(QPen(QColor("#ffffff"), max(2, r // 4)))
    p.setBrush(QColor("#ff1a1a"))
    p.drawEllipse(QPointF(x * base.width(), y * base.height()), r, r)
    p.end()
    ba = QByteArray()
    b = QBuffer(ba)
    b.open(QIODevice.OpenModeFlag.WriteOnly)
    base.save(b, "PNG")
    return bytes(ba)


class SamWorker(QThread):
    """Click -> name -> SAM 3 -> the piece under the click. done(result dict or None, error text)."""
    progress = Signal(str)
    done = Signal(object, str)

    def __init__(self, canvas, img_path, img, x, y, word, folder, cache):
        super().__init__()
        self.c, self.img_path, self.img, self.x, self.y, self.word, self.folder, self.cache = canvas, img_path, img, x, y, word, folder, cache

    def run(self):
        try:
            import node_angle as A
            import node_sam
            word = (self.word or "").strip()
            if not word:
                key = self.c.win.cloud_key() if self.c else ""
                if not key:
                    raise RuntimeError("Type what you clicked on in the box (for example: wood floor), or add your cloud key so I can read it off the picture.")
                self.progress.emit("Reading what is under the click...")
                word = A.ask(key, NAME_SYSTEM, "Name the object under the red dot.", 30, [dot_png(self.img, self.x, self.y)]).strip().strip(".\"' ").lower()
                word = " ".join(word.split()[:4])
                if not word:
                    raise RuntimeError("I could not tell what is there. Type what you clicked on in the box.")
            mp = self.cache.get(word)
            if not mp or not os.path.exists(mp):
                mp, _share = node_sam.sam_mask(self.c, self.img_path, word, self.progress.emit, self.folder)
                self.cache[word] = mp
            piece = pick_piece(mask_image(mp), self.x, self.y)
            if piece is None:
                raise RuntimeError("SAM 3 found '%s' but not where you clicked. Click on it again, or type a different word." % word)
            os.makedirs(self.folder, exist_ok=True)
            out = os.path.join(self.folder, "piece_%s.png" % time.strftime("%Y%m%d_%H%M%S_%f"))
            piece.save(out, "PNG")
            self.done.emit(dict(mask=out, label=word), "")
        except Exception as ex:
            self.done.emit(None, str(ex))


class PrepThread(QThread):
    """Downloads the small selection model once, then reads the picture so clicks answer at once."""
    progress = Signal(str)
    done = Signal(object, str)

    def __init__(self, img):
        super().__init__()
        self.img = img

    def run(self):
        try:
            import fastsam
            if not fastsam.have_models():
                fastsam.ensure_models(self.progress.emit)
            self.progress.emit("Reading the picture...")
            self.done.emit(fastsam.Prepared(self.img), "")
        except Exception as ex:
            self.done.emit(None, str(ex))


class PointThread(QThread):
    """The pieces under a point (small, medium, whole), off the interface thread."""
    done = Signal(object, object, int, str)

    def __init__(self, prep, a):
        super().__init__()
        self.prep, self.a = prep, a

    def run(self):
        try:
            ms, b = self.prep.masks([(self.a.x(), self.a.y())])
            self.done.emit(self.a, ms, b, "")
        except Exception as ex:
            self.done.emit(self.a, [], 0, str(ex))
