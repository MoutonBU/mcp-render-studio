"""Paint the area: a brush and an eraser on top of a picture, to make or correct the outline of the part Redo Region should redraw.

The outline can start empty, from a box, or from what SAM 3 found; paint more of it in, erase what is wrong, and Apply. The result is a black and white picture (white = redraw)
at up to 1024 px on its long side, which Redo Region scales to the picture it works on.
"""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget

WORK = 1024


class _Canvas(QWidget):
    def __init__(self, base, mask):
        super().__init__()
        self.base, self.mask = base, mask
        self.erase = False
        self.size = 40
        self.last = None
        self.hover = None
        self.undo = []
        self._ov = None
        self.setMouseTracking(True)
        self.setMinimumSize(640, 440)
        self.setCursor(Qt.CursorShape.CrossCursor)

    def fit(self):
        W, H = self.base.width(), self.base.height()
        s = min(self.width() / float(W), self.height() / float(H))
        w, h = W * s, H * s
        return QRectF((self.width() - w) / 2.0, (self.height() - h) / 2.0, w, h), s

    def to_img(self, pt):
        r, s = self.fit()
        return QPointF((pt.x() - r.left()) / s, (pt.y() - r.top()) / s)

    def overlay(self):
        if self._ov is None:
            ov = QImage(self.mask.width(), self.mask.height(), QImage.Format.Format_ARGB32)
            ov.fill(QColor(255, 60, 60))
            ov.setAlphaChannel(self.mask)
            self._ov = ov
        return self._ov

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(20, 20, 20))
        r, s = self.fit()
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(r, self.base)
        p.setOpacity(0.55)
        p.drawImage(r, self.overlay())
        p.setOpacity(1.0)
        if self.hover is not None:
            p.setPen(QPen(QColor(255, 255, 255), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            rad = self.size * s / 2.0
            p.drawEllipse(self.hover, rad, rad)
        p.end()

    def stroke(self, a, b):
        p = QPainter(self.mask)
        pen = QPen(QColor(0, 0, 0) if self.erase else QColor(255, 255, 255), self.size)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawLine(a, b)
        p.end()
        self._ov = None
        self.update()

    def mousePressEvent(self, e):
        if e.button() not in (Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton):
            return
        self.undo.append(self.mask.copy())
        if len(self.undo) > 20:
            self.undo.pop(0)
        self._right = e.button() == Qt.MouseButton.RightButton
        self._was = self.erase
        if self._right:
            self.erase = not self.erase
        self.last = self.to_img(e.position())
        self.stroke(self.last, self.last)

    def mouseMoveEvent(self, e):
        self.hover = e.position()
        if self.last is not None:
            cur = self.to_img(e.position())
            self.stroke(self.last, cur)
            self.last = cur
        else:
            self.update()

    def mouseReleaseEvent(self, e):
        if self.last is not None and self._right:
            self.erase = self._was
        self.last = None

    def leaveEvent(self, _e):
        self.hover = None
        self.update()

    def wheelEvent(self, e):
        self.size = max(4, min(300, self.size + (6 if e.angleDelta().y() > 0 else -6)))
        self.sync()
        self.update()

    def sync(self):
        pass

    def undo_one(self):
        if self.undo:
            self.mask = self.undo.pop()
            self._ov = None
            self.update()

    def clear(self):
        self.undo.append(self.mask.copy())
        self.mask.fill(QColor(0, 0, 0))
        self._ov = None
        self.update()


class BrushDialog(QDialog):
    def __init__(self, parent, src, mask=None):
        super().__init__(parent)
        self.setWindowTitle("Paint the area to redo")
        self.resize(900, 700)
        img = QImage(src) if not isinstance(src, QImage) else src
        k = WORK / float(max(img.width(), img.height()))
        base = img.convertToFormat(QImage.Format.Format_RGB32)
        if k < 1:
            base = base.scaled(max(1, int(img.width() * k)), max(1, int(img.height() * k)), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        m = QImage(base.width(), base.height(), QImage.Format.Format_Grayscale8)
        m.fill(QColor(0, 0, 0))
        if mask is not None and not mask.isNull():
            m = mask.convertToFormat(QImage.Format.Format_Grayscale8).scaled(base.width(), base.height(), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.cv = _Canvas(base, m)
        v = QVBoxLayout(self)
        t = QLabel("Left-drag paints the area in red, right-drag (or the Erase button) rubs it out, the wheel changes the brush size. Only the red part is redrawn; everything else stays exactly as it is.")
        t.setWordWrap(True)
        v.addWidget(t)
        v.addWidget(self.cv, 1)
        r = QHBoxLayout()
        self.paint_b, self.erase_b = QPushButton("Paint"), QPushButton("Erase")
        for b in (self.paint_b, self.erase_b):
            b.setCheckable(True)
        self.paint_b.setChecked(True)
        self.paint_b.clicked.connect(lambda: self._mode(False))
        self.erase_b.clicked.connect(lambda: self._mode(True))
        r.addWidget(self.paint_b)
        r.addWidget(self.erase_b)
        r.addWidget(QLabel("Brush size"))
        self.sl = QSlider(Qt.Orientation.Horizontal)
        self.sl.setRange(4, 300)
        self.sl.setValue(self.cv.size)
        self.sl.valueChanged.connect(self._size)
        self.cv.sync = lambda: self.sl.setValue(self.cv.size)
        r.addWidget(self.sl, 1)
        undo, clr = QPushButton("Undo"), QPushButton("Clear")
        undo.clicked.connect(self.cv.undo_one)
        clr.clicked.connect(self.cv.clear)
        r.addWidget(undo)
        r.addWidget(clr)
        v.addLayout(r)
        r2 = QHBoxLayout()
        r2.addStretch(1)
        cancel, ok = QPushButton("Cancel"), QPushButton("Apply")
        cancel.clicked.connect(self.reject)
        ok.clicked.connect(self.accept)
        r2.addWidget(cancel)
        r2.addWidget(ok)
        v.addLayout(r2)

    def _mode(self, erase):
        self.cv.erase = erase
        self.paint_b.setChecked(not erase)
        self.erase_b.setChecked(erase)

    def _size(self, n):
        self.cv.size = n
        self.cv.update()

    @property
    def mask(self):
        return self.cv.mask
