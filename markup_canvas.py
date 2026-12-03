"""The markup canvas: an ArchiCAD screenshot with a mask brush (the area the AI may change), a pen, arrows, boxes and text notes."""
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QImage, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QApplication, QLabel, QGraphicsLineItem, QGraphicsPathItem, QGraphicsPixmapItem, QGraphicsPolygonItem,
                               QGraphicsRectItem, QGraphicsScene, QGraphicsSimpleTextItem, QGraphicsView, QInputDialog)
import math

MASK_RED = QColor(255, 45, 85, 130)


class MarkupCanvas(QGraphicsView):
    """tool: 'brush' (mask), 'pen', 'arrow', 'box', 'text'"""
    imageDropped = Signal(object)          # a QImage dropped on the canvas or pasted
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setScene(QGraphicsScene(self))
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.setBackgroundBrush(QBrush(QColor("#0a0a09")))
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.MinimalViewportUpdate)
        self.setOptimizationFlags(QGraphicsView.OptimizationFlag.DontSavePainterState | QGraphicsView.OptimizationFlag.DontAdjustForAntialiasing)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setAcceptDrops(True)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.tool = "brush"
        self.size = 24          # on-screen size of the pen / brush, in pixels
        self.color = QColor("#ff3b30")
        self.base_item = None
        self.base_image = None   # QImage, the screenshot at its own size
        self.mask_items, self.markup_items, self._undo = [], [], []
        self._cur = None
        self._start = QPointF()
        self._path = None
        self._fit = True
        self.hint = QLabel("Open, drag in or paste (Ctrl+V) an ArchiCAD screenshot", self)
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setStyleSheet("color:#6c7078;font-size:15px;background:transparent;")

    # ---------- image ----------
    def has_image(self):
        return self.base_image is not None

    def set_image(self, img: QImage):
        self.scene().clear()
        self.mask_items, self.markup_items, self._undo = [], [], []
        self.base_image = img.convertToFormat(QImage.Format.Format_ARGB32)
        disp = self.base_image                              # show a screen-sized copy: painting over a 4K picture on every pen move is what makes drawing lag
        big = max(disp.width(), disp.height())
        k = 1.0
        if big > 2200:
            k = 2200.0 / big
            disp = disp.scaled(int(disp.width() * k), int(disp.height() * k), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        self.base_item = QGraphicsPixmapItem(QPixmap.fromImage(disp))
        self.base_item.setScale(1.0 / k)
        self.base_item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self.base_item.setCacheMode(QGraphicsPixmapItem.CacheMode.DeviceCoordinateCache)
        self.hint.hide()
        self.base_item.setZValue(0)
        self.scene().addItem(self.base_item)
        self.scene().setSceneRect(QRectF(self.base_image.rect()))
        self._fit = True
        self.fit()
        self.viewport().update()

    def fit(self):
        if self.base_item is not None:
            self.fitInView(self.base_item, Qt.AspectRatioMode.KeepAspectRatio)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.hint.setGeometry(self.rect())
        if self._fit:
            self.fit()

    def wheelEvent(self, e):
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._fit = False
            f = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
            self.scale(f, f)
        else:
            super().wheelEvent(e)

    def px_scale(self):
        return max(self.transform().m11(), 1e-6)

    # ---------- drawing ----------
    def _stroke_w(self):
        return max(2.0, self.size / self.px_scale())

    def _line_w(self):
        return max(2.0, self.size / 4 / self.px_scale())

    def mousePressEvent(self, e):
        if self.base_image is None or e.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(e)
        p = self.mapToScene(e.position().toPoint())
        self._start = p
        sc = self.scene()
        if self.tool in ("brush", "pen", "highlight"):
            self._path = QPainterPath(p)
            self._path.lineTo(p + QPointF(0.01, 0.01))
            it = QGraphicsPathItem(self._path)
            if self.tool == "highlight":                          # a wide see-through marker stroke
                col = QColor(self.color)
                col.setAlpha(95)
                w = self._stroke_w()
            else:
                col = MASK_RED if self.tool == "brush" else self.color
                w = self._stroke_w() if self.tool == "brush" else self._line_w()
            pen = QPen(col, w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            it.setPen(pen)
            it.setZValue(1 if self.tool == "brush" else (2 if self.tool == "highlight" else 3))
            sc.addItem(it)
            (self.mask_items if self.tool == "brush" else self.markup_items).append(it)
            self._undo.append(it)
            self._cur = it
        elif self.tool == "arrow":
            it = QGraphicsLineItem(p.x(), p.y(), p.x(), p.y())
            it.setPen(QPen(self.color, self._line_w(), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            it.setZValue(3)
            sc.addItem(it)
            self.markup_items.append(it)
            self._undo.append(it)
            head = QGraphicsPolygonItem(it)
            head.setBrush(QBrush(self.color))
            head.setPen(QPen(Qt.PenStyle.NoPen))
            it._head = head
            self._cur = it
        elif self.tool == "box":
            it = QGraphicsRectItem(QRectF(p, p))
            it.setPen(QPen(self.color, self._line_w()))
            it.setZValue(3)
            sc.addItem(it)
            self.markup_items.append(it)
            self._undo.append(it)
            self._cur = it
        elif self.tool == "text":
            txt, ok = QInputDialog.getText(self, "Note", "Text of the note (it is also added to the prompt):")
            if ok and txt.strip():
                it = QGraphicsSimpleTextItem(txt.strip())
                f = it.font()
                f.setBold(True)
                f.setPixelSize(int(max(14, self.size * 1.4 / self.px_scale())))
                it.setFont(f)
                it.setBrush(QBrush(self.color))
                it.setPen(QPen(QColor(0, 0, 0), max(1.0, f.pixelSize() / 22)))
                it.setPos(p)
                it.setZValue(3)
                sc.addItem(it)
                self.markup_items.append(it)
                self._undo.append(it)
                self.changed.emit()
        e.accept()

    def mouseMoveEvent(self, e):
        if self._cur is None:
            return super().mouseMoveEvent(e)
        p = self.mapToScene(e.position().toPoint())
        it = self._cur
        if isinstance(it, QGraphicsPathItem):
            last = self._path.currentPosition()
            if abs(p.x() - last.x()) + abs(p.y() - last.y()) < 1.5 / max(self.px_scale(), 1e-6):
                return e.accept()                            # less than a screen pixel: nothing to draw
            self._path.lineTo(p)
            it.setPath(self._path)
        elif isinstance(it, QGraphicsLineItem):
            it.setLine(self._start.x(), self._start.y(), p.x(), p.y())
            self._update_head(it)
        elif isinstance(it, QGraphicsRectItem):
            it.setRect(QRectF(self._start, p).normalized())
        e.accept()

    def mouseReleaseEvent(self, e):
        if self._cur is not None:
            self._cur = None
            self.changed.emit()
        super().mouseReleaseEvent(e)

    @staticmethod
    def _update_head(line_item):
        ln = line_item.line()
        ang = math.atan2(ln.dy(), ln.dx())
        L = max(10.0, line_item.pen().widthF() * 4.5)
        p2 = ln.p2()
        pts = [p2,
               QPointF(p2.x() - L * math.cos(ang - 0.45), p2.y() - L * math.sin(ang - 0.45)),
               QPointF(p2.x() - L * math.cos(ang + 0.45), p2.y() - L * math.sin(ang + 0.45))]
        line_item._head.setPolygon(QPolygonF(pts))

    def undo(self):
        while self._undo:
            it = self._undo.pop()
            if it.scene() is not None:
                self.scene().removeItem(it)
                for lst in (self.mask_items, self.markup_items):
                    if it in lst:
                        lst.remove(it)
                self.changed.emit()
                return

    def clear_mask(self):
        for it in list(self.mask_items):
            self.scene().removeItem(it)
        self.mask_items.clear()
        self.changed.emit()

    def clear_markup(self):
        for it in list(self.markup_items):
            self.scene().removeItem(it)
        self.markup_items.clear()
        self.changed.emit()

    # ---------- what goes to the AI ----------
    def notes(self):
        return [it.text() for it in self.markup_items if isinstance(it, QGraphicsSimpleTextItem)]

    def export_original(self) -> QImage:
        return self.base_image.copy()

    def export_markup(self) -> QImage:
        """The screenshot with the pen, arrows, boxes and notes (not the red mask)."""
        for it in self.mask_items:
            it.setVisible(False)
        sel = self.scene().selectedItems()
        img = QImage(self.base_image.size(), QImage.Format.Format_ARGB32)
        img.fill(Qt.GlobalColor.transparent)
        p = QPainter(img)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.scene().render(p, QRectF(img.rect()), QRectF(self.base_image.rect()))
        p.end()
        for it in self.mask_items:
            it.setVisible(True)
        del sel
        return img

    def export_mask(self):
        """White where the brush went, black elsewhere; None when nothing was painted."""
        if not self.mask_items:
            return None
        img = QImage(self.base_image.size(), QImage.Format.Format_RGB32)
        img.fill(QColor(0, 0, 0))
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for it in self.mask_items:
            pen = QPen(QColor(255, 255, 255), it.pen().widthF(), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawPath(it.path())
        p.end()
        return img

    # ---------- drop / paste ----------
    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasImage():
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        e.acceptProposedAction()

    def dropEvent(self, e):
        md = e.mimeData()
        img = QImage()
        if md.hasUrls():
            img = QImage(md.urls()[0].toLocalFile())
        elif md.hasImage():
            img = QImage(md.imageData())
        if not img.isNull():
            self.imageDropped.emit(img)

    def paste_image(self):
        md = QApplication.clipboard().mimeData()
        if md.hasImage():
            img = QImage(md.imageData())
            if not img.isNull():
                self.imageDropped.emit(img)
                return True
        return False
