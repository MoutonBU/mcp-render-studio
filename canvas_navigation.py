"""Workspace navigation. All editing stays on the original canvas."""
import os
from pathlib import Path
from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
from PySide6.QtCore import Qt


def align(canvas, card, pos):
    nav = canvas.nav
    nav.guides = []
    if canvas.scene().mouseGrabberItem() is not card or len(canvas.scene().selectedItems())>1:
        return None,None
    radius = 7 / max(.2,canvas.transform().m11())
    result = []
    for axis, (value,size) in enumerate(((pos.x(),card.w),(pos.y(),card.h))):
        best = radius
        target = None
        for other in canvas.nodes:
            if other is card or getattr(other,"folded",False):
                continue
            start,span = (other.x(),other.w) if axis==0 else (other.y(),other.h)
            for ratio in (0,.5,1):
                dest = start + span*ratio
                delta = dest - value - size*ratio
                if abs(delta)<best:
                    best = abs(delta)
                    target = (value+delta,dest)
        if target:
            nav.guides.append((axis,target[1]))
            result.append(target[0])
        else:
            result.append(None)
    return result


class Handle(W.QFrame):
    """Drag the divider to size a panel, double-click to detach or return it."""
    def __init__(self,nav,key):
        super().__init__(nav.c)
        self.nav,self.key = nav,key
        self.setCursor(Qt.SplitHCursor)
        self.setToolTip("Drag to resize · Double-click to detach")
        self.setStyleSheet("QFrame:hover{background:#c9a962;}")
        self.origin = None

    def mousePressEvent(self,e):
        if e.button()==Qt.LeftButton:
            self.origin = e.globalPosition().x(),self.nav.sizes[self.key]

    def mouseMoveEvent(self,e):
        if self.origin and e.buttons() & Qt.LeftButton:
            x,size = self.origin
            sign = 1 if self.key=="Tools" else -1
            shift=sign*(e.globalPosition().x()-x)
            if shift>180 and size+shift>530:
                self.origin=None
                self.nav.detach(self.key)
                return
            width = int(size+shift)
            self.nav.sizes[self.key] = max(228,min(490,width,self.nav.c.width()-440))
            self.nav.c._place_properties()
            self.nav.c._save_t.start(700)

    def mouseReleaseEvent(self,e):
        self.origin = None

    def mouseDoubleClickEvent(self,e):
        self.origin = None
        self.nav.detach(self.key)


class Navigation(C.QObject):
    def __init__(self,c):
        super().__init__(c)
        self.c = c
        self.prefs = c.browser_panel.prefs
        self.guides = []
        self.back,self.forward = [],[]
        self.anim = C.QVariantAnimation(self)
        self.anim.setDuration(210)
        self.anim.setEasingCurve(C.QEasingCurve.OutCubic)
        self.anim.setStartValue(0.)
        self.anim.setEndValue(1.)
        self.anim.valueChanged.connect(self.step)
        self.anim.finished.connect(lambda:c._save_t.start(700))
        self.sizes = {"Tools":244,"Properties":302}
        self.panels = {"Tools":c.browser_panel,"Properties":c.inspector}
        self.handles = {k:Handle(self,k) for k in self.panels}
        self.floating = {}
        self.pending_dock = C.QTimer(self)
        self.pending_dock.setSingleShot(True)
        self.pending_dock.timeout.connect(self.dock_near_edge)
        self.hover = self.preview_card = self.candidate = None
        self.hover_timer = C.QTimer(self)
        self.hover_timer.setSingleShot(True)
        self.hover_timer.timeout.connect(self.hovered)
        self.keys = {}
        self.pin = W.QToolBar("Favourite tools",c.viewport())
        self.pin.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.pin.setMovable(False)
        self.pin.setStyleSheet(c.shortcuts_bar.styleSheet())
        self.pin.hide()
        self.pin_key = None
        self.actions = {
            "Back":lambda:self.travel(-1),"Forward":lambda:self.travel(1),
            "Focus selection":c._focus_cards,"Frame all":c.fit_all,
            "Auto-arrange":c.tidy, "Toggle cinema":c._toggle_cinema,
            "Projects and history":self.library, "Compare workflows":self.compare,
            "Search":c._commands,"Focus preview":c._viewer,
            "Presentation":lambda:c._viewer(True),
            "Add tool":c.spotlight, "Favourite tools":self.favourites}
        view = c.view_menu
        view.addSeparator()
        for title in ("Back","Forward","Auto-arrange","Presentation","Compare workflows","Projects and history","Favourite tools"):
            view.addAction(title,self.actions[title])
        view.addAction("Detach / dock Inspector",lambda:self.detach("Properties"))
        view.addAction("Navigation settings…",self.settings)
        view.addAction("Theme…",lambda:c.win.pick_look())
        c._quick["Float tools"].setText("Detach / dock tools")
        self.compact_ports = self.prefs.value("quietPorts",True,type=bool)
        self.minimal = self.prefs.value("minimalCards",False,type=bool)
        self.motion = self.prefs.value("motion",True,type=bool)
        self.scale = self.prefs.value("controlScale",100,type=int)
        self.templates = W.QMenu("Templates",c.action_strip)
        self.templates.aboutToShow.connect(self.populate)
        c.action_strip.insertAction(c._quick["Import"],self.templates.menuAction())
        c.action_strip.widgetForAction(self.templates.menuAction()).setPopupMode(W.QToolButton.InstantPopup)
        c.small_menu.addMenu(self.templates)
        self.arrows={}
        for name,delta in (("Back",-1),("Forward",1)):
            b = W.QToolButton()
            self.arrows[delta]=b
            b.setIcon(arrow_icon(delta,b.palette().buttonText().color().name()))
            b.setFixedSize(26,30)
            b.setAccessibleName(name)
            b.setStyleSheet("font-size:20px;")
            b.setToolTip(name+" · Alt+"+("Left" if delta<0 else "Right"))
            b.clicked.connect(lambda checked=False,k=delta:self.travel(k))
            c.bar.layout().addWidget(b)
        c.bar.adjustSize()
        c.viewport().setMouseTracking(True)
        c.viewport().installEventFilter(self)
        self.apply_preferences()

    def populate(self):
        import ux_pack
        self.templates.clear()
        for name in ux_pack.SAMPLES:
            self.templates.addAction(name,lambda checked=False,k=name:ux_pack.build_sample(self.c,k))

    def step(self,t):
        self.c._restore_camera([a+(b-a)*t for a,b in zip(self.start,self.end)])

    def remember(self):
        self.anim.stop()
        state = self.c._view_state()
        if not self.back or state!=self.back[-1]:
            self.back.append(state)
            del self.back[:-40]
        self.forward.clear()

    def move(self,state):
        self.anim.stop()
        self.start,self.end = self.c._view_state(),state
        if self.motion:
            self.anim.start()
        else:
            self.step(1.)
            self.c._save_t.start(700)

    def travel(self,delta):
        src,dst = (self.back,self.forward) if delta<0 else (self.forward,self.back)
        self.anim.stop()
        while src:
            state = src.pop()
            current = self.c._view_state()
            if abs(current[0]-state[0])+abs(current[1]-state[1])<2 and abs(current[2]-state[2])<.001:
                continue
            dst.append(current)
            self.move(state)
            return

    def dock_near_edge(self):
        if W.QApplication.mouseButtons():
            self.pending_dock.start(120)
            return
        for key,window in list(self.floating.items()):
            if not window.isVisible() or not window.property("dragged"):
                continue
            window.setProperty("dragged",False)
            origin=self.c.mapFromGlobal(window.frameGeometry().topLeft())
            edge=origin.x() if key=="Tools" else self.c.width()-origin.x()-window.frameGeometry().width()
            if abs(edge)<28 and -50<origin.y()<self.c.height()-80:
                self.detach(key)

    def eventFilter(self,obj,e):
        if obj in self.floating.values():
            if e.type()==C.QEvent.Move and obj.isVisible() and obj.property("armed"):
                obj.setProperty("dragged",True)
                self.pending_dock.start(300)
            return False
        c = self.c
        if e.type()==C.QEvent.MouseMove and not e.buttons():
            candidate = c.itemAt(e.position().toPoint())
            while candidate and not hasattr(candidate,"nid"):
                candidate = candidate.parentItem()
            if candidate is not self.hover:
                if self.hover in c.nodes:
                    self.hover.update()
                self.hover = candidate
                self.hover_timer.start(220)
        elif e.type()==C.QEvent.Leave:
            self.hover=None
            self.hover_timer.start(350)
        elif e.type()==C.QEvent.MouseButtonPress:
            self.anim.stop()
            if e.button()==Qt.MiddleButton or c._hand:
                self.remember()
        elif e.type()==C.QEvent.MouseButtonDblClick and e.button()==Qt.LeftButton:
            pos = e.position().toPoint()
            if not c.itemAt(pos) and not c._hand and not getattr(c,"_knife",False):
                c.spotlight(c.mapToScene(pos))
                return True
        return False

    def hovered(self):
        if self.c.shortcuts_bar.isVisible() and self.c.shortcuts_bar.underMouse():
            self.hover_timer.start(300)
            return
        self.preview_card=self.hover if self.hover in self.c.nodes else None
        if not self.c.scene().selectedItems():
            self.c._refresh_actions()

    def connect_hover(self,kind):
        source=self.candidate
        if source not in self.c.nodes:
            return
        if not source.isSelected():
            self.c.scene().clearSelection()
            source.setSelected(True)
        self.c._add_connected(source,kind)

    def detach(self,key):
        c = self.c
        panel = self.panels[key]
        if key in self.floating:
            window = self.floating.pop(key)
            panel.setParent(c)
            window.hide()
            window.deleteLater()
        else:
            window = W.QDialog(c,Qt.Tool)
            self.floating[key] = window
            window.setWindowTitle("Inspector" if key=="Properties" else "Tools")
            layout = W.QVBoxLayout(window)
            layout.setContentsMargins(4,4,4,4)
            layout.addWidget(panel)
            button = W.QPushButton("Dock panel")
            button.clicked.connect(window.close)
            layout.addWidget(button)
            window.finished.connect(lambda *_:self.detach(key) if key in self.floating else None)
            window.resize(self.sizes[key]+30,max(420,c.height()-90))
            window.installEventFilter(self)
            window.show()
            C.QTimer.singleShot(400,window,lambda:window.setProperty("armed",True))
        c._choose_panel(key,True)
        c._place_properties()

    def place(self):
        for key,panel in self.panels.items():
            h = self.handles[key]
            h.setVisible(key not in self.floating and not panel.isHidden())
            r = panel.geometry()
            h.setGeometry((r.right() if key=="Tools" else r.left())-3,r.top(),6,r.height())
            h.raise_()
        self.refresh_pins()

    def favourites(self):
        self.prefs.setValue("showPins",not self.prefs.value("showPins",True,type=bool))
        self.refresh_pins()
        if not self.c.browser_panel.starred:
            self.c._choose_panel("Tools",True)
            self.c.win.toast("Choose a tool and click Favourite to pin it.")

    def refresh_pins(self):
        c = self.c
        key = tuple(c.browser_panel.starred)
        if self.pin_key!=key:
            self.pin_key=key
            self.pin.clear()
            for title in key:
                self.pin.addAction(title,lambda checked=False,t=title:self.add(t))
        v=c.viewport()
        self.pin.setVisible(bool(key) and not c.cinema and v.height()>230 and self.prefs.value("showPins",True,type=bool))
        if self.pin.isVisible():
            self.pin.setGeometry(10,v.height()-49,max(60,min(v.width()-40,self.pin.sizeHint().width())),38)
            self.pin.raise_()

    def add(self,title):
        for name,detail,inputs,fn in self.c._entries(self.c._view_center()):
            if name==title:
                fn()
                return
        self.c.win.toast("This tool is unavailable.")

    def apply_preferences(self):
        c=self.c
        self.keys = {}
        for title,fn in self.actions.items():
            code = self.prefs.value("bind/"+title,"",type=str)
            if code:
                self.keys[code]=fn
        for w in (c.action_strip,c.shortcuts_bar,c.inspector,c.browser_panel,c.film,self.pin):
            font=W.QApplication.font()
            font.setPointSizeF(max(8,font.pointSizeF()*self.scale/100))
            w.setFont(font)
        self.refresh_pins()
        c._refresh_actions()
        c.viewport().update()

    def settings(self):
        d=W.QDialog(self.c)
        d.setWindowTitle("Canvas preferences")
        d.resize(420,570)
        outer=W.QVBoxLayout(d)
        area=W.QScrollArea()
        area.setWidgetResizable(True)
        outer.addWidget(area)
        body=W.QWidget()
        area.setWidget(body)
        form=W.QFormLayout(body)
        options={}
        for key,label,attr in (("quietPorts","Hide unused ports until hover","compact_ports"),
                               ("minimalCards","Compact generator cards","minimal"),
                               ("motion","Animate view changes","motion")):
            b=W.QCheckBox(label)
            b.setChecked(getattr(self,attr))
            form.addRow(b)
            options[key]=(b,attr)
        scale=W.QComboBox()
        scale.addItems(["90","100","110","125","140"])
        scale.setCurrentText(str(self.scale))
        form.addRow("Control scale (%)",scale)
        form.addRow(W.QLabel("Additional shortcuts · Alt+Shift plus a letter"))
        edits={}
        for title in self.actions:
            field=W.QComboBox()
            field.addItems([""]+["Alt+Shift+"+chr(i) for i in range(65,91)])
            field.setCurrentText(self.prefs.value("bind/"+title,"",type=str))
            edits[title]=field
            form.addRow(title,field)
        controls=W.QDialogButtonBox(W.QDialogButtonBox.Save|W.QDialogButtonBox.Cancel)
        controls.rejected.connect(d.reject)
        def save():
            assigned=[v.currentText() for v in edits.values() if v.currentText()]
            if len(assigned)!=len(set(assigned)):
                W.QMessageBox.warning(d,"Shortcuts","Each shortcut must be unique.")
                return
            for title,field in edits.items():
                self.prefs.setValue("bind/"+title,field.currentText())
            for key,(box,attr) in options.items():
                setattr(self,attr,box.isChecked())
                self.prefs.setValue(key,box.isChecked())
            self.scale=int(scale.currentText())
            self.prefs.setValue("controlScale",self.scale)
            self.apply_preferences()
            d.accept()
        controls.accepted.connect(save)
        outer.addWidget(controls)
        d.exec()
        d.deleteLater()

    def projects(self):
        c=self.c
        projects=c.win.dprojects if c is getattr(c.win,"director",None) else c.win.projects
        rows=[(p["name"],Path(projects.workspace(p["id"])),p["id"]) for p in projects.all()]
        def recent(row):
            try:
                return row[1].stat().st_mtime_ns
            except OSError:
                return 0
        return sorted(rows,key=recent,reverse=True)

    def library(self):
        c=self.c
        if getattr(self,"shelf",None) is not None:
            self.shelf.show()
            self.shelf.raise_()
            return
        d=W.QDialog(c,Qt.Tool)
        self.shelf=d
        d.finished.connect(lambda *_:setattr(self,"shelf",None))
        d.setAttribute(Qt.WA_DeleteOnClose)
        d.setWindowTitle("Recent projects and generation history")
        d.resize(630,550)
        box=W.QVBoxLayout(d)
        box.addWidget(W.QLabel("Drag a result onto the open canvas to reuse its file."))
        search=W.QLineEdit()
        search.setPlaceholderText("Search project, card or file name")
        search.setClearButtonEnabled(True)
        box.addWidget(search)
        split=W.QSplitter()
        box.addWidget(split)
        projects=W.QListWidget()
        projects.setIconSize(C.QSize(92,54))
        media=MediaList()
        media.setIconSize(C.QSize(104,60))
        media.setDragEnabled(True)
        media.setDragDropMode(W.QAbstractItemView.DragOnly)
        media.setSelectionMode(W.QAbstractItemView.ExtendedSelection)
        split.addWidget(projects)
        split.addWidget(media)
        split.setSizes([200,430])
        loading=W.QProgressBar()
        loading.setRange(0,0)
        loading.setFixedHeight(4)
        box.addWidget(loading)
        all_projects=W.QListWidgetItem("All projects",projects)
        projects.setCurrentItem(all_projects)
        def filter_rows():
            selected=projects.currentItem()
            terms=search.text().casefold().split()
            for i in range(media.count()):
                row=media.item(i)
                row.setHidden((selected is not all_projects and selected is not None and
                              row.data(Qt.UserRole+1)!=selected.data(Qt.UserRole)) or
                              not all(t in row.toolTip().casefold() for t in terms))
        def switch(item):
            if item is not all_projects:
                d.close()
                fn=c.win.switch_director if c is getattr(c.win,"director",None) else c.win.switch_project
                fn(item.data(Qt.UserRole))
        projects.itemDoubleClicked.connect(switch)
        projects.currentItemChanged.connect(filter_rows)
        search.textChanged.connect(filter_rows)
        media.itemDoubleClicked.connect(lambda item:G.QDesktopServices.openUrl(C.QUrl.fromLocalFile(item.data(Qt.UserRole))))
        def build():
            for name,path,pid in self.projects():
                project=W.QListWidgetItem(name,projects)
                project.setData(Qt.UserRole,pid)
                project.setToolTip("Double-click to open "+name)
                data=read(path)
                if path==Path(c.store):
                    cards=[dict(title=n.title,path=n.path,history=getattr(n,"history",[])) for n in c.nodes]
                else:
                    cards=data.get("nodes",[])
                seen=set()
                for n in reversed(cards):
                    history=n.get("history") or []
                    if not isinstance(history,list):
                        continue
                    for f in [n.get("path")]+list(reversed(history)):
                        if not isinstance(f,str) or len(f)>2048 or f in seen or not Path(f).is_absolute():
                            continue
                        if Path(f).suffix.lower() not in MEDIA or not os.path.isfile(f):
                            continue
                        seen.add(f)
                        item=W.QListWidgetItem(Path(f).name,media)
                        item.setData(Qt.UserRole,f)
                        item.setData(Qt.UserRole+1,pid)
                        item.setToolTip(name+" · "+str(n.get("title",""))+"\n"+f)
                        if Path(f).suffix.lower() in PICTURES:
                            icon=thumb(f)
                            item.setIcon(icon)
                            if project.icon().isNull():
                                project.setIcon(icon)
                        yield
                yield
        jobs=build()
        clock=C.QTimer(d)
        def tick():
            try:
                next(jobs)
                if search.text() or projects.currentItem()!=all_projects:
                    filter_rows()
            except StopIteration:
                clock.stop()
                loading.hide()
        clock.timeout.connect(tick)
        clock.start(12)
        d.show()

    def compare(self):
        c=self.c
        d=W.QDialog(c)
        d.setWindowTitle("Workflow comparison · read only")
        d.resize(1150,650)
        layout=W.QHBoxLayout(d)
        rows=self.projects()
        for side in range(2):
            col=W.QVBoxLayout()
            layout.addLayout(col)
            choose=W.QComboBox()
            choose.addItem("Current canvas")
            choose.addItems([name for name,_,_ in rows])
            col.addWidget(choose)
            view=W.QGraphicsView()
            view.setBackgroundBrush(G.QColor("#17191d"))
            view.setDragMode(W.QGraphicsView.ScrollHandDrag)
            view.setRenderHint(G.QPainter.Antialiasing)
            col.addWidget(view)
            scene=W.QGraphicsScene(view)
            view.setScene(scene)
            def refresh(i,v=view,s=scene):
                data=read(rows[i-1][1]) if i else c._snap()
                s.clear()
                points={}
                for n in data.get("nodes",[]):
                    x,y=n.get("x",0),n.get("y",0)
                    points[n["id"]]=(x,y)
                    s.addRect(x,y,280,185,G.QPen(G.QColor("#696254")),G.QBrush(G.QColor("#24262a")))
                    title=s.addSimpleText(str(n.get("title") or n.get("kind"))[:32])
                    title.setScale(1.25)
                    title.setBrush(G.QColor("#ead2a1"))
                    title.setPos(x+8,y+6)
                    path=n.get("path","")
                    if path and Path(path).suffix.lower() in PICTURES:
                        pix=thumb(path,260).pixmap(260,140)
                        s.addPixmap(pix).setPos(x+10,y+36)
                for a,b in data.get("wires",[]):
                    if a in points and b in points:
                        x,y=points[a]
                        u,t=points[b]
                        s.addLine(x+280,y+70,u,t+70,G.QPen(G.QColor("#c7b17d"),3)).setZValue(-1)
                if not points:
                    s.addSimpleText("Empty workspace").setBrush(G.QColor("white"))
                s.setSceneRect(s.itemsBoundingRect())
                C.QTimer.singleShot(0,v,lambda:v.fitInView(s.itemsBoundingRect(),Qt.KeepAspectRatio))
            choose.currentIndexChanged.connect(refresh)
            choose.setCurrentIndex(next((j+1 for j,(_,p,_) in enumerate(rows) if p!=Path(c.store)),0) if side else 0)
            if not choose.currentIndex():
                refresh(0)
        d.exec()
        d.deleteLater()


PICTURES={".jpg",".png",".jpeg",".webp",".bmp",".tiff",".tif"}
MEDIA=PICTURES|{".mov",".mp4",".webm",".m4v",".wav",".flac",".m4a",".ogg",".aac",".mp3"}


def read(path):
    try:
        from production_core import read_workspace
        return read_workspace(path.read_bytes())
    except (OSError,TypeError,ValueError):
        return {}


def thumb(path,size=100):
    reader=G.QImageReader(str(path))
    reader.setAutoTransform(True)
    if reader.size().isValid():
        reader.setScaledSize(reader.size().scaled(size,int(size*.56),Qt.KeepAspectRatio))
    return G.QIcon(G.QPixmap.fromImage(reader.read()))


class MediaList(W.QListWidget):
    def startDrag(self,actions):
        files=[C.QUrl.fromLocalFile(i.data(Qt.UserRole)) for i in self.selectedItems() if not i.isHidden()]
        if files:
            mime=C.QMimeData()
            mime.setUrls(files)
            drag=G.QDrag(self)
            drag.setMimeData(mime)
            drag.exec(Qt.CopyAction)


def export_video(c,path):
    dest = W.QFileDialog.getSaveFileName(c,"Export original video",Path(path).name,
                                          "Video (*"+Path(path).suffix+")")[0]
    if not dest or Path(dest).resolve()==Path(path).resolve():
        return
    f=C.QSaveFile(dest)
    try:
        if not f.open(C.QIODevice.WriteOnly):
            raise OSError(f.errorString())
        with open(path,"rb") as source:
            while chunk:=source.read(1024*1024):
                if f.write(chunk)!=len(chunk):
                    raise OSError(f.errorString())
        if not f.commit():
            raise OSError(f.errorString())
    except OSError as exc:
        f.cancelWriting()
        c.win.toast(str(exc))


def point_path(path,point,progress,cancelled):
    """Sparse optical flow with a reverse check. Stop at the first unreliable frame."""
    import cv2
    import numpy as np
    cap=cv2.VideoCapture(str(path))
    try:
        ok,frame=cap.read()
        if not ok:
            raise ValueError("Could not decode the clip.")
        prev=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        h,w=prev.shape
        p=np.array([[point]],dtype=np.float32)
        rows=["frame,x_px,y_px",f"0,{point[0]},{point[1]}"]
        lost=False
        while not cancelled():
            ok,frame=cap.read()
            if not ok:
                return rows,lost
            gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
            q,valid,_=cv2.calcOpticalFlowPyrLK(prev,gray,p,None)
            if q is None or not valid[0,0]:
                return rows,True
            x,y=q[0,0]
            if not (0<=x<w and 0<=y<h):
                return rows,True
            back,valid,_=cv2.calcOpticalFlowPyrLK(gray,prev,q,None)
            if back is None or not valid[0,0] or np.linalg.norm(back-p)>1.5:
                return rows,True
            rows.append(f"{len(rows)-1},{x:.3f},{y:.3f}")
            p,prev=q,gray
            if len(rows)%30==0:
                progress(f"Tracked {len(rows)-1} frames")
        return [],False
    finally:
        cap.release()


def track(c,path,extract=False):
    import cv2
    import threading
    from node_canvas import _Work
    cap=cv2.VideoCapture(str(path))
    try:
        ok,frame=cap.read()
        if not ok:
            c.win.toast("This clip could not be decoded locally.")
            return
        d=W.QDialog(c)
        d.setWindowTitle("Extract frame" if extract else "Track a point · Local")
        box=W.QVBoxLayout(d)
        label=W.QLabel()
        box.addWidget(label)
        status=W.QLabel("Choose a frame" if extract else "Click a high-contrast detail in the first frame.")
        box.addWidget(status)
        state={}
        def display(frame):
            h,w=frame.shape[:2]
            img=G.QImage(frame.data,w,h,frame.strides[0],G.QImage.Format_BGR888).copy()
            state["image"]=img
            state["pix"]=G.QPixmap.fromImage(img).scaled(800,450,Qt.KeepAspectRatio,Qt.SmoothTransformation)
            label.setFixedSize(state["pix"].size())
            label.setPixmap(state["pix"])
        display(frame)
        button=W.QPushButton("Add frame to canvas" if extract else "Track and save CSV")
        if extract:
            slider=W.QSlider(Qt.Horizontal)
            slider.setRange(0,max(0,int(cap.get(cv2.CAP_PROP_FRAME_COUNT))-1))
            def seek(i):
                cap.set(cv2.CAP_PROP_POS_FRAMES,i)
                success,frame=cap.read()
                button.setEnabled(success)
                if success:
                    display(frame)
                status.setText(f"Frame {i}" if success else "Frame unavailable")
            slider.valueChanged.connect(seek)
            box.addWidget(slider)
        else:
            button.setEnabled(False)
            def select(e):
                pt=e.position().toPoint()
                pix=state["pix"].copy()
                h,w=frame.shape[:2]
                state["point"]=(min(w-1,int(pt.x()*w/pix.width())),min(h-1,int(pt.y()*h/pix.height())))
                p=G.QPainter(pix)
                p.setPen(G.QPen(G.QColor("#ffcc55"),2))
                p.drawEllipse(pt,7,7)
                p.end()
                label.setPixmap(pix)
                button.setEnabled(True)
            label.setCursor(Qt.CrossCursor)
            label.mousePressEvent=select
        button.clicked.connect(d.accept)
        box.addWidget(button)
        accepted=d.exec()
        d.deleteLater()
    finally:
        cap.release()
    if not accepted:
        return
    if extract:
        target=c._store_image(state["image"])
        if os.path.isfile(target):
            c.add_image(target,c._view_center())
        return
    dest=W.QFileDialog.getSaveFileName(c,"Export track","point.csv","CSV (*.csv)")[0]
    if not dest or Path(dest).resolve()==Path(path).resolve():
        return
    stop=threading.Event()
    wait=W.QProgressDialog("Tracking…","Cancel",0,0,c)
    wait.setWindowModality(Qt.WindowModal)
    wait.canceled.connect(stop.set)
    th=_Work(lambda prog:point_path(path,state["point"],prog,stop.is_set),c)
    def done(data,error):
        wait.blockSignals(True)
        wait.close()
        wait.deleteLater()
        if stop.is_set():
            return
        if error:
            c.win.toast(error)
            return
        rows,lost=data
        from production_core import write_file
        try:
            write_file(dest,("\n".join(rows)+"\n").encode())
            c.win.toast(f"Saved {len(rows)-1} frames"+(" · tracking lost" if lost else ""))
        except OSError as ex:
            c.win.toast(str(ex))
    th.progress.connect(wait.setLabelText)
    th.done.connect(done)
    th.finished.connect(th.deleteLater)
    wait.show()
    th.start()


def arrow_icon(direction,colour):
    from PySide6.QtSvg import QSvgRenderer
    path = "M14 5l-7 7 7 7" if direction<0 else "M10 5l7 7-7 7"
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{path}" stroke="{colour}" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    pixmap=G.QPixmap(40,40)
    pixmap.fill(Qt.transparent)
    painter=G.QPainter(pixmap)
    QSvgRenderer(svg.encode()).render(painter)
    painter.end()
    pixmap.setDevicePixelRatio(2)
    return G.QIcon(pixmap)
