"""Director's Cut editing desk. The advanced card owns the project and all generation settings."""
import os
import tempfile
from pathlib import Path

from PySide6 import QtWidgets as W
from PySide6.QtCore import Qt, QTimer, QSize, QRect
from PySide6.QtGui import QPixmap, QIcon, QPainter, QColor, QPen
import look
import h3_profiles as hp
import mot_enhance
import arch_reference
import timeline_editor as TE
import node_timeline_edit as edit


def button(layout, text, fn, primary=False):
    b = W.QPushButton(text)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    if primary:
        b.setProperty("accent", True)
    else:
        b.setObjectName("cutTool")
    b.clicked.connect(lambda: fn())
    layout.addWidget(b)
    return b


def label(layout, text, style="cutMuted"):
    lab = W.QLabel(text)
    lab.setObjectName(style)
    layout.addWidget(lab)
    return lab


def row(parent):
    lay = W.QHBoxLayout()
    lay.setSpacing(6)
    parent.addLayout(lay)
    return lay


def panel(parent, stretch=0):
    f = W.QFrame()
    f.setObjectName("cutPanel")
    layout = W.QVBoxLayout(f)
    layout.setContentsMargins(10, 9, 10, 9)
    layout.setSpacing(8)
    parent.addWidget(f, stretch)
    return f, layout


def clip_key(c):
    return (c["path"], round(c["in"], 3))


class Inspection(W.QWidget):
    """Source resolution wipe. The filter is a preview, never baked into the timeline."""
    def __init__(self, source, filtered, parent):
        super().__init__(parent)
        self.images = (source, filtered)
        self.split = .5
        self.strength = 1.0
        self.full = False
        self.xoff = self.yoff = .5
        self.setCursor(Qt.CursorShape.SplitHCursor)
        self.setMinimumSize(320, 180)

    def mousePressEvent(self, e):
        self.drag = e.position()
        self.pan = e.button() == Qt.MouseButton.RightButton
        self.mouseMoveEvent(e)

    def mouseMoveEvent(self, e):
        if self.pan:
            delta = e.position()-self.drag
            self.drag = e.position()
            self.xoff = max(0,min(1,self.xoff-delta.x()/max(1,self.images[0].width()-self.width())))
            self.yoff = max(0,min(1,self.yoff-delta.y()/max(1,self.images[0].height()-self.height())))
        else:
            self.split = e.position().x()/self.width()
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor("#101114"))
        w,h = self.width(), self.height()
        size = self.images[0].size()
        if not self.full:
            size.scale(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRect(int((w-size.width())*self.xoff), int((h-size.height())*self.yoff), size.width(), size.height())
        x = int(self.split*w)
        p.drawPixmap(r,self.images[0])
        p.setClipRect(x,0,w,h)
        p.setOpacity(self.strength)
        p.drawPixmap(r,self.images[1])
        p.setOpacity(1.0)
        p.setClipping(False)
        p.setPen(QPen(look.tc("#b39a55"),2))
        p.drawLine(x,0,x,h)
        p.end()


def compare_frame(n):
    import node_media
    vw = n.tl_view
    c = vw.get(vw.sel) if vw.sel is not None else None
    if not c or not c["track"].startswith("V"):
        n.status.setText("Select a video clip to inspect its original frame.")
        return
    n.tl_prev.pause()
    sec = c["in"] + max(0, min(vw.t-c["start"], c["dur"]-.05))
    dlg = W.QDialog(n.canvas.window())
    dlg.setWindowTitle("Detail comparison  /  " + Path(c["path"]).name)
    dlg.resize(1060,680)
    box = W.QVBoxLayout(dlg)
    bar = row(box)
    label(bar, "Source", "cutTitle")
    bar.addStretch()
    label(bar, "Sharpening preview only", "cutTitle")
    with tempfile.TemporaryDirectory() as folder:
        files = [os.path.join(folder, k+".png") for k in ("source","preview")]
        try:
            node_media.run_ffmpeg(["-ss",str(sec),"-i",c["path"],"-filter_complex",
                "[0:v]split=2[a][b];[b]unsharp=5:5:0.65:3:3:0[sharp]",
                "-map","[a]","-frames:v","1",files[0],"-map","[sharp]","-frames:v","1",files[1]],30)
            pix = [QPixmap(f) for f in files]
            if any(pm.isNull() for pm in pix):
                raise ValueError("No frame available here.")
        except Exception as ex:
            n.status.setText(str(ex)[:130])
            return
    wipe = Inspection(*pix,dlg)
    box.addWidget(wipe,1)
    tools = row(box)
    label(tools, "Drag to compare   /   Right-drag at 100% to pan   /   Original file unchanged")
    tools.addStretch()
    label(tools, "Sharpness")
    amount = W.QSlider(Qt.Orientation.Horizontal)
    amount.setRange(0,100)
    amount.setValue(100)
    amount.setFixedWidth(120)
    def adjust(value):
        wipe.strength = value/100
        wipe.update()
    amount.valueChanged.connect(adjust)
    tools.addWidget(amount)
    def zoom():
        wipe.full = not wipe.full
        z.setText("Fit" if wipe.full else "100%")
        wipe.update()
    z = button(tools,"100%",zoom)
    button(tools,"Done",dlg.accept,True)
    dlg.exec()
    dlg.deleteLater()


class Desk(W.QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.node = None
        self.borrowed = []
        self.pool = {}
        self.signature = None
        root = W.QVBoxLayout(self)
        root.setContentsMargins(10,0,10,6)
        root.setSpacing(6)
        top = W.QHBoxLayout()
        top.setSpacing(6)
        root.addLayout(top,1)
        side, media = panel(top)
        side.setFixedWidth(230)
        head = row(media)
        label(head,"Media","cutTitle")
        head.addStretch()
        button(head,"+ Import",self.add)
        self.library = W.QListWidget()
        self.library.setObjectName("footage")
        self.library.setViewMode(W.QListView.ViewMode.IconMode)
        self.library.setMovement(W.QListView.Movement.Static)
        self.library.setResizeMode(W.QListView.ResizeMode.Adjust)
        self.library.setIconSize(QSize(82,48))
        self.library.setGridSize(QSize(88,79))
        self.library.setWordWrap(False)
        self.library.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.library.itemClicked.connect(self.pick)
        media.addWidget(self.library,1)
        button(media,"Add reference images",self.images)
        self.locks = button(media,"Architectural reference",lambda:arch_reference.show(self.node))
        self.enhance = button(media,"MOT Enhance",lambda:mot_enhance.show(self.node))
        button(media,"Film Studio",self.film)
        centre, screen = panel(top,1)
        centre.setMinimumWidth(280)
        head = row(screen)
        label(head,"Program","cutTitle")
        head.addStretch()
        button(head,"Compare  /  100%",lambda: compare_frame(self.node))
        self.screen = W.QVBoxLayout()
        screen.addLayout(self.screen,1)
        ctl = row(screen)
        self.time = label(ctl,"00:00:00:00","timecode")
        ctl.addStretch()
        button(ctl,"−1f",lambda:self.step(-1))
        self.play = button(ctl,"Play",lambda:edit._tl_play(self.node))
        button(ctl,"+1f",lambda:self.step(1))
        self.preview_switch = button(ctl,"Preview 2s",lambda:mot_enhance.switch_preview(self.node))
        self.preview_switch.hide()
        ctl.addStretch()
        self.length = label(ctl,"00:00")
        side, inspector = panel(top)
        side.setFixedWidth(302)
        label(inspector,"Shot inspector","cutTitle")
        scroll = W.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(W.QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = W.QWidget()
        scroll.setWidget(content)
        inspector.addWidget(scroll,1)
        fields = W.QVBoxLayout(content)
        fields.setContentsMargins(0,0,3,0)
        fields.setSpacing(8)
        label(fields,"MINIMAX H3    /    LOCAL")
        self.action = W.QComboBox()
        self.action.setSizeAdjustPolicy(W.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.action.activated.connect(self.action_change)
        fields.addWidget(self.action)
        label(fields,"RENDER PROFILE")
        modes = row(fields)
        self.modes = []
        for i, profile in enumerate(hp.PROFILES):
            b = button(modes,profile.name,lambda k=i:self.profile(k))
            b.setCheckable(True)
            b.setToolTip(profile.description + " • H3 rounds sizes to 32 pixels. Preserves guides and adds architectural detail instructions.")
            self.modes.append(b)
        self.mode = label(fields,"")
        self.mode.setWordWrap(True)
        self.full_takes = W.QCheckBox("Full-quality takes")
        self.full_takes.setToolTip("Finish every seed at the profile’s final resolution before review. Slower per take. For fast drafts, leave this off and finish your favourite.")
        self.full_takes.clicked.connect(self.change_quality)
        fields.addWidget(self.full_takes)
        opts = row(fields)
        label(opts,"Length")
        self.seconds = W.QDoubleSpinBox()
        self.seconds.setRange(2,14)
        self.seconds.setSingleStep(.5)
        self.seconds.setDecimals(1)
        self.seconds.setSuffix(" s")
        self.seconds.valueChanged.connect(self.duration_changed)
        opts.addWidget(self.seconds)
        self.ratio = W.QComboBox()
        self.ratio.activated.connect(self.set_ratio)
        opts.addWidget(self.ratio)
        label(fields,"MOTION PROMPT")
        self.prompt = W.QPlainTextEdit()
        self.prompt.setPlaceholderText("Describe the camera and subject movement…")
        self.prompt.setMinimumHeight(80)
        self.prompt.setMaximumHeight(126)
        self.prompt.textChanged.connect(self.update_prompt)
        fields.addWidget(self.prompt,1)
        seeds = row(inspector)
        self.hunt = W.QComboBox()
        self.hunt.addItems(["Seed Hunt off","2 seeds","3 seeds","4 seeds"])
        self.hunt.activated.connect(self.set_hunt)
        seeds.addWidget(self.hunt)
        self.seed = W.QSpinBox()
        self.seed.setRange(-1,2147483646)
        self.seed.setSpecialValueText("Random")
        self.seed.setToolTip("First seed. Enter a number to lock it, or select Random for a fresh seed.")
        self.seed.setKeyboardTracking(False)
        self.seed.valueChanged.connect(self.set_seed)
        seeds.addWidget(self.seed,1)
        self.random_seed = button(seeds,"↻",lambda:self.seed.setValue(-1))
        self.random_seed.setToolTip("Use random seeds")
        self.run = button(inspector,"Generate",self.generate,True)
        self.take_box = W.QWidget()
        take_row = W.QHBoxLayout(self.take_box)
        take_row.setContentsMargins(0,0,0,0)
        self.take = W.QComboBox()
        self.take.setMinimumContentsLength(6)
        self.take.setSizeAdjustPolicy(W.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.take.activated.connect(self.play_take)
        take_row.addWidget(self.take,1)
        button(take_row,"Play",lambda:self.play_take(self.take.currentIndex()))
        button(take_row,"Reuse seed",self.reuse_seed)
        inspector.addWidget(self.take_box)
        self.review = button(inspector,"Review in Advanced",self.win.toggle_cut)
        self.finalize = button(inspector,"Finish selected take",lambda:edit._take_add(self.node),True)
        self.message = label(inspector,"")
        self.message.setWordWrap(True)
        self.message.setMaximumHeight(47)
        bottom, seq = panel(root)
        header = row(seq)
        label(header,"Sequence","cutTitle")
        self.total = label(header,"")
        header.addStretch()
        button(header,"Undo",lambda:self.node.tl_view.undo_last())
        button(header,"Split",self.split)
        button(header,"−",lambda:self.node.tl_view.zoom(.8))
        button(header,"+",lambda:self.node.tl_view.zoom(1.25))
        button(header,"Fit",lambda:edit._tl_fit(self.node))
        self.render = button(header,"Render timeline",lambda:edit._tl_render(self.node),True)
        self.sequence = W.QVBoxLayout()
        seq.addLayout(self.sequence)
        self.poll = QTimer(self)
        self.poll.timeout.connect(self.sync)
        self.poll.setInterval(200)

    def mount(self, n):
        if self.node is n:
            return
        self.detach()
        self.node = n
        self.signature = None
        self.pool = {}
        for w, slot in ((n.tl_sc,self.sequence),(n.tl_prev,self.screen)):
            layout = w.parentWidget().layout()
            stub = W.QWidget()
            stub.setFixedSize(w.size())
            item = layout.replaceWidget(w,stub)
            if item is None:
                raise RuntimeError("Missing timeline layout")
            self.borrowed.append((layout,stub,w,w.minimumSize(),w.maximumSize(),w.sizePolicy()))
            w.setMinimumSize(0,0)
            w.setMaximumSize(16777215,16777215)
            slot.addWidget(w)
            w.show()
        n.tl_sc.setFixedHeight(174)
        n.tl_prev.setSizePolicy(W.QSizePolicy.Policy.Expanding,W.QSizePolicy.Policy.Expanding)
        self.action.clear()
        self.action.addItems([n.action.itemText(i).split(":")[0] for i in range(n.action.count())])
        self.ratio.clear()
        self.ratio.addItems([n.ratio.itemText(i) for i in range(n.ratio.count())])
        self.prompt.setPlainText(n.prompt.toPlainText())
        n.tl_view.compact_tracks = True
        n.tl_view._fit()
        n.tl_view.thumbs = self.pool
        self.sync()
        self.poll.start()
        QTimer.singleShot(0,self.fit)

    def fit(self):
        if self.node:
            edit._tl_fit(self.node)
            self.node.tl_view.set_playhead(self.node.tl_view.t)

    def detach(self):
        self.poll.stop()
        if self.node:
            self.node.tl_prev.pause()
            self.node.tl_view.compact_tracks = False
            self.node.tl_view._fit()
            self.node.tl_view.thumbs = {}
        for layout,stub,w,lo,hi,policy in self.borrowed:
            layout.replaceWidget(stub,w)
            w.setMinimumSize(lo)
            w.setMaximumSize(hi)
            w.setSizePolicy(policy)
            w.show()
            stub.deleteLater()
        self.borrowed.clear()
        self.node = None

    def action_change(self, i):
        self.node.action.setCurrentIndex(i)
        if i>=7:
            self.win.toggle_cut()
        else:
            self.sync()

    def profile(self,k):
        n = self.node
        hp.apply(n,hp.PROFILES[k])
        n.canvas.touch()
        self.sync()

    def set_ratio(self,i):
        self.node.ratio.setCurrentIndex(i)

    def duration_changed(self,v):
        if self.node:
            self.node.secs.setValue(v)

    def update_prompt(self):
        if self.node and self.prompt.toPlainText()!=self.node.prompt.toPlainText():
            self.node.prompt.setPlainText(self.prompt.toPlainText())

    def add(self):
        n = self.node
        edit._tl_add(n)
        edit._tl_fit(n)
        self.sync()

    def images(self):
        self.win.dir_inputs._add_dialog("image","Images (*.jpg *.jpeg *.png *.webp *.bmp)","Reference images")
        self.sync()

    def film(self):
        import film_studio
        panel = self.win.dir_inputs
        before = {v.path for v in panel.nodes["video"]}
        film_studio.show(self.win.director,panel=panel)
        n = self.node
        if n:
            before.update(c["path"] for c in n.tl_view.m["clips"])
            added = [v.path for v in panel.nodes["video"] if v.path and v.path not in before]
            if added:
                n.items.extend(dict(path=p,gen=False) for p in added)
                n.refresh(len(n.items)-1)
                self.fit()

    def split(self):
        n = self.node
        if n.tl_view.split_selected():
            edit._tl_release(n)
        else:
            n.status.setText("Select a clip and move the playhead inside it.")

    def step(self,delta):
        view = self.node.tl_view
        self.node.tl_prev.pause()
        view.set_playhead(max(0,min(TE.length(view.m),view.t+delta/view.m.get("fps",24))))

    def pick(self,item):
        n = self.node
        view = n.tl_view
        c = view.get(item.data(Qt.ItemDataRole.UserRole))
        if c:
            view.sel = c["id"]
            view.on_select(c)
            view.set_playhead(c["start"]+.01)
            n.tl_sc.ensureVisible(int(view.x_of(view.t)),0)
        else:
            path = item.toolTip()
            if os.path.isfile(path):
                from PySide6.QtGui import QDesktopServices
                from PySide6.QtCore import QUrl
                QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    def change_quality(self,checked):
        if self.node:
            self.node.full_takes = checked
            self.node.canvas.touch()
            self.sync()

    def set_hunt(self,index):
        if self.node:
            if index:
                self.node.hunt_n.setCurrentIndex(index-1)
            self.node.hunt_btn.setChecked(index>0)
            self.sync()

    def set_seed(self,value):
        if self.node:
            self.node.fixed_seed = value
            self.node.canvas.touch()

    def play_take(self,index):
        n = self.node
        pending = edit._pend(n)
        if pending and 0 <= index < len(pending["takes"]):
            n.tk_sel = index
            take = pending["takes"][index]
            mot_enhance.preview_in_studio(n,take.get("preview") or take["path"])
            self.sync()

    def reuse_seed(self):
        pending = edit._pend(self.node)
        i = self.take.currentIndex()
        if pending and 0 <= i < len(pending["takes"]):
            value = (pending["takes"][i].get("recipe") or {}).get("seed")
            if isinstance(value,int):
                self.seed.setValue(value)
                self.set_hunt(0)

    def generate(self):
        n = self.node
        if not n.busy and n.action.currentIndex() in (0,1,2,4,5):
            v = n.tl_view
            c = v.get(v.sel) if v.sel is not None else None
            if c is None or not c["track"].startswith("V"):
                n.status.setText("Select a video clip first.")
                return
            i = next((i for i,it in enumerate(n.items) if it["path"]==c["path"]),None)
            if i is None:
                n.items.append(dict(path=c["path"],gen=False))
                i = len(n.items)-1
                n.refresh(i)
            n.lst.setCurrentRow(i)
        n.canvas.run_or_stop(n)
        self.sync()

    def sync(self):
        n = self.node
        if not n:
            return
        vw = n.tl_view
        clips = vw.m["clips"]
        refs = [p.path for group in self.win.dir_inputs.nodes.values() for p in group if p.path]
        sig = (tuple((c["id"],clip_key(c)) for c in clips),tuple(refs))
        if sig!=self.signature:
            self.signature = sig
            self.library.clear()
            if not clips:
                n.tl_prev.setText("Import a clip or add reference images to start")
            for c in clips:
                it = W.QListWidgetItem(Path(c["path"]).stem, self.library)
                it.setToolTip(c["path"])
                it.setData(Qt.ItemDataRole.UserRole,c["id"])
            for path in refs:
                if not any(c["path"]==path for c in clips):
                    it = W.QListWidgetItem(Path(path).stem,self.library)
                    it.setToolTip(path)
                    if Path(path).suffix.lower() in (".png",".jpg",".jpeg",".webp",".bmp"):
                        it.setIcon(QIcon(path))
            self.thumbnails(clips)
        fps = vw.m.get("fps",24)
        s = int(vw.t)
        self.time.setText("%02d:%02d:%02d:%02d"%(s//3600,s//60%60,s%60,int((vw.t-s)*fps+.0001)))
        self.length.setText("%.1f s"%TE.length(vw.m))
        self.total.setText("%d clips   /   %g fps"%(len(clips),fps))
        self.preview_switch.setVisible(bool(n.tl_prev.preview_cache))
        self.preview_switch.setText("Timeline" if n.tl_prev.previewing else "Replay 2s")
        if n.tl_prev.previewing:
            pos,dur = n.tl_prev.proxy._pos
            self.time.setText("Preview %.2fs" % (pos/1000))
            self.length.setText("%.2fs" % (dur/1000))
        self.play.setText(n.tl_playbtn.text())
        self.play.setEnabled(n.tl_playbtn.isEnabled())
        self.render.setEnabled(bool(clips) and not n.busy)
        self.action.setCurrentIndex(n.action.currentIndex())
        self.ratio.setCurrentIndex(n.ratio.currentIndex())
        self.seconds.blockSignals(True)
        self.seconds.setValue(n.secs.value())
        self.seconds.blockSignals(False)
        self.mode.setText(n.res.currentText().split(" ")[0]+"   ·   "+("Direct","Half-size draft","Dual stage","Half-size draft + dual stage")[n.draft.currentIndex()])
        profile = hp.current(n)
        self.full_takes.setChecked(n.full_takes)
        self.full_takes.setEnabled(bool(profile) and n.action.currentIndex() in (0,1,2,4,6) and not n.busy)
        if profile:
            final = n.full_takes or n.action.currentIndex()==5 or (n.action.currentIndex()==0 and n.steps.currentIndex()>0)
            self.mode.setText((f"{profile.final}p final · Dual stage · Sharp LMS" if final else
                               f"{profile.preview}p draft → {profile.final}p on Finish"))
        for i,b in enumerate(self.modes):
            b.setChecked(profile == hp.PROFILES[i])
            b.setEnabled(not n.busy)
        pending = edit._pend(n)
        ready = bool(pending and not n.busy)
        can_seed = n.action.currentIndex() in (0,1,2,4,6) and not n.busy
        single = not (n.action.currentIndex()==0 and n.steps.currentIndex()>0)
        self.hunt.setCurrentIndex(n.takes.currentIndex() if single and n.action.currentIndex() in (0,1,2,4,6) else 0)
        self.hunt.setEnabled(can_seed and single)
        self.hunt.setToolTip("Choose how many takes to compare." if single else "Seed Hunt requires a single extension step.")
        self.locks.setEnabled(not n.busy)
        locked = [title for key,title in (("geometry","Geometry"),("materials","Materials")) if n.arch_reference.get(key)]
        self.locks.setText(" + ".join(locked)+" · On" if locked else "Architectural reference")
        self.enhance.setEnabled(not n.busy)
        self.enhance.setText("MOT Enhance · Auto" if n.enhance_options["auto"] else "MOT Enhance")
        self.seed.setEnabled(can_seed)
        self.random_seed.setEnabled(can_seed)
        if not self.seed.hasFocus() and self.seed.value()!=n.fixed_seed:
            self.seed.blockSignals(True)
            self.seed.setValue(n.fixed_seed)
            self.seed.blockSignals(False)
        self.take_box.setVisible(ready)
        if ready:
            labels = ["%d · %s" % (i+1,(t.get("recipe") or {}).get("seed","—")) + (" · Soft?" if t.get("soft") else "")
                      for i,t in enumerate(pending["takes"])]
            if labels != [self.take.itemText(i) for i in range(self.take.count())]:
                self.take.clear()
                self.take.addItems(labels)
            self.take.setCurrentIndex(min(n.tk_sel,len(labels)-1))
        self.review.setVisible(ready)
        self.finalize.setVisible(ready)
        if ready:
            self.finalize.setText(("Finish draft" if pending.get("draft") else "Add full take") + " %d of %d" % (min(n.tk_sel+1,len(pending["takes"])),len(pending["takes"])))
        preview = profile and not n.full_takes and n.action.currentIndex() in (0,1,2,4,6) and not (n.action.currentIndex()==0 and n.steps.currentIndex()>0)
        self.run.setText("Stop" if n.busy else ("Draft  /  " if preview else "Generate  /  ")+self.action.currentText())
        self.message.setText(n.status.text() or "Select a clip or add your reference images.")
        self.message.setToolTip(n.status.text())
        if not self.prompt.hasFocus() and self.prompt.toPlainText()!=n.prompt.toPlainText():
            self.prompt.setPlainText(n.prompt.toPlainText())
        if vw.sel is not None:
            for i,c in enumerate(clips):
                if c["id"]==vw.sel and self.library.currentRow()!=i:
                    self.library.setCurrentRow(i)
                    break

    def thumbnails(self, clips):
        from PySide6.QtCore import QRunnable, QThreadPool, QObject, Signal
        import node_media
        class Result(QObject):
            ready = Signal(object,bytes)
        class Decode(QRunnable):
            def __init__(self,key,result):
                super().__init__()
                self.key,self.result=key,result

            def run(self):
                path,t=self.key
                try:
                    with tempfile.TemporaryDirectory() as tmp:
                        out = Path(tmp)/"poster.jpg"
                        node_media.run_ffmpeg(["-ss",str(t),"-i",path,"-frames:v","1","-vf","scale=192:-2",str(out)],12)
                        self.result.ready.emit(self.key,out.read_bytes())
                except Exception:
                    pass
        if not hasattr(self,"jobs"):
            self.jobs = QThreadPool(self)
            self.jobs.setMaxThreadCount(2)
            self.results = Result(self)
            self.results.ready.connect(self.decoded,Qt.ConnectionType.QueuedConnection)
        self.jobs.clear()
        pending = set()
        for c in clips:
            key = clip_key(c)
            if key in self.pool:
                self.icon(key)
            elif key not in pending and c["track"].startswith("V") and os.path.isfile(key[0]):
                pending.add(key)
                self.jobs.start(Decode(key,self.results))

    def decoded(self,key,data):
        if not self.node:
            return
        pix = QPixmap()
        if pix.loadFromData(data):
            self.pool[key]=pix
            self.icon(key)
            self.node.tl_view.update()

    def icon(self,key):
        for i,c in enumerate(self.node.tl_view.m["clips"]):
            if clip_key(c)==key and self.library.item(i):
                self.library.item(i).setIcon(QIcon(self.pool[key]))
