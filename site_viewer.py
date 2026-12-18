"""Site viewer window: a 3D model placed on the real terrain and neighbours of a location; orbit to the view you want and send it to the canvas."""
import hashlib
import json
import math
import os

from PySide6.QtCore import QPointF, QTimer, Qt
from PySide6.QtGui import QBrush, QColor, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

import site_guide as S
import site_map as SM
import site_tour as ST
import viewer3d as V
from node_canvas import _Work

SIZES = {"1600 x 900 (16:9)": (1600, 900), "1920 x 1080 (16:9)": (1920, 1080), "1536 x 1024 (3:2)": (1536, 1024), "1200 x 1200 (square)": (1200, 1200), "1024 x 1536 (portrait)": (1024, 1536)}


AXES = (("x", (1, 0, 0), QColor(235, 75, 75)), ("y", (0, 1, 0), QColor(80, 200, 95)), ("z", (0, 0, 1), QColor(85, 135, 245)))


class Gizmo:
    """Mouse handling and the move/turn gizmo for a 3D picture widget: red = east-west, green = north-south, blue = up-down, the yellow square moves along the ground, the ring turns the model."""

    def gizmo_init(self, owner):
        self.o = owner
        self.setMinimumSize(560, 360)
        self.last = None
        self.grab = None
        self.hover = None
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    # ---- projection (same camera maths as the renderer)
    def _cam(self):
        cam = self.o.cam
        eye, r, u, fw = cam.basis()
        W, H = self.width(), self.height()
        return eye, r, u, fw, (W / 2.0) / math.tan(math.radians(cam.fov / 2.0)), W, H

    def proj(self, pt):
        eye, r, u, fw, f, W, H = self._cam()
        d = [pt[i] - eye[i] for i in range(3)]
        z = sum(d[i] * fw[i] for i in range(3))
        if z < 0.3:
            return None
        return (W / 2.0 + f * sum(d[i] * r[i] for i in range(3)) / z, H / 2.0 - f * sum(d[i] * u[i] for i in range(3)) / z)

    def ray_ground(self, pos, zc):
        eye, r, u, fw, f, W, H = self._cam()
        px, py = pos.x(), pos.y()
        d = [fw[i] + r[i] * (px - W / 2.0) / f - u[i] * (py - H / 2.0) / f for i in range(3)]
        if abs(d[2]) < 1e-6:
            return None
        t = (zc - eye[2]) / d[2]
        if t <= 0:
            return None
        return (eye[0] + d[0] * t, eye[1] + d[1] * t)

    def _geo(self):
        o = self.o.gizmo_origin()
        if o is None or self.o.stack.currentIndex() == 1:
            return None
        eye = self.o.cam.eye()
        L = max(1.0, math.dist(o, eye) * 0.13)
        return o, L

    def _hit(self, pos):
        g = self._geo()
        if g is None:
            return None
        o, L = g
        p0 = self.proj(o)
        if p0 is None:
            return None
        mx, my = pos.x(), pos.y()
        best = None
        for key, ax, _c in AXES:
            p1 = self.proj((o[0] + ax[0] * L, o[1] + ax[1] * L, o[2] + ax[2] * L))
            if p1 is None:
                continue
            vx, vy = p1[0] - p0[0], p1[1] - p0[1]
            ln2 = vx * vx + vy * vy
            if ln2 < 1:
                continue
            t = max(0.0, min(1.0, ((mx - p0[0]) * vx + (my - p0[1]) * vy) / ln2))
            d = math.hypot(mx - (p0[0] + vx * t), my - (p0[1] + vy * t))
            if d < 9 and (best is None or d < best[0]):
                best = (d, key)
        if best:
            return best[1]
        h = self.ray_ground(pos, o[2])
        if h is not None:
            dx, dy = h[0] - o[0], h[1] - o[1]
            if 0 <= dx <= L * 0.5 and 0 <= dy <= L * 0.5:
                return "plane"
            R = L * 1.35
            ring = [self.proj((o[0] + R * math.cos(a * math.pi / 24), o[1] + R * math.sin(a * math.pi / 24), o[2])) for a in range(48)]
            for i in range(48):
                a, b = ring[i], ring[(i + 1) % 48]
                if a is None or b is None:
                    continue
                vx, vy = b[0] - a[0], b[1] - a[1]
                ln2 = vx * vx + vy * vy or 1.0
                t = max(0.0, min(1.0, ((mx - a[0]) * vx + (my - a[1]) * vy) / ln2))
                if math.hypot(mx - (a[0] + vx * t), my - (a[1] + vy * t)) < 8:
                    return "ring"
        return None

    def _draw_gizmo(self, p, o, L):
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p0 = self.proj(o)
        if p0 is None:
            return
        act = self.grab["kind"] if self.grab else self.hover
        R = L * 1.35
        ring = [self.proj((o[0] + R * math.cos(a * math.pi / 24), o[1] + R * math.sin(a * math.pi / 24), o[2])) for a in range(48)]
        if all(q is not None for q in ring):
            p.setPen(QPen(QColor(255, 200, 40) if act == "ring" else QColor(235, 170, 30, 190), 3 if act == "ring" else 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolygon(QPolygonF([QPointF(*q) for q in ring]))
        sq = [self.proj((o[0] + dx * L * 0.5, o[1] + dy * L * 0.5, o[2])) for dx, dy in ((0, 0), (1, 0), (1, 1), (0, 1))]
        if all(q is not None for q in sq):
            p.setPen(QPen(QColor(255, 220, 60), 1))
            p.setBrush(QBrush(QColor(255, 220, 60, 150 if act == "plane" else 70)))
            p.drawPolygon(QPolygonF([QPointF(*q) for q in sq]))
        for key, ax, col in AXES:
            p1 = self.proj((o[0] + ax[0] * L, o[1] + ax[1] * L, o[2] + ax[2] * L))
            if p1 is None:
                continue
            c = col.lighter(150) if act == key else col
            p.setPen(QPen(c, 4 if act == key else 3))
            p.drawLine(QPointF(*p0), QPointF(*p1))
            vx, vy = p1[0] - p0[0], p1[1] - p0[1]
            ln = math.hypot(vx, vy) or 1.0
            ux, uy = vx / ln, vy / ln
            p.setBrush(QBrush(c))
            p.drawPolygon(QPolygonF([QPointF(p1[0] + ux * 11, p1[1] + uy * 11), QPointF(p1[0] - uy * 6, p1[1] + ux * 6), QPointF(p1[0] + uy * 6, p1[1] - ux * 6)]))
        p.setPen(QPen(QColor(255, 255, 255), 1))
        p.setBrush(QBrush(QColor(255, 255, 255)))
        p.drawEllipse(QPointF(*p0), 3.5, 3.5)

    # ---- mouse
    def mousePressEvent(self, e):
        pos = e.position()
        self.last = pos.toPoint()
        self.o.dragging = True
        if e.button() == Qt.MouseButton.LeftButton and not (e.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            kind = self._hit(pos)
            g = self._geo()
            if kind and g and self.o.active() is not None:
                o, L = g
                ob = self.o.active()
                grab = dict(kind=kind, o=o, L=L, start=pos, ox=ob["ox"], oy=ob["oy"], oz=ob["oz"], rot=ob["rot"])
                if kind in ("x", "y", "z"):
                    ax = dict((k, a) for k, a, _c in AXES)[kind]
                    p0, p1 = self.proj(o), self.proj((o[0] + ax[0] * L, o[1] + ax[1] * L, o[2] + ax[2] * L))
                    if p0 is None or p1 is None:
                        grab = None
                    else:
                        grab["v"] = (p1[0] - p0[0], p1[1] - p0[1])
                else:
                    h = self.ray_ground(pos, o[2])
                    if h is None:
                        grab = None
                    else:
                        grab["h0"] = h
                        grab["a0"] = math.atan2(h[1] - o[1], h[0] - o[0])
                self.grab = grab
                if grab:
                    self.o.gizmo_start()
                    self.setCursor(Qt.CursorShape.ClosedHandCursor)
        self.update()

    def mouseMoveEvent(self, e):
        pos = e.position()
        p = pos.toPoint()
        if self.grab:
            self._drag(pos)
            return
        if self.last is None:
            h = self._hit(pos)
            if h != self.hover:
                self.hover = h
                self.setCursor(Qt.CursorShape.PointingHandCursor if h else Qt.CursorShape.OpenHandCursor)
                self.update()
            return
        dx, dy = p.x() - self.last.x(), p.y() - self.last.y()
        self.last = p
        cam = self.o.cam
        if e.buttons() & Qt.MouseButton.LeftButton and not (e.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            cam.orbit(-dx * 0.4, dy * 0.3)
        else:
            k = cam.dist / 600.0
            cam.pan(-dx * k, dy * k)
        self.o.redraw()

    def _drag(self, pos):
        g = self.grab
        k = g["kind"]
        o, L = g["o"], g["L"]
        if k in ("x", "y", "z"):
            vx, vy = g["v"]
            ln = math.hypot(vx, vy) or 1.0
            d = ((pos.x() - g["start"].x()) * vx + (pos.y() - g["start"].y()) * vy) / ln / ln * L
            if k == "x":
                self.o.apply_xform(ox=g["ox"] + d)
            elif k == "y":
                self.o.apply_xform(oy=g["oy"] + d)
            else:
                self.o.apply_xform(oz=g["oz"] + d)
        else:
            h = self.ray_ground(pos, o[2])
            if h is None:
                return
            if k == "plane":
                self.o.apply_xform(ox=g["ox"] + h[0] - g["h0"][0], oy=g["oy"] + h[1] - g["h0"][1])
            else:
                d = math.degrees(math.atan2(h[1] - o[1], h[0] - o[0]) - g["a0"])
                r = (g["rot"] - d + 180.0) % 360.0 - 180.0
                self.o.apply_xform(rot=r)

    def mouseReleaseEvent(self, e):
        self.last = None
        if self.grab:
            self.grab = None
            self.o.gizmo_done()
        self.o.dragging = False
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.o.redraw()
        self.update()

    def wheelEvent(self, e):
        dy = e.angleDelta().y() or e.pixelDelta().y()
        if not dy:
            return
        self.o.cam.zoom(0.88 if dy > 0 else 1 / 0.88)
        self.o.redraw()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.o.redraw()


class View(Gizmo, QWidget):
    """The software-drawn 3D picture."""

    def __init__(self, owner):
        QWidget.__init__(self)
        self.gizmo_init(owner)
        self.pix = None

    def setPixmap(self, pm):
        self.pix = pm
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#1b1b1b"))
        if self.pix is not None:
            p.drawPixmap(0, 0, self.pix)
        g = self._geo()
        if g is not None:
            self._draw_gizmo(p, *g)
        p.end()


def poly_area_(pts):
    return SM.poly_area(pts)


class SiteViewer(QDialog):
    def __init__(self, canvas):
        super().__init__(canvas.window())
        self.c = canvas
        self.setWindowTitle("Site viewer")
        self.resize(1240, 760)
        self.cam = V.Camera()
        self.objs = []                          # imported models: dicts with name, kind (building / terrain), mesh, hull, scale, rot, ox, oy, oz, cut, placed
        self.cur = -1
        self.origin = None                      # shared origin: the first model sets it, so a building and a terrain exported from the same project keep their relative position
        self._tmesh, self._tsig, self._bd = None, None, {}
        self._gz = None
        self.glview = None
        self.stand_ll = []                      # the stand's corners as (latitude, longitude)
        self.front_idx = None
        self._pending = None                    # a placement waiting for the site to finish loading
        self.site = None                        # dict: lat, lon, terrain, buildings, backdrop
        self.dragging = False
        self.state_path = os.path.join(S.cache_dir("viewer"), "state.json")
        st = {}
        try:
            with open(self.state_path, encoding="utf-8") as f:
                st = json.load(f)
        except Exception:
            pass
        self._gpu_trying = False
        self.ai_style = st.get("ai_style")
        self._tour_seen = bool(st.get("tour_seen"))
        self._style_idx = st.get("style", 1)
        self._gpu_want = bool(st.get("gpu")) and not st.get("gpu_trying")          # a crash while starting the card last time switches it off for good
        self.stand_ll = [tuple(x) for x in st.get("stand_ll", [])]
        self.front_idx = st.get("front")
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._paint)
        row = QHBoxLayout(self)
        self.view = View(self)
        self.map = SM.MapView(self._map_changed)
        self.stack = QStackedWidget()
        self.stack.addWidget(self.view)
        self.stack.addWidget(self.map)
        left = QVBoxLayout()
        tabs = QHBoxLayout()
        self.tab3d, self.tabmap = QPushButton("3D view"), QPushButton("Site map (mark the stand)")
        for b_ in (self.tab3d, self.tabmap):
            b_.setCheckable(True)
        self.tab3d.setChecked(True)
        self.tab3d.clicked.connect(lambda: self._show("3d"))
        self.tabmap.clicked.connect(lambda: self._show("map"))
        tabs.addWidget(self.tab3d)
        tabs.addWidget(self.tabmap)
        self.tools = QWidget()
        tl = QHBoxLayout(self.tools)
        tl.setContentsMargins(0, 0, 0, 0)
        self.tool_btns = {}
        for key, lab, tip in (("move", "Move map", "Drag to move the map, wheel to zoom."), ("erf", "Official stand", "Click a stand (the purple dashed outlines are the registered erven from the Surveyor General, the data CapeFarmMapper shows) to use its exact surveyed boundary. Western Cape only."),
                              ("spot", "Mark the spot", "Click where the building stands."),
                              ("stand", "Draw the stand", "Click each corner of the stand in order. Click the first corner again (or double-click) to finish. Right-click removes the last corner. Compare the side lengths and area with your title deed or survey."),
                              ("front", "Street side", "After the stand is drawn: click the side that faces the street, so the building is turned to face it.")):
            b_ = QPushButton(lab)
            b_.setCheckable(True)
            b_.setToolTip(tip)
            b_.clicked.connect(lambda _=False, k=key: self._tool(k))
            tl.addWidget(b_)
            self.tool_btns[key] = b_
        clr = QPushButton("Clear")
        clr.clicked.connect(lambda: (self.map.clear_stand(), self._tool("move")))
        tl.addWidget(clr)
        tl.addStretch(1)
        self.tool_btns["move"].setChecked(True)
        self.tools.setVisible(False)
        left.addLayout(tabs)
        left.addWidget(self.tools)
        left.addWidget(self.stack, 1)
        row.addLayout(left, 1)
        side = QWidget()
        v = QVBoxLayout(side)
        v.setContentsMargins(4, 4, 10, 8)
        v.setSpacing(12)

        how = QPushButton("How to use the Site viewer (step by step)")
        how.setToolTip("An illustrated walk through: place, stand, models, neighbours, gizmo, capture and Match angle.")
        how.clicked.connect(lambda: self.show_tour(True))
        v.addWidget(how)
        form = self._step(v, 1, "Find the place")
        self.loc = QLineEdit(st.get("loc", ""))
        self.loc.setPlaceholderText("Coordinates, a Google Maps link or a place name")
        form.addRow("Where it stands", self.loc)
        self.half = QDoubleSpinBox()
        self.half.setRange(150, 1500)
        self.half.setDecimals(0)
        self.half.setSuffix(" m")
        self.half.setValue(st.get("half", 400))
        self.half.setToolTip("How far around the building the ground and neighbours are built.")
        form.addRow("Ground around it", self.half)
        self.load_btn = QPushButton("Load the site")
        self.load_btn.clicked.connect(self.load_site)
        self.map_btn = QPushButton("Show the map (to mark the stand first)")
        self.map_btn.setToolTip("Shows the ground, contour lines, roads and buildings around the place, so you can mark exactly where the stand is and place the building on it.")
        self.map_btn.clicked.connect(self.show_map)
        form.addRow(self.map_btn)
        self.stand_lbl = QLabel("Stand: not marked yet.")
        self.stand_lbl.setWordWrap(True)
        form.addRow(self.stand_lbl)
        self.use_btn = QPushButton("Place the building on this stand")
        self.use_btn.setToolTip("Builds the 3D site around the marked stand, puts the building in the middle of it, turns it to face the street side, and outlines the boundary on the ground.")
        self.use_btn.clicked.connect(self.use_stand)
        self.use_btn.setEnabled(False)
        form.addRow(self.use_btn)
        form.addRow(self.load_btn)
        import aerial_site
        aerial = QPushButton("Aerial environment…")
        aerial.clicked.connect(lambda: aerial_site.open_dialog(self))
        form.addRow(aerial)
        flight = QPushButton("Drone approach…")
        flight.clicked.connect(lambda: aerial_site.open_dialog(self, True))
        form.addRow(flight)
        form = self._step(v, 2, "Add your building")
        mr = QHBoxLayout()
        self.open_btn = QPushButton("Open building...")
        self.open_btn.setToolTip("OBJ (with its .mtl and textures), 3DS, GLB/glTF, STL or PLY. ArchiCAD: in the 3D window, File > Save as > Wavefront (.obj) or 3D Studio (.3ds). 3ds Max / Houdini: export glTF (.glb) or OBJ.")
        self.open_btn.clicked.connect(lambda: self.open_model("building"))
        self.open_t_btn = QPushButton("Open your own terrain...")
        self.open_t_btn.setToolTip("A ground / site model you made (for example the terrain mesh exported from ArchiCAD). It replaces the map ground where it lies. Export it from the same project as the building and the two keep their relative position.")
        self.open_t_btn.clicked.connect(lambda: self.open_model("terrain"))
        mr.addWidget(self.open_btn)
        mr.addWidget(self.open_t_btn)
        form.addRow(mr)
        self.model_lbl = QLabel("No model yet. Use Open building (ArchiCAD: 3D window > File > Save as > Wavefront .obj or 3D Studio .3ds).")
        self.model_lbl.setWordWrap(True)
        form.addRow(self.model_lbl)
        orow = QHBoxLayout()
        self.obj_box = QComboBox()
        self.obj_box.currentIndexChanged.connect(self._select_obj)
        self.rm_btn = QPushButton("Remove")
        self.rm_btn.clicked.connect(self.remove_obj)
        orow.addWidget(self.obj_box, 1)
        orow.addWidget(self.rm_btn)
        form.addRow("Selected model", orow)
        self.cut_cb = QCheckBox("Cut a hole in the map ground under it")
        self.cut_cb.setToolTip("Removes the OpenStreetMap ground where this model lies (its outline plus a small margin), so your own terrain or the building's own ground shows instead. Turns on by itself for terrain models.")
        self.cut_cb.toggled.connect(self._cut_toggled)
        form.addRow(self.cut_cb)
        self.stand_cut_cb = QCheckBox("Cut a hole in the map ground inside the stand")
        self.stand_cut_cb.toggled.connect(lambda _=False: (self._reset_ground(), self.redraw()))
        form.addRow(self.stand_cut_cb)
        self.up_box = QComboBox()
        self.up_box.addItems(["Z is up (ArchiCAD, 3ds Max)", "Y is up (some OBJ files)"])
        self.up_box.setToolTip("If the opened model lies on its side, pick the other one and open it again.")
        form.addRow("Model's up direction", self.up_box)
        form = self._step(v, 3, "Place the building", wrap=False)
        self.scale = self._spin(0.001, 1000, 3, 1.0, "", "Extra scale. 1 = as loaded (units are guessed: millimetre models are scaled to metres).")
        form.addRow("Scale", self.scale)
        self.rot = self._spin(-180, 180, 0, 0, " deg", "Turns the building about its vertical axis. 0 = the model's own north (its +Y) points to true north.")
        form.addRow("Turn (true north)", self.rot)
        self.ox = self._spin(-3000, 3000, 2, 0, " m", "Move the building east (+) or west (-).")
        form.addRow("Move east", self.ox)
        self.oy = self._spin(-3000, 3000, 2, 0, " m", "Move the building north (+) or south (-).")
        form.addRow("Move north", self.oy)
        self.oz = self._spin(-3000, 3000, 2, 0, " m", "Up (+) or down (-). Pushing it down sinks it into the slope.")
        form.addRow("Height", self.oz)
        gr = QHBoxLayout()
        self.drop_btn = QPushButton("Drop onto ground")
        self.drop_btn.setToolTip("Puts the lowest point of the model on the ground at the building spot.")
        self.drop_btn.clicked.connect(self.drop)
        self.sink_btn = QPushButton("Sink 0.3 m")
        self.sink_btn.clicked.connect(lambda: (self.oz.setValue(self.oz.value() - 0.3), None))
        gr.addWidget(self.drop_btn)
        gr.addWidget(self.sink_btn)
        form.addRow(gr)
        form = self._step(v, 4, "Set the view")
        self.fov = self._spin(20, 120, 0, 60, " deg", "Field of view of the camera.")
        self.fov.valueChanged.connect(lambda x: (setattr(self.cam, "fov", x), self.redraw()))
        form.addRow("Field of view", self.fov)
        self.eye_btn = QPushButton("Eye level view")
        self.eye_btn.setToolTip("Drops the camera to about 1.6 m above the ground and levels it.")
        self.eye_btn.clicked.connect(self.eye_level)
        form.addRow(self.eye_btn)
        self.look_box = QComboBox()
        self.look_box.addItems(["ArchiCAD look (white sky, true to the model)", "Natural sky and ground"])
        self.look_box.setToolTip("ArchiCAD look draws the model with its own materials and textures on a plain white sky, like the 3D window it was exported from.")
        self.look_box.currentIndexChanged.connect(lambda _=0: self.redraw())
        form.addRow("Look", self.look_box)
        self.ground_cb = QCheckBox("Show the map ground (OpenStreetMap terrain)")
        self.ground_cb.setChecked(True)
        self.clip_cb = QCheckBox("Hide the part of a building below the map ground")
        for cb in (self.ground_cb, self.clip_cb):
            cb.toggled.connect(lambda _=False: self.redraw())
        form.addRow(self.ground_cb)
        form.addRow(self.clip_cb)
        self.gpu_cb = QCheckBox("Use the graphics card (faster)")
        self.gpu_cb.setToolTip("Draws the 3D view on your graphics card: much smoother with big models and textures. If the card or its driver cannot do it, the viewer goes back to the normal view by itself.")
        self.gpu_cb.setChecked(False)
        self.gpu_cb.toggled.connect(self._gpu_toggled)
        form.addRow(self.gpu_cb)
        form = self._step(v, 5, "Neighbours and background")
        self.style_box = QComboBox()
        self.style_box.addItems(["Plain grey blocks", "South African", "Mediterranean", "Northern European", "Flat-roofed modern", "From the place (AI)"])
        self.style_box.setCurrentIndex(max(0, min(5, int(self._style_idx))))
        self.style_box.setToolTip("How the neighbouring buildings are drawn: with roofs, windows and doors in a regional style, or as plain blocks.")
        self.style_box.currentIndexChanged.connect(lambda _=0: (self._rebuild_neighbours(), self.save_state()))
        form.addRow("Neighbour style", self.style_box)
        self.style_btn = QPushButton("Read this area's style (AI)")
        self.style_btn.setToolTip("Asks the AI what the buildings around this place usually look like (roof shape and colour, walls, windows) from the place name and the mapped buildings, and applies it to the neighbours.")
        self.style_btn.clicked.connect(self.read_style)
        form.addRow(self.style_btn)
        self.show_n = QCheckBox("Neighbouring buildings")
        self.show_n.setChecked(True)
        self.show_m = QCheckBox("Real hills and mountains")
        self.show_m.setChecked(False)
        for cb in (self.show_n, self.show_m):
            cb.toggled.connect(lambda _=False: self.redraw())
        sr = QHBoxLayout()
        sr.addWidget(self.show_n)
        sr.addWidget(self.show_m)
        form.addRow(sr)
        form = self._step(v, 6, "Capture and generate")
        self.size_box = QComboBox()
        self.size_box.addItems(list(SIZES))
        form.addRow("Capture size", self.size_box)
        self.info = QLabel("Drag to orbit, Shift+drag or right-drag to pan, wheel to zoom. Drag the arrows, square and ring on the model to move and turn it.")
        self.info.setWordWrap(True)
        v.addWidget(self.info)
        self.cap_btn = QPushButton("Capture view to the canvas")
        self.cap_btn.clicked.connect(lambda: self.capture(False))
        self.capg_btn = QPushButton("Capture view + site guide")
        self.capg_btn.setToolTip("Also makes the matching site guide (real mountains and neighbours) from this exact camera, and connects it to the Match angle card.")
        self.capg_btn.clicked.connect(lambda: self.capture(True))
        self.send_btn = QPushButton("Send to image generator")
        self.send_btn.setToolTip("Captures this view with its depth map and site guide, and sets up an Assistant (it writes the prompt from them) wired into an Image Generator on the canvas. Press Run on the generator when ready.")
        self.send_btn.clicked.connect(self.send_to_generator)
        form.addRow(self.cap_btn)
        form.addRow(self.capg_btn)
        form.addRow(self.send_btn)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        v.addWidget(self.status)
        cr = QLabel("Terrain: Mapzen / AWS Terrain Tiles. Buildings: (c) OpenStreetMap contributors (ODbL).")
        cr.setWordWrap(True)
        v.addWidget(cr)
        v.addStretch(1)
        sc = QScrollArea()
        sc.setWidget(side)
        sc.setWidgetResizable(True)
        sc.setFixedWidth(480)
        sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sc.setFrameShape(QScrollArea.Shape.NoFrame)
        row.addWidget(sc)
        for w in (self.scale, self.rot, self.ox, self.oy, self.oz):
            w.valueChanged.connect(self._spin_changed)
        self.cam.fov = self.fov.value()
        self.eye_level()
        if not self._tour_seen:
            QTimer.singleShot(700, lambda: self.show_tour(False))
        if self._gpu_want:
            QTimer.singleShot(500, lambda: self.gpu_cb.setChecked(True))

    def _step(self, v, n, title, wrap=True):
        """One numbered section of the side panel, in the same card style as the rest of the app; labels sit above long fields so nothing is cut off."""
        g = QGroupBox("Step %d   %s" % (n, title))
        g.setObjectName("xaGroup")
        f = QFormLayout(g)
        f.setContentsMargins(14, 10, 14, 12)
        f.setSpacing(8)
        f.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        f.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapAllRows if wrap else QFormLayout.RowWrapPolicy.DontWrapRows)
        f.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        v.addWidget(g)
        return f

    def _spin(self, lo, hi, dec, val, suf, tip):
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setDecimals(dec)
        s.setSuffix(suf)
        s.setValue(val)
        s.setToolTip(tip)
        s.setKeyboardTracking(False)
        return s

    # ---- the site map and the stand
    def _show(self, which):
        self.stack.setCurrentIndex(1 if which == "map" else (2 if self._gpu_active() else 0))
        self.tab3d.setChecked(which != "map")
        self.tabmap.setChecked(which == "map")
        self.tools.setVisible(which == "map")
        if which == "3d":
            self.redraw()

    def _tool(self, key):
        self.map.mode = key
        for k, b_ in self.tool_btns.items():
            b_.setChecked(k == key)
        self.map.setCursor(Qt.CursorShape.CrossCursor if key in ("spot", "stand", "front", "erf") else Qt.CursorShape.ArrowCursor)

    def _map_changed(self):
        m = self.map
        for k, b_ in self.tool_btns.items():
            b_.setChecked(k == m.mode)
        if m.closed and len(m.stand) >= 3:
            sides = ", ".join("%.2f" % math.hypot(m.stand[(i + 1) % len(m.stand)][0] - m.stand[i][0], m.stand[(i + 1) % len(m.stand)][1] - m.stand[i][1]) for i in range(len(m.stand)))
            self.stand_lbl.setText("Stand: %s m². Sides (m): %s.%s Compare with your title deed." % (format(round(SM.poly_area(m.stand)), ","), sides, "" if m.front is not None else " Pick the street side."))
        elif m.stand:
            self.stand_lbl.setText("Stand: %d corner(s) so far. Click the first corner again, or double-click, to finish." % len(m.stand))
        elif m.spot is not None:
            self.stand_lbl.setText("Spot marked. Press Place the building to build the site around it.")
        else:
            self.stand_lbl.setText("Stand: not marked yet.")
        self.use_btn.setEnabled(m.target() is not None and self.map.data is not None)

    def show_map(self):
        text = self.loc.text().strip()
        if not text:
            self.status.setText("Type or paste where the stand is (a place name is fine to start with).")
            return
        self.save_state()
        self.map_btn.setEnabled(False)

        def work(prog):
            pos = S.parse_location(text)
            if pos is None:
                prog("Looking up the place...")
                lat, lon, _n = S.geocode(text)
            else:
                lat, lon = pos
            return SM.build_map(lat, lon, 350.0, 7.0, prog)
        th = _Work(work, self.c)
        th.progress.connect(self.status.setText)

        def fin(res, err):
            self.c._threads = [t for t in self.c._threads if t.isRunning()]
            self.map_btn.setEnabled(True)
            if err or not res:
                self.status.setText(str(err or "Could not make the map.")[:300])
                return
            self.map.set_data(res)
            self.map_origin = (res["lat"], res["lon"])
            if len(self.stand_ll) >= 3:                                     # the stand marked last time, if it is on this map
                loc = [S.to_local(res["lat"], res["lon"], la, lo) for la, lo in self.stand_ll]
                if all(abs(x) < res["half"] * 1.2 and abs(y) < res["half"] * 1.2 for x, y in loc):
                    self.map.stand, self.map.closed, self.map.front = loc, True, self.front_idx
            official = None
            if not self.map.closed:                                         # the stand that holds the typed spot, from the official cadastre
                official = self.map.erf_at((0.0, 0.0))
                if official is not None:
                    self.map.use_erf(official)
            self._show("map")
            self._tool("stand" if not self.map.closed else "move")
            self._map_changed()
            if official is not None:
                self.status.setText("Map ready. Official boundary of erf %s (%s m², Surveyor General) is marked in red; click \"Official stand\" and another purple outline to use a different one, then \"Use this stand\"." % (official.get("erf"), format(round(official.get("area") or poly_area_(official["pts"])), ",")) + ((" " + res["warn"]) if res["warn"] else ""))
            else:
                self.status.setText("Map ready. " + ("Click a purple outline (\"Official stand\") for its exact surveyed boundary, or draw the stand: click each corner, then the first corner again to finish." if res.get("erven") else "Draw the stand: click each corner, then the first corner again to finish.") + ((" " + res["warn"]) if res["warn"] else ""))
            self.map.fit()
        th.done.connect(fin)
        th.finished.connect(th.deleteLater)
        self.c._threads.append(th)
        th.start()

    def use_stand(self):
        m = self.map
        t = m.target()
        if t is None or not self.map.data:
            return
        lat0, lon0 = self.map_origin
        b, d = S.bearing_dist(t[0], t[1])
        lat, lon = S.dest(lat0, lon0, b, d) if d > 0.001 else (lat0, lon0)
        self.stand_ll = [S.dest(lat0, lon0, *S.bearing_dist(x, y)) if math.hypot(x, y) > 0.001 else (lat0, lon0) for x, y in m.stand] if m.closed and len(m.stand) >= 3 else []
        self.front_idx = m.front if m.closed else None
        self._pending = ("place", m.front_rotation() if m.closed else None)
        self.loc.setText("%.6f, %.6f" % (lat, lon))
        self.load_site()

    # ---- site and model
    def save_state(self):
        try:
            with open(self.state_path, "w", encoding="utf-8") as f:
                json.dump({"loc": self.loc.text(), "half": self.half.value(), "stand_ll": self.stand_ll, "front": self.front_idx, "gpu": bool(self.gpu_cb.isChecked()), "gpu_trying": self._gpu_trying, "style": self.style_box.currentIndex(), "ai_style": self.ai_style, "tour_seen": self._tour_seen}, f)
        except Exception:
            pass

    def load_site(self):
        text = self.loc.text().strip()
        if not text:
            self.status.setText("Type or paste where the building stands.")
            return
        self.save_state()
        half = self.half.value()
        stand = list(self.stand_ll)
        style = self._style()
        self.load_btn.setEnabled(False)

        def work(prog):
            pos = S.parse_location(text)
            if pos is None:
                prog("Looking up the place...")
                lat, lon, _n = S.geocode(text)
            else:
                lat, lon = pos
            prog("Building the terrain...")
            tmesh, z0, grid = V.terrain_mesh(lat, lon, half=half, step=max(8.0, half / 40.0))
            bv, nb, warn, bl = ([], [], []), 0, "", []
            try:
                prog("Reading the neighbouring buildings...")
                bl = S.prepare_buildings(S.fetch_buildings(lat, lon, int(min(half, 600))), lat, lon, lat, lon, S.Terrain(), stand)
                bv, nb = V.building_meshes(bl, lat, lon, z0, style), len(bl)
            except Exception as ex:
                warn = " Neighbours could not be read (%s)." % str(ex)[:90]
            prog("Working out the hills and mountains...")
            try:
                prof = V.skyline_360(lat, lon, z0 + 1.6, 30.0, 1.0)
            except Exception:
                prof = []
            try:
                layers = V.skyline_layers(lat, lon, z0 + 1.6)
            except Exception:
                layers = []
            outline = V.outline_mesh([S.to_local(lat, lon, la, lo) for la, lo in stand], grid) if len(stand) >= 3 else ([], [], [])
            return dict(lat=lat, lon=lon, terrain=tmesh, buildings=bv, bl=bl, profile=prof, layers=layers, z0=z0, warn=warn, grid=grid, nbld=nb, outline=outline)

        th = _Work(work, self.c)
        th.progress.connect(self.status.setText)

        def fin(res, err):
            self.c._threads = [t for t in self.c._threads if t.isRunning()]
            self.load_btn.setEnabled(True)
            if err or not res:
                self.status.setText(str(err or "Could not load the site.")[:300])
                return
            self.site = res
            self._bd = {}
            self._reset_ground()
            if self._pending is not None:                                  # the building goes on the marked stand
                rot = self._pending[1]
                self._pending = None
                b_ = self._building()
                if b_ is not None:
                    b_["ox"], b_["oy"] = 0.0, 0.0
                    if rot is not None:
                        b_["rot"] = round(rot, 1)
                    self.cur = self.objs.index(b_)
                    self._fill_fields()
                    self._place_obj(b_)
                    self._fit_camera()
                if self.stand_ll and any(o_["kind"] == "terrain" for o_ in self.objs):
                    self.stand_cut_cb.setChecked(True)
                self._show("3d")
            self._place_all()
            self._lift_neighbours()
            self.status.setText("Site loaded: %d terrain triangles, %d neighbouring buildings.%s%s" % (len(res["terrain"][1]), res["nbld"], res["warn"], " The stand's boundary is outlined in red." if len(res["outline"][1]) else ""))
            self.redraw()
        th.done.connect(fin)
        th.finished.connect(th.deleteLater)
        self.c._threads.append(th)
        th.start()

    # ---- the imported models (a building, your own terrain, ...)
    def active(self):
        return self.objs[self.cur] if 0 <= self.cur < len(self.objs) else None

    def _building(self):
        act = self.active()
        if act is not None and act["kind"] == "building":
            return act
        return next((o for o in self.objs if o["kind"] == "building"), None)

    def open_model(self, kind="building"):
        fp, _ = QFileDialog.getOpenFileName(self, "Open your terrain model" if kind == "terrain" else "Open the building model", os.path.expanduser("~"), "3D models (*.obj *.3ds *.glb *.gltf *.stl *.ply *.ifc);;All files (*.*)")
        if not fp:
            return
        self.status.setText("Reading the model...")
        for b_ in (self.open_btn, self.open_t_btn):
            b_.setEnabled(False)
        yup = self.up_box.currentIndex() == 1
        th = _Work(lambda prog: V.load_mesh(fp, yup, prog), self.c)
        th.progress.connect(self.status.setText)

        def fin(res, err):
            self.c._threads = [t for t in self.c._threads if t.isRunning()]
            for b_ in (self.open_btn, self.open_t_btn):
                b_.setEnabled(True)
            if err or not res:
                self.status.setText(str(err or "Could not read that model.")[:400])
                return
            mesh, info = res
            self._add_object(mesh, os.path.basename(fp), kind, info)
            self.status.setText("")
        th.done.connect(fin)
        th.finished.connect(th.deleteLater)
        self.c._threads.append(th)
        th.start()

    def _add_object(self, mesh, name, kind, info=""):
        m = V.as_mesh(mesh)
        if self.origin is None:
            xs, ys = [p[0] for p in m.v], [p[1] for p in m.v]
            self.origin = ((max(xs) + min(xs)) / 2.0, (max(ys) + min(ys)) / 2.0, min(p[2] for p in m.v))
        ox, oy, oz = self.origin
        m = m.moved([(x - ox, y - oy, z - oz) for x, y, z in m.v])
        step = max(1, len(m.v) // 4000)
        hull = V.hull([(p[0], p[1]) for p in m.v[::step]])
        stand_cut = kind == "terrain" and len(self.stand_ll) >= 3
        o = dict(name=name, kind=kind, mesh=m, hull=hull, scale=1.0, rot=0.0, ox=0.0, oy=0.0, oz=0.0, cut=(kind == "terrain" and not stand_cut), placed=None)
        if stand_cut:
            self.stand_cut_cb.setChecked(True)
        self.objs.append(o)
        self.cur = len(self.objs) - 1
        self._refresh_combo()
        self._fill_fields()
        self._place_obj(o)
        self.model_lbl.setText("%s: %s" % (name, info))
        if kind == "building" and len([x for x in self.objs if x["kind"] == "building"]) == 1:
            self._fit_camera()
        self._reset_ground()
        self.redraw()

    def _refresh_combo(self):
        self.obj_box.blockSignals(True)
        self.obj_box.clear()
        for o in self.objs:
            self.obj_box.addItem(("Building: " if o["kind"] == "building" else "Terrain: ") + o["name"])
        self.obj_box.setCurrentIndex(self.cur)
        self.obj_box.blockSignals(False)

    def _select_obj(self, i):
        if 0 <= i < len(self.objs):
            self.cur = i
            self._fill_fields()
            self.redraw()

    def remove_obj(self):
        if self.active() is None:
            return
        del self.objs[self.cur]
        self.cur = min(self.cur, len(self.objs) - 1)
        if not self.objs:
            self.origin = None
            self.model_lbl.setText("No model yet.")
        self._refresh_combo()
        self._fill_fields()
        self._reset_ground()
        self.redraw()

    def _fill_fields(self):
        o = self.active()
        for w, k in ((self.scale, "scale"), (self.rot, "rot"), (self.ox, "ox"), (self.oy, "oy"), (self.oz, "oz")):
            w.blockSignals(True)
            if o is not None:
                w.setValue(o[k])
            w.blockSignals(False)
        self.cut_cb.blockSignals(True)
        self.cut_cb.setChecked(bool(o and o["cut"]))
        self.cut_cb.setEnabled(o is not None)
        self.cut_cb.blockSignals(False)

    def _spin_changed(self, _=0):
        o = self.active()
        if o is None:
            return
        o["scale"], o["rot"], o["ox"], o["oy"], o["oz"] = self.scale.value(), self.rot.value(), self.ox.value(), self.oy.value(), self.oz.value()
        self._place_obj(o)
        self.redraw()

    def _cut_toggled(self, on):
        o = self.active()
        if o is not None:
            o["cut"] = bool(on)
            self._reset_ground()
            self.redraw()

    def apply_xform(self, ox=None, oy=None, oz=None, rot=None):
        """Called by the gizmo while dragging."""
        o = self.active()
        if o is None:
            return
        for k, v in (("ox", ox), ("oy", oy), ("oz", oz), ("rot", rot)):
            if v is not None:
                o[k] = v
        self._fill_fields_xform(o)
        self._place_obj(o)
        self.redraw()

    def _fill_fields_xform(self, o):
        for w, k in ((self.rot, "rot"), (self.ox, "ox"), (self.oy, "oy"), (self.oz, "oz")):
            w.blockSignals(True)
            w.setValue(round(o[k], 2))
            w.blockSignals(False)

    def gizmo_start(self):
        self._gz = True

    def gizmo_done(self):
        self._gz = None
        self._reset_ground()
        o = self.active()
        if o is not None and o["kind"] == "terrain":
            self._lift_neighbours()

    def gizmo_origin(self):
        o = self.active()
        if o is None:
            return None
        return (o["ox"], o["oy"], o["oz"])

    def drop(self):
        o = self.active()
        if o is not None:
            elevation = V.ground_at(self.site["grid"], o["ox"], o["oy"]) if self.site and o["kind"] == "building" else 0.0
            o["oz"] = round(elevation - V.min_z(o["mesh"]) * o["scale"], 2)
            self._fill_fields()
            self._place_obj(o)
        self.redraw()

    def _place_obj(self, o):
        o["placed"] = None if self._gpu_active() else V.transform(o["mesh"], -o["rot"], (o["ox"], o["oy"], o["oz"]), o["scale"])
        if o["kind"] == "terrain" and not self.dragging:
            self._lift_neighbours()

    def _place_obj_now(self, o):
        o["placed"] = V.transform(o["mesh"], -o["rot"], (o["ox"], o["oy"], o["oz"]), o["scale"])

    def _place_all(self):
        for o in self.objs:
            self._place_obj(o)

    def _holes(self):
        hs = []
        for o in self.objs:
            if o["cut"] and len(o["hull"]) >= 3:
                a = math.radians(-o["rot"])
                co, si = math.cos(a), math.sin(a)
                pts = [((x * co - y * si) * o["scale"] + o["ox"], (x * si + y * co) * o["scale"] + o["oy"]) for x, y in o["hull"]]
                hs.append(V.hull(pts, 1.5))
        if self.stand_cut_cb.isChecked() and self.site and len(self.stand_ll) >= 3:
            hs.append([S.to_local(self.site["lat"], self.site["lon"], la, lo) for la, lo in self.stand_ll])
        return [h for h in hs if len(h) >= 3]

    def _reset_ground(self):
        self._tsig = None

    def _terrain_part(self):
        holes = self._holes()
        if not holes:
            return self.site["terrain"]
        sig = tuple(tuple((round(x, 1), round(y, 1)) for x, y in h) for h in holes)
        if sig != self._tsig and not (self.dragging and self._tmesh is not None):
            self._tmesh = V.terrain_from_grid(self.site["grid"], holes)
            if "aerial" in self.site:
                import aerial_site
                self._tmesh = aerial_site.drape(self._tmesh, self.site["aerial"], self.site["grid"][0][-1])
            self._tsig = sig
        return self._tmesh

    def _fit_camera(self):
        o = self._building() or self.active()
        if o is None:
            return
        size = V.max_dim(o["mesh"]) * o["scale"]
        self.cam.target = (o["ox"], o["oy"], o["oz"] + size * 0.15)
        self.cam.dist = max(12.0, size * 2.6)
        self.cam.pitch = 12.0
        self.redraw()

    def eye_level(self):
        self.cam.pitch = 2.0
        o = self._building() or self.active()
        self.cam.target = ((o["ox"], o["oy"], o["oz"] + 1.6) if o is not None else (0.0, 0.0, 1.6))
        self.cam.dist = max(self.cam.dist, 30.0)
        self.redraw()

    # ---- drawing
    def _parts(self):
        parts = []
        if self.site:
            if self.ground_cb.isChecked():
                parts.append((self._terrain_part(), "terrain"))
                if "shrubs" in self.site and self.site["shrubs"].f:
                    parts.append((self.site["shrubs"], "solid"))
            if len(self.site.get("outline", ([], [], []))[1]):
                parts.append((self.site["outline"], "solid"))
            if self.show_n.isChecked() and len(self.site["buildings"][1]):
                parts.append((self.site["buildings"], "solid"))
        for o in self.objs:
            if o["placed"] is None:
                self._place_obj_now(o)
            if o["kind"] == "terrain":
                parts.append((o["placed"], "ground"))
            elif self.clip_cb.isChecked() and self.site:
                parts.append((o["placed"], "solid", V.ground_at(self.site["grid"], o["ox"], o["oy"])))
            else:
                parts.append((o["placed"], "solid"))
        return parts

    def show_tour(self, manual):
        def closed(skip):
            self._tour_seen = bool(skip) or self._tour_seen
            self.save_state()
        d = ST.TourDialog(self, closed)
        d.show()
        self._tour = d

    # ---- neighbour style
    def _style(self):
        i = self.style_box.currentIndex() if hasattr(self, "style_box") else 1
        if i == 0:
            return None
        if i == 5:
            return self.ai_style_dict()
        return V.STYLES[("za", "med", "north", "flat")[i - 1]]

    def ai_style_dict(self):
        a = self.ai_style
        if not a:
            return None
        base = dict(V.STYLES["za"])
        try:
            if a.get("shape") in ("gable", "hip", "flat"):
                base["shape"] = a["shape"]
            base["pitch"] = max(0, min(60, float(a.get("pitch", base["pitch"]))))
            w = [V._rgb(x) for x in a.get("walls", [])]
            r = [V._rgb(x) for x in a.get("roofs", [])]
            base["walls"] = [c for c in w if c] or base["walls"]
            base["roofs"] = [c for c in r if c] or base["roofs"]
            base["frame"] = V._rgb(a.get("frame"), base["frame"])
            base["door"] = V._rgb(a.get("door"), base["door"])
            base["win_w"] = max(0.5, min(3.0, float(a.get("window_width", base["win_w"]))))
            base["win_h"] = max(0.6, min(2.4, float(a.get("window_height", base["win_h"]))))
            base["notes"] = str(a.get("notes", ""))[:400] or base["notes"]
            nt = base["notes"].lower()
            base["roof_mat"] = "tile" if "tile" in nt else ("slate" if "slate" in nt else ("corrugated" if any(k in nt for k in ("corrugat", "sheet", "iron", "metal", "zinc")) else base.get("roof_mat", "corrugated")))
            if "shutter" in nt:
                base["shutters"] = (96, 120, 100)
            elif "shutters" in base and "shutter" not in nt:
                base.pop("shutters", None)
        except (TypeError, ValueError):
            pass
        return base

    def style_notes(self):
        st = self._style()
        if not st or not self.site:
            return ""
        return ("NEIGHBOURING BUILDINGS' ARCHITECTURE: in the site model the neighbours are simple stand-ins. Build each one as a real finished building of the local type: %s. "
                "Keep each at exactly the position, size, height and orientation it has in the model." % st["notes"])

    def _apply_lifts(self):
        """Neighbours stand on the real ground; where your own terrain model is higher than that, they are lifted onto it so it cannot bury them. Returns True when anything changed."""
        if not self.site or self.site.get("bl") is None:
            return False
        fns = []
        for o in self.objs:
            if o["kind"] == "terrain":
                try:
                    key = (id(o["mesh"]), o["rot"], o["ox"], o["oy"], o["oz"], o["scale"])
                    if getattr(self, "_hf_key", None) != key or getattr(self, "_hf", None) is None:
                        self._hf = V.height_func(V.transform(o["mesh"], -o["rot"], (o["ox"], o["oy"], o["oz"]), o["scale"]))
                        self._hf_key = key
                    fns.append(self._hf)
                except Exception:
                    pass
        z0 = self.site["z0"]
        changed = False
        for b in self.site["bl"]:
            lift = 0.0
            if fns:
                real = (b.get("ground", z0) or z0) - z0
                pts = list(b["loc"]) + [(sum(p[0] for p in b["loc"]) / len(b["loc"]), sum(p[1] for p in b["loc"]) / len(b["loc"]))]
                top = None
                for fn in fns:
                    for x, y in pts:
                        h = fn(x, y)
                        if h is not None and (top is None or h > top):
                            top = h
                if top is not None and top > real:
                    lift = round(top - real, 2)
            if abs(lift - b.get("lift", 0.0)) > 0.01:
                b["lift"] = lift
                changed = True
        return changed

    def _lift_neighbours(self):
        if self.site and self._apply_lifts():
            self._rebuild_neighbours()

    def _rebuild_neighbours(self):
        if not self.site or self.site.get("bl") is None:
            return
        self._apply_lifts()
        self.site["buildings"] = V.building_meshes(self.site["bl"], self.site["lat"], self.site["lon"], self.site["z0"], self._style())
        self.redraw()

    def read_style(self):
        if not self.site:
            self.status.setText("Load the site first, then read its style.")
            return
        key = self.c.win.cloud_key()
        if not key:
            self.status.setText("Add your Comfy API key under Cloud account first.")
            return
        lat, lon, bl = self.site["lat"], self.site["lon"], self.site.get("bl") or []
        self.style_btn.setEnabled(False)
        self.status.setText("Reading the area's style...")

        def work(prog):
            import node_angle as A
            info = S.region_info(lat, lon)
            sysm = ("You are an architectural historian. From a place and facts about its mapped buildings, describe the typical ordinary houses and outbuildings of that place and region. "
                    "Answer with ONE JSON object only, no other text: {\"shape\": \"gable\" or \"hip\" or \"flat\", \"pitch\": roof pitch in degrees, \"walls\": [3 typical wall colours as #rrggbb], \"roofs\": [3 typical roof colours as #rrggbb], "
                    "\"frame\": window frame colour #rrggbb, \"door\": typical door colour #rrggbb, \"window_width\": metres, \"window_height\": metres, \"notes\": one sentence describing the walls, roofs, windows and doors in plain words}.")
            usr = "Place: %s. Country code: %s. Coordinates: %.5f, %.5f. %s" % (info.get("text") or "unknown", info.get("country") or "?", lat, lon, S.area_stats(bl))
            return A.ask(key, sysm, usr, 1200, [], low=True)
        th = _Work(work, self.c)

        def fin(res, err):
            self.c._threads = [t for t in self.c._threads if t.isRunning()]
            self.style_btn.setEnabled(True)
            if err or not res:
                self.status.setText(str(err or "The AI gave no answer.")[:300])
                return
            import re as _re
            m = _re.search(r"\{.*\}", res, _re.S)
            try:
                d = json.loads(m.group(0)) if m else None
            except ValueError:
                d = None
            if not isinstance(d, dict):
                self.status.setText("The AI's answer could not be read. Try again.")
                return
            self.ai_style = d
            self.style_box.blockSignals(True)
            self.style_box.setCurrentIndex(5)
            self.style_box.blockSignals(False)
            self._rebuild_neighbours()
            self.save_state()
            self.status.setText("Neighbours now follow the area's style: " + str(d.get("notes", ""))[:200])
        th.done.connect(fin)
        th.finished.connect(th.deleteLater)
        self.c._threads.append(th)
        th.start()

    # ---- the graphics card view
    def _gpu_active(self):
        return self.glview is not None and self.gpu_cb.isChecked() and not self.glview.failed

    def gpu_ok(self):
        if self._gpu_trying:
            self._gpu_trying = False
            self.save_state()

    def _gpu_check(self, tries=0):
        if not self._gpu_active() or self.glview.scene is not None:
            return
        if self.stack.currentIndex() == 2 or tries >= 3:
            self.gpu_failed("The graphics card view could not start on this computer.")
        else:
            QTimer.singleShot(1500, lambda: self._gpu_check(tries + 1))

    def _gpu_toggled(self, on):
        self._gpu_trying = bool(on)
        self.save_state()
        if on:
            try:
                import gl_view as GV
                if self.glview is None:
                    self.glview = GV.make_view_class(Gizmo)(self)
                    self.stack.addWidget(self.glview)
            except Exception as ex:
                self.gpu_cb.blockSignals(True)
                self.gpu_cb.setChecked(False)
                self.gpu_cb.blockSignals(False)
                self.glview = None
                self.status.setText("The graphics card view is not available in this installation (%s). It needs the newest installer." % str(ex)[:120])
                self._gpu_trying = False
                self.save_state()
                return
            if self.stack.currentIndex() != 1:
                self.stack.setCurrentIndex(2)
            self.status.setText("Graphics card view on.")
            QTimer.singleShot(2000, self._gpu_check)
        else:
            if self.stack.currentIndex() == 2:
                self.stack.setCurrentIndex(0)
            self._place_all()
            self._gpu_trying = False
            self.save_state()
        self.redraw()

    def gpu_failed(self, msg):
        self.gpu_cb.blockSignals(True)
        self.gpu_cb.setChecked(False)
        self.gpu_cb.blockSignals(False)
        if self.stack.currentIndex() == 2:
            self.stack.setCurrentIndex(0)
        self._place_all()
        self.status.setText(msg + " Back to the normal view.")
        self._gpu_trying = False
        self.save_state()
        self.redraw()

    def look_key(self):
        return self._look()

    def backdrop_fn(self):
        return self._backdrop()

    def gl_parts(self):
        parts = []
        if self.site:
            if self.ground_cb.isChecked():
                parts.append((self._terrain_part(), "terrain"))
                if "shrubs" in self.site and self.site["shrubs"].f:
                    parts.append((self.site["shrubs"], "solid"))
            if len(self.site.get("outline", ([], [], []))[1]):
                parts.append((self.site["outline"], "solid"))
            if self.show_n.isChecked() and len(self.site["buildings"][1]):
                parts.append((self.site["buildings"], "solid"))
        for o in self.objs:
            xf = (o["rot"], o["scale"], o["ox"], o["oy"], o["oz"])
            clip = V.ground_at(self.site["grid"], o["ox"], o["oy"]) if (self.site and self.clip_cb.isChecked() and o["kind"] == "building") else None
            parts.append((o["mesh"], "ground" if o["kind"] == "terrain" else "solid", xf, clip))
        return parts

    def _look(self):
        return "archicad" if self.look_box.currentIndex() == 0 else "natural"

    def _backdrop(self):
        if not (self.site and self.show_m.isChecked() and self.site.get("profile")):
            return None
        k = self._look()
        if k not in self._bd:
            self._bd[k] = V.make_backdrop(self.site["profile"], k, self.site.get("layers"))
        return self._bd[k]

    def redraw(self):
        if not self.timer.isActive():
            self.timer.start(25)

    def _paint(self):
        if self._gpu_active():
            self.glview.update()
            e = self.cam.eye()
            self.info.setText("Camera faces %d deg (%s), %.0f m from the target, %.1f m above ground. (graphics card view)" % (round(self.cam.heading()), S.compass(self.cam.heading()), self.cam.dist, e[2]))
            return
        W = max(320, self.view.width())
        H = max(200, self.view.height())
        k = 0.5 if self.dragging else 0.85
        w, h = int(W * k), int(H * k)
        img = V.render(self._parts(), self.cam, w, h, backdrop=self._backdrop(), lod=self.dragging, look=self._look())
        self.view.setPixmap(QPixmap.fromImage(img).scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation if self.dragging else Qt.TransformationMode.SmoothTransformation))
        e = self.cam.eye()
        self.info.setText("Camera faces %d deg (%s), %.0f m from the target, %.1f m above ground. Drag to orbit, Shift+drag to pan, wheel to zoom; drag the gizmo on the model to move or turn it." % (round(self.cam.heading()), S.compass(self.cam.heading()), self.cam.dist, e[2]))

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            return
        super().keyPressEvent(e)

    # ---- capture
    SEND_BRIEF = ("Write ONE prompt for an image model that turns picture 1 into a finished, photorealistic architectural photograph. "
                  "Picture 1 is a 3D site model view and is the exact layout authority (camera, framing, building, neighbours, ground). The next picture is its depth map (near white, far black): "
                  "nothing may be drawn through a nearer wall. A further picture, if present, is the site guide with the real mountains and neighbours. "
                  "Start the prompt with the rules below, word for word, then describe the materials, planting, light and sky in the local style. Output only the prompt.\n\nRULES:\n")

    def send_to_generator(self):
        """Captures the view (with depth map and site guide), and sets up Assistant -> Image Generator on the canvas, all wired."""
        if not self.site and not self.objs:
            self.status.setText("Load the site or open a model first.")
            return
        import node_angle as A
        c = self.c
        pos = c._view_center()
        from PySide6.QtCore import QPointF
        asst = c.add_tool("assistant", pos + QPointF(420, 0), None, "Site prompt writer")
        gen = c.add_tool("gen", pos + QPointF(840, 0), None, "Site render")
        if asst is None or gen is None:
            self.status.setText("The canvas could not make the cards.")
            return
        try:
            i = gen.model.findText("Seedream 5.0 Pro")
            if i < 0:
                for k in range(gen.model.count()):
                    if "Seedream 5.0 Pro" in gen.model.itemText(k):
                        i = k
                        break
            if i >= 0:
                gen.model.setCurrentIndex(i)
            asst.count_cb.setCurrentIndex(max(0, asst.count_cb.findData(1)))
        except Exception:
            pass
        asst.prompt.setPlainText(self.SEND_BRIEF + A.SITEVIEW_RULE + A.DEPTH_RULE + (("\n" + self.style_notes()) if self.style_notes() else ""))
        c.connect_nodes(asst, gen)
        self._send_targets = (asst, gen)
        self.capture(True)

    def _make_depth(self, n, W, H, angle=None):
        """A depth map of this exact camera (near white, far black), so the AI knows what is in front of what; added to the canvas and connected to the Match angle card."""
        parts = list(self._parts())
        transforms = [tuple(o.get(k) for k in ("name","scale","rot","ox","oy","oz")) for o in self.objs]
        scene_id = "site:" + str(((self.site["lat"],self.site["lon"]) if self.site else None, transforms))
        cam = V.Camera(self.cam.target, self.cam.yaw, self.cam.pitch, self.cam.dist, self.cam.fov)
        dw = min(W, 1280)
        dh = int(round(dw * H / float(W)))
        tail = self.status
        tg = getattr(self, "_targets", None)
        bd = V.make_backdrop(self.site["profile"], "depth") if self.site and self.site.get("profile") else None

        def work(prog):
            prog("Making the depth map...")
            limits = {}
            im = V.render(parts, cam, dw, dh, backdrop=bd, mode="depth",depth_out=limits)
            try:
                import scene_lock, zbuf
                import numpy as np
                g = zbuf._rgb(im)[:,:,0].astype(float)/255
                z = limits["near"]*(limits["far"]/limits["near"])**(1-g)
                shot = os.path.join(S.cache_dir("captures"), "site_view_%03d.png" % n)
                scene_lock.capture(shot,cam,np.where(g>0,z,np.inf),scene_id)
            except OSError:
                prog("Could not save Scene Lock camera data.")
            if dw != W:
                im = im.scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            fp = os.path.join(S.cache_dir("captures"), "site_depth_%03d.png" % n)
            im.save(fp, "PNG")
            return fp
        th = _Work(work, self.c)

        def fin(res, err):
            self.c._threads = [t for t in self.c._threads if t.isRunning()]
            if angle:
                card,shot,rev = angle
                if card not in self.c.nodes or getattr(card,"_site_pending",None) is not shot:
                    return
                card._site_pending = None
                if shot not in self.c.nodes or card.busy or rev!=getattr(card,"_camera_revision",0):
                    return
                if not err and res:
                    import scene_lock_ui
                    try:
                        scene_lock_ui.attach_camera(self.c,card,shot.path,res,"Site view %d"%n,node=shot)
                    except ValueError as ex:
                        tail.setText(str(ex))
                    else:
                        tail.setText("Site view and depth connected to "+card.title)
                    return
            if err or not res:
                tail.setText("The depth map could not be made: %s" % str(err or "no result")[:200])
                return
            import node_angle as A
            angs = [x for x in self.c.nodes if isinstance(x, A.AngleNode)]
            sel = [x for x in angs if x.isSelected()]
            g = None if tg else (sel or angs[-1:] or [None])[0]
            A.add_site_depth(self.c, g, res, "Site depth %d" % n, also=tg or ())
        th.done.connect(fin)
        th.finished.connect(th.deleteLater)
        self.c._threads.append(th)
        th.start()

    def capture(self, with_guide):
        if not self.site and not self.objs:
            self.status.setText("Load the site or open a model first.")
            return
        W, H = SIZES[self.size_box.currentText()]
        img = None
        if self._gpu_active():
            try:
                img = self.glview.render_image(self.gl_parts(), self.cam, W, H, V.render_background(W, H, self.cam, self._backdrop(), self._look()), self._look())
            except Exception as ex:
                img = None
                self.status.setText("The graphics card could not draw the capture (%s); drawn without it." % str(ex)[:100])
        if img is None:
            img = V.render(self._parts(), self.cam, W, H, backdrop=self._backdrop(), look=self._look())
        n = len([x for x in os.listdir(S.cache_dir("captures")) if x.endswith(".png")]) + 1
        fp = os.path.join(S.cache_dir("captures"), "site_view_%03d.png" % n)
        img.save(fp, "PNG")
        node = self.c.add_image(fp, self.c._view_center(), None, "Site view %d" % n)
        tg = getattr(self, "_send_targets", None)
        self._send_targets = None
        self._targets = tg
        if tg and node is not None:
            for t in tg:
                self.c.connect_nodes(node, t)
        self.c.touch()
        card = getattr(self,"_angle_target",None)
        angle = None
        if not tg and node and card in self.c.nodes and card.outdoor and not card.busy:
            card._site_pending = node
            angle = (card,node,getattr(card,"_camera_revision",0))
        self._make_depth(n, W, H,angle)
        msg = "Captured to the canvas as 'Site view %d'. Wire it into Match angle as the new angle (its depth map is made too and connected)." % n
        if angle:
            msg = "Preparing the site view and depth for "+card.title
        if not with_guide:
            self.status.setText(msg)
            return
        tg = getattr(self, "_targets", None)
        s = self.site
        if not s:
            self.status.setText(msg + "  (The site guide needs the site loaded first.)")
            return
        e = self.cam.eye()
        bd_, dd_ = S.bearing_dist(float(e[0]), float(e[1]))
        cam_lat, cam_lon = S.dest(s["lat"], s["lon"], bd_, dd_) if dd_ > 0.01 else (s["lat"], s["lon"])
        heading, pitch, fov, cz = self.cam.heading(), self.cam.pitch, self.cam.fov, float(e[2])
        sh = self.status
        sh.setText("Making the site guide...")
        self.capg_btn.setEnabled(False)

        def work(prog):
            im, facts, _i = S.make_guide(s["lat"], s["lon"], heading, fov=fov, ratio=W / float(H), width=W, neighbours=self.show_n.isChecked(), mountains=self.show_m.isChecked(), progress=prog, cam=(cam_lat, cam_lon), pitch=-pitch, cam_z=cz, exclude=list(self.stand_ll))
            gp = os.path.join(S.cache_dir("guides"), "site_guide_view_%03d.png" % n)
            im.save(gp, "PNG")
            return gp, facts
        th = _Work(work, self.c)
        th.progress.connect(sh.setText)

        def fin(res, err):
            self.c._threads = [t for t in self.c._threads if t.isRunning()]
            self.capg_btn.setEnabled(True)
            if err or not res:
                sh.setText((msg + "  The site guide failed: " + str(err or "no result"))[:360])
                return
            import node_angle as A
            angs = [x for x in self.c.nodes if isinstance(x, A.AngleNode)]
            sel = [x for x in angs if x.isSelected()]
            g = None if tg else (sel or angs[-1:] or [None])[0]
            A.add_site_guide(self.c, g, res[0], res[1] + (("\n" + self.style_notes()) if self.style_notes() else ""), "Site guide view %d" % n, also=tg or ())
            if tg:
                try:
                    tg[0].prompt.setPlainText(tg[0].prompt.toPlainText() + "\n\nSITE FACTS (exact, from the real location):\n" + res[1])
                except Exception:
                    pass
            sh.setText(msg + "  The site guide for this exact camera is added" + (" and connected to the Match angle card." if g is not None else " (no Match angle card on the canvas yet, so it is not connected)."))
        th.done.connect(fin)
        th.finished.connect(th.deleteLater)
        self.c._threads.append(th)
        th.start()


def open_viewer(c):
    d = getattr(c, "_site_viewer", None)
    if d is None or not d.isVisible():
        d = SiteViewer(c)
        c._site_viewer = d
    d._angle_target = None
    d.show()
    d.raise_()
    return d
