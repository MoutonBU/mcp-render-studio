"""Local shot review. Source files remain untouched. Only proxies enter image cards."""
import copy
import json
import os
import re
from pathlib import Path
from functools import lru_cache
from PySide6 import QtWidgets as W
from PySide6.QtCore import QItemSelectionModel, Qt, QTimer, QObject, Signal, QRunnable, QThreadPool, QSaveFile, QIODevice
from PySide6.QtGui import QImage, QImageReader, QPixmap


def sequence(path):
    p = Path(path)
    m = re.fullmatch(r"(.*?)(\d+)", p.stem)
    if not m:
        return [str(p)], 0
    prefix, digits = m.groups()
    pattern = re.compile(re.escape(prefix) + r"(\d{%d})" % len(digits) + re.escape(p.suffix))
    frames = sorted((int(hit[1]), str(q)) for q in p.parent.iterdir()
                    if (hit := pattern.fullmatch(q.name)) and q.is_file())
    if not frames:
        return [str(p)], 0
    return [f for _, f in frames], frames[-1][0] - frames[0][0] + 1 - len(frames)


def weights(workflow):
    # Only concrete parameters on known ComfyUI operators. Never replace node links.
    for key, node in (workflow or {}).items():
        if not isinstance(node, dict):
            continue
        op = node.get("class_type")
        field = {"IPAdapter": "weight", "IPAdapterAdvanced": "weight",
                 "ControlNetApply": "strength", "ControlNetApplyAdvanced": "strength"}.get(op)
        if field and type(node.get("inputs", {}).get(field)) in (int, float):
            yield str(key), field, node["inputs"][field], op


def adjusted(w, card, saved):
    if not w or w.get("router") or not isinstance(w.get("wf"), dict):
        return w
    changes = saved.get(str(card.nid), {})
    if changes.get("model") != card.model.currentText():
        return w
    result = copy.deepcopy(w)
    for key, field, _, op in weights(result["wf"]):
        value = changes.get("values", {}).get(op + "/" + key)
        if type(value) in (float, int) and -2 <= value <= 2:
            result["wf"][key]["inputs"][field] = value
    return result


def preview(path, role, ev, config, source, target, edge):
    p = Path(path)
    return cached(str(p), p.stat().st_mtime_ns, role, ev, config,
                  Path(config).stat().st_mtime_ns if config else 0, source, target, edge)


@lru_cache(maxsize=12)
def cached(path, stamp, role, ev, config, cfg_stamp, source, target, edge):
    import numpy as np
    ext = Path(path).suffix.lower()
    if ext == ".exr":
        import OpenEXR
        with OpenEXR.File(path, separate_channels=True) as f:
            channels = f.channels()
            options = {"Depth": [("Z",), ("depth.Z",)], "Mask": [("A",), ("mask.Y",)],
                       "Normal": [("N.X","N.Y","N.Z"), ("normal.X","normal.Y","normal.Z")]}
            keys = next((k for k in options.get(role, []) + [("R","G","B"), ("Y",)]
                         if all(n in channels for n in k)), None)
            if not keys:
                raise ValueError("No matching channel. Choose a separate pass file.")
            pixels = np.stack([channels[k].pixels for k in keys], axis=-1).astype('float32')
            if pixels.ndim != 3:
                raise ValueError("Flatten deep EXR data before review.")
    elif ext == ".hdr":
        import cv2
        data = cv2.imread(path, cv2.IMREAD_UNCHANGED)
        if data is None:
            raise ValueError("Unreadable HDR")
        pixels = data[:,:,::-1].copy()
    else:
        reader = QImageReader(path)
        reader.setAutoTransform(True)
        if reader.size().isValid() and max(reader.size().width(), reader.size().height()) > edge:
            reader.setScaledSize(reader.size().scaled(edge,edge,Qt.KeepAspectRatio))
        im = reader.read().convertToFormat(QImage.Format_RGBA8888)
        if im.isNull():
            raise ValueError(reader.errorString())
        if not config and not ev and role == "Beauty":
            return im
        rgba = np.frombuffer(im.constBits(), np.uint8).reshape(im.height(),im.width(),4)
        pixels = rgba[:,:,:3].astype('float32') / 255
        if role == "Mask" and rgba[:,:,3].min() < 255:
            pixels = rgba[:,:,3:4].astype('float32') / 255
    step = max(1, (max(pixels.shape[:2])+edge-1)//edge)
    rgb = np.ascontiguousarray(pixels[::step,::step], dtype='float32')
    if rgb.shape[-1] == 1:
        rgb = rgb.repeat(3,axis=2)
    np.nan_to_num(rgb, copy=False, posinf=0, neginf=0)
    if role == "Depth":
        lo, hi = np.percentile(rgb,[1,99])
        rgb = (rgb-lo)/max(hi-lo,1e-8)
    elif role == "Normal" and rgb.min() < 0:
        rgb = rgb*.5+.5
    elif role == "Beauty":
        rgb *= 2.0**ev
        if config:
            import PyOpenColorIO as ocio
            proc = ocio.Config.CreateFromFile(config).getProcessor(source,target).getDefaultCPUProcessor()
            proc.applyRGB(rgb.reshape(-1,3))
        elif ext in (".hdr",".exr"):
            rgb = np.maximum(rgb,0)
            rgb = np.where(rgb<=.0031308,12.92*rgb,1.055*rgb**(1/2.4)-.055)
    a = np.ascontiguousarray(np.clip(rgb*255+.5,0,255),dtype=np.uint8)
    return QImage(a.data,a.shape[1],a.shape[0],a.strides[0],QImage.Format_RGB888).copy()


def bridge(host, files):
    paths = repr([str(Path(f).absolute()) for f in files])
    return "files = "+paths+"\n"+{
        "Blender": """import bpy
for path in files:
    bpy.data.images.load(path, check_existing=True)
""",
        "Houdini": """import hou
network = hou.node('/img').createNode('img', 'MOT_review')
for path in files:
    node = network.createNode('file')
    node.parm('filename1').set(path)
network.layoutChildren()
""",
        "3ds Max": """from pymxs import runtime as rt
mot_maps = [rt.Bitmaptexture(filename=path) for path in files]
for path in files:
    rt.display(rt.openBitmap(path))
""",
        "Unreal": """import unreal
tasks = []
for path in files:
    task = unreal.AssetImportTask()
    task.filename = path
    task.destination_path = '/Game/MOT_Review'
    task.replace_existing = False
    task.automated = True
    task.save = False
    tasks.append(task)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks(tasks)
"""}[host]


class Results(QObject):
    ready = Signal(int, int, object, str)


class Read(QRunnable):
    def __init__(self, signals, serial, i, args):
        super().__init__()
        self.results, self.serial, self.i, self.args = signals, serial, i, args

    def run(self):
        try:
            image, msg = preview(*self.args), ""
        except Exception as e:
            image, msg = None, str(e)
        self.results.ready.emit(self.serial,self.i,image,msg)


class Review(W.QDialog):
    def __init__(self,c,paths=()):
        super().__init__(c.window())
        self.setWindowTitle("MOT Studio  /  Shot review")
        self.resize(1100,720)
        self.c, self.serial, self.tiles, self.images = c, 0, [], {}
        self.results = Results()
        self.results.ready.connect(self.loaded)
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(2)
        self.delay = QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.read)
        root = W.QVBoxLayout(self)
        def row():
            r = W.QHBoxLayout()
            root.addLayout(r)
            return r
        def button(r,name,fn):
            b = W.QPushButton(name)
            r.addWidget(b)
            b.clicked.connect(fn)
        r = row()
        self.shot = W.QComboBox()
        self.shot.addItems(list(c.shots))
        r.addWidget(self.shot,1)
        button(r,"New shot",self.new)
        button(r,"Add plates",self.pick)
        self.role = W.QComboBox()
        self.role.addItems(["Beauty","Depth","Normal","Mask"])
        r.addWidget(self.role)
        self.ev = W.QDoubleSpinBox()
        self.ev.setRange(-10,10)
        self.ev.setPrefix("EV ")
        r.addWidget(self.ev)
        button(r,"Other screen",self.move_screen)
        r = row()
        self.cfg = W.QLineEdit()
        self.cfg.setPlaceholderText("Optional OCIO configuration")
        r.addWidget(self.cfg)
        button(r,"Browse",self.config)
        self.src, self.dst = W.QLineEdit(), W.QLineEdit()
        for edit,name in ((self.src,"Input colour space"),(self.dst,"Output colour space")):
            edit.setPlaceholderText(name)
            r.addWidget(edit)
            edit.editingFinished.connect(self.schedule)
        self.cfg.editingFinished.connect(self.schedule)
        split = W.QSplitter()
        root.addWidget(split,1)
        self.list = W.QListWidget()
        self.list.setSelectionMode(W.QAbstractItemView.ExtendedSelection)
        split.addWidget(self.list)
        area = W.QWidget()
        grid = W.QGridLayout(area)
        split.addWidget(area)
        split.setSizes([220,820])
        for i in range(4):
            tile = W.QLabel()
            tile.setAlignment(Qt.AlignCenter)
            tile.setTextFormat(Qt.PlainText)
            tile.setWordWrap(True)
            tile.setMinimumSize(100,80)
            tile.setSizePolicy(W.QSizePolicy.Ignored,W.QSizePolicy.Ignored)
            tile.setStyleSheet("background:#141619;color:#eee;border-radius:6px")
            self.tiles.append(tile)
            grid.addWidget(tile,i//2,i%2)
        self.info = W.QLabel("Select up to four plates for comparison. Only preview copies are converted.")
        root.addWidget(self.info)
        r = row()
        button(r,"Remove from shot",self.remove)
        button(r,"Find sequence",self.seq)
        self.frame = W.QSlider(Qt.Horizontal)
        r.addWidget(self.frame,1)
        self.frame.valueChanged.connect(self.scrub)
        self.frames = []
        self.frame.setEnabled(False)
        button(r,"Add proxy to canvas",self.send)
        self.host = W.QComboBox()
        self.host.addItems(["Blender","Houdini","3ds Max","Unreal"])
        r.addWidget(self.host)
        button(r,"Export import script",self.export)
        self.shot.currentIndexChanged.connect(self.populate)
        self.list.itemSelectionChanged.connect(self.schedule)
        self.role.currentIndexChanged.connect(self.schedule)
        self.ev.valueChanged.connect(self.schedule)
        if paths:
            self.shot.setCurrentIndex(-1)
            self.list.clear()
            for path in paths:
                self.entry(str(path))
            for i in range(min(4,len(paths))):
                self.list.item(i).setSelected(True)
            button(r,"Save selection as shot",lambda:self.add(self.selected()))
        else:
            self.populate()

    def move_screen(self):
        screens = W.QApplication.screens()
        screen = screens[(screens.index(self.screen())+1)%len(screens)]
        self.showNormal()
        self.setGeometry(screen.availableGeometry().adjusted(40,40,-40,-40))

    def new(self):
        name,ok = W.QInputDialog.getText(self,"New shot","Shot name")
        if ok and name.strip() and name.strip() not in self.c.shots:
            self.c.shots[name.strip()] = []
            self.shot.addItem(name.strip())
            self.shot.setCurrentText(name.strip())
            self.c.touch()

    def populate(self):
        self.frames = []
        self.frame.setEnabled(False)
        self.list.clear()
        for path in self.c.shots.get(self.shot.currentText(),[]):
            self.entry(path)
        if self.list.count():
            self.list.setCurrentRow(0)
        self.schedule()

    def entry(self,path):
        item = W.QListWidgetItem(Path(path).name,self.list)
        item.setData(Qt.UserRole,path)
        item.setToolTip(path)

    def add(self,paths):
        if not paths:
            return
        paths = list(paths)
        if self.shot.currentIndex()<0:
            name = "Shot %03d" % (len(self.c.shots)+1)
            while name in self.c.shots:
                name += "A"
            self.c.shots[name] = []
            self.shot.addItem(name)
            self.shot.setCurrentText(name)
        values = self.c.shots[self.shot.currentText()]
        values[:] = list(dict.fromkeys(values+list(map(str,paths))))
        self.c.touch()
        self.populate()
        self.list.clearSelection()
        for i in range(min(4,len(paths))):
            self.list.item(values.index(str(paths[i]))).setSelected(True)

    def pick(self):
        self.add(W.QFileDialog.getOpenFileNames(self,"Plates","","Images (*.exr *.hdr *.png *.jpg *.jpeg *.tif *.tiff *.webp)")[0])

    def remove(self):
        name = self.shot.currentText()
        if name:
            self.c.shots[name] = [p for p in self.c.shots[name] if p not in self.selected()]
            self.c.touch()
            self.populate()

    def config(self):
        path = W.QFileDialog.getOpenFileName(self,"OCIO","","Config (*.ocio)")[0]
        if path:
            self.cfg.setText(path)
            self.schedule()

    def selected(self):
        return [i.data(Qt.UserRole) for i in self.list.selectedItems()]

    def seq(self):
        paths = self.selected()
        if not paths:
            return
        try:
            frames, gaps = sequence(paths[0])
        except OSError as e:
            self.info.setText(str(e))
            return
        self.add(frames)
        self.frames = frames
        self.frame.setEnabled(True)
        self.frame.setRange(0,len(frames)-1)
        self.frame.setValue(0)
        self.scrub(0)
        self.info.setText(f"{len(frames)} frames · {gaps} missing")

    def scrub(self,i):
        if i < len(self.frames):
            self.list.setCurrentRow(self.c.shots[self.shot.currentText()].index(self.frames[i]),QItemSelectionModel.ClearAndSelect)

    def schedule(self):
        self.serial += 1
        self.pool.clear()
        self.images.clear()
        self.delay.start(90)

    def read(self):
        paths = self.selected()
        for i,tile in enumerate(self.tiles):
            tile.setVisible(i < max(1,min(len(paths),4)))
            tile.setText("Select a plate")
            if i < len(paths):
                tile.setText("Loading…")
                tile.setToolTip(paths[i])
                args = (paths[i],self.role.currentText(),self.ev.value(),self.cfg.text().strip(),
                        self.src.text().strip(),self.dst.text().strip(),1600)
                self.pool.start(Read(self.results,self.serial,i,args))

    def loaded(self,serial,i,image,error):
        if serial != self.serial:
            return
        if error:
            self.tiles[i].setText(error)
        elif image is not None:
            self.images[i] = image
            self.paint_images()

    def paint_images(self):
        for i,im in self.images.items():
            t = self.tiles[i]
            t.setPixmap(QPixmap.fromImage(im).scaled(t.size(),Qt.KeepAspectRatio,Qt.SmoothTransformation))

    def resizeEvent(self,event):
        super().resizeEvent(event)
        self.paint_images()

    def send(self):
        if len(self.selected())!=1 or 0 not in self.images:
            self.info.setText("Select one plate and wait for its preview.")
            return
        path = self.c._store_image(self.images[0])
        if path and os.path.isfile(path):
            n = self.c.add_image(path,self.c._view_center())
            if n:
                self.c.scene().clearSelection()
                n.setSelected(True)
                self.accept()

    def export(self):
        files = self.selected()
        if not files:
            return
        path = W.QFileDialog.getSaveFileName(self,"Export Python script","MOT_import.py","Python (*.py)")[0]
        if path:
            f = QSaveFile(path)
            data = bridge(self.host.currentText(),files).encode()
            if not f.open(QIODevice.WriteOnly) or f.write(data)!=len(data) or not f.commit():
                W.QMessageBox.warning(self,"Export failed",f.errorString())


def show(c,paths=()):
    if not paths:
        paths = [n.path for n in c.nodes if n.isSelected() and n.out_type=="image" and n.path]
    d = Review(c,paths)
    d.exec()
    d.delay.stop()
    d.pool.clear()
    d.deleteLater()


def direction(c):
    cards = [n for n in c.nodes if n.isSelected() and n.kind in ("gen","video") and not n.busy]
    if len(cards)!=1:
        c.win.toast("Select one idle image or video generator.")
        return
    n = cards[0]
    model = n.model.currentText()
    w = c.win.workflow_by_name(model) or {}
    saved = c.directions.get(str(n.nid),{})
    d = W.QDialog(c)
    d.setWindowTitle("Shot direction")
    form = W.QFormLayout(d)
    form.addRow(W.QLabel("Prompt guidance · Results depend on model support."))
    fields = {}
    for key, choices in (("Lens",["18 mm","35 mm","50 mm","85 mm","135 mm"]),
                         ("Composition",["Wide shot","Close-up","Centred","Rule of thirds","Low angle"]),
                         ("Movement",["Locked off","Dolly forward","Orbit","Pan left","Tracking shot"])):
        if key=="Movement" and n.kind!="video":
            continue
        field = W.QComboBox()
        field.addItems([""]+choices)
        field.setEditable(True)
        field.setCurrentText(saved.get(key,""))
        form.addRow(key,field)
        fields[key]=field
    lock = W.QLineEdit(saved.get("Preserve",""))
    lock.setPlaceholderText("Character features, product, materials or environment")
    form.addRow("Preserve",lock)
    refs = {}
    if n.kind=="gen" and not w.get("router") and isinstance(w.get("wf"),dict):
        for key,field,value,op in weights(w["wf"]):
            if not -2 <= value <= 2:
                continue
            spin = W.QDoubleSpinBox()
            spin.setRange(-2,2)
            spin.setDecimals(4)
            spin.setSingleStep(.05)
            ref = op+"/"+key
            spin.setValue(saved.get("values",{}).get(ref,value) if saved.get("model")==model else value)
            form.addRow(f"{op} #{key} · {field}",spin)
            refs[ref]=spin
    buttons = W.QDialogButtonBox(W.QDialogButtonBox.Save|W.QDialogButtonBox.Cancel)
    buttons.accepted.connect(d.accept)
    buttons.rejected.connect(d.reject)
    form.addRow(buttons)
    if d.exec() and n in c.nodes and not n.busy and model==n.model.currentText():
        c.directions[str(n.nid)] = dict({k:v.currentText().strip() for k,v in fields.items()},
            Preserve=lock.text().strip(),model=model,values={k:v.value() for k,v in refs.items()})
        c.touch()
    d.deleteLater()


def guided(c,n,base):
    values = getattr(c,"directions",{}).get(str(n.nid),{})
    parts = [k + ": " + values[k] for k in ("Lens","Composition","Movement","Preserve") if values.get(k)]
    return " ".join([base]+[" ".join(p.splitlines()) for p in parts]).strip() if parts else base


def friendly(text):
    low = str(text).lower()
    for term, hint in (("out of memory","Reduce resolution or batch size and free GPU memory."),
                       ("429","Provider rate limit reached. Wait before retrying."),
                       ("timeout","Check the provider job history before retrying to avoid duplicate charges."),
                       ("timed out","Check the provider job history before retrying to avoid duplicate charges."),
                       ("connection refused","Check that the selected render server is running."),
                       ("insufficient credit","Check your provider balance before retrying.")):
        if term in low:
            return hint + "  " + str(text)
    return text


def fingerprint(c,n):
    if n.kind not in ("video","gen"):
        return None
    settings = dict(n.extra_json())
    for key in ("history","hi","took","used","prompt_h","prompt_pt","kling_drafts"):
        settings.pop(key,None)
    return json.dumps([n.kind,settings,getattr(n,"scene_lock",{}),[(src.nid,src.path) for src in c.inputs_of(n)],
                       getattr(c,"directions",{}).get(str(n.nid))],sort_keys=True,default=str)
