"""Camera button on the cards (outside the prompt): choose the lens, and the Room viewer takes the same shot again from the same spot and direction with that lens, with a new depth map.
The lens is never described to the AI model: the picture it is given already has that perspective."""
import look as _palette
import json
import os

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

LENS_LIST = [(12, "12 mm  ultra-wide, almost fisheye", "Extreme depth, strong stretching at the corners"),
             (14, "14 mm  ultra-wide", "Very spacious, edges lean outward"),
             (16, "16 mm  very wide", "Spacious, clearly wide-angle"),
             (18, "18 mm  wide", "Wide architectural view"),
             (24, "24 mm  normal interior", "Natural interior look, small stretching"),
             (28, "28 mm  gentle wide", "Calm wide view, little distortion"),
             (35, "35 mm  moderate", "Close to what the eye sees"),
             (50, "50 mm  normal", "No distortion, true proportions"),
             (70, "70 mm  short telephoto", "Flatter depth, tighter view"),
             (85, "85 mm  portrait telephoto", "Compressed depth, a detail of the room"),
             (135, "135 mm  telephoto", "Strongly compressed, a small slice of the room")]


def shot_node(c, g):
    for n in c.inputs_of(g):
        if getattr(n, "room_shot", False) and getattr(n, "path", ""):
            cp = n.path[:-4] + ".cam.json"
            if os.path.exists(cp):
                return n, cp
    return None, ""


def current_mm(c, g):
    n, cp = shot_node(c, g)
    if cp:
        try:
            with open(cp) as f:
                return float(json.load(f)["state"][5])
        except Exception:
            pass
    return None


def label(c, g):
    mm = current_mm(c, g)
    return "Camera %g mm" % mm if mm else "Camera"


class CameraDialog(QDialog):
    def __init__(self, parent, mm):
        super().__init__(parent)
        self.setWindowTitle("Camera lens")
        self.setStyleSheet(_palette.theme_qss("QDialog{background:#0d0d0c;} QLabel{color:#eceef0;} QListWidget{background:#14130f;color:#eceef0;border:1px solid #3a352b;border-radius:8px;} QListWidget::item{padding:6px 10px;} "
                           "QListWidget::item:selected{background:#b39a55;color:#1a1608;} QPushButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:6px 14px;}"))
        v = QVBoxLayout(self)
        t = QLabel("Choose the lens. The Room viewer takes the shot again from the same spot and direction with this lens, with its depth map. "
                   "The lens is not written into the prompt: the picture the AI model gets already has this perspective.")
        t.setWordWrap(True)
        v.addWidget(t)
        self.lst = QListWidget()
        for m, name, tip in LENS_LIST:
            it = QListWidgetItem(name + "   -   " + tip)
            it.setData(Qt.ItemDataRole.UserRole, m)
            self.lst.addItem(it)
            if mm and abs(m - mm) < 0.5:
                self.lst.setCurrentItem(it)
        if self.lst.currentRow() < 0:
            self.lst.setCurrentRow(4)
        v.addWidget(self.lst)
        b = QHBoxLayout()
        b.addStretch(1)
        ok = QPushButton("Take the shot with this lens")
        ok.setStyleSheet(_palette.theme_qss("background:#b39a55;color:#1a1608;border-color:#b39a55;font-weight:700;"))
        ok.clicked.connect(self.accept)
        b.addWidget(ok)
        v.addLayout(b)
        self.resize(560, 470)

    def mm(self):
        it = self.lst.currentItem()
        return float(it.data(Qt.ItemDataRole.UserRole)) if it else None


def retake(g, mm):
    """Opens the Room viewer, puts it back at the shot's camera with the new lens and takes the shot again onto this card."""
    import node_angle as A
    c = g.canvas
    n, cp = shot_node(c, g)
    if not cp:
        g.status.setText("Take a shot in the Room viewer first, so the camera spot is known. Then choose the lens.")
        return
    d = A.open_room_viewer(c)
    if d is None or getattr(d, "mesh", None) is None:
        g.status.setText("Open the 3D model in the Room viewer, then press Camera again: the shot is taken from the same spot with the new lens.")
        return
    with open(cp) as f:
        st = list(json.load(f)["state"])
    st[5] = float(mm)
    d.eye.put(tuple(st))
    d.lens.blockSignals(True)
    d.lens.setCurrentText("%g" % mm)
    d.lens.blockSignals(False)
    d.changed()
    d.refresh_targets()
    for i in range(d.to_box.count()):                               # the new shot goes to this card, and nothing else is wired
        if d.to_box.itemData(i) is g:
            d.to_box.setCurrentIndex(i)
    d.ref_box.setCurrentIndex(0)
    g.status.setText("Taking the shot again with %g mm..." % mm)
    d.take_shot()


def open_dialog(g):
    c = g.canvas
    d = CameraDialog(c.window(), current_mm(c, g))
    if not d.exec():
        return
    mm = d.mm()
    if mm:
        g.cam_mm = mm
        retake(g, mm)
        g.cam_btn.setText("Camera %g mm" % mm)


def attach(g):
    from PySide6.QtWidgets import QPushButton
    g.cam_btn = QPushButton("Camera")
    g.cam_btn.setToolTip("Camera lens (outside the prompt): choose 12 to 135 mm and the Room viewer takes the same shot again from the same spot with that lens.")
    g.cam_btn.clicked.connect(lambda: open_dialog(g))
    g.row.addWidget(g.cam_btn)
    try:
        import node_fit
        node_fit.attach(g)
    except Exception:
        pass
