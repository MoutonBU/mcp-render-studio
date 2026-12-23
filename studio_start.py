"""Home shortcuts and canvas setup. No render is submitted by this module."""
from pathlib import Path
from PySide6 import QtWidgets as W
from PySide6.QtCore import Qt, QSize, QPointF
from PySide6.QtGui import QColor

TASKS = (
    ("Image", (("Generate", "gen", None), ("Precision edit", "redo", "image"),
               ("Enhance", "upscale", "image"))),
    ("Video", (("Animate image", "video", "image"), ("Extend clip", "timeline", "video"),
               ("Upscale clip", "vupscale", "video"))),
    ("Audio", (("Voiceover", "voice", "audio"), ("Sound effects", "effects", "audio"),
               ("Music", "music", "audio"))),
)


def selected(c, media):
    results = [n for n in c.nodes if n.isSelected() and n.out_type == media and
               n.path and Path(n.path).is_file() and not getattr(n,"busy",False)]
    return results[0] if len(results)==1 else None


def start(c, kind, media):
    if media=="audio":
        import studio_assets
        studio_assets.show(c.win,canvas=c,task=kind)
        return
    source=selected(c,media) if media else None
    point=c._view_center()
    if not source:
        if media:
            pattern="Images (*.jpg *.png *.jpeg *.webp)" if media=="image" else "Video (*.mp4 *.mov *.webm *.m4v)"
            path=W.QFileDialog.getOpenFileName(c,"Choose input","",pattern)[0]
            if not path:
                return
        if c.nodes:
            point=QPointF(max(n.sceneBoundingRect().right() for n in c.nodes)+100,point.y())
        if media is None:
            card=c.add_tool(kind,point)
            if card:
                c.scene().clearSelection()
                card.setSelected(True)
                c._focus_cards()
            return
        source=c.add_image(path,point) if media=="image" else c.add_media("vfile",path,point)
        if not source:
            c.win.toast("Cannot read the selected file.")
            return
    c.scene().clearSelection()
    source.setSelected(True)
    c.ensureVisible(source)
    if kind not in c._compatible_actions(source):
        c.win.toast("No compatible tool or model is available for this input.")
        return
    c._add_connected(source,kind)


def quick(c):
    d=W.QDialog(c)
    d.setWindowTitle("Quick Create")
    grid=W.QGridLayout(d)
    grid.setContentsMargins(24,20,24,20)
    grid.setSpacing(10)
    grid.addWidget(W.QLabel("<h2>What would you like to create?</h2>"),0,0,1,3)
    choice=[]
    def choose(kind,media):
        choice.append((kind,media))
        d.accept()
    for col,(group,tasks) in enumerate(TASKS):
        grid.addWidget(W.QLabel("<b>"+group+"</b>"),1,col)
        for row,(name,kind,media) in enumerate(tasks,2):
            btn=W.QPushButton(name)
            btn.setMinimumSize(135,42)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setEnabled(media=="audio" or kind in c.TOOLS)
            if media and media!="audio":
                src=selected(c,media)
                btn.setToolTip("Use "+src.title if src else "Choose a source "+media)
            btn.clicked.connect(lambda checked=False,k=kind,m=media:choose(k,m))
            grid.addWidget(btn,row,col)
    grid.addWidget(W.QLabel("Uses a compatible selected file when available. You choose when to render."),5,0,1,3)
    accepted=d.exec()
    d.deleteLater()
    if accepted and choice:
        start(c,*choice[0])


def home(win,layout):
    row=W.QHBoxLayout()
    layout.addLayout(row)
    def open_current():
        win.show_page(win.nodes_page)
    def create():
        open_current()
        quick(win.nodes)
    for name,fn in (("Quick Create",create),("Continue workspace",open_current),
                    ("New workspace",win._ws_new),("All projects",win.projects_dialog)):
        b=W.QPushButton(name)
        b.setCursor(Qt.PointingHandCursor)
        b.setMinimumHeight(36)
        b.clicked.connect(lambda checked=False,action=fn:action())
        row.addWidget(b)
        if name=="Quick Create":
            b.setStyleSheet("background:#e5bd70;color:#171819;font-weight:600;border-radius:6px;padding:6px 14px")
    row.addStretch()
    win.project_strip=W.QListWidget()
    strip=win.project_strip
    strip.setAccessibleName("Recently edited workspaces")
    strip.setViewMode(W.QListView.IconMode)
    strip.setMovement(W.QListView.Static)
    strip.setFlow(W.QListView.LeftToRight)
    strip.setWrapping(False)
    strip.setHorizontalScrollMode(W.QListView.ScrollPerPixel)
    strip.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    strip.setIconSize(QSize(152,85))
    strip.setGridSize(QSize(168,112))
    strip.setFixedHeight(136)
    strip.setCursor(Qt.PointingHandCursor)
    def open_project(item):
        pid=item.data(Qt.UserRole)
        if pid==win.projects.get()["id"]:
            open_current()
        else:
            win.switch_project(pid)
    strip.itemClicked.connect(open_project)
    strip.itemActivated.connect(open_project)
    layout.addWidget(W.QLabel("<b>Recent workspaces</b>"))
    layout.addWidget(strip)


def refresh(win):
    from canvas_navigation import read,thumb,PICTURES
    strip=win.project_strip
    strip.clear()
    for name,path,pid in win.nodes.nav.projects()[:6]:
        item=W.QListWidgetItem(name,strip)
        item.setData(Qt.UserRole,pid)
        item.setToolTip("Open "+name)
        if pid==win.projects.get()["id"] and win._nodes_loaded:
            files=(n.path for n in reversed(win.nodes.nodes) if n.out_type=="image")
        else:
            files=(n.get("path") for n in reversed(read(path).get("nodes",[])))
        for f in files:
            if isinstance(f,str) and Path(f).suffix.lower() in PICTURES and Path(f).is_file():
                icon=thumb(f,152)
                if not icon.isNull():
                    item.setIcon(icon)
                    break


def branch(c, roots):
    cards=set(roots)
    for reverse in (False,True):
        links={}
        for wire in c.wires:
            a,b=(wire.dst,wire.src) if reverse else (wire.src,wire.dst)
            links.setdefault(a,[]).append(b)
        seen=set(roots)
        todo=list(roots)
        while todo:
            for n in links.get(todo.pop(),[]):
                if n not in seen:
                    seen.add(n)
                    todo.append(n)
        cards.update(seen)
    return cards


def solo(c, enabled):
    if enabled:
        roots=[n for n in c.nodes if n.isSelected()]
        if not roots:
            c.win.toast("Select a card to isolate its workflow.")
            c.solo_action.setChecked(False)
            return
        c.solo_roots=roots
    else:
        c.solo_roots=[]
    c.solo_action.setText("Exit Solo" if enabled else "Solo")
    c._quick["Run workflow"].setEnabled(not enabled)
    c.viewport().update()


def shade(c,p,rect):
    roots=[n for n in c.solo_roots if n in c.nodes]
    if not roots:
        return
    group=branch(c,roots)
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(16,18,20,180))
    for n in c.nodes:
        if n not in group and not getattr(n,"folded",False):
            p.drawRoundedRect(n.sceneBoundingRect().adjusted(47,0,-47,-10),8,8)
    p.restore()
