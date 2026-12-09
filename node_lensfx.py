"""Lens FX button: bloom, glare (aperture rays, scratches, dust) and lens flare, in the way of V-Ray's LensFX. Settings live in the card's dof dict under "lfx";
they are added after the depth of field, to every new picture, and the dialog shows them live on the latest picture."""
import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QCheckBox, QDialog, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSlider, QSpinBox, QVBoxLayout

import lensfx

# (key, label, min, max, scale, tooltip)
ROWS = [
    ("weight", "Opacity", 0, 100, 100.0, "How much of the effect is mixed in. 0 = none, 100 = full."),
    ("intensity", "Intensity", 0, 300, 100.0, "Multiplier for the bright light that feeds the effect (a lamp or window brighter than the picture can show). Below 100 = subtle."),
    ("threshold", "Threshold", 40, 100, 100.0, "Only light brighter than this feeds the effect. Lower = more of the picture glows."),
    ("size", "Size", 1, 60, 1.0, "Size of the glow and the rays, as a percentage of the picture's diagonal."),
    ("bloom", "Bloom / Glare", 0, 100, 100.0, "100 = soft bloom only, 0 = glare rays only."),
    ("rot", "Rotation", 0, 180, 1.0, "Turns the rays, in degrees."),
    ("streak", "Streak blur", 0, 100, 100.0, "How wide the rays spread. 0 = thin sharp rays, 100 = soft broad rays."),
    ("sat", "Tint", 0, 100, 100.0, "0 keeps the colour of the light the effect comes from; more tints it cold or warm."),
    ("scratch", "Lens scratches", 0, 100, 100.0, "Uneven rays, as if the glass is scratched."),
    ("dust", "Lens dust", 0, 100, 100.0, "Dust on the glass breaks the glare up."),
    ("flare", "Lens flare", 0, 100, 100.0, "Ghost images of the bright lights across the frame, softened by the blade shape."),
]


class LensFxDialog(QDialog):
    def __init__(self, parent, img_path, fx):
        super().__init__(parent)
        self.setWindowTitle("Lens FX: bloom, glare and flare")
        self.setStyleSheet("QDialog{background:#0d0d0c;} QLabel,QCheckBox{color:#eceef0;} QSpinBox,QPushButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:5px 12px;} QPushButton:hover{border-color:#b39a55;}")
        self.fx = lensfx.merged(fx)
        self.off = False
        self.src = None
        if img_path and os.path.exists(img_path):
            im = QImage(img_path).convertToFormat(QImage.Format.Format_RGB888)
            if not im.isNull():
                import numpy as np
                import cv2
                W, H = im.width(), im.height()
                a = np.frombuffer(im.constBits(), dtype=np.uint8).reshape(H, im.bytesPerLine())[:, :W * 3].reshape(H, W, 3).astype(np.float32)
                s = min(1.0, 760.0 / W)
                self.src = cv2.resize(a, (int(W * s), int(H * s)), interpolation=cv2.INTER_AREA) if s < 1 else a
        v = QVBoxLayout(self)
        g = QGridLayout()
        self.sl = {}
        for i, (k, lab, lo, hi, sc, tip) in enumerate(ROWS):
            lb = QLabel(lab)
            lb.setToolTip(tip)
            q = QSlider(Qt.Orientation.Horizontal)
            q.setRange(lo, hi)
            q.setValue(int(round(float(self.fx[k]) * sc)))
            q.setToolTip(tip)
            q.valueChanged.connect(self._later)
            self.sl[k] = (q, sc)
            r, c = i // 2, (i % 2) * 2
            g.addWidget(lb, r, c)
            g.addWidget(q, r, c + 1)
        v.addLayout(g)
        row = QHBoxLayout()
        row.addWidget(QLabel("Blades:"))
        self.sides = QSpinBox()
        self.sides.setRange(3, 12)
        self.sides.setValue(int(self.fx["sides"]))
        self.sides.setToolTip("Number of aperture blades: sets the number of glare rays (an odd number gives twice as many rays) and the shape of the flare ghosts.")
        self.sides.valueChanged.connect(self._later)
        row.addWidget(self.sides)
        self.warm = QCheckBox("Warm tint (off = cold)")
        self.warm.setChecked(bool(self.fx["warm"]))
        self.warm.stateChanged.connect(self._later)
        row.addWidget(self.warm)
        self.seed = QSpinBox()
        self.seed.setRange(1, 99)
        self.seed.setValue(int(self.fx["seed"]))
        self.seed.setToolTip("Changes the random pattern of scratches and dust.")
        self.seed.valueChanged.connect(self._later)
        row.addWidget(QLabel("Pattern:"))
        row.addWidget(self.seed)
        row.addStretch(1)
        v.addLayout(row)
        self.pic = QLabel("Make a picture first to see the effect here." if self.src is None else "")
        self.pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.pic.setMinimumHeight(300)
        v.addWidget(self.pic, 1)
        b = QHBoxLayout()
        rs = QPushButton("Reset")
        rs.clicked.connect(self._reset)
        off = QPushButton("Turn off")
        off.clicked.connect(self._off)
        ok = QPushButton("Apply")
        ok.setStyleSheet("background:#b39a55;color:#1a1608;border-color:#b39a55;font-weight:700;")
        ok.clicked.connect(self.accept)
        b.addWidget(rs)
        b.addWidget(off)
        b.addStretch(1)
        b.addWidget(ok)
        v.addLayout(b)
        self.t = QTimer(self)
        self.t.setSingleShot(True)
        self.t.timeout.connect(self._draw)
        self.resize(900, 760)
        self._later()

    def vals(self):
        d = dict(on=True)
        for k, (q, sc) in self.sl.items():
            d[k] = q.value() / sc
        d.update(sides=int(self.sides.value()), warm=self.warm.isChecked(), seed=int(self.seed.value()))
        return d

    def _later(self, *_a):
        self.t.start(220)

    def _draw(self):
        if self.src is None:
            return
        import numpy as np
        out = lensfx.apply(self.src, self.vals(), work=640)
        a = np.ascontiguousarray(out.astype(np.uint8))
        h, w = a.shape[:2]
        im = QImage(a.data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
        self.pic.setPixmap(QPixmap.fromImage(im).scaled(max(300, self.pic.width()), max(200, self.pic.height()), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._later()

    def _reset(self):
        d = lensfx.DEFAULTS
        for k, (q, sc) in self.sl.items():
            q.setValue(int(round(float(d[k]) * sc)))
        self.sides.setValue(int(d["sides"]))
        self.warm.setChecked(bool(d["warm"]))

    def _off(self):
        self.off = True
        self.accept()


def latest(g):
    for p in [getattr(g, "path", "")] + list(reversed(getattr(g, "history", []) or [])):
        if isinstance(p, str) and os.path.exists(p) and not p.endswith(("_dof.png", "_fx.png", "_fit.png")):
            return p
    return ""


def label(g):
    return "Lens FX on" if ((getattr(g, "dof", None) or {}).get("lfx") or {}).get("on") else "Lens FX"


def open_dialog(g):
    c = g.canvas
    dof = dict(getattr(g, "dof", None) or {})
    d = LensFxDialog(c.window(), latest(g), dof.get("lfx"))
    if not d.exec():
        return
    if d.off:
        dof.pop("lfx", None)
    else:
        dof["lfx"] = d.vals()
    g.dof = dof
    g.lfx_btn.setText(label(g))
    try:
        if hasattr(g, "dof_btn"):
            import node_dof
            g.dof_btn.setText(node_dof.label(g.dof))
    except Exception:
        pass
    g.status.setText("Lens FX %s. It is added to every new picture (after the depth of field)." % ("turned off" if d.off else "set"))
    c.touch()


def attach(g):
    g.lfx_btn = QPushButton(label(g))
    g.lfx_btn.setToolTip("Lens FX, like V-Ray's LensFX: bloom, glare rays from the aperture blades, lens scratches and dust, and lens flare. Added after the picture is made; it never moves anything in it.")
    g.lfx_btn.clicked.connect(lambda: open_dialog(g))
    g.row.addWidget(g.lfx_btn)
