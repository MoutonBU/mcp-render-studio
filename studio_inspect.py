"""Director's Cut pixel inspection. Decode time-matched pairs off the UI thread."""
import os
import shutil
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2 as cv
from PySide6 import QtWidgets as W
from PySide6.QtCore import Qt,QTimer,QRectF,QPointF
from PySide6.QtGui import QColor,QImage,QPainter,QPen,QShortcut,QKeySequence


class Meter:
    def __init__(self):
        self.value = "GPU —"
        self.next = 0
        self.busy = False

    def sample(self):
        if time.monotonic() >= self.next and not self.busy:
            self.next = time.monotonic()+1
            self.busy = True
            threading.Thread(target=self._read,daemon=True).start()
        return self.value

    def _read(self):
        try:
            exe = shutil.which("nvidia-smi")
            if not exe:
                return
            result = subprocess.run([exe,"--query-gpu=utilization.gpu","--format=csv,noheader,nounits"],
                                    capture_output=True,text=True,timeout=3,
                                    creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            values = [f"GPU {i+1}  {v.strip()}%" for i,v in enumerate(result.stdout.splitlines())
                      if v.strip().isdigit()]
            self.value = "    ".join(values) or "GPU —"
        except (OSError,subprocess.TimeoutExpired):
            self.value = "GPU —"
        finally:
            self.busy = False


meter = Meter()


def original_index(index,rate,original_rate,offset):
    # Match the centre of each output frame to the containing source frame.
    return round(offset*original_rate)+int((index+.5)*original_rate/rate)


class PairReader:
    def __init__(self,source,result,offset):
        self.offset = offset
        def open_clip(path):
            if hasattr(cv,"CAP_PROP_N_THREADS"):
                cap = cv.VideoCapture(str(path),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,4])
                if cap.isOpened():
                    return cap
            return cv.VideoCapture(str(path))
        self.streams = [open_clip(path) for path in (source,result)]
        self.last = [-1,-1]
        self.images = [None,None]
        self.rates = [cap.get(cv.CAP_PROP_FPS) or 24 for cap in self.streams]
        self.count = int(self.streams[1].get(cv.CAP_PROP_FRAME_COUNT))
        self.limit = int(self.streams[0].get(cv.CAP_PROP_FRAME_COUNT))
        if not self.count or not self.limit:
            self.close()
            raise ValueError("Could not read both clips for comparison.")

    def frame(self,index):
        before = min(self.limit-1,original_index(index,self.rates[1],self.rates[0],self.offset))
        for i,j in enumerate((before,index)):
            cap = self.streams[i]
            if self.last[i]==j:
                continue
            if j!=self.last[i]+1:
                if self.last[i]<j<=self.last[i]+6:
                    for _ in range(j-self.last[i]-1):
                        cap.grab()
                else:
                    cap.set(cv.CAP_PROP_POS_FRAMES,j)
            ok,frame = cap.read()
            if not ok:
                raise ValueError("Frame unavailable. Check that both clips are still on disk.")
            h,w = frame.shape[:2]
            self.images[i] = QImage(frame.data,w,h,frame.strides[0],QImage.Format.Format_BGR888).copy()
            self.last[i] = j
        return index,before,tuple(self.images)

    def close(self):
        for cap in self.streams:
            cap.release()


class Wipe(W.QWidget):
    def __init__(self):
        super().__init__()
        self.images = None
        self.split = .5
        self.zoom = self.mode = 0
        self.center = QPointF(.5,.5)
        self.drag = None
        self.setMinimumSize(320,180)
        self.setCursor(Qt.CursorShape.SplitHCursor)

    def bounds(self):
        image = self.images[1]
        scale = self.zoom/self.devicePixelRatioF() if self.zoom else min(self.width()/image.width(),self.height()/image.height())
        w,h = image.width()*scale,image.height()*scale
        return QRectF((self.width()-w)*(self.center.x() if w>self.width() else .5),
                      (self.height()-h)*(self.center.y() if h>self.height() else .5),w,h)

    def mousePressEvent(self,e):
        if not self.images:
            return
        self.drag = e.position()
        self.pan = e.button()==Qt.MouseButton.RightButton or self.mode!=0
        self.mouseMoveEvent(e)

    def mouseMoveEvent(self,e):
        if self.drag is None:
            return
        pos = e.position()
        if self.pan:
            r = self.bounds()
            delta = pos-self.drag
            if r.width()>self.width():
                self.center.setX(max(0,min(1,self.center.x()-delta.x()/(r.width()-self.width()))))
            if r.height()>self.height():
                self.center.setY(max(0,min(1,self.center.y()-delta.y()/(r.height()-self.height()))))
        else:
            self.split = max(0,min(1,pos.x()/self.width()))
        self.drag = pos
        self.update()

    def mouseReleaseEvent(self,e):
        self.drag = None

    def paintEvent(self,event):
        p = QPainter(self)
        p.fillRect(self.rect(),QColor("#090b0c"))
        if self.images:
            rect = self.bounds()
            x = round(self.width()*self.split)
            for i,image in enumerate(self.images):
                if self.mode and self.mode!=i+1:
                    continue
                if i and not self.mode:
                    p.setClipRect(x,0,self.width()-x,self.height())
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform,self.zoom<2)
                p.drawImage(rect,image)
            p.setClipping(False)
            if not self.mode:
                p.setPen(QPen(QColor("#b9ec76"),2))
                p.drawLine(x,0,x,self.height())
                p.setBrush(QColor("#b9ec76"))
                p.drawRoundedRect(x-4,self.height()//2-18,8,36,4,4)
        p.end()


class Inspector(W.QDialog):
    def __init__(self,parent,reader,start=0,preview=True,speed=""):
        super().__init__(parent)
        self.reader = reader
        self.setWindowTitle("MOT Enhance   /   Detail inspection")
        self.resize(1180,780)
        self.view = Wipe()
        self.speed = speed
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.future = None
        self.rate = reader.rates[1]
        self.first = min(start,reader.count-1)
        self.end = min(reader.count,self.first+round(2*self.rate)) if preview else reader.count
        self.desired = self.first
        self.shown = -1
        self.playing = False
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(16,12,16,12)
        top = W.QHBoxLayout()
        layout.addLayout(top)
        self.mode = W.QComboBox()
        self.mode.addItems(["Original   |   Enhanced","Original only","Enhanced only"])
        self.mode.currentIndexChanged.connect(self.change_view)
        top.addWidget(self.mode)
        top.addStretch()
        self.gpu = W.QLabel()
        top.addWidget(self.gpu)
        top.addSpacing(16)
        self.zoom = W.QComboBox()
        self.zoom.addItems(["Fit","100%","200%","400%"])
        self.zoom.currentIndexChanged.connect(self.change_view)
        top.addWidget(self.zoom)
        layout.addWidget(self.view,1)
        self.info = W.QLabel("Decoding frames…")
        layout.addWidget(self.info)
        controls = W.QHBoxLayout()
        layout.addLayout(controls)
        def button(text,fn):
            b = W.QPushButton(text)
            b.setAutoDefault(False)
            b.clicked.connect(lambda:fn())
            controls.addWidget(b)
            return b
        button("−1f",lambda:self.step(-1))
        self.play = button("Play",self.toggle)
        button("+1f",lambda:self.step(1))
        self.slider = W.QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(self.first,self.end-1)
        self.slider.sliderPressed.connect(self.pause)
        self.slider.valueChanged.connect(self.seek)
        controls.addWidget(self.slider,1)
        self.loop = W.QCheckBox("Loop")
        self.loop.setChecked(preview)
        controls.addWidget(self.loop)
        button("Close",self.accept)
        for key,fn in (("Space",self.toggle),("Left",lambda:self.step(-1)),("Right",lambda:self.step(1))):
            QShortcut(QKeySequence(key),self,activated=fn)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(10)
        self.t0 = time.monotonic()
        self.played = 0
        self.display_rate = ""
        self.next_sample = 0

    def change_view(self):
        self.view.mode = self.mode.currentIndex()
        self.view.zoom = (0,1,2,4)[self.zoom.currentIndex()]
        self.view.update()

    def pause(self):
        self.playing = False
        if self.shown>=0:
            self.desired = self.shown
        self.display_rate = ""
        self.play.setText("Play")

    def toggle(self):
        if self.playing:
            self.pause()
        else:
            if self.desired>=self.end-1:
                self.desired = self.first
            self.playing = True
            self.play.setText("Pause")
            self.next_frame = time.monotonic()+1/self.rate

    def step(self,delta):
        self.seek((self.shown if self.playing and self.shown>=0 else self.desired)+delta)

    def seek(self,index):
        self.pause()
        self.desired = max(self.first,min(index,self.end-1))

    def tick(self):
        now = time.monotonic()
        if now>=self.next_sample:
            self.gpu.setText("    ".join(filter(None,[meter.sample(),self.speed,self.display_rate])))
            self.next_sample = now+.5
        if self.future and self.future.done():
            future,self.future = self.future,None
            try:
                i,j,images = future.result()
            except Exception as ex:
                self.pause()
                self.timer.stop()
                self.info.setText(str(ex))
                return
            if self.playing or i==self.desired:
                self.shown = i
                self.view.images = images
                self.view.update()
                self.slider.blockSignals(True)
                self.slider.setValue(i)
                self.slider.blockSignals(False)
                a,b = images
                self.info.setText(f"Original  {a.width()} × {a.height()}   f{j+1}      |      Enhanced  {b.width()} × {b.height()}   f{i+1}       ·       Drag divider   /   Right-drag to pan")
                if self.playing:
                    self.played += 1
                if now-self.t0>=1:
                    self.display_rate = f"View {self.played/(now-self.t0):.1f} fps" if self.playing else ""
                    self.played,self.t0 = 0,now
        if self.playing and now>=self.next_frame and self.shown==self.desired:
            if self.desired+1<self.end:
                self.desired += 1
            elif self.loop.isChecked():
                self.desired = self.first
            else:
                self.pause()
            self.next_frame = max(self.next_frame+1/self.rate,now)
        if self.future is None and self.shown!=self.desired:
            self.future = self.executor.submit(self.reader.frame,self.desired)

    def shutdown(self):
        self.timer.stop()
        self.executor.shutdown(wait=True)
        self.reader.close()


def show(node):
    player = node.tl_prev
    data = getattr(player,"inspection",None)
    if not data:
        node.status.setText("Run Preview 2s or Enhance clip to compare the actual result.")
        return
    clip,result,preview,speed = data
    player.pause()
    import node_timeline_edit as edit
    edit._tl_set_play_text(node)
    with tempfile.TemporaryDirectory() as folder:
        if preview and player.preview_cache and not Path(result).is_file():
            result = Path(folder)/"preview.mp4"
            result.write_bytes(player.preview_cache[1])
        try:
            reader = PairReader(clip["path"],result,clip.get("in",0))
        except (ValueError,OSError,cv.error) as exc:
            node.status.setText(str(exc))
            return
        dialog = Inspector(node.canvas.window(),reader,preview=preview,speed=speed)
        dialog.setWindowTitle("MOT Enhance   /   "+Path(clip["path"]).name+"   →   "+Path(data[1]).name)
        try:
            if preview:
                dialog.toggle()
            dialog.exec()
        finally:
            dialog.shutdown()
            dialog.deleteLater()
