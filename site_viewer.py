"""Site viewer window: a 3D model placed on the real terrain and neighbours of a location; orbit to the view you want and send it to the canvas."""
import hashlib
import json
import math
import os

from PySide6.QtCore import QPoint, QTimer, Qt
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QStackedWidget, QVBoxLayout, QWidget)

import site_guide as S
import site_map as SM
import viewer3d as V
from node_canvas import _Work

SIZES = {"1600 x 900 (16:9)": (1600, 900), "1920 x 1080 (16:9)": (1920, 1080), "1536 x 1024 (3:2)": (1536, 1024), "1200 x 1200 (square)": (1200, 1200), "1024 x 1536 (portrait)": (1024, 1536)}


class View(QLabel):
    def __init__(self, owner):
        super().__init__()
        self.o = owner
        self.setMinimumSize(560, 360)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setStyleSheet("background:#1b1b1b;")
        self.last = None
        self.setMouseTracking(False)
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def mousePressEvent(self, e):
        self.last = e.position().toPoint()
        self.o.dragging = True

    def mouseMoveEvent(self, e):
        p = e.position().toPoint()
        if self.last is None:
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

    def mouseReleaseEvent(self, e):
        self.last = None
        self.o.dragging = False
        self.o.redraw()

    def wheelEvent(self, e):
        self.o.cam.zoom(0.88 if e.angleDelta().y() > 0 else 1 / 0.88)
        self.o.redraw()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.o.redraw()


class SiteViewer(QDialog):
    def __init__(self, canvas):
        super().__init__(canvas.window())
        self.c = canvas
        self.setWindowTitle("Site viewer")
        self.resize(1240, 760)
        self.cam = V.Camera()
        self.model = None                       # (vertices, faces, colours)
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
        for key, lab, tip in (("move", "Move map", "Drag to move the map, wheel to zoom."), ("spot", "Mark the spot", "Click where the building stands."),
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
        side.setFixedWidth(380)
        v = QVBoxLayout(side)
        form = QFormLayout()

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
        self.open_btn = QPushButton("Open 3D model...  (OBJ, 3DS, GLB, STL, PLY)")
        self.open_btn.clicked.connect(self.open_model)
        form.addRow(self.open_btn)
        self.model_lbl = QLabel("No model yet. ArchiCAD: in the 3D window, File > Save as > Wavefront (.obj) or 3D Studio (.3ds). 3ds Max / Houdini: export glTF (.glb) or OBJ.")
        self.model_lbl.setWordWrap(True)
        form.addRow(self.model_lbl)
        self.up_box = QComboBox()
        self.up_box.addItems(["Z is up (ArchiCAD, 3ds Max)", "Y is up (some OBJ files)"])
        self.up_box.setToolTip("If the opened model lies on its side, pick the other one and open it again.")
        form.addRow("Model's up direction", self.up_box)
        self.scale = self._spin(0.001, 1000, 3, 1.0, "", "Extra scale. 1 = as loaded (units are guessed: millimetre models are scaled to metres).")
        form.addRow("Scale", self.scale)
        self.rot = self._spin(-180, 180, 0, 0, " deg", "Turns the building about its vertical axis. 0 = the model's own north (its +Y) points to true north.")
        form.addRow("Turn (true north)", self.rot)
        self.ox = self._spin(-500, 500, 1, 0, " m", "Move the building east (+) or west (-).")
        form.addRow("Move east", self.ox)
        self.oy = self._spin(-500, 500, 1, 0, " m", "Move the building north (+) or south (-).")
        form.addRow("Move north", self.oy)
        self.oz = self._spin(-50, 50, 2, 0, " m", "Up (+) or down (-). Pushing it down sinks it into the slope.")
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
        self.fov = self._spin(20, 120, 0, 60, " deg", "Field of view of the camera.")
        self.fov.valueChanged.connect(lambda x: (setattr(self.cam, "fov", x), self.redraw()))
        form.addRow("Field of view", self.fov)
        self.eye_btn = QPushButton("Eye level view")
        self.eye_btn.setToolTip("Drops the camera to about 1.6 m above the ground and levels it.")
        self.eye_btn.clicked.connect(self.eye_level)
        form.addRow(self.eye_btn)
        self.show_n = QCheckBox("Neighbouring buildings")
        self.show_n.setChecked(True)
        self.show_m = QCheckBox("Real hills and mountains")
        self.show_m.setChecked(True)
        for cb in (self.show_n, self.show_m):
            cb.toggled.connect(lambda _=False: self.redraw())
        sr = QHBoxLayout()
        sr.addWidget(self.show_n)
        sr.addWidget(self.show_m)
        form.addRow(sr)
        self.size_box = QComboBox()
        self.size_box.addItems(list(SIZES))
        form.addRow("Capture size", self.size_box)
        v.addLayout(form)
        self.info = QLabel("Drag to orbit, Shift+drag or right-drag to move, wheel to zoom.")
        self.info.setWordWrap(True)
        v.addWidget(self.info)
        self.cap_btn = QPushButton("Capture view to the canvas")
        self.cap_btn.clicked.connect(lambda: self.capture(False))
        self.capg_btn = QPushButton("Capture view + site guide")
        self.capg_btn.setToolTip("Also makes the matching site guide (real mountains and neighbours) from this exact camera, and connects it to the Match angle card.")
        self.capg_btn.clicked.connect(lambda: self.capture(True))
        v.addWidget(self.cap_btn)
        v.addWidget(self.capg_btn)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        v.addWidget(self.status)
        cr = QLabel("Terrain: Mapzen / AWS Terrain Tiles. Buildings: (c) OpenStreetMap contributors (ODbL).")
        cr.setWordWrap(True)
        v.addWidget(cr)
        v.addStretch(1)
        row.addWidget(side)
        for w in (self.scale, self.rot, self.ox, self.oy, self.oz):
            w.valueChanged.connect(lambda _=0: (self._place(), self.redraw()))
        self.cam.fov = self.fov.value()
        self.parts_model = None
        self.eye_level()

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
        self.stack.setCurrentIndex(1 if which == "map" else 0)
        self.tab3d.setChecked(which != "map")
        self.tabmap.setChecked(which == "map")
        self.tools.setVisible(which == "map")
        if which == "3d":
            self.redraw()

    def _tool(self, key):
        self.map.mode = key
        for k, b_ in self.tool_btns.items():
            b_.setChecked(k == key)
        self.map.setCursor(Qt.CursorShape.CrossCursor if key in ("spot", "stand", "front") else Qt.CursorShape.ArrowCursor)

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
            self._show("map")
            self._tool("stand" if not self.map.closed else "move")
            self._map_changed()
            self.status.setText("Map ready. Draw the stand: click each corner, then the first corner again to finish." + ((" " + res["warn"]) if res["warn"] else ""))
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
                json.dump({"loc": self.loc.text(), "half": self.half.value(), "stand_ll": self.stand_ll, "front": self.front_idx}, f)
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
            bv, nb, warn = ([], [], []), 0, ""
            try:
                prog("Reading the neighbouring buildings...")
                bl = S.prepare_buildings(S.fetch_buildings(lat, lon, int(min(half, 600))), lat, lon, lat, lon, S.Terrain(), stand)
                bv, nb = V.building_meshes(bl, lat, lon, z0), len(bl)
            except Exception as ex:
                warn = " Neighbours could not be read (%s)." % str(ex)[:90]
            prog("Working out the hills and mountains...")
            try:
                prof = V.skyline_360(lat, lon, z0 + 1.6, 30.0, 1.0)
            except Exception:
                prof = []
            outline = V.outline_mesh([S.to_local(lat, lon, la, lo) for la, lo in stand], grid) if len(stand) >= 3 else ([], [], [])
            return dict(lat=lat, lon=lon, terrain=tmesh, buildings=bv, profile=prof, z0=z0, warn=warn, grid=grid, nbld=nb, outline=outline)

        th = _Work(work, self.c)
        th.progress.connect(self.status.setText)

        def fin(res, err):
            self.c._threads = [t for t in self.c._threads if t.isRunning()]
            self.load_btn.setEnabled(True)
            if err or not res:
                self.status.setText(str(err or "Could not load the site.")[:300])
                return
            self.site = res
            res["backdrop"] = V.make_backdrop(res["profile"])
            self.site = res
            if self._pending is not None:                                  # the building goes on the marked stand
                rot = self._pending[1]
                self._pending = None
                for w_, val in ((self.ox, 0.0), (self.oy, 0.0)):
                    w_.blockSignals(True)
                    w_.setValue(val)
                    w_.blockSignals(False)
                if rot is not None:
                    self.rot.blockSignals(True)
                    self.rot.setValue(round(rot, 1))
                    self.rot.blockSignals(False)
                if self.model is not None:
                    self.drop()
                    self._fit_camera()
                self._show("3d")
            self._place()
            self.status.setText("Site loaded: %d terrain triangles, %d neighbouring buildings.%s%s" % (len(res["terrain"][1]), res["nbld"], res["warn"], " The stand's boundary is outlined in red." if len(res["outline"][1]) else ""))
            self.redraw()
        th.done.connect(fin)
        th.finished.connect(th.deleteLater)
        self.c._threads.append(th)
        th.start()

    def open_model(self):
        fp, _ = QFileDialog.getOpenFileName(self, "Open 3D model", os.path.expanduser("~"), "3D models (*.ifc *.glb *.gltf *.obj *.stl *.ply);;All files (*.*)")
        if not fp:
            return
        self.status.setText("Reading the model...")
        self.open_btn.setEnabled(False)
        th = _Work(lambda prog: V.load_model(fp, self.up_box.currentIndex() == 1), self.c)

        def fin(res, err):
            self.c._threads = [t for t in self.c._threads if t.isRunning()]
            self.open_btn.setEnabled(True)
            if err or not res:
                self.status.setText(str(err or "Could not read that model.")[:400])
                return
            v, f, col, info = res
            self.model = V.center_on_footprint((v, f, col))
            self.model_lbl.setText("%s: %s" % (os.path.basename(fp), info))
            self.status.setText("")
            self.drop()
            self._fit_camera()
        th.done.connect(fin)
        th.finished.connect(th.deleteLater)
        self.c._threads.append(th)
        th.start()

    def drop(self):
        if self.model is not None:
            self.oz.setValue(round(-V.min_z(self.model) * self.scale.value(), 2))
        self._place()
        self.redraw()

    def _place(self):
        if self.model is None:
            self.parts_model = None
            return
        ox, oy, oz = self.ox.value(), self.oy.value(), self.oz.value()
        mesh = V.transform(self.model, -self.rot.value(), (ox, oy, oz), self.scale.value())
        clip = V.ground_at(self.site["grid"], ox, oy) if self.site else None          # the part of the model below the ground is cut off
        self.parts_model = (mesh, "solid", clip) if clip is not None else (mesh, "solid")

    def _fit_camera(self):
        if self.model is None:
            return
        size = V.max_dim(self.model) * self.scale.value()
        self.cam.target = (self.ox.value(), self.oy.value(), self.oz.value() + size * 0.15)
        self.cam.dist = max(12.0, size * 2.6)
        self.cam.pitch = 12.0
        self.redraw()

    def eye_level(self):
        self.cam.pitch = 2.0
        self.cam.target = (self.ox.value(), self.oy.value(), 1.6)
        self.cam.dist = max(self.cam.dist, 30.0)
        self.redraw()

    # ---- drawing
    def _parts(self):
        parts = []
        if self.site:
            parts.append((self.site["terrain"], "terrain"))
            if len(self.site.get("outline", ([], [], []))[1]):
                parts.append((self.site["outline"], "solid"))
            if self.show_n.isChecked() and len(self.site["buildings"][1]):
                parts.append((self.site["buildings"], "solid"))
        if self.parts_model is not None:
            parts.append(self.parts_model)
        return parts

    def redraw(self):
        if not self.timer.isActive():
            self.timer.start(25)

    def _paint(self):
        W = max(320, self.view.width())
        H = max(200, self.view.height())
        k = 0.5 if self.dragging else 0.85
        w, h = int(W * k), int(H * k)
        bd = self.site["backdrop"] if (self.site and self.show_m.isChecked()) else None
        img = V.render(self._parts(), self.cam, w, h, backdrop=bd, lod=self.dragging)
        self.view.setPixmap(QPixmap.fromImage(img).scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.FastTransformation if self.dragging else Qt.TransformationMode.SmoothTransformation))
        e = self.cam.eye()
        self.info.setText("Camera faces %d deg (%s), %.0f m from the target, %.1f m above ground. Drag to orbit, Shift+drag to move, wheel to zoom." % (round(self.cam.heading()), S.compass(self.cam.heading()), self.cam.dist, e[2]))

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            return
        super().keyPressEvent(e)

    # ---- capture
    def capture(self, with_guide):
        if not self.site:
            self.status.setText("Load the site first.")
            return
        W, H = SIZES[self.size_box.currentText()]
        bd = self.site["backdrop"] if self.show_m.isChecked() else None
        img = V.render(self._parts(), self.cam, W, H, backdrop=bd)
        n = len([x for x in os.listdir(S.cache_dir("captures")) if x.endswith(".png")]) + 1
        fp = os.path.join(S.cache_dir("captures"), "site_view_%03d.png" % n)
        img.save(fp, "PNG")
        node = self.c.add_image(fp, self.c._view_center(), None, "Site view %d" % n)
        self.c.touch()
        msg = "Captured to the canvas as 'Site view %d'. Wire it into Match angle as the new angle." % n
        if not with_guide:
            self.status.setText(msg)
            return
        s = self.site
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
            g = (sel or angs[-1:] or [None])[0]
            A.add_site_guide(self.c, g, res[0], res[1], "Site guide view %d" % n)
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
    d.show()
    d.raise_()
    return d
