"""Named, content-bound reference silhouettes for Match Angle."""
import hashlib
import numpy as np


def fingerprint(path):
    h = hashlib.sha256()
    with open(path,"rb") as stream:
        for chunk in iter(lambda:stream.read(1048576),b""):
            h.update(chunk)
    return h.hexdigest()


def labels(path, locks, width, height):
    import cv2
    key = fingerprint(path)
    result = np.zeros((height,width),np.uint16)
    for index,item in enumerate(locks,1):
        if item["image"]==key:
            poly = np.asarray(item["points"],float)
            if poly.ndim!=2 or poly.shape[1]!=2 or len(poly)<3 or not ((poly>=0)&(poly<=1)).all():
                raise ValueError("Invalid Object Lock outline.")
            cv2.fillPoly(result,[np.rint(poly*[width-1,height-1]).astype(np.int32)],index)
    return result


def describe(owners,locks):
    rows = []
    h,w = owners.shape
    for index,item in enumerate(locks,1):
        y,x = np.where(owners==index)
        if len(x):
            rows.append(f"{item['name']} within x {100*x.min()/w:.1f}–{100*(x.max()+1)/w:.1f}% "
                        f"and y {100*y.min()/h:.1f}–{100*(y.max()+1)/h:.1f}%")
    if not rows:
        return ""
    return ("\nObject Lock in picture 1, measured from top left. Preserve the visible outlines, "
            "identity, materials and placement of these objects. Respect occlusion. Never duplicate them. "
            + ". ".join(rows))


def edit(card):
    from PySide6 import QtCore as C, QtWidgets as W, QtGui as G
    from node_angle import roles
    import scene_lock as sl
    refs,target = roles(card.canvas,card)
    paths = [r.path for r in refs[:5]]
    locks = list(card.object_locks)
    dlg = W.QDialog(card.canvas.window())
    dlg.setWindowTitle("Object Lock · Match Angle")
    layout = W.QVBoxLayout(dlg)
    sources = W.QComboBox()
    for i,r in enumerate(refs[:5]):
        sources.addItem(f"{i+1} · {r.title}")
    layout.addWidget(sources)
    note = W.QLabel()
    layout.addWidget(note)
    points = []
    current = {}

    class Outline(W.QLabel):
        def mousePressEvent(self,event):
            if current.get("key") and event.button()==C.Qt.LeftButton:
                points.append([event.position().x()/self.width(),event.position().y()/self.height()])
                self.update()

        def paintEvent(self,event):
            super().paintEvent(event)
            painter = G.QPainter(self)
            painter.setRenderHint(G.QPainter.Antialiasing)
            def draw(coords,colour):
                painter.setPen(G.QPen(G.QColor(colour),2))
                poly = G.QPolygonF([C.QPointF(x*self.width(),y*self.height()) for x,y in coords])
                painter.drawPolygon(poly)
                for pt in poly:
                    painter.drawEllipse(pt,3,3)
            for item in locks:
                if item["image"]==current.get("key"):
                    draw(item["points"],"#40edbf")
            draw(points,"#ffbf44")
            painter.end()

    image = Outline()
    layout.addWidget(image,0,C.Qt.AlignCenter)
    entries = W.QComboBox()
    layout.addWidget(entries)
    def refresh():
        entries.clear()
        entries.addItems([item["name"] for item in locks])
        image.update()
    def select():
        current.clear()
        points.clear()
        note.setText("Connect matching calibrated references and a new Room or Site capture.")
        if paths and target:
            path = paths[sources.currentIndex()]
            pix = G.QPixmap(path).scaled(720,370,C.Qt.KeepAspectRatio,C.Qt.SmoothTransformation)
            image.setPixmap(pix)
            image.setFixedSize(pix.size())
            a,b = sl.native(path),sl.native(target.path)
            if a and b and a.scene==b.scene and not pix.isNull():
                current["key"] = fingerprint(path)
                note.setText("Click around the object, then Add object. Only visible surfaces guide generation.")
        refresh()
    def add():
        if len(points)<3:
            note.setText("Choose a calibrated view and click at least three outline points.")
            return
        name,ok = W.QInputDialog.getText(dlg,"Object Lock","Object name")
        if ok and name.strip():
            locks.append(dict(image=current["key"],points=list(points),name=name.strip()[:80]))
            points.clear()
            refresh()
            entries.setCurrentIndex(len(locks)-1)
    def remove():
        if entries.currentIndex()>=0:
            locks.pop(entries.currentIndex())
            refresh()
    def save():
        if points:
            note.setText("Add the current outline or undo its points before saving.")
            return
        dlg.accept()
    row = W.QHBoxLayout()
    layout.addLayout(row)
    for label,fn in [("Undo point",lambda:(points.pop() if points else None,image.update())),
                     ("Add object",add),("Remove selected",remove),("Cancel",dlg.reject),("Save locks",save)]:
        button = W.QPushButton(label)
        button.clicked.connect(fn)
        row.addWidget(button)
    sources.currentIndexChanged.connect(select)
    select()
    if dlg.exec():
        card.object_locks = locks
        card.lock_btn.setText(f"Object Lock ({len(locks)})" if locks else "Object Lock")
        if locks:
            card.pic_btn.setChecked(True)
        card.canvas.touch()
