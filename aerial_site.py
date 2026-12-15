"""North-up raster registration, environment layers and local camera flights."""
import json
import math
import random
import tempfile
import uuid
from pathlib import Path

from PySide6 import QtWidgets as W
from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QImage, QPainter, QPen, QPolygonF

import site_guide as S
import viewer3d as V


def drape(mesh, image, half):
    verts, faces, colours = mesh
    coords = [(.5 + x/(2*half), .5 + y/(2*half)) for x, y, z in verts]
    return V.Mesh(verts, faces, colours, [tuple(coords[i] for i in face) for face in faces],
                  [0]*len(faces), [image])


def surface(site, image, cfg, roads):
    half = site["grid"][0][-1]
    size = 2048
    scale = size / (2 * half)
    texture = QImage(size, size, QImage.Format.Format_RGB32)
    texture.fill(QColor("#9b9a78"))
    x, y = cfg["centre"]
    w = cfg["width"] * scale
    h = w * image.height() / image.width()
    p = QPainter(texture)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.drawImage(QRectF(size/2-x*w, size/2-y*h, w, h), image)
    for road in roads:
        kind = road["cls"]
        if kind in ("steps", "path", "footway", "cycleway", "track"):
            continue
        line = QPolygonF([QPointF((a+half)*scale, (half-b)*scale) for a,b in road["pts"]])
        width = 3.5 if kind in ("service", "living_street") else 6.5
        for colour, extra in [("#b5ae9d", .85), ("#626569", 0)]:
            p.setPen(QPen(QColor(colour), (width+extra)*scale, Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.drawPolyline(line)
    p.setPen(Qt.PenStyle.NoPen)
    for b in site["bl"]:
        poly = b["loc"]
        dx,dy = -b["height"]*.46, b["height"]*.30
        for i in range(1,7):
            p.setBrush(QColor(25,29,35,22))
            p.drawPolygon(QPolygonF([QPointF((a+half+dx*i/6)*scale,(half-bb-dy*i/6)*scale) for a,bb in poly]))
    p.end()
    return texture


def buildings(site, cfg):
    origin = site["lat"], site["lon"]
    shapes = []
    for poly, height in cfg["traces"]:
        local = [((u-cfg["centre"][0])*cfg["width"], (cfg["centre"][1]-v)*cfg["width"]*cfg["aspect"]) for u,v in poly]
        if abs(V._signed_area(local)) < 2:
            raise ValueError("A traced roof is too small. Check the image width and corners.")
        geo = [S.dest(*origin, *S.bearing_dist(x,y)) for x,y in local]
        z = sum(V.ground_at(site["grid"], x, y) for x,y in local)/len(local)
        shapes.append(dict(loc=local, poly=geo, height=height, ground=site["z0"]+z, est=False))
    result = []
    for b in site["original_bl"]:
        pts = b["loc"]
        x, y = [sum(p[i] for p in pts)/len(pts) for i in (0,1)]
        if not any(S._inside(t["loc"], x,y) or S._inside(pts,*t["loc"][0]) for t in shapes):
            result.append(dict(b, height=b["height"]*cfg["heights"]))
    return result + shapes


def shrubs(site, texture, exclusion, count):
    rng = random.Random(61)
    half = site["grid"][0][-1]
    v, f, cols = [], [], []
    masks = [b["loc"] for b in site["bl"]] + list(exclusion)
    boxes = [(min(x for x,y in poly), max(x for x,y in poly), min(y for x,y in poly),
              max(y for x,y in poly), poly) for poly in masks if len(poly)>2]
    placed = 0
    shadows = []

    for _ in range(count*25):
        if placed >= count:
            break
        x,y = (rng.uniform(-1,1)*min(half, 200) for _ in range(2))
        colour = texture.pixelColor(int((.5+x/(2*half))*(texture.width()-1)), int((.5-y/(2*half))*(texture.height()-1)))
        r,g,b,_ = colour.getRgb()
        if g < r+5 or g < b+9 or g < 40 or g > 205:
            continue
        if any(l<=x<=h and lo<=y<=hi and S._inside(poly,x,y) for l,h,lo,hi,poly in boxes):
            continue
        z = V.ground_at(site["grid"], x, y)
        radius = rng.uniform(.6, 2.0)
        base = len(v)
        height = radius*rng.uniform(.65,1.35)
        for tier in (0,1):
            for j in range(7):
                angle = math.tau*(j+.16*tier)/7
                rad = radius*rng.uniform(.78,1.1)*(1 if tier==0 else .73)
                v.append((x+rad*math.cos(angle), y+rad*math.sin(angle), z+(-.3 if tier==0 else height*rng.uniform(.45,.81))))
        v.append((x+.1*radius,y,z+height))
        for j in range(7):
            a, b0 = base+j, base+(j+1)%7
            f.extend([(a,b0,b0+7),(a,b0+7,a+7),(a+7,b0+7,base+14)])
            for factor in (.73,.82,1.04):
                cols.append(tuple(min(255,int(max(30,c)*factor)) for c in (r,g,b)))
        shadows.append((x-.45*height,y+.3*height,radius))
        placed += 1
    p = QPainter(texture)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(19,27,23,85))
    k = texture.width()/(2*half)
    for x,y,radius in shadows:
        p.drawEllipse(QPointF((x+half)*k,(half-y)*k),radius*1.18*k,radius*k)
    p.end()
    return V.Mesh(v,f,cols)


def flight(cam, t, distance, pitch, arc):
    # Smoothstep gives the shot zero velocity at each endpoint.
    k = 1 - t*t*(3-2*t)
    return V.Camera(cam.target, cam.yaw + arc*k, cam.pitch+(pitch-cam.pitch)*k,
                    cam.dist+(distance-cam.dist)*k, cam.fov)


class Plan(W.QWidget):
    def __init__(self, owner):
        super().__init__()
        self.owner = owner
        self.setMinimumSize(480, 330)

    def bounds(self):
        q = self.owner.img
        s = min(self.width()/q.width(), self.height()/q.height())
        return QRectF((self.width()-q.width()*s)/2, (self.height()-q.height()*s)/2, q.width()*s, q.height()*s)

    def mousePressEvent(self, e):
        d = self.owner
        if d.img.isNull():
            return
        box = self.bounds()
        pt = e.position()
        if not box.contains(pt):
            return
        uv = [(pt.x()-box.left())/box.width(), (pt.y()-box.top())/box.height()]
        if d.trace.isChecked():
            d.points.append(uv)
        else:
            d.cfg["centre"] = uv
        self.update()

    def paintEvent(self, e):
        d = self.owner
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#171d24"))
        p.setPen(QColor("#c2cbd0"))
        if d.img.isNull():
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Choose a north-up aerial image to begin")
            p.end()
            return
        box = self.bounds()
        p.drawImage(box, d.img)
        p.setClipRect(box)
        def point(u,v):
            return QPointF(box.left()+u*box.width(), box.top()+v*box.height())
        cx,cy = d.cfg["centre"]
        scale = box.width()/d.width_m.value()
        p.setPen(QPen(QColor("#51ffcc"), 1.5))
        for b in d.v.site["original_bl"]:
            p.drawPolygon(QPolygonF([point(cx+x/d.width_m.value(), cy-y*scale/box.height()) for x,y in b["loc"]]))
        p.setPen(QPen(QColor("#ffbf50"), 2))
        for poly, h in d.cfg["traces"]:
            p.drawPolygon(QPolygonF([point(*q) for q in poly]))
            p.drawText(point(*poly[0]), "%g m" % h)
        p.drawPolyline(QPolygonF([point(*q) for q in d.points]))
        for q in d.points:
            p.drawEllipse(point(*q), 3,3)
        p.setPen(QPen(QColor("#ff4056"), 2))
        q = point(cx,cy)
        p.drawEllipse(q, 8,8)
        p.drawLine(q-QPointF(14,0), q+QPointF(14,0))
        p.drawLine(q-QPointF(0,14), q+QPointF(0,14))
        p.end()


def install(v, cfg, img, roads):
    s = v.site
    s.setdefault("original_bl", s["bl"])
    s.setdefault("original_grid", s["grid"])
    es, zs = s["original_grid"]
    grid = es, [[z*cfg["relief"] for z in row] for row in zs]
    temp = dict(s, grid=grid)
    bl = buildings(temp, cfg)
    for b in bl:
        if b["loc"]:
            b["ground"] = s["z0"] + sum(V.ground_at(grid, *q) for q in b["loc"])/len(b["loc"])
    temp.update(bl=bl)
    tex = surface(temp, img, cfg, roads)
    model_masks = []
    for obj in v.objs:
        if obj["kind"] == "building":
            angle = math.radians(-obj["rot"])
            co, si = math.cos(angle)*obj["scale"], math.sin(angle)*obj["scale"]
            model_masks.append([(obj["ox"]+co*x-si*y,obj["oy"]+si*x+co*y) for x,y in obj["hull"]])
    stand = [S.to_local(s["lat"], s["lon"], la,lo) for la,lo in v.stand_ll]
    plants = shrubs(temp, tex, [stand] + model_masks + v._holes(), cfg["plants"])
    mesh = V.building_meshes(bl, s["lat"], s["lon"], s["z0"], v._style())
    s.update(grid=grid, bl=bl, buildings=mesh, nbld=len(bl), aerial=tex, shrubs=plants,
             terrain=drape(V.terrain_from_grid(grid), tex, es[-1]),
             outline=V.outline_mesh(stand, grid) if len(stand)>=3 else ([],[],[]))
    v._tmesh = None
    v._reset_ground()
    v._place_all()
    v._lift_neighbours()
    v.ground_cb.setChecked(True)
    v.show_n.setChecked(True)
    v._show("3d")
    v.redraw()


class Editor(W.QDialog):
    def __init__(self, v):
        super().__init__(v)
        self.v = v
        self.setWindowTitle("Aerial environment  /  Register image")
        self.resize(1100, 710)
        s = v.site
        s.setdefault("original_bl", s["bl"])
        self.file = Path(str(v.c.store) + ".%.6f_%.6f.aerial.json" % (s["lat"],s["lon"]))
        self.cfg = json.loads(self.file.read_text(encoding="utf8")) if self.file.exists() else dict(centre=[.5,.5], traces=[])
        self.img = QImage(self.cfg.get("image","")) if self.cfg.get("image") else QImage()
        self.points = []
        root = W.QHBoxLayout(self)
        self.plan = Plan(self)
        root.addWidget(self.plan,1)
        sidebar = W.QWidget()
        sidebar.setFixedWidth(330)
        root.addWidget(sidebar)
        form = W.QFormLayout(sidebar)
        def note(text):
            lab = W.QLabel(text)
            lab.setWordWrap(True)
            form.addRow(lab)
            return lab
        def button(name, action):
            b = W.QPushButton(name)
            b.setAutoDefault(False)
            b.clicked.connect(action)
            form.addRow(b)
            return b
        def spin(name,key,default,lo,hi,step):
            w = W.QDoubleSpinBox()
            w.setRange(lo,hi)
            w.setSingleStep(step)
            w.setValue(self.cfg.get(key,default))
            form.addRow(name,w)
            return w
        note("1   Import a north-up, top-down image you may use. Keep required source credits in your output.")
        button("Open aerial image…", self.choose)
        note("2   Click the site origin (red). Enter the ground distance across the entire image. Align green outlines with the roofs.")
        self.width_m = spin("Image width (m)", "width", 2*s["grid"][0][-1], 5, 50000, 5)
        self.width_m.valueChanged.connect(lambda: self.plan.update())
        self.relief = spin("Terrain scale", "relief", 1, 0, 4, .1)
        self.heights = spin("Mapped heights ×", "heights", 1, .2, 4, .1)
        note("3   For a missing neighbour, trace the roof corners in order. A trace replaces the overlapping mapped house.")
        self.trace = W.QCheckBox("Trace roofs instead of setting origin")
        form.addRow(self.trace)
        self.height_m = spin("Roof height (m)", "height", 6, 1, 200, .5)
        button("Finish roof", self.finish)
        button("Undo corner or last roof", self.undo)
        self.plants = spin("Max shrubs", "plants", 350, 0, 3000, 50)
        self.plants.setDecimals(0)
        self.roads = W.QCheckBox("Overlay OpenStreetMap road surfaces")
        self.roads.setChecked(self.cfg.get("roads",False))
        form.addRow(self.roads)
        self.info = note("Terrain and buildings are approximate. Green areas seed low vegetation. Reload the site to remove this layer.")
        self.apply_btn = button("Apply to 3D site", self.apply)
        self.thread = None

    def choose(self):
        path = W.QFileDialog.getOpenFileName(self, "North-up aerial", "", "Images (*.jpg *.jpeg *.png *.webp *.tif *.tiff)")[0]
        if not path:
            return
        img = QImage(path)
        if img.isNull():
            self.info.setText("Cannot read the image. Try a PNG or JPEG.")
            return
        if self.cfg.get("image") != path:
            self.cfg.update(image=path, centre=[.5,.5], traces=[])
            self.points.clear()
        self.img = img
        self.plan.update()

    def finish(self):
        if len(self.points) < 3:
            self.info.setText("Click at least three roof corners in trace mode.")
            return
        self.cfg["traces"].append([self.points, self.height_m.value()])
        self.points = []
        self.plan.update()

    def undo(self):
        if self.points:
            self.points.pop()
        elif self.cfg["traces"]:
            self.cfg["traces"].pop()
        self.plan.update()

    def reject(self):
        if not self.thread:
            super().reject()

    def apply(self):
        if self.img.isNull() or self.points:
            self.info.setText("Choose an image and finish or undo any open roof.")
            return
        self.cfg.update(width=self.width_m.value(), aspect=self.img.height()/self.img.width(),
                        relief=self.relief.value(), heights=self.heights.value(), plants=int(self.plants.value()),
                        roads=self.roads.isChecked())
        if not self.cfg["roads"]:
            self.build([])
            return
        from film_studio import Worker
        s = self.v.site
        self.info.setText("Loading road lines…")
        self.setEnabled(False)
        self.thread = Worker(lambda progress: S.fetch_map_vectors(s["lat"], s["lon"], int(min(800,s["grid"][0][-1])))["roads"])
        def ready():
            w, self.thread = self.thread, None
            self.setEnabled(True)
            w.deleteLater()
            if w.error:
                self.info.setText("Roads unavailable. Untick the overlay to retain photographed roads. " + w.error[:90])
            else:
                self.build(w.result)
        self.thread.finished.connect(ready)
        self.thread.start()

    def build(self, roads):
        try:
            install(self.v, self.cfg, self.img, roads)
            from film_studio import save
            save(self.file, self.cfg)
            self.v.status.setText("Aerial applied. Place your model, frame the final view, then choose Drone approach.")
            self.accept()
        except Exception as ex:
            self.info.setText(str(ex)[:200])


class Flight(W.QDialog):
    def __init__(self, v):
        super().__init__(v)
        self.v = v
        self.setWindowTitle("Drone approach  /  Current camera is the final frame")
        self.cam = V.Camera(v.cam.target, v.cam.yaw, v.cam.pitch, v.cam.dist, v.cam.fov)
        self.parts = v._parts()
        self.bg = v._backdrop()
        self.look = v._look()
        self.gl = v.gl_parts() if v._gpu_active() else None
        box = W.QVBoxLayout(self)
        self.preview = W.QLabel()
        self.preview.setFixedSize(768,432)
        box.addWidget(self.preview)
        self.controls = W.QWidget()
        box.addWidget(self.controls)
        row = W.QHBoxLayout(self.controls)
        def spin(label, low, high, value):
            w = W.QSpinBox()
            w.setRange(low,high)
            w.setValue(int(value))
            row.addWidget(W.QLabel(label))
            row.addWidget(w)
            return w
        self.distance = spin("Start distance (m)", int(v.cam.dist)+1, max(5000,int(v.cam.dist)+2000), v.cam.dist*2.5)
        self.pitch = spin("Pitch °", 1, 85, max(35, v.cam.pitch))
        self.arc = spin("Arc °", -120, 120, 12)
        self.duration = spin("Seconds", 2, 30, 6)
        self.size = W.QComboBox()
        self.size.addItems(["720p", "1080p"])
        row.addWidget(self.size)
        self.slider = W.QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(0,100)
        box.addWidget(self.slider)
        self.slider.sliderReleased.connect(self.refresh)
        self.credit = W.QLineEdit()
        self.credit.setMaxLength(120)
        self.credit.setPlaceholderText("Source credits for your imagery • shown throughout the exported video")
        box.addWidget(self.credit)
        self.status = W.QLabel("Scrub to preview. Export uses the 3D scene at 24 fps with no cloud charges.")
        box.addWidget(self.status)
        buttons = W.QHBoxLayout()
        box.addLayout(buttons)
        self.buttons = []
        for title, fn in [("Preview",self.refresh), ("Send start + end to video card", self.card), ("Export MP4",self.export)]:
            b = W.QPushButton(title)
            b.clicked.connect(fn)
            buttons.addWidget(b)
            self.buttons.append(b)
        self.cancel = W.QPushButton("Cancel export")
        self.cancel.clicked.connect(self.stop)
        buttons.addWidget(self.cancel)
        self.cancel.setEnabled(False)
        self.tmp = self.worker = None
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.frame)
        QTimer.singleShot(0,self.refresh)

    def draw(self,t,w):
        cam = flight(self.cam,t,self.distance.value(),self.pitch.value(),self.arc.value())
        h = w*9//16
        img = None
        if self.gl is not None:
            try:
                img = self.v.glview.render_image(self.gl,cam,w,h,V.render_background(w,h,cam,self.bg,self.look),self.look)
            except Exception:
                self.gl = None
        if img is None or img.isNull():
            img = V.render(self.parts,cam,w,h,backdrop=self.bg,look=self.look)
        return img

    def refresh(self):
        from PySide6.QtGui import QPixmap
        self.preview.setPixmap(QPixmap.fromImage(self.draw(self.slider.value()/100,768)))

    def card(self):
        try:
            c = self.v.c
            pos = c._view_center()
            import cloud_client
            choices = sorted((name for name,spec in cloud_client.VIDEO_MODELS.items() if spec.get("frames") and not spec.get("text_only")),
                             key=lambda name: cloud_client.VIDEO_MODELS[name]["id"] != cloud_client.KLING_PREVIEW)
            if not choices:
                raise ValueError("Refresh your video models. No model accepts both frames.")
            g = c.add_tool("video",pos+QPointF(460,0),None,"Drone approach")
            if g is None:
                raise ValueError("Video card unavailable.")
            for name in choices:
                if g.model.findText(name)>=0:
                    g.model.setCurrentText(name)
                    break
            else:
                raise ValueError("No compatible model appears in the video card.")
            g.use.setCurrentIndex(1)
            g.ratio.setCurrentText("16:9")
            for t, label in enumerate(("Start","End")):
                path = str(Path(c.win.outputs_dir()) / ("aerial-"+uuid.uuid4().hex+".png"))
                if not self.draw(t,1280).save(path):
                    raise IOError("Could not write the reference frame.")
                node = c.add_image(path,pos+QPointF(0,t*410),None,"Drone "+label)
                if node is None or not c.connect_nodes(node,g,t):
                    raise ValueError("Could not connect the %s frame." % label.lower())
            g.dur.setCurrentText("%d s" % self.duration.value())
            g.prompt.setPlainText("One slow descending drone approach between the supplied frames. Preserve every roof, facade, road bend, lot boundary and planting position. Natural asphalt, realistic vegetation, gentle wind, coherent light and grounded shadows. No cuts or new buildings.")
            c.touch()
            self.status.setText("Two frames added. Verify model and duration on the video card before generating.")
        except Exception as ex:
            self.status.setText(str(ex)[:130])

    def export(self):
        if self.worker or self.tmp:
            return
        self.output = W.QFileDialog.getSaveFileName(self,"Export drone approach","Drone approach.mp4","MP4 (*.mp4)")[0]
        if not self.output:
            return
        if not self.output.lower().endswith(".mp4"):
            self.status.setText("Choose a filename ending in .mp4.")
            return
        self.tmp = tempfile.TemporaryDirectory(prefix="mot-flight-")
        self.n = self.duration.value()*24
        self.i = 0
        self.lock(True)
        self.timer.start(1)

    def lock(self, running):
        for widget in self.buttons+[self.controls,self.slider,self.credit]:
            widget.setEnabled(not running)
        self.cancel.setEnabled(running)

    def frame(self):
        from PySide6.QtGui import QPixmap
        try:
            img = self.draw(self.i/(self.n-1), [1280,1920][self.size.currentIndex()])
            p = QPainter(img)
            font = p.font()
            font.setPixelSize(img.width()//90)
            p.setFont(font)
            label = "   •   ".join(x for x in (self.credit.text().strip(), "© OpenStreetMap contributors") if x)
            p.fillRect(0,img.height()-40,img.width(),40,QColor(0,0,0,160))
            p.setPen(QColor("white"))
            while p.fontMetrics().horizontalAdvance(label)>img.width()-28 and font.pixelSize()>8:
                font.setPixelSize(font.pixelSize()-1)
                p.setFont(font)
            p.drawText(14,img.height()-14,label)
            p.end()
            if not img.save(str(Path(self.tmp.name)/("%05d.png" % self.i))):
                raise IOError("Frame write failed. Check available disk space.")
            self.i += 1
            self.preview.setPixmap(QPixmap.fromImage(img.scaled(768,432)))
            self.status.setText("Rendering frame %d of %d" % (self.i,self.n))
            if self.i == self.n:
                self.timer.stop()
                self.encode()
        except Exception as ex:
            self.stop()
            self.status.setText(str(ex)[:140])

    def encode(self):
        from film_studio import Worker
        from node_media import run_ffmpeg
        self.cancel.setEnabled(False)
        self.status.setText("Encoding MP4…")
        args = ["-framerate","24","-i",str(Path(self.tmp.name)/"%05d.png"),"-c:v","libx264","-crf","17","-pix_fmt","yuv420p","-movflags","+faststart",self.output]
        self.worker = Worker(lambda progress: run_ffmpeg(args))
        def done():
            worker,self.worker = self.worker,None
            self.stop()
            self.status.setText(worker.error[:140] or "Saved "+self.output)
            if not worker.error:
                QDesktopServices.openUrl(QUrl.fromLocalFile(self.output))
            worker.deleteLater()
        self.worker.finished.connect(done)
        self.worker.start()

    def stop(self):
        self.timer.stop()
        if self.tmp:
            self.tmp.cleanup()
            self.tmp = None
        self.lock(False)
        self.status.setText("Export cancelled.")

    def reject(self):
        if not self.worker:
            self.stop()
            super().reject()


def open_dialog(viewer, movie=False):
    if not viewer.site:
        viewer.status.setText("Load the site at the building location first.")
        return
    try:
        dialog = Flight(viewer) if movie else Editor(viewer)
        dialog.exec()
        dialog.deleteLater()
    except Exception as ex:
        viewer.status.setText(str(ex)[:180])
