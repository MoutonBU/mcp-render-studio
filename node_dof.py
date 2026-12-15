"""Depth of field for the picture cards: choose the lens opening and click the depth map where the focus should sit; the prompt then asks the model for a real optical blur that follows the depth map.
The depth map from the Room viewer is white = near, black = far on a log scale; a small file next to it keeps its near and far distance, so the click turns into metres."""
import look as _palette
import json
import math
import os

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import QComboBox, QDialog, QHBoxLayout, QLabel, QPushButton, QSlider, QSpinBox, QVBoxLayout

_FS = [("1.2", "f12", "an extremely fast lens at f/1.2: a razor-thin field, very strong smooth blur (bokeh)", " (razor thin)"),
       ("1.4", "f14", "a very fast lens at f/1.4: a very shallow field, strong smooth blur (bokeh)", " (very shallow)"),
       ("1.8", "f18", "a fast prime lens at f/1.8: a very shallow field, strong smooth blur (bokeh) in front of and behind the focus plane", " (very shallow)"),
       ("2", "f2", "a fast lens at f/2: a shallow field with strong blur in front of and behind the focus plane", " (shallow)"),
       ("2.8", "f28", "a fast lens at f/2.8: a shallow field, foreground and background clearly blurred", " (shallow)"),
       ("3.5", "f35", "a lens at f/3.5: a fairly shallow field, a clear fall-off of sharpness", ""),
       ("4", "f4", "a lens at f/4: a clearly noticeable fall-off of sharpness away from the focus plane", " (medium)"),
       ("5.6", "f56", "a lens at f/5.6: a moderate field, background softens gently", ""),
       ("8", "f8", "a lens at f/8: a deep field, only the far distance softens slightly", " (deep)"),
       ("11", "f11", "a lens at f/11: a very deep field, only a hint of softness far away", ""),
       ("16", "f16", "a lens at f/16: almost everything sharp, a whisper of softness", ""),
       ("22", "f22", "a lens at f/22: practically everything sharp", "")]
LENSES = ([("Everything sharp", "deep", "Deep focus: everything from the nearest to the farthest surface is sharp, no blur anywhere.")] +
          [("f/%s%s" % (n, t), k, txt) for n, k, txt, t in reversed(_FS)] +
          [("Macro / detail", "macro", "a macro-style lens at f/2: only a thin slice at the focus distance is sharp; everything else melts into soft blur")])

MARK = "DEPTH OF FIELD:"

# what a focal length (full frame) does to a picture: told to the model together with the Room viewer's own perspective
LOOKS = [(13, "an ultra-wide, almost fisheye lens", "Extreme perspective: lines at the edges lean and stretch strongly, things near the camera look huge and things far away tiny, rooms look much deeper and bigger than they are, straight lines near the frame edges bow slightly outward (barrel distortion)."),
         (19, "a very wide lens", "Strong wide-angle perspective: verticals and edges lean toward the corners, near objects are stretched and enlarged, the room looks spacious with exaggerated depth."),
         (30, "a wide interior lens", "Natural wide-angle architectural look: generous view of the room, slight stretching at the corners, verticals kept upright."),
         (42, "a moderate lens", "A calm, natural perspective with little distortion, close to what the eye sees."),
         (70, "a normal 50 mm lens", "Natural, undistorted perspective; objects keep true proportions; moderate background softness."),
         (110, "a short telephoto lens", "Compressed perspective: depth is flattened, the background looks closer and larger behind the subject, straight lines stay straight, shallow depth of field, flattering proportions."),
         (999, "a telephoto lens", "Strongly compressed, flat perspective: the far wall and objects appear stacked close behind the subject, tight framing, very shallow depth of field, no wide-angle stretching at all.")]


def lens_text(mm):
    """The look of this focal length, for the prompt: the 3D shot already has the true perspective, so the picture must keep it and show the lens's character."""
    if not mm:
        return ""
    name, look = next(((n, t) for lim, n, t in LOOKS if mm < lim), (LOOKS[-1][1], LOOKS[-1][2]))
    return ("CAMERA LENS: the picture is photographed with %s (%g mm, full frame). %s The 3D shot (picture 1) was drawn with exactly this lens, so its perspective is the true perspective of this lens: keep it exactly, never straighten, widen or crop it, and let the lens's character show in how things are drawn." % (name, mm, look))


def shot_mm(c, g):
    """The focal length of the Room viewer shot connected to this card (from the camera saved with the shot), or None."""
    import json
    try:
        for n in c.inputs_of(g):
            cp = (getattr(n, "path", "") or "")[:-4] + ".cam.json"
            if getattr(n, "room_shot", False) and os.path.exists(cp):
                with open(cp) as f:
                    st = json.load(f)["state"]
                return float(st[5])
    except Exception:
        pass
    return None
def _k_for(n):
    """Blur size (share of the picture width per 1/metre from the focus plane) for f-number n: it follows 1/n, a little steeper at the deep end (anchored on the old f/8, f/4, f/2.8, f/1.8 values)."""
    pts = [(1.8, 0.065), (2.8, 0.042), (4.0, 0.026), (8.0, 0.010)]
    if n <= pts[0][0]:
        return pts[0][1] * (pts[0][0] / n)
    if n >= pts[-1][0]:
        return pts[-1][1] * (pts[-1][0] / n) ** 1.38
    for (n0, k0), (n1, k1) in zip(pts, pts[1:]):
        if n0 <= n <= n1:
            t = math.log(n / n0) / math.log(n1 / n0)
            return math.exp(math.log(k0) * (1 - t) + math.log(k1) * t)


K = {"deep": 0.0, "macro": 0.09}
for _n, _k, _t, _x in _FS:
    K[_k] = _k_for(float(_n))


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
    if g <= 2:                                                                    # black = sky or beyond the model: the blur treats it as farther than the far distance, so a click on it must too
        return zf * 1.6
    return zn * math.exp((1.0 - g / 255.0) * math.log(zf / zn))


def make_depth_pass(img_path, out_path=None, near=1.0, far=30.0, progress=None, detail=3):
    """A z-depth pass of a finished picture, in the same form the Room viewer makes: white = near, black = far on a log scale, with a small .json beside it that keeps the near and far distance (so a click turns into metres).
    The distances are estimated from the picture itself (a depth model on this computer) at high detail: the picture is read in tiles, fitted together, and snapped to its own edges, so single blades of grass, leaves and branches keep their own depth.
    A 16-bit copy (no banding) sits beside the 8-bit one and is what the blur reads. Returns the 8-bit file path."""
    import numpy as np
    import cv2
    import img3d
    fine = True
    try:
        disp, _rgb = img3d.disparity_fine(img_path, progress, n=int(detail))
    except Exception as ex:
        if "ONNX" in str(ex) or "missing" in str(ex):
            raise
        fine = False                                                              # the finer model or tiling failed (download, memory): the plain pass instead
        disp, _rgb = img3d.disparity(img_path, progress)
    z = img3d.to_depth(disp, near, far).astype(np.float32)
    g = 1.0 - np.log(np.maximum(z, near) / near) / math.log(far / near)
    out_path = out_path or (os.path.splitext(img_path)[0] + "_zdepth.png")
    p16 = os.path.splitext(out_path)[0] + "_16.png"
    ok = cv2.imwrite(out_path, np.clip(g * 255.0 + 0.5, 0, 255).astype(np.uint8)) and cv2.imwrite(p16, np.clip(g * 65535.0 + 0.5, 0, 65535).astype(np.uint16))
    if not ok:
        raise RuntimeError("The depth pass could not be saved.")
    with open(os.path.splitext(out_path)[0] + ".json", "w") as f:
        json.dump({"near": float(near), "far": float(far), "from_picture": True, "fine": fine, "p16": p16}, f)
    return out_path


def latest_sharp(g):
    """The card's newest picture that is not itself a blurred or Lens FX copy."""
    for p in [getattr(g, "path", "")] + list(reversed(getattr(g, "history", []) or [])):
        if isinstance(p, str) and os.path.exists(p) and p.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) and not p.endswith(("_dof.png", "_fx.png", "_zdepth.png", "_zdepth_16.png")):
            return p
    return ""


SHARP = "DEPTH OF FIELD: keep EVERYTHING in sharp focus from the nearest to the farthest surface; no blur at all (a lens blur is added exactly afterwards, using the depth map)."


def sentence(dof, depth_path=None, post=False):
    """The depth-of-field instruction for the prompt, or '' when it is off. post=True: the blur is made afterwards from the depth map, so the model is told to keep everything sharp."""
    if not dof or not dof.get("lens"):
        return ""
    if post and dof["lens"] != "deep":
        return SHARP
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
    def __init__(self, parent, depth_path, dof, pic_path="", on_depth=None):
        super().__init__(parent)
        self.setWindowTitle("Depth of field")
        self.setStyleSheet(_palette.theme_qss("QDialog{background:#0d0d0c;} QLabel{color:#eceef0;} QComboBox,QPushButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:5px 12px;} QPushButton:hover{border-color:#b39a55;}"))
        self.path = depth_path if depth_path and os.path.exists(depth_path) else ""
        self.rng = depth_range(self.path) if self.path else None
        self.dof = dict(dof or {})
        self.pic_path = pic_path if pic_path and os.path.exists(pic_path) else ""        # the picture itself: shown to click on when the depth pass was made from it
        self.on_depth = on_depth
        self.show_depth = False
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
        import presets
        self.pbar = presets.PresetBar("dof", self._look, self._set_look)
        v.addWidget(self.pbar)
        ap = QHBoxLayout()                                                      # the aperture: the shape of every out-of-focus highlight
        ap.addWidget(QLabel("Blades:"))
        self.blades = QSpinBox()
        self.blades.setRange(0, 12)
        self.blades.setSpecialValueText("round")
        self.blades.setValue(int(self.dof.get("blades", 7)))
        self.blades.setToolTip("Number of aperture blades: 5 to 9 are typical. Every bright out-of-focus point becomes this shape. 'round' = a perfectly round opening.")
        ap.addWidget(self.blades)

        def sl(lab, key, lo, hi, dflt, tip):
            ap.addWidget(QLabel(lab))
            q = QSlider(Qt.Orientation.Horizontal)
            q.setRange(lo, hi)
            q.setValue(int(round(float(self.dof.get(key, dflt)) * 100 if key != "rot" else float(self.dof.get(key, dflt)))))
            q.setFixedWidth(90)
            q.setToolTip(tip)
            ap.addWidget(q)
            return q
        self.rnd = sl("Roundness:", "round", 0, 100, 0.25, "0 = straight blade edges (sharp polygons), 100 = rounded like a circle.")
        self.rot = sl("Turn:", "rot", 0, 90, 0, "Rotates the blade shape, in degrees.")
        self.hl = sl("Highlights:", "hl", 0, 300, 1.5, "How strongly bright lights (window glare, lamps, reflections) bloom into bright bokeh discs. 0 = none.")
        v.addLayout(ap)
        ap = QHBoxLayout()
        self.glass = sl("Glass:", "glass", 0, 100, 0.35, "How much a window or glass surface itself counts in the depth map. 0 = look straight through it, what is behind decides the blur (the Room viewer's plain depth map). 100 = glass is treated as solid, like a normal Z-depth. Needs glass in the Room shot.")
        self.frost = sl("Frost:", "frost", 0, 100, 0.0, "Frosted or dirty glass: everything seen through glass is softened by this much, however far it is. 0 = clear glass.")
        self.edge = sl("Centre bias:", "edge", -100, 100, 0.15, "Like V-Ray's Center Bias. Above 0: brighter rim on each disc (a ring, like a lens with spherical aberration). Below 0: brighter middle. 0 = flat discs.")
        self.aniso = sl("Anisotropy:", "aniso", -100, 100, 0.0, "Like V-Ray's Anisotropy: stretches every out-of-focus highlight sideways (above 0) or up and down (below 0), like an anamorphic lens.")
        self.cat = sl("Cat's eye:", "cat", 0, 100, 0.0, "Optical vignetting: towards the corners of the picture the lens barrel cuts the opening, so out-of-focus highlights turn into lemon / cat's-eye shapes pointing at the centre. Strongest with a wide-open lens (f/1.2 to f/2.8) and a bright, busy background.")
        self.bk = QPushButton(os.path.basename(self.dof.get("bokeh", "")) or "Bokeh image...")
        self.bk.setToolTip("Optional: a picture of the lens opening (white = light passes, black = blocked) used as the shape of every out-of-focus highlight, like V-Ray's bokeh texture. Click again to clear.")
        self.bk.clicked.connect(self._bokeh)
        ap.addWidget(self.bk)
        self.shape = QLabel()
        self.shape.setFixedSize(54, 54)
        ap.addWidget(self.shape)
        ap.addStretch(1)
        v.addLayout(ap)
        for w_ in (self.blades,):
            w_.valueChanged.connect(self._shape)
        for q in (self.rnd, self.rot, self.hl, self.edge, self.aniso, self.cat, self.glass, self.frost):
            q.valueChanged.connect(self._shape)
        self._shape()
        self.hint = QLabel("Click the depth map on the thing that should be in perfect focus (the armchair, the lamp, the bed). After the picture is made, a real lens blur is added from this depth map: sharp at that distance, softer the further a surface is in front of it or behind it. The sharp picture stays in the card's history." if self.path else
                           ("Press 'Make the depth pass from this picture' to pick the focus spot on the picture itself (the far hills, a plant, a window). Or connect the depth map from the Room viewer. Without either, the lens blur still works and focuses on the main subject." if self.pic_path else "Connect the depth map from the Room viewer to pick the focus spot on it. Without it, the lens blur still works and focuses on the main subject."))
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("color:#9aa0a8;")
        v.addWidget(self.hint)
        self.pic = _Pic(self)
        self.base = QImage(self.path) if self.path else QImage()
        self.colour = QImage(self.pic_path) if (self.pic_path and self.path and self.dof.get("zdepth") == self.path) else QImage()
        mk = QHBoxLayout()
        self.mk_btn = QPushButton("Make the depth pass from this picture" if not self.path else "Make the depth pass again")
        self.mk_btn.setToolTip("Works out a z-depth pass (white = near, black = far) from the finished picture on this card, shows it on the canvas as its own picture, and uses it here: click the spot that should be sharp, the rest blurs by its distance. It runs on this computer, no credits. The first time, a small depth model (about 100 MB) is fetched.")
        self.mk_btn.setVisible(bool(self.pic_path) and not (self.path and self.dof.get("zdepth") != self.path))
        self.mk_btn.clicked.connect(self._make_depth)
        mk.addWidget(self.mk_btn)
        from PySide6.QtWidgets import QCheckBox
        self.sd_cb = QCheckBox("Show the depth pass")
        self.sd_cb.setVisible(not self.colour.isNull())
        self.sd_cb.toggled.connect(lambda on: (setattr(self, "show_depth", bool(on)), self.show_pic()))
        mk.addWidget(self.sd_cb)
        mk.addStretch(1)
        v.addLayout(mk)
        v.addWidget(self.pic, 1)
        self.info = QLabel("")
        v.addWidget(self.info)
        b = QHBoxLayout()
        clr = QPushButton("Clear focus spot")
        clr.clicked.connect(self.clear)
        off = QPushButton("Turn off")
        off.clicked.connect(self.turn_off)
        ok = QPushButton("Apply")
        ok.setStyleSheet(_palette.theme_qss("background:#b39a55;color:#1a1608;border-color:#b39a55;font-weight:700;"))
        ok.clicked.connect(self.accept)
        b.addWidget(clr)
        b.addWidget(off)
        b.addStretch(1)
        b.addWidget(ok)
        v.addLayout(b)
        self.off = False
        self.on_change = None
        self.lens.currentIndexChanged.connect(self._emit)
        self.blades.valueChanged.connect(self._emit)
        for q in (self.rnd, self.rot, self.hl, self.edge, self.aniso, self.cat, self.glass, self.frost):
            q.valueChanged.connect(self._emit)
        self.resize(900, 640 if (self.path or self.pic_path) else 260)
        self.show_pic()

    def _vals(self):
        return dict(blades=int(self.blades.value()), round=self.rnd.value() / 100.0, rot=float(self.rot.value()), hl=self.hl.value() / 100.0, edge=self.edge.value() / 100.0, aniso=self.aniso.value() / 100.0, cat=self.cat.value() / 100.0, glass=self.glass.value() / 100.0, frost=self.frost.value() / 100.0)

    def _look(self):
        d = self._vals()
        d["lens"] = self.lens.currentData()
        return d

    def _set_look(self, d):
        """Set every control from a preset (the focus spot and the bokeh picture stay as they are)."""
        i = self.lens.findData(d.get("lens", "deep"))
        if i >= 0:
            self.lens.setCurrentIndex(i)
        self.blades.setValue(int(d.get("blades", 7)))
        for q, k, dflt in ((self.rnd, "round", 0.25), (self.hl, "hl", 1.5), (self.edge, "edge", 0.15), (self.aniso, "aniso", 0.0), (self.cat, "cat", 0.0), (self.glass, "glass", 0.35), (self.frost, "frost", 0.0)):
            q.setValue(int(round(float(d.get(k, dflt)) * 100)))
        self.rot.setValue(int(round(float(d.get("rot", 0)))))

    def _shape(self, *_a):
        """A small picture of the aperture the settings give."""
        try:
            import numpy as np
            import lensblur
            v = self._vals()
            k = lensblur.kernel(22, v["blades"], v["round"], v["rot"], v["edge"], v["aniso"])
            a = (k / max(1e-9, float(k.max())) * 255).astype(np.uint8)
            n = a.shape[0]
            full = np.zeros((54, 54), np.uint8)
            o = max(0, (54 - n) // 2)
            full[o:o + min(n, 54), o:o + min(n, 54)] = a[:54, :54]
            im = QImage(np.ascontiguousarray(full).data, 54, 54, 54, QImage.Format.Format_Grayscale8).copy()
            self.shape.setPixmap(QPixmap.fromImage(im))
        except Exception:
            pass

    def _bokeh(self):
        if self.dof.get("bokeh"):
            self.dof.pop("bokeh", None)
            self.bk.setText("Bokeh image...")
            return
        from PySide6.QtWidgets import QFileDialog
        f, _ = QFileDialog.getOpenFileName(self, "Picture of the lens opening (white = open)", "", "Pictures (*.png *.jpg *.jpeg *.bmp)")
        if f:
            self.dof["bokeh"] = f
            self.bk.setText(os.path.basename(f))

    def _emit(self, *_a):
        if self.on_change:
            self.on_change()

    def turn_off(self):
        self.off = True
        self.accept()

    def _make_depth(self):
        """Depth pass from the card's own picture: estimated here, saved next to it, shown on the canvas, used for the focus click and the blur."""
        from PySide6.QtWidgets import QApplication
        self.mk_btn.setEnabled(False)
        try:
            out = make_depth_pass(self.pic_path, progress=lambda t: (self.info.setText(t), QApplication.processEvents()))
        except Exception as ex:
            self.info.setText("The depth pass could not be made: %s" % str(ex)[:160])
            self.mk_btn.setEnabled(True)
            return
        self.path, self.rng = out, depth_range(out)
        self.base = QImage(out)
        self.colour = QImage(self.pic_path)
        self.dof["zdepth"], self.dof["zsrc"] = out, self.pic_path
        for k in ("focus", "fx", "fy", "metres"):
            self.dof.pop(k, None)
        self.sd_cb.setVisible(True)
        self.mk_btn.setText("Make the depth pass again")
        self.mk_btn.setEnabled(True)
        self.hint.setText("Click the picture on the thing that should be in perfect focus (the far hills, the plant, the window). The depth pass (white = near, black = far) was estimated from this picture and is on the canvas too. After you press Apply, a real lens blur follows it: sharp at that distance, softer the nearer or farther a surface is.")
        self.resize(self.width(), max(self.height(), 640))
        if self.on_depth:
            try:
                self.on_depth(out)
            except Exception:
                pass
        self.show_pic()
        self._emit()

    def clear(self):
        self.dof.pop("focus", None)
        self.dof.pop("metres", None)
        self.dof.pop("fx", None)
        self.show_pic()

    def _scaled(self):
        src = self.colour if (not self.colour.isNull() and not self.show_depth) else self.base
        if src.isNull():
            return None
        w, h = max(200, self.width() - 40), max(150, self.height() - 200)
        return src.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)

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
        self._emit()

    def result(self):
        if self.off:
            return {"lfx": self.dof["lfx"]} if self.dof.get("lfx") else {}
        # (bokeh picture path stays in self.dof and is copied below)
        d = dict(self.dof)
        d["lens"] = self.lens.currentData()
        d.update(self._vals())
        return d


def label(dof):
    if not dof or not dof.get("lens"):
        return "DoF"
    name = next((l.split("  ")[0] for l, k, _t in LENSES if k == dof["lens"]), "")
    return "DoF " + ("off" if dof["lens"] == "deep" else name)


def _depth_path(c, g, img=None):
    """The connected depth map; otherwise the depth pass made from the card's own picture (only while that is still the picture it was made from)."""
    import node_angle as A
    d = A.depth_nodes(c, g)
    if d:
        return d[-1].path
    dz = getattr(g, "dof", None) or {}
    zp, zs = dz.get("zdepth"), dz.get("zsrc")
    if zp and zs and os.path.exists(zp) and (img is None or img == zs):
        return zp
    return ""


def A_has_depth(c, g):
    import node_angle as A
    return bool(A.depth_nodes(c, g))


def open_dialog(g):
    c = g.canvas
    cur = latest_sharp(g)
    own = bool(cur) and not A_has_depth(c, g)

    def show_depth_node(path):                                          # the z-pass also lands on the canvas as its own picture, so it can be looked at and used elsewhere
        from PySide6.QtCore import QPointF
        n = c.add_image(path, QPointF(g.pos().x() - 380, g.pos().y() + 40), None, "Depth pass (z)")
        if n is not None:
            n.site = True
            n.depth = True
        c.touch()
    d = DofDialog(c.window(), _depth_path(c, g, cur or None), getattr(g, "dof", None), pic_path=(cur if own else ""), on_depth=show_depth_node)
    lv = None
    try:
        import node_live
        lv = node_live.Live(g)
        d.on_change = lambda: lv.schedule(d.result(), (d.dof.get("lfx") or None))
        d.on_change()
    except Exception:
        lv = None
    if not d.exec():
        if lv:
            lv.restore()
        return
    if lv:
        lv.restore()
    res = d.result()
    g.dof = res
    g.dof_btn.setText(label(g.dof))
    if g.kind != "roomangle":                                           # the Image Generator: the sentence goes into the prompt box, visible and editable
        t = g.prompt.toPlainText()
        if MARK in t:
            t = t[:t.index(MARK)].rstrip()
        s = sentence(g.dof, post=True)
        g.prompt.setPlainText((t + ("\n" if t else "") + s) if s else t)
    c.touch()
    try:
        if g.dof.get("lens") not in (None, "deep") or (g.dof.get("lfx") or {}).get("on"):
            reapply(g)
    except Exception:
        pass


def attach(g):
    g.dof = getattr(g, "dof", None) or {}
    g.dof_btn = QPushButton(label(g.dof))
    g.dof_btn.setToolTip("Depth of field: pick the lens (f/8 to f/1.8) and click the depth map where the focus should be. The AI model then blurs everything nearer and farther, following the depth map, like a real camera.")
    g.dof_btn.clicked.connect(lambda: open_dialog(g))
    g.row.addWidget(g.dof_btn)
    try:
        import node_camera
        node_camera.attach(g)
    except Exception:
        pass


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


# ------------------------------------------------------------------ the real blur, made from the depth map after the picture exists
def _box(a, r, axis):
    """Moving average of radius r along an axis (edges repeated), fast through a running sum."""
    import numpy as np
    r = int(r)
    if r < 1:
        return a
    n = a.shape[axis]
    pad = [(0, 0)] * a.ndim
    pad[axis] = (r + 1, r)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis, dtype=np.float64)
    hi = np.take(c, range(2 * r + 1, 2 * r + 1 + n), axis=axis)
    lo = np.take(c, range(0, n), axis=axis)
    return ((hi - lo) / (2 * r + 1)).astype(np.float32)


def _gauss(a, sigma):
    """Close to a Gaussian blur: three box passes along both axes."""
    import numpy as np
    if sigma < 0.5:
        return a
    w = max(1, int(round((math.sqrt(4.0 * sigma * sigma + 1.0) - 1.0) / 2.0)))
    out = a
    for _ in range(3):
        out = _box(_box(out, w, 0), w, 1)
    return out


def _guided(p, guide, r, eps):
    """Edge-aware smoothing of p that follows the edges of guide (He et al. guided filter): the depth map takes on the outlines of the real picture."""
    def m(a):
        return _box(_box(a, r, 0), r, 1)
    mi, mp = m(guide), m(p)
    cov = m(guide * p) - mi * mp
    var = m(guide * guide) - mi * mi
    a = cov / (var + eps)
    b = mp - a * mi
    return m(a) * guide + m(b)


_DISP = {}
_COC = {}


def _bokeh_shape(path):
    """The picture of the lens opening chosen for the bokeh, or None."""
    if not path or not os.path.exists(path):
        return None
    import cv2
    g = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
    if g is None:
        return None
    g = cv2.resize(g, (129, 129), interpolation=cv2.INTER_AREA).astype('float32') / 255.0
    return g if g.sum() > 1 else None


def apply_blur(img_path, depth_path, dof, out_path=None, mm=None):
    """A copy of the picture with a lens blur that follows the depth map: sharp at the focus distance, softer the further a surface is in front of or behind it. Returns the new file path."""
    import numpy as np
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QImage
    lens = dof.get("lens", "deep")
    k = K.get(lens, 0.0)
    if k <= 0:
        return ""
    im = QImage(img_path).convertToFormat(QImage.Format.Format_RGB888)
    W, H = im.width(), im.height()
    rgb = np.frombuffer(im.constBits(), dtype=np.uint8).reshape(H, im.bytesPerLine())[:, :W * 3].reshape(H, W, 3).astype(np.float32)
    have = bool(depth_path) and os.path.exists(depth_path)
    if have:                                                                      # the Room depth map shows glass as its own grey; the blur reads the version without it (it has its own glass pass)
        _sp = depth_path[:-4] + "_solid.png"
        if os.path.exists(_sp) and "room_depth_" in depth_path:
            depth_path_solid = _sp
        else:
            depth_path_solid = depth_path
    if not have:                                                                  # no Room shot depth map: the picture's own depth is used (made by the local depth model)
        depth_path = img_path
    dm = QImage(depth_path_solid if have else depth_path).convertToFormat(QImage.Format.Format_Grayscale8).scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    g = np.frombuffer(dm.constBits(), dtype=np.uint8).reshape(H, dm.bytesPerLine())[:, :W].astype(np.float32)
    rng = (depth_range(depth_path) if have else None) or (1.0, 8.0 if not have else 12.0)
    fine = False                                                                  # a depth pass made from this very picture at high detail: read it at 16 bits and do not smooth it
    try:
        if have:
            with open(os.path.splitext(depth_path)[0] + ".json") as _f:
                _pj = json.load(_f)
            if _pj.get("from_picture") and _pj.get("fine") and _pj.get("p16") and os.path.exists(_pj["p16"]):
                import cv2 as _c2
                g16 = _c2.imread(_pj["p16"], _c2.IMREAD_UNCHANGED)
                if g16 is not None and g16.ndim == 2:
                    if g16.shape != (H, W):
                        g16 = _c2.resize(g16.astype(np.float32), (W, H), interpolation=_c2.INTER_LINEAR)
                    g = g16.astype(np.float32) / 257.0
                    fine = True
    except Exception:
        fine = False
    zn, zf = rng
    z = zn * np.exp((1.0 - g / 255.0) * math.log(zf / zn))
    z = np.where(g <= 2, zf * 1.6, z)                                             # black = sky or beyond the model: far away
    gz = gm = None                                                                # the glass pass of the Room shot (if there is glass in it): depth of the glass surface and where it is
    try:
        gpath = os.path.join(os.path.dirname(depth_path), os.path.basename(depth_path).replace("room_depth_", "room_glass_"))
        if have and gpath != depth_path and os.path.exists(gpath) and os.path.exists(gpath[:-4] + ".json"):
            with open(gpath[:-4] + ".json") as jf:
                _gj = json.load(jf)
            gi_ = QImage(gpath).convertToFormat(QImage.Format.Format_RGBA8888).scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            ga = np.frombuffer(gi_.constBits(), dtype=np.uint8).reshape(H, gi_.bytesPerLine())[:, :W * 4].reshape(H, W, 4)
            gm = ga[:, :, 3].astype(np.float32) / 255.0
            gz = float(_gj["near"]) * np.exp((1.0 - ga[:, :, 0].astype(np.float32) / 255.0) * math.log(float(_gj["far"]) / float(_gj["near"])))
    except Exception:
        gz = gm = None
    own = False
    try:                                                                          # does the depth map belong to this picture?
        if fine:
            raise ValueError("made from this picture")
        import img3d
        key = (img_path, os.path.getmtime(img_path))
        disp = _DISP.get(key)
        if disp is None:
            disp, _ = img3d.disparity(img_path)
            _DISP.clear()
            _DISP[key] = disp
        sub = (slice(None, None, max(1, H // 120)), slice(None, None, max(1, W // 200)))
        a_, b_ = np.argsort(np.argsort((1.0 / z)[sub].ravel())).astype(np.float32), np.argsort(np.argsort(disp[sub].ravel())).astype(np.float32)
        corr = float(np.corrcoef(a_, b_)[0, 1])
        if corr < 0.55 or not have:                                                           # no: use the depth the picture itself shows, scaled to the shot's near and far
            z = img3d.to_depth(disp, zn, zf).astype(np.float32)
            own = True
    except Exception:
        pass
    photo_glass = False
    gmp = dof.get("glass_mask")
    if gm is None and gmp and os.path.exists(gmp):                                # a picture without a Room glass pass: the glass areas were marked by hand
        try:
            import cv2 as _c3
            mi = QImage(gmp).convertToFormat(QImage.Format.Format_Grayscale8).scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            gm = np.frombuffer(mi.constBits(), dtype=np.uint8).reshape(H, mi.bytesPerLine())[:, :W].astype(np.float32) / 255.0
            mk = (gm > 0.5).astype(np.uint8)
            ring = _c3.dilate(mk, np.ones((3, 3), np.uint8), iterations=max(3, W // 120)) - mk
            zr = z[ring > 0]
            gzv = float(np.median(zr)) if zr.size > 20 else float(np.median(z))     # the pane sits where the window frame sits
            gz = np.full(z.shape, gzv, np.float32)
            z = np.where(mk > 0, np.maximum(z, gzv * 1.02), z)                      # what is seen through the glass is never nearer than the glass
            photo_glass = True
        except Exception:
            gm = gz = None
    if gm is not None and (not own or photo_glass):
        wgl = float(dof.get("glass", 0.35)) * gm                                   # how much the glass surface itself counts in the depth: 0 = looked straight through (what is behind decides the blur), 1 = glass treated as solid
        z = np.exp((1.0 - wgl) * np.log(z) + wgl * np.log(np.maximum(gz, 0.05)))
    if own and dof.get("fx") is not None:
        cx, cy = int(dof["fx"] * W), int(dof["fy"] * H)
        zfoc = float(np.median(z[max(0, cy - 12):cy + 12, max(0, cx - 12):cx + 12]))
    elif dof.get("metres") and not own:
        zfoc = float(dof["metres"])
    elif dof.get("focus") is not None:
        zfoc = zf * 1.6 if dof["focus"] <= 2 else zn * math.exp((1.0 - dof["focus"] / 255.0) * math.log(zf / zn))
    else:
        zfoc = float(np.median(z[H // 3: 2 * H // 3, W // 3: 2 * W // 3]))        # no spot chosen: the middle of the picture
    inv = 1.0 / z
    try:                                                                          # the depth map belongs to the 3D shot, the picture was painted from it
        if fine:
            raise ValueError("made from this picture")
        guide = (rgb[:, :, 0] * 0.3 + rgb[:, :, 1] * 0.59 + rgb[:, :, 2] * 0.11) / 255.0
        small = max(1.0, W / 480.0)                                               # work at ~480 px wide: fast
        from PySide6.QtGui import QImage as _QI
        sw, sh = int(W / small), int(H / small)

        import cv2 as _cv
        gs = _cv.resize(guide.astype(np.float32), (sw, sh), interpolation=_cv.INTER_AREA)
        lo, hi_ = float(inv.min()), float(inv.max())
        ps = _cv.resize(inv.astype(np.float32), (sw, sh), interpolation=_cv.INTER_AREA)       # kept in float: 8-bit steps here showed up as bands in the blur
        ps = _gauss(ps, max(3.0, sw * 0.022))                                    # the CAD outlines are not the picture's outlines: only the broad near-to-far gradation is trusted
        fs = _guided(ps, gs, max(3, int(sw * 0.035)), 0.02)
        ps2 = np.clip(fs, lo, hi_).astype(np.float32)
        inv = _cv.resize(ps2, (W, H), interpolation=_cv.INTER_CUBIC)
    except Exception:
        inv = 1.0 / z
    if mm:
        k *= float(np.clip((mm / 35.0) ** 2, 0.35, 3.0))                          # a longer lens makes a shallower field, a wide one a deeper field
    coc = k * W * np.abs(1.0 / zfoc - inv)                                        # blur radius in pixels
    if gm is not None and (not own or photo_glass) and float(dof.get("frost", 0.0)) > 0:             # frosted glass: what is seen through it is softened by a fixed amount, however far it is
        coc = coc + float(dof["frost"]) * 0.012 * W * _gauss(gm.astype(np.float32), max(2.0, W / 300.0))
    cmax = 0.022 * W                                                              # soft ceiling: even with the focus far away the near part is softened, never wiped out
    coc = cmax * np.tanh(coc / cmax)
    coc = _gauss(coc.astype(np.float32), max(2.0, W / 160.0))                        # no hard steps in the blur
    import cv2
    import lensblur
    ws = min(1.0, 1280.0 / W)                                                     # the blur is worked out at up to 1280 px wide, then laid over the full-size sharp picture
    sw, sh = max(8, int(round(W * ws))), max(8, int(round(H * ws)))
    near = (inv > (1.0 / zfoc))
    small = cv2.resize(rgb, (sw, sh), interpolation=cv2.INTER_AREA) if ws < 1 else rgb
    coc_s = (cv2.resize(coc.astype(np.float32), (sw, sh), interpolation=cv2.INTER_AREA) * ws) if ws < 1 else coc.astype(np.float32)
    near_s = cv2.resize(near.astype(np.uint8), (sw, sh), interpolation=cv2.INTER_NEAREST).astype(bool) if ws < 1 else near
    bl = lensblur.lens_blur(small, coc_s, near_s, blades=int(dof.get("blades", 7)), roundness=float(dof.get("round", 0.25)), rot=float(dof.get("rot", 0.0)),
                            highlight=float(dof.get("hl", 1.5)), edge=float(dof.get("edge", 0.15)), aniso=float(dof.get("aniso", 0.0)), shape=_bokeh_shape(dof.get("bokeh")), cat=float(dof.get("cat", 0.0)))
    if ws < 1:
        bl = cv2.resize(bl, (W, H), interpolation=cv2.INTER_CUBIC)
    m = np.clip(coc / 1.2, 0.0, 1.0)
    m = (m * m * (3 - 2 * m))[:, :, None]                                          # in focus stays the original, full-size sharp pixels
    out = np.clip(rgb * (1 - m) + bl * m, 0, 255).astype(np.uint8)
    res = QImage(np.ascontiguousarray(out).data, W, H, 3 * W, QImage.Format.Format_RGB888).copy()
    out_path = out_path or (os.path.splitext(img_path)[0] + "_dof.png")
    res.save(out_path, "PNG")
    _COC[out_path] = (img_path, coc.astype(np.float32))                           # Lens FX reads the same depth (blur circle) afterwards
    if len(_COC) > 4:
        _COC.pop(next(iter(_COC)))
    return out_path


def install(GenNode):
    """After a card makes a picture with DoF on and a depth map connected, the blurred copy is added to its history (the sharp one stays next to it)."""
    orig = GenNode.add_result

    def add_result(self, value):
        step1 = bool(getattr(self, "_two", None))                      # the first of two steps only fixes the camera angle: the blur is added to the final picture
        if not getattr(self, "_reapply", False):
            orig(self, value)
        try:
            dof = getattr(self, "dof", None)
            if step1:
                return
            if not (isinstance(value, str) and os.path.exists(value) and value.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) and not value.endswith(("_dof.png", "_fx.png"))):
                return
            cur, notes = value, []
            if dof and dof.get("lens") not in (None, "deep"):
                dp = _depth_path(self.canvas, self, value)
                out = apply_blur(value, dp, dof, mm=dof.get("mm") or shot_mm(self.canvas, self))
                if out:
                    orig(self, out)
                    cur = out
                    notes.append("Depth of field applied after the picture was made, from %s (%s)." % ("the depth map" if dp else "the picture's own depth", label(dof).replace("DoF ", "")))
            lfx = (dof or {}).get("lfx")
            if lfx and lfx.get("on"):
                import lensfx
                ent = _COC.get(cur)
                out = lensfx.apply_file(cur, lfx, os.path.splitext(value)[0] + "_fx.png", sharp_path=(ent[0] if ent else None), coc=(ent[1] if ent else None), dof=dof)
                orig(self, out)
                notes.append("Lens FX (bloom, glare, flare) added.")
            if notes:
                self.status.setText(" ".join(notes) + " The sharp picture is earlier in the history.")
        except Exception as ex:
            try:
                self.status.setText("Depth of field / Lens FX could not be applied: %s" % str(ex)[:120])
            except Exception:
                pass
    GenNode.add_result = add_result


def reapply(g):
    """Run the depth of field and Lens FX again on the card's latest sharp picture with the current settings: no new generation, no credits."""
    dof = getattr(g, "dof", None) or {}
    src = ""
    src = latest_sharp(g)
    if not src:
        return False
    g._reapply = True
    try:
        g.add_result(src)                                          # goes through the same after-generation step as a new picture (the sharp one is already in the history)
    finally:
        g._reapply = False
    return True
