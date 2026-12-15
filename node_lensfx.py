"""Lens FX button: bloom, glare (aperture rays, scratches, dust) and lens flare, in the way of V-Ray's LensFX. Settings live in the card's dof dict under "lfx";
they are added after the depth of field, to every new picture, and the dialog shows them live on the latest picture."""
import look as _palette
import os

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QFileDialog, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSlider, QSpinBox, QTabWidget, QVBoxLayout, QWidget

import lensfx

# tabs: each row is (kind, key, label, ...): "s" slider (lo, hi, scale), "c" combo (options), "k" checkbox, "i" spinbox (lo, hi), "f" image file
PAT = ["random", "stripes", "square", "hex"]
DPAT = ["random", "square", "hex"]
TABS = [
    ("Main", [
        ("s", "weight", "Opacity", 0, 100, 100.0, "How much of the effect is mixed in. 0 = none, 100 = full."),
        ("s", "intensity", "Intensity", 0, 300, 100.0, "Multiplier for the bright light that feeds the effect (a lamp or window brighter than the picture can show). Below 100 = subtle."),
        ("s", "threshold", "Threshold", 40, 100, 100.0, "Only light brighter than this feeds the effect. Lower = more of the picture glows."),
        ("s", "size", "Size", 1, 60, 1.0, "Size of the glow and the rays, as a percentage of the picture's diagonal."),
        ("s", "bloom", "Bloom / Glare", 0, 100, 100.0, "100 = soft bloom only, 0 = glare rays only."),
        ("s", "flare", "Lens flare", 0, 100, 100.0, "Ghost images of the bright lights across the frame, softened by the blade shape."),
        ("s", "sat", "Saturation", 0, 100, 100.0, "0 keeps the colour of the light the effect comes from; more tints it cold or warm."),
        ("k", "warm", "Warm (off = cold)"),
        ("k", "depth", "Follow the depth map (out-of-focus lights give soft, weak rays)"),
    ]),
    ("Aperture", [
        ("i", "sides", "Blades", 3, 12, "Number of aperture blades. The glare is the diffraction pattern of this opening: an even number gives that many rays, an odd number twice as many. Also the shape of the flare ghosts."),
        ("s", "rot", "Blades rotation", 0, 180, 1.0, "Turns the opening, and with it every ray, in degrees."),
        ("s", "streak", "Streak blur", 0, 100, 100.0, "Width of the angle the rays spread over. 0 = sharp rays, 100 = fully blended."),
        ("s", "disp", "Colour fringes", 0, 100, 100.0, "Red rays reach a little further than blue, as in real glass. 0 = none."),
        ("k", "grate", "Peripheral grating"),
        ("s", "g_dens", "  Density", 0, 100, 100.0, "How dense the grating lines are (100 = fully blocked)."),
        ("s", "g_len", "  Length", 0, 100, 100.0, "How far the grate reaches in from the edge of the opening."),
        ("s", "g_zoom", "  Zoom", 0, 100, 100.0, "Fineness of the lines: more = finer lines, a bigger halo round the lights."),
        ("s", "g_slope", "  Slope", 0, 100, 100.0, "Direction of the lines."),
        ("s", "g_str", "  Strength", 0, 100, 100.0, "Strength of the grating."),
        ("k", "occl", "Occlusion"),
        ("s", "o_pct", "  Percent", 0, 80, 100.0, "How much of the opening is blocked."),
        ("k", "o_sym", "  Symmetric (off = one side only)"),
        ("s", "o_rot", "  Rotation", 0, 360, 1.0, "Position of the blocked part, in degrees."),
        ("s", "o_arc", "  Arc", 0, 100, 100.0, "0 = a straight cut, 100 = a curved cut."),
    ]),
    ("Scratches", [
        ("s", "scratch", "Lens scratches (strength)", 0, 100, 100.0, "0 = off. How strongly scratches block the opening and break the rays up."),
        ("c", "s_pat", "Pattern", PAT),
        ("i", "s_streaks", "Streaks", 1, 8, "Number of streaks clustered together."),
        ("s", "s_dens", "Density", 0, 100, 100.0, "How many scratches."),
        ("s", "s_len", "Length", 0, 100, 100.0, "Length of the scratches."),
        ("s", "s_slope", "Slope variance", 0, 100, 100.0, "Randomises the direction of each scratch."),
        ("s", "s_wid", "Width variance", 0, 100, 100.0, "Randomises the width of each scratch."),
        ("s", "s_zoom", "Zoom", 0, 100, 100.0, "Size of the pattern (for stripes, square and hex: the spacing)."),
        ("s", "s_rot", "Rotation", 0, 180, 1.0, "Position of the scratches, in degrees."),
        ("k", "s_sym", "Symmetric (random pattern)"),
    ]),
    ("Dust", [
        ("s", "dust", "Lens dust (strength)", 0, 100, 100.0, "0 = off. How strongly dust blocks the opening."),
        ("c", "d_pat", "Pattern", DPAT),
        ("s", "d_dens", "Density", 0, 100, 100.0, "How many dust dots."),
        ("s", "d_rad", "Radius variance", 0, 100, 100.0, "0 = all dots the same size."),
        ("s", "d_jit", "Jitter", 0, 100, 100.0, "Randomises the position of the dots (square and hex patterns)."),
        ("s", "d_zoom", "Zoom", 0, 100, 100.0, "Size of the dots."),
        ("s", "d_rot", "Rotation", 0, 180, 1.0, "Position of the dots, in degrees."),
    ]),
    ("Images", [
        ("f", "obst", "Obstacle image", "A picture laid over the opening: dark = blocked. A cinema iris, a filter, a leaf pattern."),
        ("s", "ob_zoom", "  Zoom", 20, 300, 100.0, "Size of the obstacle image."),
        ("s", "ob_rot", "  Rotation", 0, 360, 1.0, "Turns the obstacle image."),
        ("s", "ob_str", "  Strength", 0, 100, 100.0, "Strength of the effect."),
        ("f", "filt", "Filter image", "A glare filter made in V-Ray's Lens Effects Generator (a picture of the glare shape). It replaces the generated glare."),
        ("i", "seed", "Random pattern", 1, 99, "Changes the random pattern of scratches and dust."),
    ]),
]


class LensFxDialog(QDialog):
    def __init__(self, parent, img_path, fx):
        super().__init__(parent)
        self.setWindowTitle("Lens FX: bloom, glare and flare")
        self.setStyleSheet(_palette.theme_qss("QDialog{background:#0d0d0c;} QLabel,QCheckBox{color:#eceef0;} QSpinBox,QPushButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:5px 12px;} QPushButton:hover{border-color:#b39a55;} QTabWidget::pane{background:#14130f;border:1px solid #3a352b;} QTabBar::tab{background:#1e1c18;color:#eceef0;padding:6px 14px;border:1px solid #3a352b;} QTabBar::tab:selected{background:#2a261d;color:#e6cf8a;} QComboBox{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:6px;padding:3px 8px;} QWidget#pg{background:#14130f;}"))
        self.fx = lensfx.merged(fx)
        self.off = False
        self.on_change = None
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
        self.w = {}
        tabs = QTabWidget()
        for tname, rows in TABS:
            page = QWidget()
            page.setObjectName("pg")
            g = QGridLayout(page)
            g.setColumnStretch(1, 1)
            g.setColumnStretch(4, 1)
            for i, row in enumerate(rows):
                kind, key, lab = row[0], row[1], row[2]
                r, c = i // 2 if len(rows) > 6 else i, (i % 2) * 3 if len(rows) > 6 else 0
                tip = row[-1] if isinstance(row[-1], str) else ""
                if kind == "k":
                    w = QCheckBox(lab)
                    w.setChecked(bool(self.fx[key]))
                    w.stateChanged.connect(self._later)
                    g.addWidget(w, r, c, 1, 2)
                    self.w[key] = (kind, w, 1)
                    continue
                lb = QLabel(lab)
                lb.setToolTip(tip)
                g.addWidget(lb, r, c)
                if kind == "s":
                    lo, hi, sc = row[3], row[4], row[5]
                    w = QSlider(Qt.Orientation.Horizontal)
                    w.setRange(lo, hi)
                    w.setValue(int(round(float(self.fx[key]) * sc)))
                    w.valueChanged.connect(self._later)
                    self.w[key] = (kind, w, sc)
                elif kind == "c":
                    w = QComboBox()
                    w.addItems(row[3])
                    w.setCurrentText(str(self.fx[key]))
                    w.currentIndexChanged.connect(self._later)
                    self.w[key] = (kind, w, 1)
                elif kind == "i":
                    w = QSpinBox()
                    w.setRange(row[3], row[4])
                    w.setValue(int(self.fx[key]))
                    w.valueChanged.connect(self._later)
                    self.w[key] = (kind, w, 1)
                else:                                                              # image file
                    w = QPushButton(os.path.basename(self.fx[key]) if self.fx[key] else "Choose picture...")
                    w.clicked.connect(lambda _=False, k=key, b=w: self._pick(k, b))
                    self.w[key] = (kind, w, 1)
                    self.files = getattr(self, "files", {})
                    self.files[key] = self.fx[key]
                w.setToolTip(tip)
                g.addWidget(w, r, c + 1)
            g.setRowStretch(g.rowCount(), 1)
            tabs.addTab(page, tname)
        import presets
        self.pbar = presets.PresetBar("lensfx", self._look, self._set_look)
        v.addWidget(self.pbar)
        v.addWidget(tabs)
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
        ok.setStyleSheet(_palette.theme_qss("background:#b39a55;color:#1a1608;border-color:#b39a55;font-weight:700;"))
        ok.clicked.connect(self.accept)
        b.addWidget(rs)
        b.addWidget(off)
        b.addStretch(1)
        b.addWidget(ok)
        v.addLayout(b)
        self.t = QTimer(self)
        self.t.setSingleShot(True)
        self.t.timeout.connect(self._draw)
        self.resize(920, 800)
        self._later()

    def vals(self):
        d = dict(on=True)
        for k, (kind, w, sc) in self.w.items():
            if kind == "s":
                d[k] = w.value() / sc
            elif kind == "k":
                d[k] = w.isChecked()
            elif kind == "c":
                d[k] = w.currentText()
            elif kind == "i":
                d[k] = int(w.value())
            else:
                d[k] = self.files.get(k, "")
        return d

    def _look(self):
        d = self.vals()
        d.pop("on", None)
        for k in ("obst", "filt"):                     # a picture file belongs to the card it was chosen for
            d.pop(k, None)
        return d

    def _set_look(self, d):
        """Set every control from a preset: what the preset does not mention goes back to the default."""
        base = dict(lensfx.DEFAULTS)
        base.update(d)
        for k, (kind, w, sc) in self.w.items():
            if kind == "f":
                continue
            val = base[k]
            if kind == "s":
                w.setValue(int(round(float(val) * sc)))
            elif kind == "k":
                w.setChecked(bool(val))
            elif kind == "c":
                w.setCurrentText(str(val))
            elif kind == "i":
                w.setValue(int(val))

    def _pick(self, key, btn):
        f, _ = QFileDialog.getOpenFileName(self, "Choose a picture (dark = blocked)", "", "Pictures (*.png *.jpg *.jpeg *.bmp *.webp)")
        self.files[key] = f or ""
        btn.setText(os.path.basename(f) if f else "Choose picture...")
        self._later()

    def _later(self, *_a):
        self.t.start(220)
        if getattr(self, "on_change", None):
            self.on_change()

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
        for k, (kind, w, sc) in self.w.items():
            if kind == "s":
                w.setValue(int(round(float(d[k]) * sc)))
            elif kind == "k":
                w.setChecked(bool(d[k]))
            elif kind == "c":
                w.setCurrentText(str(d[k]))
            elif kind == "i":
                w.setValue(int(d[k]))
            else:
                self.files[k] = ""
                w.setText("Choose picture...")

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
    lv = None
    try:
        import node_live
        lv = node_live.Live(g)
        d.on_change = lambda: lv.schedule({k: v for k, v in dof.items() if k != "lfx"}, d.vals())
        d.on_change()
    except Exception:
        lv = None
    if not d.exec():
        if lv:
            lv.restore()
        return
    if lv:
        lv.restore()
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
    try:
        import node_dof
        if not d.off:
            node_dof.reapply(g)
    except Exception:
        pass


def attach(g):
    g.lfx_btn = QPushButton(label(g))
    g.lfx_btn.setToolTip("Lens FX, like V-Ray's LensFX: bloom, glare rays from the aperture blades, lens scratches and dust, and lens flare. Added after the picture is made; it never moves anything in it.")
    g.lfx_btn.clicked.connect(lambda: open_dialog(g))
    g.row.addWidget(g.lfx_btn)
