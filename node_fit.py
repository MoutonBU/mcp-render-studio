"""Fit to shot: lines a finished picture up with the Room viewer shot by eye. The shot shows faintly over the picture with its outlines in red; zoom and slide the picture until the furniture sits where the shot has it, then Apply.
Only size and position change; nothing in the picture is redrawn. The fitted copy is added to the card's history (depth of field, if on, is applied to it)."""
import look as _palette
import os

import cv2
import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout


def transform(img, zoom, tx, ty, size=None):
    """The picture zoomed about its centre by `zoom` and slid by tx, ty (shares of its width and height). Same size out as in unless size is given."""
    h, w = img.shape[:2]
    W, H = size or (w, h)
    if (W, H) != (w, h):
        img = cv2.resize(img, (W, H), interpolation=cv2.INTER_AREA if w > W else cv2.INTER_CUBIC)
    cx, cy = W / 2.0, H / 2.0
    M = np.array([[zoom, 0, (1 - zoom) * cx + tx * W], [0, zoom, (1 - zoom) * cy + ty * H]], np.float32)
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def preview(res, shot, zoom, tx, ty, alpha, width=960):
    h = int(round(width * shot.shape[0] / float(shot.shape[1])))
    r = transform(cv2.resize(res, (width, h), interpolation=cv2.INTER_AREA), zoom, tx, ty)
    s = cv2.resize(shot, (width, h), interpolation=cv2.INTER_AREA)
    out = cv2.addWeighted(r, 1 - alpha * 0.55, s, alpha * 0.55, 0) if alpha > 0 else r.copy()
    if alpha > 0:
        e = cv2.Canny(cv2.cvtColor(s, cv2.COLOR_BGR2GRAY), 40, 120)
        e = cv2.dilate(e, np.ones((2, 2), np.uint8))
        out[e > 0] = (40, 40, 255)
    return out


class FitDialog(QDialog):
    def __init__(self, parent, res_path, shot_path):
        super().__init__(parent)
        self.setWindowTitle("Fit to shot")
        self.setStyleSheet(_palette.theme_qss("QDialog{background:#0d0d0c;} QLabel{color:#eceef0;} QPushButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:6px 14px;}"))
        self.res = cv2.imread(res_path)
        shot = cv2.imread(shot_path)
        h, w = self.res.shape[:2]
        self.shot = cv2.resize(shot, (w, h), interpolation=cv2.INTER_AREA)
        v = QVBoxLayout(self)
        t = QLabel("The shot shows faintly over your picture with its outlines in red. Zoom and slide the picture until the furniture sits where the shot has it, then Apply. Only size and position change.")
        t.setWordWrap(True)
        v.addWidget(t)
        self.pic = QLabel()
        self.pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pic.setMinimumSize(640, 360)
        v.addWidget(self.pic, 1)
        self.sl = {}

        def row(key, lab, lo, hi, val):
            r = QHBoxLayout()
            r.addWidget(QLabel(lab))
            s = QSlider(Qt.Orientation.Horizontal)
            s.setRange(lo, hi)
            s.setValue(val)
            s.valueChanged.connect(self.draw)
            r.addWidget(s, 1)
            self.sl[key] = s
            v.addLayout(r)
        row("zoom", "Zoom in   ", 80, 250, 100)
        row("x", "Slide left / right   ", -50, 50, 0)
        row("y", "Slide up / down   ", -50, 50, 0)
        row("a", "Show the shot   ", 0, 100, 60)
        b = QHBoxLayout()
        rs = QPushButton("Reset")
        rs.clicked.connect(self.reset)
        b.addWidget(rs)
        b.addStretch(1)
        ok = QPushButton("Apply")
        ok.setStyleSheet(_palette.theme_qss("background:#b39a55;color:#1a1608;border-color:#b39a55;font-weight:700;"))
        ok.clicked.connect(self.accept)
        b.addWidget(ok)
        v.addLayout(b)
        self.resize(1000, 700)
        self.draw()

    def reset(self):
        for k, v in (("zoom", 100), ("x", 0), ("y", 0)):
            self.sl[k].setValue(v)

    def vals(self):
        return self.sl["zoom"].value() / 100.0, self.sl["x"].value() / 100.0, self.sl["y"].value() / 100.0

    def draw(self, *_):
        z, x, y = self.vals()
        im = preview(self.res, self.shot, z, x, y, self.sl["a"].value() / 100.0)
        qi = QImage(np.ascontiguousarray(cv2.cvtColor(im, cv2.COLOR_BGR2RGB)).data, im.shape[1], im.shape[0], 3 * im.shape[1], QImage.Format.Format_RGB888).copy()
        self.pic.setPixmap(QPixmap.fromImage(qi).scaled(self.pic.width(), self.pic.height(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "sl"):
            self.draw()


def shot_of(c, g):
    for n in c.inputs_of(g):
        if getattr(n, "room_shot", False) and getattr(n, "path", "") and os.path.exists(n.path):
            return n.path
    return ""


def open_dialog(g):
    c = g.canvas
    res = getattr(g, "path", "")
    shot = shot_of(c, g)
    if not res or not os.path.exists(res) or res.endswith("_dof.png"):
        res = next((p for p in reversed(getattr(g, "history", []) or []) if isinstance(p, str) and os.path.exists(p) and not p.endswith(("_dof.png", "_fit.png"))), "")
    if not res or not shot:
        g.status.setText("Make a picture first, with a Room viewer shot connected, then press Fit.")
        return
    d = FitDialog(c.window(), res, shot)
    if not d.exec():
        return
    z, x, y = d.vals()
    if abs(z - 1) < 1e-3 and abs(x) < 1e-3 and abs(y) < 1e-3:
        return
    im = cv2.imread(res)
    out = os.path.splitext(res)[0] + "_fit.png"
    cv2.imwrite(out, transform(im, z, x, y))
    g.add_result(out)
    g.status.setText("Fitted to the shot (zoom %d%%). The original is the previous picture in the history." % round(z * 100))


def attach(g):
    from PySide6.QtWidgets import QPushButton
    g.fit_btn = QPushButton("Fit")
    g.fit_btn.setToolTip("Fit to shot: line the finished picture up with the Room viewer shot by eye (zoom and slide, shot shown over it in red). Only size and position change.")
    g.fit_btn.clicked.connect(lambda: open_dialog(g))
    g.row.addWidget(g.fit_btn)
    try:
        import node_lensfx
        node_lensfx.attach(g)
    except Exception:
        pass
