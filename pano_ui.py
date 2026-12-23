"""MOT 360 Studio V1 — non-modal workspace for a single panorama."""
from pathlib import Path
import threading
import tempfile
import copy
from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QComboBox,QPushButton,
    QFormLayout,QWidget,QSpinBox,QCheckBox,QFileDialog,QMessageBox)
from PySide6.QtCore import Qt,QUrl
from PySide6.QtGui import QImage,QPainter,QColor,QDesktopServices

import pano360 as p
import pano_job
import pano_web


class Viewer(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(450,320)
        self.image = None
        self.drag = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.reset()

    def reset(self):
        self.yaw,self.pitch,self.fov = 0,0,85
        self.update()

    def mousePressEvent(self,e):
        self.drag = e.position()
        self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseReleaseEvent(self,e):
        self.drag = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.update()

    def mouseMoveEvent(self,e):
        if self.drag is not None:
            d = (e.position()-self.drag)*(self.fov/self.width())
            self.drag = e.position()
            self.yaw = (self.yaw-d.x())%360
            self.pitch = max(-90,min(90,self.pitch+d.y()))
            self.update()

    def wheelEvent(self,e):
        self.fov = max(25,min(115,self.fov-e.angleDelta().y()/24))
        self.update()

    def paintEvent(self,e):
        q = QPainter(self)
        q.fillRect(self.rect(),QColor("#101214"))
        if self.image is None:
            q.setPen(QColor("#c6d6b4"))
            q.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,"Open a 2:1 panorama or generate six connected views")
        else:
            w = min(850 if self.drag is not None else 1800,self.width())
            frame = p.viewport(self.image,w,max(1,round(w*self.height()/self.width())),self.yaw,self.pitch,self.fov)
            q.drawImage(self.rect(),QImage(frame.data,w,len(frame),3*w,QImage.Format.Format_RGB888))
        q.end()


class Studio(QDialog):
    def __init__(self,canvas):
        super().__init__(canvas.win)
        self.c = canvas
        self.setWindowTitle("MOT 360 Studio · V2")
        self.resize(1160,670)
        self.busy = False
        self.source = self.output = ""
        self.state = {}
        main = QVBoxLayout(self)
        top = QHBoxLayout()
        main.addLayout(top)
        top.addWidget(QLabel("<b>MOT 360 STUDIO V2</b>　 /　 Single viewpoint"))
        top.addStretch()
        def button(layout,text,fn):
            b = QPushButton(text)
            b.clicked.connect(fn)
            layout.addWidget(b)
            return b
        import pano_help
        button(top,'How to · Tutorial',lambda:pano_help.tutorial(self))
        self.check_btn = button(top,"Check 360°",self.check_coverage)
        self.check_btn.setToolTip("Prepare coverage previews and repair masks for all six views locally. No credits.")
        self.open_btn = button(top,"Open panorama…",self.open_pano)
        button(top,"Reset view",lambda:self.viewer.reset())
        self.html = button(top,"Export HTML…",self.export)
        self.html.setEnabled(False)
        body = QHBoxLayout()
        main.addLayout(body,1)
        self.panel = QWidget()
        self.panel.setFixedWidth(322)
        body.addWidget(self.panel)
        side = QVBoxLayout(self.panel)
        button(side,"Choose approved render…",self.choose)
        self.name = QLabel("No render selected")
        self.name.setWordWrap(True)
        side.addWidget(self.name)
        form = QFormLayout()
        side.addLayout(form)
        def choice(label,values):
            box = QComboBox()
            box.addItems(values)
            form.addRow(label,box)
            return box
        self.scene = choice("Scene",["Interior","Exterior"])
        self.mode = choice("Camera",["Photo · estimate","CAD · current viewer"])
        self.lens = QSpinBox()
        self.lens.setRange(20,105)
        self.lens.setValue(70)
        self.lens.setSuffix("°")
        self.lens.setToolTip("Horizontal field of view of the original photograph. Saved cameras take precedence.")
        import camera_lens
        lens_row = QHBoxLayout()
        lens_row.addWidget(self.lens)
        self.auto_lens = button(lens_row,"Auto lens",lambda:camera_lens.apply(self.source,self.lens,self.status.setText))
        self.auto_lens.setToolTip("Read the saved lens or estimate it from a photograph locally.")
        form.addRow("Photo FOV",lens_row)
        self.cad = button(side,"Open Room viewer",self.open_model)
        self.mode.currentIndexChanged.connect(self.changed)
        self.scene.currentIndexChanged.connect(self.changed)
        import pano_review
        self.lock_btn = button(side,"IFC Geometry Lock · Scan coverage",lambda:pano_review.start(self))
        self.lock_btn.setToolTip("Freeze six views from the open Room or Site camera. Review missing directions before paying for images.")
        self.changed()
        self.model = QComboBox()
        import cloud_client
        for label,mid in cloud_client.MODELS.items():
            if mid in ("vertexai/gemini-3-pro-image","vertexai/gemini-3.1-flash-image","openai/gpt-image-2"):
                self.model.addItem(label.split(",")[0].replace(" (cloud)",""),mid)
        self.model.setCurrentIndex(max(0,self.model.findText("Nano Banana Pro")))
        side.addWidget(self.model)
        sizes = QFormLayout()
        side.addLayout(sizes)
        form = sizes
        self.tier = choice("AI per view",["1K","2K"])
        self.size = choice("Panorama",["4K","8K","16K"])
        self.memory = QCheckBox("Use Scene Memory V2")
        self.memory.setChecked(True)
        side.addWidget(self.memory)
        from mot_twin import show_history
        button(side, "Project approval history…", lambda: show_history(self, getattr(self.c, "store", None)))
        button(side,"Choose extra approved views…",self.extras)
        info = QLabel("Six 108° views · one fixed camera. AI fills unseen areas. Align the CAD camera with your reference. Larger exports can include upscaling. New memory scans cost extra.")
        info.setWordWrap(True)
        side.addWidget(info)
        side.addStretch()
        generate = button(side,"Estimate and generate 360°",self.generate)
        generate.setToolTip("Automatic generation of all six views. For individual approvals use IFC Geometry Lock.")
        generate.setStyleSheet("background:#c6eb83;color:#17210c;font-weight:bold;padding:10px")
        self.viewer = Viewer()
        body.addWidget(self.viewer,1)
        bottom = QHBoxLayout()
        main.addLayout(bottom)
        self.status = QLabel("Drag to look around · Scroll to zoom")
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        bottom.addWidget(self.status,1)
        self.folder = button(bottom,"Open folder",lambda:QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.root))))
        self.folder.setEnabled(False)
        self.stop = button(bottom,"Stop after request",lambda:self.cancel.set())
        self.stop.setEnabled(False)

    def changed(self):
        self.lock_btn.setEnabled(bool(self.mode.currentIndex()))
        self.lens.setEnabled(not self.mode.currentIndex())
        self.auto_lens.setEnabled(not self.mode.currentIndex())
        self.cad.setText("Open Site viewer" if self.scene.currentIndex() else "Open Room viewer")

    def open_model(self):
        import node_angle as A
        self.mode.setCurrentIndex(1)
        (A.open_site_viewer if self.scene.currentIndex() else A.open_room_viewer)(self.c)

    def select(self,path,state):
        self.source = str(path)
        self.state = copy.deepcopy(state or {})
        self.name.setText(Path(path).name+" · %d extra views"%len(self.state.get("approved",[])))
        self.name.setToolTip(str(path))

    def choose(self):
        path,_ = QFileDialog.getOpenFileName(self,"Approved render","","Images (*.jpg *.jpeg *.png *.webp)")
        if path:
            self.select(path,{})

    def extras(self):
        if not self.source:
            self.status.setText("Choose the main render first.")
            return
        paths,_ = QFileDialog.getOpenFileNames(self,"Select all additional views of this scene","","Images (*.jpg *.jpeg *.png *.webp)")
        if paths:
            self.select(self.source,dict(self.state,approved=[v for v in paths if Path(v)!=Path(self.source)]))
            self.memory.setChecked(True)

    def run(self,task,done,can_stop=False):
        from node_canvas import _Work
        self.busy = True
        self.panel.setEnabled(False)
        self.html.setEnabled(False)
        self.check_btn.setEnabled(False)
        self.open_btn.setEnabled(False)
        self.stop.setEnabled(can_stop)
        th = _Work(task,self.c)
        def finish(value,error):
            self.c._threads = [w for w in self.c._threads if w.isRunning()]
            self.c.add_used(self,th.credits)
            self.busy = False
            self.panel.setEnabled(True)
            self.check_btn.setEnabled(True)
            self.open_btn.setEnabled(True)
            self.stop.setEnabled(False)
            self.html.setEnabled(bool(self.output))
            if error:
                self.status.setText(error)
            else:
                done(value)
        th.progress.connect(self.status.setText)
        th.done.connect(finish)
        th.finished.connect(th.deleteLater)
        self.c._threads.append(th)
        th.start()

    def load(self,path):
        def task(progress):
            progress("Opening panorama…")
            from PIL import Image
            with Image.open(path) as im:
                if im.width!=im.height*2:
                    raise ValueError("Open a 2:1 equirectangular panorama.")
            return p.read(path,8192)
        def done(image):
            self.output = path
            self.root = Path(path).parent
            self.folder.setEnabled(True)
            self.viewer.image = image
            self.viewer.reset()
            self.status.setText("Drag to look around · Scroll to zoom · "+path)
            self.html.setEnabled(True)
        self.run(task,done)

    def open_pano(self):
        path,_ = QFileDialog.getOpenFileName(self,"Open panorama","","Panorama (*.jpg *.jpeg *.png *.webp)")
        if path:
            self.load(path)

    def export(self):
        dest,_ = QFileDialog.getSaveFileName(self,"Export offline viewer",str(Path(self.output).with_suffix(".html")),"HTML (*.html)")
        if dest:
            self.status.setText("Embedding panorama…")
            self.run(lambda progress:pano_web.export(self.output,dest),lambda _:self.status.setText("Saved "+dest))

    def check_coverage(self):
        import angle_check
        source = self.source
        if not Path(source).is_file():
            self.status.setText("Choose an approved render first.")
            return
        try:
            cad = pano_job.snapshot(self.c,bool(self.scene.currentIndex())) if self.mode.currentIndex() else None
        except Exception as ex:
            self.status.setText(str(ex))
            return
        refs = list(self.state.get("approved",[])) if self.memory.isChecked() else []
        fov = self.lens.value()
        n = 1024 if self.tier.currentText()=="1K" else 2048
        self.cancel = threading.Event()
        def task(progress):
            return angle_check.panorama(source,refs,cad,fov,n,angle_check.output_folder(),self.cancel,progress)
        def done(result):
            self.status.setText("Six local guides and masks saved.")
            angle_check.show(self,result)
        self.run(task,done,True)

    def generate(self):
        key = self.c.win.cloud_key()
        model,tier = self.model.currentData(),self.tier.currentText()
        if not key or not model or not Path(self.source).is_file():
            self.status.setText("Choose an approved render and a model, and check your cloud key.")
            return
        outdoor = bool(self.scene.currentIndex())
        use_cad = bool(self.mode.currentIndex())
        width = 4096<<self.size.currentIndex()
        state = dict(memory=self.memory.isChecked(),approved=list(self.state.get("approved",[])))
        fov = self.lens.value()
        self.cancel = threading.Event()
        source = self.source
        try:
            cad = pano_job.snapshot(self.c,outdoor) if use_cad else None
        except Exception as ex:
            self.status.setText(str(ex))
            return
        def price(progress):
            nonlocal cad
            progress("Checking for finished views and the price…")
            if cad and isinstance(cad[0],list):
                cad = (pano_job.site_mesh(cad[0]),*cad[1:])
            from mot_twin import finish_prompt
            sig = pano_job.signature(source,outdoor,model,tier,fov,cad,state,
                                     finish_prompt(getattr(self.c,"store",None)))
            old,done = pano_job.unfinished(self.c.win.outputs_dir(),sig)
            def estimate(count):
                if not count:
                    return "No new images to pay for"
                try:
                    return pano_job.quote(key,model,tier,use_cad,state["memory"],count)
                except Exception:
                    return "Estimate unavailable"
            return sig,old,done,estimate(6-done),estimate(6) if done else ""
        def confirm(value):
            sig,old,done,cost,full = value
            try:
                note = ""
                if state["memory"]:
                    note = "Scene Memory scans are extra. Approved views for scanning: "+str(1+len(state["approved"]))
                self.status.setText(cost)
                root = self.ask(old,done,cost,full,tier,note)
                if root is False:
                    return
                if root is None:
                    root = Path(tempfile.mkdtemp(prefix="MOT 360 ",dir=self.c.win.outputs_dir()))
                pano_job.remember(root,sig)
                self.root = root
                self.folder.setEnabled(True)
                def task(progress):
                    try:
                        return pano_job.render(self.c,source,root,outdoor,model,tier,width,
                                               fov,cad,state,key,self.cancel,progress)
                    except Exception as ex:
                        raise RuntimeError(str(ex)+"\nFinished views are kept. Press generate again to continue without paying for them twice.") from ex
                self.run(task,self.load,True)
            except Exception as ex:
                self.status.setText(str(ex))
        self.run(price,confirm)

    def ask(self,old,done,cost,full,tier,note):
        """False = cancel, None = a new run, a folder = continue that run."""
        box = QMessageBox(self)
        box.setWindowTitle("Generate panorama?")
        resume = None
        if old:
            resume = box.addButton(f"Continue ({6-done} to make)",QMessageBox.ButtonRole.AcceptRole)
            fresh = box.addButton("Start again (6 new)",QMessageBox.ButtonRole.ActionRole)
            text = (f"{done} of 6 views are already finished from an earlier try with the same settings.\n\n"
                    f"Continue: {cost}\nStart again: {full}\n\n{self.model.currentText()} · {tier} per view\n{note}")
        else:
            fresh = box.addButton("Generate",QMessageBox.ButtonRole.AcceptRole)
            text = (f"Six cloud images · {self.model.currentText()} · {tier} each\n{cost}\n{note}\n"
                    "Send the reference and guides and start generation?")
        cancel = box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(cancel)
        box.setTextFormat(Qt.TextFormat.PlainText)
        box.setText(text)
        box.exec()
        clicked = box.clickedButton()
        box.deleteLater()
        if resume is not None and clicked is resume:
            return old
        return None if clicked is fresh else False

    def reject(self):
        if self.busy:
            self.status.setText("Please wait for this request to finish. You can keep working in Studio.")
            return
        super().reject()


def show(canvas,node=None):
    d = getattr(canvas,"_studio360",None)
    if d is None:
        d = canvas._studio360 = Studio(canvas)
    if node and not d.busy:
        d.select(node.path,getattr(node,"scene_lock",{}))
        d.scene.setCurrentIndex(int(bool(getattr(node,"outdoor",False))))
    d.show()
    d.raise_()
    return d

