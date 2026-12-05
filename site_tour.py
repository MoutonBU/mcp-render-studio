"""Illustrated step-by-step tour for the Site viewer: a pop-up with a drawn picture, a title and a few words per step."""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QLinearGradient, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

GOLD = QColor(217, 180, 90)
INK = QColor(27, 24, 20)
PANEL = QColor(44, 38, 30)
SOFT = QColor(236, 228, 210)
RED = QColor(226, 60, 50)
GREEN = QColor(80, 200, 95)
BLUE = QColor(85, 135, 245)

STEPS = [
    ("1  Say where it stands", "Type a place name, paste coordinates or a Google Maps link, then press Show the map. The map shows the ground, contour lines, roads and buildings around it.", "where"),
    ("2  Mark the stand", "On the map choose Draw the stand and click each corner, then click the first corner again to finish. Pick Street side and click the edge that faces the road. Press Place the building on this stand.", "stand"),
    ("3  Bring in your models", "Open building takes your ArchiCAD OBJ (keep its .mtl and textures beside it) or a 3DS / GLB. Open your own terrain brings in your ground model. Export both from the same project so they line up.", "models"),
    ("4  Dress the neighbours", "Pick a Neighbour style so the grey blocks get roofs, windows and doors, or press Read this area's style (AI) to copy what the houses around there look like. Tick Cut a hole in the map ground inside the stand to make room for your terrain.", "style"),
    ("5  Move it into place", "Click the model, then drag: red arrow east-west, green north-south, blue up-down, the yellow square along the ground, the ring to turn. Drag the picture to orbit, Shift-drag to pan, wheel to zoom.", "gizmo"),
    ("6  Capture the view", "Frame the view you want to render. Capture view + site guide puts the picture and the matching site guide on the canvas, already wired into your Match angle card.", "capture"),
    ("7  Match angle", "On the canvas wire your finished render into Match angle as the reference. The Site view is the new angle and decides the layout; the reference only gives materials, planting, sky and light. Press Match angle.", "match"),
]


class Art(QWidget):
    def __init__(self):
        super().__init__()
        self.kind = "where"
        self.setMinimumSize(560, 250)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        draw(p, self.kind, self.width(), self.height())
        p.end()


def _house(p, x, y, w, h, roof=QColor(70, 110, 86), wall=QColor(232, 222, 200), s=1.0):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(wall)
    p.drawRect(QRectF(x, y, w, h))
    p.setBrush(roof)
    p.drawPolygon(QPolygonF([QPointF(x - w * 0.08, y), QPointF(x + w / 2, y - h * 0.55), QPointF(x + w * 1.08, y)]))
    p.setBrush(QColor(60, 74, 90))
    for k in range(2):
        p.drawRect(QRectF(x + w * (0.14 + k * 0.5), y + h * 0.28, w * 0.2, h * 0.28))
    p.setBrush(QColor(110, 80, 56))
    p.drawRect(QRectF(x + w * 0.42, y + h * 0.46, w * 0.16, h * 0.54))


def _arrow(p, a, b, col, wd=4):
    p.setPen(QPen(col, wd, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    p.drawLine(a, b)
    ang = math.atan2(b.y() - a.y(), b.x() - a.x())
    p.setBrush(col)
    p.drawPolygon(QPolygonF([QPointF(b.x() + math.cos(ang) * 12, b.y() + math.sin(ang) * 12), QPointF(b.x() + math.cos(ang + 2.5) * 9, b.y() + math.sin(ang + 2.5) * 9), QPointF(b.x() + math.cos(ang - 2.5) * 9, b.y() + math.sin(ang - 2.5) * 9)]))


def _node(p, x, y, w, h, title, col=GOLD):
    p.setPen(QPen(col, 2))
    p.setBrush(QColor(33, 29, 24))
    p.drawRoundedRect(QRectF(x, y, w, h), 6, 6)
    p.setPen(col)
    f = QFont("Segoe UI", 8)
    f.setBold(True)
    p.setFont(f)
    p.drawText(QRectF(x + 6, y + 3, w - 12, 16), Qt.AlignmentFlag.AlignLeft, title)


def draw(p, kind, W, H):
    g = QLinearGradient(0, 0, 0, H)
    g.setColorAt(0, QColor(54, 46, 36))
    g.setColorAt(1, QColor(30, 26, 21))
    p.fillRect(0, 0, W, H, QBrush(g))
    cx, cy = W / 2.0, H / 2.0
    if kind == "where":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(60, 66, 54))
        p.drawRoundedRect(QRectF(cx - 210, cy - 20, 420, 150), 10, 10)
        p.setPen(QPen(QColor(120, 128, 108), 1))
        for r in (30, 55, 80, 105):
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx + 30, cy + 62), r * 1.5, r * 0.8)
        p.setPen(QPen(QColor(200, 196, 180), 5))
        p.drawLine(QPointF(cx - 210, cy + 100), QPointF(cx + 210, cy + 30))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(RED)
        p.drawEllipse(QPointF(cx + 20, cy + 40), 13, 13)
        p.drawPolygon(QPolygonF([QPointF(cx + 8, cy + 48), QPointF(cx + 32, cy + 48), QPointF(cx + 20, cy + 72)]))
        p.setBrush(QColor(255, 255, 255))
        p.drawEllipse(QPointF(cx + 20, cy + 40), 5, 5)
        p.setPen(QPen(GOLD, 2))
        p.setBrush(QColor(20, 18, 14))
        p.drawRoundedRect(QRectF(cx - 190, cy - 75, 380, 38), 8, 8)
        p.setPen(SOFT)
        p.setFont(QFont("Segoe UI", 11))
        p.drawText(QRectF(cx - 175, cy - 75, 360, 38), Qt.AlignmentFlag.AlignVCenter, "-33.95, 22.48   or   De Rust, Western Cape")
    elif kind == "stand":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(78, 86, 66))
        p.drawRoundedRect(QRectF(cx - 220, cy - 100, 440, 200), 10, 10)
        poly = [QPointF(cx - 90, cy - 55), QPointF(cx + 85, cy - 75), QPointF(cx + 105, cy + 55), QPointF(cx - 120, cy + 72)]
        p.setBrush(QColor(226, 60, 50, 50))
        p.setPen(QPen(RED, 3))
        p.drawPolygon(QPolygonF(poly))
        p.setBrush(QColor(255, 255, 255))
        for q in poly:
            p.drawEllipse(q, 6, 6)
        p.setPen(QPen(GOLD, 6))
        p.drawLine(poly[3], poly[2])
        p.setPen(GOLD)
        p.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        p.drawText(QPointF(cx - 30, cy + 98), "street side")
        p.setPen(SOFT)
        p.drawText(QPointF(cx - 40, cy - 8), "your stand")
    elif kind == "models":
        for i, (lab, tint) in enumerate((("house.obj + .mtl + textures", QColor(110, 150, 200)), ("terrain.obj (your ground)", QColor(120, 170, 100)))):
            x = cx - 230 + i * 245
            p.setPen(QPen(tint, 2))
            p.setBrush(QColor(33, 29, 24))
            p.drawRoundedRect(QRectF(x, cy - 80, 215, 150), 10, 10)
            if i == 0:
                _house(p, x + 55, cy - 20, 105, 62)
            else:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(110, 150, 90))
                p.drawPolygon(QPolygonF([QPointF(x + 25, cy + 30), QPointF(x + 120, cy - 20), QPointF(x + 190, cy + 10), QPointF(x + 95, cy + 55)]))
                p.setBrush(QColor(86, 120, 72))
                p.drawPolygon(QPolygonF([QPointF(x + 25, cy + 30), QPointF(x + 95, cy + 55), QPointF(x + 95, cy + 66), QPointF(x + 25, cy + 42)]))
            p.setPen(SOFT)
            p.setFont(QFont("Segoe UI", 9))
            p.drawText(QRectF(x, cy + 76, 215, 20), Qt.AlignmentFlag.AlignHCenter, lab)
    elif kind == "style":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(82, 92, 70))
        p.drawRect(QRectF(0, cy + 30, W, H))
        for i in range(3):
            x = cx - 255 + i * 175
            if i == 1:
                _house(p, x, cy - 20, 150, 90, QColor(150, 84, 62), QColor(238, 228, 205))
            elif i == 0:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor(176, 176, 178))
                p.drawRect(QRectF(x, cy - 5, 150, 75))
                p.setPen(SOFT)
                p.setFont(QFont("Segoe UI", 9))
                p.drawText(QRectF(x, cy + 76, 150, 18), Qt.AlignmentFlag.AlignHCenter, "grey block")
            else:
                _house(p, x, cy - 20, 150, 90, QColor(70, 110, 86), QColor(228, 216, 192))
        p.setPen(GOLD)
        p.setFont(QFont("Segoe UI", 9, QFont.Weight.Bold))
        p.drawText(QRectF(cx - 80, cy + 76, 160, 18), Qt.AlignmentFlag.AlignHCenter, "roofs, windows, doors")
        _arrow(p, QPointF(cx - 95, cy + 20), QPointF(cx - 60, cy + 20), GOLD, 3)
    elif kind == "gizmo":
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(78, 86, 66))
        p.drawPolygon(QPolygonF([QPointF(cx - 230, cy + 70), QPointF(cx - 60, cy - 50), QPointF(cx + 230, cy - 10), QPointF(cx + 80, cy + 100)]))
        _house(p, cx - 40, cy - 10, 100, 62)
        o = QPointF(cx + 10, cy + 52)
        p.setPen(QPen(QColor(235, 170, 30), 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(o, 95, 30)
        _arrow(p, o, QPointF(o.x() + 100, o.y() - 22), RED)
        _arrow(p, o, QPointF(o.x() - 62, o.y() - 30), GREEN)
        _arrow(p, o, QPointF(o.x(), o.y() - 95), BLUE)
        p.setPen(QPen(QColor(255, 220, 60), 1))
        p.setBrush(QColor(255, 220, 60, 90))
        p.drawPolygon(QPolygonF([o, QPointF(o.x() + 34, o.y() - 8), QPointF(o.x() + 10, o.y() - 20), QPointF(o.x() - 22, o.y() - 12)]))
    elif kind == "capture":
        p.setPen(QPen(GOLD, 3))
        p.setBrush(QColor(60, 76, 92))
        p.drawRoundedRect(QRectF(cx - 200, cy - 85, 400, 170), 8, 8)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(86, 108, 78))
        p.drawRect(QRectF(cx - 197, cy + 20, 394, 62))
        _house(p, cx - 55, cy - 15, 110, 64)
        p.setPen(QPen(SOFT, 3))
        for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            x, y = cx + sx * 175, cy + sy * 62
            p.drawLine(QPointF(x, y), QPointF(x - sx * 22, y))
            p.drawLine(QPointF(x, y), QPointF(x, y - sy * 22))
        p.setBrush(GOLD)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(cx - 105, cy + 96, 210, 28), 14, 14)
        p.setPen(INK)
        p.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        p.drawText(QRectF(cx - 105, cy + 96, 210, 28), Qt.AlignmentFlag.AlignCenter, "Capture view + site guide")
    else:                                   # match
        _node(p, cx - 270, cy - 105, 150, 78, "Reference (render)")
        _house(p, cx - 232, cy - 64, 56, 30, QColor(70, 110, 86))
        _node(p, cx - 270, cy - 12, 150, 60, "New angle (Site view)", GREEN)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(176, 176, 178))
        p.drawRect(QRectF(cx - 250, cy + 18, 90, 20))
        _node(p, cx - 270, cy + 58, 150, 50, "Site guide", BLUE)
        _node(p, cx + 90, cy - 40, 170, 110, "Match Angle")
        _house(p, cx + 140, cy + 8, 70, 40, QColor(70, 110, 86))
        for y0, col in ((cy - 66, GOLD), (cy + 18, GREEN), (cy + 83, BLUE)):
            p.setPen(QPen(col, 2))
            p.drawLine(QPointF(cx - 120, y0), QPointF(cx - 20, y0))
            p.drawLine(QPointF(cx - 20, y0), QPointF(cx + 90, cy + 15 + (y0 - cy) * 0.15))


class TourDialog(QDialog):
    def __init__(self, parent, on_close=None):
        super().__init__(parent)
        self.setWindowTitle("Site viewer: how it works")
        self.setModal(False)
        self.resize(660, 560)
        self.setStyleSheet("QDialog{background:#1b1814;} QLabel{color:#ece4d2;} QPushButton{background:#2c261e;color:#ece4d2;border:1px solid #d9b45a;border-radius:6px;padding:7px 18px;} "
                           "QPushButton:hover{background:#3b3226;} QCheckBox{color:#b9ad92;}")
        self.on_close = on_close
        self.i = 0
        v = QVBoxLayout(self)
        self.art = Art()
        v.addWidget(self.art, 1)
        self.title = QLabel()
        self.title.setStyleSheet("font-size:20px;font-weight:600;color:#d9b45a;")
        v.addWidget(self.title)
        self.body = QLabel()
        self.body.setWordWrap(True)
        self.body.setStyleSheet("font-size:14px;")
        self.body.setMinimumHeight(96)
        v.addWidget(self.body)
        self.dots = QLabel()
        self.dots.setAlignment(Qt.AlignmentFlag.AlignCenter)
        v.addWidget(self.dots)
        row = QHBoxLayout()
        self.skip = QCheckBox("Don't show this when the viewer opens")
        self.skip.setChecked(True)
        self.back_b, self.next_b = QPushButton("Back"), QPushButton("Next")
        self.back_b.clicked.connect(lambda: self.go(-1))
        self.next_b.clicked.connect(lambda: self.go(1))
        row.addWidget(self.skip)
        row.addStretch(1)
        row.addWidget(self.back_b)
        row.addWidget(self.next_b)
        v.addLayout(row)
        self.show_step()

    def go(self, d):
        if self.i + d >= len(STEPS):
            self.close()
            return
        self.i = max(0, self.i + d)
        self.show_step()

    def show_step(self):
        t, b, k = STEPS[self.i]
        self.art.kind = k
        self.art.update()
        self.title.setText(t)
        self.body.setText(b)
        self.dots.setText("  ".join("<span style='color:%s'>&#9679;</span>" % ("#d9b45a" if j == self.i else "#5a5040") for j in range(len(STEPS))))
        self.back_b.setEnabled(self.i > 0)
        self.next_b.setText("Done" if self.i == len(STEPS) - 1 else "Next")

    def done(self, r):
        if self.on_close:
            self.on_close(self.skip.isChecked())
        super().done(r)
