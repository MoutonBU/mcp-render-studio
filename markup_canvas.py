"""The markup canvas: an ArchiCAD screenshot with a mask brush (the area the AI may change), a pen, arrows, boxes and text notes."""
import look as _palette
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QApplication, QLabel, QGraphicsEllipseItem, QGraphicsItem, QGraphicsLineItem, QGraphicsPathItem, QGraphicsPixmapItem, QGraphicsPolygonItem,
                               QGraphicsRectItem, QGraphicsScene, QGraphicsView, QInputDialog)
import math

MASK_RED = QColor(255, 45, 85, 130)


def place_words(x, y, w, h):
    """Where a point is in the picture, in words ('upper left', 'centre', 'lower right', 'left'...)."""
    col = "left" if x < w / 3 else "right" if x > 2 * w / 3 else ""
    row = "upper" if y < h / 3 else "lower" if y > 2 * h / 3 else ""
    if not col and not row:
        return "centre"
    return (row + " " + col).strip() if row and col else (row + " centre" if row else col)


class Label(QGraphicsItem):
    """A written note or a stamp (a pointer with a label, e.g. 'person'). Font, colour and size can be changed after it is placed."""

    def __init__(self, text, font, color, pointer=False, pill=False):
        super().__init__()
        self.txt, self.font_, self.color, self.pointer, self.pill = text, QFont(font), QColor(color), pointer, pill
        self.stamp = pointer
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)

    def text(self):
        return self.txt

    def _box(self):
        fm = QFontMetricsF(self.font_)
        lines = self.txt.split("\n")
        w = max(fm.horizontalAdvance(l) for l in lines)
        h = fm.lineSpacing() * len(lines)
        return fm, lines, w, h

    def _pad(self):
        return self.font_.pixelSize() * 0.35

    def _rect(self):
        fm, lines, w, h = self._box()
        pad = self._pad()
        if self.pointer:                                              # the pill sits above the tip, which is at the item's position
            tip = self.font_.pixelSize() * 0.7
            return QRectF(-w / 2 - pad, -h - 2 * pad - tip, w + 2 * pad, h + 2 * pad)
        if self.pill:
            return QRectF(0, 0, w + 2 * pad, h + 2 * pad)
        return QRectF(0, 0, w, h)

    def boundingRect(self):
        return self._rect().adjusted(-4, -4, 4, 4 + (self.font_.pixelSize() * 0.8 if self.pointer else 0))

    def shape(self):
        p = QPainterPath()
        p.addRect(self.boundingRect())
        return p

    def paint(self, p, opt, widget=None):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        fm, lines, w, h = self._box()
        r, pad = self._rect(), self._pad()
        if self.pointer or self.pill:
            p.setPen(QPen(QColor(255, 255, 255, 200), max(1.0, self.font_.pixelSize() / 18)))
            p.setBrush(self.color)
            p.drawRoundedRect(r, r.height() * 0.3, r.height() * 0.3)
            if self.pointer:
                tip = self.font_.pixelSize() * 0.7
                tri = QPolygonF([QPointF(-tip * 0.5, r.bottom() - 1), QPointF(tip * 0.5, r.bottom() - 1), QPointF(0, 0)])
                p.drawPolygon(tri)
            lum = 0.299 * self.color.red() + 0.587 * self.color.green() + 0.114 * self.color.blue()
            p.setPen(QColor(20, 20, 20) if lum > 150 else QColor(255, 255, 255))
            p.setFont(self.font_)
            p.drawText(r, int(Qt.AlignmentFlag.AlignCenter), self.txt)
        else:
            path = QPainterPath()
            y = fm.ascent()
            for l in lines:
                path.addText(0, y, self.font_, l)
                y += fm.lineSpacing()
            p.setPen(QPen(QColor(0, 0, 0, 230), max(1.0, self.font_.pixelSize() / 8), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(path)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self.color)
            p.drawPath(path)
        if self.isSelected():
            p.setPen(QPen(QColor(_palette.theme_qss("#b39a55")), 0, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(self.boundingRect())

    def anchor(self):
        """The point to describe in words: the tip of a stamp, else the middle of the note."""
        return self.scenePos() if self.pointer else self.mapToScene(self._rect().center())


STAMPS = ("Person", "Car", "Tree", "Dog", "Bicycle", "Furniture", "Plant", "Light", "Door", "Window")
CIRCLE_TOOLS = ("brush", "pen", "highlight", "eraser", "line", "arrow", "box", "ellipse")


class MarkupCanvas(QGraphicsView):
    """tool: 'brush' (mask), 'pen', 'highlight', 'line', 'arrow', 'box', 'ellipse', 'text', 'stamp', 'eraser', 'move'"""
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
        self.opacity = 1.0           # 0.1 .. 1 for pen, line, arrow, shapes
        self.fill = False            # boxes and circles filled (see-through)
        self.text_px = 26            # on-screen size of written notes and stamps
        self.font_family, self.bold, self.italic = "", True, False
        self.pill = False            # notes on a coloured label
        self.stamp = "Person"
        self._hover = None
        self.viewport().setMouseTracking(True)
        self.base_item = None
        self.base_image = None   # QImage, the screenshot at its own size
        self.mask_items, self.markup_items, self._undo, self._erased = [], [], [], []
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
        self.mask_items, self.markup_items, self._undo, self._erased = [], [], [], []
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

    def _col(self, mul=1.0):
        c = QColor(self.color)
        c.setAlphaF(max(0.05, min(1.0, self.opacity * mul)))
        return c

    def _font(self):
        f = QFont(self.font_family) if self.font_family else QFont()
        f.setBold(self.bold)
        f.setItalic(self.italic)
        f.setPixelSize(int(max(8, self.text_px / self.px_scale())))
        return f

    def _add(self, it, z=3):
        it.setZValue(z)
        it.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.scene().addItem(it)
        self.markup_items.append(it)
        self._undo.append(it)

    def restyle_selected(self):
        """Font, size and colour changes apply to the selected notes too."""
        for it in self.scene().selectedItems():
            if isinstance(it, Label):
                it.prepareGeometryChange()
                it.font_, it.color, it.pill = self._font(), QColor(self.color), (self.pill and not it.pointer)
                it.update()
            elif hasattr(it, "pen") and it in self.markup_items and not isinstance(it, QGraphicsPixmapItem):
                pen = it.pen()
                pen.setColor(self._col())
                it.setPen(pen)

    def delete_selected(self):
        gone = [it for it in self.scene().selectedItems() if it in self.markup_items]
        for it in gone:
            self.scene().removeItem(it)
            self.markup_items.remove(it)
        if gone:
            self._undo.append(("erased", gone))
            self.changed.emit()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            return self.delete_selected()
        super().keyPressEvent(e)

    def _erase_at(self, p):
        r = max(3.0, self.size / 2 / self.px_scale())
        path = QPainterPath()
        path.addEllipse(p, r, r)
        hit = [it for it in self.scene().items(path, Qt.ItemSelectionMode.IntersectsItemShape) if it in self.markup_items]
        for it in hit:
            self.scene().removeItem(it)
            self.markup_items.remove(it)
            self._erased.append(it)
        if hit:
            self.viewport().update()

    def mousePressEvent(self, e):
        if self.base_image is None or e.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(e)
        if self.tool == "move":
            return super().mousePressEvent(e)                     # items can be dragged; Delete removes the selected ones
        self.scene().clearSelection()
        p = self.mapToScene(e.position().toPoint())
        self._start = p
        sc = self.scene()
        if self.tool == "eraser":
            self._erased = []
            self._cur = "erase"
            self._erase_at(p)
        elif self.tool in ("brush", "pen", "highlight"):
            self._path = QPainterPath(p)
            self._path.lineTo(p + QPointF(0.01, 0.01))
            it = QGraphicsPathItem(self._path)
            if self.tool == "highlight":                          # a wide see-through marker stroke
                col = QColor(self.color)
                col.setAlpha(int(95 * self.opacity + 20 * (1 - self.opacity)))
                w = self._stroke_w()
            else:
                col = MASK_RED if self.tool == "brush" else self._col()
                w = self._stroke_w() if self.tool == "brush" else self._line_w()
            it.setPen(QPen(col, w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            if self.tool == "brush":
                it.setZValue(1)
                sc.addItem(it)
                self.mask_items.append(it)
                self._undo.append(it)
            else:
                self._add(it, 2 if self.tool == "highlight" else 3)
            self._cur = it
        elif self.tool in ("line", "arrow"):
            it = QGraphicsLineItem(p.x(), p.y(), p.x(), p.y())
            it.setPen(QPen(self._col(), self._line_w(), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            self._add(it)
            if self.tool == "arrow":
                head = QGraphicsPolygonItem(it)
                head.setBrush(QBrush(self._col()))
                head.setPen(QPen(Qt.PenStyle.NoPen))
                it._head = head
            self._cur = it
        elif self.tool in ("box", "ellipse"):
            it = QGraphicsRectItem(QRectF(p, p)) if self.tool == "box" else QGraphicsEllipseItem(QRectF(p, p))
            it.setPen(QPen(self._col(), self._line_w()))
            if self.fill:
                it.setBrush(QBrush(self._col(0.3)))
            self._add(it)
            self._cur = it
        elif self.tool in ("text", "stamp"):
            if self.tool == "text":
                txt, ok = QInputDialog.getMultiLineText(self, "Note", "Text of the note (it is also added to the prompt):")
            else:
                txt, ok = (self.stamp, True)
                if txt == "Custom...":
                    txt, ok = QInputDialog.getText(self, "Stamp", "What is it? (a word or two, e.g. 'woman with a pram')")
            if ok and txt.strip():
                it = Label(txt.strip(), self._font(), self._col(), pointer=(self.tool == "stamp"), pill=(self.pill and self.tool == "text"))
                it.setPos(p)
                self._add(it)
                self.changed.emit()
        e.accept()

    def mouseMoveEvent(self, e):
        self._hover = e.position().toPoint()
        if self._cur is None:
            if self.tool in CIRCLE_TOOLS:
                self.viewport().update()
            return super().mouseMoveEvent(e)
        p = self.mapToScene(e.position().toPoint())
        it = self._cur
        if it == "erase":
            self._erase_at(p)
            self.viewport().update()
            return e.accept()
        if isinstance(it, QGraphicsPathItem):
            last = self._path.currentPosition()
            if abs(p.x() - last.x()) + abs(p.y() - last.y()) < 1.5 / max(self.px_scale(), 1e-6):
                return e.accept()                            # less than a screen pixel: nothing to draw
            self._path.lineTo(p)
            it.setPath(self._path)
        elif isinstance(it, QGraphicsLineItem):
            it.setLine(self._start.x(), self._start.y(), p.x(), p.y())
            if hasattr(it, "_head"):
                self._update_head(it)
        elif isinstance(it, (QGraphicsRectItem, QGraphicsEllipseItem)):
            it.setRect(QRectF(self._start, p).normalized())
        self.viewport().update()
        e.accept()

    def leaveEvent(self, e):
        self._hover = None
        self.viewport().update()
        super().leaveEvent(e)

    def set_tool(self, tool):
        self.tool = tool
        self.scene().clearSelection()
        cur = {"text": Qt.CursorShape.IBeamCursor, "move": Qt.CursorShape.SizeAllCursor, "stamp": Qt.CursorShape.CrossCursor}.get(tool)
        self.viewport().setCursor(Qt.CursorShape.BlankCursor if tool in ("brush", "pen", "highlight", "eraser") else (cur or Qt.CursorShape.CrossCursor))
        self.viewport().update()

    def paintEvent(self, e):
        super().paintEvent(e)
        if self._hover is None or self.tool not in CIRCLE_TOOLS or self.base_image is None:
            return
        px = self.size / 2.0 if self.tool in ("brush", "highlight", "eraser") else max(2.0, self.size / 4.0) / 2.0
        p = QPainter(self.viewport())                         # a ring that shows exactly how big the brush is
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = QPointF(self._hover)
        p.setPen(QPen(QColor(0, 0, 0, 200), 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(c, px, px)
        p.setPen(QPen(QColor(255, 255, 255, 230) if self.tool != "eraser" else QColor("#ffb454"), 1.5))
        p.drawEllipse(c, px, px)
        p.end()

    def mouseReleaseEvent(self, e):
        if self._cur is not None:
            if self._cur == "erase" and self._erased:
                self._undo.append(("erased", self._erased))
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
            if isinstance(it, tuple):                          # items that were erased or deleted come back
                for x in it[1]:
                    self.scene().addItem(x)
                    self.markup_items.append(x)
                self.changed.emit()
                return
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
        return [it.text() for it in self.markup_items if isinstance(it, Label)]

    def legend(self):
        """Every note and stamp with where it sits in the picture, e.g. 'person (lower left)'. Goes into the prompt so the model knows what each mark means."""
        out = []
        if self.base_image is None:
            return out
        w, h = self.base_image.width(), self.base_image.height()
        for it in self.markup_items:
            if isinstance(it, Label):
                a = it.anchor()
                out.append("%s (%s)" % (it.text().replace("\n", " "), place_words(a.x(), a.y(), w, h)))
        return out

    def export_original(self) -> QImage:
        return self.base_image.copy()

    def export_markup(self) -> QImage:
        """The screenshot with the pen, arrows, boxes and notes (not the red mask)."""
        for it in self.mask_items:
            it.setVisible(False)
        self.scene().clearSelection()
        sel = []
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
