"""Depth of field for the picture cards: choose the lens opening and click the depth map where the focus should sit; the prompt then asks the model for a real optical blur that follows the depth map.
The depth map from the Room viewer is white = near, black = far on a log scale; a small file next to it keeps its near and far distance, so the click turns into metres."""
import json
import math
import os

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout

LENSES = [("Everything sharp", "deep", "Deep focus: everything from the nearest to the farthest surface is sharp, no blur anywhere."),
          ("f/8  (deep)", "f8", "a lens at f/8: a deep field, only the far distance softens slightly"),
          ("f/4  (medium)", "f4", "a lens at f/4: a clearly noticeable fall-off of sharpness away from the focus plane"),
          ("f/2.8  (shallow)", "f28", "a fast lens at f/2.8: a shallow field, foreground and background clearly blurred"),
          ("f/1.8  (very shallow)", "f18", "a fast prime lens at f/1.8: a very shallow field, strong smooth blur (bokeh) in front of and behind the focus plane"),
          ("Macro / detail", "macro", "a macro-style lens at f/2: only a thin slice at the focus distance is sharp; everything else melts into soft blur")]

MARK = "DEPTH OF FIELD:"


def depth_range(path):
    try:
        with open(os.path.splitext(path)[0] + ".json") as f:
            d = json.load(f)
        return float(d["near"]), float(d["far"])
    except Exception:
        return None


def grey_to_m(g, rng):
    if not rng:
        return None
    zn, zf = rng
    return zn * math.exp((1.0 - g / 255.0) * math.log(zf / zn))


def sentence(dof, depth_path=None):
    """The depth-of-field instruction for the prompt, or '' when it is off."""
    if not dof or not dof.get("lens"):
        return ""
    lens = next((t for _l, k, t in LENSES if k == dof["lens"]), "")
    if dof["lens"] == "deep":
        return "%s %s" % (MARK, lens)
    g = dof.get("focus")
    if g is not None:
        m = dof.get("metres")
        where = (" The focus plane is where the depth map shows grey level %d%% (white = near, black = far)%s; whatever stands at that distance is tack sharp." %
                 (round(100 * g / 255.0), ", about %.1f m from the camera" % m if m else ""))
    else:
        where = " Focus on the main subject of the view."
    return ("%s Photograph it with %s.%s Surfaces nearer or farther than the focus plane fall into smooth, natural optical blur, stronger the further they are from it, following the depth map exactly "
            "(the far background and the view through the windows become soft). Blur only: colours, materials and detail of the sharp part are unchanged, edges of sharp objects stay clean." % (MARK, lens, where))


class _Pic(QLabel):
    def __init__(self, dlg):
        super().__init__()
        self.dlg = dlg
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self.dlg.clicked(e.position())


class DofDialog(QDialog):
    def __init__(self, parent, depth_path, dof):
        super().__init__(parent)
        self.setWindowTitle("Depth of field")
        self.setStyleSheet("QDialog{background:#0d0d0c;} QLabel{color:#eceef0;} QComboBox,QPushButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:5px 12px;} QPushButton:hover{border-color:#b39a55;}")
        self.path = depth_path if depth_path and os.path.exists(depth_path) else ""
        self.rng = depth_range(self.path) if self.path else None
        self.dof = dict(dof or {})
        v = QVBoxLayout(self)
        top = QHBoxLayout()
        top.addWidget(QLabel("Lens:"))
        self.lens = QComboBox()
        for lab, k, _t in LENSES:
            self.lens.addItem(lab, k)
        i = max(0, self.lens.findData(self.dof.get("lens", "deep")))
        self.lens.setCurrentIndex(i)
        top.addWidget(self.lens)
        top.addStretch(1)
        v.addLayout(top)
        self.hint = QLabel("Click the depth map on the thing that should be in perfect focus (the armchair, the lamp, the bed). Everything nearer or farther blurs, more the further away it is." if self.path else
                           "Connect the depth map from the Room viewer to pick the focus spot on it. Without it, the lens blur still works and focuses on the main subject.")
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("color:#9aa0a8;")
        v.addWidget(self.hint)
        self.pic = _Pic(self)
        self.base = QImage(self.path) if self.path else QImage()
        v.addWidget(self.pic, 1)
        self.info = QLabel("")
        v.addWidget(self.info)
        b = QHBoxLayout()
        clr = QPushButton("Clear focus spot")
        clr.clicked.connect(self.clear)
        off = QPushButton("Turn off")
        off.clicked.connect(self.turn_off)
        ok = QPushButton("Apply")
        ok.setStyleSheet("background:#b39a55;color:#1a1608;border-color:#b39a55;font-weight:700;")
        ok.clicked.connect(self.accept)
        b.addWidget(clr)
        b.addWidget(off)
        b.addStretch(1)
        b.addWidget(ok)
        v.addLayout(b)
        self.off = False
        self.resize(900, 640 if self.path else 260)
        self.show_pic()

    def turn_off(self):
        self.off = True
        self.accept()

    def clear(self):
        self.dof.pop("focus", None)
        self.dof.pop("metres", None)
        self.dof.pop("fx", None)
        self.show_pic()

    def _scaled(self):
        if self.base.isNull():
            return None
        w, h = max(200, self.width() - 40), max(150, self.height() - 200)
        return self.base.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)

    def show_pic(self):
        im = self._scaled()
        if im is not None:
            im = im.convertToFormat(QImage.Format.Format_RGB32)
            if self.dof.get("fx") is not None:
                p = QPainter(im)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                x, y = self.dof["fx"] * im.width(), self.dof["fy"] * im.height()
                p.setPen(QPen(QColor("#ff4d4d"), 3))
                p.drawEllipse(QPointF(x, y), 16, 16)
                p.drawLine(QPointF(x - 26, y), QPointF(x + 26, y))
                p.drawLine(QPointF(x, y - 26), QPointF(x, y + 26))
                p.end()
            self.pic.setPixmap(QPixmap.fromImage(im))
            self._imsize = (im.width(), im.height())
        g = self.dof.get("focus")
        self.info.setText("Focus spot: not set (focus on the main subject)" if g is None else
                          "Focus spot: grey %d%%%s" % (round(100 * g / 255.0), ", about %.1f m from the camera" % self.dof["metres"] if self.dof.get("metres") else ""))

    def clicked(self, pos):
        im = self.pic.pixmap()
        if im is None or self.base.isNull():
            return
        ox = (self.pic.width() - im.width()) / 2.0
        oy = (self.pic.height() - im.height()) / 2.0
        fx, fy = (pos.x() - ox) / im.width(), (pos.y() - oy) / im.height()
        if not (0 <= fx <= 1 and 0 <= fy <= 1):
            return
        # grey level around the click, from a small patch of the full size map
        cx, cy = int(fx * self.base.width()), int(fy * self.base.height())
        vals = [QColor(self.base.pixel(min(self.base.width() - 1, max(0, cx + dx)), min(self.base.height() - 1, max(0, cy + dy)))).red() for dx in range(-4, 5, 2) for dy in range(-4, 5, 2)]
        g = sorted(vals)[len(vals) // 2]
        self.dof.update(focus=g, fx=fx, fy=fy, metres=grey_to_m(g, self.rng))
        self.show_pic()

    def result(self):
        if self.off:
            return {}
        d = dict(self.dof)
        d["lens"] = self.lens.currentData()
        return d


def label(dof):
    if not dof or not dof.get("lens"):
        return "DoF"
    name = next((l.split("  ")[0] for l, k, _t in LENSES if k == dof["lens"]), "")
    return "DoF " + ("off" if dof["lens"] == "deep" else name)


def _depth_path(c, g):
    import node_angle as A
    d = A.depth_nodes(c, g)
    return d[-1].path if d else ""


def open_dialog(g):
    c = g.canvas
    d = DofDialog(c.window(), _depth_path(c, g), getattr(g, "dof", None))
    if not d.exec():
        return
    res = d.result()
    g.dof = res
    g.dof_btn.setText(label(g.dof))
    if g.kind != "roomangle":                                           # the Image Generator: the sentence goes into the prompt box, visible and editable
        t = g.prompt.toPlainText()
        if MARK in t:
            t = t[:t.index(MARK)].rstrip()
        s = sentence(g.dof)
        g.prompt.setPlainText((t + ("\n" if t else "") + s) if s else t)
    c.touch()


def attach(g):
    g.dof = getattr(g, "dof", None) or {}
    g.dof_btn = QPushButton(label(g.dof))
    g.dof_btn.setToolTip("Depth of field: pick the lens (f/8 to f/1.8) and click the depth map where the focus should be. The AI model then blurs everything nearer and farther, following the depth map, like a real camera.")
    g.dof_btn.clicked.connect(lambda: open_dialog(g))
    g.row.addWidget(g.dof_btn)


def patch(cls, add_button=True):
    """Persist g.dof in the card's JSON; the button is added by the card's own build."""
    oj, ol = cls.extra_json, cls.load_extra

    def extra_json(self):
        d = oj(self)
        if getattr(self, "dof", None):
            d["dof"] = self.dof
        return d

    def load_extra(self, d):
        ol(self, d)
        self.dof = d.get("dof") or {}
        if getattr(self, "dof_btn", None) is not None:
            self.dof_btn.setText(label(self.dof))
    cls.extra_json, cls.load_extra = extra_json, load_extra
