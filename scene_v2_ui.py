"""Interactive placement review before a New Angle render."""
from pathlib import Path
import copy

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor,QPainter
from PySide6.QtWidgets import (QDialog,QHBoxLayout,QVBoxLayout,QListWidget,QLabel,
    QPushButton,QCheckBox,QFileDialog,QMessageBox,QListWidgetItem)
from scene_lock_ui import Preview,reference,target_for
import scene_lock as sl
import scene_memory as sm


def colour(row):
    if row.get("manual"):
        return "#83ccff"
    if "target" not in row:
        return "#fc8787" if row["status"]!="hidden" else "#999999"
    return "#ffcc66" if row.get("estimated") else "#a7e477"


class Map(Preview):
    def __init__(self,path,items):
        super().__init__(path,None)
        self.items = items
        self.rows = []
        self.drag = -1

    def point(self,o):
        r = self.frame()
        x,y = o["target"]
        return QPointF(r.x()+r.width()*x,r.y()+r.height()*y)

    def paintEvent(self,e):
        super().paintEvent(e)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for i,o in enumerate(self.rows):
            if "target" in o:
                pt = self.point(o)
                p.setBrush(QColor(colour(o)))
                p.setPen(QColor("#ffffff" if self.items.currentRow()==i else "#101215"))
                p.drawEllipse(pt,13,13)
                p.setPen(QColor("#101215"))
                p.drawText(int(pt.x())-14,int(pt.y())-12,28,24,Qt.AlignmentFlag.AlignCenter,str(i+1))
        p.end()

    def mousePressEvent(self,e):
        if e.button()!=Qt.MouseButton.LeftButton or not self.frame().contains(e.position()):
            return
        dist,i = min((((self.point(o)-e.position()).manhattanLength(),i)
                      for i,o in enumerate(self.rows) if "target" in o),default=(100,-1))
        self.drag = i if dist<19 else self.items.currentRow()
        if self.drag>=0:
            self.items.setCurrentRow(self.drag)
            if dist>=19:
                self.mouseMoveEvent(e)

    def mouseMoveEvent(self,e):
        if self.drag>=0 and self.frame().contains(e.position()):
            r,q = self.frame(),e.position()
            row = self.rows[self.drag]
            row.update(manual=True,status="projected",estimated=False,
                       target=[(q.x()-r.x())/r.width(),(q.y()-r.y())/r.height()])
            self.items.item(self.drag).setForeground(QColor(colour(row)))
            self.update()

    def mouseReleaseEvent(self,e):
        self.drag = -1

    def display(self,rows):
        self.rows = rows
        self.items.clear()
        for i,row in enumerate(rows):
            entry = QListWidgetItem(f"{i+1}  {row['name']}")
            entry.setForeground(QColor(colour(row)))
            entry.setToolTip(row["finish"]+" · "+row["support"])
            self.items.addItem(entry)
        self.update()


def editor(g):
    if g.busy or getattr(g,"_detail_busy",False) or getattr(g,"_site_pending",None):
        return
    c = g.canvas
    workspace = getattr(c, "store", None)
    master = reference(g)
    target = target_for(c,g)
    if not master or not Path(master).is_file():
        QMessageBox.information(c,"Scene Memory V2","Choose the finished render as Reference first.")
        return
    path = target.path if target else ""
    state = copy.deepcopy(getattr(g,"scene_lock",{}))
    extras = list(state.get("approved",[]))
    d = QDialog(c)
    d.setWindowTitle("MOT Scene Memory V2 · "+("Exterior" if g.outdoor else "Interior"))
    d.resize(1100,720)
    layout = QVBoxLayout(d)
    def line(parent):
        box = QHBoxLayout()
        parent.addLayout(box)
        return box

    def button(box,name,fn):
        b = QPushButton(name)
        b.clicked.connect(fn)
        box.addWidget(b)
        return b

    layout.addWidget(QLabel("Approved reference  ·  "+Path(master).name))
    top = line(layout)
    from mot_twin import edit_finishes
    button(top, "Project finishes…", lambda: edit_finishes(d, workspace))
    views = QListWidget()
    views.setMaximumHeight(70)
    top.addWidget(views,1)
    views.addItems(extras)
    body = line(layout)
    items = QListWidget()
    items.setMaximumWidth(275)
    pane = Map(path or master,items)
    body.addWidget(pane,1)
    body.addWidget(items)
    items.currentRowChanged.connect(lambda i:pane.update())
    layout.addWidget(QLabel("Green  projected     •     Gold  estimated     •     Red  unplaced     •     Grey  hidden     •     Blue  adjusted"))
    status = QLabel("Drag a marker or select an object and click its attachment point." if path else
                    "Choose a camera view on the card to preview positions.")
    status.setWordWrap(True)
    layout.addWidget(status)
    stamp = sl.identity(path) if path else None
    if stamp and state.get("object_target")==stamp and state.get("master")==master and all("uid" in o for o in state.get("objects",[])):
        pane.display(copy.deepcopy(state.get("objects",[])))

    def change(remove=False):
        if remove:
            if views.currentRow()<0:
                return
            extras.pop(views.currentRow())
        else:
            paths,_ = QFileDialog.getOpenFileNames(d,"Approved views of this scene","","Images (*.png *.jpg *.jpeg *.webp)")
            for p in paths:
                if all(sl.identity(p)!=sl.identity(old) for old in [master]+extras if Path(old).is_file()):
                    extras.append(p)
        views.clear()
        views.addItems(extras)
        pane.display([])

    button(top,"Add approved views…",lambda:change())
    button(top,"Remove",lambda:change(True))
    audit = QCheckBox("Check each result against memory (cloud credits). Enable Check and fix on the card for one optional redraw.")
    audit.setChecked(state.get("audit",False))
    layout.addWidget(audit)
    if state.get("audit_report"):
        report = QLabel("Last check · "+state["audit_report"])
        report.setTextFormat(Qt.TextFormat.PlainText)
        report.setWordWrap(True)
        layout.addWidget(report)
    layout.addWidget(QLabel("Preview scans each uncached approved image using cloud credits. It does not generate a render."))
    if getattr(target,"room_live",False):
        layout.addWidget(QLabel("Saving manual positions keeps this Room shot fixed. Capture again to move the camera."))
    actions = line(layout)

    def scan():
        from node_canvas import _Work
        key = c.win.cloud_key()
        if not key:
            status.setText("Add the cloud key to scan approved images.")
            return
        snapshot = dict(state,approved=list(extras))
        outdoor = g.outdoor
        def run(progress):
            return sm.prepare(c,key,master,path,outdoor,progress,snapshot)
        worker = _Work(run,c)
        controls = [b for b in d.findChildren(QPushButton) if b.text()!="Cancel"]
        for b in controls:
            b.setEnabled(False)
        pane.setEnabled(False)
        status.setText("Preparing views… Cancel closes this preview. Started scans may still use credits.")
        def done(rows,error):
            c._threads = [t for t in c._threads if t.isRunning()]
            c.add_used(g,worker.credits)
            if not d.isVisible():
                return
            for b in controls:
                b.setEnabled(True)
            pane.setEnabled(True)
            if error:
                status.setText(error)
                return
            pane.display(rows)
            status.setText("Drag a marker or select a red object and click its position. Save to use these positions.")
        worker.done.connect(done)
        worker.progress.connect(status.setText)
        worker.finished.connect(worker.deleteLater)
        c._threads.append(worker)
        worker.start()

    def reset():
        state.pop("placements",None)
        pane.display([])
        status.setText("Preview again to see automatic positions, or save to remove adjustments.")

    button(actions,"Preview positions",scan).setEnabled(bool(path))
    button(actions,"Reset positions",reset)
    from mot_twin import compare_finishes
    button(actions,"Compare finishes…",lambda: compare_finishes(d, master, pane.rows))
    actions.addStretch()
    button(actions,"Cancel",d.reject)
    button(actions,"Save and enable",d.accept)
    if d.exec():
        state.update(enabled=True,memory=True,master=master,approved=extras,audit=audit.isChecked())
        if pane.rows and stamp==sl.identity(path):
            points = {o["uid"]:o["target"] for o in pane.rows if o.get("manual")}
            if points and getattr(target,"room_live",False):
                target.room_live = False
            state.update(objects=pane.rows,object_target=stamp,placements=dict(camera=stamp,points=points))
        else:
            state.pop("objects",None)
            state.pop("object_target",None)
        g.scene_lock = state
        from scene_lock_ui import update_button
        update_button(g)
        c.touch()
        from mot_twin import record
        warning = record(workspace, "Scene Memory", str(master), {"master": str(master), "approved": list(map(str, extras))})
        if warning:
            QMessageBox.warning(c, "Approval history", warning)

