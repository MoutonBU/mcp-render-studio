"""Capture an area of the screen: the screen is frozen as a still, you drag the part you want (or type its size, or lock a shape like 16:9), and only that part becomes a picture.
Works with any program in front, for example the ArchiCAD view."""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QSpinBox, QWidget

ASPECTS = (("Free shape", 0.0), ("16:9", 16 / 9.0), ("3:2", 3 / 2.0), ("4:3", 4 / 3.0), ("1:1", 1.0), ("9:16", 9 / 16.0), ("3:4", 3 / 4.0), ("21:9", 21 / 9.0))
GOLD = QColor("#b39a55")
H = 9                                                          # size of a handle


class AreaPicker(QWidget):
    done = Signal(object)                                      # the cut-out QImage, or None when cancelled

    def __init__(self, shot, screen):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.Tool)
        self.shot = shot                                       # the frozen screen, at full pixel size
        self.dpr = shot.devicePixelRatio() or 1.0
        self.setGeometry(screen.geometry())
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.sel = QRectF()
        self._mode, self._anchor, self._orig = "", QPointF(), QRectF()
        self._ratio = 0.0
        self._busy = False                                     # while the size boxes are set from the code
        self._finished = False
        bar = QFrame(self)
        bar.setObjectName("capBar")
        bar.setStyleSheet("#capBar{background:#14120f;border:1px solid #4a4435;border-radius:12px;} #capBar QLabel{color:#cfd3d8;}")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(12, 8, 12, 8)
        lay.setSpacing(8)
        self.aspect = QComboBox()
        for n, _r in ASPECTS:
            self.aspect.addItem(n)
        self.aspect.setToolTip("Lock the shape of the area (Free shape lets you drag any size)")
        self.aspect.currentIndexChanged.connect(self._aspect)
        self.wsp, self.hsp = QSpinBox(), QSpinBox()
        for sp in (self.wsp, self.hsp):
            sp.setRange(16, 20000)
            sp.setSuffix(" px")
            sp.setFixedWidth(104)
            sp.setKeyboardTracking(False)
        self.wsp.setToolTip("Width of the picture in pixels")
        self.hsp.setToolTip("Height of the picture in pixels")
        self.wsp.valueChanged.connect(lambda v: self._typed("w", v))
        self.hsp.valueChanged.connect(lambda v: self._typed("h", v))
        full = QPushButton("Whole screen")
        full.setToolTip("Capture the entire screen (F)")
        full.clicked.connect(self._whole)
        self.go = QPushButton("Capture  (Enter)")
        self.go.setObjectName("run")
        self.go.clicked.connect(self._capture)
        no = QPushButton("Cancel  (Esc)")
        no.clicked.connect(lambda: self._finish(None))
        for w in (QLabel("Shape"), self.aspect, QLabel("Size"), self.wsp, QLabel("x"), self.hsp, full, self.go, no):
            lay.addWidget(w)
        bar.adjustSize()
        bar.move(max(0, int((self.width() - bar.width()) / 2)), 14)
        self.bar = bar
        self.go.setEnabled(False)

    # ---- helpers
    def _px(self, r):
        return int(round(r.width() * self.dpr)), int(round(r.height() * self.dpr))

    def _clamp(self, r):
        r = QRectF(r).normalized()
        w, h = min(r.width(), self.width()), min(r.height(), self.height())
        x = min(max(0.0, r.x()), self.width() - w)
        y = min(max(0.0, r.y()), self.height() - h)
        return QRectF(x, y, w, h)

    def _sync(self):
        self._busy = True
        w, h = self._px(self.sel) if not self.sel.isEmpty() else (self.wsp.minimum(), self.hsp.minimum())
        self.wsp.setValue(w)
        self.hsp.setValue(h)
        self._busy = False
        self.go.setEnabled(not self.sel.isEmpty() and self.sel.width() > 8 and self.sel.height() > 8)
        self.update()

    def _aspect(self, i):
        self._ratio = ASPECTS[i][1]
        if self._ratio and not self.sel.isEmpty():
            r = QRectF(self.sel.topLeft(), self.sel.size())
            r.setHeight(r.width() / self._ratio)
            self.sel = self._shape(r)
            self._sync()
        self.setFocus()

    def _fit(self, r):
        """Shrinks the area to the locked shape when it would leave the screen."""
        if self._ratio and (r.bottom() > self.height() or r.right() > self.width()):
            w = min(r.width(), self.width() - r.x(), (self.height() - r.y()) * self._ratio)
            return QRectF(r.x(), r.y(), w, w / self._ratio)
        return r

    def _typed(self, which, v):
        if self._busy:
            return
        if self.sel.isEmpty():
            self.sel = QRectF(self.width() * 0.2, self.height() * 0.2, self.width() * 0.5, self.height() * 0.5)
        w, h = self.sel.width(), self.sel.height()
        if which == "w":
            w = v / self.dpr
            h = w / self._ratio if self._ratio else h
        else:
            h = v / self.dpr
            w = h * self._ratio if self._ratio else w
        self.sel = self._shape(QRectF(self.sel.x(), self.sel.y(), w, h))
        self._sync()

    def _shape(self, r):
        """Moves the area back onto the screen (instead of cutting it short) and keeps a locked shape."""
        r = self._clamp(r)
        if self._ratio:
            r.setHeight(min(r.width() / self._ratio, self.height()))
            r.setWidth(r.height() * self._ratio)
            r = self._clamp(r)
        return r

    def _whole(self):
        self.sel = QRectF(0, 0, self.width(), self.height())
        self._sync()
        self._capture()

    def _capture(self):
        if self.sel.isEmpty():
            return
        img = self.shot.toImage()
        r = QRectF(self.sel.x() * self.dpr, self.sel.y() * self.dpr, self.sel.width() * self.dpr, self.sel.height() * self.dpr).toRect()
        self._finish(img.copy(r.intersected(img.rect())))

    def _finish(self, img):
        if self._finished:
            return
        self._finished = True
        self.hide()
        self.done.emit(img)
        self.deleteLater()

    # ---- mouse
    def _handles(self):
        r = self.sel
        cx, cy = r.center().x(), r.center().y()
        return {"tl": QPointF(r.left(), r.top()), "t": QPointF(cx, r.top()), "tr": QPointF(r.right(), r.top()), "r": QPointF(r.right(), cy),
                "br": QPointF(r.right(), r.bottom()), "b": QPointF(cx, r.bottom()), "bl": QPointF(r.left(), r.bottom()), "l": QPointF(r.left(), cy)}

    def _hit(self, p):
        if self.sel.isEmpty():
            return ""
        for k, c in self._handles().items():
            if abs(p.x() - c.x()) <= H + 3 and abs(p.y() - c.y()) <= H + 3:
                return k
        return "move" if self.sel.contains(p) else ""

    def mousePressEvent(self, e):
        if e.button() != Qt.MouseButton.LeftButton:
            return
        p = e.position()
        hit = self._hit(p)
        self._orig, self._anchor = QRectF(self.sel), p
        self._mode = hit or "new"
        if self._mode == "new":
            self.sel = QRectF(p, p)

    def mouseMoveEvent(self, e):
        p = e.position()
        if not self._mode:
            k = self._hit(p)
            self.setCursor({"move": Qt.CursorShape.SizeAllCursor, "tl": Qt.CursorShape.SizeFDiagCursor, "br": Qt.CursorShape.SizeFDiagCursor,
                            "tr": Qt.CursorShape.SizeBDiagCursor, "bl": Qt.CursorShape.SizeBDiagCursor, "t": Qt.CursorShape.SizeVerCursor,
                            "b": Qt.CursorShape.SizeVerCursor, "l": Qt.CursorShape.SizeHorCursor, "r": Qt.CursorShape.SizeHorCursor}.get(k, Qt.CursorShape.CrossCursor))
            return
        o, d = self._orig, p - self._anchor
        if self._mode == "move":
            self.sel = self._clamp(QRectF(o.x() + d.x(), o.y() + d.y(), o.width(), o.height()))
        elif self._mode == "new":
            r = QRectF(self._anchor, p).normalized()
            if self._ratio:
                h = r.width() / self._ratio
                r = QRectF(r.x(), self._anchor.y() if p.y() >= self._anchor.y() else self._anchor.y() - h, r.width(), h)
            self.sel = self._clamp(r)
        else:
            l, t, r, b = o.left(), o.top(), o.right(), o.bottom()
            m = self._mode
            if "l" in m:
                l = min(p.x(), r - 16)
            if "r" in m:
                r = max(p.x(), l + 16)
            if "t" in m:
                t = min(p.y(), b - 16)
            if "b" in m:
                b = max(p.y(), t + 16)
            n = QRectF(QPointF(l, t), QPointF(r, b))
            if self._ratio:
                if m in ("t", "b"):
                    n.setWidth(n.height() * self._ratio)
                else:
                    n.setHeight(n.width() / self._ratio)
            self.sel = self._clamp(n)
        self._sync()

    def mouseReleaseEvent(self, e):
        self._mode = ""
        self._sync()

    def mouseDoubleClickEvent(self, e):
        if self.sel.contains(e.position()):
            self._capture()

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key.Key_Escape:
            self._finish(None)
        elif k in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._capture()
        elif k == Qt.Key.Key_F:
            self._whole()
        elif k in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down) and not self.sel.isEmpty():
            st = 10 if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else 1
            dx = {Qt.Key.Key_Left: -st, Qt.Key.Key_Right: st}.get(k, 0)
            dy = {Qt.Key.Key_Up: -st, Qt.Key.Key_Down: st}.get(k, 0)
            self.sel = self._clamp(self.sel.translated(dx, dy))
            self._sync()

    # ---- drawing
    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.drawPixmap(self.rect(), self.shot)
        p.fillRect(self.rect(), QColor(0, 0, 0, 125))
        r = self.sel
        if r.isEmpty():
            f = QFont(p.font())
            f.setPixelSize(20)
            p.setFont(f)
            p.setPen(QColor(255, 255, 255, 235))
            p.drawText(QRectF(0, self.height() * 0.45, self.width(), 40), Qt.AlignmentFlag.AlignCenter, "Drag over the part of the screen you want")
            f.setPixelSize(13)
            p.setFont(f)
            p.setPen(QColor(255, 255, 255, 170))
            p.drawText(QRectF(0, self.height() * 0.45 + 40, self.width(), 24), Qt.AlignmentFlag.AlignCenter, "Enter captures  -  F takes the whole screen  -  Esc cancels")
            return
        sr = QRectF(r.x() * self.dpr, r.y() * self.dpr, r.width() * self.dpr, r.height() * self.dpr)
        p.drawPixmap(r, self.shot, sr)                              # the chosen part is shown bright
        p.setPen(QPen(GOLD, 2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(r)
        p.setPen(QPen(QColor(255, 255, 255, 60), 1, Qt.PenStyle.DotLine))                     # thirds, as a help to frame it
        for i in (1, 2):
            p.drawLine(QPointF(r.x() + r.width() * i / 3, r.y()), QPointF(r.x() + r.width() * i / 3, r.bottom()))
            p.drawLine(QPointF(r.x(), r.y() + r.height() * i / 3), QPointF(r.right(), r.y() + r.height() * i / 3))
        p.setPen(QPen(QColor(20, 18, 14), 1))
        p.setBrush(QColor("#e0cf94"))
        for c in self._handles().values():
            p.drawRect(QRectF(c.x() - H / 2, c.y() - H / 2, H, H))
        w, h = self._px(r)
        txt = "%d x %d px" % (w, h)
        f = QFont(p.font())
        f.setPixelSize(13)
        f.setBold(True)
        p.setFont(f)
        tw = p.fontMetrics().horizontalAdvance(txt) + 20
        ty = r.top() - 30 if r.top() > 40 else r.top() + 8
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(20, 18, 14, 230))
        p.drawRoundedRect(QRectF(r.left(), ty, tw, 24), 12, 12)
        p.setPen(QColor("#e0cf94"))
        p.drawText(QRectF(r.left(), ty, tw, 24), Qt.AlignmentFlag.AlignCenter, txt)


def start(screen, on_done):
    """Freezes `screen`, opens the picker over it and calls on_done(QImage or None). Returns the picker (keep a reference)."""
    shot = screen.grabWindow(0)
    pk = AreaPicker(shot, screen)
    pk.done.connect(on_done)
    pk.show()
    pk.raise_()
    pk.activateWindow()
    pk.setFocus()
    return pk
