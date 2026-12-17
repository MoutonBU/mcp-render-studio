"""User-initiated, silent Windows region recording for motion references."""
import ctypes
import os
from pathlib import Path
import uuid

from PySide6 import QtWidgets as W
from PySide6.QtCore import QElapsedTimer, QProcess, QRect, QTimer, Qt
from PySide6.QtGui import QColor, QPainter, QPen


def pixels(origin, rect, ratio):
    # Windows screen origins are native. Only local logical coordinates scale.
    x,y = round(rect.x()*ratio),round(rect.y()*ratio)
    w = int((rect.x()+rect.width())*ratio)-x
    h = int((rect.y()+rect.height())*ratio)-y
    return origin.x()+x,origin.y()+y,w//2*2,h//2*2


def command(area, fps, cursor, path, still=False):
    x,y,w,h = area
    args = ["-hide_banner","-loglevel","error","-n","-f","gdigrab","-draw_mouse",str(int(cursor)),
            "-framerate",str(fps),"-offset_x",str(x),"-offset_y",str(y),"-video_size",f"{w}x{h}","-i","desktop","-an"]
    if still:
        return args+["-frames:v","1","-update","1",str(path)]
    return args+["-c:v","libx264","-preset","veryfast","-crf","16","-pix_fmt","yuv420p",
                 "-r",str(fps),"-movflags","+faststart",str(path)]


class Region(W.QDialog):
    def __init__(self, screen):
        super().__init__(None, Qt.FramelessWindowHint|Qt.WindowStaysOnTopHint|Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setScreen(screen)
        self.setGeometry(screen.geometry())
        self.setCursor(Qt.CrossCursor)
        self.start = None
        self.box = QRect()

    def mousePressEvent(self,event):
        if event.button()!=Qt.LeftButton:
            self.reject()
            return
        self.start = event.position().toPoint()

    def mouseMoveEvent(self,event):
        if self.start is not None:
            self.box = QRect(self.start,event.position().toPoint()).normalized().intersected(self.rect())
            self.update()

    def mouseReleaseEvent(self,event):
        self.mouseMoveEvent(event)
        if min(self.box.width(),self.box.height())>=32:
            self.accept()

    def paintEvent(self,event):
        p = QPainter(self)
        p.fillRect(self.rect(),QColor(6,10,12,120))
        p.setPen(QPen(QColor("#c5f879"),2))
        p.drawText(self.rect().adjusted(0,30,0,0),Qt.AlignHCenter|Qt.AlignTop,
                   "Drag to frame your shot     •     Esc to cancel")
        if not self.box.isEmpty():
            p.setCompositionMode(QPainter.CompositionMode_Source)
            p.fillRect(self.box,QColor(0,0,0,1))
            p.drawRect(self.box)
            w,h = pixels(self.geometry().topLeft(),self.box,self.devicePixelRatioF())[2:]
            p.setCompositionMode(QPainter.CompositionMode_SourceOver)
            p.drawText(self.box,Qt.AlignCenter,f"{w} × {h}")
        p.end()


def reference(node,path,seconds):
    import timeline_editor as te
    import node_timeline_edit as edit
    m = edit._model(node)
    refs = {t["id"] for t in m["tracks"] if t.get("ref")}
    taken = {it["path"] for it in node.items if it.get("ref")}
    taken.update(c["path"] for c in m["clips"] if c["track"] in refs)
    if len(taken)>=3:
        return False
    node.tl_view.snapshot()
    tid = next((t["id"] for t in m["tracks"] if t["id"] in refs),None)
    if not tid:
        tid = next((t["id"] for t in m["tracks"] if t["kind"]=="video" and t["id"]!="V1"
                    and not t.get("mask") and not te.clips_on(m,t["id"])),None) or te.add_track(m,"video")
        te.track(m,tid)["ref"] = True
    start = max([te.clip_end(c) for c in te.clips_on(m,tid)] or [0.])
    te.add_clip(m,tid,path,seconds,start=start)
    node.tl_view.changed()
    edit._tl_release(node)
    for item in node.items:
        if item["path"]==path:
            item["recorded_ref"] = True
    node.refresh()
    edit._tl_fit(node)
    return True


class Recorder(W.QDialog):
    def __init__(self,win,canvas=None,node=None,desk=None):
        super().__init__(win,Qt.Dialog|Qt.WindowStaysOnTopHint)
        self.setWindowTitle("MOT  /  Screen capture")
        self.setMinimumWidth(390)
        self.win,self.canvas,self.node,self.desk = win,canvas,node,desk
        self.area = None
        self.path = None
        self.proc = QProcess(self)
        self.proc.finished.connect(self.capture_finished)
        self.proc.errorOccurred.connect(self.failed)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.elapsed = QElapsedTimer()
        self.hotkey = False
        layout = W.QVBoxLayout(self)
        self.settings = W.QWidget()
        grid = W.QGridLayout(self.settings)
        self.screen_box = W.QComboBox()
        for i,screen in enumerate(W.QApplication.screens()):
            self.screen_box.addItem(f"Display {i+1}   ·   {screen.name()}",screen)
            if screen == win.screen():
                self.screen_box.setCurrentIndex(i)
        grid.addWidget(self.screen_box,0,0,1,2)
        self.screen_box.currentIndexChanged.connect(self.reset_area)
        for i,(label,fn) in enumerate([("Select area",self.select),("Full display",self.full)]):
            b = W.QPushButton(label)
            b.clicked.connect(fn)
            grid.addWidget(b,1,i)
        self.fps = W.QComboBox()
        self.fps.addItems(["24 fps","30 fps","60 fps"])
        self.fps.setCurrentIndex(1)
        self.cursor = W.QCheckBox("Include cursor")
        grid.addWidget(self.fps,2,0)
        grid.addWidget(self.cursor,2,1)
        self.use = W.QCheckBox("Add to Ref track" if node else "Add to workspace")
        self.use.setChecked(True)
        grid.addWidget(self.use,3,0,1,2)
        self.limit = W.QCheckBox("Stop at 15 seconds  ·  H3 reference limit")
        self.limit.setChecked(node is not None)
        grid.addWidget(self.limit,4,0,1,2)
        layout.addWidget(self.settings)
        self.status = W.QLabel()
        self.status.setWordWrap(True)
        self.status.setTextFormat(Qt.PlainText)
        layout.addWidget(self.status)
        buttons = W.QHBoxLayout()
        layout.addLayout(buttons)
        self.photo = W.QPushButton("Screenshot")
        self.photo.clicked.connect(lambda: self.begin(True))
        buttons.addWidget(self.photo)
        self.action = W.QPushButton("Record")
        self.action.setProperty("accent",True)
        self.action.clicked.connect(self.toggle)
        buttons.addWidget(self.action)
        self.reset_area()

    def reset_area(self):
        self.area = None
        self.status.setText("Choose an area. Records visible pixels only, without audio.")
        self.action.setEnabled(False)
        self.photo.setEnabled(False)

    def full(self):
        screen = self.screen_box.currentData()
        self.set_area(screen,QRect(0,0,screen.size().width(),screen.size().height()))

    def select(self):
        screen = self.screen_box.currentData()
        self.setWindowOpacity(0)
        overlay = Region(screen)
        if overlay.exec():
            self.set_area(screen,overlay.box)
        overlay.deleteLater()
        self.setWindowOpacity(1)

    def set_area(self,screen,rect):
        self.display = (screen.name(),screen.geometry(),screen.devicePixelRatio())
        self.area = pixels(screen.geometry().topLeft(),rect,screen.devicePixelRatio())
        self.status.setText("%d × %d px   ·   Silent   ·   3 second countdown"%self.area[2:])
        self.action.setEnabled(True)
        self.photo.setEnabled(True)

    def toggle(self):
        if self.path is None:
            self.begin(False)
        else:
            self.stop()

    def begin(self,still):
        if self.display not in [(s.name(),s.geometry(),s.devicePixelRatio()) for s in W.QApplication.screens()]:
            self.reset_area()
            self.status.setText("Display layout changed. Please select the area again.")
            return
        self.still = still
        self.path = Path(self.win.outputs_dir())/("MOT Capture "+uuid.uuid4().hex[:10]+(".png" if still else ".mp4"))
        self.settings.hide()
        self.photo.hide()
        self.action.setText("Cancel")
        self.elapsed.start()
        self.started = False
        self.timer.start(100)
        self.tick()
        self.adjustSize()

    def tick(self):
        ms = self.elapsed.elapsed()
        if not self.started:
            if ms<3000:
                self.status.setText("Capture starts in %d…"%(3-ms//1000))
                return
            import node_media
            exe = node_media.ffmpeg_exe()
            if not exe:
                self.finish("Video recorder unavailable.")
                return
            self.started = True
            self.elapsed.restart()
            self.action.setText("Stop and save")
            hwnd = ctypes.c_void_p(int(self.winId()))
            user = ctypes.windll.user32
            if not user.SetWindowDisplayAffinity(hwnd,0x11):
                self.finish("Could not exclude the controls from capture. Check Windows display settings.")
                return
            self.hotkey = user.RegisterHotKey(hwnd,1729,0x4003,0x79)  # Ctrl+Alt+F10
            args = command(self.area,int(self.fps.currentText()[:2]),self.cursor.isChecked(),self.path,self.still)
            if self.limit.isChecked() and not self.still:
                args[-1:-1] = ["-t","15"]
            self.proc.start(exe,args)
        else:
            seconds = ms//1000
            self.status.setText("●  Recording   %02d:%02d"%(seconds//60,seconds%60)+
                                ("    ·    Ctrl+Alt+F10 to stop" if self.hotkey else ""))

    def nativeEvent(self,kind,message):
        if getattr(self,"hotkey",False):
            from ctypes.wintypes import MSG
            msg = MSG.from_address(int(message))
            if msg.message==0x0312 and msg.wParam==1729:
                self.stop()
                return True,0
        return super().nativeEvent(kind,message)

    def stop(self):
        if not self.started:
            self.finish("Cancelled.")
            return
        self.timer.stop()
        self.action.setEnabled(False)
        self.status.setText("Saving…")
        self.proc.write(b"q\n")

    def failed(self,error):
        if error==QProcess.FailedToStart:
            self.finish("Could not start the recorder.")

    def capture_finished(self,code,status):
        path = str(self.path)
        if code or not self.path.is_file() or not self.path.stat().st_size:
            self.finish("Recording failed. "+bytes(self.proc.readAllStandardError()).decode(errors="replace")[-200:])
            return
        note = "Saved "
        try:
            if self.use.isChecked():
                if self.still:
                    if self.node and getattr(self.win,"dir_inputs",None) and self.win.dir_inputs.tnode is self.node:
                        inputs = self.win.dir_inputs
                        inputs.add_path("image",path)
                        note = ("Added to reference images. " if any(p.path==path for p in inputs.nodes["image"])
                                else "Image inputs full. Saved ")
                    else:
                        canvas = self.node.canvas if self.node else self.canvas
                        canvas.add_image(path,canvas._view_center())
                elif self.node:
                    import node_vedit
                    seconds = node_vedit._clip_info(path)[0]
                    if seconds<=0:
                        note = "Unable to read duration. Saved "
                    elif reference(self.node,path,seconds):
                        note = "Added to Ref track. "
                    else:
                        note = "Three references already in use. Saved "
                else:
                    self.canvas.add_media("vfile",path,self.canvas._view_center())
                if self.desk:
                    self.desk.sync()
        except Exception as error:
            note = f"Import failed ({error}). Saved "
        self.finish(note+path)

    def finish(self,message):
        self.timer.stop()
        if os.name=="nt":
            hwnd = ctypes.c_void_p(int(self.winId()))
            if self.hotkey:
                ctypes.windll.user32.UnregisterHotKey(hwnd,1729)
                self.hotkey = False
            ctypes.windll.user32.SetWindowDisplayAffinity(hwnd,0)
        self.path = None
        self.status.setText(message)
        self.action.setText("Record")
        self.action.setEnabled(True)
        self.settings.show()
        self.photo.show()
        self.adjustSize()

    def reject(self):
        if self.path is not None:
            self.stop()
        else:
            super().reject()


def show(win,canvas=None,node=None,desk=None):
    dialog = Recorder(win,canvas,node,desk)
    dialog.exec()
    dialog.deleteLater()
