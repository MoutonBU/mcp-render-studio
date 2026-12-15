"""Mark & Edit, Area Upscale, Last frame, and the prompt builder (presets and RAL colours) for the Workspace."""
import look as _palette
import math
import os
import time
from types import SimpleNamespace

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPen, QPixmap, QPolygonF, QTransform
from PySide6.QtWidgets import (QComboBox, QDialog, QFileDialog, QGraphicsPixmapItem, QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QTabWidget, QToolButton, QVBoxLayout, QWidget)

import cloud_client
import node_media
from node_canvas import COSTERS, EXTRA_ENTRIES, MAKERS, RUNNERS, ENTRY_STYLE, GenNode, NodeCanvas, _png
from node_media import _img_cost, combo, local_call, pics_in, row2, run_ffmpeg, tiny_png, videos_in

MARK_COL = "#ff4d4d"
MOVE_COL = "#27d3ff"


# ------------------------------------------------------------------ moving objects: a marked object (selected area, box, circle, pin) gets a new place, shown as a cyan box
def _mask_bbox(path):
    import numpy as np
    g = QImage(path).convertToFormat(QImage.Format.Format_Grayscale8)
    w, h, bpl = g.width(), g.height(), g.bytesPerLine()
    a = np.frombuffer(g.constBits(), np.uint8).reshape(h, bpl)[:, :w]
    ys, xs = np.where(a > 127)
    if not len(xs):
        return None
    return (xs.min() / float(w), ys.min() / float(h), (xs.max() + 1) / float(w), (ys.max() + 1) / float(h))


def refs_of(m):
    """Every reference picture attached to a mark (the one from the row's button, then the ones added with the + in the popover)."""
    out = [m["ref"]] if m.get("ref") else []
    return out + [r for r in (m.get("refs") or []) if r and r not in out]


def _glass_box(p, r, u, strong=True, back=False):
    """A frosted glass box with rounded edges and a thin white outline (the look of the area selections in the reference video)."""
    rad = max(6 * u, min(min(r.width(), r.height()) * 0.2, 46 * u))
    if back:
        p.setPen(QPen(QColor(255, 255, 255, 95), 1.6 * u))
        p.setBrush(QColor(255, 255, 255, 16))
        p.drawRoundedRect(r.translated(15 * u, -15 * u), rad, rad)
    p.setPen(QPen(QColor(255, 255, 255, 235 if strong else 175), 2.2 * u))
    p.setBrush(QColor(255, 255, 255, 52 if strong else 30))
    p.drawRoundedRect(r, rad, rad)


def _glass_pill(p, x, y, text, u):
    f = QFont(p.font())
    f.setBold(False)
    f.setPixelSize(max(9, int(13 * u)))
    p.setFont(f)
    tw = QFontMetricsF(f).horizontalAdvance(text)
    h = 26 * u
    r = QRectF(x, y, tw + 46 * u, h)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(24, 24, 24, 238))
    p.drawRoundedRect(r, h / 2, h / 2)
    p.setPen(QColor("#ffffff"))
    p.drawText(QRectF(x + 14 * u, y, tw + 6 * u, h), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, text)
    p.setPen(QColor("#c9c9c9"))
    p.drawText(QRectF(r.right() - 26 * u, y, 20 * u, h), Qt.AlignmentFlag.AlignCenter, "\u00d7")


def _glass_mark(p, W, H, i, m, sel, u, img=None):
    bb = mark_bbox(m)
    if not bb:
        return
    if m.get("kind") == "region":
        import node_marksam
        node_marksam.paint_region(p, W, H, m, QColor(255, 255, 255))
    src = QRectF(bb[0] * W, bb[1] * H, (bb[2] - bb[0]) * W, (bb[3] - bb[1]) * H)
    g = dest_geom(m)
    ar = _ar(m)
    p.save()
    _glass_box(p, src, u, strong=not g)
    if g:
        pts = [QPointF(x * W, y * H) for x, y in geom_points(g, ar)[0]]
        dot = QPen(QColor(255, 255, 255, 190), 1.7 * u)                           # dotted lines from the corners of the old place to the corners of the new one
        dot.setDashPattern([1.2, 3.2])
        dot.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(dot)
        for a, b in zip((src.topLeft(), src.topRight(), src.bottomRight(), src.bottomLeft()), pts):
            p.drawLine(a, b)
        p.save()
        p.translate(g[0] / ar * W, g[1] * H)
        p.rotate(g[4])
        w_, h_ = g[2] * 2 / ar * W, g[3] * 2 * H
        _glass_box(p, QRectF(-w_ / 2, -h_ / 2, w_, h_), u, strong=True, back=True)
        p.restore()
        if img is not None:                                                         # the object itself, cut out, at its new place, size, turn and mirror: what you see is what the model is asked for
            try:
                pc = _piece_of(img, m, W, H)
                if pc is not None:
                    sc = float(m.get("scale") or 1.0)
                    tr = QTransform()
                    tr.translate(g[0] / ar * W, g[1] * H)
                    tr.rotate(g[4])
                    tr.scale(-sc if m.get("flip") else sc, sc)
                    tr.translate(-pc.width() / 2.0, -pc.height() / 2.0)
                    p.save()
                    p.setOpacity(0.82)
                    p.setTransform(tr, True)
                    p.drawImage(0, 0, pc)
                    p.restore()
            except Exception:
                pass
        mr = move_rect(m)
        _glass_pill(p, mr[0] * W, mr[3] * H + 8 * u, "%d  \u2725 Move Selected area" % (i + 1), u)
    else:
        lab = m.get("label") if m.get("label") and m.get("label") != "selected object" else "Selected area"
        _glass_pill(p, src.left(), src.bottom() + 8 * u, "%d  %s" % (i + 1, lab), u)
    if i == sel:
        cg = cur_geom(m, ar)
        cp, hnd = geom_points(cg, ar)
        hs = 8 * u
        top = QPointF((cp[0][0] + cp[1][0]) / 2 * W, (cp[0][1] + cp[1][1]) / 2 * H)
        hp = QPointF(hnd[0] * W, hnd[1] * H)
        p.setPen(QPen(QColor(255, 255, 255, 170), 1.4 * u))
        p.drawLine(top, hp)
        p.setPen(QPen(QColor(0, 0, 0, 70), 1.0 * u))
        p.setBrush(QColor("#ffffff"))
        for x, y in cp:
            p.drawRoundedRect(QRectF(x * W - hs / 2, y * H - hs / 2, hs, hs), 1.5 * u, 1.5 * u)
        p.drawEllipse(hp, hs * 0.85, hs * 0.85)
    p.restore()


def _piece_of(img, m, W, H):
    """The marked object cut out of the picture (its mask when it was picked with SAM, otherwise its box), as a see-through piece sized for a W x H picture."""
    bb = mark_bbox(m)
    if not bb:
        return None
    x1, y1 = int(bb[0] * W), int(bb[1] * H)
    w, h = max(2, int((bb[2] - bb[0]) * W)), max(2, int((bb[3] - bb[1]) * H))
    piece = img.scaled(W, H).copy(x1, y1, w, h).convertToFormat(QImage.Format.Format_ARGB32) if (img.width(), img.height()) != (W, H) else img.copy(x1, y1, w, h).convertToFormat(QImage.Format.Format_ARGB32)
    mp = m.get("mask") or ""
    if m.get("kind") == "region" and mp and os.path.exists(mp):
        mk = QImage(mp).scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).copy(x1, y1, w, h)
        piece.setAlphaChannel(mk.convertToFormat(QImage.Format.Format_Grayscale8))
    return piece


def mark_bbox(m):
    """(x1, y1, x2, y2) in 0..1 around what a mark points at; None for marks that cannot be moved (arrows, free drawing)."""
    if m.get("bb"):
        return tuple(m["bb"])
    k = m.get("kind")
    if k == "region":
        p = m.get("mask") or ""
        return _mask_bbox(p) if p and os.path.exists(p) else None
    if k in ("box", "circle"):
        x1, y1, x2, y2 = m["x"], m["y"], m.get("x2", m["x"]), m.get("y2", m["y"])
        return (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))
    if k == "pin":
        return (max(0.0, m["x"] - 0.04), max(0.0, m["y"] - 0.04), min(1.0, m["x"] + 0.04), min(1.0, m["y"] + 0.04))
    return None


def _ar(m):
    return float(m.get("ar") or 1.5)


def dest_geom(m):
    """(centre x, centre y, half width, half height, turn in degrees clockwise) of where a moved object goes, in a space where the picture is as high as 1 and as wide as its aspect ratio (so a turn is a true turn). None when it does not move."""
    bb = mark_bbox(m) if m.get("move") else None
    if not bb:
        return None
    ar, sc = _ar(m), float(m.get("scale") or 1.0)
    return (((bb[0] + bb[2]) / 2 + m["move"][0]) * ar, (bb[1] + bb[3]) / 2 + m["move"][1], (bb[2] - bb[0]) * ar / 2 * sc, (bb[3] - bb[1]) / 2 * sc, float(m.get("rot") or 0.0))


def cur_geom(m, ar=None):
    """The geometry the handles sit on: the destination when it moves, else the marked area itself."""
    g = dest_geom(m)
    if g:
        return g
    bb = mark_bbox(m)
    ar = ar or _ar(m)
    return (((bb[0] + bb[2]) / 2) * ar, (bb[1] + bb[3]) / 2, (bb[2] - bb[0]) * ar / 2, (bb[3] - bb[1]) / 2, 0.0)


ROT_OFF = 0.045                                                                  # the turn handle sits this far (picture heights) above the box


def geom_points(g, ar):
    """The four corners (top left, top right, bottom right, bottom left) in 0..1 of the picture, and the turn handle."""
    cx, cy, hw, hh, rot = g
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    pts = [((cx + dx * ca - dy * sa) / ar, cy + dx * sa + dy * ca) for dx, dy in ((-hw, -hh), (hw, -hh), (hw, hh), (-hw, hh))]
    hnd = ((cx + (hh + ROT_OFF) * sa) / ar, cy - (hh + ROT_OFF) * ca)
    return pts, hnd


def dest_poly(m):
    g = dest_geom(m)
    return geom_points(g, _ar(m))[0] if g else None


def move_rect(m):
    """The box (0..1) that takes in the destination of a moved mark, or None."""
    pts = dest_poly(m)
    if not pts:
        return None
    xs, ys = [q[0] for q in pts], [q[1] for q in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def move_words(m):
    dx, dy = m["move"]
    parts = []
    if abs(dx) > 0.02:
        parts.append("to the right" if dx > 0 else "to the left")
    if abs(dy) > 0.02:
        parts.append("lower in the frame (closer to the camera)" if dy > 0 else "higher in the frame (further from the camera)")
    return " and ".join(parts) or "a little"


def moves_collage(img, marks):
    """The picture with every moved object cut out and pasted at its new place: a rough guide of exact position and size for the model. None when nothing moves."""
    mv = [m for m in marks if m.get("move") and mark_bbox(m)]
    if not mv:
        return None
    W, H = img.width(), img.height()
    out = img.convertToFormat(QImage.Format.Format_RGB32)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    for m in mv:
        b = mark_bbox(m)
        x1, y1 = int(b[0] * W), int(b[1] * H)
        w, h = max(2, int((b[2] - b[0]) * W)), max(2, int((b[3] - b[1]) * H))
        piece = img.copy(x1, y1, w, h).convertToFormat(QImage.Format.Format_ARGB32)
        mp = m.get("mask") or ""
        if m.get("kind") == "region" and mp and os.path.exists(mp):
            mk = QImage(mp).scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).copy(x1, y1, w, h)
            piece.setAlphaChannel(mk.convertToFormat(QImage.Format.Format_Grayscale8))
        g = dest_geom(m)
        sc = float(m.get("scale") or 1.0)
        tr = QTransform()
        tr.translate(g[0] / _ar(m) * W, g[1] * H)
        tr.rotate(g[4])
        tr.scale(-sc if m.get("flip") else sc, sc)
        tr.translate(-w / 2.0, -h / 2.0)
        p.setTransform(tr)
        p.drawImage(0, 0, piece)
        p.resetTransform()
    p.end()
    return out


# ------------------------------------------------------------------ drawing marks (the same code paints the node, the dialog and the picture sent to the model)
def draw_marks(p, W, H, marks, sel=-1, numbers=True, glass=False, img=None):
    """marks: dicts with kind pin|arrow|box|circle|draw|region and coordinates 0..1 of the picture. W, H: size of the area they are painted on."""
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    u = max(W, H) / 1000.0
    lw = max(2.0, 3.2 * u)
    rad = max(9.0, 15 * u)
    f = QFont(p.font())
    f.setBold(True)
    f.setPixelSize(int(rad * 1.25))
    p.setFont(f)
    for i, m in enumerate(marks):
        if glass and m.get("kind") in ("region", "box", "circle", "pin"):
            _glass_mark(p, W, H, i, m, sel, u, img)
            continue
        col = QColor("#ffd84d" if i == sel else MARK_COL)
        x1, y1 = m["x"] * W, m["y"] * H
        if m.get("kind") == "region":
            import node_marksam
            node_marksam.paint_region(p, W, H, m, col)
        pen = QPen(col, lw)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        k = m.get("kind", "pin")
        if k == "arrow":
            x2, y2 = m.get("x2", m["x"]) * W, m.get("y2", m["y"]) * H
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))
            ang = math.atan2(y2 - y1, x2 - x1)
            hl = rad * 1.6
            pts = [QPointF(x2, y2), QPointF(x2 - hl * math.cos(ang - 0.45), y2 - hl * math.sin(ang - 0.45)), QPointF(x2 - hl * math.cos(ang + 0.45), y2 - hl * math.sin(ang + 0.45))]
            p.setBrush(col)
            p.drawPolygon(QPolygonF(pts))
        elif k == "circle":
            x2, y2 = m.get("x2", m["x"]) * W, m.get("y2", m["y"]) * H
            p.drawEllipse(QRectF(QPointF(min(x1, x2), min(y1, y2)), QPointF(max(x1, x2), max(y1, y2))))
            x1, y1 = min(x1, x2), min(y1, y2)
        elif k == "draw":
            pts = m.get("pts") or []
            if len(pts) > 1:
                p.drawPolyline(QPolygonF([QPointF(a * W, b * H) for a, b in pts]))
        elif k == "box":
            x2, y2 = m.get("x2", m["x"]) * W, m.get("y2", m["y"]) * H
            p.drawRoundedRect(QRectF(QPointF(min(x1, x2), min(y1, y2)), QPointF(max(x1, x2), max(y1, y2))), 4 * u, 4 * u)
            x1, y1 = min(x1, x2), min(y1, y2)
        mr = move_rect(m)
        if mr:                                                                  # where it goes: a cyan box, an arrow from the old place, and the number with an arrow
            bb = mark_bbox(m)
            cpen = QPen(QColor(MOVE_COL), lw)
            cpen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(cpen)
            fillc = QColor(MOVE_COL)
            fillc.setAlpha(46)
            p.setBrush(fillc)
            p.drawPolygon(QPolygonF([QPointF(x * W, y * H) for x, y in dest_poly(m)]))
            ca, cb = QPointF((bb[0] + bb[2]) / 2 * W, (bb[1] + bb[3]) / 2 * H), QPointF((mr[0] + mr[2]) / 2 * W, (mr[1] + mr[3]) / 2 * H)
            p.setPen(QPen(QColor(MOVE_COL), lw))
            p.drawLine(ca, cb)
            ang = math.atan2(cb.y() - ca.y(), cb.x() - ca.x())
            hl = rad * 1.6
            p.setBrush(QColor(MOVE_COL))
            p.drawPolygon(QPolygonF([cb, QPointF(cb.x() - hl * math.cos(ang - 0.45), cb.y() - hl * math.sin(ang - 0.45)), QPointF(cb.x() - hl * math.cos(ang + 0.45), cb.y() - hl * math.sin(ang + 0.45))]))
            tx, ty = mr[0] * W, mr[1] * H
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(tx, ty), rad * 1.15, rad)
            p.setPen(QColor("#06323d"))
            p.drawText(QRectF(tx - rad * 1.15, ty - rad, rad * 2.3, rad * 2), Qt.AlignmentFlag.AlignCenter, "%d>" % (i + 1))
        if numbers or k == "pin":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawEllipse(QPointF(x1, y1), rad, rad)
            p.setPen(QColor("#ffffff") if i != sel else QColor("#222222"))
            p.drawText(QRectF(x1 - rad, y1 - rad, rad * 2, rad * 2), Qt.AlignmentFlag.AlignCenter, str(i + 1))


def marked_image(img, marks, limit=2048):
    if max(img.width(), img.height()) > limit:
        img = img.scaled(limit, limit, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    out = img.convertToFormat(QImage.Format.Format_RGB32)
    p = QPainter(out)
    draw_marks(p, out.width(), out.height(), marks)
    p.end()
    return out


# ------------------------------------------------------------------ the marking window
class MarkView(QGraphicsView):
    def __init__(self, dlg):
        super().__init__()
        self.dlg = dlg
        self.setScene(QGraphicsScene(self))
        self.item = QGraphicsPixmapItem()
        self.scene().addItem(self.item)
        self.setRenderHints(QPainter.RenderHint.SmoothPixmapTransform | QPainter.RenderHint.Antialiasing)
        self.setStyleSheet(_palette.theme_qss("background:#0a0a09;border:1px solid #2a2721;"))
        self._start = None
        self._cur = None
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setMouseTracking(True)
        self.viewport().setMouseTracking(True)

    def show_image(self, img):
        self.item.setPixmap(QPixmap.fromImage(img))
        self.scene().setSceneRect(0, 0, img.width(), img.height())
        self.fit()

    def fit(self):
        self.fitInView(self.scene().sceneRect(), Qt.AspectRatioMode.KeepAspectRatio)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.fit()
        try:
            self.dlg._sync_pop()
        except Exception:
            pass

    def _norm(self, e):
        pt = self.mapToScene(e.position().toPoint())
        r = self.scene().sceneRect()
        return QPointF(min(1.0, max(0.0, pt.x() / r.width())), min(1.0, max(0.0, pt.y() / r.height())))

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._start = self._norm(e)
            self._cur = self._start
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._start is not None:
            self._cur = self._norm(e)
            self.dlg.preview_drag(self._start, self._cur)
            return
        if self.dlg.tool in ("select", "move"):
            self.dlg.hover(self._norm(e))
        super().mouseMoveEvent(e)

    def wheelEvent(self, e):
        if self.dlg.tool in ("select", "move") and self.dlg.cycle(1 if e.angleDelta().y() > 0 else -1):
            e.accept()
            return
        super().wheelEvent(e)

    def leaveEvent(self, e):
        self.dlg.clear_hover()
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if self._start is not None and e.button() == Qt.MouseButton.LeftButton:
            a, b = self._start, self._norm(e)
            self._start = None
            self.dlg.finish_drag(a, b)
            return
        super().mouseReleaseEvent(e)


class MarkDialog(QDialog):
    """Pins, arrows and boxes on a picture, each with its own instruction and an optional reference picture. region=True: one box only (for Area Upscale)."""

    def __init__(self, parent, img, marks, region=False, canvas=None, img_path="", gen_models=None):
        super().__init__(parent)
        self.gen_model = ""
        self._gen_models = gen_models
        self.canvas, self.img_path = canvas, img_path
        self._sam_cache, self._sam_busy, self._pts, self._worker = {}, False, [], None
        self._mv_i, self._mv_add, self._mask_img, self._hd = None, False, {}, None
        self.setWindowTitle("Select the area" if region else "Mark the picture")
        self.resize(1180, 760)
        self.img, self.region = img, region
        self.marks = [dict(m) for m in marks]
        self.tool = "box" if region else ("select" if canvas is not None else "pin")
        self.setStyleSheet(_palette.theme_qss("QDialog{background:#0d0d0c;} QLabel{color:#eceef0;} QLineEdit,QPlainTextEdit{background:#0a0a09;color:#eceef0;border:1px solid #2a2721;border-radius:8px;padding:4px;}"
                           "QPushButton,QToolButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:5px 12px;}"
                           "QPushButton:hover,QToolButton:hover{border-color:#b39a55;} QToolButton:checked{background:#b39a55;color:#1a1608;border-color:#b39a55;}"))
        lay = QHBoxLayout(self)
        left = QVBoxLayout()
        bar = QHBoxLayout()
        self.tools = {}
        for key, lab, tip in (("select", "Select", "Click an object or surface (floor, chair, duvet, lamp, curtain...) and SAM 3 outlines the whole of it"), ("pin", "Pin", "Click on an object"),
                              ("arrow", "Arrow", "Drag from the object to where it points"), ("box", "Box", "Drag a box around the object or area"),
                              ("circle", "Circle", "Drag a circle or oval around the object"), ("draw", "Draw", "Draw round or over an area freehand"),
                              ("move", "Move", "Click an object to select it (or drag a box round it), then drag it to where it should go. A cyan box shows the new place; the AI moves it there and fills the gap behind it")):
            if region and key != "box":
                continue
            b = QToolButton()
            b.setText(lab)
            b.setToolTip(tip)
            b.setCheckable(True)
            b.setChecked(key == self.tool)
            b.clicked.connect(lambda _=False, k=key: self.set_tool(k))
            self.tools[key] = b
            bar.addWidget(b)
        if not region:
            self.word = QLineEdit()
            self.word.setPlaceholderText("Optional: type a word to find with SAM 3 (slower)")
            self.word.setFixedWidth(230)
            self.word.setToolTip("Optional. Leave empty: clicking an object selects it instantly. Type a word (for example 'duvet' or 'table lamp') to have the SAM 3 engine find everything of that name instead; that is slower.")
            bar.addWidget(self.word)
        self.sam_msg = QLabel("")
        self.sam_msg.setStyleSheet(_palette.theme_qss("color:#d9c27a;"))
        bar.addWidget(self.sam_msg)
        bar.addStretch(1)
        hint = QLabel("Drag on the picture to select the area you want to upscale." if region else "Pick a tool, mark an object, then type what should happen to it on the right.")
        hint.setStyleSheet("color:#9aa0a8;")
        bar.addWidget(hint)
        left.addLayout(bar)
        self.view = MarkView(self)
        left.addWidget(self.view, 1)
        self._pop_for, self._pop_off = None, False
        if not region:
            self._build_pop()
        lay.addLayout(left, 3)
        right = QVBoxLayout()
        self.rows_host = QWidget()
        self.rows_host.setObjectName("hostbg")
        self.rows_host.setStyleSheet("QWidget#hostbg{background:#0d0d0c;}")
        self.rows = QVBoxLayout(self.rows_host)
        self.rows.setContentsMargins(0, 0, 0, 0)
        self.rows.setSpacing(8)
        self.rows.addStretch(1)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(self.rows_host)
        sc.setStyleSheet("QScrollArea{border:none;background:#0d0d0c;}")
        sc.viewport().setStyleSheet("background:#0d0d0c;")
        if not region:
            right.addWidget(QLabel("Instructions"))
            right.addWidget(sc, 1)
        else:
            self.info = QLabel("")
            self.info.setWordWrap(True)
            right.addWidget(self.info)
            right.addStretch(1)
        btns = QHBoxLayout()
        clear = QPushButton("Clear")
        clear.clicked.connect(self.clear_all)
        ok = QPushButton("Done")
        ok.setStyleSheet(_palette.theme_qss("background:#b39a55;color:#1a1608;border-color:#b39a55;font-weight:700;"))
        ok.clicked.connect(self.accept)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        btns.addWidget(clear)
        btns.addStretch(1)
        btns.addWidget(cancel)
        btns.addWidget(ok)
        if gen_models and not region:
            gl = QHBoxLayout()
            self.gen_combo = QComboBox()
            self.gen_combo.addItems(gen_models)
            self.gen_combo.setToolTip("The AI model that makes the new picture from your marks")
            gl.addWidget(self.gen_combo, 1)
            gb = self.gen_btn = QPushButton("Generate")
            gb.setStyleSheet(_palette.theme_qss("background:#b39a55;color:#1a1608;border-color:#b39a55;font-weight:700;"))
            gb.setToolTip("Done, and send the marked picture straight to an Image Generator with this model and generate")
            gb.clicked.connect(self._generate)
            gl.addWidget(gb)
            right.addLayout(gl)
        right.addLayout(btns)
        lay.addLayout(right, 1)
        self._rows = []
        self.sel = -1
        self._fast, self._prep, self._cands, self._ci, self._hov_busy, self._hov_pending, self._hov_pt, self._pending_click = None, None, [], 0, False, None, None, None
        self.rebuild_rows()
        self.redraw()
        if not region and canvas is not None:
            self.start_prepare()

    # ---- instant selection (MobileSAM in the program): ready a second after the window opens
    def start_prepare(self):
        import node_marksam
        self._prep = node_marksam.PrepThread(self.img)
        self._prep.progress.connect(self.sam_msg.setText)
        self._prep.done.connect(self.prepared)
        self._prep.start()
        self.sam_msg.setText("Getting the picture ready for selecting...")

    def prepared(self, obj, err):
        self._prep = None
        if obj is None:
            self._fast = None
            self.sam_msg.setText("Instant select is not available: %s  -- Select will use the slower SAM 3 engine instead." % err[:300])
            self.sam_msg.setWordWrap(True)
            self.sam_msg.setToolTip(err)
            return
        self._fast = obj
        self.sam_msg.setText("Ready: move over an object and click it. Mouse wheel = smaller or bigger piece. Shift+click adds to the last selection.")
        if self._pending_click is not None:
            a, self._pending_click = self._pending_click, None
            self.start_select(a)

    def hover(self, a):
        if self._fast is None or self.region or self.tool not in ("select", "move"):
            return
        if self._hov_busy:
            self._hov_pending = a
            return
        self._hov_busy = True
        import node_marksam
        th = node_marksam.PointThread(self._fast, a)
        th.done.connect(self._hovered)
        th.finished.connect(th.deleteLater)
        self._hov_th = th
        th.start()

    def _hovered(self, a, cands, best, err):
        self._hov_busy = False
        if cands:
            self._cands, self._ci, self._hov_pt = cands, best, a
            self.redraw()
        p, self._hov_pending = self._hov_pending, None
        if p is not None:
            self.hover(p)

    def clear_hover(self):
        if self._cands:
            self._cands = []
            self.redraw()

    def cycle(self, d):
        if not self._cands:
            return False
        self._ci = (self._ci + d) % len(self._cands)
        self.redraw()
        return True

    def _generate(self):
        self.gen_model = self.gen_combo.currentText()
        self.accept()

    def set_tool(self, k):
        self.tool = k
        for kk, b in self.tools.items():
            b.setChecked(kk == k)
        self._sync_pop()

    def redraw(self, extra=None):
        base = self.img
        if max(base.width(), base.height()) > 1800:
            base = base.scaled(1800, 1800, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        out = base.convertToFormat(QImage.Format.Format_RGB32)
        p = QPainter(out)
        draw_marks(p, out.width(), out.height(), self.marks + ([extra] if extra else []), self.sel if not extra else -1, numbers=not self.region, glass=not self.region, img=base)
        if self._cands and self.tool in ("select", "move"):
            try:
                import fastsam
                mk = fastsam.mask_to_gray(self._cands[self._ci]).scaled(out.width(), out.height(), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
                layer = QImage(out.width(), out.height(), QImage.Format.Format_ARGB32)
                layer.fill(QColor("#ffcc33"))
                layer.setAlphaChannel(mk)
                p.setOpacity(0.5)
                p.drawImage(0, 0, layer)
                p.setOpacity(1.0)
            except Exception:
                pass
        p.end()
        self.view.show_image(out)
        self._sync_pop()

    # ---- the small describe box that floats under the selected area: what to change, references (+), move, delete
    def _pop_flip(self):
        if not (0 <= self.sel < len(self.marks)):
            return
        m = self.marks[self.sel]
        if m.get("flip"):
            m.pop("flip", None)
        else:
            m["flip"] = True
            if not m.get("move") and mark_bbox(m):
                m["move"] = [0.0, 0.0]                              # flipped on its own spot
        self.redraw()
        self.rebuild_rows()
        self._sync_pop()

    def _build_pop(self):
        from PySide6.QtWidgets import QFrame
        self.pop = QFrame(self.view.viewport())
        self.pop.setObjectName("pop")
        self.pop.setStyleSheet("QFrame#pop{background:#1b1b1b;border-radius:16px;}QLineEdit{background:transparent;border:none;color:#f2f2f2;padding:4px;font-size:13px;}"
                               "QToolButton,QPushButton{background:#2b2b2b;color:#f2f2f2;border:none;border-radius:15px;padding:0;font-size:14px;}QToolButton:hover,QPushButton:hover{background:#3a3a3a;}"
                               "QToolButton:checked{background:#f2f2f2;color:#111;}")
        v = QVBoxLayout(self.pop)
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(6)
        top = QHBoxLayout()
        self.pop_move = QToolButton()
        self.pop_move.setText("\u2725")
        self.pop_move.setCheckable(True)
        self.pop_move.setFixedSize(30, 30)
        self.pop_move.setToolTip("Move: drag the area to where it should go (a selected area can also just be dragged)")
        self.pop_move.clicked.connect(lambda: self.set_tool("move"))
        top.addWidget(self.pop_move)
        self.pop_flip = QToolButton()
        self.pop_flip.setText("\u21C6")
        self.pop_flip.setCheckable(True)
        self.pop_flip.setFixedSize(30, 30)
        self.pop_flip.setToolTip("Flip: mirror the object left to right (it stays where it is unless you also move it)")
        self.pop_flip.clicked.connect(self._pop_flip)
        top.addWidget(self.pop_flip)
        self.pop_del = QToolButton()
        self.pop_del.setText("\U0001F5D1")
        self.pop_del.setFixedSize(30, 30)
        self.pop_del.setToolTip("Remove this selection")
        self.pop_del.clicked.connect(lambda: self.remove(self.sel))
        top.addWidget(self.pop_del)
        top.addStretch(1)
        v.addLayout(top)
        row = QHBoxLayout()
        self.pop_edit = QLineEdit()
        self.pop_edit.setPlaceholderText("What do you want to change?")
        self.pop_edit.setMinimumWidth(230)
        self.pop_edit.textChanged.connect(self._pop_text)
        self.pop_edit.returnPressed.connect(self._pop_done)
        row.addWidget(self.pop_edit, 1)
        go = QPushButton("\u2192")
        go.setFixedSize(30, 30)
        go.setStyleSheet("QPushButton{background:#f2f2f2;color:#111;border-radius:15px;font-weight:700;}")
        go.setToolTip("Done with this one")
        go.clicked.connect(self._pop_done)
        row.addWidget(go)
        v.addLayout(row)
        self.pop_refs = QHBoxLayout()
        self.pop_refs.setSpacing(6)
        v.addLayout(self.pop_refs)
        self.pop.hide()

    def _pop_text(self, t):
        if 0 <= self.sel < len(self.marks):
            self.marks[self.sel]["text"] = t
            if self.sel < len(self._rows):
                e = self._rows[self.sel].edit
                if e.text() != t:
                    e.blockSignals(True)
                    e.setText(t)
                    e.blockSignals(False)

    def _pop_done(self):
        self._pop_off = True
        self.pop.hide()

    def _pop_add_ref(self):
        fs, _ = QFileDialog.getOpenFileNames(self, "Reference pictures: what it should change into", os.path.expanduser("~"), "Pictures (*.png *.jpg *.jpeg *.webp *.bmp)")
        if fs and 0 <= self.sel < len(self.marks):
            m = self.marks[self.sel]
            m["refs"] = (m.get("refs") or []) + [f for f in fs if f not in refs_of(m)]
            self.rebuild_rows()
            self._pop_for = None
            self.redraw()

    def _pop_del_ref(self, path):
        m = self.marks[self.sel]
        if m.get("ref") == path:
            m["ref"] = ""
        m["refs"] = [r for r in (m.get("refs") or []) if r != path]
        self.rebuild_rows()
        self._pop_for = None
        self.redraw()

    def _sync_pop(self):
        if getattr(self, "pop", None) is None:
            return
        m = self.marks[self.sel] if 0 <= self.sel < len(self.marks) else None
        if m is None or m.get("kind") not in ("region", "box", "circle", "pin") or not mark_bbox(m):
            self.pop.hide()
            return
        fresh = self._pop_for is not id(m)
        if fresh:
            self._pop_for, self._pop_off = id(m), False
            if self.pop_edit.text() != (m.get("text") or ""):
                self.pop_edit.blockSignals(True)
                self.pop_edit.setText(m.get("text") or "")
                self.pop_edit.blockSignals(False)
            while self.pop_refs.count():
                it = self.pop_refs.takeAt(0)
                if it.widget():
                    it.widget().deleteLater()
            for rp in refs_of(m):
                b = QToolButton()
                b.setFixedSize(46, 46)
                pm = QPixmap(rp)
                if not pm.isNull():
                    b.setIcon(pm.scaled(44, 44, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation))
                    b.setIconSize(b.size())
                b.setToolTip("Reference: %s (click to remove)" % os.path.basename(rp))
                b.clicked.connect(lambda _=False, rp=rp: self._pop_del_ref(rp))
                self.pop_refs.addWidget(b)
                b.show()
            plus = QToolButton()
            plus.setText("+")
            plus.setFixedSize(46, 46)
            plus.setStyleSheet("QToolButton{background:#2b2b2b;color:#f2f2f2;border-radius:12px;font-size:22px;}QToolButton:hover{background:#3a3a3a;}")
            plus.setToolTip("Add reference pictures: what this area should change into (a different dining set, a material, a plant...)")
            plus.clicked.connect(self._pop_add_ref)
            self.pop_refs.addWidget(plus)
            plus.show()
            self.pop_refs.addStretch(1)
        self.pop_move.setChecked(self.tool == "move")
        try:
            self.pop_flip.setChecked(bool(self.marks[self.sel].get("flip")) if 0 <= self.sel < len(self.marks) else False)
        except Exception:
            pass
        if self._pop_off or self._dragging_now():
            self.pop.hide()
            return
        self.pop.layout().activate()
        self.pop.adjustSize()
        bb = mark_bbox(m)
        mr = move_rect(m)
        if mr:
            bb = mr
        sr = self.view.scene().sceneRect()
        pt = self.view.mapFromScene(QPointF(bb[0] * sr.width(), bb[3] * sr.height()))
        vp = self.view.viewport().rect()
        x = max(6, min(pt.x(), vp.width() - self.pop.width() - 6))
        y = pt.y() + 40
        if y + self.pop.height() > vp.height() - 4:
            y = max(4, self.view.mapFromScene(QPointF(bb[0] * sr.width(), bb[1] * sr.height())).y() - self.pop.height() - 8)
        self.pop.move(int(x), int(y))
        self.pop.show()
        self.pop.raise_()
        if fresh and not m.get("text"):
            QTimer.singleShot(0, self.pop_edit.setFocus)

    def _dragging_now(self):
        return self.view._start is not None

    def _hit(self, a):
        """(index of the mark under the point, True when the point is on its cyan destination box), or (None, False)."""
        W, H = self.img.width(), self.img.height()
        for i in range(len(self.marks) - 1, -1, -1):
            m = self.marks[i]
            if m.get("kind") in ("arrow", "draw"):
                continue
            mr = move_rect(m)
            if mr and mr[0] <= a.x() <= mr[2] and mr[1] <= a.y() <= mr[3]:
                return i, True
            if m.get("kind") == "region":
                mp = m.get("mask") or ""
                if not mp or not os.path.exists(mp):
                    continue
                im = self._mask_img.get(mp)
                if im is None:
                    im = self._mask_img[mp] = QImage(mp).convertToFormat(QImage.Format.Format_Grayscale8)
                x, y = int(a.x() * (im.width() - 1)), int(a.y() * (im.height() - 1))
                if im.pixelColor(x, y).red() > 127:
                    return i, False
            else:
                bb = mark_bbox(m)
                if bb and bb[0] <= a.x() <= bb[2] and bb[1] <= a.y() <= bb[3]:
                    return i, False
        return None, False

    def _move_to(self, i, a, b, add):
        m = self.marks[i]
        bb = mark_bbox(m)
        if not bb:
            return False
        m["bb"] = [float(v) for v in bb]
        m["ar"] = self.img.width() / float(self.img.height())
        old = m.get("move") or [0.0, 0.0]
        d = [b.x() - a.x(), b.y() - a.y()]
        m["move"] = [old[0] + d[0], old[1] + d[1]] if add else d
        return True

    def _handle_at(self, a):
        """('rot', None) or ('scale', corner) when the point is on a handle of the selected area."""
        if not (0 <= self.sel < len(self.marks)):
            return None
        m = self.marks[self.sel]
        if m.get("kind") not in ("region", "box", "circle", "pin") or not mark_bbox(m):
            return None
        ar = self.img.width() / float(self.img.height())
        pts, hnd = geom_points(cur_geom(m, ar), ar)
        near = lambda q: math.hypot((q[0] - a.x()) * ar, q[1] - a.y()) < 0.028
        if near(hnd):
            return "rot", None
        for k, q in enumerate(pts):
            if near(q):
                return "scale", k
        return None

    def _handle_drag(self, kind, b):
        m = self.marks[self.sel]
        ar = self.img.width() / float(self.img.height())
        bb = mark_bbox(m)
        m["bb"] = [float(v) for v in bb]
        m["ar"] = ar
        if not m.get("move"):
            m["move"] = [0.0, 0.0]
        cx, cy = dest_geom(m)[:2]
        ux, uy = b.x() * ar - cx, b.y() - cy
        if kind == "rot":
            r = math.degrees(math.atan2(uy, ux)) + 90.0
            r = (r + 180.0) % 360.0 - 180.0
            m["rot"] = round(r / 15.0) * 15.0 if abs(r - round(r / 15.0) * 15.0) < 3.0 else r
        else:
            hyp0 = math.hypot((bb[2] - bb[0]) * ar / 2, (bb[3] - bb[1]) / 2) or 1e-6
            m["scale"] = max(0.1, min(6.0, math.hypot(ux, uy) / hyp0))

    def preview_drag(self, a, b):
        if not self.region and self.tool != "draw":
            if self._mv_i is None:
                hd = self._handle_at(a)
                if hd:
                    self._hd, self._mv_i = hd[0], -2
            if self._mv_i == -2:
                self._handle_drag(self._hd, b)
                self.redraw()
                return
            if self._mv_i is None:                                     # pressing on the selected area (or on its cyan box) and dragging moves it, whatever the tool
                i, add = self._hit(a)
                ok = i is not None and (self.tool == "move" or i == self.sel or add)
                self._mv_i, self._mv_add = (i, add) if ok else (-1, False)
            if self._mv_i >= 0:
                m = self.marks[self._mv_i]
                keep = (m.get("move"), m.get("bb"))
                self._move_to(self._mv_i, a, b, self._mv_add)
                self.redraw()
                m["move"], m["bb"] = keep
                if m["move"] is None:
                    m.pop("move", None)
                if m["bb"] is None:
                    m.pop("bb", None)
                return
            if self.tool == "move":
                self.redraw(dict(kind="box", x=a.x(), y=a.y(), x2=b.x(), y2=b.y()))
                return
        if self.tool in ("pin", "select"):
            return
        if self.tool == "draw":
            if not self._pts:
                self._pts = [(a.x(), a.y())]
            self._pts.append((b.x(), b.y()))
            self.redraw(dict(kind="draw", x=a.x(), y=a.y(), pts=self._pts))
            return
        self.redraw(dict(kind=self.tool, x=a.x(), y=a.y(), x2=b.x(), y2=b.y()))

    def finish_drag(self, a, b):
        far = math.hypot(b.x() - a.x(), b.y() - a.y()) > 0.01
        gi, gadd = self._mv_i, self._mv_add
        self._mv_i, self._mv_add = None, False
        if gi == -2 and not self.region:
            self._handle_drag(self._hd, b)
            self._hd = None
            self.sam_msg.setText("Corner = scale, round handle = turn. Drag the box itself to move it.")
            self.rebuild_rows()
            self.redraw()
            return
        if not self.region and self.tool != "move" and gi is not None and gi >= 0 and far and self._move_to(gi, a, b, gadd):
            self.sel = gi
            self.sam_msg.setText("Moved. Drag again to adjust.")
            self.rebuild_rows()
            self.redraw()
            return
        if self.tool == "select" and not self.region:
            self.start_select(a)
            return
        if self.tool == "move" and not self.region:
            i, add = (gi, gadd) if gi is not None else self._hit(a)
            if i is not None and i >= 0:
                self.sel = i
                if far and self._move_to(i, a, b, add):
                    self.sam_msg.setText("Moved. Drag again to adjust, or say what else should change on the right.")
                else:
                    self.sam_msg.setText("Selected. Drag it to where it should go.")
                self.rebuild_rows()
                self.redraw()
                return
            if far:                                                                # nothing under the pointer: the drag draws a box round the object, then it can be moved
                self.marks.append(dict(kind="box", x=a.x(), y=a.y(), x2=b.x(), y2=b.y(), text="", ref=""))
                self.sel = len(self.marks) - 1
                self.sam_msg.setText("Box made. Now drag it to where it should go.")
                self.rebuild_rows()
                self.redraw()
                return
            self.start_select(a)                                                   # a click on an object selects the whole of it
            return
        if self.tool == "draw" and far and len(self._pts) > 2:
            m = dict(kind="draw", x=self._pts[0][0], y=self._pts[0][1], pts=list(self._pts))
        elif self.tool == "pin" or not far or self.tool == "draw":
            m = dict(kind="pin", x=a.x(), y=a.y())
        else:
            m = dict(kind=self.tool, x=a.x(), y=a.y(), x2=b.x(), y2=b.y())
        if self.region:
            if m["kind"] == "box":
                self.marks = [m]
            self.redraw()
            self.rebuild_rows()
            return
        self._pts = []
        m.update(text="", ref="")
        self.marks.append(m)
        self.sel = len(self.marks) - 1
        self.rebuild_rows()
        self.redraw()
        if self._rows:
            self._rows[-1].edit.setFocus()

    def start_select(self, a):
        if self.canvas is None or not self.img_path:
            self.sam_msg.setText("Select needs the card's picture file.")
            return
        import node_marksam
        typed = bool(self.word.text().strip()) if hasattr(self, "word") else False
        if not typed and (self._fast is not None or self._prep is not None):
            if self._fast is None:
                self._pending_click = a                               # still reading the picture: the click is applied the moment it is ready
                self.sam_msg.setText("One moment, getting ready... your click is kept.")
                return
            return self.select_fast(a)
        if self._sam_busy:
            self.sam_msg.setText("SAM 3 is still working on the last click...")
            return
        self._sam_busy = True
        folder = os.path.join(self.canvas.win.outputs_dir(), "selections")
        self._worker = node_marksam.SamWorker(self.canvas, self.img_path, self.img, a.x(), a.y(), self.word.text() if hasattr(self, "word") else "", folder, self._sam_cache)
        self._worker.progress.connect(self.sam_msg.setText)
        self._worker.done.connect(lambda res, err, a=a: self.finish_select(a, res, err))
        self._worker.start()
        self.sam_msg.setText("Selecting...")

    def select_fast(self, a):
        """The piece under the pointer (the one on show, or worked out now), saved as the selection."""
        try:
            self._select_fast(a)
        except Exception as ex:
            import traceback
            traceback.print_exc()
            self.sam_msg.setText("Select failed: %s" % str(ex)[:160])

    def _select_fast(self, a):
        import numpy as np
        import fastsam
        if self._cands and self._hov_pt is not None and math.hypot(a.x() - self._hov_pt.x(), a.y() - self._hov_pt.y()) < 0.02:
            return self._commit(a, self._cands[self._ci])
        import node_marksam                                                    # not on show yet: worked out in the background, the window never waits
        th = node_marksam.PointThread(self._fast, a)

        def got(pt, cands, best, err, a=a):
            if cands:
                self.finish_fast(a, cands[best])
            else:
                self.sam_msg.setText("Select failed: %s" % (err or "nothing found")[:160])
        th.done.connect(got)
        th.finished.connect(th.deleteLater)
        self._click_th = th
        self.sam_msg.setText("Selecting...")
        th.start()

    def finish_fast(self, a, m):
        try:
            self._commit(a, m)
        except Exception as ex:
            import traceback
            traceback.print_exc()
            self.sam_msg.setText("Select failed: %s" % str(ex)[:160])

    def _commit(self, a, m):
        import numpy as np
        import fastsam
        if not m.any():
            self.sam_msg.setText("Nothing found under the click. Click on the object itself.")
            return
        from PySide6.QtWidgets import QApplication
        mods = QApplication.keyboardModifiers()
        W, H = self.img.width(), self.img.height()
        last = next((i for i in range(len(self.marks) - 1, -1, -1) if self.marks[i].get("kind") == "region"), -1)
        folder = os.path.join(self.canvas.win.outputs_dir(), "selections")
        os.makedirs(folder, exist_ok=True)
        out = os.path.join(folder, "piece_%s.png" % time.strftime("%Y%m%d_%H%M%S_%f"))
        if (mods & Qt.KeyboardModifier.ShiftModifier) and last >= 0 and os.path.exists(self.marks[last].get("mask", "")):
            old = fastsam._rgb_array(QImage(self.marks[last]["mask"]).scaled(m.shape[1], m.shape[0], Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation))[:, :, 0] > 127
            fastsam.mask_to_gray(np.logical_or(old, m), (W, H)).save(out, "PNG")
            self.marks[last]["mask"] = out
            self.sam_msg.setText("Added to the selection.")
            self.sel = last
            self.redraw()
            return
        fastsam.mask_to_gray(m, (W, H)).save(out, "PNG")
        self.marks.append(dict(kind="region", x=a.x(), y=a.y(), mask=out, label="selected object", text="", ref=""))
        self.sel = len(self.marks) - 1
        self._cands = []
        self.sam_msg.setText("Selected. Say what to do with it on the right.")
        self.rebuild_rows()
        self.redraw()
        if self._rows:
            self._rows[-1].edit.setFocus()

    def finish_select(self, a, res, err):
        self._sam_busy = False
        if not res:
            self.sam_msg.setText(err[:200])
            return
        self.sam_msg.setText("Selected: %s" % res["label"])
        self.marks.append(dict(kind="region", x=a.x(), y=a.y(), mask=res["mask"], label=res["label"], text="", ref=""))
        self.sel = len(self.marks) - 1
        self.rebuild_rows()
        self.redraw()
        if self._rows:
            self._rows[-1].edit.setFocus()

    def clear_all(self):
        self.marks = []
        self.sel = -1
        self.rebuild_rows()
        self.redraw()

    def remove(self, i):
        if 0 <= i < len(self.marks):
            self.marks.pop(i)
            self.sel = -1
            self.rebuild_rows()
            self.redraw()

    def rebuild_rows(self):
        if self.region:
            m = self.marks[0] if self.marks else None
            if m:
                w, h = abs(m["x2"] - m["x"]) * self.img.width(), abs(m["y2"] - m["y"]) * self.img.height()
                self.info.setText("Selected area: %d x %d px" % (w, h))
            else:
                self.info.setText("Nothing selected yet.")
            return
        for r in self._rows:
            r.setParent(None)
            r.deleteLater()
        self._rows = []
        for i, m in enumerate(self.marks):
            row = MarkRow(self, i, m)
            self.rows.insertWidget(self.rows.count() - 1, row)
            self._rows.append(row)
        if getattr(self, "gen_btn", None) is not None:
            self.gen_btn.setText("Apply %d change%s" % (len(self.marks), "" if len(self.marks) == 1 else "s") if self.marks else "Generate")

    def select(self, i):
        self.sel = i
        self.redraw()


class MarkRow(QWidget):
    def __init__(self, dlg, i, m):
        super().__init__()
        self.dlg, self.i, self.m = dlg, i, m
        self.setObjectName("rh")
        self.setStyleSheet(_palette.theme_qss("QWidget#rh{background:#151412;border:1px solid #2a2721;border-radius:10px;}"))
        v = QVBoxLayout(self)
        v.setContentsMargins(8, 6, 8, 6)
        v.setSpacing(4)
        top = QHBoxLayout()
        num = QLabel("<b>%d</b>  %s" % (i + 1, ("Selected: " + m.get("label", "area")) if m["kind"] == "region" else {"pin": "Pin", "arrow": "Arrow", "box": "Box", "circle": "Circle", "draw": "Drawing"}[m["kind"]]))
        top.addWidget(num)
        top.addStretch(1)
        x = QPushButton("×")
        x.setFixedWidth(30)
        x.clicked.connect(lambda: dlg.remove(i))
        top.addWidget(x)
        v.addLayout(top)
        if m.get("move"):
            mvb = QPushButton("Moved: click to put it back")
            mvb.setStyleSheet("color:#27d3ff;")
            mvb.clicked.connect(lambda: ([m.pop(k, None) for k in ("move", "scale", "rot", "flip")], dlg.redraw(), dlg.rebuild_rows()))
            v.addWidget(mvb)
        self.preset = QComboBox()
        self.preset.addItems(["What should happen?", "Change the colour...", "Change the material...", "Replace with the reference picture", "Replace with a different one (describe)", "Remove it", "Make it lighter", "Make it darker", "Make it cleaner and newer", "Keep exactly, only fix the light"])
        self.preset.activated.connect(self.apply_preset)
        v.addWidget(self.preset)
        self.edit = QLineEdit(m.get("text", ""))
        self.edit.setPlaceholderText("e.g. also change to concrete finishes" if m.get("move") else "e.g. replace with oak cladding / remove / make it darker")
        self.edit.textChanged.connect(lambda t: m.__setitem__("text", t))
        self.edit.mousePressEvent = self._focus_wrap(self.edit.mousePressEvent)
        v.addWidget(self.edit)
        rr = QHBoxLayout()
        self.ref = QPushButton("Reference picture..." if not m.get("ref") else os.path.basename(m["ref"])[:26])
        self.ref.clicked.connect(self.pick)
        rr.addWidget(self.ref, 1)
        clr = QPushButton("×")
        clr.setFixedWidth(30)
        clr.setToolTip("Remove the reference picture")
        clr.clicked.connect(self.clear_ref)
        rr.addWidget(clr)
        v.addLayout(rr)

    def apply_preset(self, i):
        what = m_what = (self.m.get("label") or "this")
        if i == 1:
            from PySide6.QtWidgets import QColorDialog
            c = QColorDialog.getColor(QColor("#8a7f6a"), self, "The new colour")
            if not c.isValid():
                return
            t = "change the colour of %s to %s, keep its material, texture, shape and the light on it" % (what if self.m.get("kind") == "region" else "it", c.name())
        elif i == 2:
            t = "change the material to "
        elif i == 3:
            t = "replace it with the object shown in the reference picture, same position, scale, perspective and lighting"
            if not self.m.get("ref"):
                self.pick()
        elif i == 4:
            t = "replace it with "
        elif i == 5:
            t = "remove it completely and fill the space naturally with what would be behind it"
        elif i == 6:
            t = "make it lighter, same material and shape"
        elif i == 7:
            t = "make it darker, same material and shape"
        elif i == 8:
            t = "make it look cleaner and newer, same design"
        elif i == 9:
            t = "keep it exactly as it is, only correct the light and shadows on it so it fits the rest of the picture"
        else:
            return
        self.edit.setText(t)
        self.edit.setFocus()

    def _focus_wrap(self, fn):
        def w(e):
            self.dlg.select(self.i)
            fn(e)
        return w

    def pick(self):
        f, _ = QFileDialog.getOpenFileName(self, "Reference picture", os.path.expanduser("~"), "Pictures (*.png *.jpg *.jpeg *.webp *.bmp)")
        if f:
            self.m["ref"] = f
            self.ref.setText(os.path.basename(f)[:26])

    def clear_ref(self):
        self.m["ref"] = ""
        self.ref.setText("Reference picture...")


# ------------------------------------------------------------------ nodes that show their source picture with an overlay
class SourceOverlay:
    def source_path(self):
        ls = getattr(self, "loop_src", "")
        if ls and os.path.exists(ls):
            return ls
        p = pics_in(self.canvas, self)
        return p[0].path if p else ""

    def overlay(self, p, rect):
        pass

    def paint_body(self, p, ir, c):
        if self.pix is not None:
            return super().paint_body(p, ir, c)
        sp = self.source_path()
        if not sp:
            return super().paint_body(p, ir, c)
        key = (sp, os.path.getmtime(sp) if os.path.exists(sp) else 0)
        if getattr(self, "_src_key", None) != key:
            img = QImage(sp)
            self._src = QPixmap.fromImage(img.scaled(720, 720, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)) if not img.isNull() else None
            self._src_key = key
        p.fillRect(ir, QColor(c["img"]))
        if self._src is None:
            return
        s = self._src.size().scaled(ir.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
        r = QRectF(ir.x() + (ir.width() - s.width()) / 2, ir.y() + (ir.height() - s.height()) / 2, s.width(), s.height())
        p.drawPixmap(r.toRect(), self._src)
        p.save()
        p.translate(r.topLeft())
        self.overlay(p, r)
        p.restore()


class MarkNode(SourceOverlay, GenNode):
    """Mark & Edit: point at objects on a picture and say what should change; one edit model does all of it in one go."""
    kind = "mark"
    in_types = ("image", "text")
    PANEL_H = 150

    def build_panel(self):
        self.marks = []
        self.prompt.setPlaceholderText("Extra instructions for the whole picture (optional)")
        self.count = QSpinBox()
        self.count.hide()
        self.mark_btn = QPushButton("Mark...")
        self.mark_btn.setToolTip("Open the picture and mark the objects to change")
        self.mark_btn.clicked.connect(self.open_marks)
        self.row.insertWidget(1, self.mark_btn)
        self.again_btn = QPushButton("Edit this result")
        self.again_btn.setToolTip("Carry on from this card's own result: the result becomes the picture, you mark the next change (move, scale, turn, flip, recolour...) and press Apply edits again. As many rounds as you like.")
        self.again_btn.clicked.connect(self.edit_again)
        self.row.insertWidget(2, self.again_btn)
        self.orig_btn = QPushButton("Back to the original")
        self.orig_btn.setToolTip("Go back to the connected picture as the starting point.")
        self.orig_btn.clicked.connect(self.back_to_original)
        self.orig_btn.hide()
        self.row.insertWidget(3, self.orig_btn)
        add_preset_button(self)

    def empty_text(self):
        return "Connect a picture, press Mark...,\npoint at objects and say what to change"

    def run_label(self):
        return "Apply edits"

    def overlay(self, p, r):
        draw_marks(p, r.width(), r.height(), self.marks, glass=True)

    def edit_again(self):
        rp = getattr(self, "path", "")
        if not rp or not os.path.exists(rp):
            self.status.setText("Press Apply edits first; then you can carry on from the result.")
            return
        self.loop_src = rp
        self.marks = []
        self.orig_btn.show()
        self.status.setText("Carrying on from the last result. Mark the next change.")
        self.canvas.touch()
        self.open_marks()

    def back_to_original(self):
        self.loop_src = ""
        self.marks = []
        self.orig_btn.hide()
        self.status.setText("Back to the connected picture.")
        self.canvas.touch()
        self.update()

    def open_marks(self):
        sp = self.source_path()
        if not sp:
            self.status.setText("Connect a picture first.")
            return
        d = MarkDialog(self.canvas.window(), QImage(sp), self.marks, canvas=self.canvas, img_path=sp)
        if d.exec():
            self.marks = d.marks
            self.status.setText("%d mark%s." % (len(self.marks), "" if len(self.marks) == 1 else "s"))
            self.canvas.touch()
            self.update()

    def mouseDoubleClickEvent(self, e):
        if self.pix is None and self.source_path() and e.pos().y() < self.IMG_H:
            self.open_marks()
            return
        super().mouseDoubleClickEvent(e)

    def extra_json(self):
        return dict(prompt=self.prompt.toPlainText(), model=self.model.currentText(), marks=self.marks, n=1, loop_src=getattr(self, "loop_src", ""))

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        self.fill_models(self.canvas.win.model_names(), d.get("model", ""))
        self.marks = list(d.get("marks", []))
        self.loop_src = d.get("loop_src", "") or ""
        if self.loop_src:
            self.orig_btn.show()


def mark_legend_lines(marks):
    out = []
    for i, m in enumerate(marks):
        t = (m.get("text") or "").strip() or ("moved to the cyan box" if m.get("move") else "improve this object")
        out.append("%d. %s" % (i + 1, ("moved to the cyan box" + (", " + t if (m.get("text") or "").strip() else "")) if m.get("move") else t))
    return out


def mark_prompt(marks, own, texts, ref_numbers, clean=0, collage_no=0):
    lines = []
    for i, m in enumerate(marks):
        t = (m.get("text") or "").strip()
        r = ref_numbers.get(i)
        rs = r if isinstance(r, (list, tuple)) else ([r] if r else [])
        if m.get("move"):
            tw = ""
            if abs(float(m.get("scale") or 1.0) - 1.0) > 0.04:
                tw += " The cyan box is %d%% of the size of the object's old place: make the object that much %s." % (round(float(m["scale"]) * 100), "smaller" if m["scale"] < 1 else "bigger")
            if abs(float(m.get("rot") or 0.0)) > 3:
                tw += " The cyan box is turned %d degrees %s: turn the object the same way (a turn on its own spot, seen from the camera)." % (round(abs(m["rot"])), "clockwise" if m["rot"] > 0 else "anticlockwise")
            if m.get("flip"):
                tw += " Mirror the object left to right (flip it horizontally, as in a mirror), keeping its design."
            t = ("MOVE the object marked %d (red) to the cyan box marked %d> (same object, shape, material and design; its size follows the cyan box)." % (i + 1, i + 1)) + tw + (" "
                 "Where it stood, rebuild what is naturally behind it (floor, wall, skirting, shadows). At its new place give it correct perspective, a contact shadow and fitting reflections.") + (" Then also: " + t if t else "")
        elif not t:
            t = ("replace it with what the reference picture%s show%s, same position, scale, perspective and lighting" % (("s", "") if len(rs) > 1 else ("", "s"))) if rs else "improve this object"
        lines.append("%d. %s%s" % (i + 1, t, (" (use picture%s %s as the reference%s for this change)" % ("s" if len(rs) > 1 else "", " and ".join(str(x) for x in rs), "s" if len(rs) > 1 else "")) if rs else ""))
    if clean == 2:
        intro = ("Picture 2 is the original architectural image. Picture 1 is the same image with red numbered markers (pins, arrows, boxes, circles, outlines) and red-tinted selected areas that show which object or surface each instruction below is about; a tinted area is the exact extent of the object, so change all of it and nothing outside it. "
                 "Edit picture 2 (the clean original) and carry out each numbered instruction on the marked object only:\n")
    else:
        intro = ("Picture 1 is the original architectural image. Picture 2 is the same image with red numbered markers (pins, arrows, boxes, circles, outlines) and red-tinted selected areas that show which object or surface each instruction below is about; a tinted area is the exact extent of the object, so change all of it and nothing outside it. "
                 "Edit picture 1 and carry out each numbered instruction on the marked object only:\n")
    head = (intro + "\n".join(lines) +
            "\nKeep everything else exactly as in picture 1: same camera, composition, perspective, lighting and geometry. The result must not contain any red markers or numbers.")
    if any(m.get("move") for m in marks):
        head += "\nCyan dashed boxes marked with a number and an arrow are the new places for the objects that move; do not draw the cyan boxes in the result."
        if collage_no:
            head += (" Picture %d is a rough collage with the moving objects pasted at their new places: use it only as a guide for the exact position and size (the objects are still at their old places in it too, and must not stay there), "
                     "then redraw them cleanly and realistically with no cut-out edges." % collage_no)
    extra = "\n".join(texts + ([own] if own else []))
    return head + ("\n" + extra if extra else "")


def run_mark(c, g):
    w = c.win.workflow_by_name(g.model.currentText())
    pics = pics_in(c, g)
    if not w:
        g.status.setText("Pick an edit model first.")
        return False
    if not pics:
        g.status.setText("Connect a picture first.")
        return False
    if not g.marks:
        g.status.setText("Press Mark... and point at what should change.")
        return False
    texts, _l, _p = c._gather(g)
    folder = c.win.outputs_dir()
    os.makedirs(folder, exist_ok=True)
    srcp = g.source_path() or pics[0].path                              # the connected picture, or this card's own last result when carrying on
    mp = os.path.join(folder, "marked_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
    marked_image(QImage(srcp), g.marks).save(mp, "PNG")
    ordered = [SimpleNamespace(path=srcp), SimpleNamespace(path=mp)]
    cno = 0
    col = moves_collage(QImage(srcp), g.marks)
    if col is not None:
        cp = os.path.join(folder, "moves_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
        col.save(cp, "PNG")
        ordered.append(SimpleNamespace(path=cp))
        cno = len(ordered)
    refs = {}
    for i, m in enumerate(g.marks):
        for rp in refs_of(m):
            if os.path.exists(rp) and len(ordered) < 10:
                ordered.append(SimpleNamespace(path=rp))
                refs.setdefault(i, []).append(len(ordered))
    return c._start_batch(g, w, ordered, mark_prompt(g.marks, g.prompt.toPlainText().strip(), texts, refs, collage_no=cno), [""])


# ------------------------------------------------------------------ Area upscale: upscale only a selected part
from node_canvas import UpscaleNode  # noqa: E402


class AreaUpscaleNode(SourceOverlay, UpscaleNode):
    kind = "aup"
    PANEL_H = 120

    def build_panel(self):
        super().build_panel()
        self.region = None
        self.area_btn = QPushButton("Select area...")
        self.area_btn.clicked.connect(self.pick_area)
        self.vbox.insertWidget(1, self.area_btn)

    def empty_text(self):
        return "Connect a picture, select the area,\nthen press Upscale"

    def overlay(self, p, r):
        if self.region:
            x, y, x2, y2 = self.region
            col = QColor(_palette.theme_qss("#b39a55"))
            p.setPen(QPen(col, 2))
            p.setBrush(QColor(134, 201, 160, 40))
            p.drawRect(QRectF(x * r.width(), y * r.height(), (x2 - x) * r.width(), (y2 - y) * r.height()))

    def pick_area(self):
        sp = self.source_path()
        if not sp:
            self.status.setText("Connect a picture first.")
            return
        marks = []
        if self.region:
            marks = [dict(kind="box", x=self.region[0], y=self.region[1], x2=self.region[2], y2=self.region[3])]
        d = MarkDialog(self.canvas.window(), QImage(sp), marks, region=True)
        if d.exec():
            m = d.marks[0] if d.marks else None
            self.region = (min(m["x"], m["x2"]), min(m["y"], m["y2"]), max(m["x"], m["x2"]), max(m["y"], m["y2"])) if m else None
            self.status.setText("Area selected." if m else "No area selected.")
            self.canvas.touch()
            self.update()

    def extra_json(self):
        d = super().extra_json()
        d["region"] = list(self.region) if self.region else None
        return d

    def load_extra(self, d):
        super().load_extra(d)
        r = d.get("region")
        self.region = tuple(r) if r else None


def run_aup(c, g):
    pics = pics_in(c, g)
    if not pics:
        g.status.setText("Connect a picture first.")
        return False
    if not g.region:
        g.status.setText("Press Select area... first.")
        return False
    img = QImage(pics[0].path)
    x, y, x2, y2 = g.region
    crop = img.copy(int(x * img.width()), int(y * img.height()), max(8, int((x2 - x) * img.width())), max(8, int((y2 - y) * img.height())))
    png = _png(crop)
    scale, flavor = int(g.scale.currentText()[:-1]), g.flavor.currentData()
    return c._cloud_call(g, lambda key, prog: cloud_client.upscale(key, png, scale, flavor, prog),
                         lambda data: [g.add_result(p) for p in c.win.save_results([data], "Area upscale")], "Done. Saved in Pictures > MOT Studio Render.")


# ------------------------------------------------------------------ Last frame: the first step of extending a clip
class FrameNode(GenNode):
    """Last (or first) frame of a video as a picture. Connect it to a Video generator as the first frame to continue the clip."""
    kind = "lastframe"
    in_types = ("video",)
    single_input = True
    PANEL_H = 96

    def build_panel(self):
        self.prompt.hide()
        self.model.hide()
        self.count = QSpinBox()
        self.count.hide()
        self.which = combo(["Last frame", "First frame"], self.canvas.touch)
        self.row.insertWidget(0, self.which, 1)

    fill_models = lambda self, names, keep="": None             # noqa: E731

    def empty_text(self):
        return "Connect a video, then press Get frame.\nUse it as the first frame of the next clip."

    def run_label(self):
        return "Get frame"

    def extra_json(self):
        return dict(which=self.which.currentIndex())

    def load_extra(self, d):
        self.which.setCurrentIndex(int(d.get("which", 0)))


def run_frame(c, g):
    vids = videos_in(c, g)
    if not vids:
        g.status.setText("Connect a video first.")
        return False
    src, last = vids[0].path, g.which.currentIndex() == 0
    out = os.path.join(c.win.outputs_dir(), "frame_%s_%s.png" % ("last" if last else "first", time.strftime("%Y%m%d_%H%M%S")))
    os.makedirs(os.path.dirname(out), exist_ok=True)

    def work(prog):
        try:
            run_ffmpeg((["-sseof", "-0.2"] if last else []) + ["-i", src, "-frames:v", "1", "-update", "1", out], 180)
        except Exception:
            run_ffmpeg(["-i", src, "-frames:v", "1", "-update", "1", out], 180)
        if not os.path.exists(out):
            raise RuntimeError("Could not read a frame from this video.")
        return out
    return local_call(c, g, work, lambda p: g.add_result(p), "Done. Connect it to a Video generator to continue the clip.")


# ------------------------------------------------------------------ prompt builder: presets, options and RAL colours
RAL = [("1001", "Beige", "#C2B078"), ("1013", "Oyster white", "#E3D9C6"), ("1015", "Light ivory", "#E6D2B5"), ("1019", "Grey beige", "#9E9764"),
       ("3000", "Flame red", "#AB2524"), ("3005", "Wine red", "#5E2129"), ("3009", "Oxide red", "#6D342D"), ("3011", "Brown red", "#781F19"),
       ("5002", "Ultramarine blue", "#20214F"), ("5008", "Grey blue", "#26252D"), ("5010", "Gentian blue", "#0E294B"),
       ("6005", "Moss green", "#2F4538"), ("6009", "Fir green", "#27352A"), ("6011", "Reseda green", "#587246"), ("6021", "Pale green", "#89AC76"),
       ("7001", "Silver grey", "#8A9597"), ("7004", "Signal grey", "#9B9B9B"), ("7005", "Mouse grey", "#6C6E6B"), ("7012", "Basalt grey", "#4D5645"),
       ("7015", "Slate grey", "#4C514A"), ("7016", "Anthracite grey", "#293133"), ("7021", "Black grey", "#23282B"), ("7022", "Umbra grey", "#332F2C"),
       ("7024", "Graphite grey", "#474A51"), ("7030", "Stone grey", "#8B8C7A"), ("7032", "Pebble grey", "#B8B799"), ("7035", "Light grey", "#CBD0CC"),
       ("7037", "Dusty grey", "#7D7F7D"), ("7039", "Quartz grey", "#6C6960"), ("7040", "Window grey", "#9DA3A6"), ("7042", "Traffic grey A", "#8E9291"),
       ("7043", "Traffic grey B", "#4F5250"), ("7044", "Silk grey", "#B6B3A9"), ("8001", "Ochre brown", "#9D622B"), ("8014", "Sepia brown", "#4A3526"),
       ("8017", "Chocolate brown", "#45322E"), ("8019", "Grey brown", "#403A3A"), ("9001", "Cream", "#E9E0D2"), ("9002", "Grey white", "#D7D5CB"),
       ("9003", "Signal white", "#ECECE7"), ("9005", "Jet black", "#0E0E10"), ("9006", "White aluminium", "#A1A1A0"), ("9007", "Grey aluminium", "#878581"),
       ("9010", "Pure white", "#F1ECE1"), ("9016", "Traffic white", "#F1F0EA"), ("9017", "Traffic black", "#29292A"), ("9018", "Papyrus white", "#D7D7D7")]

SURFACES = ["Walls", "Ceiling", "Floor", "Facade", "Roof", "Window frames", "Doors", "Kitchen cabinets", "Furniture", "Garage door", "Fence and gates", "Balustrade"]

BUILDER = [
    ("Space", ["", "Interior", "Exterior", "Aerial view", "Entrance and courtyard"]),
    ("Time and light", ["", "bright midday sun", "soft morning light", "golden hour", "dusk with warm interior lights on", "night with warm lighting", "overcast soft light"]),
    ("Weather", ["", "clear blue sky", "light clouds", "dramatic clouds", "after rain, wet surfaces"]),
    ("Style", ["", "contemporary", "minimalist", "Scandinavian", "Cape Dutch inspired", "Mediterranean", "industrial", "warm modern", "luxury", "rustic"]),
    ("Camera", ["", "eye-level 35 mm lens", "wide angle 24 mm", "low angle", "aerial drone view", "two-point perspective, vertical lines straight"]),
    ("Mood", ["", "calm and inviting", "bright and airy", "cosy and warm", "moody and dramatic", "crisp architectural magazine photograph"]),
    ("Landscape", ["", "lush indigenous garden", "neat lawn and trees", "dry fynbos landscape", "paved courtyard with planters", "people and cars for scale"]),
]

PRESETS = {
    "Realistic render": ["Turn this into a photorealistic architectural photograph. Keep the design, geometry, camera and proportions exactly as in the picture.",
                         "Photorealistic interior render, natural materials, soft daylight, accurate reflections and shadows, keep the layout and furniture exactly as drawn."],
    "Time of day": ["Same view at golden hour, long warm light and soft shadows.", "Same view at dusk, sky in deep blue, interior lights glowing warm.", "Same view at night with warm exterior and interior lighting.",
                    "Same view in bright midday sun with a clear blue sky."],
    "Materials": ["Change the facade to off-white plaster with dark anthracite window frames.", "Change the facade to face brick with a slate roof.", "Change the cladding to timber slats and keep the rest.",
                  "Change the floor to light oak boards.", "Change the countertops to white marble."],
    "Landscape": ["Add lush landscaping, mature trees and a neat lawn around the building.", "Add a paved driveway, low walls and planters.", "Add a few people and cars for scale."],
    "Interior": ["Style the room warm modern: oak, linen, soft neutrals, a few plants.", "Style the room minimalist and bright with white walls and light timber floor.", "Add curtains, rugs and soft furnishings."],
}


class PromptDialog(QDialog):
    def __init__(self, parent, base="", kind="image"):
        super().__init__(parent)
        self.kind = kind
        self.setWindowTitle("Prompt builder")
        self.resize(780, 620)
        self.setStyleSheet(_palette.theme_qss("QDialog{background:#0d0d0c;} QLabel{color:#eceef0;} QLineEdit,QPlainTextEdit,QListWidget,QComboBox{background:#0a0a09;color:#eceef0;border:1px solid #2a2721;border-radius:8px;padding:4px;}"
                           "QPushButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:5px 12px;} QPushButton:hover{border-color:#b39a55;}"
                           "QTabWidget::pane{border:1px solid #2a2721;} QTabBar::tab{background:#151412;color:#eceef0;padding:6px 14px;} QTabBar::tab:selected{background:#211f1a;}"))
        v = QVBoxLayout(self)
        ar = QHBoxLayout()
        self.ask = QLineEdit()
        self.ask.setPlaceholderText("Tell the assistant what you want in your own words, it writes the prompt...")
        import ai_ui
        self.mic = ai_ui.VoiceButton(kind, self, polish=False)
        self.mic.text_ready.connect(self.ask.setText)
        self.ask_btn = QPushButton("Write prompt")
        self.ask_btn.clicked.connect(self.ask_assistant)
        ar.addWidget(self.ask, 1)
        ar.addWidget(self.mic)
        ar.addWidget(self.ask_btn)
        v.addLayout(ar)
        self.out = QPlainTextEdit(base)
        self.out.setPlaceholderText("Your prompt")
        self.out.setFixedHeight(120)
        tabs = QTabWidget()
        # builder
        b = QWidget()
        bl = QVBoxLayout(b)
        self.combos = []
        for lab, items in BUILDER:
            r = QHBoxLayout()
            l = QLabel(lab)
            l.setFixedWidth(110)
            cb = QComboBox()
            cb.addItems(items)
            cb.setEditable(True)
            r.addWidget(l)
            r.addWidget(cb, 1)
            bl.addLayout(r)
            self.combos.append((lab, cb))
        add = QPushButton("Add these to the prompt")
        add.clicked.connect(self.add_builder)
        bl.addWidget(add)
        bl.addStretch(1)
        tabs.addTab(b, "Builder")
        # presets
        p = QWidget()
        pl = QVBoxLayout(p)
        self.cat = QComboBox()
        self.cat.addItems(list(PRESETS))
        self.plist = QListWidget()
        self.plist.setWordWrap(True)
        self.cat.currentIndexChanged.connect(self.fill_presets)
        self.plist.itemDoubleClicked.connect(lambda it: self.add_text(it.text()))
        pl.addWidget(self.cat)
        pl.addWidget(self.plist, 1)
        pl.addWidget(QLabel("Double-click a preset to add it."))
        tabs.addTab(p, "Presets")
        # RAL
        r = QWidget()
        rl = QVBoxLayout(r)
        top = QHBoxLayout()
        self.surface = QComboBox()
        self.surface.addItems(SURFACES)
        self.surface.setEditable(True)
        self.find = QLineEdit()
        self.find.setPlaceholderText("Search RAL number or name")
        self.find.textChanged.connect(self.fill_ral)
        top.addWidget(QLabel("Surface"))
        top.addWidget(self.surface, 1)
        top.addWidget(self.find, 1)
        rl.addLayout(top)
        self.ral = QListWidget()
        self.ral.itemDoubleClicked.connect(self.add_ral)
        rl.addWidget(self.ral, 1)
        note = QLabel("Double-click a colour to add \"<surface> in RAL ...\". The hex values are close screen matches, not a colour-proof.")
        note.setWordWrap(True)
        note.setStyleSheet("color:#9aa0a8;")
        rl.addWidget(note)
        tabs.addTab(r, "RAL colours")
        v.addWidget(tabs, 1)
        v.addWidget(self.out)
        bt = QHBoxLayout()
        bt.addStretch(1)
        cancel = QPushButton("Cancel")
        cancel.clicked.connect(self.reject)
        ok = QPushButton("Use this prompt")
        ok.setStyleSheet(_palette.theme_qss("background:#b39a55;color:#1a1608;border-color:#b39a55;font-weight:700;"))
        ok.clicked.connect(self.accept)
        bt.addWidget(cancel)
        bt.addWidget(ok)
        v.addLayout(bt)
        self.fill_presets()
        self.fill_ral()

    def ask_assistant(self):
        import ai_ui
        import local_ai
        t = self.ask.text().strip()
        if not t or not ai_ui.ensure_llm(self):
            return
        self.ask_btn.setEnabled(False)
        self.ask_btn.setText("Writing...")
        k, kind = ai_ui.llm_key(), self.kind
        th = ai_ui.Job(lambda prog, cancel: local_ai.write_prompt(k, t, kind), self)

        def done(r, e):
            self.ask_btn.setEnabled(True)
            self.ask_btn.setText("Write prompt")
            if r:
                self.add_text(r)
            elif e:
                self.add_text("(" + e + ")")
        th.done.connect(done)
        th.finished.connect(th.deleteLater)
        self._th = th
        th.start()

    def text(self):
        return self.out.toPlainText().strip()

    def add_text(self, t):
        cur = self.out.toPlainText().rstrip()
        self.out.setPlainText((cur + "\n" if cur else "") + t)

    def add_builder(self):
        v = {lab: cb.currentText().strip() for lab, cb in self.combos}
        parts = []
        space = v.get("Space")
        style = v.get("Style")
        if space or style:
            parts.append("Photorealistic %s %s architectural render" % (style or "", (space or "").lower()))
        for k in ("Time and light", "Weather", "Landscape", "Mood", "Camera"):
            if v.get(k):
                parts.append(v[k])
        if parts:
            self.add_text(", ".join(x.strip() for x in parts if x.strip()).replace("  ", " ") + ". Keep the design and geometry exactly as in the picture.")

    def fill_presets(self):
        self.plist.clear()
        for t in PRESETS[self.cat.currentText()]:
            self.plist.addItem(t)

    def fill_ral(self):
        q = self.find.text().strip().lower()
        self.ral.clear()
        for code, name, hx in RAL:
            if q and q not in code and q not in name.lower():
                continue
            it = QListWidgetItem("RAL %s  %s" % (code, name))
            pm = QPixmap(28, 28)
            pm.fill(QColor(hx))
            it.setIcon(pm)
            it.setData(Qt.ItemDataRole.UserRole, (code, name, hx))
            self.ral.addItem(it)

    def add_ral(self, it):
        code, name, hx = it.data(Qt.ItemDataRole.UserRole)
        self.add_text("%s in RAL %s %s (approx. %s)." % (self.surface.currentText().strip() or "Surface", code, name, hx))


def open_prompt_builder(g):
    d = PromptDialog(g.canvas.window(), g.prompt.toPlainText(), {"gen": "image", "mark": "edit", "video": "video"}.get(g.kind, "image"))
    if d.exec():
        g.prompt.setPlainText(d.text())


ANGLE_IMAGE = ("Picture 1 is the REFERENCE: the finished, approved render of this room. It defines the look and feel: materials, finishes, colours, furniture design, styling, curtains, lighting, time of day, mood and photographic style. "
               "Picture 2 is the architect's NEW ANGLE brief: the same room seen from a new camera position, with red labelled markers (for example bed, armchair, side table, curtain) that show which object from picture 1 stands where in the new view.\n"
               "Make one new photorealistic photograph of the SAME room from the camera position of picture 2. Keep picture 2's exact camera position, lens, perspective, framing, walls, windows, ceiling, floor and layout. "
               "Dress the view with picture 1's materials, finishes and furniture: every marker names an object that must appear exactly where the marker points, at the right scale and in the same design, colour and fabric as in picture 1. "
               "Show the view through the windows and glass doors as in picture 1 (same sea, sky, horizon height and light), correct for this new direction. Same lighting direction, white balance, shadows and reflections as picture 1.\n"
               "Do not copy the composition of picture 1, only its look. Do not add furniture or objects that are neither in picture 1 nor labelled in picture 2. No people. "
               "The red markers, labels, numbers and outlines must not appear in the result. Photorealistic architectural photography, natural daylight.")
ANGLE_VIDEO = ("Picture 1 is the REFERENCE: the finished, approved render of this room (look, materials, furniture, styling, light and mood). "
               "Picture 2 is the NEW ANGLE brief: the same room from a new camera position, with red labelled markers showing where each object from picture 1 stands in that view. "
               "Make a smooth, cinematic architectural video that starts on the camera position and framing of picture 2 and moves slowly and steadily (a gentle push-in or slide). "
               "Every labelled object appears exactly where its marker is, in the design, colour and fabric of picture 1; the view outside is as in picture 1. "
               "Keep the geometry, walls, windows and layout of picture 2. Add no furniture that is not in picture 1, no people, and no red markers, labels or numbers. Natural daylight, realistic, no sudden changes.")
ANGLE_NEG = "people, red labels, red markers, numbers, text, handwriting, watermark, extra furniture, warped lines"


def new_angle(g):
    """One click: the in-depth new-angle prompt goes in and the run starts. Picture 1 = the finished look, picture 2 = the marked-up new view."""
    c = g.canvas
    pics = node_media.pics_in(c, g)
    if len(pics) < 2:
        g.status.setText("Connect picture 1 (the finished look) and picture 2 (the marked-up new angle), in that order, then press New angle.")
        return
    vid = g.kind == "video"
    if not vid and any(getattr(p, "room_shot", False) for p in c.inputs_of(g)):
        import node_roomangle                                  # a Room viewer shot is connected: use the room-aware method (shot plan, depth, earlier views)
        node_roomangle.run_roomangle(c, g)
        return
    base = ANGLE_VIDEO if vid else ANGLE_IMAGE
    cur = g.prompt.toPlainText().strip()
    if base[:60] in cur:
        cur = cur.replace(base, "").strip()
    g.prompt.setPlainText(base + ("\nExtra instructions: " + cur if cur else ""))
    if getattr(g, "neg", None) is not None and not g.neg.toPlainText().strip():
        g.neg.setPlainText(ANGLE_NEG)
    if vid:
        try:
            if g.use.count() > 2:
                g.use.setCurrentIndex(2)                       # pictures as references, so picture 1 and 2 both steer the clip
        except Exception:
            pass
    c.run_node(g)


ANGLE_MOVE = ("Picture 1 is the FIRST frame and picture 2 is the LAST frame of one continuous, smooth architectural camera move through the same room. "
              "Both pictures show the same room with the same furniture, curtains, bed linen and folds, materials, colours, lighting and view outside. "
              "The camera glides steadily and slowly from the position in picture 1 to the position in picture 2, like a real slider or gimbal move, in one unbroken shot with no cuts. "
              "Nothing in the room moves or changes: every object keeps its exact shape, colour, fabric and place; only the point of view changes, so objects shift naturally with correct perspective and parallax. "
              "No people, no added or vanishing furniture, no morphing, no flicker, no sudden changes of light. Photorealistic, natural daylight.")


def move_between(g):
    """Video card: picture 1 = first frame, picture 2 = last frame; one click sets 'start and end frame', writes the prompt and runs."""
    c = g.canvas
    if len(node_media.pics_in(c, g)) < 2:
        g.status.setText("Connect the first view as picture 1 and the second view (the camera moved) as picture 2, then press Move.")
        return
    try:
        g.use.setCurrentIndex(1)                              # start and end frame
    except Exception:
        pass
    cur = g.prompt.toPlainText().strip()
    if ANGLE_MOVE[:60] in cur:
        cur = cur.replace(ANGLE_MOVE, "").strip()
    g.prompt.setPlainText(ANGLE_MOVE + ("\nExtra instructions: " + cur if cur else ""))
    if getattr(g, "neg", None) is not None and not g.neg.toPlainText().strip():
        g.neg.setPlainText("people, morphing, flicker, cuts, extra furniture, changing colours, warped lines, text, watermark")
    c.run_node(g)


OBJ_MOVE_END = ("Picture 1 is the FIRST frame and picture 2 is the LAST frame of one short, smooth, locked-off shot of the same room: the camera does not move at all. "
                "Between the two pictures some furniture and objects have a new place. In the clip those objects glide smoothly and realistically from where they are in picture 1 to where they are in picture 2, "
                "like a real slow slide, with correct perspective, contact shadows and reflections the whole way; everything else stays perfectly still. "
                "No people, no morphing, no flicker, no new objects, no change of light. Photorealistic.")


def move_objects(g):
    """Video card. Two pictures connected (before and after the move): the clip glides the objects from one to the other. One picture: mark the objects, drag them to their new places and the motion is written into the prompt."""
    c = g.canvas
    pics = node_media.pics_in(c, g)
    if not pics:
        g.status.setText("Connect the picture the clip starts from. Add a second picture (the same room with the objects moved, from Mark & Edit) to have the clip glide between them.")
        return
    cur = g.prompt.toPlainText().strip()
    if len(pics) >= 2:
        try:
            g.use.setCurrentIndex(1)                          # start and end frame
        except Exception:
            pass
        if OBJ_MOVE_END[:60] in cur:
            cur = cur.replace(OBJ_MOVE_END, "").strip()
        g.prompt.setPlainText(OBJ_MOVE_END + ("\nExtra instructions: " + cur if cur else ""))
        if getattr(g, "neg", None) is not None and not g.neg.toPlainText().strip():
            g.neg.setPlainText("camera movement, people, morphing, flicker, cuts, extra furniture, changing colours, warped lines, text, watermark")
        c.run_node(g)
        return
    d = MarkDialog(c.window(), QImage(pics[0].path), list(getattr(g, "obj_marks", None) or []), canvas=c, img_path=pics[0].path)
    d.set_tool("move")
    d.tool = "move"
    if not d.exec():
        return
    g.obj_marks = [m for m in d.marks if m.get("move")]
    if not g.obj_marks:
        g.status.setText("Nothing was moved. Select an object, then drag it to where it should go.")
        return
    lines = []
    for i, m in enumerate(g.obj_marks):
        what = (m.get("label") if m.get("label") and m.get("label") != "selected object" else "") or "the marked object"
        lines.append("%s moves smoothly %s%s" % (what, move_words(m), (" and " + m["text"].strip()) if (m.get("text") or "").strip() else ""))
    txt = ("The camera stays locked off. Slowly and smoothly, " + "; ".join(lines) + ". Each object glides across the floor in one steady move with correct perspective, scale, contact shadows and reflections; "
           "everything else in the room stays perfectly still. No people, no morphing, no cuts. Photorealistic.")
    if OBJ_MOVE_TXT in cur:                               # the motion written last time is replaced
        cur = cur[:cur.index(OBJ_MOVE_TXT)].strip()
    g.prompt.setPlainText((cur + "\n" if cur else "") + txt)
    g.status.setText("%d move%s written into the prompt. Press Run." % (len(lines), "" if len(lines) == 1 else "s"))


OBJ_MOVE_TXT = "The camera stays locked off."


def add_preset_button(g):
    g.pre_btn = QPushButton("✦")
    g.pre_btn.setFixedWidth(34)
    g.pre_btn.setToolTip("Prompt builder: presets, style options, RAL colours")
    g.pre_btn.clicked.connect(lambda: open_prompt_builder(g))
    g.row.addWidget(g.pre_btn)
    if g.kind in ("gen", "video", "roomangle"):
        from PySide6.QtWidgets import QCheckBox as _CB
        g.edit_cb = _CB("Edit")
        g.edit_cb.setToolTip("Edit this image further: with this ticked, double-click the result to open the markup editor (brushes, pins, boxes). Point at the couch, write 'change the colour to #8a7f6a', and a Mark & Edit card is made next to this one, ready to apply. On a video it uses the last frame.")
        g.row.addWidget(g.edit_cb)
        if g.kind == "gen":
            import node_dof
            node_dof.attach(g)
        g.angle_btn = QPushButton("New angle")
        g.angle_btn.setToolTip("Preset for a new camera view. Connect picture 1 = the finished look of the room, picture 2 = the marked-up view from the new angle (beds, chairs, curtains labelled). One click fills in the full prompt and makes it.")
        g.angle_btn.clicked.connect(lambda: new_angle(g))
        g.row.addWidget(g.angle_btn)
        if g.kind == "video":
            g.move_btn = QPushButton("Move")
            g.move_btn.setToolTip("First and last frame: picture 1 = first view, picture 2 = the same room from the moved camera. One click sets 'start and end frame', writes the prompt that keeps every cushion, curtain and bed fold identical, and makes the clip.")
            g.move_btn.clicked.connect(lambda: move_between(g))
            g.row.addWidget(g.move_btn)
            g.objmove_btn = QPushButton("Move objects")
            g.objmove_btn.setToolTip("Make a clip in which furniture or objects move. One picture connected: mark the objects, drag them to their new places, and the motion is written into the prompt. Two pictures (before and after, for example from Mark & Edit with Move): the clip glides the objects from one to the other with the camera locked.")
            g.objmove_btn.clicked.connect(lambda: move_objects(g))
            g.row.addWidget(g.objmove_btn)
    import ai_ui
    ai_ui.add_voice_button(g, {"gen": "image", "mark": "edit", "video": "video"}.get(g.kind, "image"))


import node_dof as _dof  # noqa: E402
_dof.patch(GenNode)
_dof.install(GenNode)


# ------------------------------------------------------------------ register with the canvas
COSTERS.update({"mark": lambda c, g: _img_cost(c, g, runs=1), "aup": node_media.cost_upscale, "lastframe": lambda c, g: "Free"})
NodeCanvas.TOOLS.update({"mark": (MarkNode, "Mark & Edit"), "aup": (AreaUpscaleNode, "Area Upscale"), "lastframe": (FrameNode, "Video Frame")})
RUNNERS.update({"mark": run_mark, "aup": run_aup, "lastframe": run_frame})
EXTRA_ENTRIES.extend([("mark", "Mark & edit", "Point at objects, say what to change, one edit does it all", ("image", "text")),
                      ("aup", "Area upscale", "Upscale only a selected part of a picture", ("image",)),
                      ("lastframe", "Video frame", "Last or first frame of a video, to continue a clip", ("video",))])
