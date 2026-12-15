"""Optional H3 reference crops and prompt constraints for architectural shots."""
from pathlib import Path


def guidance(options, paths):
    if not options or not (options.get("geometry") or options.get("materials")):
        return "", None
    path = options["path"]
    if path not in paths:
        raise ValueError("Reconnect the selected architectural reference or clear its locks.")
    num = paths.index(path)+1
    crop = options.get("crop")
    detail = ""
    if crop:
        if len(paths) >= 9:
            raise ValueError("The detail crop needs one of H3’s nine reference slots. Remove one image or clear the crop.")
        detail = f" <Picture {len(paths)+1}> is a detail of the same building, not another subject or a camera target."
    text = f"Use <Picture {num}> as the architectural reference throughout the shot." + detail
    if options.get("geometry"):
        text += " Keep the building footprint, roof planes, eaves, openings, mullions and railings rigid. Preserve their counts, spacing and perspective as the camera moves."
    if options.get("materials"):
        text += " Keep each surface's material, pattern and base colour constant from first to last frame, especially roof colour and facade finishes. Allow reflections to move naturally."
    return text, crop


def detail_png(data, region):
    from PySide6.QtCore import QBuffer, QIODevice
    from PySide6.QtGui import QImage
    image = QImage.fromData(data)
    w,h = image.width(),image.height()
    x,y,a,b = region
    if image.isNull() or not (0 <= x < a <= 1 and 0 <= y < b <= 1):
        raise ValueError("Invalid reference crop. Select the architectural detail again.")
    part = image.copy(round(x*w),round(y*h),round(a*w)-round(x*w),round(b*h)-round(y*h))
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    if part.isNull() or not part.save(buf,"PNG"):
        raise ValueError("Could not read the selected architectural detail.")
    return bytes(buf.data())


def show(node):
    import node_media
    from PySide6 import QtWidgets as W
    from PySide6.QtCore import Qt, QRect
    from PySide6.QtGui import QPixmap
    paths = [p.path for p in node_media.pics_in(node.canvas,node)[:9]]
    old = node.arch_reference
    d = W.QDialog(node.canvas.window())
    d.setWindowTitle("Architectural reference")
    box = W.QVBoxLayout(d)
    box.setContentsMargins(20,20,20,20)
    pick = W.QComboBox()
    pick.addItems([f"{i+1}   {Path(p).name}" for i,p in enumerate(paths)])
    if old.get("path") in paths:
        pick.setCurrentIndex(paths.index(old["path"]))
    box.addWidget(pick)
    class Detail(W.QLabel):
        def mousePressEvent(self,event):
            self.origin = event.position().toPoint()
            self.band.setGeometry(QRect(self.origin,self.origin))
        def mouseMoveEvent(self,event):
            if hasattr(self,"origin"):
                self.band.setGeometry(QRect(self.origin,event.position().toPoint()).normalized().intersected(self.rect()))
                self.band.show()
        def mouseReleaseEvent(self,event):
            self.mouseMoveEvent(event)
            rect = self.band.geometry()
            if hasattr(self,"origin"):
                del self.origin
            if rect.width()<10 or rect.height()<10:
                clear()
                return
            self.crop = [rect.x()/self.width(),rect.y()/self.height(),
                         (rect.x()+rect.width())/self.width(),(rect.y()+rect.height())/self.height()]
    view = Detail()
    view.band = W.QRubberBand(W.QRubberBand.Shape.Rectangle,view)
    view.setCursor(Qt.CursorShape.CrossCursor)
    box.addWidget(view,0,Qt.AlignmentFlag.AlignCenter)
    def clear():
        view.crop = None
        view.band.hide()
    def refresh():
        clear()
        if not paths:
            return
        path = paths[pick.currentIndex()]
        pix = QPixmap(path).scaled(540,290,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation)
        view.setPixmap(pix)
        view.setFixedSize(pix.size())
        if path==old.get("path") and old.get("crop"):
            view.crop = old["crop"]
            x,y,a,b = view.crop
            view.band.setGeometry(round(x*pix.width()),round(y*pix.height()),round((a-x)*pix.width()),round((b-y)*pix.height()))
            view.band.show()
    pick.currentIndexChanged.connect(refresh)
    refresh()
    hint = W.QLabel("Drag over the roof or façade to add a detail reference. Locks guide H3 and cannot guarantee exact preservation." if paths else "Add a reference image in Studio first.")
    hint.setWordWrap(True)
    hint.setMinimumWidth(390)
    box.addWidget(hint)
    geo = W.QCheckBox("Geometry lock · structure and openings")
    mat = W.QCheckBox("Material lock · surface colours and textures")
    for control,key in ((geo,"geometry"),(mat,"materials")):
        control.setChecked(bool(old.get(key)))
        control.setEnabled(bool(paths))
        box.addWidget(control)
    row = W.QHBoxLayout()
    box.addLayout(row)
    def save(reset=False):
        node.arch_reference = {} if reset or not (geo.isChecked() or mat.isChecked()) else dict(
            path=paths[pick.currentIndex()],crop=view.crop,geometry=geo.isChecked(),materials=mat.isChecked())
        node.canvas.touch()
        d.accept()
    for title,fn in (("Clear crop",clear),("Remove locks",lambda:save(True)),("Apply",save)):
        b = W.QPushButton(title)
        b.clicked.connect(lambda checked=False,f=fn:f())
        b.setEnabled(bool(paths) or title=="Remove locks")
        row.addWidget(b)
    d.exec()
    d.deleteLater()
