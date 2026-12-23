"""The node workspace: picture nodes and generator nodes on an endless canvas, joined by wires.
A wire from a picture (or another generator) into a generator says "use this picture". In the prompt, @name points at one of the
connected pictures. Pan with the middle mouse button or Space + drag, zoom with the wheel."""
import json
import os
import random
import re
import shutil
import math
import time

from PySide6.QtCore import QObject, QRegularExpression, QEvent, QBuffer, QByteArray, QIODevice, QPointF, QRectF, QLineF, QVariantAnimation, QEasingCurve, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QImageReader, QRegularExpressionValidator, QDesktopServices, QBrush, QColor, QFont, QIcon, QImage, QKeySequence, QLinearGradient, QRadialGradient, QPainter, QPainterPath, QPainterPathStroker, QPen, QPixmap, QPolygonF, QTransform
from PySide6.QtWidgets import (QStyledItemDelegate, QStyle, QCheckBox, QApplication, QComboBox, QDialog, QFileDialog, QLineEdit, QListWidget, QListWidgetItem, QFrame, QGraphicsItem, QGraphicsPathItem, QGraphicsProxyWidget, QGraphicsScene,
                               QGraphicsView, QLabel, QMenu, QPlainTextEdit, QPushButton, QSpinBox, QDoubleSpinBox, QToolButton, QVBoxLayout, QWidget, QHBoxLayout)

import cloud_client
import cloud_models
import brands
import look
import polish
import window_capture

ACCENT = "#b39a55"                 # the gold; use accent() so a chosen look can recolour it


def accent():
    return look.tint_hex(ACCENT)
PORT_HIT = 18
TAGS = {"gold": ("Gold", "#b39a55"), "blue": ("Blue", "#5b8def"), "green": ("Green", "#55b37e"), "violet": ("Violet", "#a57fc6"),
        "red": ("Red", "#d0654f"), "teal": ("Teal", "#4fb3b3")}


def pal():
    if look.light():
        return dict(bg="#e9ebee", dot="#c5c9d0", card="#ffffff", edge="#c9ccd2", sub="#4a4f57", wire="#5b6fb5", img="#dfe2e7")
    return {k: look.tint_hex(v) for k, v in dict(bg="#191a1d", dot="#292b30", card="#202125", edge="#34363c", sub="#c7cbd1", wire="#4a5a9a", img="#0a0a09").items()}


def _png(img):
    ba = QByteArray()
    b = QBuffer(ba)
    b.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(b, "PNG")
    return bytes(ba.data())


from worker_lifetime import StudioThread


class _Work(StudioThread):
    """Runs one cloud call (upscale, assistant) off the window thread."""
    done = Signal(object, str)
    progress = Signal(str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    credits = None

    @staticmethod
    def _log(text):
        """One line per new step in last_run.log (next to engine.log), so a run that hangs can be read afterwards: the last line says where it stood."""
        try:
            import re
            import time
            import mot_studio_render as M
            key = re.sub(r"[\d:%.]+", "", str(text))[:48]
            if key == getattr(_Work, "_last_key", None):
                return
            _Work._last_key = key
            with open(os.path.join(M.DATA_DIR, "last_run.log"), "a", encoding="utf-8") as f:
                f.write("%s  %s\n" % (time.strftime("%H:%M:%S"), str(text).replace("\n", " ")[:1200]))
        except Exception:
            pass

    def run(self):
        def prog(t):
            self._log(t)
            self.progress.emit(t)
        try:
            cloud_client.pop_credits()
            self._log("--- start")
            res = self.fn(prog)
            self.credits = cloud_client.pop_credits()
            self._log("--- worker finished")
            self.done.emit(res, "")
        except Exception as ex:
            import traceback
            self._log("--- FAILED: " + traceback.format_exc()[-1000:])
            self.credits = cloud_client.pop_credits()
            self.done.emit(None, str(ex))


KIND_EDGE = {"gen": "#ffc15a", "angle": "#ffc15a", "roomangle": "#ffc15a", "upscale": "#ffc15a", "camera": "#ffc15a", "variations": "#ffc15a", "assistant": "#b79bff",
             "video": "#55e6b8", "vedit": "#55e6b8", "timeline": "#55e6b8"}          # the thin line above a card: picture work gold-orange, text violet, video green
TYPE_COL = {"image": "#d4a373", "text": "#a99fc4", "video": "#8fb3a6", "audio": "#8aa5c4"}          # port colours by data type, as in Magnific (image purple, text blue)


def draw_port(p, pos, t, c, enabled, n, label=None):
    """A round port with the kind of media on it (text T, picture, video camera, speaker); a small number shows how many wires are connected."""
    col = QColor(TYPE_COL.get(t, c["wire"]))
    p.save()
    p.setOpacity(1.0 if enabled else 0.35)
    p.setPen(QPen(col if n else QColor(c["edge"]), 2 if n else 1))
    p.setBrush(QColor(c["card"]))
    p.drawEllipse(pos, 16, 16)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(col)
    x, y = pos.x(), pos.y()
    if t == "text":
        f = QFont(p.font())
        f.setPixelSize(15)
        f.setBold(True)
        p.setFont(f)
        p.setPen(col)
        p.drawText(QRectF(x - 12, y - 12, 24, 24), Qt.AlignmentFlag.AlignCenter, "T")
    elif t == "image":
        p.drawRoundedRect(QRectF(x - 8, y - 7, 16, 14), 3, 3)
        p.setBrush(QColor(c["card"]))
        p.drawPolygon(QPolygonF([QPointF(x - 6, y + 5), QPointF(x - 1, y - 1), QPointF(x + 2, y + 3), QPointF(x + 4, y + 1), QPointF(x + 7, y + 5)]))
        p.drawEllipse(QPointF(x - 3.5, y - 3), 1.6, 1.6)
    elif t == "video":
        p.drawRoundedRect(QRectF(x - 9, y - 6, 12, 12), 3, 3)
        p.drawPolygon(QPolygonF([QPointF(x + 4, y), QPointF(x + 9, y - 4), QPointF(x + 9, y + 4)]))
    elif t == "audio":
        p.drawPolygon(QPolygonF([QPointF(x - 8, y - 3), QPointF(x - 4, y - 3), QPointF(x + 1, y - 7), QPointF(x + 1, y + 7), QPointF(x - 4, y + 3), QPointF(x - 8, y + 3)]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(col, 1.6))
        p.drawArc(QRectF(x - 2, y - 4.5, 9, 9), -60 * 16, 120 * 16)
    if label is not None:                                      # the number of this slot: pictures are picture 1, 2, 3 ... in the order of these ports
        p.setOpacity(1.0)
        p.setPen(QPen(col if n else QColor(c["edge"]), 1))
        p.setBrush(QColor(accent()) if n else QColor(c["card"]))
        p.drawEllipse(QPointF(x - 13, y - 14), 8, 8)
        f = QFont(p.font())
        f.setPixelSize(11)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#1b1814") if n else QColor(c["sub"]))
        p.drawText(QRectF(x - 21, y - 22, 16, 16), Qt.AlignmentFlag.AlignCenter, str(label))
    p.restore()
    if n > 1:
        p.save()
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawEllipse(QPointF(pos.x() + 12, pos.y() - 12), 8, 8)
        p.setPen(QColor("#111111"))
        f = QFont(p.font())
        f.setPixelSize(10)
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(pos.x() + 4, pos.y() - 20, 16, 16), Qt.AlignmentFlag.AlignCenter, str(n))
        p.restore()


GRID = 28                                                     # the dots of the canvas; nodes and sizes snap to them


class ClipProxy(QGraphicsProxyWidget):
    """Holds a card's controls and cuts off anything that would stick out past the card's rounded outline."""
    def __init__(self, node):
        super().__init__(node)
        self.node = node
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemClipsToShape, True)

    def shape(self):
        return self.mapFromParent(self.node.card_path()).intersected(self.boundingRect_path())

    def boundingRect_path(self):
        pth = QPainterPath()
        pth.addRect(QGraphicsProxyWidget.boundingRect(self))
        return pth


class Grip(QGraphicsItem):
    """The resize handle at the bottom right of a node (drag it to make the node bigger or smaller)."""
    S = 28

    def __init__(self, node):
        super().__init__(node)
        self.node = node
        self.setZValue(50)
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.CursorShape.SizeFDiagCursor)
        self.hot = False
        self._start = None

    def boundingRect(self):
        return QRectF(0, 0, self.S, self.S)

    def paint(self, p, opt, widget=None):
        n = self.node
        pos = QPointF(n.w - self.S, n.h - self.S)
        if self.pos() != pos:
            self.setPos(pos)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        col = QColor(accent() if (self.hot or n.isSelected()) else "#8b9097")
        col.setAlpha(255 if (self.hot or n.isSelected()) else 130)
        p.setPen(QPen(col, 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for k in (7, 13, 19):
            p.drawLine(QPointF(self.S - 5, self.S - 5 - k), QPointF(self.S - 5 - k, self.S - 5))

    def hoverEnterEvent(self, e):
        self.hot = True
        self.update()

    def hoverLeaveEvent(self, e):
        self.hot = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._start = (e.scenePos(), self.node.w, self.node.h)
            e.accept()
        else:
            e.ignore()

    def mouseMoveEvent(self, e):
        if self._start:
            sp, w0, h0 = self._start
            d = e.scenePos() - sp
            w, h = w0 + d.x(), h0 + d.y()
            if self.node.canvas.snap:
                w, h = round(w / GRID) * GRID, round(h / GRID) * GRID
            self.node.apply_size(w, h)
            e.accept()

    def mouseReleaseEvent(self, e):
        if self._start:
            self._start = None
            self.node.canvas.touch()
            e.accept()


class Corners(QGraphicsItem):
    """The little gold corner marks. They follow the card's rounded corners and sit above everything the card holds."""
    R, O, L = 12, 5, 16

    def __init__(self, node):
        super().__init__(node)
        self.node = node
        self.setZValue(60)
        self.setAcceptedMouseButtons(Qt.MouseButton.NoButton)

    def boundingRect(self):
        return QRectF(0, 0, self.node.w, self.node.h)

    def paint(self, p, opt, widget=None):
        n = self.node
        if look.light():
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(look.tc("#b39a55", 235 if n.isSelected() else 150), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
        p.setBrush(Qt.BrushStyle.NoBrush)
        R, O, L = self.R, self.O, self.L
        ro = R - O
        tl = QPainterPath(QPointF(O, R + L))                        # top left: down the edge, round the curve, along the top
        tl.lineTo(O, R)
        tl.arcTo(QRectF(O, O, 2 * ro, 2 * ro), 180, -90)
        tl.lineTo(R + L, O)
        for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
            tr = QTransform()
            tr.translate(0 if sx > 0 else n.w, 0 if sy > 0 else n.h)
            tr.scale(sx, sy)
            p.drawPath(tr.map(tl))


class Node(QGraphicsItem):
    W = 300
    kind = "node"
    out_type = "image"          # what the output port sends: "image" or "text" (None: no output)
    in_types = ()               # what the input port accepts
    single_input = False        # a new connection replaces the old one
    is_video = False

    def __init__(self, canvas, nid, title):
        super().__init__()
        self.canvas, self.nid, self.title = canvas, nid, title
        self.setAcceptHoverEvents(True)
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setZValue(2)
        self.w, self.h = self.W, 200
        self.pix = None
        self.path = ""
        self.wires = []
        self.cost_text = ""         # what a run costs (price quote) and what it used, drawn at the right of the title
        self.user_size = False      # set once the node was resized by hand
        self._rev = 1.0             # 0..1: how far the newest picture has faded in
        self._sample_rect = None
        self.grip = Grip(self)
        self.corners = Corners(self)
        try:
            from PySide6.QtCore import QTimer
            import card_icons
            QTimer.singleShot(0, lambda n=self: card_icons.apply(n))        # once the card has built its controls
        except Exception:
            pass

    MIN_W, MIN_H = 160, 100

    def card_path(self, item=None):
        """The card's rounded outline, in the coordinates of a child item: what a child must never draw outside."""
        pth = QPainterPath()
        pth.addRoundedRect(QRectF(0, 0, self.w, self.h), 12, 12)
        return pth if item is None else item.mapFromParent(pth)

    def apply_size(self, w, h, user=True):
        w, h = max(self.MIN_W, int(w)), max(self.MIN_H, int(h))
        if (w, h) == (self.w, self.h):
            return
        self.prepareGeometryChange()
        self.w, self.h = w, h
        self.user_size = user or self.user_size
        self.on_resize()
        for wr in self.wires:
            wr.refresh()
        self.update()

    def on_resize(self):
        pass

    @property
    def has_in(self):
        return bool(self.in_types)

    @property
    def has_out(self):
        return self.out_type is not None

    PORT_ORDER = ("text", "image", "video", "audio")

    def boundingRect(self):
        return QRectF(-52, -30, self.w + 104, max(self.h, 26 + self.pitch() * max(1, len(self.slot_list()))) + 46)

    def in_ports(self):
        """The input ports, one per kind of media the node accepts (Magnific style): text, pictures, videos, audio."""
        return [t for t in self.PORT_ORDER if t in self.in_types]

    def wires_in(self, t):
        return sorted((w for w in self.wires if w.dst is self and w.src.out_type == t), key=lambda w: getattr(w, "slot", 0))

    def slot_list(self):
        """Every input port that is shown: one per kind, numbered, and as many as the highest numbered one in use (an emptied slot stays visible so the next picture takes its place)."""
        return [(t, i) for t in self.in_ports() for i in range(max(1, max([getattr(w, "slot", 0) for w in self.wires_in(t)] + [-1]) + 1))]

    def slot_of(self, wire):
        return getattr(wire, "slot", 0)

    def slot_used(self, t, i):
        return any(getattr(w, "slot", 0) == i for w in self.wires_in(t))

    def pitch(self):
        """Distance between ports: 44, squeezed (never below 36) so many ports stay beside the card."""
        n = len(self.slot_list())
        return 44 if n < 2 else max(36, min(44, (self.h - 40) / (n - 1)))

    def port_enabled(self, t):
        return True

    def port_point(self, t, i=0):
        sl = self.slot_list()
        k = sl.index((t, i)) if (t, i) in sl else 0
        return QPointF(-30, 26 + self.pitch() * k)

    def out_pos(self):
        return self.mapToScene(self.w + 30, 26)

    def in_pos(self, t=None, i=0):
        ps = self.in_ports()
        return self.mapToScene(self.port_point(t if t in ps else (ps[0] if ps else "image"), i))

    def img_rect(self):
        return QRectF(0, 0, self.w, self.h)

    def set_picture(self, path):
        """Show a picture file. Only a small copy is kept for painting, so big screenshots stay fast."""
        if getattr(self.canvas, "_loading", False):
            from studio_media_cache import picture
            if picture(self, path):
                return True
        img, full = _thumb_load(path, getattr(self.canvas, "store", ""))
        if img is None or img.isNull():
            return False
        self.path = path
        self.pix = QPixmap.fromImage(img)
        img = full or img
        self.after_picture(img)
        if not getattr(self.canvas, "_loading", False) and self.scene() is not None:
            polish.reveal(self)
        self.update()
        return True

    def after_picture(self, img):
        pass

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemSceneHasChanged and value is not None and not getattr(self.canvas, "_loading", True):
            polish.fade_in(self)                                    # a new card fades in
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionChange and self.canvas.snap and not self.canvas._loading \
                and QApplication.mouseButtons() & Qt.MouseButton.LeftButton:
            x,y = round(value.x()/GRID)*GRID, round(value.y()/GRID)*GRID
            if hasattr(self.canvas,"nav"):
                from canvas_navigation import align
                ax,ay=align(self.canvas,self,value)
                x = x if ax is None else ax
                y = y if ay is None else ay
            return QPointF(x,y)
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            for w in self.wires:
                w.refresh()
            self.canvas.touch()
            if not self.canvas._loading:
                self.canvas.boost()
        return super().itemChange(change, value)

    tag = ""

    def card_color(self):
        return pal()["card"]

    def paint(self, p, opt, widget=None):
        c = pal()
        R = look.card_radius()
        fast = getattr(self.canvas, "_fast", False)                   # while zooming or dragging: no smoothing, so every frame is quick
        p.setRenderHint(QPainter.RenderHint.Antialiasing, not fast)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, not fast)
        sel = self.isSelected()
        r = QRectF(0, 0, self.w, self.h)
        if not look.light():
            p.drawPixmap(-_SHADOW_M, -_SHADOW_M, _shadow_pm(self.w, self.h, R, sel))        # the soft shadow (and the gold halo) is drawn once and kept
        p.setPen(QPen(QColor(accent() if sel else c["edge"]), 2 if sel else 1))
        p.setBrush(QColor(self.card_color()))
        p.drawRoundedRect(r, R, R)
        if getattr(self, "busy", False) and not sel:                   # a running card breathes: its border pulses in the accent colour
            ph = 0.5 + 0.5 * math.sin(time.time() * 4.0)
            pc = QColor(TAGS[self.tag][1] if self.tag in TAGS else accent())
            pc.setAlpha(int(70 + 150 * ph))
            p.setPen(QPen(pc, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r, R, R)
        ir = self.img_rect()
        clip = QPainterPath()
        clip.addRoundedRect(r, R, R)
        p.save()
        p.setClipPath(clip)
        self.paint_body(p, ir, c)
        p.restore()
        # Keep the title on a solid surface at all zoom levels.
        p.setBrush(QColor(c["card"]))
        p.setPen(QPen(QColor(accent() if sel else c["edge"]),1.5 if sel else 1))
        p.drawRoundedRect(QRectF(0,-28,self.w,26),6,6)
        if sel:
            p.setBrush(Qt.NoBrush)
            p.setPen(QPen(QColor(accent()),2))
            p.drawRoundedRect(r,R,R)
        f = QFont(p.font())
        f.setPixelSize(12)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(c["sub"]))
        fm = p.fontMetrics()
        cw = 0
        compact = self.canvas.transform().m11() < .55
        if compact:
            f.setPixelSize(18)
            p.setFont(f)
            fm = p.fontMetrics()
        if self.cost_text and not compact:
            cost = fm.elidedText(self.cost_text, Qt.TextElideMode.ElideRight, max(90,int(self.w)-120))
            cw = fm.horizontalAdvance(cost) + 8
            p.setPen(QColor(accent()))
            p.drawText(QRectF(self.w - cw - 2, -24, cw, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, cost)
            p.setPen(QColor(c["sub"]))
        tt = self.time_text() if not compact and hasattr(self, "time_text") else ""
        if tt:                                                  # how long this result took (or the time so far while it runs)
            tw = fm.horizontalAdvance(tt) + 16
            tr = QRectF(self.w - cw - tw - 6, -24, tw, 18)
            p.setPen(QPen(QColor(look.theme_qss("#3a352b")), 1))
            p.setBrush(QColor("#1e1c18"))
            p.drawRoundedRect(tr, 9, 9)
            p.setPen(QColor(look.theme_qss("#cdb675")))
            p.drawText(tr, Qt.AlignmentFlag.AlignCenter, tt)
            p.setPen(QColor(c["sub"]))
            cw += tw + 6
        tgo = 0
        if self.tag in TAGS:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(TAGS[self.tag][1]))
            p.drawEllipse(QPointF(11, -15), 4.5, 4.5)
            tgo = 16
            p.setPen(QColor(c["sub"]))
        ico = None if compact else node_icon_name(self)
        if ico:                                                 # the card's own icon in front of its name
            pm_ = look.icon_pixmap(ico, accent(), 14, 3)
            p.drawPixmap(QRectF(4 + tgo, -22, 14, 14), pm_, QRectF(0, 0, pm_.width(), pm_.height()))
            tgo += 19
        p.drawText(QRectF(4 + tgo, -24, self.w - 8 - cw - tgo, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, fm.elidedText(self.title, Qt.TextElideMode.ElideRight, int(self.w - 8 - cw - tgo)))
        if self.has_out:
            draw_port(p, QPointF(self.w + 30, 26), self.out_type, c, True, 0)
        nav = getattr(self.canvas,"nav",None)
        for t, i in self.slot_list():
            if nav and nav.compact_ports and not (sel or self.isUnderMouse() or self.canvas._from or self.slot_used(t,i)):
                continue
            draw_port(p, self.port_point(t, i), t, c, self.port_enabled(t), 1 if self.slot_used(t, i) else 0, (i + 1) if t != "text" else None)

    def paint_body(self, p, ir, c):
        p.fillRect(ir, QColor(c["img"]))
        if self.pix is not None:
            s = self.pix.size().scaled(ir.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
            if self._rev < 1.0:
                p.setOpacity(max(0.0, self._rev))
            p.drawPixmap(QRectF(ir.x() + (ir.width() - s.width()) / 2, ir.y() + (ir.height() - s.height()) / 2, s.width(), s.height()).toRect(), self.pix)
            p.setOpacity(1.0)
        elif self.empty_text():
            polish.paint_empty(p, ir, c, self)
        else:
            self._sample_rect = None

    def empty_text(self):
        return ""

    def sample_text(self):
        """An example prompt for the empty card's button (cards with a prompt box only, and only while the box is empty)."""
        pr = getattr(self, "prompt", None)
        if pr is None or pr.toPlainText().strip() or self.pix is not None:
            return ""
        return polish.SAMPLES.get(self.kind, "")

    def use_sample(self):
        t = self.sample_text()
        if t:
            self.prompt.setPlainText(t)
            self.canvas.touch()
            self.update()

    def mousePressEvent(self, e):
        r = getattr(self, "_sample_rect", None)
        if e.button() == Qt.MouseButton.LeftButton and r is not None and self.pix is None and r.contains(e.pos()):
            self.use_sample()
            e.accept()
            return
        super().mousePressEvent(e)

    def _edit_on(self):
        cb = getattr(self, "edit_cb", None)
        return bool(cb is not None and cb.isChecked())

    def edit_further(self):
        """Opens the markup editor on this picture (on a video: its last frame). Point at the couch, say 'change the colour to #8a7f6a' ... and a Mark & Edit card is made next to this one, connected, with those marks ready to apply."""
        import time as _t
        sp = self.path
        if not sp or not os.path.exists(sp):
            return
        try:
            if sp.lower().endswith((".mp4", ".mov", ".webm", ".m4v")):
                from node_media import run_ffmpeg
                out = os.path.join(self.canvas.win.outputs_dir(), "frame_last_%s.png" % _t.strftime("%Y%m%d_%H%M%S"))
                os.makedirs(os.path.dirname(out), exist_ok=True)
                try:
                    run_ffmpeg(["-sseof", "-0.2", "-i", sp, "-frames:v", "1", "-update", "1", out], 180)
                except Exception:
                    run_ffmpeg(["-i", sp, "-frames:v", "1", "-update", "1", out], 180)
                if not os.path.exists(out):
                    return
                sp = out
            import node_mark
            d = node_mark.MarkDialog(self.canvas.window(), QImage(sp), [], canvas=self.canvas, img_path=sp)
            if not d.exec() or not d.marks:
                return
            m = self.canvas.add_tool("mark", self.pos() + QPointF(self.w + 140, 0))
            if sp != self.path:
                src = self.canvas.add_image(sp, self.pos() + QPointF(self.w + 40, self.h + 40))
                self.canvas.connect_nodes(src, m)
            else:
                self.canvas.connect_nodes(self, m)
            m.marks = list(d.marks)
            m.status.setText("%d mark%s ready. Press Apply edits." % (len(m.marks), "" if len(m.marks) == 1 else "s"))
            m.update()
            self.canvas.touch()
        except Exception as ex:
            try:
                self.canvas.win.toast("Could not open the editor: %s" % str(ex)[:100])
            except Exception:
                pass

    def mouseDoubleClickEvent(self, e):
        if getattr(self, "room_live", False):                       # the live Room shot: double click opens the Room viewer at this camera, move it and the card follows
            try:
                import node_angle as A
                d = A.open_room_viewer(self.canvas)
                st = getattr(self, "live_state", None)
                if d is not None and st and getattr(d, "mesh", None) is not None:
                    d.eye.put(tuple(st))
                    d.changed()
                e.accept()
                return
            except Exception:
                pass
        if self.path and self._edit_on():
            self.edit_further()
            e.accept()
            return
        if self.path:
            self.canvas.preview_node(self)
            return
        super().mouseDoubleClickEvent(e)

    def to_json(self):
        d = {"id": self.nid, "x": self.pos().x(), "y": self.pos().y(), "title": self.title, "path": self.path}
        if self.tag:
            d["tag"] = self.tag
        if getattr(self, "orig_path", ""):
            d["orig_path"] = self.orig_path
        if self._edit_on():
            d["ef"] = True
        return d


class ImageNode(Node):
    kind = "image"
    out_type = "image"
    mark_legend = ()

    def _mark_rect(self):
        return QRectF(self.w - 104, 8, 96, 26)            # SAM 3 markup

    def _pen_rect(self):
        return QRectF(self.w - 104 - 90, 8, 82, 26)       # normal drawing

    def _fx_rect(self):
        return QRectF(self.w - 104, 38, 96, 26)           # depth of field and Lens FX for this picture

    def _auto_rect(self):
        return QRectF(self.w - 104 - 90 - 112, 8, 104, 26)  # Room shot: name every object from the moved reference

    def paint_body(self, p, ir, c):
        super().paint_body(p, ir, c)
        if self.pix is not None and (self.isSelected() or getattr(self, "_hov", False)):          # two ways into the markup tools, side by side
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            f = QFont(p.font())
            f.setPixelSize(12)
            f.setBold(True)
            p.setFont(f)
            btns = [(self._pen_rect(), "\u270E  Draw", False), (self._mark_rect(), "\u2726  SAM 3", True), (self._fx_rect(), "\u25D0  DoF / FX", False)]
            if getattr(self, "room_shot", False):
                btns.insert(0, (self._auto_rect(), "\u25CE  Auto-mark", False))
            for r, label, gold in btns:
                p.setPen(QPen(QColor(255, 255, 255, 90), 1))
                p.setBrush(look.tc("#b39a55", 235) if gold else QColor(20, 18, 14, 215))
                p.drawRoundedRect(r, 13, 13)
                p.setPen(QColor("#1a1608") if gold else QColor(look.theme_qss("#e0cf94")))
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, label)
            p.restore()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton and self.pix is not None and (self.isSelected() or getattr(self, "_hov", False)):
            if self._mark_rect().contains(e.pos()):
                e.accept()
                QTimer.singleShot(0, lambda: self.canvas.draw_on(self))
                return
            if self._pen_rect().contains(e.pos()):
                e.accept()
                QTimer.singleShot(0, lambda: self.canvas.draw_pens(self))
                return
            if self._fx_rect().contains(e.pos()):
                e.accept()
                import node_photofx
                QTimer.singleShot(0, lambda: node_photofx.fx_from(self.canvas, self))
                return
            if getattr(self, "room_shot", False) and self._auto_rect().contains(e.pos()):
                e.accept()
                import node_roomangle
                QTimer.singleShot(0, lambda: node_roomangle.auto_mark(self.canvas, self))
                return
        super().mousePressEvent(e)


    def hoverEnterEvent(self, e):
        self._hov = True
        self.update()

    def hoverLeaveEvent(self, e):
        self._hov = False
        self.update()

    def after_picture(self, img):
        if not self.user_size:
            self.h = max(120, min(380, int(self.w * img.height() / max(1, img.width()))))
        self.setAcceptHoverEvents(True)
        self.prepareGeometryChange()

    def to_json(self):
        d = super().to_json()
        if self.mark_legend:
            d["mark_legend"] = list(self.mark_legend)
        if getattr(self, "pic_marks", None):
            d["pic_marks"] = list(self.pic_marks)
        if getattr(self, "room_shot", False):
            d["room_shot"] = True
        if getattr(self, "room_live", False):
            d["room_live"] = True
        if getattr(self, "room_proj", False):
            d["room_proj"] = True
        return d


def calm_hover(root):
    """Turns off the per-widget hover highlight inside a card's panel. On some Windows screens (scaled 125-175%) a hovered button inside the
    canvas was painted somewhere else and vanished from its place; without hover repaints it stays put. Tooltips still work."""
    for w in [root] + root.findChildren(QWidget):
        w.setAttribute(Qt.WidgetAttribute.WA_Hover, False)


def narrow_combo(cb):
    """A dropdown whose long entries (model and LoRA file names) never push the card's panel wider than the card: the text is cut
    with ... instead, and the open list still shows the whole name. A too-wide panel spills over the card and flickers when hovered."""
    cb.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    cb.setMinimumContentsLength(6)
    cb.setMinimumWidth(40)
    try:
        cb.view().setTextElideMode(Qt.TextElideMode.ElideNone)
        cb.view().setMinimumWidth(320)
    except Exception:
        pass


def fmt_took(s):
    s = int(round(s))
    if s < 60:
        return "%d s" % s
    if s < 3600:
        return "%d min %02d s" % (s // 60, s % 60)
    return "%d h %02d min" % (s // 3600, (s % 3600) // 60)


def local_size(ratio, tier, picture=None, grid=16):
    """Width and height for a ratio like 16:9 and a size 0.5K..4K (megapixels: 0.25, 1, 4, 16), on a grid of 16. Auto = the connected picture's shape (1:1 with no picture)."""
    mp = {"0.5K": 0.25, "1K": 1.0, "1.5K": 2.25, "2K": 4.0, "3K": 9.0, "4K": 16.0, "8K": 64.0}.get(tier, 1.0) * 1048576
    try:
        a, b = [float(x) for x in ratio.split(":")]
    except Exception:
        a, b = (float(picture[0]), float(picture[1])) if picture else (1.0, 1.0)
    h = (mp * b / a) ** 0.5
    w = h * a / b
    r = lambda v: max(grid, int(round(v / grid)) * grid)       # noqa: E731
    return r(w), r(h)


class _CtrlWheel(QObject):
    """Ctrl + mouse wheel over a text box changes its text size."""

    def __init__(self, box, fn):
        super().__init__(box)
        self.fn = fn
        box.installEventFilter(self)

    def eventFilter(self, o, e):
        if e.type() == QEvent.Type.Wheel and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.fn(e.angleDelta().y() > 0)
            return True
        return False


class PromptGrip(QLabel):
    """A thin handle under the prompt box: drag it down to make the box taller."""

    def __init__(self, g):
        super().__init__("\u22ef")
        self.g, self._y, self._h = g, None, 0
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedHeight(16)
        self.setCursor(Qt.CursorShape.SizeVerCursor)
        self.setToolTip("Drag to make the prompt box taller (or shorter). Double-click to reset.")
        self.setStyleSheet(look.theme_qss("color:#b39a55;font-size:12px;background:#1b1a17;border-radius:3px;"))

    def mousePressEvent(self, e):
        self._y, self._h = e.globalPosition().y(), self.g.prompt_h
        e.accept()

    def mouseMoveEvent(self, e):
        if self._y is not None:
            sc = self.g.canvas.transform().m11() or 1.0                      # the canvas may be zoomed
            self.g.set_prompt_h(self._h + (e.globalPosition().y() - self._y) / sc)
        e.accept()

    def mouseReleaseEvent(self, e):
        self._y = None
        e.accept()

    def mouseDoubleClickEvent(self, e):
        self.g.set_prompt_h(54)
        e.accept()


class GenNode(Node):
    """A node that makes a result (picture or text) and keeps every result in a history. Generator, Upscaler, Camera Angles, Assistant all build on it."""
    kind = "gen"
    in_types = ("image", "text")
    IMG_H = 240
    PANEL_H = 132

    def __init__(self, canvas, nid, title):
        super().__init__(canvas, nid, title)
        self.w = 420
        if self.kind == "gen" and canvas.width() >= 1200 and not canvas._loading:
            self.w, self.IMG_H = 480, 270
            self.user_size = True
        if self.kind in ("gen", "angle", "roomangle"):
            self.PANEL_H = 222 if self.kind == "gen" else 248                              # room for the size / shape / seed row, the prompt handle and the write-prompt tick
        if self.kind in ("gen", "video", "timeline"):
            import prompt_tools
            self.PANEL_H += prompt_tools.neg_height() if self.kind != "timeline" else 0              # room for the negative prompt box (the Director's cut card adds its own)
        self.MIN_W = 380
        self.MIN_H = self.PANEL_H + 120
        self.h = self.IMG_H + self.PANEL_H
        self.busy = False
        self.history, self.hi = [], -1
        gw = QWidget()
        gw.setObjectName("gw")
        gw.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        gw.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)     # lets the rounded bottom corners show (safe now the view repaints fully)
        self.gw = gw
        self.apply_theme()
        v = QVBoxLayout(gw)
        self.vbox = v
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(6)
        self.prompt = QPlainTextEdit()
        self.prompt_h = 54
        self.prompt.setFixedHeight(self.prompt_h)
        self.prompt.textChanged.connect(canvas.touch)
        import at_complete
        at_complete.attach(self, self.prompt)
        v.addWidget(self.prompt)
        self.pgrip = PromptGrip(self)
        self.prompt_pt = 0                                  # 0 = the normal text size
        grow = QHBoxLayout()
        grow.setContentsMargins(0, 0, 0, 0)
        grow.setSpacing(4)
        grow.addWidget(self.pgrip, 1)
        for txt, dlt, tip in (("A\u2212", -1, "Smaller prompt text (Ctrl + mouse wheel in the box does the same)"), ("A+", 1, "Bigger prompt text (Ctrl + mouse wheel in the box does the same)")):
            b = QPushButton(txt)
            b.setFixedSize(26, 16)
            b.setToolTip(tip)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(look.theme_qss("QPushButton{color:#b39a55;background:transparent;border:1px solid #4a4332;border-radius:3px;font-size:10px;padding:0;}QPushButton:hover{background:#2a261c;}"))
            b.clicked.connect(lambda _=False, d=dlt: self.set_prompt_pt(self.prompt.font().pointSizeF() + d))
            grow.addWidget(b)
        v.addLayout(grow)
        self.grow_row = grow
        if self.kind in ("gen","angle","roomangle"):
            import scene_lock_ui
            self.scene_btn = QPushButton()
            self.scene_btn.setFixedSize(80,20)
            self.scene_btn.clicked.connect(lambda: scene_lock_ui.open_editor(canvas,self))
            grow.insertWidget(1,self.scene_btn)
            scene_lock_ui.update_button(self)
        import prompt_tools
        if not self.prompt.isHidden():
            grow.insertWidget(1, prompt_tools.big_button(gw, self.prompt, "Prompt"))
        if self.kind in ("gen", "video", "timeline"):
            prompt_tools.make_negative(self)
            if self.kind != "timeline":
                v.addWidget(self.neg_box)
        self._wheel = _CtrlWheel(self.prompt, lambda up: self.set_prompt_pt(self.prompt.font().pointSizeF() + (1 if up else -1)))
        self.row = QHBoxLayout()
        self.model = QComboBox()
        self.model.currentIndexChanged.connect(lambda _=0: canvas.touch())
        self.row.addWidget(self.model, 1)
        self.build_panel()
        if self.prompt.isHidden():                           # a card without a prompt box has no use for its text-size strip either
            for i_ in range(grow.count()):
                w_ = grow.itemAt(i_).widget()
                if w_ is not None:
                    w_.hide()
        self.run_btn = QPushButton("Generate")
        self.run_btn.setObjectName("run")
        self.run_btn.setToolTip("Run this card (Ctrl+Enter). While it works the button says Stop (Esc).")
        self.run_btn.clicked.connect(lambda: canvas.run_or_stop(self))
        self.row.addWidget(self.run_btn)
        v.addLayout(self.row)
        if getattr(self, "row2", None) is not None:
            v.addLayout(self.row2)
        if self.kind in ("gen", "angle", "roomangle"):
            self.build_image_opts()
        self.status = polish.StatusLine("")
        self.status.stage_cb = lambda name, i, s=self: s._stage(name, i)
        self.status.setStyleSheet("color:#9aa0a8;font-size:11px;")
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(self.status)
        for cb in gw.findChildren(QComboBox):
            narrow_combo(cb)
        self.fit_panel()
        gw.resize(self.w, self.PANEL_H)
        self.proxy = ClipProxy(self)
        self.proxy.setWidget(gw)
        self.proxy.setPos(0, self.IMG_H)

    def min_h_(self):
        return self.PANEL_H + 120

    def set_prompt_pt(self, pt):
        """Text size of the prompt box (7 to 28 pt); saved with the card."""
        pt = max(7.0, min(28.0, float(pt)))
        f = self.prompt.font()
        f.setPointSizeF(pt)
        self.prompt.setFont(f)
        self.prompt_pt = pt
        self.canvas.touch()

    def set_prompt_h(self, h, keep_card=False):
        """Makes the prompt box taller or shorter; the card grows with it so the picture area stays the same."""
        h = max(54, min(600, int(h)))
        d = h - self.prompt_h
        if not d:
            return
        self.prompt_h = h
        self.prompt.setFixedHeight(h)
        self.PANEL_H += d
        self.MIN_H = self.PANEL_H + 120
        self.gw.layout().activate()
        if keep_card:
            self.on_resize()
        else:
            self.apply_size(self.w, self.h + d)
            self.on_resize()
        self.canvas.touch()

    def on_resize(self):
        self.h = max(self.h, self.min_h_())
        self.IMG_H = self.h - self.PANEL_H
        self.gw.resize(self.w, self.PANEL_H)
        self.proxy.setPos(0, self.IMG_H)

    def fit_panel(self):
        """Long model names must never push the controls out of the card: the drop-downs shrink to the card width."""
        for cb in self.gw.findChildren(QComboBox):
            cb.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            cb.setMinimumContentsLength(6)
        self.gw.setMinimumWidth(0)

    def build_image_opts(self):
        r = QHBoxLayout()
        self.ratio_cb = QComboBox()
        self.ratio_cb.setToolTip("Shape of the picture (Auto follows the first connected picture)")
        self.tier = QComboBox()
        self.tier.setToolTip("Size of the picture: 0.5K is about 0.25 megapixel, 1K about 1, 1.5K about 2, 2K about 4, 3K about 9, 4K about 16. Bigger costs more and takes longer.")
        self.transp = QCheckBox("Transparent")
        self.transp.setToolTip("See-through background (only models that can do it)")
        self.seed_ed = QLineEdit()
        self.seed_ed.setPlaceholderText("Seed: random")
        self.seed_ed.setToolTip("Same seed + same prompt = same picture. Empty = a new random one every time. After a run, the seed that was used is shown here as a hint.")
        self.seed_ed.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{0,10}")))
        self.seed_ed.setMaximumWidth(120)
        self.seed_ed.textChanged.connect(lambda _=None: self.canvas.touch())
        self._local = False
        for wdg in (self.ratio_cb, self.tier):
            wdg.currentIndexChanged.connect(lambda _=0: self.canvas.touch())
        self.transp.toggled.connect(lambda _=False: self.canvas.touch())
        r.addWidget(self.ratio_cb, 1)
        r.addWidget(self.tier, 1)
        r.addWidget(self.seed_ed)
        r.addWidget(self.transp)
        self.auto_cb = QCheckBox("Write prompt")
        self.auto_cb.setChecked(True)
        self.auto_cb.setToolTip("Rewrites your short description into the form the chosen local model understands best (needs the writing assistant: Models > Voice and assistant). "
                                "Your own text stays in the box.")
        self.auto_cb.toggled.connect(lambda _=False: self.canvas.touch())
        self.q_preset = QComboBox()
        self.q_preset.addItems(["Low", "Medium", "High", "Custom"])
        self.q_preset.setToolTip("Quality: Low is quick, High takes longer and is finer. Changing Steps or CFG yourself switches this to Custom.")
        self.q_steps = QSpinBox()
        self.q_steps.setRange(1, 150)
        self.q_steps.setPrefix("Steps ")
        self.q_steps.setToolTip("How many refinement steps. More is slower; past a point it stops helping.")
        self.q_cfg = QDoubleSpinBox()
        self.q_cfg.setRange(0.0, 20.0)
        self.q_cfg.setSingleStep(0.1)
        self.q_cfg.setDecimals(1)
        self.q_cfg.setPrefix("CFG ")
        self.q_cfg.setToolTip("Guidance: how strictly it follows the prompt. The fast FLUX 3 models want 1.0; the Base model about 3.5.")
        self.q_preset.setFixedWidth(92)
        self.q_steps.setFixedWidth(82)
        self.q_cfg.setFixedWidth(74)
        self._q, self._q_for, self._q_busy = None, None, False
        self.q_preset.activated.connect(self._q_pick)
        self.q_steps.valueChanged.connect(self._q_edit)
        self.q_cfg.valueChanged.connect(self._q_edit)
        self.refine_cb = QCheckBox("Detail 2x")
        self.refine_cb.setToolTip("Second pass: the picture is enlarged 2x and redrawn lightly to add fine detail and texture. About twice as slow, needs more video memory.")
        self.refine_cb.setVisible(False)
        self.refine_cb.toggled.connect(lambda _=False: self.canvas.touch())
        ar = QHBoxLayout()
        ar.addWidget(self.auto_cb)
        ar.addStretch(1)
        ar.addWidget(self.refine_cb)
        for wdg in (self.q_preset, self.q_steps, self.q_cfg):
            ar.addWidget(wdg)
            wdg.setVisible(False)
        self.vbox.addLayout(ar)
        self.opts_row = r
        self.vbox.addLayout(r)
        r2 = QHBoxLayout()                                   # Nano Banana 3 extras: editable layers (SVG) and exact brand colours
        self.layers_cb = QCheckBox("Layers (SVG)")
        self.layers_cb.setToolTip("Nano Banana 3: splits the picture into editable layers and saves a layered SVG next to it (needs a picture connected: it is what gets split).")
        self.hex_ed = QLineEdit()
        self.hex_ed.setPlaceholderText("Exact colours, e.g. #1F4E3D #E8DCC4")
        self.hex_ed.setToolTip("Nano Banana 3 matches hex colours exactly. They are added to the prompt.")
        self.search_cb = QCheckBox("Web search")
        self.search_cb.setToolTip("Nano Banana: the model looks things up on Google Search first (real buildings, products, places, facts) before it draws.")
        self.search_cb.toggled.connect(lambda _=False: self.canvas.touch())
        self.layers_cb.toggled.connect(lambda _=False: self.canvas.touch())
        self.hex_ed.textChanged.connect(lambda _=None: self.canvas.touch())
        self.pick_btn = QPushButton("Pick")
        self.pick_btn.setToolTip("Pick a colour; its hex code is added to the exact colours box.")
        self.pick_btn.clicked.connect(self._pick_colour)
        r2.addWidget(self.layers_cb)
        r2.addWidget(self.search_cb)
        r2.addWidget(self.hex_ed, 1)
        r2.addWidget(self.pick_btn)
        self.vbox.addLayout(r2)
        r3 = QHBoxLayout()
        self.style_cb = QComboBox()
        self.style_cb.setToolTip("A ready-made look added to the prompt. 'Save the prompt as a style...' keeps the text in the prompt box as your own style.")
        self.style_cb.currentIndexChanged.connect(self._style_changed)
        self.cont_cb = QCheckBox("Keep editing this picture")
        self.cont_cb.setToolTip("Nano Banana: the picture on show is sent along as the picture to edit, so each run changes only what you describe and keeps the rest. Write one instruction per line to run them as steps, each on the result of the one before.")
        self.cont_cb.toggled.connect(lambda _=False: self.canvas.touch())
        r3.addWidget(self.style_cb, 1)
        r3.addWidget(self.cont_cb)
        self.vbox.addLayout(r3)
        r4 = QHBoxLayout()                                   # Nano Banana 3: named fonts, cut-outs, upscale to 4K/8K
        self.font_ed = QLineEdit()
        self.font_ed.setPlaceholderText("Font, e.g. Bebas Neue")
        self.font_ed.setToolTip("Nano Banana 3 restyles text when you name a font. The name is added to the prompt.")
        self.font_ed.textChanged.connect(lambda _=None: self.canvas.touch())
        self.cut_cb = QCheckBox("Cut out")
        self.cut_cb.setToolTip("Nano Banana 3: pulls the main subject of the connected picture out as a cut-out on a see-through background (or the part you name in the prompt).")
        self.up_cb = QCheckBox("Upscale")
        self.up_cb.setToolTip("Nano Banana 3: enlarges the connected picture to the chosen size (4K or 8K) with its upscale task, keeping the content as it is.")
        for c_ in (self.cut_cb, self.up_cb):
            c_.toggled.connect(lambda _=False: self.canvas.touch())
        r4.addWidget(self.font_ed, 1)
        r4.addWidget(self.cut_cb)
        r4.addWidget(self.up_cb)
        self.vbox.addLayout(r4)
        self._fill_styles("")
        self._nb_vis = False
        for w_ in (self.layers_cb, self.search_cb, self.hex_ed, self.pick_btn, self.style_cb, self.cont_cb, self.font_ed, self.cut_cb, self.up_cb):
            w_.setVisible(False)
        self.model.currentIndexChanged.connect(lambda _=0: self.sync_image_opts())
        self.sync_image_opts()

    def _q_set(self, steps, cfg):
        self._q_busy = True
        self.q_steps.setValue(int(steps))
        self.q_cfg.setValue(float(cfg))
        names = [n for n, v in (self._q[1] if self._q else {}).items() if int(v[0]) == int(steps) and abs(float(v[1]) - float(cfg)) < 0.05]
        self.q_preset.setCurrentText(names[0] if names else "Custom")
        self._q_busy = False

    def _q_pick(self, _i=0):
        t = self.q_preset.currentText()
        if self._q and t in self._q[1]:
            self._q_set(*self._q[1][t])
            self.canvas.touch()

    def _q_edit(self, _v=0):
        if not self._q_busy and self._q:
            self._q_set(self.q_steps.value(), self.q_cfg.value())
            self.canvas.touch()

    def _sync_quality(self, w, rid, keep):
        """Steps, CFG and the Low/Medium/High presets appear when the chosen local workflow has them (the FLUX 3 Image Klein from-picture models do)."""
        import comfy_client
        q = comfy_client.quality_of(w.get("wf")) if (w and not rid) else None
        self._q = q
        for wdg in (self.q_preset, self.q_steps, self.q_cfg):
            wdg.setVisible(bool(q))
        self.refine_cb.setVisible(bool(q) and comfy_client.refine_workflow(w.get("wf")) is not None)
        if not q:
            self._q_for = None
            return
        name = w.get("name")
        pr = q[1] or {}
        self.q_preset.clear()
        self.q_preset.addItems(list(pr) + ["Custom"])
        if keep.get("steps") is not None:
            self._q_set(keep["steps"], keep.get("cfg", q[0]["cfg"]))
        elif self._q_for == name:
            self._q_set(self.q_steps.value(), self.q_cfg.value())           # the same model after a list refresh: keep what you set
        else:
            self._q_set(*(pr.get("Medium") or (q[0]["steps"], q[0]["cfg"])))
        self._q_for = name

    LOCAL_RATIOS = ["Auto", "1:1", "4:3", "3:4", "3:2", "2:3", "16:9", "9:16", "21:9"]
    LOCAL_TIERS = ["0.5K", "1K", "1.5K", "2K", "3K", "4K"]

    def sync_image_opts(self, keep=None):
        """Offer the sizes and shapes the chosen cloud model really supports. A local model gets the standard ratios, 0.5K to 4K, and a seed."""
        if not hasattr(self, "ratio_cb"):
            return
        w = self.canvas.win.workflow_by_name(self.model.currentText()) if self.model.count() else None
        rid = (w or {}).get("router")
        keep = keep or dict(ratio=self.ratio_cb.currentText(), tier=self.tier.currentText(), transparent=self.transp.isChecked())
        caps = cloud_models.image_caps(rid) if rid else None
        self._local = bool(w) and not rid and ("{{width}}" in json.dumps(w.get("wf") or {}) or "{{seed}}" in json.dumps(w.get("wf") or {}))
        if self._local and not caps:
            caps = dict(ratios=self.LOCAL_RATIOS if "{{width}}" in json.dumps(w.get("wf") or {}) else ["Auto"], tiers=self.LOCAL_TIERS, transparent=False)
        for wdg in (self.ratio_cb, self.tier, self.transp):
            wdg.setVisible(bool(caps))
        self.seed_ed.setVisible(self._local)
        self.auto_cb.setVisible(bool(w) and not rid and "{{prompt}}" in json.dumps(w.get("wf") or {}))
        self._sync_quality(w, rid, keep if keep and "steps" in keep else {})
        if not caps:
            return
        if self._local and "{{width}}" not in json.dumps(w.get("wf") or {}):
            self.ratio_cb.setVisible(False)                  # this workflow takes its size from the connected picture
            self.tier.setVisible(False)
        self.ratio_cb.blockSignals(True)
        self.tier.blockSignals(True)
        self.ratio_cb.clear()
        self.ratio_cb.addItems(caps["ratios"])
        self.tier.clear()
        self.tier.addItems(caps["tiers"])
        i = self.ratio_cb.findText(keep.get("ratio") or "Auto")
        self.ratio_cb.setCurrentIndex(max(0, i))
        j = self.tier.findText(keep.get("tier") or "")
        pref = "1K" if (self._local or self.kind in ("angle", "roomangle")) else "2K"          # Match Angle starts at 1K: on some models 2K costs double
        self.tier.setCurrentIndex(j if j >= 0 else max(0, self.tier.findText(pref) if pref in caps["tiers"] else 0))
        self.ratio_cb.blockSignals(False)
        self.tier.blockSignals(False)
        self.transp.setVisible(caps["transparent"])
        self.transp.setChecked(bool(keep.get("transparent")) and caps["transparent"])
        self._nb_show(bool(caps.get("layers")))
        self.layers_cb.setChecked(bool(keep.get("layers")) and bool(caps.get("layers")))
        self.search_cb.setChecked(bool(keep.get("search")) and bool(caps.get("layers")))
        self.cut_cb.setChecked(bool(keep.get("cut")) and bool(caps.get("layers")))
        self.up_cb.setChecked(bool(keep.get("up")) and bool(caps.get("layers")))
        if keep.get("font") is not None:
            self.font_ed.setText(keep.get("font") or "")
        if keep.get("colours") is not None:
            self.hex_ed.setText(keep.get("colours") or "")
        if keep.get("style_name"):
            self._fill_styles(keep.get("style_name"))
        self.cont_cb.setChecked(bool(keep.get("cont")) and bool(caps.get("layers")))
        if self._local:
            self.tier.setToolTip("Size of the picture: 0.5K about 0.25 megapixel, 1K about 1, 2K about 4, 4K about 16. Bigger needs much more graphics memory and time.")
            if "seed" in keep:
                self.seed_ed.setText(str(keep.get("seed") or ""))

    def _pick_colour(self):
        from PySide6.QtWidgets import QColorDialog
        c = QColorDialog.getColor(parent=self.canvas.window() if hasattr(self.canvas, "window") else None)
        if c.isValid():
            self.hex_ed.setText((self.hex_ed.text().strip() + " " + c.name().upper()).strip())

    def _nb_show(self, on):
        """The Nano Banana 3 row (layers, exact colours) takes room only for models that have those features."""
        on = bool(on)
        for w_ in (self.layers_cb, self.search_cb, self.hex_ed, self.pick_btn, self.style_cb, self.cont_cb, self.font_ed, self.cut_cb, self.up_cb):
            w_.setVisible(on)
        if on == getattr(self, "_nb_vis", False):
            return
        self._nb_vis = on
        d = 102 if on else -102
        self.PANEL_H += d
        self.MIN_H = self.PANEL_H + 120
        self.gw.layout().activate()
        self.apply_size(self.w, self.h + d, user=False)
        self.on_resize()

    def _style_text(self):
        if not self.style_cb.isVisible() or self.style_cb.currentIndex() <= 0:
            return ""
        import style_packs
        import mot_studio_render as M
        return style_packs.text(self.style_cb.currentText(), M.SETTINGS)

    def _fill_styles(self, keep):
        import style_packs
        import mot_studio_render as M
        self.style_cb.blockSignals(True)
        self.style_cb.clear()
        self.style_cb.addItem("Style: none")
        self.style_cb.addItems(style_packs.names(M.SETTINGS))
        self.style_cb.addItem(style_packs.SAVE)
        i = self.style_cb.findText(keep) if keep else 0
        self.style_cb.setCurrentIndex(max(0, i))
        self.style_cb.blockSignals(False)

    def _style_changed(self, _i=0):
        import style_packs
        import mot_studio_render as M
        if self.style_cb.currentText() == style_packs.SAVE:
            from PySide6.QtWidgets import QInputDialog
            txt = self.prompt.toPlainText().strip()
            nm, ok = QInputDialog.getText(self.canvas.window(), "Save style", "Name for this style:") if txt else ("", False)
            if ok and nm.strip():
                M.SETTINGS.setdefault("style_packs", {})[nm.strip()] = txt
                M.save_settings()
                self._fill_styles(nm.strip())
            else:
                self._fill_styles("")
        self.canvas.touch()

    def image_opts(self):
        if getattr(self, "_local", False):
            return None                                      # the cloud options; a local model uses local_opts()
        if not hasattr(self, "ratio_cb") or not self.ratio_cb.isVisible() and not self.tier.isVisible():
            return None
        return dict(ratio=self.ratio_cb.currentText(), tier=self.tier.currentText(), transparent=self.transp.isChecked() and self.transp.isVisible(),
                    layers=self.layers_cb.isChecked() and self.layers_cb.isVisible(), search=self.search_cb.isChecked() and self.search_cb.isVisible(), cut=self.cut_cb.isChecked() and self.cut_cb.isVisible(), up=self.up_cb.isChecked() and self.up_cb.isVisible(), font=(self.font_ed.text().strip() if self.font_ed.isVisible() else ""), colours=(self.hex_ed.text().strip() if self.hex_ed.isVisible() else ""),
                    style=self._style_text(), cont=self.cont_cb.isChecked() and self.cont_cb.isVisible(), style_name=(self.style_cb.currentText() if self.style_cb.isVisible() else ""))

    def local_opts(self):
        """Shape, size and seed for a local model: {ratio, tier, seed (int or None)} or None."""
        if not getattr(self, "_local", False):
            return None
        t = self.seed_ed.text().strip()
        d = dict(ratio=self.ratio_cb.currentText() if self.ratio_cb.isVisible() else "Auto", tier=self.tier.currentText() if self.tier.isVisible() else "",
                 seed=int(t) if t.isdigit() else None)
        if self._q:
            d.update(steps=self.q_steps.value(), cfg=round(self.q_cfg.value(), 1))
        if not self.refine_cb.isHidden() and self.refine_cb.isChecked():
            d["refine"] = True
        return d

    # --- the parts a subclass changes
    def build_panel(self):
        self.prompt.setPlaceholderText("Describe the change. Use @picture-name for a connected picture.")
        self.at_btn = QPushButton("@")
        self.at_btn.setFixedWidth(34)
        self.at_btn.clicked.connect(self._at_menu)
        self.row.addWidget(self.at_btn)
        self.count = QSpinBox()
        self.count.setRange(1, 10)
        self.count.setPrefix("x")
        self.count.setToolTip("Number of generations per run (all go to the history)")
        self.count.setFixedWidth(58)
        self.count.valueChanged.connect(lambda _=0: self.canvas.touch())
        self.row.addWidget(self.count)
        if self.kind == "gen":
            import node_mark
            node_mark.add_preset_button(self)

    def extra_json(self):
        d = dict(prompt=self.prompt.toPlainText(), model=self.model.currentText(), n=self.count.value())
        if self.image_opts():
            d["iopts"] = self.image_opts()
        if self.local_opts():
            d["lopts"] = self.local_opts()
        d["prompt_h"] = self.prompt_h
        if getattr(self, "neg", None) is not None and self.neg.toPlainText():
            d["neg"] = self.neg.toPlainText()
        if self.prompt_pt:
            d["prompt_pt"] = self.prompt_pt
        if hasattr(self, "auto_cb"):
            d["autowrite"] = self.auto_cb.isChecked()
        if getattr(self, "pm_back", None):
            d["pm_back"] = self.pm_back
        return d

    def load_extra(self, d):
        self.pm_back = d.get("pm_back") or None
        self.prompt.setPlainText(d.get("prompt", ""))
        if getattr(self, "neg", None) is not None:
            self.neg.setPlainText(d.get("neg", ""))
        self.fill_models(self.canvas.win.model_names(), d.get("model", ""))
        if d.get("iopts"):
            self.sync_image_opts(d["iopts"])
        elif d.get("lopts"):
            self.sync_image_opts(d["lopts"])
        self.count.setValue(int(d.get("n", 1) or 1))
        if d.get("prompt_h"):
            self.set_prompt_h(d["prompt_h"], keep_card=True)         # the saved card height already includes it
        if d.get("prompt_pt"):
            self.set_prompt_pt(d["prompt_pt"])
        if hasattr(self, "auto_cb") and "autowrite" in d:
            self.auto_cb.setChecked(bool(d["autowrite"]))
        if hasattr(self, "refine_cb"):
            self.refine_cb.setChecked(bool((d.get("lopts") or {}).get("refine")))

    def img_rect(self):
        return QRectF(0, 0, self.w, self.h if getattr(self,"_minimal",False) else self.IMG_H)

    def empty_text(self):
        return "Connect pictures in, write a prompt,\nthen press Generate"

    def add_result(self, value):
        pb = getattr(self, "pm_back", None)
        if pb and isinstance(value, str) and value.lower().endswith((".png", ".jpg", ".jpeg", ".webp")) and not value.endswith("_keep.png"):
            try:
                import photo_match
                kept = photo_match.paste_back(value, pb)
            except Exception as ex:
                kept = None
                try:
                    print("--- PHOTO MATCH paste-back failed: %s" % ex, flush=True)
                except Exception:
                    pass
            if kept:
                self.history.append(value)                       # the AI's own picture stays in the history; the one with your photo kept round the house is shown
                value = kept
        self.history.append(value)
        t0 = getattr(self, "_t_start", None)
        if t0:
            self.took = getattr(self, "took", {})
            self.took[str(value)[:400]] = round(time.time() - t0, 1)
        self.show_history(len(self.history) - 1)

    def time_text(self):
        """The title chip: the time so far while it works, else how long the result on show took."""
        if self.busy and getattr(self, "_t_start", None):
            return "\u23f1 " + fmt_took(time.time() - self._t_start) + " so far"
        if self.history and 0 <= self.hi < len(self.history):
            t = (getattr(self, "took", {}) or {}).get(str(self.history[self.hi])[:400])
            if t:
                return "\u23f1 took " + fmt_took(t)
        return ""

    def show_history(self, i):
        if self.history:
            self.hi = max(0, min(len(self.history) - 1, i))
            self.show_value(self.history[self.hi])

    def show_value(self, v):
        self.set_picture(v)

    def _review_buttons(self):
        if self.kind!="gen" or self.busy or not self.path or not (self.isSelected() or self.isUnderMouse()) or self.canvas.transform().m11()<.55:
            return []
        buttons = []
        y = self.img_rect().height()-34
        if any(w.dst is self and w.src.out_type=="image" and w.src.path for w in self.wires):
            buttons.append(("Compare",QRectF(10,y,88,26)))
        if self.history:
            buttons.append(("Versions",QRectF(self.w-98,y,88,26)))
        return buttons

    def _arrow_rects(self):
        y = self.img_rect().height() - 34
        return QRectF(self.w / 2 - 62, y, 34, 26), QRectF(self.w / 2 + 28, y, 34, 26)

    def paint(self, p, opt, widget=None):
        super().paint(p, opt, widget)
        for label,rect in self._review_buttons():
            p.save()
            p.setBrush(QColor(16,17,19,220))
            p.setPen(QPen(QColor("#716344"),1))
            p.drawRoundedRect(rect,6,6)
            p.setPen(QColor("#f3dfba"))
            p.drawText(rect,Qt.AlignCenter,label)
            p.restore()
        if len(self.history) > 1 and not getattr(self, "NO_ARROWS", False):                                # browse earlier results, like Magnific's arrows
            a, b = self._arrow_rects()
            c = pal()
            p.setPen(QPen(QColor(c["edge"]), 1))
            p.setBrush(QColor(0, 0, 0, 150))
            p.drawRoundedRect(QRectF(a.left(), a.top(), b.right() - a.left(), a.height()), 13, 13)
            p.setPen(QColor("#eceef0"))
            f = QFont(p.font())
            f.setPixelSize(12)
            f.setBold(True)
            p.setFont(f)
            p.drawText(a, Qt.AlignmentFlag.AlignCenter, "\u2039")
            p.drawText(b, Qt.AlignmentFlag.AlignCenter, "\u203a")
            p.drawText(QRectF(a.right(), a.top(), b.left() - a.right(), a.height()), Qt.AlignmentFlag.AlignCenter, "%d/%d" % (self.hi + 1, len(self.history)))

    def mousePressEvent(self, e):
        if e.button()==Qt.LeftButton:
            for label,rect in self._review_buttons():
                if rect.contains(e.pos()):
                    self.canvas.scene().clearSelection()
                    self.setSelected(True)
                    e.accept()
                    QTimer.singleShot(0,self.canvas,self.canvas._quick[label].trigger)
                    return
        if e.button() == Qt.MouseButton.LeftButton and len(self.history) > 1 and not getattr(self, "NO_ARROWS", False):
            a, b = self._arrow_rects()
            if a.contains(e.pos()):
                self.show_history(self.hi - 1)
                self.canvas.touch()
                return
            if b.contains(e.pos()):
                self.show_history(self.hi + 1)
                self.canvas.touch()
                return
        super().mousePressEvent(e)

    def apply_theme(self):
        """The panel under the picture is opaque and follows the dark / light look (a see-through proxy widget leaves ghost trails)."""
        if look.light():
            c = dict(bg="#ffffff", tx="#151412", ed="#f1f2f4", bd="#c9ccd2", bt="#e6e8eb")
        else:
            c = dict(bg="#151412", tx="#eceef0", ed="#0a0a09", bd="#2a2721", bt="#1e1c18")
        self.gw.setStyleSheet(look.theme_qss("QWidget#gw{background:%(bg)s;border-bottom-left-radius:12px;border-bottom-right-radius:12px;} QWidget{color:%(tx)s;}"
                              "QLabel{background:transparent;} QPlainTextEdit{background:%(ed)s;border:1px solid %(bd)s;border-radius:8px;padding:4px;}"
                              "QListWidget{background:%(ed)s;border:1px solid %(bd)s;border-radius:8px;} QListWidget::item:selected{background:#2a2518;color:#eceef0;}"
                              "QComboBox,QSpinBox,QDoubleSpinBox{background:%(bt)s;border:1px solid %(bd)s;border-radius:8px;padding:3px 8px;}"
                              "QPushButton{background:%(bt)s;border:1px solid %(bd)s;border-radius:8px;padding:4px 10px;}"
                              "QPushButton#run{background:#b39a55;border-color:#b39a55;font-weight:700;color:#1a1608;}"
                              # mouse-over: a gold edge and a warm glow-coloured fill (style sheet only: a glow effect cannot be drawn on the canvas)
                              "QPushButton:hover{background:#2e2818;border:1px solid #e0cf94;color:#f3ecd5;}"
                              "QPushButton:pressed{background:#3a3320;border:1px solid #b39a55;padding-top:5px;padding-bottom:3px;}"
                              "QPushButton#run:hover{background:#e0cf94;border:1px solid #f3ecd5;color:#1a1608;}"
                              "QPushButton#run:pressed{background:#8f7a3e;border-color:#8f7a3e;}"
                              "QComboBox:hover,QSpinBox:hover,QDoubleSpinBox:hover{border:1px solid #cdb675;background:#26221a;}"
                              "QPlainTextEdit:hover{border:1px solid #6f6140;}"
                              "QPlainTextEdit:focus{border:1px solid #b39a55;}" % c))
        import card_fx
        card_fx.refresh(self.gw)
        QTimer.singleShot(0, lambda: card_fx.install(self.gw))     # the buttons are made after the first apply_theme

    def fill_models(self, names, keep=""):
        cur = keep or self.model.currentText()
        self.model.blockSignals(True)
        self.model.clear()
        self.model.addItems(names)
        brands.mark_combo(self.model)
        i = self.model.findText(cur)
        self.model.setCurrentIndex(i if i >= 0 else 0)
        self.model.blockSignals(False)
        self.sync_image_opts()

    def _at_menu(self):
        m = QMenu(self.at_btn)
        import at_complete
        for label, _col, nm, _n in at_complete.sources(self):
            m.addAction("%s   @%s" % (label, nm), lambda t=nm: self.prompt.insertPlainText("@" + t + " "))
        if not m.actions():
            m.addAction("Connect a picture, video or sound first").setEnabled(False)
        m.exec(self.at_btn.mapToGlobal(self.at_btn.rect().bottomLeft()))

    def _stage(self, name, i):
        try:
            self.canvas.win.set_job("%s: %s" % (self.title, name), self)
        except Exception:
            pass

    def set_busy(self, b, text=""):
        if b and not self.busy:
            self._t_start = time.time()
            if getattr(self, "_clock", None) is None:
                self._clock = QTimer()
                self._clock.timeout.connect(self.update)
            self._clock.start(1000)
        elif not b and getattr(self, "_clock", None) is not None:
            self._clock.stop()
            QTimer.singleShot(0, lambda: setattr(self, "_t_start", None) if not self.busy else None)
        was = self.busy
        self.busy = b
        try:
            any_busy = [x for x in self.canvas.nodes if getattr(x, "busy", False) and x is not self]
            self.canvas.win.set_job((("%s: " % self.title) + (text or "working...")) if b else (("%s: working..." % any_busy[0].title) if any_busy else ""), self if b else (any_busy[0] if any_busy else None))
        except Exception:
            pass
        self.run_btn.setText("Stop" if b else self.run_label())
        self.run_btn.setToolTip("Stop (Esc)" if b else "Run this card (Ctrl+Enter)")
        self.status.set_active(b)
        self.status.setText(text if len(text) < 170 else text[:167] + "...")
        self.status.setToolTip(text)
        if was and not b and text and not text.startswith(("Stopped", "Error")) and not getattr(self.canvas, "_stopped", False):
            polish.notify_done(self.canvas.window(), "MOT Studio Render", "%s is ready." % self.title, time.time() - (getattr(self, "_t_start", None) or time.time()))

    def run_label(self):
        return "Generate"

    def fit_rows(self):
        """Makes the panel (and the card with it, so the picture keeps its size) as tall as its rows need."""
        try:
            self.gw.layout().activate()
            need = self.gw.layout().minimumSize().height() + 4
        except Exception:
            return
        if need > self.PANEL_H:
            grow = need - self.PANEL_H
            self.PANEL_H = need
            self.MIN_H = self.PANEL_H + 120
            self.prepareGeometryChange()
            self.h += grow
            self.on_resize()

    def reset_card(self):
        """Puts the prompt and every option of this card back to the start values (the results stay). Ctrl+Z brings the old settings back."""
        from PySide6.QtWidgets import QMessageBox
        if self.busy:
            return
        if QMessageBox.question(self.canvas.window(), "Reset this card", "Put the prompt and all options of %s back to the start settings?\nYour results stay. Ctrl+Z undoes it." % self.title) != QMessageBox.StandardButton.Yes:
            return
        try:
            self.prompt.setPlainText("")
            self.load_extra({})
            self.canvas.directions.pop(str(self.nid),None)
            self.status.setText("Card reset.")
        except Exception as ex:
            self.status.setText("Could not reset every option (%s)." % ex)
        self.canvas.touch()
        self.update()

    def post_process(self, imgs):
        return imgs

    def inputs_changed(self):
        pass

    def to_json(self):
        d = super().to_json()
        if getattr(self,"scene_lock",None):
            d["scene_lock"] = self.scene_lock
        d.update(self.extra_json(), history=self.history, hi=self.hi, took=getattr(self, "took", {}))
        return d


class UpscaleNode(GenNode):
    kind = "upscale"
    in_types = ("image",)
    single_input = True
    PANEL_H = 96

    def build_panel(self):
        self.prompt.hide()
        self.model.hide()
        self.scale = QComboBox()
        self.scale.addItems(["2x", "4x", "8x"])
        self.flavor = QComboBox()
        for lab, key in (("Photo", "photo"), ("Photo, remove noise", "photo_denoiser"), ("Illustration", "sublime")):
            self.flavor.addItem(lab, key)
        self.row.insertWidget(0, self.scale)
        self.row.insertWidget(1, self.flavor, 1)
        self.scale.currentIndexChanged.connect(lambda _=0: self.canvas.touch())
        self.flavor.currentIndexChanged.connect(lambda _=0: self.canvas.touch())

    def empty_text(self):
        return "Connect a picture, choose the size,\nthen press Upscale"

    def run_label(self):
        return "Upscale"

    def extra_json(self):
        return dict(scale=self.scale.currentIndex(), flavor=self.flavor.currentIndex())

    def load_extra(self, d):
        self.scale.setCurrentIndex(int(d.get("scale", 0)))
        self.flavor.setCurrentIndex(int(d.get("flavor", 0)))

    def fill_models(self, names, keep=""):
        pass


class CameraNode(GenNode):
    kind = "camera"
    in_types = ("image",)
    single_input = True
    ANGLES = (("Front view", "straight-on front view"), ("Back view", "view from behind"), ("Left side view", "view from the left side"),
              ("Right side view", "view from the right side"), ("Top view (from above)", "high top-down view looking straight down"),
              ("Three-quarter view", "three-quarter corner view"), ("Low angle", "low camera angle looking up"),
              ("Eye level", "eye-level view"), ("Wide shot", "wider shot showing more of the surroundings"), ("Close-up", "close-up detail view"))

    def build_panel(self):
        self.prompt.setPlaceholderText("Optional: anything to add (for example: keep the evening light).")
        self.angle = QComboBox()
        for lab, _txt in self.ANGLES:
            self.angle.addItem(lab)
        self.angle.currentIndexChanged.connect(lambda _=0: self.canvas.touch())
        self.row.insertWidget(0, self.angle)

    def empty_text(self):
        return "Connect a picture, choose the camera view,\nthen press Show view"

    def run_label(self):
        return "Show view"

    def angle_prompt(self):
        txt = self.ANGLES[self.angle.currentIndex()][1]
        base = ("Show the same scene from a different camera position: %s. Keep the same building, materials, colours, lighting and surroundings, "
                "and keep every proportion and detail of the design unchanged." % txt)
        extra = self.prompt.toPlainText().strip()
        return base + (" " + extra if extra else "")

    def extra_json(self):
        return dict(prompt=self.prompt.toPlainText(), model=self.model.currentText(), angle=self.angle.currentIndex())

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        self.fill_models(self.canvas.win.model_names(), d.get("model", ""))
        self.angle.setCurrentIndex(int(d.get("angle", 0)))


ASSIST_DEFAULT = ("You write prompts for AI image generators for an architecture and interior design studio in South Africa. Write ONE finished English prompt of 80 to 140 words that can be pasted "
                  "straight into the generator: the subject and layout, materials and colours, planting and surroundings, light and time of day, camera view, mood. Photorealistic unless asked otherwise. "
                  "Keep the building's shape, roof lines, openings and camera angle exactly as in any picture you are given. Hand-drawn marks on a picture (red or green scribbles, arrows, notes) are "
                  "instructions for what to add and where, not part of the design: describe what they stand for. Output only the prompt: no introduction, no title, no markdown, no list of tools.")


ASSIST_STYLES = (("Style: Standard", ""),
                 ("Photoreal exterior, daylight", "Style: photorealistic exterior at midday in clear light, true-to-life materials, soft natural shadows, a little weathering."),
                 ("Twilight / evening", "Style: exterior at dusk, deep blue sky, warm light glowing from every window and outdoor light, long soft reflections on glass and paving."),
                 ("Interior, natural light", "Style: photorealistic interior lit by daylight through the openings, lived-in styling, believable textures and soft depth of field."),
                 ("Aerial / drone view", "Style: elevated drone view looking down at an angle, showing the whole building in its surroundings, crisp midday light."),
                 ("Overcast / winter", "Style: overcast soft light, muted colours, wet surfaces and cool tones, no hard shadows."))


def assistant_texts(own, text, has_pics, notes="", style="", count=1):
    """(system, user) for the Assistant card. What you typed is the instruction when something is connected; typed alone it is the request; empty gets the standard prompt-writer."""
    user = text
    if notes:
        user = (user + "\n" if user else "") + "Notes drawn on the picture (what and where): " + notes
    if own and (user or has_pics):
        system, user = own, user or "Do it for the connected picture."
    elif own:
        system, user = ASSIST_DEFAULT, own
    else:
        system, user = ASSIST_DEFAULT, user or "Write the prompt for the connected picture."
    if style:
        system += "\n" + style
    if count > 1:
        system += ("\nWrite exactly %d different versions of the prompt, each on ONE single line, one per line, nothing between them. Vary the light, time of day, mood or camera view, never the building itself." % count)
    return system, user


class AssistantNode(GenNode):
    kind = "assistant"
    out_type = "text"
    in_types = ("image", "text")

    def build_panel(self):
        import cloud_llm
        self.prompt.setPlaceholderText("What should it do? Leave empty to write a finished render prompt from the connected picture or text.")
        self.model.hide()
        self.brain = QComboBox()
        for mid, lab in cloud_llm.MODEL_LABELS.items():
            self.brain.addItem(lab, mid)
        self.brain.setToolTip("Which model answers. All run through your Comfy key and cost Comfy credits (the estimate shows above the card).")
        self.think = QComboBox()
        for lab, val in cloud_llm.EFFORTS[:3]:
            self.think.addItem("Thinking: " + lab.split(" (")[0], val)
        self.think.setToolTip("How hard it thinks before answering: Low is quick and cheapest, High thinks longer and costs more.")
        self.style_cb = QComboBox()
        for lab, val in ASSIST_STYLES:
            self.style_cb.addItem(lab, val)
        self.style_cb.setToolTip("A look for the prompt: light, time of day and camera. Standard leaves it to the picture and your words.")
        self.count_cb = QComboBox()
        for k in (1, 2, 3, 4):
            self.count_cb.addItem("1 prompt" if k == 1 else "%d variations" % k, k)
        self.count_cb.setToolTip("More than one: one prompt per line, so a List or generator after it makes one picture each.")
        for w_ in (self.brain, self.think, self.style_cb, self.count_cb):
            w_.currentIndexChanged.connect(lambda _=0: self.canvas.touch())
        self.row.insertWidget(0, self.brain, 1)
        self.row.insertWidget(1, self.think)
        self.row2 = QHBoxLayout()
        self.row2.addWidget(self.style_cb, 1)
        self.row2.addWidget(self.count_cb)

    def empty_text(self):
        return "Connect text or pictures, say what you want,\nthen press Ask"

    def run_label(self):
        return "Ask"

    def show_value(self, v):
        self.pix = None
        self.path = ""
        self.update()

    def paint_body(self, p, ir, c):
        p.fillRect(ir, QColor(c["img"]))
        if self.history and self.hi >= 0:
            p.setPen(QColor(c["sub"]))
            r = ir.adjusted(14, 12, -14, -44)
            p.drawText(r, int(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft) | int(Qt.TextFlag.TextWordWrap), self.history[self.hi])
        else:
            p.setPen(QColor(c["sub"]))
            p.drawText(ir, Qt.AlignmentFlag.AlignCenter, self.empty_text())

    def text(self):
        return self.history[self.hi] if self.history and self.hi >= 0 else ""

    def mouseDoubleClickEvent(self, e):
        if self.text():
            QApplication.clipboard().setText(self.text())
            self.status.setText("Text copied.")
            return
        super().mouseDoubleClickEvent(e)

    def extra_json(self):
        return dict(prompt=self.prompt.toPlainText(), brain=self.brain.currentData(), think=self.think.currentData(), style=self.style_cb.currentData() or "", count=self.count_cb.currentData())

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        i = self.brain.findData(d.get("brain") or "vertexai/gemini-3.5-flash")         # cards saved before the choice existed keep the model they used
        self.brain.setCurrentIndex(max(0, i))
        self.think.setCurrentIndex(max(0, self.think.findData(d.get("think") or "medium")))
        self.style_cb.setCurrentIndex(max(0, self.style_cb.findData(d.get("style") or "")))
        self.count_cb.setCurrentIndex(max(0, self.count_cb.findData(d.get("count") or 1)))

    def fill_models(self, names, keep=""):
        pass


class TextNode(Node):
    """A note whose text flows into generators. The List kind sends one prompt per line (a batch). The Sticky kind is only a note on the canvas."""
    kind = "text"
    out_type = "text"

    def __init__(self, canvas, nid, title, mode="text"):
        super().__init__(canvas, nid, title)
        self.is_list = mode == "list"
        self.sticky = mode == "note"
        self.kind = mode
        if self.sticky:
            self.out_type = None
        self.w, self.h = (240, 170) if self.sticky else (300, 170)
        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText({"list": "One prompt per line. Each line makes its own picture.", "note": "A note for yourself or your team."}.get(mode, "Write a prompt, a script or a note. Connect it to a generator."))
        self.edit.textChanged.connect(canvas.touch)
        self.edit.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.apply_theme()
        self.proxy = ClipProxy(self)
        self.proxy.setWidget(self.edit)
        self.proxy.setPos(6, 6)
        self.edit.resize(self.w - 12, self.h - 12)

    def on_resize(self):
        self.edit.resize(self.w - 12, self.h - 12)

    def card_color(self):
        return "#f4e9a8" if self.sticky else pal()["card"]

    def apply_theme(self):
        col = "#2b2a1c" if self.sticky else ("#151412" if look.light() else "#eceef0")
        self.edit.setStyleSheet("QPlainTextEdit{background:transparent;border:none;padding:6px;color:%s;}" % col)

    def paint_body(self, p, ir, c):
        pass

    def text(self):
        return self.edit.toPlainText().strip()

    def items(self):
        return [ln.strip() for ln in self.edit.toPlainText().splitlines() if ln.strip()]

    def to_json(self):
        d = super().to_json()
        d["text"] = self.edit.toPlainText()
        return d


# ---------------------------------------------------------------- add-node list: coloured icon tiles like Magnific
CAT_COL = {"Image": "#d4a373", "Video": "#8fb3a6", "Text": "#a99fc4", "Audio": "#8aa5c4", "Utilities": "#c9b36e"}
ENTRY_STYLE = {                       # title -> (icon, category): one clear icon per card
    "Image generator": ("image", "Image"), "Image upscaler": ("upscale", "Image"), "Camera angles": ("camera", "Image"), "Assistant": ("chat", "Text"),
    "Video generator": ("play", "Video"), "Video combiner": ("combine", "Video"), "Video upscaler": ("vupscale", "Video"), "Variations": ("grid", "Image"),
    "Crop": ("crop", "Image"), "Adjust": ("sliders", "Image"), "Expand image": ("expand", "Image"), "Remove background": ("cutout", "Image"),
    "Neural enhancer": ("chip", "Image"), "Video timeline": ("tracks", "Video"), "Mark & edit": ("target", "Image"), "Area upscale": ("zoomin", "Image"),
    "Video frame": ("lastframe", "Video"), "Redo region": ("redo", "Image"), "Prompt agent": ("bot", "Text"), "Site viewer": ("site", "Utilities"),
    "Room viewer": ("roomview", "Utilities"), "Match angle": ("match", "Image"), "Match angle (room / exterior)": ("match", "Image"),
    "Text": ("text", "Text"), "List": ("list", "Utilities"), "Sticky note": ("note", "Utilities"), "Upload picture": ("import", "Image"), "Capture screen": ("monitor", "Image"), "Capture area": ("viewfinder", "Image"),
    "Upload video": ("film", "Video"), "Upload audio": ("sound", "Audio"), "Media (my renders)": ("folder", "Image"), "Paste picture": ("clipboard", "Image"),
}
KIND_TITLE = {"gen": "Image generator", "upscale": "Image upscaler", "camera": "Camera angles", "assistant": "Assistant", "video": "Video generator", "combine": "Video combiner",
              "vupscale": "Video upscaler", "variations": "Variations", "crop": "Crop", "adjust": "Adjust", "expand": "Expand image", "removebg": "Remove background",
              "rtx": "Neural enhancer", "timeline": "Video timeline", "mark": "Mark & edit", "aup": "Area upscale", "lastframe": "Video frame", "redo": "Redo region",
              "agent": "Prompt agent", "siteview": "Site viewer", "roomview": "Room viewer", "angle": "Match angle", "roomangle": "Match angle (room / exterior)",
              "list": "List", "note": "Sticky note", "text": "Text", "afile": "Upload audio", "vfile": "Upload video"}


def node_icon_name(n):
    """The icon of a card, from its kind (or, failing that, its title)."""
    t = KIND_TITLE.get(getattr(n, "kind", "") or getattr(n, "mode", ""))
    if t is None:
        for k in ENTRY_STYLE:
            if str(n.title).startswith(k):
                t = k
                break
    return ENTRY_STYLE[t][0] if t in ENTRY_STYLE else None


def _open_studio(win):
    import forge_window
    forge_window.open_forge(win)


def entry_style(title):
    return ENTRY_STYLE.get(title) or ("cube", "Utilities")


NODE_COL = {                          # title -> (light end, deep end) of the tile gradient: every node has its own colour, grouped by family
    "Image generator": ("#ffc15a", "#ee6f2d"), "Image upscaler": ("#ffd166", "#e2862a"), "Camera angles": ("#ff94a3", "#d9486f"),
    "Variations": ("#ffa97a", "#e0527a"), "Crop": ("#86ccff", "#4a82e0"), "Adjust": ("#a6e07a", "#3ba46a"), "Expand image": ("#62dccd", "#2a8fb0"),
    "Remove background": ("#cf93ff", "#8650dc"), "Assistant": ("#b79bff", "#6a58e6"), "Text": ("#95b0ff", "#5671ea"),
    "Video generator": ("#55e6b8", "#1d9a88"), "Video combiner": ("#66ccef", "#2d82cc"), "Video upscaler": ("#78e8a8", "#27995f"),
    "Neural enhancer": ("#9be36a", "#2f9e4a"),
    "List": ("#e6cb74", "#b8963f"), "Sticky note": ("#ffe08a", "#d9a92e"), "Upload picture": ("#8fc4e8", "#4f86b8"), "Capture screen": ("#ff9fa8", "#d6506a"), "Capture area": ("#ffb86b", "#e0553a"),
    "Upload video": ("#7fd8d0", "#3a9aa0"), "Upload audio": ("#88b8ff", "#4a76de"), "Media (my renders)": ("#ffc38a", "#d9803a"), "Paste picture": ("#9ad0f0", "#5a8fc0"),
}
CAT_GRAD = {"Image": ("#ffc15a", "#ee6f2d"), "Video": ("#55e6b8", "#1d9a88"), "Text": ("#b79bff", "#6a58e6"), "Audio": ("#88b8ff", "#4a76de"), "Utilities": ("#e6cb74", "#b8963f")}


def entry_tile(title, size=40):
    """A rounded tile with the node's own colour gradient, a soft gloss and a white line icon."""
    from PySide6.QtGui import QLinearGradient
    icon, cat = entry_style(title)
    c1, c2 = NODE_COL.get(title) or CAT_GRAD.get(cat, ("#aab0b8", "#6c727a"))
    pm = QPixmap(size * 3, size * 3)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    S = size * 3
    rr = QRectF(1.5, 1.5, S - 3, S - 3)
    g = QLinearGradient(0, 0, S, S)
    g.setColorAt(0.0, QColor(c1))
    g.setColorAt(1.0, QColor(c2))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawRoundedRect(rr, S * 0.28, S * 0.28)
    gl = QLinearGradient(0, 0, 0, S * 0.55)                                 # gloss on the upper half
    gl.setColorAt(0.0, QColor(255, 255, 255, 80))
    gl.setColorAt(1.0, QColor(255, 255, 255, 0))
    p.setBrush(gl)
    p.drawRoundedRect(rr.adjusted(0, 0, 0, -S * 0.45), S * 0.28, S * 0.28)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(255, 255, 255, 70), 2))
    p.drawRoundedRect(rr, S * 0.28, S * 0.28)
    ic = look.icon_pixmap(icon, "#ffffff", int(size * 0.62), 3)
    d = S * 0.56                                                              # the icon fills a bit over half of the tile
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawPixmap(QRectF((S - d) / 2, (S - d) / 2, d, d), ic, QRectF(0, 0, ic.width(), ic.height()))
    p.end()
    pm.setDevicePixelRatio(3)
    return pm


class EntryDelegate(QStyledItemDelegate):
    """Draws a row of the add-node list: icon tile, title, category underneath."""
    def sizeHint(self, opt, idx):
        from PySide6.QtCore import QSize
        return QSize(300, 56)

    def paint(self, p, opt, idx):
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(opt.rect)
        sel = bool(opt.state & QStyle.StateFlag.State_Selected)
        if sel or (opt.state & QStyle.StateFlag.State_MouseOver):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(255, 255, 255, 22 if not sel else 34) if not look.light() else QColor(0, 0, 0, 18))
            p.drawRoundedRect(r.adjusted(4, 2, -4, -2), 10, 10)
        title = idx.data(Qt.ItemDataRole.UserRole + 1) or ""
        cat = entry_style(title)[1]
        if sel:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(accent()))
            p.drawRoundedRect(QRectF(r.left() + 4, r.top() + 12, 3, r.height() - 24), 1.5, 1.5)
        p.drawPixmap(int(r.left() + 12), int(r.top() + 8), entry_tile(title))
        fg = QColor("#eceef0") if not look.light() else QColor("#24262b")
        f = QFont(p.font())
        f.setPointSizeF(10.5)
        f.setWeight(QFont.Weight.DemiBold)
        p.setFont(f)
        p.setPen(fg)
        p.drawText(QRectF(r.left() + 62, r.top() + 8, r.width() - 70, 22), Qt.AlignmentFlag.AlignVCenter, title)
        f.setPointSizeF(8.5)
        f.setWeight(QFont.Weight.Normal)
        p.setFont(f)
        dot = QColor((NODE_COL.get(title) or CAT_GRAD.get(cat, ("#8b9097",)))[0])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(dot)
        p.drawEllipse(QPointF(r.left() + 66, r.top() + 38), 3.5, 3.5)
        p.setPen(QColor("#8b9097"))
        p.drawText(QRectF(r.left() + 76, r.top() + 29, r.width() - 84, 18), Qt.AlignmentFlag.AlignVCenter, cat)
        p.restore()


class StartCard(QFrame):
    """Shown on an empty workspace: a few clear ways to begin, instead of only a line of grey text."""

    def __init__(self, canvas):
        super().__init__(canvas)
        self.c = canvas
        self.setObjectName("startCard")
        v = QVBoxLayout(self)
        v.setContentsMargins(28, 24, 28, 24)
        v.setSpacing(12)
        self.t = QLabel("Start your first workflow")
        self.t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.s = QLabel("Drop an image, clip or sound here, or choose a starting point.")
        self.s.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.s.setWordWrap(True)
        v.addWidget(self.t)
        v.addWidget(self.s)
        self.btns = []
        for label, tip, fn in (("Add pictures...", "Pick screenshots or renders from your computer.", lambda: canvas.add_images_dialog()),
                               ("Make a picture from text", "Adds an Image Generator card you can type into.", lambda: canvas.add_tool("gen", canvas._view_center())),
                               ("Create a video", "Add a video generator.",lambda:canvas.add_tool("video",canvas._view_center())),
                               ("Match another angle (example)", "Adds an example with two connected views.", self._example),
                               ("Open the Site viewer", "Place your ArchiCAD model on the real site and capture views.", self._site)):
            b = QPushButton(label)
            b.setToolTip(tip)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, f=fn: f())
            v.addWidget(b)
            self.btns.append(b)
        self.setFixedWidth(430)
        self.restyle()

    def _example(self):
        import ux_pack
        ux_pack.build_sample(self.c, "Match another angle")

    def _site(self):
        import node_angle
        node_angle.open_site_viewer(self.c)

    def restyle(self):
        c = pal()
        self.setStyleSheet("QFrame#startCard{background:%s;border:1px solid %s;border-radius:16px;}"
                           "QLabel{background:transparent;color:%s;font-size:12px;}" % (c["card"], c["edge"], c["sub"]))
        self.t.setStyleSheet(look.theme_qss("font-size:19px;font-weight:700;color:%s;background:transparent;" % ("#151412" if look.light() else "#eceef0")))
        self.adjustSize()

    def place(self):
        self.adjustSize()
        area = self.c.viewport().geometry()
        self.setFixedWidth(min(430,max(220,area.width()-24)))
        self.s.setVisible(area.height()>=420)
        self.adjustSize()
        self.move(area.x()+(area.width()-self.width())//2,area.y()+max(4,(area.height()-self.height())//2))
        self.raise_()


class MiniMap(QWidget):
    """A small overview of the whole workspace in a corner: every card as a small block, the visible part outlined; click or drag to move there."""
    W, H = 200, 124

    def __init__(self, canvas):
        super().__init__(canvas)
        self.c = canvas
        self.setFixedSize(self.W, self.H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Overview of the whole workspace. Click or drag to move there.")
        self._tf = (1.0, 0.0, 0.0)
        self.t = QTimer(self)
        self.t.timeout.connect(self._tick)
        self.t.start(600)

    def _tick(self):
        show = len(self.c.nodes) >= 3
        if show != self.isVisible():
            self.setVisible(show)
            self.c.resizeEvent(None) if False else None
        if show:
            self.move(self.c.width() - self.W - 16, self.c.height() - self.H - 16)
            self.raise_()
            self.update()

    def _bounds(self):
        rs = [n.sceneBoundingRect() for n in self.c.nodes]
        if not rs:
            return None
        r = rs[0]
        for x in rs[1:]:
            r = r.united(x)
        vr = self.c.mapToScene(self.c.viewport().rect()).boundingRect()
        r = r.united(vr).adjusted(-60, -60, 60, 60)
        return r

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        c = pal()
        p.setBrush(QColor(c["card"]))
        p.setPen(QPen(QColor(c["edge"]), 1))
        p.drawRoundedRect(QRectF(0.5, 0.5, self.W - 1, self.H - 1), 10, 10)
        r = self._bounds()
        if r is None or r.width() < 1:
            return
        k = min((self.W - 16) / r.width(), (self.H - 16) / r.height())
        ox = (self.W - r.width() * k) / 2.0 - r.left() * k
        oy = (self.H - r.height() * k) / 2.0 - r.top() * k
        self._tf = (k, ox, oy)
        for n in self.c.nodes:
            b = n.sceneBoundingRect()
            col = QColor(KIND_EDGE.get(getattr(n, "kind", ""), "#8b9097"))
            col.setAlpha(190)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(b.left() * k + ox, b.top() * k + oy, max(3.0, b.width() * k), max(3.0, b.height() * k)), 2, 2)
        vr = self.c.mapToScene(self.c.viewport().rect()).boundingRect()
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(accent()), 1.6))
        p.drawRect(QRectF(vr.left() * k + ox, vr.top() * k + oy, vr.width() * k, vr.height() * k))

    def _go(self, pos):
        k, ox, oy = self._tf
        if k <= 0:
            return
        self.c.centerOn(QPointF((pos.x() - ox) / k, (pos.y() - oy) / k))
        self.c._save_t.start(700)
        self.update()

    def mousePressEvent(self, e):
        if hasattr(self.c,"nav"):
            self.c.nav.remember()
        self._go(e.position())

    def mouseMoveEvent(self, e):
        if e.buttons():
            self._go(e.position())


class Wire(QGraphicsPathItem):
    def __init__(self, src, dst, slot=None):
        super().__init__()
        self.src, self.dst = src, dst
        if slot is None:                                     # the lowest free numbered slot of this kind
            used = {getattr(w, "slot", 0) for w in dst.wires_in(src.out_type)}
            slot = 0
            while slot in used:
                slot += 1
        self.slot = slot
        self.setZValue(1)
        self.setAcceptHoverEvents(True)
        self._hover = False
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        src.wires.append(self)
        dst.wires.append(self)
        self.refresh()

    def refresh(self):
        a, b = self.src.out_pos(), self.dst.in_pos(self.src.out_type, self.dst.slot_of(self))
        d = max(60.0, abs(b.x() - a.x()) * 0.5)
        pth = QPainterPath(a)
        st = look.wire_style()
        if st == "straight":
            pth.lineTo(b)
        elif st == "angled":
            mid = (a.x() + b.x()) / 2.0
            dy = b.y() - a.y()
            sx = 1.0 if b.x() >= a.x() else -1.0
            sy = 1.0 if dy >= 0 else -1.0
            rr = max(0.0, min(16.0, abs(dy) / 2.0, abs(mid - a.x()), abs(b.x() - mid)))
            if rr < 1:
                pth.lineTo(b)
            else:
                pth.lineTo(mid - sx * rr, a.y())
                pth.quadTo(mid, a.y(), mid, a.y() + sy * rr)
                pth.lineTo(mid, b.y() - sy * rr)
                pth.quadTo(mid, b.y(), mid + sx * rr, b.y())
                pth.lineTo(b)
        else:
            pth.cubicTo(a + QPointF(d, 0), b - QPointF(d, 0), b)
        self.prepareGeometryChange()
        self.setPath(pth)

    def shape(self):
        st = QPainterPathStroker()
        st.setWidth(16)
        return st.createStroke(self.path())

    def hoverEnterEvent(self, e):
        self._hover = True
        self.update()

    def hoverLeaveEvent(self, e):
        self._hover = False
        self.update()

    def paint(self, p, opt, widget=None):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        col = "#8c9aa8" if getattr(self.src, "depth", False) else TYPE_COL.get(self.src.out_type, pal()["wire"])
        hot = self.isSelected() or self._hover or self.src.isSelected() or self.dst.isSelected()
        p.setPen(QPen(QColor(accent() if hot else col), 3.0 if hot else 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(self.path())
        if getattr(self.dst, "busy", False):                              # a job is running: a soft glow and light dashes flow along the wire
            gl = QColor(accent())
            gl.setAlpha(int(40 + 40 * (0.5 + 0.5 * math.sin(time.time() * 4.0))))
            p.setPen(QPen(gl, 8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPath(self.path())
            pen = QPen(QColor(255, 244, 200, 235), 3, Qt.PenStyle.CustomDashLine, Qt.PenCapStyle.RoundCap)
            pen.setDashPattern([0.1, 7])
            pen.setDashOffset(-(time.time() * 14) % 7.1)
            p.setPen(pen)
            p.drawPath(self.path())

    def detach(self):
        for n in (self.src, self.dst):
            if self in n.wires:
                n.wires.remove(self)


_THUMB_MEM = {}


def _thumb_load(path, store):
    r = _thumb_load_(path, store)
    try:
        if r[0] is not None and not r[0].isNull():
            st = os.stat(path)
            if len(_THUMB_MEM) > 80:
                _THUMB_MEM.pop(next(iter(_THUMB_MEM)))
            _THUMB_MEM[(path, st.st_mtime_ns, st.st_size)] = r
    except Exception:
        pass
    return r


def _thumb_load_(path, store):
    """Returns (small picture for painting, real size picture or None). Big pictures are shrunk once and the small copy is kept on disk, so the next time the workspace opens they load in a blink instead of decoding every big file again."""
    import hashlib
    try:
        st = os.stat(path)
        mk = (path, st.st_mtime_ns, st.st_size)
        hit = _THUMB_MEM.get(mk)
        if hit is not None:
            return hit                                            # opened before in this session: no disk work at all
        rd = QImageReader(path)
        rd.setAutoTransform(True)
        sz = rd.size()
        if not (sz.isValid() and max(sz.width(), sz.height()) > 1280):
            img = rd.read()
            return img, None
        d = os.path.join(os.path.dirname(store) or ".", "thumbs")
        key = hashlib.md5(f"{path}|{st.st_mtime_ns}|{st.st_size}".encode()).hexdigest()
        tp = os.path.join(d, key + ".jpg")
        real = QImage(sz.width(), 1, QImage.Format.Format_Grayscale8)        # only the proportions are needed from the real picture
        if os.path.exists(tp):
            img = QImage(tp)
            if not img.isNull():
                return img, QImage(sz.width(), sz.height(), QImage.Format.Format_Mono) if False else _Dim(sz.width(), sz.height())
        sz2 = type(sz)(sz)
        sz2.scale(1280, 1280, Qt.AspectRatioMode.KeepAspectRatio)
        rd = QImageReader(path)
        rd.setAutoTransform(True)
        rd.setScaledSize(sz2)
        img = rd.read()
        if img.isNull():
            return None, None
        try:
            os.makedirs(d, exist_ok=True)
            img.save(tp, "JPG", 90)
        except Exception:
            pass
        return img, _Dim(sz.width(), sz.height())
    except Exception:
        img = QImage(path)
        return (None if img.isNull() else img), None


class _Dim:
    """Stands in for a big picture where only its width and height are asked."""
    def __init__(self, w, h):
        self._w, self._h = w, h

    def width(self):
        return self._w

    def height(self):
        return self._h


_SHADOW = {}
_SHADOW_M = 28


def _shadow_pm(w, h, R, sel):
    """The soft shadow of a card (and the gold halo when it is selected) as one picture, made once per size: it used to be seven big see-through shapes painted on every frame."""
    key = (int(w), int(h), int(R), bool(sel))
    pm = _SHADOW.get(key)
    if pm is None:
        m = _SHADOW_M
        pm = QPixmap(int(w) + 2 * m, int(h) + 2 * m)
        pm.fill(Qt.GlobalColor.transparent)
        q = QPainter(pm)
        q.setRenderHint(QPainter.RenderHint.Antialiasing)
        q.translate(m, m)
        q.setPen(Qt.PenStyle.NoPen)
        r = QRectF(0, 0, w, h)
        for k, a in ((14, 14), (9, 20), (5, 28), (2, 38)):
            q.setBrush(QColor(0, 0, 0, a))
            q.drawRoundedRect(r.adjusted(-k, -k + 6, k, k + 8), R + k, R + k)
        if sel:
            for k, a in ((10, 14), (6, 22), (3, 34)):
                q.setBrush(look.tc("#b39a55", a))
                q.drawRoundedRect(r.adjusted(-k, -k, k, k), R + k, R + k)
        q.end()
        if len(_SHADOW) > 300:
            _SHADOW.clear()
        _SHADOW[key] = pm
    return pm


def browse_versions(canvas, card):
    from PySide6.QtCore import QSize
    from PySide6.QtWidgets import QAbstractItemView
    from node_extras import CompareDialog
    d = QDialog(canvas)
    d.setWindowTitle("Versions · " + str(card.title))
    d.resize(780, 520)
    layout = QVBoxLayout(d)
    layout.addWidget(QLabel("Select one version to restore or Ctrl-click two to four to compare. Newest first."))
    grid = QListWidget()
    grid.setViewMode(QListWidget.IconMode)
    grid.setMovement(QListWidget.Static)
    grid.setResizeMode(QListWidget.Adjust)
    grid.setIconSize(QSize(156, 112))
    grid.setGridSize(QSize(180, 152))
    grid.setSelectionMode(QAbstractItemView.ExtendedSelection)
    layout.addWidget(grid)
    row = QHBoxLayout()
    layout.addLayout(row)
    current = QPushButton("Compare with current")
    restore, compare = QPushButton("Use version"), QPushButton("Compare two")
    for button in (restore, compare, current):
        row.addWidget(button)
    history = list(card.history)
    def selected():
        return sorted(i.data(Qt.UserRole) for i in grid.selectedItems())
    def update():
        ids = selected()
        restore.setEnabled(len(ids) == 1)
        compare.setEnabled(2 <= len(ids) <= 4)
        compare.setText("Compare grid" if len(ids)>2 else "Compare two")
        current.setEnabled(len(ids) == 1 and 0 <= card.hi < len(history) and ids[0] != card.hi)
    def use():
        ids = selected()
        if len(ids) == 1 and card in canvas.nodes and not card.busy and history == card.history:
            if os.path.isfile(history[ids[0]]):
                card.show_history(ids[0])
                canvas.touch()
                d.accept()
                return
        canvas.win.toast("Version unavailable or history changed. Reopen Versions.")
    def show_pair():
        ids = selected()
        if 3 <= len(ids) <= 4:
            import studio_review
            studio_review.show(canvas,[history[i] for i in ids])
        elif len(ids) == 2:
            a, b = ids
            compare_window(CompareDialog, d, history[a], history[b], f"Version {a+1}", f"Version {b+1}")
    grid.itemSelectionChanged.connect(update)
    grid.itemDoubleClicked.connect(lambda item: use())
    restore.clicked.connect(use)
    compare.clicked.connect(show_pair)
    def vs_current():
        ids = selected()
        if len(ids) == 1 and card in canvas.nodes and history == card.history and 0 <= card.hi < len(history):
            compare_window(CompareDialog, d, history[ids[0]], history[card.hi],
                           f"Version {ids[0]+1}", f"Current · V{card.hi+1}")
    current.clicked.connect(vs_current)
    update()
    for i in reversed(range(len(history))):
        path = str(history[i])
        item = QListWidgetItem(f"V{i+1}" + (" · Current" if i == card.hi else ""), grid)
        item.setData(Qt.UserRole, i)
        item.setToolTip(path)
        if i == card.hi:
            item.setSelected(True)
    timer = QTimer(d)
    pending = iter(range(grid.count()))
    def thumbnail():
        index = next(pending, None)
        if index is None:
            timer.stop()
            return
        item = grid.item(index)
        reader = QImageReader(item.toolTip())
        reader.setAutoTransform(True)
        size = reader.size()
        if size.isValid():
            reader.setScaledSize(size.scaled(grid.iconSize(), Qt.KeepAspectRatio))
        image = reader.read()
        if image.isNull():
            item.setText(item.text()+" · Missing")
            item.setFlags(Qt.NoItemFlags)
        else:
            item.setIcon(QIcon(QPixmap.fromImage(image)))
    timer.timeout.connect(thumbnail)
    timer.start(12)
    d.exec()
    timer.stop()
    d.deleteLater()


def compare_window(cls, parent, a, b, left, right):
    from PySide6.QtGui import QShortcut, QKeySequence
    viewer = cls(a, b, left, right, parent)
    if viewer.a.isNull() or viewer.b.isNull():
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.warning(parent, "Compare", "One of the selected files could not be read.")
    else:
        viewer.setWindowTitle("Compare · F11 fullscreen · F flip · S swap")
        key = QShortcut(QKeySequence("F11"), viewer)
        key.activated.connect(lambda: viewer.showNormal() if viewer.isFullScreen() else viewer.showFullScreen())
        viewer.exec()
    viewer.deleteLater()


def video_inputs(canvas, name):
    """Read the same registered limits used by VideoNode.sync_opts."""
    sp = cloud_client.VIDEO_MODELS.get(name)
    if sp:
        if sp.get("text_only"):
            return {}
        mi, mv, ma = cloud_client.ref_caps(sp)
        # A first frame is independent of the multi-reference limit.
        mi = max(1, mi)
    elif name in getattr(canvas.win, "local_video_names", lambda: [])():
        import video_workflows
        workflow = canvas.win.workflow_by_name(name) or {}
        mi, mv, ma = video_workflows.local_caps(workflow.get("wf") or {})
    else:
        return None
    return {"image": mi, "video": mv, "audio": ma}


def pick_model(canvas, card):
    src = card.model
    d = QDialog(canvas)
    d.setWindowTitle("Choose a model")
    d.resize(510, 460)
    box = QVBoxLayout(d)
    search = QLineEdit()
    search.setPlaceholderText("Search names, cloud, ratios or sizes…")
    box.addWidget(search)
    items = QListWidget()
    box.addWidget(items)
    choose = QPushButton("Use model")
    box.addWidget(choose)
    for i in range(src.count()):
        name = src.itemText(i)
        details = []
        incompatible = False
        if card.kind == "video":
            limits = video_inputs(canvas, name)
            spec = cloud_client.VIDEO_MODELS.get(name) or {}
            if limits is not None:
                details.append("Cloud" if spec else "Local")
                details.append(" · ".join(f"{key} input" for key, count in limits.items() if count) or "Text only")
                for key in ("ress", "ratios", "durs"):
                    if spec.get(key):
                        details.append(", ".join(str(v)+(" s" if key == "durs" else "") for v in spec[key]))
                inputs = [n.out_type for n in canvas.inputs_of(card)]
                incompatible = any(k != "text" and not limits.get(k) for k in inputs)
                incompatible |= any(inputs.count(k) > limits.get(k, 0) for k in ("audio","video"))
                frames = bool(spec and not spec.get("text_only") and spec.get("frames"))
                if not spec or spec.get("frames") is not None:
                    incompatible |= inputs.count("image") > max(limits.get("image",0),2 if frames else 0)
                if incompatible:
                    details.append("Incompatible with connected media")
        if card.kind == "gen":
            w = canvas.win.workflow_by_name(name) or {}
            rid = w.get("router")
            if rid:
                details.append("Cloud")
                caps = cloud_models.image_caps(rid) or {}
                for field in ("tiers", "ratios"):
                    if caps.get(field):
                        details.append(", ".join(map(str, caps[field])))
                if caps.get("transparent"):
                    details.append("Transparency")
            elif w.get("wf"):
                details.append("ComfyUI workflow")
        tip = src.itemData(i, Qt.ToolTipRole)
        if tip and str(tip) != name:
            details.append(str(tip))
        if card.kind == "video" and not incompatible and limits is not None and any(k in ("image","video","audio") for k in inputs):
            details.insert(0,"Recommended for connected inputs")
        item = QListWidgetItem(src.itemIcon(i), name + ("\n"+" · ".join(details) if details else ""), items)
        item.setData(Qt.UserRole, (i, name))
        if incompatible or not src.model().flags(src.model().index(i, src.modelColumn())) & Qt.ItemIsEnabled:
            item.setFlags(Qt.NoItemFlags)
    items.setWordWrap(True)
    items.setSpacing(4)
    def filter_rows(text):
        first = None
        for i in range(items.count()):
            item = items.item(i)
            item.setHidden(not all(word in item.text().casefold() for word in text.casefold().split()))
            if not item.isHidden() and item.flags() & Qt.ItemIsEnabled:
                if first is None or i == src.currentIndex():
                    first = item
        items.setCurrentItem(first)
        choose.setEnabled(first is not None)
    def apply():
        item = items.currentItem()
        if not item or item.isHidden() or not item.flags() & Qt.ItemIsEnabled:
            return
        i, name = item.data(Qt.UserRole)
        if card in canvas.nodes and not card.busy and src.isEnabled() and src.itemText(i) == name:
            src.setCurrentIndex(i)
            canvas._refresh_actions()
            d.accept()
    filter_rows("")
    search.textChanged.connect(filter_rows)
    search.returnPressed.connect(apply)
    choose.clicked.connect(apply)
    items.itemActivated.connect(lambda item: apply())
    d.exec()
    d.deleteLater()


class ToolList(QListWidget):
    MIME = "application/x-mot-workspace-tool"

    def startDrag(self, actions):
        from PySide6.QtCore import QMimeData
        from PySide6.QtGui import QDrag
        item = self.currentItem()
        if not item:
            return
        drag = QDrag(self)
        data = QMimeData()
        data.setData(self.MIME, item.text().encode("utf-8"))
        drag.setMimeData(data)
        drag.setPixmap(item.icon().pixmap(32, 32))
        drag.exec(Qt.CopyAction)


class ToolBrowser(QWidget):
    def __init__(self, canvas):
        from PySide6.QtCore import QSize
        super().__init__(canvas)
        self.canvas = canvas
        box = QVBoxLayout(self)
        row = QHBoxLayout()
        row.addWidget(QLabel("<b>TOOLS</b>"))
        row.addStretch()
        close = QToolButton()
        close.setText("×")
        close.setAccessibleName("Close tools")
        close.clicked.connect(lambda: canvas._quick["Tools"].setChecked(False))
        row.addWidget(close)
        box.addLayout(row)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search tools…")
        self.search.setClearButtonEnabled(True)
        box.addWidget(self.search)
        self.category = QComboBox()
        self.category.setAccessibleName("Tool category")
        box.addWidget(self.category)
        self.items = ToolList()
        self.items.setAccessibleName("Workspace tools")
        self.items.setIconSize(QSize(28, 28))
        self.items.setSpacing(3)
        self.items.setDragEnabled(True)
        self.items.setDragDropMode(QListWidget.DragOnly)
        self.items.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        box.addWidget(self.items)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.setTextFormat(Qt.PlainText)
        box.addWidget(self.note)
        from PySide6.QtCore import QSettings
        self.prefs = QSettings("MOT Studio", "Workspace tools")
        self.starred = list(self.prefs.value("stars", [], type=list))
        self.recent = list(self.prefs.value("recent", [], type=list))
        self.star = QPushButton("Favourite")
        box.addWidget(self.star)
        self.star.clicked.connect(self.toggle_star)
        self.add = QPushButton("Add to canvas")
        box.addWidget(self.add)
        self.items.currentItemChanged.connect(self.describe)
        self.items.itemActivated.connect(self.place)
        self.add.clicked.connect(lambda: self.place(self.items.currentItem()))
        self.search.returnPressed.connect(lambda: self.place(self.items.currentItem()))
        self.search.textChanged.connect(self.filter)
        self.category.currentIndexChanged.connect(self.filter)

    def showEvent(self, event):
        super().showEvent(event)
        entries = self.canvas._entries(QPointF())
        self.items.clear()
        categories = set()
        for title, detail, _, _ in entries:
            category = entry_style(title)[1]
            categories.add(category)
            item = QListWidgetItem(QIcon(entry_tile(title, 28)), title)
            item.setData(Qt.UserRole, (category, detail))
            item.setToolTip(title + "\n" + detail)
            self.items.addItem(item)
        previous = self.category.currentText()
        self.category.blockSignals(True)
        self.category.clear()
        self.category.addItems(["All tools", "Favourites", "Recent"] + sorted(categories))
        self.category.setCurrentIndex(max(0, self.category.findText(previous)))
        self.category.blockSignals(False)
        self.filter()

    def toggle_star(self):
        item = self.items.currentItem()
        if not item:
            return
        key = item.text()
        if key in self.starred:
            self.starred.remove(key)
        else:
            self.starred.append(key)
        self.prefs.setValue("stars", self.starred)
        if hasattr(self.canvas,"nav"):
            self.canvas.nav.refresh_pins()
        if self.category.currentText() == "Favourites":
            self.filter()
        else:
            self.describe(item)

    def filter(self):
        if self.category.currentText() == "Recent":
            order = {title:i for i,title in enumerate(self.recent)}
        else:
            order = {row[0]:i for i,row in enumerate(self.canvas._entries(QPointF()))}
            # Keep the entire catalogue searchable while prioritising discipline tools.
            terms = {3: ("remove background", "redo region", "video frame", "mark & edit"),
                     4: ("site viewer", "room viewer", "match angle", "camera angles"),
                     5: ("video", "clip", "timeline"), 6: ("image generator", "variations", "remove background", "adjust"),
                     7: ("audio", "voice", "sound", "dub", "music")}.get(getattr(self.canvas, "_active_layout", 0), ())
            if terms:
                order = {name: i for i, name in enumerate(sorted(order, key=lambda t:
                         not any(term in t.casefold() for term in terms)))}
        self.items.blockSignals(True)
        rows = [self.items.takeItem(0) for _ in range(self.items.count())]
        for row in sorted(rows, key=lambda it: order.get(it.text(), len(order))):
            self.items.addItem(row)
        self.items.blockSignals(False)
        words = self.search.text().casefold().split()
        first = None
        for i in range(self.items.count()):
            item = self.items.item(i)
            category, detail = item.data(Qt.UserRole)
            text = " ".join((category, item.text(), detail)).casefold()
            match = (self.category.currentIndex() <= 0 or category == self.category.currentText())
            if self.category.currentText() == "Favourites":
                match = item.text() in self.starred
            elif self.category.currentText() == "Recent":
                match = item.text() in self.recent
            visible = match and all(word in text for word in words)
            item.setHidden(not visible)
            if visible and first is None:
                first = item
        self.items.setCurrentItem(first)
        self.describe(first)

    def describe(self, item):
        self.star.setEnabled(item is not None)
        self.star.setText("★ Remove favourite" if item and item.text() in self.starred else "☆ Add favourite")
        self.add.setEnabled(item is not None)
        self.note.setText(item.data(Qt.UserRole)[1] + "\n\nDrag onto the canvas or press Enter." if item else "No matches. Try another category or a shorter search.")

    def place(self, item, pos=None):
        if item is None or item.isHidden():
            return
        for title, _, _, action in self.canvas._entries(self.canvas._view_center() if pos is None else pos):
            if title == item.text():
                self.recent = ([title] + [x for x in self.recent if x != title])[:12]
                self.prefs.setValue("recent", self.recent)
                action()
                return


class ProjectStrip(QWidget):
    """Project media browser. Decode only visible thumbnails, one per tick."""
    def __init__(self, canvas):
        from PySide6.QtWidgets import QTabBar
        from PySide6.QtCore import QSize
        super().__init__(canvas)
        self.canvas = canvas
        self.signature = None
        self.tabs = QTabBar()
        for title in ("Recent", "Assets", "Favourites", "Render queue"):
            self.tabs.addTab(title)
        self.tabs.setExpanding(False)
        box = QVBoxLayout(self)
        box.setContentsMargins(8, 2, 8, 2)
        box.setSpacing(1)
        head = QHBoxLayout()
        for label,fn in (("Shots",lambda: canvas._quick["Shots"].trigger()),("Timeline",self.timeline)):
            b = QToolButton()
            b.setText(label)
            b.clicked.connect(lambda checked=False,action=fn: action())
            head.addWidget(b)
        head.addWidget(self.tabs)
        head.addStretch()
        self.info = QLabel()
        head.addWidget(self.info)
        self.star = QPushButton("☆ Favourite")
        head.addWidget(self.star)
        box.addLayout(head)
        self.items = QListWidget()
        self.items.setFlow(QListWidget.LeftToRight)
        self.items.setViewMode(QListWidget.IconMode)
        self.items.setMovement(QListWidget.Static)
        self.items.setWrapping(False)
        self.items.setIconSize(QSize(104, 58))
        self.items.setGridSize(QSize(114, 80))
        self.items.setHorizontalScrollMode(QListWidget.ScrollPerPixel)
        self.items.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        box.addWidget(self.items)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.decode)
        self.items.horizontalScrollBar().valueChanged.connect(self.schedule)
        self.items.currentItemChanged.connect(self.describe)
        self.items.itemActivated.connect(self.open_item)
        self.tabs.currentChanged.connect(self.refresh)
        self.star.clicked.connect(self.toggle)

    def timeline(self):
        c = self.canvas
        tracks = [n for n in c.nodes if n.kind=="timeline"]
        if tracks:
            c.scene().clearSelection()
            tracks[0].setSelected(True)
            c._focus_cards()
        elif "timeline" in c.TOOLS:
            c.add_tool("timeline",c._view_center())
        else:
            c.win.toast("Timeline is unavailable in this build.")

    def resizeEvent(self,event):
        from PySide6.QtCore import QSize
        super().resizeEvent(event)
        large = self.height()>=160
        self.items.setIconSize(QSize(156,88) if large else QSize(104,58))
        self.items.setGridSize(QSize(168,110) if large else QSize(114,80))
        self.info.setVisible(self.width()>=810)
        self.tabs.setUsesScrollButtons(True)
        self.schedule()

    def schedule(self):
        if not self.isHidden():
            self.timer.start(30)

    def decode(self):
        self.timer.stop()
        if self.isHidden():
            return
        stride = max(1,self.items.gridSize().width())
        start = max(0, self.items.horizontalScrollBar().value() // stride - 1)
        for i in range(start, min(self.items.count(), start + self.width()//stride + 4)):
            item = self.items.item(i)
            path = item.data(Qt.UserRole)
            if not path or item.data(Qt.UserRole+1):
                continue
            item.setData(Qt.UserRole+1, True)
            reader = QImageReader(path)
            size = reader.size()
            if size.isValid():
                reader.setScaledSize(size.scaled(self.items.iconSize(), Qt.KeepAspectRatio))
                reader.setAutoTransform(True)
                image = reader.read()
                if not image.isNull():
                    item.setIcon(QIcon(QPixmap.fromImage(image)))
            self.schedule()
            break

    def describe(self, item):
        path = item.data(Qt.UserRole) if item else None
        self.star.setEnabled(bool(path))
        self.star.setText("★ Unfavourite" if path and path in self.stars else "☆ Favourite")

    def toggle(self):
        item = self.items.currentItem()
        if not item:
            return
        path = item.data(Qt.UserRole)
        if not path:
            return
        self.stars = [p for p in self.stars if p != path] if path in self.stars else [path]+self.stars
        self.canvas.browser_panel.prefs.setValue(self.key, self.stars)
        self.signature = None
        self.refresh()

    def open_item(self, item):
        if self.tabs.currentIndex()==3:
            self.canvas._quick["Production"].trigger()
            return
        path = item.data(Qt.UserRole)
        if path:
            if os.path.isfile(path):
                self.canvas.preview(path)
            else:
                self.canvas.win.toast("Image is no longer available.")

    def refresh(self):
        if not self.isVisible():
            return
        import hashlib
        c = self.canvas
        key = "film/" + hashlib.sha256(str(c.store).encode()).hexdigest()
        if key != getattr(self, "key", None):
            self.key = key
            self.stars = list(c.browser_panel.prefs.value(key, [], type=list))
        idx = self.tabs.currentIndex()
        nodes = c.nodes
        active = [str(n.title) for n in nodes if getattr(n, "busy", False)]
        pending = [str(n.title) for i in getattr(c,"pending_cards",[]) for n in nodes if n.nid == i]
        self.info.setText(f"{len(active)} active · {len(pending)} queued" if pending else (f"{len(active)} active" if active else "Idle"))
        self.star.setVisible(idx != 3)
        signature = (key, idx, (tuple(active),tuple(pending)) if idx == 3 else tuple(
            (n.nid, n.path, len(getattr(n, "history", []) or [])) for n in nodes))
        if self.signature == signature:
            return
        self.signature = signature
        self.items.clear()
        self.describe(None)
        if idx == 3:
            for title in active + ["Queued · "+t for t in pending] or ["No active jobs"]:
                self.items.addItem(title)
            return
        images = [n for n in nodes if n.out_type == "image" and not n.is_video]
        if idx == 0:
            paths = list(dict.fromkeys(str(p) for n in images for p in getattr(n, "history", []) if p))
            def modified(path):
                try:
                    return os.path.getmtime(path)
                except OSError:
                    return 0
            paths = sorted(paths, key=modified, reverse=True)[:80]
        elif idx == 1:
            paths = list(dict.fromkeys(str(n.path) for n in images if n.path))
        else:
            paths = self.stars
        for path in paths:
            item = QListWidgetItem(os.path.basename(path), self.items)
            item.setData(Qt.UserRole, path)
            item.setToolTip(path)
        if not paths:
            self.items.addItem(("No renders", "No images", "No favourites")[idx])
        self.schedule()


class CardProperties(QWidget):
    """Edit the existing card controls, keeping their validation and change handlers."""
    def __init__(self, canvas):
        from PySide6.QtWidgets import QScrollArea, QFormLayout, QSizePolicy
        super().__init__(canvas)
        self.canvas = canvas
        self.card = None
        self.syncing = False
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        area = QScrollArea()
        area.setWidgetResizable(True)
        outer.addWidget(area)
        body = QWidget()
        area.setWidget(body)
        box = QVBoxLayout(body)
        header = QHBoxLayout()
        header.addWidget(QLabel("<b>Inspector</b>"))
        header.addStretch()
        close = QToolButton()
        close.setText("×")
        close.setAccessibleName("Close properties")
        close.clicked.connect(lambda: canvas._quick["Properties"].setChecked(False))
        header.addWidget(close)
        box.addLayout(header)

        def label():
            item = QLabel()
            item.setTextFormat(Qt.PlainText)
            item.setWordWrap(True)
            item.setTextInteractionFlags(Qt.TextSelectableByMouse)
            box.addWidget(item)
            return item

        self.description = label()
        self.price = label()
        self.review = {}
        for key, caption in (("Viewer", "Focus preview"), ("Compare", "Before / after"),
                             ("Versions", "Version history")):
            button = QPushButton(caption)
            button.clicked.connect(lambda checked=False, k=key: canvas._quick[k].trigger())
            box.addWidget(button)
            self.review[key] = button
        self.sections = {}
        self.forms = {}
        for title in ("Generation", "Creative", "References", "Advanced"):
            header = QToolButton()
            header.setText(title)
            header.setCheckable(True)
            header.setChecked(title != "Advanced")
            header.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            header.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            body = QWidget()
            form = QFormLayout(body)
            form.setContentsMargins(3, 2, 3, 4)
            form.setRowWrapPolicy(QFormLayout.WrapAllRows)
            form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
            def fold(opened, h=header, b=body):
                h.setArrowType(Qt.DownArrow if opened else Qt.RightArrow)
                b.setVisible(opened)
            fold(header.isChecked())
            header.toggled.connect(fold)
            box.addWidget(header)
            box.addWidget(body)
            self.sections[title] = header, body
            self.forms[title] = form
        self.refs = QWidget()
        self.references = QHBoxLayout(self.refs)
        self.references.setContentsMargins(0, 0, 0, 0)
        self.forms["References"].addRow(self.refs)
        self.ref_key = None
        self.field_groups = {}
        self.fields = {}
        # Controls are shared with the original card through its signals.
        for key, title in (("model","Model"), ("ratio_cb","Aspect ratio"), ("tier","Resolution"),
                           ("scale","Upscale factor"), ("seed_ed","Seed"), ("prompt","Prompt")):
            if key == "prompt":
                field = QPlainTextEdit()
                field.setFixedHeight(134)
                field.textChanged.connect(lambda: self.write("prompt", field.toPlainText()))
            elif key == "seed_ed":
                field = QLineEdit()
                field.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{0,10}"), field))
                field.textEdited.connect(lambda value: self.write("seed_ed", value))
            else:
                field = QComboBox()
                field.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
                field.activated.connect(lambda index, k=key: self.write(k, index))
            field.setAccessibleName(title)
            field.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
            group = {"prompt":"Creative", "seed_ed":"Advanced"}.get(key, "Generation")
            self.field_groups[key] = group
            self.forms[group].addRow(title, field)
            self.fields[key] = field
        self.details = label()
        self.run = QPushButton()
        self.run.clicked.connect(lambda: canvas._on_card(canvas.run_or_stop))
        from mot_twin import edit_continuity
        notes = QPushButton("Project continuity…")
        notes.clicked.connect(lambda: edit_continuity(canvas, canvas.store))
        box.addWidget(notes)
        self.run.setMinimumHeight(40)
        self.run.setObjectName("generateAction")
        outer.addWidget(self.run)
        box.addStretch()

    def write(self, key, value):
        if self.syncing or not self.card or self.canvas.scene().selectedItems() != [self.card]:
            return
        src = getattr(self.card, key, None)
        if getattr(self.card, "busy", False) or not src or src.isHidden() or not src.isEnabled():
            return
        if isinstance(src, QComboBox):
            if src.itemText(value) != self.fields[key].itemText(value):
                return
            src.setCurrentIndex(value)
        elif not src.isReadOnly():
            if key == "prompt":
                src.setPlainText(value)
            else:
                src.setText(value)

    def refresh(self, card, count):
        if self.isHidden() or self.syncing:
            return
        self.syncing = True
        try:
            self.card = card
            if card is None:
                title = f"{count} selected · Select one card to edit." if count else "Select a card to see its settings here."
            else:
                title = str(card.title)
                if card.path:
                    title += "\n" + os.path.basename(card.path)
            self.description.setText(title)
            gen = isinstance(card, GenNode)
            self.price.setVisible(gen)
            if gen:
                estimate = getattr(card, "est", "") or "Unavailable"
                if getattr(card, "_quoted_at", 0) and time.monotonic() - card._quoted_at > 300:
                    estimate = "Quote expired"
                self.price.setText("Estimated cost · " + str(estimate))
            for key, button in self.review.items():
                button.setVisible(self.canvas._quick[key].isVisible())
            if gen:
                self.review["Versions"].setText(f"Version history · {len(card.history)}")
            shown = set()
            for key, field in self.fields.items():
                src = getattr(card, key, None)
                show = isinstance(src, type(field)) and not src.isHidden()
                if field.isHidden() == show:
                    self.forms[self.field_groups[key]].setRowVisible(field, show)
                if not show:
                    continue
                shown.add(self.field_groups[key])
                field.setEnabled(src.isEnabled() and not getattr(card, "busy", False))
                field.setToolTip(src.toolTip())
                if isinstance(field, QComboBox):
                    if field.view().isVisible():
                        continue
                    if field.model() != src.model():
                        field.setModel(src.model())
                    field.setCurrentIndex(src.currentIndex())
                else:
                    field.setReadOnly(src.isReadOnly())
                    field.setPlaceholderText(src.placeholderText())
                    if key == "prompt":
                        if field.toPlainText() != src.toPlainText():
                            field.setPlainText(src.toPlainText())
                    elif field.text() != src.text():
                        field.setText(src.text())
            details = []
            if card:
                inputs = [str(w.src.title) for w in card.wires if w.dst is card]
                if inputs:
                    details.append("Inputs · " + ", ".join(inputs))
                if getattr(card, "cost_text", ""):
                    details.append(card.cost_text)
            sources = [w.src for w in card.wires if w.dst is card and w.src.path and w.src.out_type == "image"][:3] if card else []
            if sources:
                shown.add("References")
            ref_key = tuple((n.path, id(getattr(n, "pix", None))) for n in sources)
            if ref_key != self.ref_key:
                self.ref_key = ref_key
                while self.references.count():
                    self.references.takeAt(0).widget().deleteLater()
                for src in sources:
                    tile = QToolButton()
                    tile.setToolTip(str(src.title))
                    tile.setAccessibleName(str(src.title))
                    if isinstance(getattr(src,"pix",None), QPixmap):
                        from PySide6.QtCore import QSize
                        tile.setIcon(QIcon(src.pix))
                        tile.setIconSize(QSize(62,44))
                    else:
                        tile.setText("View")
                    tile.clicked.connect(lambda checked=False,p=src.path:self.canvas.preview(p))
                    self.references.addWidget(tile)
            for name, (header, body) in self.sections.items():
                header.setVisible(name in shown)
                body.setVisible(name in shown and header.isChecked())
            self.details.setText("\n".join(details))
            self.run.setVisible(gen)
            if gen:
                self.run.setText("Stop" if card.busy else "Generate" if getattr(card,"kind","") in ("gen","video") else "Run this card")
        finally:
            self.syncing = False


class NodeCanvas(QGraphicsView):
    @property
    def _threads(self):
        # done can be delivered before QThread.finished. A concurrent estimate can
        # then be kept by isRunning(), but deleted by Qt before the next result.
        from shiboken6 import isValid
        self._workers[:] = [worker for worker in self._workers if isValid(worker)]
        return self._workers

    @_threads.setter
    def _threads(self, workers):
        self._workers = workers

    def complete_job(self, node, callback):
        """Never leave a completed job busy when displaying its result fails."""
        try:
            callback()
        except Exception as exc:
            import traceback
            frames = traceback.extract_tb(exc.__traceback__)
            location = " > ".join("%s:%d" % (os.path.basename(f.filename), f.lineno) for f in frames)
            _Work._log("Result handling failed: %s at %s" % (type(exc).__name__, location))
            self._finish(node, False, "Error: could not display the result (%s). Check saved files before retrying." % type(exc).__name__)


    _fast = False
    _fast_t = None

    def __init__(self, win, store, parent=None):
        super().__init__(parent)
        self.win, self.store = win, store          # store: file the workspace is saved in
        self.setScene(QGraphicsScene(self))
        self.scene().setSceneRect(-20000, -20000, 40000, 40000)
        self._fast = False
        self._fast_t = QTimer(self)
        self._fast_t.setSingleShot(True)
        self._fast_t.timeout.connect(self._slow_down)
        self.gpu = self._use_gpu_viewport()
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)   # partial updates left ghost trails around generator nodes
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.setAcceptDrops(True)
        self.nodes, self.wires = [], []
        self._next = 1
        self._tmp, self._from, self._pan, self._space, self._hand = None, None, None, False, False
        self._save_t = QTimer(self)
        self._save_t.setSingleShot(True)
        self._save_t.timeout.connect(self.save)
        self._save_t.timeout.connect(self._push_undo)
        # Continuous dragging/typing can indefinitely postpone the normal debounce.
        self._checkpoint = QTimer(self)
        self._checkpoint.timeout.connect(lambda: self.save() if self._save_t.isActive() and not self._loading else None)
        self._checkpoint.start(5000)
        self._undo, self._redo, self._last_snap, self._last_key = [], [], None, ""
        self.snap = True
        self._cost_t = QTimer(self)                 # price quotes: a moment after the last change
        self._cost_t.setSingleShot(True)
        self._cost_t.timeout.connect(self.refresh_costs)
        self._cost_busy = set()
        self._used_total = 0.0
        self._loading = False
        self._threads = []
        self._chain, self._stopped = [], False
        self._build_bar()
        self.hint = QLabel("Space to add a card    ·    Drop media here    ·    Ctrl+K to search", self)
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setStyleSheet("color:#6c7078;font-size:15px;background:transparent;")
        self.hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.hint.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom)
        self.start = StartCard(self)
        self.credit_lab = QLabel("", self)
        self.credit_lab.setStyleSheet(look.theme_qss("color:#b39a55;font-size:12px;background:transparent;"))
        self.credit_lab.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.minimap = MiniMap(self)
        self.total_lab = QLabel("", self)
        self.total_lab.setStyleSheet("color:#c7cbd1;font-size:12px;background:transparent;")
        self.total_lab.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        window_capture.shared().hit.connect(self.hotkey_capture)
        window_capture.shared().area.connect(lambda: self.isVisible() and self.capture_area(True))
        from PySide6.QtGui import QShortcut
        for key in ("Ctrl+Return", "Ctrl+Enter"):
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.ShortcutContext.ApplicationShortcut)
            sc.activated.connect(self.run_shortcut)

        from workspace_chrome import WorkspaceChrome
        self.chrome = WorkspaceChrome(self)
        self.chrome.theme(pal(),look.icon_pixmap)
        self._build_actions()
        from canvas_navigation import Navigation
        self.nav = Navigation(self)
        self._place_properties()

    _SHORTCUTS = (
        ("upscale", "Enhance", "image"), ("video", "Animate", "image"),
        ("redo", "Precision edit", "image"),
        ("removebg", "Remove background", "image"), ("variations", "Variations", "image"),
        ("expand", "Expand", "image"), ("crop", "Crop", "image"),
        ("adjust", "Adjust", "image"), ("vupscale", "Upscale video", "video"),
        ("timeline", "Edit / extend", "video"),
        ("frame_pick", "Extract frame", "video"),
        ("track_point", "Track point", "video"),
        ("video_export", "Export", "video"),
        ("combine", "Combine clips", "video"),
        ("clip_ref", "Video reference", "video"),
        ("sound_ref", "Audio to video", "audio"),
        ("image_audio", "Create audio", "image"),
        ("dub_clip", "Dub / translate", "video"),
    )

    def _build_shortcuts(self):
        from PySide6.QtWidgets import QToolBar
        self.shortcuts_bar = QToolBar("Quick actions", self.viewport())
        self.shortcuts_bar.setAccessibleName("Quick actions")
        self.shortcuts_bar.setToolButtonStyle(Qt.ToolButtonTextOnly)
        self.shortcuts_bar.hide()
        self.shortcut_actions = {}
        for kind, label, media in self._SHORTCUTS:
            action = self.shortcuts_bar.addAction(label)
            action.setToolTip({"frame_pick":"Choose a frame and add it to the canvas","track_point":"Track a point locally and save CSV","video_export":"Copy original clip",
                               "dub_clip":"Open supported audio tools"}.get(kind,f"{label} · Add a connected card without running it"))
            action.triggered.connect(lambda checked=False, k=kind: self.nav.connect_hover(k) if hasattr(self,"nav") else self._on_card(
                lambda source: self._add_connected(source, k)))
            self.shortcut_actions[kind] = action

    def _compatible_actions(self, source):
        if not source or not source.path or not source.has_out or getattr(source, "busy", False):
            return set()
        media = source.out_type
        registered = {kind for kind, _, _, inputs in EXTRA_ENTRIES if media in inputs}
        actions = {kind for kind, _, expected in self._SHORTCUTS
                if expected == media and kind in self.TOOLS and (kind == "upscale" or kind in registered)}

        ext = os.path.splitext(str(source.path))[1].lower()
        if media=="video" and os.path.isfile(source.path):
            actions.add("video_export")
            if ext in (".mp4",".mov",".m4v",".webm"):
                actions.update(("track_point","frame_pick"))
        if media in ("image", "video"):
            from studio_assets import visual_audio_models
            if visual_audio_models(media):
                if media == "image" and ext in (".jpg", ".jpeg", ".png", ".webp"):
                    actions.add("image_audio")
                if media == "video" and ext in (".mp4", ".mov"):
                    actions.add("dub_clip")
        if media in ("image", "video", "audio") and "video" in self.TOOLS:
            # Read local workflow metadata only when the selected source or catalogue changes.
            names = tuple(cloud_client.VIDEO_MODELS) + tuple(getattr(self.win,"local_video_names",lambda:[])())
            key = (media, names, id(source), self.store)
            if getattr(self, "_media_key", None) != key:
                self._media_choices = [name for name in names if (video_inputs(self,name) or {}).get(media)]
                self._media_key = key
            actions.discard("video")
            if self._media_choices:
                actions.add({"video":"clip_ref", "audio":"sound_ref", "image":"video"}[media])
        return actions

    def _show_shortcuts(self, source):
        bar = self.shortcuts_bar
        available = self._compatible_actions(source)
        if not available:
            bar.hide()
            return
        for key, action in self.shortcut_actions.items():
            action.setVisible(key in available)
        view = self.viewport()
        rect = self.mapFromScene(source.sceneBoundingRect()).boundingRect()
        if not view.rect().intersects(rect) or view.height() < 100:
            bar.hide()
            return
        width = min(bar.sizeHint().width(), view.width() - 90)
        if width < 125:
            bar.hide()
            return
        height = max(38, bar.sizeHint().height())
        x = max(72, min(rect.center().x()-width//2, view.width()-width-8))
        y = rect.bottom()+8
        if y + height > view.height()-8:
            y = rect.top()-height-8
        if y < 8:
            y = view.height()-height-8
        bar.setGeometry(x, y, width, height)
        bar.show()
        bar.raise_()

    def _add_connected(self, source, kind):
        if kind not in self._compatible_actions(source):
            return
        if kind=="video_export":
            import canvas_navigation
            canvas_navigation.export_video(self,source.path)
            return
        if kind in ("track_point","frame_pick"):
            import canvas_navigation
            canvas_navigation.track(self,source.path,kind=="frame_pick")
            return
        if kind in ("image_audio", "dub_clip"):
            import studio_assets
            studio_assets.show(self.win, canvas=self, reference=(source.out_type, source.path))
            return
        chosen = None
        if kind in ("clip_ref", "sound_ref", "video"):
            from PySide6.QtWidgets import QInputDialog
            kind = "video"
            choices = self._media_choices
            if len(choices) == 1:
                chosen = choices[0]
            else:
                chosen, ok = QInputDialog.getItem(self, "Video generator", "Compatible model", choices, 0, False)
                if not ok or source not in self.nodes:
                    return
        pos = source.sceneBoundingRect().topRight() + QPointF(76, 0)
        card = self.add_tool(kind, pos)
        if card is None:
            return
        if chosen:
            index = card.model.findText(chosen)
            if index < 0 or not (video_inputs(self, chosen) or {}).get(source.out_type):
                self.nodes.remove(card)
                self.scene().removeItem(card)
                self.touch()
                self.win.toast("Model unavailable. Refresh the model list.")
                return
            card.model.setCurrentIndex(index)
            card.sync_opts()
        occupied = [n.sceneBoundingRect() for n in self.nodes if n is not card]
        for rect in sorted(occupied, key=lambda r: r.top()):
            if card.sceneBoundingRect().adjusted(-16, -16, 16, 16).intersects(rect):
                card.moveBy(0, rect.bottom() + 56 - card.sceneBoundingRect().top())
        if self.connect_nodes(source, card) is None:
            self.nodes.remove(card)
            self.scene().removeItem(card)
            self.touch()
            from PySide6.QtWidgets import QToolTip
            QToolTip.showText(self.mapToGlobal(self.rect().center()), "This model cannot accept the selected input.")
            return
        self.scene().clearSelection()
        card.setSelected(True)
        self.ensureVisible(card, 30, 40)

    def _build_actions(self):
        self.pending_cards = []
        self.shots, self.directions = {}, {}
        self.queue_paused, self.queue_active = False, None
        self._lost_slots = []
        self._bookmarks = {}
        self._build_shortcuts()
        from PySide6.QtWidgets import QToolBar
        strip = self.action_strip = QToolBar("Workspace actions", self)
        strip.setToolButtonStyle(Qt.ToolButtonTextOnly)
        strip.setMovable(False)
        strip.setAccessibleName("Workspace actions")
        self._quick = {}

        from PySide6.QtGui import QAction
        def add(label, fn):
            action = QAction(label, strip)
            action.triggered.connect(lambda checked=False: fn())
            self._quick[label] = action

        self.film = ProjectStrip(self)
        self.film.hide()
        self.film_clock = QTimer(self)
        self.film_clock.timeout.connect(self.film.refresh)
        self.film_clock.start(1200)
        self.film_wanted = True
        self.cinema = False
        self.layout_choice = QComboBox()
        self.layout_choice.setAccessibleName("Workspace layout")
        self.layout_choice.addItems(["Professional", "Creator", "Cinema", "VFX", "ArchViz", "Film", "Product", "Audio", "Custom", "Save as custom…"])
        self.layout_choice.setParent(strip)
        self.layout_choice.hide()
        self.layout_choice.activated.connect(self._layout_preset)
        self._active_layout = 0
        tools = QAction("Tools",strip)
        tools.setCheckable(True)
        tools.setChecked(True)
        self._quick["Tools"] = tools
        self.browser_panel = ToolBrowser(self)
        self.browser_panel.hide()
        self._preferred_side = "Properties"
        self._panel_wanted = {"Properties": True, "Tools": False}
        tools.toggled.connect(lambda on: self._choose_panel("Tools", on))
        toggle = QAction("Properties",strip)
        toggle.setCheckable(True)
        toggle.setChecked(True)
        self._quick["Properties"] = toggle
        self.inspector = CardProperties(self)
        self.inspector.hide()
        toggle.toggled.connect(lambda on: self._choose_panel("Properties", on))
        film = QAction("Filmstrip",strip)
        film.setCheckable(True)
        film.setChecked(True)
        self._quick["Filmstrip"] = film
        film.toggled.connect(self._toggle_film)
        import production_core
        import studio_review
        import studio_start
        add("Quick Create",lambda:studio_start.quick(self))
        self.solo_roots=[]
        self.solo_action=QAction("Solo",strip)
        self.solo_action.setCheckable(True)
        self.solo_action.setToolTip("Dim unrelated cards · Select a card first")
        self.solo_action.toggled.connect(lambda enabled:studio_start.solo(self,enabled))
        self._quick["Solo"]=self.solo_action
        add("Production", lambda: production_core.show(self))
        add("Shots", lambda: studio_review.show(self))
        add("Direction", lambda: studio_review.direction(self))
        add("Search", self._commands)
        add("+ Add", self.spotlight)
        add("Import", self.add_images_dialog)
        add("Run workflow", self.run_workflow)
        add("Run", lambda: self._on_card(self.run_or_stop))
        add("Versions", lambda: self._on_card(lambda n: browse_versions(self, n)))
        add("Models", lambda: self._on_card(lambda n: pick_model(self, n)))
        add("Groups", self._groups_menu)
        add("Viewer", self._viewer)
        add("Preview", lambda: self._on_card(lambda n: self.open_video_full(n) if n.is_video else self.preview(n.path)))
        add("Edit", lambda: self._on_card(lambda n: n.edit_further()))
        add("Save as…", self.save_selected)
        add("Duplicate", self.duplicate_selected)
        add("Compare", self.compare_selected)
        add("More ▾", self._card_options)
        from mot_twin import inspect_shot, edit_continuity
        add("Compare shots", lambda: inspect_shot(self))
        add("Continuity", lambda: edit_continuity(self, self.store))
        add("Fit", self.fit_all)
        add("Compact", lambda: self._density())
        add("Float tools", lambda: self._float_tools())
        add("Help", self.show_howto)
        # Share actions between the menus, command search and contextual inspector.
        q = self._quick
        def menu(title, keys):
            popup = QMenu(title,strip)
            for key in keys:
                if key:
                    popup.addAction(q[key])
                else:
                    popup.addSeparator()
            action = popup.menuAction()
            strip.addAction(action)
            strip.widgetForAction(action).setPopupMode(QToolButton.InstantPopup)
            return popup

        strip.addAction(q["Quick Create"])
        strip.addAction(q["+ Add"])
        strip.addAction(q["Search"])
        self.small_menu = menu("Menu", ["Import","Run","Run workflow","Production"])
        strip.addAction(q["Import"])
        strip.addSeparator()
        strip.addAction(q["Solo"])
        strip.addAction(q["Run"])
        strip.addAction(q["Run workflow"])
        view = self.view_menu = menu("View", ["Fit","Viewer",None,"Tools","Properties","Filmstrip","Float tools","Compact"])
        layouts = view.addMenu("Workspace layout")
        for i in range(self.layout_choice.count()):
            item = layouts.addAction(self.layout_choice.itemText(i))
            if i < self.layout_choice.count()-1:
                item.setCheckable(True)
            item.triggered.connect(lambda checked=False,k=i:self._layout_preset(k))
        def mark_layout():
            for index,action in enumerate(layouts.actions()):
                if action.isCheckable():
                    action.setChecked(index==self.layout_choice.currentIndex())
        layouts.aboutToShow.connect(mark_layout)
        view.addSeparator()
        view.addAction("Undo",lambda:self.undo())
        view.addAction("Redo",lambda:self.redo())
        view.addAction("Frame selection    F", lambda:self._focus_cards())
        view.addAction("Toggle cinema    Tab", lambda:self._toggle_cinema())
        view.addAction(q["Help"])
        self.card_actions = menu("Selection", ["Models","Direction","Edit","Preview","Save as…",
                                                "Duplicate","Groups","More ▾"])
        self.review_actions = menu("Review", ["Shots","Compare","Versions","Compare shots","Continuity"])
        self.remove_selection = self.card_actions.addAction("Delete selected",lambda:self.delete_selected())
        self.small_menu.menuAction().setVisible(False)
        self.small_menu.addSeparator()
        for group in (view,self.card_actions,self.review_actions):
            self.small_menu.addMenu(group)
        strip.addAction(q["Production"])
        strip.addSeparator()
        strip.addAction(q["Fit"])
        strip.addAction(q["Tools"])
        strip.addAction(q["Properties"])
        strip.addAction(q["Versions"])
        strip.addAction(q["Compare"])
        for key, label in (("Production","Queue & diagnostics"), ("Properties","Inspector"),
                           ("More ▾","All card options…"), ("Viewer","Focus preview"),
                           ("Fit","Frame all"), ("Shots","Shot library"), ("Groups","Manage groups…")):
            q[key].setText(label.replace("&","&&"))
        for key,tip in (("+ Add","Add a tool or card"), ("Import","Import images · Drag video or audio onto the canvas"),
                        ("Search","Find tools, commands and saved views"), ("Fit","Frame all cards · Home"),
                        ("Properties","Show settings for the selected card"), ("Run workflow","Run all eligible cards after confirmation"),
                        ("Production","Render queue, missing files and GPU status")):
            q[key].setToolTip(tip)
        for key in ("Quick Create","Run","Run workflow"):
            strip.widgetForAction(q[key]).setObjectName("primaryAction")
        self.scene().selectionChanged.connect(self._refresh_actions)
        self._refresh_actions()
        self._style_actions()
        self._place_properties()
        strip.setGeometry(0, 0, self.width(), 44)

    def _view_state(self):
        center = self.mapToScene(self.viewport().rect()).boundingRect().center()
        return [center.x(), center.y(), self.transform().m11()]

    def _restore_camera(self, state):
        try:
            x, y, scale = map(float, state)
            if not all(map(math.isfinite, (x, y, scale))) or not 0 < scale <= 3:
                return False
        except (TypeError, ValueError, OverflowError):
            return False
        self.setTransform(QTransform.fromScale(scale, scale))
        self.centerOn(x, y)
        return True

    def _bookmark(self, number, save=False):
        key = str(number)
        if save:
            self._bookmarks[key] = self._view_state()
            self._save_t.start(700)
            self.win.toast(f"View {key} saved")
        elif key in self._bookmarks and hasattr(self,"nav"):
            self.nav.remember()
            if not self._restore_camera(self._bookmarks[key]):
                self.win.toast("View unavailable")
        elif not self._restore_camera(self._bookmarks.get(key)):
            self.win.toast(f"Press Ctrl+{key} to save this view")

    def _focus_cards(self, selected=True):
        bounds = QRectF()
        for card in self.nodes:
            if not getattr(card, "folded", False) and (not selected or card.isSelected()):
                bounds = bounds.united(card.sceneBoundingRect())
        if bounds.isEmpty():
            if selected:
                self.win.toast("Select a card to focus")
            return
        if hasattr(self,"nav"):
            self.nav.remember()
            v=self.viewport()
            scale=max(.005,min(1.,(v.width()-4)/(bounds.width()+96),(v.height()-4)/(bounds.height()+96)))
            self.nav.move([bounds.center().x(),bounds.center().y(),scale])
            return
        self.fitInView(bounds.adjusted(-48, -48, 48, 48), Qt.KeepAspectRatio)
        if self.transform().m11() > 1:
            self.resetTransform()
        self.centerOn(bounds.center())

    def _panel_state(self):
        return dict(preset=self.layout_choice.currentIndex(), tools=self._panel_wanted["Tools"],
                    properties=self._panel_wanted["Properties"], film=self.film_wanted,
                    preferred=self._preferred_side, widths=dict(self.nav.sizes) if hasattr(self,"nav") else {})

    def _restore_panels(self, state):
        if not isinstance(state, dict):
            state = {}
        index = state.get("preset", 0)
        if type(index) is not int or not 0 <= index < self.layout_choice.count():
            index = 0
        if index == 9:
            index = 0
        if hasattr(self,"nav") and isinstance(state.get("widths"),dict):
            for key,value in state["widths"].items():
                if key in self.nav.sizes and type(value)==int and 228<=value<=490:
                    self.nav.sizes[key]=value
        self._active_layout = index
        self.layout_choice.setCurrentIndex(index)
        self.cinema = index == 2
        self._panel_wanted = {"Tools": bool(state.get("tools", index == 1)),
                              "Properties": bool(state.get("properties", not self.cinema))}
        self._preferred_side = state.get("preferred", "Properties")
        self.film_wanted = bool(state.get("film", not self.cinema))
        film = self._quick["Filmstrip"]
        film.blockSignals(True)
        film.setChecked(self.film_wanted)
        film.blockSignals(False)
        self._place_properties()
        self.browser_panel.filter()

    def _toggle_cinema(self):
        if self.cinema:
            self._restore_panels(getattr(self, "_before_cinema", {}))
        else:
            self._before_cinema = self._panel_state()
            self._restore_panels({"preset": 2})
        self._save_t.start(700)

    def _viewer(self,present=False):
        from PySide6.QtWidgets import QMainWindow
        from PySide6.QtGui import QShortcut
        cards = [c for c in self.nodes if c.isSelected() and c.path]
        if len(cards) != 1:
            self.win.toast("Select one image or video")
            return
        card = cards[0]
        if card.is_video:
            self.open_video_full(card)
            return
        reader = QImageReader(str(card.path))
        reader.setAutoTransform(True)
        pix = QPixmap.fromImage(reader.read())
        if pix.isNull():
            self.win.toast("Cannot read this image")
            return
        win = QMainWindow(self.window(), Qt.Window)
        win.setAttribute(Qt.WA_DeleteOnClose)
        win.setWindowTitle(str(card.title))
        win.setWindowFlag(Qt.FramelessWindowHint, True)
        scene = QGraphicsScene(win)
        scene.addPixmap(pix)
        view = QGraphicsView(scene)
        view.setRenderHint(QPainter.SmoothPixmapTransform)
        view.setDragMode(QGraphicsView.ScrollHandDrag)
        view.setBackgroundBrush(QColor("#151619"))
        win.setCentralWidget(view)
        bar = win.addToolBar("Image viewer")
        def fit():
            view.fitInView(scene.itemsBoundingRect(), Qt.KeepAspectRatio)
        def full():
            win.showNormal() if win.isFullScreen() else win.showFullScreen()
            QTimer.singleShot(0, view, fit)
        for label, action in (("Fit", fit), ("100%", view.resetTransform),
                              ("Zoom in", lambda: view.scale(1.25, 1.25)),
                              ("Zoom out", lambda: view.scale(.8, .8)), ("Fullscreen · F11", full)):
            bar.addAction(label).triggered.connect(action)
        QShortcut(QKeySequence("F11"), win).activated.connect(full)
        QShortcut(QKeySequence("Esc"), win).activated.connect(win.close)
        def next_screen():
            screens = QApplication.screens()
            screen = screens[(screens.index(win.screen())+1)%len(screens)]
            win.showNormal()
            win.setGeometry(screen.availableGeometry())
            fit()
        bar.addAction("Next screen").triggered.connect(next_screen)
        bar.addAction("Close · Esc").triggered.connect(win.close)
        if present:
            bar.hide()
            win.showFullScreen()
        else:
            win.showMaximized()
        fit()

    def _commands(self, navigation=(), activate=None):
        dialog = QDialog(self)
        dialog.setWindowTitle("Search MOT Studio")
        dialog.resize(490, 440)
        box = QVBoxLayout(dialog)
        search = QLineEdit()
        search.setPlaceholderText("Search tools, actions and saved views")
        box.addWidget(search)
        results = QListWidget()
        box.addWidget(results)
        commands = [("Focus selected · F", self._focus_cards), ("Frame all · Home", self.fit_all),
                    ("Toggle cinema · Tab", self._toggle_cinema), ("Open viewer · Shift+Space", self._viewer)]
        aliases = {"Properties":"Inspector · Properties", "Production":"Queue & diagnostics · Production",
                   "Viewer":"Focus preview · Viewer", "Fit":"Frame all · Fit"}
        commands.extend((aliases.get(key,a.text().replace("&&","&")), a.trigger) for key,a in self._quick.items()
                        if a.isVisible() and a.isEnabled() and a.text() not in ("Search", "Run", "Run workflow", "Stop"))
        for num in range(1, 10):
            commands.append((f"Save view {num} · Ctrl+{num}", lambda k=num: self._bookmark(k, True)))
            if str(num) in self._bookmarks:
                commands.append((f"Recall view {num}", lambda k=num: self._bookmark(k)))
        commands.extend(("Add · " + ("Precision edit / Redo region" if title == "Redo region" else title), fn) for title, _, _, fn in self._entries(self._view_center()))
        commands.extend(("Layout · " + self.layout_choice.itemText(i), lambda k=i: self._layout_preset(k))
                        for i in range(self.layout_choice.count()-1))
        commands.extend(("Connect · " + a.text(), a.trigger) for a in self.shortcut_actions.values()
                        if a.isVisible() and self.shortcuts_bar.isVisible())
        if hasattr(self,"nav"):
            commands.extend((label,fn) for label,fn in self.nav.actions.items() if label!="Search")
            commands.append(("Navigation settings",self.nav.settings))
        if activate:
            def workspace(fn):
                activate()
                fn()
            commands = list(navigation) + [(title, lambda f=fn: workspace(f)) for title, fn in commands]
        def refill():
            results.clear()
            words = search.text().casefold().split()
            for i, (title, _) in enumerate(commands):
                if all(w in title.casefold() for w in words):
                    QListWidgetItem(title, results).setData(Qt.UserRole, i)
            results.setCurrentRow(0)
        from PySide6.QtGui import QShortcut
        def move_result(step):
            if results.count():
                results.setCurrentRow((results.currentRow()+step)%results.count())
        for key,step in (("Down",1),("Up",-1)):
            shortcut = QShortcut(QKeySequence(key),search)
            shortcut.setContext(Qt.WidgetShortcut)
            shortcut.activated.connect(lambda delta=step:move_result(delta))
        search.setClearButtonEnabled(True)
        search.textChanged.connect(refill)
        search.returnPressed.connect(lambda:dialog.accept() if results.currentItem() else None)
        results.itemActivated.connect(lambda item: dialog.accept())
        refill()
        search.setFocus()
        if dialog.exec() and results.currentItem():
            commands[results.currentItem().data(Qt.UserRole)][1]()
        dialog.deleteLater()

    def _layout_preset(self, index):
        if index == 2 and not self.cinema:
            self._before_cinema = self._panel_state()
            self._before_cinema["preset"] = self._active_layout
        prefs = self.browser_panel.prefs
        if index in (8, 9):
            state = self._panel_state()
            if index == 9:
                prefs.setValue("customPanels", json.dumps(state))
            else:
                try:
                    state = json.loads(prefs.value("customPanels", "{}"))
                except (TypeError, ValueError):
                    state = {}
                if not isinstance(state, dict) or not state:
                    self.layout_choice.setCurrentIndex(self._active_layout)
                    self.win.toast("Arrange panels and choose Save as custom first.")
                    return
            self._restore_panels(dict(state, preset=8))
            self._save_t.start(700)
            return
        self._active_layout = index
        self.layout_choice.setCurrentIndex(index)
        self.browser_panel.search.clear()
        self.browser_panel.category.setCurrentIndex(0)
        self.browser_panel.filter()
        self.cinema = index == 2
        self._panel_wanted = {"Tools": index == 1 or index >= 3, "Properties": not self.cinema}
        self._preferred_side = "Tools" if index in (1, 3, 4, 7) else "Properties"
        self.film_wanted = index not in (2, 4, 7)
        self._quick["Filmstrip"].setChecked(self.film_wanted)
        self._place_properties()
        self._save_t.start(700)

    def _toggle_film(self, enabled):
        self.film_wanted = enabled
        self._place_properties()
        self._save_t.start(700)

    def _choose_panel(self, key, on):
        self._save_t.start(700)
        self._panel_wanted[key] = on
        if on:
            self._preferred_side = key
        self._place_properties()

    def _sync_mode(self):
        picker = getattr(self,"mode_picker",None)
        if picker is None:
            return
        state = (self._panel_wanted["Tools"],self._panel_wanted["Properties"],self.film_wanted)
        index = {(False,False,False):0,(False,True,True):1,(True,True,True):2}.get(state,3)
        picker.setCurrentIndex(index)

    def _place_properties(self):
        if getattr(self,"mode_picker",None) is not None:
            self._sync_mode()
        rail,foot = self.chrome.place() if hasattr(self,"chrome") else (0,0)
        room = self.width() - 360 - rail
        nav = getattr(self,"nav",None)
        sizes = nav.sizes if nav else {"Tools":244,"Properties":302}
        floating = nav.floating if nav else {}
        left = min(room,sizes["Tools"]) if self._panel_wanted["Tools"] and "Tools" not in floating and room>=228 else 0
        width = min(room,sizes["Properties"]) if self._panel_wanted["Properties"] and "Properties" not in floating and room>=225 else 0
        if left + width > room and left and width:
            hidden = "Tools" if self._preferred_side == "Properties" else "Properties"
            if hidden == "Tools":
                left = 0
            else:
                width = 0
        for key, size in (("Tools", left), ("Properties", width)):
            action = self._quick[key]
            action.blockSignals(True)
            action.setChecked(self._panel_wanted[key] if key in floating else bool(size))
            action.blockSignals(False)
        bottom = 132 if self.film_wanted and self.height() >= 610 else 0
        if bottom and self.height()>=760 and self.width()>=1000:
            bottom = 166
        self.film.setGeometry(rail, self.height()-bottom-foot, self.width()-rail, bottom)
        self.film.setVisible(bool(bottom))
        if getattr(self, "minimap", None) is not None:
            self.minimap.setVisible(len(self.nodes) >= 3 and not self.cinema)
        self.film.raise_()
        self.film.refresh()
        self.film.schedule()
        bottom += foot
        if "Tools" in floating:
            floating["Tools"].setVisible(self._panel_wanted["Tools"] and self.isVisible())
            self.browser_panel.show()
        else:
            self.browser_panel.setGeometry(rail, 44, left, max(0, self.height()-44-bottom))
            self.browser_panel.setVisible(bool(left))
            self.browser_panel.raise_()
        left += rail
        self.bar.setVisible(not self.cinema and self.height()-bottom >= self.bar.sizeHint().height()+48
                            and self.width()-left-width >= self.bar.sizeHint().width()+16)
        self.bar.move(left + 8, 48)
        if "Properties" in floating:
            floating["Properties"].setVisible(self._panel_wanted["Properties"] and self.isVisible())
            self.inspector.show()
        else:
            self.inspector.setGeometry(self.width() - width, 44, width, max(0, self.height()-44-bottom))
            self.inspector.setVisible(bool(width))
            self.inspector.raise_()
        if self.viewportMargins().left() != left or self.viewportMargins().right() != width or self.viewportMargins().top() != 44 or self.viewportMargins().bottom() != bottom:
            self.setViewportMargins(left, 44, width, bottom)
        if nav:
            nav.place()
        if getattr(self,"start",None) is not None and not self.nodes:
            self.start.place()
        self._refresh_actions()

    def _density(self):
        prefs = self.browser_panel.prefs
        prefs.setValue("compact",not prefs.value("compact",False,type=bool))
        self._style_actions()

    def _float_tools(self):
        self.nav.detach("Tools")

    def _style_actions(self):
        c = pal()
        self.action_strip.setStyleSheet(
            "QToolBar{background:%s;border:0;border-bottom:1px solid %s;spacing:2px;padding:3px;}"
            "QToolButton{color:%s;padding:6px 9px;border-radius:5px;}"
            "QToolBar::separator{background:%s;width:1px;margin:8px 5px;}"
            "QToolButton:hover{background:%s;} QToolButton:checked{background:%s;border-bottom:2px solid #C9A962;}"
            "QToolButton#primaryAction{background:#e5bd70;color:#161719;font-weight:600;}"
            "QToolButton#primaryAction:hover{background:#f3d292;}"
            "QToolButton::menu-indicator{width:8px;} QToolButton:menu-button{padding-right:14px;}"
            "QMenu{background:%s;color:%s;border:1px solid %s;padding:4px;}"
            "QMenu::item{padding:7px 24px;} QMenu::item:selected{background:%s;}"
            % (c["card"],c["edge"],c["sub"],c["edge"],c["edge"],c["edge"],c["card"],c["sub"],c["edge"],c["edge"]))

        compact = self.browser_panel.prefs.value("compact",False,type=bool)
        self._quick["Compact"].setText("Comfortable" if compact else "Compact")
        self.browser_panel.items.setSpacing(1 if compact else 3)
        if compact:
            self.action_strip.setStyleSheet(self.action_strip.styleSheet().replace("6px 9px","3px 5px"))
        self.shortcuts_bar.setStyleSheet(self.action_strip.styleSheet())
        theme = ("QLabel,QToolButton{color:%s;} QToolButton{border:0;padding:5px;text-align:left;}"
                 "QToolButton:hover,QTabBar::tab:selected{background:%s;}"
                 "QTabBar::tab{padding:5px 12px;} QTabBar::tab:selected{border-bottom:2px solid #C9A962;}"
                 "QPushButton#generateAction{background:#e5bd70;color:#161719;font-weight:600;border-radius:5px;}"
                 "QListWidget::item:selected{border:1px solid #C9A962;}" % (c["sub"],c["edge"]))
        for part in (self.inspector, self.browser_panel, self.film):
            part.setStyleSheet(theme.replace("padding:5px","padding:2px") if compact else theme)
            part.setAutoFillBackground(True)

    def _on_card(self, fn):
        cards = self.scene().selectedItems()
        if len(cards) == 1 and isinstance(cards[0], Node):
            fn(cards[0])

    def _refresh_actions(self):
        selected = self.scene().selectedItems()
        nodes = [n for n in selected if isinstance(n, Node)]
        one = nodes[0] if len(nodes) == len(selected) == 1 else None
        linked = {wire for n in nodes for wire in n.wires}
        previous = getattr(self, "_linked", set())
        if previous != linked:
            for wire in (previous ^ linked):
                if wire in self.wires:
                    wire.update()
            self._linked = linked

        target=one
        if hasattr(self,"nav"):
            if not selected and self.nav.preview_card in self.nodes:
                target=self.nav.preview_card
            self.nav.candidate=target
        self._show_shortcuts(None if self.cinema else target)
        media = bool(one and one.path)
        gen = isinstance(one, GenNode)
        visible = {"Run workflow": not selected, "Run": gen, "Preview": media,
                   "Edit": media and one.out_type in ("image", "video"),
                   "Save as…": any(n.path for n in nodes), "Duplicate": bool(nodes),
                   "Compare": (len(nodes) == 2 and all(n.path and n.out_type == "image" for n in nodes))
                              or bool(media and one.out_type == "image" and
                                      any(w.dst is one and w.src.path and w.src.out_type == "image" for w in one.wires)),
                   "More ▾": one is not None}
        visible["Direction"] = bool(gen and getattr(one,"kind","") in ("gen","video") and not one.busy)
        visible["Viewer"] = media and one.out_type in ("image", "video")
        visible["Versions"] = bool(gen and not one.busy and one.history and one.out_type == "image" and not one.is_video)
        model = getattr(one, "model", None)
        visible["Models"] = bool(gen and not one.busy and isinstance(model, QComboBox) and not model.isHidden() and model.isEnabled() and model.count())
        for key, show in visible.items():
            self._quick[key].setVisible(show)
        if self.solo_roots and not any(n in self.nodes for n in self.solo_roots):
            self.solo_action.setChecked(False)
        self.solo_action.setVisible(bool(nodes or self.solo_roots))
        self.remove_selection.setVisible(bool(nodes))
        self.card_actions.setTitle("Selection" if nodes else "Organise")
        narrow = self.width() < 790
        if self.small_menu.menuAction().isVisible()!=narrow:
            self.small_menu.menuAction().setVisible(narrow)
        self.inspector.refresh(one, len(selected))
        if hasattr(self,"nav") and (self.nav.minimal or getattr(self,"_had_minimal",False)):
            self._had_minimal=self.nav.minimal
            for card in self.nodes:
                if card.kind=="gen" and hasattr(card,"proxy"):
                    compact=bool(self.nav.minimal and card.pix is not None and not card.busy and
                                 not card.proxy.hasFocus() and not self.inspector.isHidden())
                    if getattr(card,"_minimal",False)!=compact:
                        card._minimal=compact
                        card.proxy.setOpacity(0.0 if compact else 1.0)
                        card.update()
        label = "Stop" if gen and one.busy else "Run"
        if self._quick["Run"].text() != label:
            self._quick["Run"].setText(label)

    def _set_group(self, cards, name, folded=False):
        for card in cards:
            card.group_name = name
            card.folded = folded
            # Hiding a proxy widget changes the options read by the renderer.
            if folded:
                card.setSelected(False)
                card.clearFocus()
            card.setOpacity(0.0 if folded else 1.0)
        for wire in self.wires:
            wire.setVisible(not any(getattr(n, "folded", False) for n in (wire.src, wire.dst)))
        self.touch()

    def _groups_menu(self):
        from PySide6.QtWidgets import QInputDialog
        selected = [n for n in self.nodes if n.isSelected()]
        groups = {}
        for n in self.nodes:
            if getattr(n, "group_name", ""):
                groups.setdefault(n.group_name, []).append(n)
        menu = QMenu(self)
        create = menu.addAction("Group selected cards…" if selected else "Select cards to group them")
        create.setEnabled(bool(selected))
        menu.addSeparator()
        choices = {}
        for name, members in sorted(groups.items()):
            folded = any(getattr(n, "folded", False) for n in members)
            sub = menu.addMenu(f"{name.replace('&','&&')} ({len(members)})")
            choices[sub.addAction("Expand" if folded else "Collapse")] = (members, name, not folded)
            choices[sub.addAction("Ungroup")] = (members, "", False)
        button = self.action_strip.widgetForAction(self.card_actions.menuAction())
        pos = button.mapToGlobal(button.rect().bottomLeft()) if button and button.isVisible() else self.mapToGlobal(self.rect().center())
        result = menu.exec(pos)
        if result is create:
            name, ok = QInputDialog.getText(self, "New group", "Group name")
            if ok and name.strip():
                if name.strip() in groups:
                    self.win.toast("That group name is already in use.")
                else:
                    self._set_group(selected, name.strip())
        elif result in choices:
            self._set_group(*choices[result])
        menu.deleteLater()

    def _card_options(self):
        button = self.action_strip.widgetForAction(self.card_actions.menuAction())
        where = button.mapToGlobal(button.rect().bottomLeft()) if button and button.isVisible() else self.mapToGlobal(self.rect().center())
        self._on_card(lambda card: self._card_menu(card, where))

    # ---------- floating toolbar (left, like the reference)
    def _build_bar(self):
        self.bar = QFrame(self)
        self.bar.setObjectName("nodeBar")
        lay = QHBoxLayout(self.bar)
        lay.setContentsMargins(6, 8, 6, 8)
        lay.setSpacing(4)
        self._bar_btns = []

        def btn(icon, tip, fn, check=False):
            b = QToolButton()
            b.setToolTip(tip)
            b.setCheckable(check)
            b.setFixedSize(30, 30)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False: fn())
            lay.addWidget(b)
            self._bar_btns.append((b, icon))
            return b
        self.add_btn = btn("import", "Quick add", self._add_menu)
        btn("back","Undo · Ctrl+Z",self.undo)
        btn("forward","Redo · Ctrl+Y",self.redo)
        self.hand_btn = btn("compass", "Move the canvas (or use the middle mouse button)", self._toggle_hand, True)
        self.snap_btn = btn("ruler", "Snap nodes and sizes to the grid (G)", self._toggle_snap, True)
        self.snap_btn.setChecked(True)
        btn("results", "Fit everything on screen", self.fit_all)
        btn("layers", "Tidy up: line the cards up in columns by how they are connected", self.tidy)
        self._flow = QTimer(self)
        self._flow.timeout.connect(self._flow_tick)
        self._flow.start(60)
        self.restyle()

    def show_howto(self):
        import howto_dialog
        howto_dialog.open_howto(self.window())

    def _use_gpu_viewport(self):
        """Draws the workspace on the graphics card (an OpenGL viewport with 4x smoothing). Falls back to the normal drawing if the card or driver will not do it. Switch off with the Go menu if it ever misbehaves."""
        try:
            import mot_studio_render as M
            if not M.SETTINGS.get("gpu_canvas", True):
                return False
            from PySide6.QtGui import QGuiApplication, QSurfaceFormat
            if QGuiApplication.platformName() in ("offscreen", "minimal"):
                return False
            from PySide6.QtOpenGLWidgets import QOpenGLWidget
            fmt = QSurfaceFormat()
            fmt.setSamples(4)
            fmt.setSwapInterval(1)
            vp = QOpenGLWidget()
            vp.setFormat(fmt)
            self.setViewport(vp)
            return True
        except Exception:
            return False

    def boost(self):
        """Called while the view moves (zoom, pan, dragging a card): drawing drops the smoothing until the movement stops."""
        if self._fast_t is None:
            return
        if not self._fast:
            self._fast = True
        self._fast_t.start(160)

    def _slow_down(self):
        self._fast = False
        self.viewport().update()

    def scrollContentsBy(self, dx, dy):
        self.boost()
        super().scrollContentsBy(dx, dy)

    def _flow_tick(self):
        if hasattr(self, "_quick"):
            self._refresh_actions()
        if any(getattr(w.dst, "busy", False) for w in self.wires):
            if self._flow.interval() != 60:
                self._flow.setInterval(60)
            for w in self.wires:
                if getattr(w.dst, "busy", False):
                    w.update()
            for nd in self.nodes:
                if getattr(nd, "busy", False):
                    nd.update()
        elif self._flow.interval() != 600:
            self._flow.setInterval(600)                       # nothing running: the animation timer wakes the program ten times less often

    def restyle(self):
        c = pal()
        if getattr(self, "start", None) is not None:
            self.start.restyle()
        for w_ in getattr(self, "wires", []):
            w_.refresh()
        self.viewport().update()
        self.setBackgroundBrush(QBrush(QColor(c["bg"])))
        self.bar.setStyleSheet("QFrame#nodeBar{background:%s;border:1px solid %s;border-radius:14px;} QToolButton{background:transparent;border:none;border-radius:10px;}"
                               "QToolButton:hover{background:%s;} QToolButton:checked{background:%s;}" % (c["card"], c["edge"], c["edge"], accent()))
        if hasattr(self,"chrome"):
            self.chrome.theme(c,look.icon_pixmap)
        if hasattr(self, "action_strip"):
            self._style_actions()
            if hasattr(self,"nav"):
                self.nav.pin.setStyleSheet(self.shortcuts_bar.styleSheet())
        for b, ic in self._bar_btns:
            if ic in ("back","forward"):
                b.setText("↶" if ic=="back" else "↷")
                b.setStyleSheet("font-size:20px;color:"+c["sub"]+";")
                continue
            b.setIcon(QIcon(look.icon_pixmap(ic, "#c7cbd1" if not look.light() else "#211f1a", 20, 2)))
        for n in self.nodes:
            if isinstance(n, (GenNode, TextNode)):
                n.apply_theme()
        self.viewport().update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if hasattr(self, "action_strip"):
            self._place_properties()
            self.action_strip.setGeometry(0, 0, self.width(), 44)
            self.action_strip.raise_()
        self.bar.adjustSize()
        self.bar.move(self.viewportMargins().left() + 8, 48)
        area = self.viewport().geometry()
        self.hint.setGeometry(area.x(),area.y(),area.width(),max(40,area.height()-12))
        if getattr(self, "start", None) is not None:
            self.start.setVisible(not self.nodes)
            self.start.place()
        if getattr(self, "minimap", None) is not None:
            self.minimap.move(self.width() - self.viewportMargins().right() - self.minimap.width() - 16, self.height() - self.viewportMargins().bottom() - self.minimap.height() - 16)
            self.minimap.setVisible(len(self.nodes) >= 3 and not getattr(self, "cinema", False))
            self.minimap.raise_()
        self.credit_lab.adjustSize()
        self.credit_lab.move(self.width() - self.viewportMargins().right() - self.credit_lab.width() - 16, 50)
        self._update_total()

    def _add_menu(self):
        m = QMenu(self)
        m.addAction("Search nodes (Space)", self.spotlight)
        import card_icons
        card_icons.menu_action(m, self)
        m.addAction(QIcon(entry_tile("Room viewer", 28)), "MOT Forge (3D)...", lambda: _open_studio(self.window()))
        m.addSeparator()
        m.addAction("Upload picture...", self.add_images_dialog)
        m.addAction("Paste picture (Ctrl+V)", self.paste)
        c = self._view_center()
        for lab, fn in tuple((t, lambda k=k: self.add_tool(k, c)) for k, t, _s, _i in EXTRA_ENTRIES) + (("Image generator", lambda: self.add_tool("gen", c)), ("Image upscaler", lambda: self.add_tool("upscale", c)),
                        ("Camera angles", lambda: self.add_tool("camera", c)), ("Assistant", lambda: self.add_tool("assistant", c)),
                        ("Text", lambda: self.add_text(c)), ("List (one prompt per line)", lambda: self.add_text(c, "list")), ("Sticky note", lambda: self.add_text(c, "note"))):
            m.addAction(QIcon(entry_tile(lab.split(" (")[0], 28)), lab, fn)
        b = self.add_btn
        m.exec(b.mapToGlobal(b.rect().topRight()))

    def contextMenuEvent(self, e):
        if getattr(self, "_knife", False):
            self.knife_on(False)
            return
        pos = self.mapToScene(e.pos())
        it = self.itemAt(e.pos())
        if isinstance(it, Wire):
            self.scene().clearSelection()
            it.setSelected(True)
            m = QMenu(self)
            m.addAction("Delete connection", self.delete_selected)
            m.exec(e.globalPos())
            m.deleteLater()
            return
        while it is not None and not isinstance(it, Node):
            it = it.parentItem()
        if isinstance(it, Node):
            if not it.isSelected():
                self.scene().clearSelection()
                it.setSelected(True)
            self._card_menu(it, e.globalPos())
        else:
            self.spotlight(pos)

    def _card_menu(self, it, where):
        m = QMenu(self)
        edit, create, review = (QMenu(title, m) for title in ("Edit", "Create", "Review"))
        if isinstance(it, GenNode):
            if hasattr(it,"scene_btn") and not it.busy:
                import scene_lock_ui
                review.addAction("MOT Scene Lock…", lambda checked=False,n=it: scene_lock_ui.open_editor(self,n))
            m.addAction("Stop" if it.busy else "Run", lambda checked=False, n=it: self.run_or_stop(n))
            create.addAction("Run from this node (and everything after it)", lambda checked=False, n=it: self.run_from(n))
            if it.kind == "gen" and not it.busy:
                def _broll(checked=False, n=it):
                    import broll
                    broll.open_dialog(self, n)
                create.addAction("B-roll shots from the connected picture...", _broll)
            if len(getattr(it, "history", []) or []) > 1 and getattr(it, "hi", 0) > 0 and not it.is_video:
                review.addAction("Show what the last edit changed (pink)", lambda checked=False, n=it: self.show_changes(n))
        if it.path and getattr(it, "out_type", "") in ("image", "video"):
            edit.addAction("Edit this picture further (markup)..." if not getattr(it, "is_video", False) else "Edit the last frame further (markup)...", lambda checked=False, n=it: n.edit_further())
        if it.path:
            if it.is_video:
                import inline_player
                m.addAction("Play here", lambda checked=False, n=it: inline_player.toggle(n, n.path))
                m.addAction("Open full size", lambda checked=False, n=it: self.open_video_full(n))
                if self.input_media(it, "video"):
                    review.addAction("Compare with the connected video (divider)", lambda checked=False, n=it: self.open_video_full(n, True))
                review.addAction("Open in my video player", lambda checked=False, n=it: QDesktopServices.openUrl(QUrl.fromLocalFile(n.path)))
            else:
                m.addAction("Open preview", lambda checked=False, n=it: self.preview(n.path))
            if it.out_type == "image" and not it.is_video and not getattr(it, "depth", False):
                import scene_lock_ui
                create.addAction("Detail shot…", lambda checked=False,n=it: scene_lock_ui.detail(self,n))
                import pano_ui
                create.addAction("Create 360° experience…",lambda checked=False,n=it:pano_ui.show(self,n))
                angles = create.addMenu("New angle")
                import howto_dialog
                review.addAction("How to use Scene Memory…",lambda checked=False:howto_dialog.open_howto(self,howto_dialog.FIRST_SCENE))
                for exterior,label in enumerate(("Interior","Exterior")):
                    angles.addAction(label,lambda checked=False,n=it,out=exterior: scene_lock_ui.angle(self,n,out))
                action = create.addAction("Create depth map", lambda checked=False, n=it: self.create_depth_map(n))
                action.setEnabled(not getattr(it, "_making_depth", False))
                action.setToolTip("Estimate depth locally from a picture or CAD view. White is near, black is far.")
            m.addAction("Download...", self.save_selected)
            if it.is_video:
                if getattr(it, "poster", ""):
                    create.addAction("Use the last frame as a picture node", lambda checked=False, n=it: self._frame_node(n))
            else:
                edit.addAction("Mark up in the Render page", lambda checked=False, n=it: self._markup(n))
                if isinstance(it, ImageNode):
                    edit.addAction("Mark up this picture (select objects, say what to change)...", lambda checked=False, n=it: self.draw_on(n))
                    edit.addAction("Draw on this picture (pens, text, stamps)...", lambda checked=False, n=it: self.draw_pens(n))
                    if getattr(it, "orig_path", ""):
                        edit.addAction("Remove my drawing (back to the original)", lambda checked=False, n=it: self.undraw(n))
        if isinstance(it, GenNode) and it.kind in ("gen", "video", "upscale", "camera"):
            edit.addAction("Reset this card to its start settings", lambda checked=False, n=it: n.reset_card())
        m.addAction("Duplicate\tCtrl+D", self.duplicate_selected)
        tm = edit.addMenu("Colour tag")
        for k_, (nm_, col_) in (("", ("None", "#6b7179")),) + tuple(TAGS.items()):
            a_ = tm.addAction(("\u25cf  " if k_ else "\u25cb  ") + nm_)
            a_.triggered.connect(lambda _=False, k=k_: self.set_tag(k))
        m.addAction("Delete", self.delete_selected)
        if isinstance(it, GenNode) and it.history:
            edit.addAction("Reset (clear its results)", lambda checked=False, n=it: self.reset_node(n))
        for group in (edit, create, review):
            if not group.isEmpty():
                m.addMenu(group)
        m.addSeparator()
        import card_icons
        card_icons.menu_action(m, self)
        for h in MENU_HOOKS:
            try:
                h(self, m, it)
            except Exception:
                pass
        m.exec(where)
        m.deleteLater()

    def reset_node(self, n):
        n.history, n.hi, n.pix, n.path = [], -1, None, ""
        n.update()
        self.touch()

    def _entries(self, pos):
        return [("Image generator", "Makes pictures from a prompt and reference pictures", ("image", "text"), lambda: self.add_tool("gen", pos)),
                ("Image upscaler", "Makes a picture bigger and sharper (cloud)", ("image",), lambda: self.add_tool("upscale", pos)),
                ("Camera angles", "Shows the same scene from another camera position", ("image",), lambda: self.add_tool("camera", pos)),
                ("Assistant", "Writes or refines prompts, describes pictures", ("image", "text"), lambda: self.add_tool("assistant", pos)),
                *[(t, sub, ins, lambda k=k: self.add_tool(k, pos)) for k, t, sub, ins in EXTRA_ENTRIES],
                ("Text", "A prompt or note that feeds generators", (), lambda: self.add_text(pos)),
                ("List", "One prompt per line: one picture per line", (), lambda: self.add_text(pos, "list")),
                ("Sticky note", "A note on the canvas", (), lambda: self.add_text(pos, "note")),
                ("Upload picture", "Add pictures from your computer", (), lambda: self.add_images_dialog(pos)),
                ("Capture screen", "Grab the ArchiCAD window or the whole screen as a picture", (), lambda: self.capture_screen()),
                ("Capture area", "Drag over the part of the screen you want (size and shape can be set)", (), lambda: self.capture_area()),
                ("Upload video", "A video file as a reference for the video generator", (), lambda: self.add_media_dialog("vfile", pos)),
                ("Upload audio", "A sound or music file as a reference for the video generator", (), lambda: self.add_media_dialog("afile", pos)),
                ("Media (my renders)", "Pick from the pictures you already made", (), lambda: self.add_images_dialog(pos, self.win.outputs_dir())),
                ("Paste picture", "Paste the picture on the clipboard", (), lambda: self.paste(pos))]

    def spotlight(self, pos=None, src=None):
        """Press Space on the canvas: type to search the nodes, Enter places one. Dropping a wire on empty canvas opens it filtered to nodes that fit."""
        if pos is None:
            vp = self.viewport()
            cp = vp.mapFromGlobal(self.cursor().pos())
            pos = self.mapToScene(cp) if vp.rect().contains(cp) else self._view_center()
        d = QDialog(self, Qt.WindowType.Popup)
        d.setObjectName("spot")
        v = QVBoxLayout(d)
        v.setContentsMargins(10, 10, 10, 10)
        ed = QLineEdit()
        ed.setPlaceholderText("Search nodes...")
        lst = QListWidget()
        lst.setItemDelegate(EntryDelegate(lst))
        lst.setMouseTracking(True)
        v.addWidget(ed)
        v.addWidget(lst)
        for t, sub, ins, fn in self._entries(pos):
            if src is not None and src.out_type not in ins:
                continue
            it = QListWidgetItem("%s   -   %s   -   %s" % (t, entry_style(t)[1], sub))
            it.setData(Qt.ItemDataRole.UserRole, fn)
            it.setData(Qt.ItemDataRole.UserRole + 1, t)
            it.setToolTip(sub)
            lst.addItem(it)
        lst.setCurrentRow(0)

        def flt(txt):
            first = None
            for i in range(lst.count()):
                hide = txt.lower() not in lst.item(i).text().lower()
                lst.item(i).setHidden(hide)
                if not hide and first is None:
                    first = i
            if first is not None:
                lst.setCurrentRow(first)

        def go(*_):
            it = lst.currentItem()
            if it is not None and not it.isHidden():
                d.accept()
                n = it.data(Qt.ItemDataRole.UserRole)()
                if src is not None and isinstance(n, Node):
                    n.setPos(pos - QPointF(0, 26))
                    self.connect_nodes(src, n)
        ed.textChanged.connect(flt)
        ed.returnPressed.connect(go)
        lst.itemActivated.connect(lambda _it: go())
        d.resize(340, 420)
        d.move(self.mapToGlobal(self.mapFromScene(pos)) - QPointF(20, 20).toPoint() if pos is not None and src is None else self.mapToGlobal(self.rect().center()) - QPointF(170, 210).toPoint())
        ed.setFocus()
        d.exec()

    def preview(self, path, items=None):
        """Full size viewer. Pictures open in the viewer with Fit / 100% and the arrow keys, which flip between the picture and the ones it came from (to compare)."""
        if path.lower().endswith((".mp4", ".mov", ".webm", ".m4v")):
            import video_viewer
            video_viewer.open_full(path, self.window())
            return
        its = [(l, p) for l, p in (items or [(os.path.basename(path), path)]) if p and os.path.exists(p)]
        if not its:
            return
        import node_vedit
        node_vedit.full_view(self.window(), its, 0)

    def input_media(self, n, kind):
        """Paths of the connected pictures or videos that feed this card, with their card titles."""
        return [(x.title, x.path) for x in self.inputs_of(n) if x.out_type == kind and x.path and os.path.exists(x.path)]

    def preview_node(self, n):
        """Double-click on a result: the viewer, with what went into it one arrow key away."""
        ins = self.input_media(n, "image")
        self.preview(n.path, [("This result", n.path)] + [("Input: " + t, p) for t, p in ins if p != n.path])

    def open_video_full(self, n, compare=False):
        import video_viewer
        src = self.input_media(n, "video")
        video_viewer.open_full(n.path, self.window(), other=src[0][1] if (compare and src) else None, names=("New", "Original"))

    def draw_on(self, n):
        """Mark up a picture card: point (SAM 3 selects the whole object), circle, draw, say what to change. The marked copy replaces the card's picture (the original is kept); whatever generator it is connected to gets the clean original, the marked copy and the numbered instructions."""
        import node_mark
        src = getattr(n, "orig_path", "") or n.path
        try:
            d = node_mark.MarkDialog(self.win, QImage(src), list(getattr(n, "pic_marks", None) or []), canvas=self, img_path=src, gen_models=self.win.model_names())
        except Exception:
            return self.draw_pens(n)
        if not d.exec():
            return
        if not d.marks:
            self.undraw(n)
            if getattr(d, "gen_model", ""):
                self.generate_from(n, d.gen_model)
            return
        if getattr(d, "gen_model", ""):                                   # Apply: the edit runs in a Mark & Edit card, where it can be carried on again and again (move it, turn it, flip it...)
            try:
                return self.apply_in_mark_node(n, src, d.marks, d.gen_model)
            except Exception:
                pass
        out = os.path.join(self.win.outputs_dir(), "%s_marked_%d.png" % (os.path.splitext(os.path.basename(src))[0][:40], int(time.time())))
        node_mark.marked_image(QImage(src), d.marks).save(out, "PNG")
        n.orig_path = src
        n.pic_marks = list(d.marks)
        n.mark_legend = node_mark.mark_legend_lines(d.marks)
        n.set_picture(out)
        n.update()
        self.touch()
        if getattr(d, "gen_model", ""):
            self.generate_from(n, d.gen_model)
            return
        try:
            self.win.toast("%d mark%s on the picture. Connect it to a generator and press Generate." % (len(d.marks), "" if len(d.marks) == 1 else "s"))
        except Exception:
            pass

    def apply_in_mark_node(self, n, src, marks, model):
        """The marks made on a picture card are applied by a Mark & Edit card next to it (made if there is none yet). The picture card keeps its original; the Mark & Edit card keeps the result, and its 'Edit this result' button carries on from it."""
        mk = next((w.dst for w in self.wires if w.src is n and getattr(w.dst, "kind", "") == "mark"), None)
        if mk is None:
            mk = self.add_tool("mark", n.pos() + QPointF(n.w + 160, 0))
            self.connect_nodes(n, mk)
        mk.loop_src = src if (getattr(n, "orig_path", "") and os.path.exists(src)) else ""
        try:
            mk.orig_btn.setVisible(bool(mk.loop_src))
        except Exception:
            pass
        mk.marks = [dict(m) for m in marks]
        mk.fill_models(self.win.model_names(), model)
        try:
            qi = QImage(src)
            mp = qi.width() * qi.height() / 1e6
            tiers = {"0.5K": 0.25, "1K": 1.0, "1.5K": 2.0, "2K": 4.0, "3K": 9.0, "4K": 16.0}
            if hasattr(mk, "tier"):
                best = min((t for t in tiers if mk.tier.findText(t) >= 0), key=lambda t: abs(tiers[t] - mp), default="")
                if best:
                    mk.tier.setCurrentIndex(mk.tier.findText(best))
        except Exception:
            pass
        self.touch()
        QTimer.singleShot(250, lambda: self.run_node(mk))

    def generate_from(self, n, model):
        """Sends a picture card to an Image Generator (the one it is already connected to, or a new one next to it) with this model, and generates."""
        g = next((w.dst for w in self.wires if w.src is n and getattr(w.dst, "kind", "") == "gen"), None)
        if g is None:
            g = self.add_tool("gen", n.pos() + QPointF(n.w + 160, 0))
            self.connect_nodes(n, g)
        g.fill_models(self.win.model_names(), model)
        try:                                                  # the edit keeps the picture's own resolution (the size you were working at), not the card's default
            qi = QImage(getattr(n, "orig_path", "") or n.path)
            mp = qi.width() * qi.height() / 1e6
            tiers = {"0.5K": 0.25, "1K": 1.0, "1.5K": 2.0, "2K": 4.0, "3K": 9.0, "4K": 16.0}
            best = min((t for t in tiers if g.tier.findText(t) >= 0), key=lambda t: abs(tiers[t] - mp), default="")
            if best:
                g.tier.setCurrentIndex(g.tier.findText(best))
        except Exception:
            pass
        self.touch()
        QTimer.singleShot(250, lambda: self.run_node(g))

    def draw_pens(self, n):
        """The older drawing window (pens, text, stamps)."""
        import markup_dialog
        src = getattr(n, "orig_path", "") or n.path
        dlg = markup_dialog.MarkupDialog(self.win, n.path, gen_models=self.win.model_names())
        if not dlg.exec() or dlg.result_image is None:
            return
        out = os.path.join(self.win.outputs_dir(), "%s_marked_%d.png" % (os.path.splitext(os.path.basename(src))[0][:40], int(time.time())))
        dlg.result_image.save(out, "PNG")
        n.orig_path = src
        n.pic_marks = []
        n.mark_legend = list(getattr(n, "mark_legend", ()) or ()) + list(dlg.legend)
        n.set_picture(out)
        n.update()
        self.touch()
        if getattr(dlg, "gen_model", ""):
            self.generate_from(n, dlg.gen_model)

    def undraw(self, n):
        if getattr(n, "orig_path", "") and os.path.exists(n.orig_path):
            n.set_picture(n.orig_path)
            n.orig_path = ""
            n.mark_legend = ()
            n.pic_marks = []
            n.update()
            self.touch()

    def _markup(self, n):
        self.win.load_path(n.path)
        self.win.show_page(self.win.render_page)

    # ---------- adding
    def _view_center(self):
        return self.mapToScene(self.viewport().rect().center()) - QPointF(150, 100)

    def _new_id(self):
        n = self._next
        self._next += 1
        return n

    def _register(self, n, pos):
        if isinstance(n, GenNode) and n.kind not in ("timeline", "vedit", "video"):
            n.fit_rows()                                       # a card whose options need more room than planned grows instead of squeezing them
        if isinstance(n, GenNode):
            n.gw.layout().activate()
            n.MIN_W = max(n.MIN_W, n.gw.layout().minimumSize().width() + 2)      # the controls never get narrower than they need: nothing sticks out of the card
            if n.w < n.MIN_W:
                n.apply_size(n.MIN_W, n.h, False)
        n.setPos(pos)
        self.scene().addItem(n)
        self.nodes.append(n)
        if not self._loading:
            self._pop(n)
        self.hint.hide()
        if getattr(self, "start", None) is not None:
            self.start.hide()
        self.touch()
        return n

    def add_image(self, path, pos, nid=None, title=None):
        n = ImageNode(self, nid or self._new_id(), title or os.path.splitext(os.path.basename(path))[0])
        if not n.set_picture(path):
            return None
        return self._register(n, pos)

    TOOLS = {"gen": (GenNode, "Image Generator"), "upscale": (UpscaleNode, "Image Upscaler"), "camera": (CameraNode, "Camera Angles"), "assistant": (AssistantNode, "Assistant")}

    def add_tool(self, kind, pos, nid=None, title=None):
        cls, base = self.TOOLS[kind]
        nid = nid or self._new_id()
        n = cls(self, nid, title or "%s #%d" % (base, sum(isinstance(x, cls) and x.kind == kind for x in self.nodes) + 1))
        n.fill_models(self.win.model_names(), "")
        if nid is None and not self._loading:
            self._apply_remembered(n)                          # a new card starts with the options you used last
        return self._register(n, pos)

    def add_gen(self, pos, nid=None, title=None):
        return self.add_tool("gen", pos, nid, title)

    def add_text(self, pos, mode="text", nid=None, title=None):
        if mode is True:
            mode = "list"
        elif mode is False:
            mode = "text"
        nid = nid or self._new_id()
        n = TextNode(self, nid, title or {"list": "List", "note": "Sticky note"}.get(mode, "Text"), mode)
        return self._register(n, pos)

    def add_images_dialog(self, pos=None, folder=None):
        fs, _ = QFileDialog.getOpenFileNames(self, "Add pictures", folder or os.path.expanduser("~"), "Pictures (*.png *.jpg *.jpeg *.webp *.bmp)")
        p = pos or self._view_center()
        for i, f in enumerate(fs):
            self.add_image(f, p + QPointF(40 * i, 40 * i))

    def paste(self, pos=None):
        md = QApplication.clipboard().mimeData()
        img = QImage()
        if md.hasImage():
            img = QImage(md.imageData())
        elif md.hasUrls():
            for u in md.urls():
                if u.isLocalFile() and self.add_image(u.toLocalFile(), pos or self._view_center()):
                    return True
        if img.isNull():
            return False
        self.add_image(self._store_image(img), pos or self._view_center())
        return True

    def _store_image(self, img):
        d = os.path.join(os.path.dirname(self.store), "node_images")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "pasted_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
        n = 1
        while os.path.exists(p):
            n += 1
            p = p.replace(".png", "_%d.png" % n)
        img.save(p, "PNG")
        return p

    # ---------- wiring
    def inputs_of(self, g):
        order = {t: k for k, t in enumerate(g.PORT_ORDER)} if hasattr(g, "PORT_ORDER") else {}
        ws = [w for w in self.wires if w.dst is g]
        ws.sort(key=lambda w: (order.get(w.src.out_type, 9), getattr(w, "slot", 0)))          # slot order: a picture put in slot 2 stays picture 2
        return [w.src for w in ws]

    def _upstream(self, n, seen=None):
        seen = seen if seen is not None else set()
        for w in self.wires:
            if w.dst is n and w.src not in seen:
                seen.add(w.src)
                self._upstream(w.src, seen)
        return seen

    def connect_nodes(self, src, dst, slot=None):
        """Ports only join matching types (image purple, text blue); no loops; a single-input node replaces its old source. Dropped on a numbered port, the new picture REPLACES what was in that slot; otherwise it takes the lowest empty slot."""
        if src is dst or not src.has_out or src.out_type not in dst.in_types or not dst.port_enabled(src.out_type):
            return None
        same = [w for w in self.wires if w.src is src and w.dst is dst]
        if same:
            if slot is None or getattr(same[0], "slot", 0) == slot:
                return None
            self._drop_wire(same[0])                           # the same picture dragged to another slot: it moves there
        if slot is not None:
            for w in [w for w in dst.wires_in(src.out_type) if getattr(w, "slot", 0) == slot]:
                self._drop_wire(w)
        if src in self._downstream(dst):
            return None                                       # a loop
        if dst.single_input:
            for w in [w for w in self.wires if w.dst is dst]:
                self._drop_wire(w)
        w = Wire(src, dst, slot)
        if not getattr(self, "_loading", False):              # wired again by hand: the old connection that could not be restored is settled
            here = {n.nid: n for n in self.nodes}
            self._forget_lost(lambda a, b: b == dst.nid and (a not in here or here[a].out_type == src.out_type))
        if getattr(src, "folded", False) or getattr(dst, "folded", False):
            w.hide()
        self.scene().addItem(w)
        self.wires.append(w)
        if isinstance(dst, GenNode):
            dst.inputs_changed()
        self.touch()
        return w

    def _downstream(self, n, seen=None):
        seen = seen if seen is not None else set()
        for w in self.wires:
            if w.src is n and w.dst not in seen:
                seen.add(w.dst)
                self._downstream(w.dst, seen)
        return seen

    def _forget_lost(self, gone):
        """Drops saved connections that could not be restored, where gone(source id, target id) says so (they otherwise block the card for ever)."""
        pairs = list(getattr(self, "_lost_wires", []))
        slots = list(getattr(self, "_lost_slots", []))
        slots += [None] * (len(pairs) - len(slots))
        keep = [(p, s) for p, s in zip(pairs, slots) if not gone(p[0], p[1])]
        if len(keep) != len(pairs):
            self._lost_wires, self._lost_slots = [p for p, _ in keep], [s for _, s in keep]

    def delete_selected(self):
        for it in list(self.scene().selectedItems()):
            if isinstance(it, Wire):
                self._drop_wire(it)
        for it in list(self.scene().selectedItems()):
            if isinstance(it, Node):
                for w in list(it.wires):
                    self._drop_wire(w)
                self.nodes.remove(it)
                self.scene().removeItem(it)
                self._forget_lost(lambda a, b, nid=it.nid: nid in (a, b))
        self.hint.setVisible(not self.nodes)
        if getattr(self, "start", None) is not None:
            self.start.setVisible(not self.nodes)
            self.start.place()
        self.touch()

    def _drop_wire(self, w):
        w.detach()
        if w in self.wires:
            self.wires.remove(w)
        self.scene().removeItem(w)
        if isinstance(w.dst, GenNode):
            w.dst.inputs_changed()

    def save_selected(self):
        sel = [n for n in self.scene().selectedItems() if isinstance(n, Node) and n.path]
        if not sel:
            return
        if sel[0].is_video:
            p, _ = QFileDialog.getSaveFileName(self, "Save video", os.path.join(os.path.expanduser("~"), "Videos", os.path.basename(sel[0].path)), "MP4 video (*.mp4)")
            if p:
                shutil.copyfile(sel[0].path, p)
            return
        p, _ = QFileDialog.getSaveFileName(self, "Save picture", os.path.join(os.path.expanduser("~"), "Pictures", os.path.basename(sel[0].path)), "PNG (*.png)")
        if p:
            QImage(sel[0].path).save(p, "PNG")

    def create_depth_map(self, source):
        import uuid
        from PySide6.QtWidgets import QProgressDialog, QMessageBox
        if getattr(source, "_making_depth", False):
            return
        path, store = source.path, self.store
        title = "Depth map · " + source.title
        output = os.path.join(os.path.dirname(store), "node_images", uuid.uuid4().hex + "_zdepth.png")

        def generate(progress):
            import node_dof
            os.makedirs(os.path.dirname(output), exist_ok=True)
            return node_dof.make_depth_pass(path, output, progress=progress, detail=2)

        dialog = QProgressDialog("Estimating depth locally…", "Hide", 0, 0, self)
        dialog.setWindowTitle("Create depth map")
        dialog.setMinimumDuration(0)
        dialog.show()
        source._making_depth = True
        worker = _Work(generate, self)

        def finish(result, error):
            dialog.close()
            dialog.deleteLater()
            source._making_depth = False
            if store != self.store or source not in self.nodes or source.path != path:
                return
            if not error and result:
                pos = source.pos() + QPointF(source.w + 60, 0)
                for _ in range(12):
                    if not any(isinstance(x, Node) for x in self.scene().items(QRectF(pos.x(), pos.y(), 320, 320))):
                        break
                    pos += QPointF(0, 360)
                card = self.add_image(result, pos, title=title)
                if card:
                    card.site = card.depth = True
                    card.setToolTip("Estimated depth · white is near, black is far. Connect to Image Generator as a reference.")
                    self.scene().clearSelection()
                    card.setSelected(True)
                    self.touch()
                    self.ensureVisible(card)
                    return
            QMessageBox.warning(self, "Create depth map", error or "Could not load the depth map.")

        worker.progress.connect(dialog.setLabelText)
        worker.done.connect(finish)
        worker.finished.connect(worker.deleteLater)
        self._threads.append(worker)
        worker.start()

    def _frame_node(self, n):
        """Chain clips: the picture node made here can feed the start frame of the next video."""
        c = self.add_image(n.poster, n.pos() + QPointF(n.w + 60, n.h + 30), None, n.title + " last frame")
        if c:
            self.scene().clearSelection()
            c.setSelected(True)

    # ---------- view
    def tidy(self):
        """Lines every card up in columns by how far it is from the start of the workflow, then slides them there."""
        if not self.nodes or any(getattr(x, "busy", False) for x in self.nodes):
            return
        ins = {x: [w.src for w in self.wires if w.dst is x] for x in self.nodes}
        depth = {}

        def dep(x, seen=()):
            if x in depth:
                return depth[x]
            if x in seen:
                return 0
            depth[x] = 0 if not ins[x] else 1 + max(dep(s, seen + (x,)) for s in ins[x] if s in ins)
            return depth[x]
        for x in self.nodes:
            dep(x)
        cols = {}
        for x in sorted(self.nodes, key=lambda x: (depth[x], x.pos().y())):
            cols.setdefault(depth[x], []).append(x)
        gx = int(min(x.pos().x() for x in self.nodes) // 28) * 28
        gy = int(min(x.pos().y() for x in self.nodes) // 28) * 28
        target, cx = {}, gx
        for k in sorted(cols):
            cy, sub_w = gy, 0
            for x in cols[k]:
                if cy > gy and cy + x.h > gy + 1500:                  # a tall column wraps into a second one beside it
                    cx += int((sub_w + 150) // 28 + 1) * 28
                    cy, sub_w = gy, 0
                target[x] = QPointF(cx, cy)
                sub_w = max(sub_w, x.w)
                cy += int((x.h + 70) // 28 + 1) * 28
            cx += int((sub_w + 150) // 28 + 1) * 28
        start = {x: QPointF(x.pos()) for x in self.nodes}
        an = QVariantAnimation(self)
        an.setDuration(320)
        an.setStartValue(0.0)
        an.setEndValue(1.0)
        an.setEasingCurve(QEasingCurve.Type.InOutCubic)

        def step(v):
            for x in self.nodes:
                if x in target:
                    s, t = start[x], target[x]
                    x.setPos(s + (t - s) * v)
            for w_ in self.wires:
                w_.refresh()

        def done():
            self.touch()
            self.fit_all()
        an.valueChanged.connect(step)
        an.finished.connect(done)
        self._tidy_anim = an
        an.start()

    def compare_selected(self):
        import node_extras
        sel = [x for x in self.scene().selectedItems() if isinstance(x, Node)]
        if not sel:
            self.win.toast("Select two pictures, or one result, then press Compare.")
            return
        pair = node_extras.compare_pair(self, sel[0])
        if pair:
            a, b = pair
            compare_window(node_extras.CompareDialog, self, a.path, b.path, a.title, b.title)
        else:
            self.win.toast("Select two images or a result with an input image.")

    def set_tag(self, key):
        for x in self.nodes:
            if x.isSelected():
                x.tag = key if key in TAGS else ""
                x.update()
        self.touch()

    def _pop(self, n):
        """A new card fades in instead of snapping into place."""
        try:
            an = QVariantAnimation(n.scene() or self)
            an.setDuration(200)
            an.setStartValue(0.0)
            an.setEndValue(1.0)
            n.setOpacity(0.0)
            an.valueChanged.connect(lambda v, n=n: n.setOpacity(0.0 if getattr(n, "folded", False) else float(v)))
            an.finished.connect(lambda n=n: n.setOpacity(0.0 if getattr(n, "folded", False) else 1.0))
            n._pop_anim = an
            an.start()
        except Exception:
            n.setOpacity(1.0)

    def fit_all(self):
        self._focus_cards(False)

    def event(self, event):
        if (event.type() == QEvent.KeyPress and event.key() == Qt.Key_Tab
                and not event.modifiers() and self.hasFocus() and not self._typing()):
            if not event.isAutoRepeat():
                self._toggle_cinema()
            return True
        return super().event(event)

    def _clamp_zoom(self):
        s = self.transform().m11()
        if s > 1.0:
            self.resetTransform()
            self.centerOn(self.scene().itemsBoundingRect().center())

    def wheelEvent(self, e):
        dy = e.angleDelta().y() or e.pixelDelta().y()
        if not dy:
            return
        if hasattr(self,"nav"):
            now=time.monotonic()
            if now-getattr(self,"_wheel_time",0)>.35:
                self.nav.remember()
            self.nav.anim.stop()
            self._wheel_time=now
            self._save_t.start(700)
        s0 = self.transform().m11()
        k = 1.15 ** max(-3.0, min(3.0, dy / 120.0))
        s1 = max(0.05, min(3.0, s0 * k))                 # always allowed to move back toward the middle range, never stuck at a limit
        self.boost()
        if abs(s1 - s0) > 1e-6:
            self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
            self.scale(s1 / s0, s1 / s0)

    def _toggle_snap(self):
        self.snap = self.snap_btn.isChecked()

    def _toggle_hand(self):
        self._hand = self.hand_btn.isChecked()
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag if self._hand else QGraphicsView.DragMode.RubberBandDrag)

    def drawBackground(self, p, rect):
        c = pal()
        p.fillRect(rect, QColor(c["bg"]))
        if not look.light() and not look.graphite():
            # soft light that stays with the window (not with the canvas): warm glow high up, darker low corners
            vw, vh = self.viewport().width(), self.viewport().height()
            key = (vw, vh, str(look.theme()), look.light())
            if getattr(self, "_glow_key", None) != key:                # painted once per window size: redrawing four big gradients on every scroll step was the lag
                pm = QPixmap(max(1, vw), max(1, vh))
                q = QPainter(pm)
                lg = QLinearGradient(0, 0, 0, vh)
                lg.setColorAt(0.0, look.tc("#201d16"))
                lg.setColorAt(0.55, look.tc("#181610"))
                lg.setColorAt(1.0, look.tc("#11100c"))
                q.fillRect(0, 0, vw, vh, lg)
                g1 = QRadialGradient(vw * 0.5, vh * 0.12, max(vw, vh) * 0.62)
                g1.setColorAt(0.0, look.tc((179, 154, 85, 32)))
                g1.setColorAt(1.0, look.tc((179, 154, 85, 0)))
                q.fillRect(0, 0, vw, vh, g1)
                g2 = QRadialGradient(vw * 0.92, vh * 0.98, max(vw, vh) * 0.5)
                g2.setColorAt(0.0, look.tc((120, 98, 48, 22)))
                g2.setColorAt(1.0, look.tc((120, 98, 48, 0)))
                q.fillRect(0, 0, vw, vh, g2)
                vg = QRadialGradient(vw * 0.5, vh * 0.5, max(vw, vh) * 0.78)
                vg.setColorAt(0.55, QColor(0, 0, 0, 0))
                vg.setColorAt(1.0, QColor(0, 0, 0, 120))
                q.fillRect(0, 0, vw, vh, vg)
                q.end()
                self._glow_pm, self._glow_key = pm, key
            p.save()
            p.resetTransform()
            p.drawPixmap(0, 0, self._glow_pm)
            p.restore()
        gs = look.grid_style()
        if gs == "plain" or self.transform().m11() < 0.35 or self._fast:
            return
        g = 28
        x0, y0 = int(rect.left() // g) * g, int(rect.top() // g) * g
        if gs in ("lines", "blueprint"):
            if gs == "blueprint":
                p.fillRect(rect, QColor(28, 64, 118, 70) if not look.light() else QColor(120, 160, 220, 60))
                lc_minor, lc_major = QColor(110, 170, 240, 34), QColor(130, 190, 255, 90)
            elif look.light():
                lc_minor, lc_major = QColor(0, 0, 0, 14), QColor(0, 0, 0, 36)
            else:
                lc_minor, lc_major = QColor(255, 255, 255, 12), look.tc((179, 154, 85, 60))
            mn, mj = [], []
            for x in range(x0, int(rect.right()) + g, g):
                (mj if (x // g) % 5 == 0 else mn).append(QLineF(x, rect.top(), x, rect.bottom()))
            for y in range(y0, int(rect.bottom()) + g, g):
                (mj if (y // g) % 5 == 0 else mn).append(QLineF(rect.left(), y, rect.right(), y))
            if self.transform().m11() >= 0.55:
                p.setPen(QPen(lc_minor, 0))
                p.drawLines(mn)
            p.setPen(QPen(lc_major, 0))
            p.drawLines(mj)
            return
        minor, major = [], []
        for x in range(x0, int(rect.right()) + g, g):
            for y in range(y0, int(rect.bottom()) + g, g):
                (major if (x // g) % 5 == 0 and (y // g) % 5 == 0 else minor).append(QPointF(x, y))
        p.setPen(QPen(QColor(c["dot"]), 2))
        p.drawPoints(minor)
        if major:
            p.setPen(QPen(look.tc((179, 154, 85, 120)) if not look.light() else QColor("#a9aeb8"), 3.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPoints(major)

    # ---------- mouse: wires, panning
    def drawForeground(self,p,rect):
        super().drawForeground(p,rect)
        if getattr(self,"solo_roots",None):
            import studio_start
            studio_start.shade(self,p,rect)
        if hasattr(self,"nav") and self.nav.guides:
            p.save()
            pen=QPen(QColor("#e5bd70"),1,Qt.DashLine)
            pen.setCosmetic(True)
            p.setPen(pen)
            for axis,value in self.nav.guides:
                if axis==0:
                    p.drawLine(QPointF(value,rect.top()),QPointF(value,rect.bottom()))
                else:
                    p.drawLine(QPointF(rect.left(),value),QPointF(rect.right(),value))
            p.restore()

    def _port_at(self, sp, out):
        self._hit_type = None
        self._hit_slot = None
        for n in reversed(self.nodes):
            if getattr(n, "folded", False):
                continue
            if out:
                pos = n.out_pos() if n.has_out else None
                if pos is not None and (pos - sp).manhattanLength() < PORT_HIT * 1.5:
                    return n
            elif n.has_in:
                for t, i in n.slot_list():
                    if (n.in_pos(t, i) - sp).manhattanLength() < PORT_HIT * 1.5:
                        self._hit_type = t
                        self._hit_slot = i
                        return n
        return None

    def mousePressEvent(self, e):
        sp = self.mapToScene(e.position().toPoint())
        if getattr(self, "_knife", False):
            if e.button() == Qt.MouseButton.LeftButton:
                self._knife_path = QPainterPath(sp)
                self._knife_item = QGraphicsPathItem()
                self._knife_item.setPen(QPen(QColor("#ff6b6b"), 2, Qt.PenStyle.DashLine))
                self._knife_item.setZValue(9)
                self.scene().addItem(self._knife_item)
            return
        if e.button() == Qt.MouseButton.MiddleButton or (e.button() == Qt.MouseButton.LeftButton and self._space):
            self._pan = e.position().toPoint()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if e.button() == Qt.MouseButton.LeftButton and not self._hand:
            if e.modifiers() == Qt.AltModifier:
                item = self.itemAt(e.position().toPoint())
                while item is not None and not isinstance(item, Node):
                    item = item.parentItem()
                if item is not None and not getattr(item, "busy", False):
                    self._copy_drag = (item, sp, e.position().toPoint())
                    self.setCursor(Qt.DragCopyCursor)
                    return
            n = self._port_at(sp, True)
            if n is not None:
                self._from = n
                self._tmp = QGraphicsPathItem()
                self._tmp.setPen(QPen(QColor(accent()), 2, Qt.PenStyle.DashLine))
                self._tmp.setZValue(5)
                self.scene().addItem(self._tmp)
                return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if getattr(self, "_copy_drag", None):
            return
        if getattr(self, "_knife_path", None) is not None:
            self._knife_path.lineTo(self.mapToScene(e.position().toPoint()))
            self._knife_item.setPath(self._knife_path)
            return
        if self._pan is not None:
            d = e.position().toPoint() - self._pan
            self._pan = e.position().toPoint()
            self.translate(0, 0)
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - d.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - d.y())
            return
        if self._tmp is not None:
            a, b = self._from.out_pos(), self.mapToScene(e.position().toPoint())
            d = max(50.0, abs(b.x() - a.x()) * 0.5)
            pth = QPainterPath(a)
            pth.cubicTo(a + QPointF(d, 0), b - QPointF(d, 0), b)
            self._tmp.setPath(pth)
            return
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if hasattr(self,"nav") and self.nav.guides:
            self.nav.guides.clear()
            self.viewport().update()
        if getattr(self, "_copy_drag", None):
            item, start, pixel = self._copy_drag
            self._copy_drag = None
            self.unsetCursor()
            end = e.position().toPoint()
            if (e.button() == Qt.LeftButton and item in self.nodes
                    and (end - pixel).manhattanLength() >= QApplication.startDragDistance()):
                self._copy_card(item, item.pos() + (self.mapToScene(end) - start))
            return
        if getattr(self, "_knife_path", None) is not None:
            self._knife_cut()
            return
        if self._pan is not None:
            self._pan = None
            self._save_t.start(700)
            self.setCursor(Qt.CursorShape.ArrowCursor)
            return
        if self._tmp is not None:
            sp = self.mapToScene(e.position().toPoint())
            self.scene().removeItem(self._tmp)
            self._tmp = None
            dst = self._port_at(sp, False)
            port_dst = dst
            src0 = self._from
            if dst is not None and self._hit_type and (self._hit_type != src0.out_type or not dst.port_enabled(self._hit_type)):
                self._from = None
                return                                        # dropped on a port of another kind (or one this model does not use): no wire
            if dst is None:                                   # dropped on the node body: also fine
                it = self.scene().itemAt(sp, self.transform())
                while it is not None and not isinstance(it, Node):
                    it = it.parentItem()
                dst = it if isinstance(it, Node) and it.has_in else None
            src, self._from = self._from, None
            if dst is not None:
                slot = self._hit_slot if (dst is port_dst and self._hit_type == src.out_type) else None          # dropped right on a numbered port: that slot
                self.connect_nodes(src, dst, slot)
            else:                                             # dropped on empty canvas: search only the nodes that accept this output (like Magnific)
                self.spotlight(sp, src)
            return
        super().mouseReleaseEvent(e)

    def _node_in_focus(self):
        """The card the keyboard is working in: the one whose box has the cursor, else the selected generator."""
        w = QApplication.focusWidget()
        while w is not None:
            pw = w.graphicsProxyWidget() if hasattr(w, "graphicsProxyWidget") else None
            if pw is not None and isinstance(pw.parentItem(), Node):
                return pw.parentItem()
            w = w.parentWidget()
        sel = [n for n in self.scene().selectedItems() if isinstance(n, GenNode)]
        return sel[0] if sel else None

    def run_shortcut(self):
        """Ctrl+Enter: run the card you are working in (works inside the prompt box too)."""
        if not self.isVisible() or QApplication.activeWindow() is not self.window():
            return
        n = self._node_in_focus()
        if isinstance(n, GenNode) and not n.busy:
            self.run_or_stop(n)

    def _typing(self):
        fi = self.scene().focusItem()
        return isinstance(fi, QGraphicsProxyWidget) or isinstance(QApplication.focusWidget(), QPlainTextEdit)

    def capture_screen(self):
        """The eye button: bring ArchiCAD to the front and grab only its window (the whole screen when ArchiCAD is not found)."""
        w = self.window()
        hw = window_capture.find_archicad()
        w.showMinimized()

        def grab():
            path = ""
            try:
                img = None
                if hw:
                    window_capture.bring_to_front(hw)
                    QTimer.singleShot(0, lambda: None)
                    QApplication.processEvents()
                    time.sleep(0.5)
                    img = window_capture.grab_window(hw)
                if img is None or img.isNull():
                    img = QApplication.primaryScreen().grabWindow(0).toImage()
                path = self._save_capture(img)
            except Exception:
                path = ""
            w.showNormal()
            w.raise_()
            w.activateWindow()
            self._capture_done(path, bool(hw))
        QTimer.singleShot(1100, grab)

    def capture_area(self, from_hotkey=False):
        """Freeze the screen and let the user drag the part they want (size and shape can be typed or locked). From a toolbar click this program steps aside first;
        from the Ctrl+Alt+A hotkey the program in front (ArchiCAD) stays where it is and is not disturbed."""
        import region_capture
        from PySide6.QtGui import QCursor, QGuiApplication
        if getattr(self, "_picker", None) is not None:
            return
        w = self.window()
        scr = (QGuiApplication.screenAt(QCursor.pos()) if from_hotkey else w.screen()) or QApplication.primaryScreen()
        hide = not from_hotkey and w.isVisible()
        if hide:
            w.showMinimized()

        def finish(img):
            self._picker = None
            if hide:
                w.showNormal()
                w.raise_()
                w.activateWindow()
            if img is not None and not img.isNull():
                self._capture_done(self._save_capture(img), False)

        def go():
            self._picker = region_capture.start(scr, finish)
        self._picker = True                                    # blocks a second start while this one is opening
        QTimer.singleShot(900 if hide else 60, lambda: (setattr(self, "_picker", None), go()))

    def _save_capture(self, img):
        folder = self.win.outputs_dir()
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, "archicad_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
        img.save(path, "PNG")
        return path

    def _capture_done(self, path, was_window):
        if not path:
            return
        n = self.add_image(path, self._view_center())
        if n is None:
            return
        self.scene().clearSelection()
        n.setSelected(True)
        self.touch()

    def hotkey_capture(self):
        """Ctrl+Alt+R from anywhere: grab the ArchiCAD window in front (or the first one found) without bringing this program forward."""
        if not self.isVisible():
            return
        try:
            hw = window_capture.foreground_is_archicad() or window_capture.find_archicad()
            img = window_capture.grab_window(hw) if hw else None
            if img is None or img.isNull():
                img = QApplication.primaryScreen().grabWindow(0).toImage()
            path = self._save_capture(img)
        except Exception:
            return
        self._capture_done(path, True)
        try:
            import winsound
            winsound.MessageBeep()
        except Exception:
            pass

    def knife_on(self, on=True):
        """Y: the knife. Drag across connections to cut them. Y or Esc puts it away."""
        self._knife = on
        self._knife_path = None
        if getattr(self, "_knife_item", None) is not None:
            self.scene().removeItem(self._knife_item)
            self._knife_item = None
        self.viewport().setCursor(Qt.CursorShape.CrossCursor if on else Qt.CursorShape.ArrowCursor)
        self.hint.setText("Knife: drag across the connections to cut them.   Y or Esc to put it away." if on else
                          "Press Space or right-click to add a node, Y for the knife (cuts connections).\nDrag in pictures, or paste with Ctrl+V.")
        if on:
            self.hint.show()
        else:
            self.hint.setVisible(not self.nodes)
        if getattr(self, "start", None) is not None:
            self.start.setVisible(not self.nodes)
            self.start.place()

    def _knife_cut(self):
        line = self._knife_path
        self._knife_path = None
        if getattr(self, "_knife_item", None) is not None:
            self.scene().removeItem(self._knife_item)
            self._knife_item = None
        if line is None:
            return
        st = QPainterPathStroker()
        st.setWidth(4)
        cut = st.createStroke(line)
        hit = [w for w in list(self.wires) if w.path().intersects(cut)]
        for w in hit:
            self._drop_wire(w)
        if hit:
            self.touch()

    def keyPressEvent(self, e):
        if self._typing():
            return super().keyPressEvent(e)                     # the keys belong to the prompt box
        if not e.isAutoRepeat() and hasattr(self,"nav"):
            if e.modifiers()==Qt.AltModifier and e.key() in (Qt.Key_Left,Qt.Key_Right):
                return self.nav.travel(-1 if e.key()==Qt.Key_Left else 1)
            if e.modifiers()==(Qt.AltModifier|Qt.ShiftModifier) and Qt.Key_A<=e.key()<=Qt.Key_Z:
                fn=self.nav.keys.get("Alt+Shift+"+chr(e.key()))
                if fn:
                    return fn()
        if e.key()==Qt.Key_Escape and self.solo_roots and not any(getattr(n,"busy",False) for n in self.nodes):
            self.solo_action.setChecked(False)
            return
        if e.key() == Qt.Key_Escape and getattr(self, "_copy_drag", None):
            self._copy_drag = None
            self.unsetCursor()
            return
        if not e.isAutoRepeat():
            key, mod = e.key(), e.modifiers()
            if Qt.Key_1 <= key <= Qt.Key_9 and mod in (Qt.NoModifier, Qt.ControlModifier):
                return self._bookmark(key - Qt.Key_0, mod == Qt.ControlModifier)
            action = {(Qt.Key_F, Qt.NoModifier): self._focus_cards,
                      (Qt.Key_Home, Qt.NoModifier): self.fit_all,
                      (Qt.Key_G, Qt.ControlModifier): self._groups_menu,
                      (Qt.Key_Space, Qt.ControlModifier): self._commands,
                      (Qt.Key_Space, Qt.ShiftModifier): self._viewer}.get((key, mod))
            if action:
                action()
                return
        if e.key() == Qt.Key.Key_G and not e.isAutoRepeat() and not e.modifiers():
            self.snap_btn.setChecked(not self.snap_btn.isChecked())
            self._toggle_snap()
            return
        if e.key() == Qt.Key.Key_Y and not e.isAutoRepeat() and not e.modifiers():
            self.knife_on(not getattr(self, "_knife", False))
            return
        if e.key() == Qt.Key.Key_Escape and getattr(self, "_knife", False):
            self.knife_on(False)
            return
        if e.key() == Qt.Key.Key_Escape and any(getattr(n, "busy", False) for n in self.nodes):
            self.stop()                                                # Esc stops what is running
            return
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            return self.run_shortcut()
        if e.key() == Qt.Key.Key_Space and not e.isAutoRepeat():
            self.spotlight()
            return
        if e.key() == Qt.Key.Key_Z and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            (self.redo if e.modifiers() & Qt.KeyboardModifier.ShiftModifier else self.undo)()
            return
        if e.key() == Qt.Key.Key_Y and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.redo()
            return
        if e.key() == Qt.Key.Key_D and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.duplicate_selected()
            return
        if e.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete_selected()
            return
        if e.matches(QKeySequence.StandardKey.Paste):
            self.paste()
            return
        super().keyPressEvent(e)

    def keyReleaseEvent(self, e):
        if self._typing():
            return super().keyReleaseEvent(e)
        super().keyReleaseEvent(e)

    def dragEnterEvent(self, e):
        if e.source() is self.browser_panel.items or e.mimeData().hasUrls() or e.mimeData().hasImage():
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        e.acceptProposedAction()

    def dropEvent(self, e):
        pos = self.mapToScene(e.position().toPoint())
        md = e.mimeData()
        if e.source() is self.browser_panel.items and md.hasFormat(ToolList.MIME):
            item = self.browser_panel.items.currentItem()
            if item and bytes(md.data(ToolList.MIME)) == item.text().encode("utf-8"):
                self.browser_panel.place(item, pos)
                e.acceptProposedAction()
            return
        added = None
        if md.hasUrls():
            plates = [u.toLocalFile() for u in md.urls() if u.isLocalFile() and u.toLocalFile().lower().endswith((".exr",".hdr"))]
            if plates:
                import studio_review
                studio_review.show(self,plates)
            for i, u in enumerate(md.urls()):
                if u.toLocalFile() in plates:
                    continue
                if u.isLocalFile():
                    f = u.toLocalFile()
                    ext = os.path.splitext(f)[1].lower()
                    if ext in (".mp4", ".mov", ".webm", ".m4v"):
                        added = self.add_media("vfile", f, pos + QPointF(40 * i, 40 * i))
                    elif ext in (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac"):
                        added = self.add_media("afile", f, pos + QPointF(40 * i, 40 * i))
                    else:
                        added = self.add_image(f, pos + QPointF(40 * i, 40 * i))
        elif md.hasImage():
            added = self.add_image(self._store_image(QImage(md.imageData())), pos)
        if added is not None:
            self.scene().clearSelection()
            added.setSelected(True)
            self._refresh_actions()
            if md.hasUrls() and len(md.urls()) > 1:
                self.win.toast("Last import selected. Select any card for its actions.")
        e.acceptProposedAction()

    # ---------- running a generator
    # ---------- running
    def _mentioned_first(self, pics, text):
        order = []
        for tok in re.findall(r"@([^\s,;:!?]+)", text):
            t = tok.lower().rstrip(".")
            for n in pics:
                nm = n.title.replace(" ", "_").lower()
                if (nm.startswith(t) or t.startswith(nm)) and n not in order:
                    order.append(n)
                    break
        return order + [n for n in pics if n not in order]

    def _gather(self, g):
        """What flows into a node: text pieces, lists (batches) and picture nodes."""
        texts, lists, pics = [], [], []
        for n in self.inputs_of(g):
            if n.out_type == "text":
                if isinstance(n, TextNode) and n.is_list:
                    if n.items():
                        lists.append(n.items())
                elif n.kind == "assistant" and n.text():
                    lines = [ln.strip() for ln in n.text().splitlines() if ln.strip()]
                    if len(lines) > 1 and (n.count_cb.currentData() or 1) > 1:
                        lists.append(lines)                           # several prompts: one picture each
                    else:
                        texts.append(n.text())
                elif n.text():
                    texts.append(n.text())
            elif n.out_type == "image" and n.path and os.path.exists(n.path):
                pics.append(n)
        return texts, lists, pics

    _png_cache = {}

    @staticmethod
    def _png_of(path):
        try:
            key = (path, os.path.getmtime(path))
        except OSError:
            key = None
        hit = NodeCanvas._png_cache.get(key) if key else None
        if hit:
            return hit
        img = QImage(path)
        if max(img.width(), img.height()) > 2048:
            img = img.scaled(2048, 2048, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        res = (_png(img), img.width(), img.height())
        if key:
            if len(NodeCanvas._png_cache) > 24:
                NodeCanvas._png_cache.clear()
            NodeCanvas._png_cache[key] = res
        return res

    def run_or_stop(self, n):
        if n.busy:
            self.stop()
        else:
            self._stopped = False
            self._chain = []
            self.run_node(n)

    def stop(self):
        self._stopped = True
        self._chain = []
        for n in self.nodes:
            if isinstance(n, GenNode) and n.busy:
                n.status.setText("Stopping after this step...")

    def _order(self, nodes):
        return sorted(nodes, key=lambda n: len(self._upstream(n)))

    def run_workflow(self):
        if self.solo_roots:
            self.win.toast("Exit Solo before running the entire workspace.")
            return
        from production_core import issues
        for n in self.nodes:
            if isinstance(n, GenNode):
                errors = issues(self, n)
                if errors:
                    self.win.toast(f"{n.title} · {errors[0]}")
                    return
        tot, unk = self.workflow_cost(validate=True)
        if tot > 0 or unk or self._router_total:
            from PySide6.QtWidgets import QMessageBox
            msg = "Run every generator in order?\n\nEstimated cost: %s" % self._total_text(tot)
            if unk:
                msg += "\n(%d generator%s without a confirmed price)" % (unk, "s" if unk > 1 else "")
            if QMessageBox.question(self, "Run workflow", msg) != QMessageBox.StandardButton.Yes:
                return
        self._stopped = False
        self._chain = self._order([n for n in self.nodes if isinstance(n, GenNode) and not n.busy])
        self._chain_next()

    def run_from(self, n):
        self._stopped = False
        self._chain = self._order([n] + [d for d in self._downstream(n) if isinstance(d, GenNode)])
        self._chain_next()

    def _chain_next(self):
        while self._chain and not self._stopped:
            n = self._chain.pop(0)
            if self.run_node(n, chained=True):
                return                                         # it finishes later and calls _finish
        self._chain = []

    def _finish(self, n, ok, text=""):
        import studio_review
        if getattr(self,"queue_active",None) is not None and self.queue_active==n.nid:
            self.queue_active = None
            if ok and not self._stopped and n.nid in self.pending_cards:
                self.pending_cards.remove(n.nid)
            else:
                self.queue_paused = True
        n.set_busy(False, text if ok else studio_review.friendly(text))
        self.touch()
        if not self._chain or not ok:
            try:
                self.win.chime(bool(ok) and "stopped" not in (text or "").lower())
            except Exception:
                pass
        if not ok:
            self._chain = []
        elif self._chain and not self._stopped:
            QTimer.singleShot(0, self._chain_next)

    def run_node(self, n, chained=False):
        """Starts one node. Returns True when it started, False when something is missing (the reason shows on the node)."""
        if n.busy:
            return False
        from production_core import issues
        errors = issues(self, n)
        if errors:
            n.status.setText(errors[0])
            self.win.toast(errors[0])
            self._chain = []
            return False
        fn = {"gen": self._run_gen, "camera": self._run_camera, "upscale": self._run_upscale, "assistant": self._run_assistant}.get(n.kind)
        if fn is None and n.kind in RUNNERS:
            fn = lambda x: RUNNERS[x.kind](self, x)
        import studio_review
        signature = studio_review.fingerprint(self,n)
        if signature and any(other is not n and getattr(other,"busy",False) and
                             getattr(other,"_submission",None)==signature for other in self.nodes):
            self.win.toast("An identical card is already running. Wait for its result.")
            self._chain = []
            return False
        n._submission = signature
        ok = fn(n) if fn else False
        if not ok:
            self._chain = []
        elif isinstance(n, GenNode):
            self._remember(n)
        return bool(ok)

    def _remember(self, n):
        """The options used on a run become the start options of the next new card of that kind (model, size, quality ...), never the prompt."""
        try:
            import mot_studio_render as M
            d = {k: v for k, v in n.extra_json().items() if k not in ("prompt", "prompt_h", "prompt_pt", "history", "hi", "took", "kling_drafts")}
            json.dumps(d)
            M.SETTINGS.setdefault("card_start", {})[n.kind] = d
            M.save_settings()
        except Exception:
            pass

    def _apply_remembered(self, n):
        try:
            import mot_studio_render as M
            d = (M.SETTINGS.get("card_start") or {}).get(n.kind)
            if d:
                n.load_extra(dict(d))
        except Exception:
            pass

    def _run_gen(self, g):
        w = self.win.workflow_by_name(g.model.currentText())
        if not w:
            g.status.setText("Pick a model first.")
            return False
        texts, lists, pics = self._gather(g)
        own = g.prompt.toPlainText().strip()
        locked = getattr(g,"scene_lock",{}).get("enabled")
        ordered = self._mentioned_first(pics, own)
        if locked:
            import scene_lock_ui
            target = scene_lock_ui.target_for(self,g)
            if target not in ordered:
                g.status.setText("Scene Lock needs a connected camera image.")
                return False
            if getattr(g,"scene_lock",{}).get("detail"):
                ordered = list(pics)
            else:
                ordered = [target]+[n for n in ordered if n is not target]
        for i, n in enumerate(ordered):                       # @name becomes "picture 1" etc. for the model
            own = re.sub(r"@" + re.escape(n.title.replace(" ", "_")) + r"\.?", "picture %d" % (i + 1), own, flags=re.I)
        base = "\n".join(texts + ([own] if own else []))
        if not base and not lists and not locked:
            g.status.setText("Write a prompt first (or connect a Text node).")
            return False
        if w["needs_image"] and not ordered:
            g.status.setText("Connect a picture into this generator first.")
            return False
        items = [it for it in (lists[0] if lists else [""]) for _ in range(g.count.value())]   # a List node: one picture per line; x2... repeats each
        if locked and g.scene_lock.get("memory"):
            import scene_memory
            return scene_memory.start(self,g,w,ordered,base,items)
        if base and not lists and hasattr(g, "auto_cb") and g.auto_cb.isVisible() and g.auto_cb.isChecked():
            return self._write_then_start(g, w, ordered, base, items)
        return self._start_batch(g, w, ordered, base, items)

    def _write_then_start(self, g, w, ordered, base, items):
        """The writing assistant rewrites the brief the way this model likes it; then the picture is made from that."""
        import ai_ui
        import local_ai
        k = ai_ui.llm_key()
        if not local_ai.llm_ready(k) and not ai_ui.ensure_llm(self.window(), self.win):
            g.status.setText("Writing assistant not installed: using your text as it is.")
            return self._start_batch(g, w, ordered, base, items)
        lo = g.local_opts() or {}
        shape = lo.get("ratio", "")
        g.set_busy(True, "Writing the prompt for %s..." % g.model.currentText())
        th = _Work(lambda prog: local_ai.write_prompt_for(k, base, w["name"], shape, prog), self)
        th.progress.connect(g.status.setText)

        def fin(res, err, g=g):
            self._threads = [t for t in self._threads if t.isRunning()]
            text = local_ai.clean_reply(res) if not err else ""
            if err or not text:
                g.status.setText("Could not write the prompt (%s): using your text as it is." % (err or "empty reply")[:80])
                text = base
            g.last_prompt = text
            g.prompt.setToolTip("Prompt used for the last picture:\n\n" + text)
            self._start_batch(g, w, ordered, text, items)
            if text != base:
                g.status.setToolTip("Prompt used:\n\n" + text)
        th.done.connect(lambda res, err: self.complete_job(g, lambda: fin(res, err)))
        th.finished.connect(th.deleteLater)
        self._threads.append(th)
        th.start()
        return True

    def _run_camera(self, g):
        w = self.win.workflow_by_name(g.model.currentText())
        _t, _l, pics = self._gather(g)
        if not w:
            g.status.setText("Pick a model first.")
            return False
        if not pics:
            g.status.setText("Connect a picture first.")
            return False
        return self._start_batch(g, w, pics[:1], g.angle_prompt(), [""])

    def _start_batch(self, g, w, ordered, base, items, scene_target=""):
        try:
            import node_looklock
            base = node_looklock.apply(self, g, base)           # the project's locked look, while the lock is on
        except Exception:
            pass
        import studio_review
        if g.kind == "gen":
            w = studio_review.adjusted(w,g,getattr(self,"directions",{}))
        job = {"width": 1024, "height": 1024}
        import prompt_tools
        if prompt_tools.neg_of(g):
            job["negative"] = prompt_tools.neg_of(g)
        if hasattr(g, "image_opts") and g.image_opts():
            job["opts"] = g.image_opts()
        cont = bool((job.get("opts") or {}).get("cont")) and bool(w.get("router")) and bool(g.history) and 0 <= g.hi < len(g.history) and os.path.exists(str(g.history[g.hi]))
        gen_note = ""
        chain = False
        if cont and not items[1:] and not (items and items[0]):          # several lines in the prompt + keep editing: one edit step per line, each on the result of the one before
            lines = [x.strip() for x in base.splitlines() if x.strip()]
            if len(lines) > 1:
                items, base, chain = lines, "", True
        if cont:
            base = "Edit the first picture: change only what is described below and keep everything else exactly the same.\n" + base
            o_ = job.get("opts") or {}
            if o_.get("tier") in ("4K", "8K") and not o_.get("up"):      # every 4K/8K edit re-renders and re-upscales the whole picture: texture breaks down after a few edits
                job["tier_final"] = o_["tier"]                          # the size you chose: the last pass enlarges to it
                o_["tier"] = "2K"
                gen_note = "Editing at 2K so the picture does not wear down (tick Upscale for the final 4K/8K)."
        lo = g.local_opts() if hasattr(g, "local_opts") else None
        if lo:
            job["local"] = lo
        lock_target = ordered[0] if ordered else None
        if ordered and any(getattr(o, "orig_path", "") for o in ordered):
            leg = [t for o in ordered if getattr(o, "orig_path", "") for t in (getattr(o, "mark_legend", None) or [])]
            o0 = ordered[0]
            if getattr(o0, "pic_marks", None) and os.path.exists(getattr(o0, "orig_path", "") or ""):
                import node_mark
                from types import SimpleNamespace as _NS
                refs = {}
                extra = [_NS(path=o0.orig_path), o0]                  # picture 1: the clean original (it is the one edited), picture 2: the marked copy
                for i, mk in enumerate(o0.pic_marks):
                    for rp in node_mark.refs_of(mk):
                        if os.path.exists(rp) and len(extra) < 10:
                            extra.append(_NS(path=rp))
                            refs.setdefault(i, []).append(len(extra))
                cno = 0
                col = node_mark.moves_collage(QImage(o0.orig_path), o0.pic_marks)
                if col is not None:                                   # objects that were moved: a rough collage with them at their new places goes along as a position guide
                    cp = os.path.join(self.win.outputs_dir(), "moves_%d.png" % int(time.time()))
                    col.save(cp, "PNG")
                    extra.append(_NS(path=cp))
                    cno = len(extra)
                ordered = extra + list(ordered[1:])
                base = node_mark.mark_prompt(o0.pic_marks, base, [], refs, collage_no=cno)
                leg = []
        if ordered and any(getattr(o, "orig_path", "") for o in ordered) and not getattr(ordered[0], "pic_marks", None):
            base = (base + "\n" if base else "") + ("The first picture has hand-drawn annotations (coloured lines, highlights, arrows, boxes, circles, labelled pointers, written notes). "
                                                    "Treat them as instructions for what to add or change and where, and keep everything else exactly as it is; "
                                                    "do not draw the annotations, labels or pointers themselves in the result." +
                                                    (" The notes say, with where each one is in the picture: " + "; ".join(leg) + "." if leg else ""))
        if ordered:
            png, wd, ht = self._png_of(ordered[0].path)
            job.update(width=wd, height=ht, image=png, markup=png)
            if w.get("router"):                               # cloud models take several reference pictures: all connected ones, @-mentioned first
                job["images"] = [png] + [self._png_of(n.path)[0] for n in ordered[1:10]]
        if cont:                                              # step by step editing: the picture on show goes first, the connected pictures follow as extra references
            cpng, cw, ch = self._png_of(str(g.history[g.hi]))
            rest = job.get("images") or ([job["image"]] if job.get("image") else [])
            job.update(width=cw, height=ch, image=cpng, markup=cpng, images=[cpng] + rest[:9])
        # Number the actual image references after markup and previous edits.
        offset = int(bool(cont))
        limit = 10 if w.get("router") else 1
        for index, picture in enumerate(ordered[:limit-offset], 1+offset):
            if getattr(picture, "depth", False):
                base += (f"\nUse picture {index} as a relative depth map for geometry and perspective. "
                         "White is near and black is far. Ignore its grayscale appearance for colour and materials.")
        lock = getattr(g,"scene_lock",{})
        if lock.get("detail") and (not w.get("router") or cont or
                                  [p.path for p in ordered[:3]]!=lock.get("detail_paths")):
            self._finish(g,False,"Detail shot needs the projected view, original and depth. Choose a multi-image model and turn off Keep editing.")
            return False
        if lock.get("enabled"):
            import scene_lock
            try:
                sent = list(ordered[:limit-offset])
                if sent and lock_target is not None:
                    sent[0] = lock_target
                if sent and g.kind in ("angle","roomangle"):
                    import scene_lock_ui
                    sent[0] = scene_lock_ui.target_for(self,g) or sent[0]
                from mot_twin import finish_prompt
                guidance = scene_lock.prompt(lock,sent,offset) + finish_prompt(self.store)
                import scene_memory
                if sent:
                    guidance += "\n"+scene_memory.for_shot(lock,sent[0].path)
            except (ValueError,OSError,KeyError) as ex:
                self._finish(g,False,str(ex))
                return False
            base = guidance + "\n" + base
        from mot_twin import continuity_prompt
        try:
            cues = continuity_prompt(self.store)
        except (ValueError, OSError) as exc:
            self._finish(g, False, str(exc))
            return False
        if cues:
            base = (base + "\n" + cues).strip()
        if cues or (lock and lock.get("enabled")):
            g.last_prompt = base
            g.prompt.setToolTip(base)
        if lo and "{{width}}" in json.dumps(w.get("wf") or {}):
            job["width"], job["height"] = local_size(lo["ratio"], lo["tier"], (job["width"], job["height"]) if ordered else None)
        # Count intentional edit steps before adding any shot metadata.
        if g.kind == "gen":
            base = studio_review.guided(self,g,base)
        final = bool(chain and job.get("tier_final"))
        if final:                                             # the steps ran at 2K: one last pass enlarges the finished picture to the size you chose
            items = items + ["Upscale this picture without changing anything."]
        g._batch = {"scene_target": scene_target or (getattr(lock_target,"path","") if lock.get("enabled") else ""),
                    "w": w, "job": job, "base": base, "items": items, "i": 0, "chain": chain, "last": "", "final": final}
        g.used = None
        g.set_busy(True, gen_note or "Starting...")
        self._run_next(g)
        return True

    def show_changes(self, g):
        """The picture on show against the one before it: changed pixels in pink, with the share that changed."""
        try:
            import diff_view
            a, b = str(g.history[g.hi - 1]), str(g.history[g.hi])
            png, pct = diff_view.changes(a, b)
            g.status.setText("%.1f %% of the picture changed. Pink = changed." % pct)
            self.preview(png)
        except Exception as ex:
            g.status.setText("Could not compare the pictures (%s)." % str(ex)[:80])

    def _run_next(self, g):
        bt = g._batch
        item = bt["items"][bt["i"]]
        fixed = (bt["job"].get("local") or {}).get("seed")
        seed = (fixed + bt["i"]) % (2 ** 31) if fixed is not None else random.randint(0, 2 ** 31 - 1)       # a set seed counts up by one for each picture of a batch
        if bt.get("chain") and bt.get("last") and os.path.exists(bt["last"]):          # edit steps: this step edits the picture the last step made
            cpng = self._png_of(bt["last"])[0]
            bj = dict(bt["job"])
            bj["image"] = bj["markup"] = cpng
            bj["images"] = [cpng] + (bt["job"].get("images") or [])[1:]
            bt["job"] = bj
        job = dict(bt["job"], prompt=(bt["base"] + ("\n" if bt["base"] and item else "") + item).strip(), seed=seed)
        if hasattr(g, "seed_ed") and g.seed_ed.isVisible() and fixed is None:
            g.seed_ed.setPlaceholderText("last seed: %d" % seed)
        if bt.get("final") and bt["i"] == len(bt["items"]) - 1:
            job["opts"] = dict(job.get("opts") or {}, tier=bt["job"].get("tier_final"), up=True)
            job["prompt"] = "Upscale this picture without changing anything."
        tag = "" if len(bt["items"]) == 1 else "(%s %d of %d) " % ("step" if bt.get("chain") else "picture", bt["i"] + 1, len(bt["items"]))
        ref = []
        th = self.win.start_job(bt["w"], job, lambda s, g=g, tag=tag: g.status.setText(tag + s), lambda imgs, err, g=g: self._done(g, imgs, err, ref[0] if ref else None))
        ref.append(th)
        self._threads.append(th)

    def _done(self, g, imgs, err, th=None):
        self.complete_job(g, lambda: self._accept_images(g, imgs, err, th))

    def _accept_images(self, g, imgs, err, th):
        self._threads = [t for t in self._threads if t.isRunning()]
        self.add_used(g, getattr(th, "credits", None))
        bt = g._batch
        if err:
            _Work._log("--- ERROR (%s): %s" % (bt["w"].get("name", ""), str(err)[:900]))       # the plain-words message hides this; the log keeps it
            self._finish(g, False, "Error: " + err)
            return
        try:
            processed = g.post_process(imgs)
        except Exception as exc:
            if getattr(g, "kind", "") == "redo":
                note = ""
                try:                                        # the picture was made (and may be paid for): keep it as a file, but never as the edited result
                    kept = self.win.save_results(imgs, bt["w"]["name"] + " not applied")
                    if kept:
                        note = " The returned picture was kept, not applied: " + os.path.basename(str(kept[0]))
                except Exception:
                    note = " The returned picture could not be kept."
                self._finish(g, False, "Precision edit failed. " + str(exc) + note)
                return
            self.win.save_results(imgs, bt["w"]["name"])
            raise
        saved = self.win.save_results(processed, bt["w"]["name"])
        if bt.get("scene_target") and saved:
            import scene_lock
            scene_lock.inherit(bt["scene_target"],saved)
        try:
            import cloud_client
            svgs = cloud_client.take_svg()
            if svgs and saved:                                # Nano Banana 3 layers: the editable layered SVG is saved next to the picture
                sp = os.path.splitext(saved[0])[0] + ".svg"
                with open(sp, "w", encoding="utf-8") as fh:
                    fh.write(svgs[-1])
                g.status.setText("Layered SVG saved: " + sp)
        except Exception:
            pass
        if saved:
            bt["last"] = str(saved[0])
        for p in saved:
            g.add_result(p)                                   # every result stays in the node's history (arrows on the picture)
        bt["i"] += 1
        if bt["i"] < len(bt["items"]) and not self._stopped:
            self._run_next(g)
            return
        self._finish(g, not self._stopped, "Stopped." if self._stopped else "Done. Saved in Pictures > MOT Studio Render.")

    def _cloud_call(self, n, fn, on_result, done_text):
        key = self.win.cloud_key()
        if not key:
            n.status.setText("Add your Comfy API key under Cloud account first.")
            return False
        n.set_busy(True, "Starting...")
        n.used = None
        th = _Work(lambda prog: fn(key, prog), self)
        th.progress.connect(n.status.setText)

        def fin(res, err):
            self._threads = [t for t in self._threads if t.isRunning()]
            self.add_used(n, th.credits)
            if err:
                self._finish(n, False, "Error: " + err)
                return
            on_result(res)
            self._finish(n, True, done_text)
        th.done.connect(lambda res, err: self.complete_job(n, lambda: fin(res, err)))
        th.finished.connect(th.deleteLater)
        self._threads.append(th)
        th.start()
        return True

    def _run_upscale(self, n):
        _t, _l, pics = self._gather(n)
        if not pics:
            n.status.setText("Connect a picture first.")
            return False
        png = self._png_of(pics[0].path)[0]
        scale, flavor = int(n.scale.currentText()[:-1]), n.flavor.currentData()
        return self._cloud_call(n, lambda key, prog: cloud_client.upscale(key, png, scale, flavor, prog),
                                lambda data: [n.add_result(p) for p in self.win.save_results([data], "Upscale")], "Done. Saved in Pictures > MOT Studio Render.")

    def _run_assistant(self, n):
        texts, lists, pics = self._gather(n)
        own = n.prompt.toPlainText().strip()
        text = "\n".join(texts + [x for lst in lists for x in lst])
        if not own and not text and not pics:
            n.status.setText("Say what you want, or connect text or pictures.")
            return False
        pngs = [self._png_of(p.path)[0] for p in pics[:6]]
        notes = "; ".join(x for p in pics for x in getattr(p, "mark_legend", ()))
        system, user = assistant_texts(own, text, bool(pics), notes, n.style_cb.currentData() or "", n.count_cb.currentData() or 1)
        model, eff = n.brain.currentData(), n.think.currentData()
        import cloud_llm

        def call(key, prog):
            prog("Asking %s..." % n.brain.currentText().split(" (")[0])
            try:
                return cloud_llm._ask_comfy(key, model, system, user, 3000 * (n.count_cb.currentData() or 1), 0.7, pngs, eff)
            except RuntimeError as ex:
                if eff and any(w in str(ex).lower() for w in ("effort", "reasoning", "thinking", "output_config", "rejected")):
                    return cloud_llm._ask_comfy(key, model, system, user, 3000, 0.7, pngs, "")      # the model does not take the thinking setting: ask without it
                raise
        return self._cloud_call(n, call, n.add_result, "Done. Double-click the text to copy it.")

    # ---------- what things cost (the Router's /estimate before a run, X-Comfy-Credits-Used after it)
    @staticmethod
    def money(credits):
        usd = credits / cloud_client.CREDITS_PER_USD
        return "%.2f cr  \u00b7  $%.*f" % (credits, 3 if usd < 0.1 else 2, usd)

    @staticmethod
    def _tier_of(n):
        try:
            return str((n.image_opts() or {}).get("tier") or "")
        except Exception:
            return ""

    def cost_sig(self, n):
        try:
            import openrouter
            return json.dumps([openrouter.prefer(), openrouter.cheapest(), getattr(self,"_provider_state",None),
                               n.extra_json(), [(x.nid, x.path, x.title, x.text() if x.kind in ("text","list") else None)
                                                for x in self.inputs_of(n)]], sort_keys=True, default=str)
        except Exception:
            return ""

    def refresh_costs(self):
        key = self.win.cloud_key()
        import openrouter
        self._provider_state = (openrouter.has_key(),bool(key and not openrouter.is_sentinel(key)))
        for n in self.nodes:
            if not isinstance(n, GenNode):
                continue
            sig = self.cost_sig(n)
            if n in self._cost_busy:
                if sig != getattr(n,"_cost_sig",None):
                    n._cr, n._or_usd, n.est = None, 0, "Updating…"
                    self._show_cost(n)
                continue
            if sig == getattr(n, "_cost_sig", None) and time.monotonic()-getattr(n,"_quoted_at",0)<300:
                continue
            n._cost_sig = sig
            n._quoted_at = time.monotonic()
            n._cr, n._or_usd, n._cost_req, n._is_range = None, 0, None, False
            fn = COSTERS.get(n.kind)
            try:
                req = fn(self, n) if fn else None
            except Exception:
                req = None
            if isinstance(req, str):
                n.est = req                                # "Free" (runs on this computer) or a note
                n._cr = 0.0 if req.startswith("Free") else None
                self._show_cost(n)
                continue
            if not req or not key:
                n.est = "Price unavailable" if req or fn else ""
                self._show_cost(n)
                continue
            mid, body, mult = req[:3]
            unit, variant = (req[3], req[4]) if len(req) >= 5 else (1, "")
            import render_pricing
            opts = req[5] if len(req)>5 else (n.image_opts() or {}) if hasattr(n,"image_opts") else {}
            n.est = "Checking price…"
            self._show_cost(n)
            n._cost_req = (mid + "|" + (variant or str(opts.get("tier",""))), mult * unit)
            self._cost_busy.add(n)
            th = _Work(lambda prog, key=key, mid=mid, body=body, variant=variant, seconds=unit if variant else 0,
                       opts=opts, mult=mult: render_pricing.batch(key,mid,body,mult,variant,seconds,opts),self)

            def fin(res, err, n=n, mult=mult, sig=sig, mid=mid, body=body):
                self._cost_busy.discard(n)
                if n not in self.nodes:
                    return
                if sig != self.cost_sig(n):
                    n._cost_sig = None
                    n._cr, n._or_usd, n.est = None, 0, "Updating…"
                    self._show_cost(n)
                    self._cost_t.start(150)
                    return
                try:                                      # a short log of every quote, so an odd one can be traced to its card and model
                    if res:
                        import datetime
                        lp = os.path.join(os.path.dirname(self.store), "estimate_log.jsonl")
                        if os.path.exists(lp) and os.path.getsize(lp) > 120000:
                            os.replace(lp, lp + ".old")
                        with open(lp, "a", encoding="utf-8") as f_:
                            f_.write(json.dumps({"t": datetime.datetime.now().isoformat(timespec="seconds"), "card": n.title, "model": mid, "x": mult,
                                                 "pics": len(body.get("images") or body.get("image_urls") or []) if isinstance(body, dict) else 0,
                                                 "src": res.get("source"), "lo": res.get("lo"), "hi": res.get("hi"), "usd": res.get("usd"), "why": res.get("reason", "")}) + "\n")
                except Exception:
                    pass
                self._threads = [t for t in self._threads if t.isRunning()]
                if err or not res or res["source"]=="unknown":
                    n.est = (res or {}).get("text") or "Price unavailable"
                    n._cr = None
                    n._quoted_at = 0
                else:
                    n._cr, n._or_usd, n._is_range = res["comfy"],res["router"],res["range"]
                    n.est = res["text"]
                self._show_cost(n)
            th.done.connect(fin)
            th.finished.connect(th.deleteLater)
            self._threads.append(th)
            th.start()

    def workflow_cost(self, validate=False):
        """(credits, number of generators without a price) for everything that Run workflow would start."""
        tot, unk = 0.0, 0
        self._router_total, self._has_range = 0., False
        for n in self.nodes:
            if isinstance(n, GenNode) and not n.busy:
                if validate and (getattr(n,"_cost_sig",None) != self.cost_sig(n) or time.monotonic()-getattr(n,"_quoted_at",0)>300):
                    unk += 1
                    continue
                self._router_total += getattr(n,"_or_usd",0)
                self._has_range |= getattr(n,"_is_range",False)
                cr = getattr(n, "_cr", None)
                if cr is None:
                    unk += 1 if getattr(n, "est", "") not in ("",) or n.kind in ("gen", "video") else 0
                else:
                    tot += cr
        return tot, unk

    def _total_text(self, tot):
        parts = []
        if tot:
            parts.append(("up to " if self._has_range else "") + ("%.2f cr · $%.4f Comfy" % (tot,tot/cloud_client.CREDITS_PER_USD)))
        if self._router_total:
            parts.append("~$%.4f OpenRouter" % self._router_total)
        return " + ".join(parts) or "Price pending"

    def _update_total(self):
        tot, unk = self.workflow_cost()
        txt = ""
        if tot > 0 or unk or self._router_total:
            txt = "Workflow estimate · %s%s" % (self._total_text(tot), ("  (+%d without a price yet)" % unk) if unk else "")
        self.total_lab.setText(txt)
        try:
            self.win.set_cost(txt)
        except Exception:
            pass
        self.total_lab.adjustSize()
        self.total_lab.move(self.width() - self.viewportMargins().right() - self.total_lab.width() - 16, 70)

    def _show_cost(self, n):
        used = getattr(n, "used", None)
        self._update_total()
        n.cost_text = "  |  ".join(x for x in (("est. " + n.est) if getattr(n, "est", "") else "", ("used " + self.money(used)) if used else "") if x)
        if getattr(n,"run_btn",None) is not None:
            n.run_btn.setToolTip(("Stop" if n.busy else "Run this card") + ("\n" + n.cost_text if n.cost_text else ""))
        n.update()

    def _rates_file(self):
        return os.path.join(os.path.dirname(self.store), "credit_rates.json")

    def table_price(self, n):
        """Credits for the whole node from ComfyUI's published price list (per second x seconds x clips), or None."""
        req = getattr(n, "_cost_req", None)
        if not req:
            return None
        try:
            import comfy_prices
            mid, _, variant = req[0].partition("|")
            res, snd = (variant.split("|") + ["", ""])[:2]
            ps = comfy_prices.per_second(mid, res, snd == "snd")
            return ps * req[1] if ps else None
        except Exception:
            return None

    def learned_rate(self, n):
        """Credits a run of this kind used last time (for models the Router cannot quote), scaled to this node's settings."""
        req = getattr(n, "_cost_req", None)
        if not req:
            return None
        try:
            with open(self._rates_file(), encoding="utf-8") as f:
                r = json.load(f).get(req[0])
            return r * req[1] if r else None
        except Exception:
            return None

    def add_used(self, n, credits):
        """Called when a run has finished: what it really used, on the node and in the session total."""
        if credits is None:
            return
        req = getattr(n, "_cost_req", None)
        if req and req[1] and credits > 0:                 # remember the price per second / per picture of this model and setting
            try:
                try:
                    with open(self._rates_file(), encoding="utf-8") as f:
                        d = json.load(f)
                except Exception:
                    d = {}
                d[req[0]] = credits / float(req[1])
                with open(self._rates_file(), "w", encoding="utf-8") as f:
                    json.dump(d, f)
            except Exception:
                pass
        n.used = (getattr(n, "used", None) or 0.0) + credits
        try:
            self.win.refresh_balance(2500)
        except Exception:
            pass
        self._used_total += credits
        self.credit_lab.setText("Credits used this session: %s" % self.money(self._used_total))
        self.credit_lab.adjustSize()
        self.credit_lab.move(self.width() - self.viewportMargins().right() - self.credit_lab.width() - 16, 50)
        self._show_cost(n)

    # ---------- saving the workspace
    # ---------- undo / redo (snapshots of the whole board, taken a moment after each change)
    def _snap(self):
        return {"next": self._next, "nodes": [dict(n.to_json(), kind=n.kind, group_name=getattr(n,"group_name",""), folded=getattr(n,"folded",False), **({"sz": [n.w, n.h]} if n.user_size else {})) for n in self.nodes] + list(getattr(self,"_unloaded",[])), "wires": [[w.src.nid, w.dst.nid] for w in self.wires] + list(getattr(self,"_lost_wires",[])), "slots": [getattr(w, "slot", 0) for w in self.wires] + list(getattr(self,"_lost_slots",[]))}

    @staticmethod
    def _snap_key(d):
        return json.dumps({"n": [{k: v for k, v in x.items() if k not in ("history", "hi", "used", "took")} for x in d["nodes"]], "w": d["wires"], "s": d.get("slots")}, sort_keys=True, default=str)

    def _push_undo(self):
        if self._loading or any(getattr(n, "busy", False) for n in self.nodes):
            return
        try:
            cur = self._snap()
            key = self._snap_key(cur)
        except Exception:
            return
        last = getattr(self, "_last_snap", None)
        if last is None:
            self._last_snap, self._last_key = cur, key
            return
        if key != self._last_key:
            self._undo.append(last)
            del self._undo[:-60]
            self._redo.clear()
        self._last_snap, self._last_key = cur, key

    def _restore(self, data):
        keep = {n.nid: (list(getattr(n, "history", []) or []), getattr(n, "hi", -1)) for n in self.nodes}
        self._loading = True
        self._unloaded, self._lost_wires, self._lost_slots = [], [], []
        for w in list(self.wires):
            w.detach()
            self.wires.remove(w)
            self.scene().removeItem(w)
        for n in list(self.nodes):
            self.scene().removeItem(n)
        self.nodes.clear()
        by = {}
        self._next = int(data.get("next", self._next))
        for d in data.get("nodes", []):
            d = dict(d)
            if d.get("id") in keep and keep[d["id"]][0]:
                d["history"], d["hi"] = keep[d["id"]]          # results made since then stay on the node
            n = self._make(d, QPointF(d.get("x", 0), d.get("y", 0)), d["id"])
            if n:
                by[d["id"]] = n
        sl = data.get("slots") or []
        for k, (a, b) in enumerate(data.get("wires", [])):
            slot = sl[k] if k < len(sl) else None
            if a in by and b in by:
                try:
                    if self.connect_nodes(by[a], by[b], slot) is not None:
                        continue
                except Exception:
                    pass
            self._lost_wires.append([a,b])
            self._lost_slots.append(slot)
        self._loading = False
        self.hint.setVisible(not self.nodes)
        if getattr(self, "start", None) is not None:
            self.start.setVisible(not self.nodes)
            self.start.place()
        self._cost_t.start(300)
        self._last_snap, self._last_key = self._snap(), self._snap_key(self._snap())
        self.save()

    def undo(self):
        self._push_undo()                                      # a change made a moment ago counts too
        if any(getattr(n, "busy", False) for n in self.nodes):
            return
        if self._undo:
            self._redo.append(self._snap())
            self._restore(self._undo.pop())

    def redo(self):
        if any(getattr(n, "busy", False) for n in self.nodes):
            return
        if self._redo:
            self._undo.append(self._snap())
            self._restore(self._redo.pop())

    def touch(self):
        if not self._loading:
            self._save_t.start(700)
            self._cost_t.start(1200)

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.store), exist_ok=True)
            data = {"next": self._next, "nodes": [dict(n.to_json(), kind=n.kind, group_name=getattr(n,"group_name",""), folded=getattr(n,"folded",False), **({"sz": [n.w, n.h]} if n.user_size else {})) for n in self.nodes] + list(getattr(self, "_unloaded", [])), "wires": [[w.src.nid, w.dst.nid] for w in self.wires] + list(getattr(self, "_lost_wires", [])), "slots": [getattr(w, "slot", 0) for w in self.wires] + list(getattr(self, "_lost_slots", [])),
                    "pending_cards": list(getattr(self,"pending_cards",[])),
                    "shots": getattr(self,"shots",{}), "directions": getattr(self,"directions",{}),
                    "queue_paused": getattr(self,"queue_paused",False), "queue_active": getattr(self,"queue_active",None),
                    "camera": self._view_state(), "bookmarks": self._bookmarks, "panels": self._panel_state(),
                    "view": [self.horizontalScrollBar().value(), self.verticalScrollBar().value(), self.transform().m11()]}
            from production_core import save_workspace
            save_workspace(self.store, json.dumps(data).encode("utf-8"))
            if hasattr(self,"chrome"):
                self.chrome.saved.setText("Workspace saved")
            return True
        except Exception as exc:
            if hasattr(self,"chrome"):
                self.chrome.saved.setText("Save failed")
            self.win.toast(f"Workspace save failed: {exc}")
            return False

    def open_store(self, path):
        """Switches to another workspace file (another project): saves this one, clears the canvas, loads the other."""
        self.save()
        self._save_t.stop()
        self.setUpdatesEnabled(False)                              # one repaint at the end, not one for every card taken away and put in
        try:
            self._open_store(path)
        finally:
            self.setUpdatesEnabled(True)
            self.viewport().update()

    def _open_store(self, path):
        self.solo_action.setChecked(False)
        self._loading = True
        for w in list(self.wires):
            w.detach()
            self.wires.remove(w)
            self.scene().removeItem(w)
        for x in list(self.nodes):
            self.scene().removeItem(x)
        self.nodes.clear()
        self._next = 1
        self._undo, self._redo = [], []
        self._loading = False
        self.store = path
        if hasattr(self,"nav"):
            self.nav.anim.stop()
            self.nav.back.clear()
            self.nav.forward.clear()
            self.nav.hover=self.nav.preview_card=self.nav.candidate=None
            self.nav.sizes.update(Tools=244,Properties=302)
        if hasattr(self,"chrome"):
            self.chrome.saved.setText("Workspace")
        self._unloaded, self._lost_wires, self._lost_slots, self.pending_cards = [], [], [], []
        self.shots, self.directions = {}, {}
        self.queue_paused, self.queue_active = False, None
        self._bookmarks = {}
        self._before_cinema = {}
        self._restore_panels({})
        self.load()
        self.film.refresh()
        self.hint.setVisible(not self.nodes)
        if getattr(self, "start", None) is not None:
            self.start.setVisible(not self.nodes)
            self.start.place()

    def load(self):
        from production_core import load_workspace
        data = load_workspace(self)
        if data is None:
            return
        self.shots = {k:v for k,v in (data.get("shots") or {}).items() if isinstance(v,list) and all(isinstance(x,str) for x in v)} if isinstance(data.get("shots"),dict) else {}
        self.directions = {k:v for k,v in data["directions"].items() if isinstance(v,dict)} if isinstance(data.get("directions"),dict) else {}
        self.queue_active = None
        self.queue_paused = bool(data.get("queue_paused") or data.get("queue_active") is not None)
        if data.get("queue_active") is not None:
            self.win.toast("Interrupted queue. Check provider history before resuming in Production.")
        self.pending_cards = list(dict.fromkeys(i for i in data.get("pending_cards", []) if isinstance(i,(str,int))))
        self._loading = True
        self._unloaded = []
        by = {}
        self._next = int(data.get("next", 1))
        for d in data.get("nodes", []):
            n = self._make(d, QPointF(d.get("x", 0), d.get("y", 0)), d["id"])
            if n:
                by[d["id"]] = n
        sl = data.get("slots") or []
        self._lost_wires, self._lost_slots = [], []
        for k, (a, b) in enumerate(data.get("wires", [])):
            slot = sl[k] if k < len(sl) else None
            if a in by and b in by:
                try:
                    if self.connect_nodes(by[a], by[b], slot) is not None:
                        continue
                except Exception:
                    pass
            self._lost_wires.append([a,b])
            self._lost_slots.append(slot)
        self._loading = False
        self._cost_t.start(1500)
        self.hint.setVisible(not self.nodes)
        if getattr(self, "start", None) is not None:
            self.start.setVisible(not self.nodes)
            self.start.place()
        self._last_snap, self._last_key = self._snap(), self._snap_key(self._snap())
        self._bookmarks = data.get("bookmarks") if isinstance(data.get("bookmarks"), dict) else {}
        self._restore_panels(data.get("panels"))
        store = self.store
        def restore_view():
            if self.store != store or self._restore_camera(data.get("camera")):
                return
            legacy = data.get("view")
            if isinstance(legacy, list) and len(legacy) == 3:
                x, y, zoom = legacy
                if all(type(v) in (float,int) and math.isfinite(v) and abs(v)<2**31 for v in legacy) and 0 < zoom <= 3:
                    self.setTransform(QTransform.fromScale(zoom,zoom))
                    self.horizontalScrollBar().setValue(int(x))
                    self.verticalScrollBar().setValue(int(y))
                    return
            self.fit_all()
        QTimer.singleShot(0, self, restore_view)

    def _make(self, d, pos, nid=None):
        try:
            n = self._make_(d, pos, nid)
        except Exception:
            import traceback
            traceback.print_exc()
            if not hasattr(self, "_unloaded"):
                self._unloaded = []
            self._unloaded.append(dict(d))                      # kept exactly as saved, written back with the workspace, so nothing is lost
            return None
        if n is None and self._loading and d.get("path"):
            self._unloaded.append(dict(d))
        if n is not None:
            n.group_name = d.get("group_name", "")
            n.folded = bool(n.group_name and d.get("folded"))
            if n.folded:
                n.setOpacity(0.0)
        if n is not None and hasattr(n,"scene_btn") and d.get("scene_lock"):
            import scene_lock_ui
            n.scene_lock = d["scene_lock"]
            scene_lock_ui.update_button(n)
        if n is not None and d.get("sz"):
            n.apply_size(d["sz"][0], d["sz"][1])
        if n is not None and d.get("tag") in TAGS:
            n.tag = d["tag"]
        if n is not None and d.get("ef") and getattr(n, "edit_cb", None) is not None:
            n.edit_cb.setChecked(True)
        return n

    def _make_(self, d, pos, nid=None):
        """Build a node from its saved data (used when loading and when duplicating)."""
        k = d.get("kind")
        if k == "vedit":                                   # the Video editor is on hold: old saved cards are left out
            return None
        if k in MAKERS:
            return MAKERS[k](self, d, pos, nid)
        if k in self.TOOLS:
            n = self.add_tool(k, pos, nid, d.get("title"))
            n.load_extra(d)
            hist = d.get("history", [])
            if d.get("took"):
                n.took = dict(d["took"])
            n.history = hist if k in ("assistant", "agent") else [p for p in hist if os.path.exists(p)]
            if n.history:
                n.show_history(d.get("hi", len(n.history) - 1))
            elif d.get("path") and os.path.exists(d["path"]):
                n.set_picture(d["path"])
            return n
        if k in ("text", "list", "note"):
            n = self.add_text(pos, k, nid, d.get("title"))
            n.edit.setPlainText(d.get("text", ""))
            return n
        if d.get("path") and os.path.exists(d["path"]):
            n = self.add_image(d["path"], pos, nid, d.get("title"))
            if n is not None and d.get("orig_path"):
                n.orig_path = d["orig_path"]
                n.mark_legend = list(d.get("mark_legend") or [])
                n.pic_marks = list(d.get("pic_marks") or [])
            if n is not None:
                n.room_shot = bool(d.get("room_shot"))
                n.room_live = bool(d.get("room_live"))
                n.room_proj = bool(d.get("room_proj"))
            if n is not None and d.get("site"):
                n.site = True
                n.site_facts = d.get("site_facts", "")
                n.depth = bool(d.get("depth"))
            return n
        return None

    def _copy_card(self, n, position):
        d = dict(n.to_json(), kind=n.kind, **({"sz": [n.w, n.h]} if n.user_size else {}))
        d["title"] = n.title + " copy"
        copy = self._make(d, position)
        if copy:
            self.scene().clearSelection()
            copy.setSelected(True)

    def duplicate_selected(self):
        for n in [x for x in self.scene().selectedItems() if isinstance(x, Node)]:
            self._copy_card(n, n.pos() + QPointF(40, 40))

    def refresh_models(self):
        self._media_key = None
        names = self.win.model_names()
        for n in self.nodes:
            if isinstance(n, GenNode):
                n.fill_models(names)


MENU_HOOKS = []              # functions(canvas, menu, node) that add right-click entries (node_extras)
MAKERS = {}                  # kind -> function(canvas, saved data, pos, id) that rebuilds a node when a workspace is loaded (filled by node_media)
COSTERS = {}                 # kind -> function(canvas, node) giving (router model id, request body, number of runs), a note text, or None
RUNNERS = {}                 # kind -> function(canvas, node) that starts the node (filled by node_media)
EXTRA_ENTRIES = []           # (kind, title, description, input types) for the add menu and Spotlight (filled by node_media)
import node_media  # noqa: E402,F401
import node_rtx  # noqa: E402,F401  (Neural Enhancer: DLSS through Visual Enhancer)
import node_vedit  # noqa: E402,F401  (the Video Editor)  (registers the video nodes and the picture-editing nodes)
import node_timeline  # noqa: E402,F401  (the Video Timeline)
import node_mark  # noqa: E402,F401  (Mark & Edit, Area Upscale, Video Frame)
import node_region  # noqa: E402,F401  (Redo Region: redo only a boxed part of a picture)
import ai_ui  # noqa: E402,F401  (Prompt Agent, voice)
import node_extras  # noqa: E402,F401  (backups, chains, batch, compare, check, client sheet, health light)
import node_photofx  # noqa: E402,F401  (Depth of field and Lens FX on any picture)
import node_looklock  # noqa: E402,F401  (time-of-day set and the project style lock)
import node_angle  # noqa: E402,F401  (Match Angle: same plants and surroundings from a new camera position)
import node_roomangle  # noqa: E402,F401  (Match Angle (Room): interior shots with reference, new shot and depth map)
import node_context  # noqa: E402,F401  (Fill the surroundings: neighbours, empty plot and street, redrawn by name)
import node_upscale_plus  # noqa: E402,F401  (Upscale presets, source matching, skin smoothing)
import node_timeline_plus  # noqa: E402,F401  (Video Timeline: fades)
import node_timeline_edit  # noqa: E402,F401  (Video Timeline: edit part of a clip, timeline editor)
import ux_pack  # noqa: E402,F401  (guided start, samples, compact view, stars, shortcuts, What's new, reports)
