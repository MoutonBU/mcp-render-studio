"""Studio canvas navigation. All controls reuse the current canvas and project."""
import shutil

from PySide6.QtCore import QProcess, QSize, Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QToolButton, QVBoxLayout


class WorkspaceChrome:
    def __init__(self, canvas):
        self.canvas = c = canvas
        self.rail = QFrame(c)
        self.rail.setObjectName("studioRail")
        column = QVBoxLayout(self.rail)
        column.setContentsMargins(4,8,4,8)
        column.setSpacing(4)
        self.buttons = {}
        for text,icon,tip,action in (
            ("Create","import","Add a card · Space",c.spotlight),
            ("Assets","folder","Browse project assets",self.assets),
            ("Edit","sliders","Image editing tools",lambda:self.tools("Image")),
            ("Motion","play","Video and motion tools",lambda:self.tools("Video")),
            ("Audio","sound","Audio tools",self.audio),
            ("Review","eye","Review shots and versions",lambda:c._quick["Shots"].trigger())):
            b = QToolButton()
            b.setText(text)
            b.setAccessibleName(text)
            b.setToolTip(tip)
            b.setIconSize(QSize(22,22))
            b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            b.setFixedSize(62,56)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda checked=False,fn=action:fn())
            self.buttons[b] = icon
            column.addWidget(b)
        column.addStretch()
        self.status = QFrame(c)
        self.status.setObjectName("studioStatus")
        row = QHBoxLayout(self.status)
        row.setContentsMargins(12,0,12,0)
        self.saved = QLabel("Workspace")
        self.zoom = QLabel()
        self.gpu = QLabel()
        for text,opening,pack in (("Save scene",False,False),("Pack scene",False,True),("Open scene",True,False)):
            button = QToolButton()
            button.setText(text)
            button.setFixedHeight(22)
            button.setToolTip("Open a trusted .motscene as a new project" if opening else
                              "Save workspace and approval history. Keep linked assets in place.")
            if pack:
                button.setToolTip("Bundle supported media, render history and camera data for transfer")
            def invoke(checked=False,load=opening,portable=pack):
                from mot_scene import action
                action(c,load,portable)
            button.clicked.connect(invoke)
            row.addWidget(button)
        row.addWidget(self.saved)
        row.addStretch()
        row.addWidget(self.gpu)
        row.addSpacing(18)
        row.addWidget(self.zoom)
        self.command = shutil.which("nvidia-smi")
        self.proc = QProcess(c)
        self.proc.finished.connect(self.read_gpu)
        self.limit = QTimer(c)
        self.limit.setSingleShot(True)
        self.limit.timeout.connect(self.proc.kill)
        self.clock = QTimer(c)
        self.clock.timeout.connect(self.poll)
        self.clock.start(15000)
        c.film_clock.timeout.connect(self.update)
        QTimer.singleShot(1500,c,self.poll)

    def update(self):
        if self.status.isVisible():
            self.zoom.setText(f"Zoom   {self.canvas.transform().m11():.0%}")
            if self.canvas._save_t.isActive():
                self.saved.setText("Saving…")

    def poll(self):
        if not self.command or not self.status.isVisible() or self.proc.state()!=QProcess.NotRunning:
            return
        self.proc.start(self.command,["--query-gpu=index,utilization.gpu,memory.used,memory.total","--format=csv,noheader,nounits"])
        self.limit.start(4000)

    def read_gpu(self,code,status):
        self.limit.stop()
        rows = bytes(self.proc.readAllStandardOutput()).decode(errors="replace").splitlines()
        self.proc.readAllStandardError()
        lines = []
        if not code:
            for row in rows:
                parts = [s.strip() for s in row.split(",")]
                if len(parts)==4 and all(p.isdigit() for p in parts):
                    i,load,used,total = parts
                    lines.append(f"GPU {i}   {load}%   ·   {int(used)/1024:.1f}/{int(total)/1024:.0f} GB")
        self.gpu.setText("       ".join(lines[:2]))
        self.gpu.setToolTip("\n".join(lines))

    def assets(self):
        c = self.canvas
        if c.height()<610:
            c.add_images_dialog()
            return
        c._quick["Filmstrip"].setChecked(True)
        c.film.tabs.setCurrentIndex(1)
        c.film.items.setFocus()

    def tools(self,category):
        c = self.canvas
        c._choose_panel("Tools",True)
        browser = c.browser_panel
        browser.search.clear()
        browser.category.setCurrentIndex(max(0,browser.category.findText(category)))
        browser.search.setFocus()

    def audio(self):
        import studio_assets
        studio_assets.show(self.canvas.win,canvas=self.canvas)

    def theme(self,colors,icon):
        ink = colors["sub"]
        for b,name in self.buttons.items():
            b.setIcon(QIcon(icon(name,ink,22,2)))
        self.rail.setStyleSheet("""
            QFrame#studioRail{background:%s;border-right:1px solid %s;}
            QToolButton{background:transparent;color:%s;border:none;border-radius:7px;font-size:11px;}
            QToolButton:hover,QToolButton:focus{background:%s;}
            QToolButton:pressed{background:#c9a962;color:#181818;}
        """ % (colors["card"],colors["edge"],ink,colors["edge"]))
        self.status.setStyleSheet("QFrame#studioStatus{background:%s;border-top:1px solid %s;} QLabel{color:%s;font-size:11px;}" %
                                  (colors["card"],colors["edge"],ink))

    def place(self):
        c = self.canvas
        if getattr(self,"disabled",False):
            self.rail.hide()
            self.status.hide()
            return 0,0
        width = 70 if not c.cinema and c.width()>=840 and c.height()>=460 else 0
        height = 26 if not c.cinema and c.width()>=840 and c.height()>=550 else 0
        self.rail.setGeometry(0,44,width,max(0,c.height()-44-height))
        self.rail.setVisible(bool(width))
        self.status.setGeometry(0,c.height()-height,c.width(),height)
        self.status.setVisible(bool(height))
        self.rail.raise_()
        self.status.raise_()
        self.update()
        return width,height
