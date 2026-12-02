"""The node workspace: picture nodes and generator nodes on an endless canvas, joined by wires.
A wire from a picture (or another generator) into a generator says "use this picture". In the prompt, @name points at one of the
connected pictures. Pan with the middle mouse button or Space + drag, zoom with the wheel."""
import json
import os
import random
import re
import time

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFont, QIcon, QImage, QKeySequence, QPainter, QPainterPath, QPainterPathStroker, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QFileDialog, QLineEdit, QListWidget, QListWidgetItem, QFrame, QGraphicsItem, QGraphicsPathItem, QGraphicsProxyWidget, QGraphicsScene,
                               QGraphicsView, QLabel, QMenu, QPlainTextEdit, QPushButton, QToolButton, QVBoxLayout, QWidget, QHBoxLayout)

import look

ACCENT = "#86c9a0"
PORT_HIT = 18


def pal():
    if look.light():
        return dict(bg="#e9ebee", dot="#c5c9d0", card="#ffffff", edge="#c9ccd2", sub="#4a4f57", wire="#5b6fb5", img="#dfe2e7")
    return dict(bg="#232528", dot="#44474d", card="#35383d", edge="#4a4e55", sub="#c7cbd1", wire="#4a5a9a", img="#2b2d31")


def _png(img):
    ba = QByteArray()
    b = QBuffer(ba)
    b.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(b, "PNG")
    return bytes(ba.data())


class Node(QGraphicsItem):
    W = 300

    def __init__(self, canvas, nid, title):
        super().__init__()
        self.canvas, self.nid, self.title = canvas, nid, title
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges)
        self.setZValue(2)
        self.w, self.h = self.W, 200
        self.pix = None
        self.path = ""
        self.has_in = False
        self.wires = []

    def boundingRect(self):
        return QRectF(-16, -30, self.w + 32, self.h + 46)

    def out_pos(self):
        return self.mapToScene(self.w + 12, 26)

    def in_pos(self):
        return self.mapToScene(-12, 26)

    def img_rect(self):
        return QRectF(0, 0, self.w, self.h)

    def set_picture(self, path):
        """Show a picture file. Only a small copy is kept for painting, so big screenshots stay fast."""
        img = QImage(path)
        if img.isNull():
            return False
        self.path = path
        self.pix = QPixmap.fromImage(img.scaled(720, 720, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation) if max(img.width(), img.height()) > 720 else img)
        self.after_picture(img)
        self.update()
        return True

    def after_picture(self, img):
        pass

    def itemChange(self, change, value):
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            for w in self.wires:
                w.refresh()
            self.canvas.touch()
        return super().itemChange(change, value)

    def paint(self, p, opt, widget=None):
        c = pal()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        sel = self.isSelected()
        r = QRectF(0, 0, self.w, self.h)
        p.setPen(QPen(QColor(ACCENT if sel else c["edge"]), 2 if sel else 1))
        p.setBrush(QColor(c["card"]))
        p.drawRoundedRect(r, 12, 12)
        ir = self.img_rect()
        clip = QPainterPath()
        clip.addRoundedRect(r, 12, 12)
        p.save()
        p.setClipPath(clip)
        p.fillRect(ir, QColor(c["img"]))
        if self.pix is not None:
            s = self.pix.size().scaled(ir.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
            p.drawPixmap(QRectF(ir.x() + (ir.width() - s.width()) / 2, ir.y() + (ir.height() - s.height()) / 2, s.width(), s.height()).toRect(), self.pix)
        else:
            p.setPen(QColor(c["sub"]))
            p.drawText(ir, Qt.AlignmentFlag.AlignCenter, self.empty_text())
        p.restore()
        f = QFont(p.font())
        f.setPixelSize(12)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(c["sub"]))
        p.drawText(QRectF(4, -24, self.w - 8, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, p.fontMetrics().elidedText(self.title, Qt.TextElideMode.ElideRight, int(self.w - 8)))
        for show, pos in ((True, QPointF(self.w + 12, 26)), (self.has_in, QPointF(-12, 26))):
            if show:
                p.setPen(QPen(QColor(c["edge"]), 1))
                p.setBrush(QColor(c["card"]))
                p.drawEllipse(pos, 9, 9)
                p.setBrush(QColor(c["wire"]))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(pos, 3.5, 3.5)

    def empty_text(self):
        return ""

    def to_json(self):
        return {"id": self.nid, "x": self.pos().x(), "y": self.pos().y(), "title": self.title, "path": self.path}


class ImageNode(Node):
    kind = "image"

    def after_picture(self, img):
        self.h = max(120, min(380, int(self.w * img.height() / max(1, img.width()))))
        self.prepareGeometryChange()


class GenNode(Node):
    kind = "gen"
    IMG_H = 240
    PANEL_H = 132

    def __init__(self, canvas, nid, title):
        super().__init__(canvas, nid, title)
        self.w = 420
        self.has_in = True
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
        v.setContentsMargins(10, 8, 10, 8)
        v.setSpacing(6)
        self.prompt = QPlainTextEdit()
        self.prompt.setPlaceholderText("Describe the change. Use @picture-name for a connected picture.")
        self.prompt.setFixedHeight(54)
        self.prompt.textChanged.connect(canvas.touch)
        v.addWidget(self.prompt)
        row = QHBoxLayout()
        self.model = QComboBox()
        self.model.currentIndexChanged.connect(lambda _=0: canvas.touch())
        row.addWidget(self.model, 1)
        self.at_btn = QPushButton("@")
        self.at_btn.setFixedWidth(34)
        self.at_btn.clicked.connect(self._at_menu)
        row.addWidget(self.at_btn)
        self.run_btn = QPushButton("Generate")
        self.run_btn.setObjectName("run")
        self.run_btn.clicked.connect(lambda: canvas.run_node(self))
        row.addWidget(self.run_btn)
        v.addLayout(row)
        self.status = QLabel("")
        self.status.setStyleSheet("color:#9aa0a8;font-size:11px;")
        self.status.setWordWrap(True)
        self.status.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        v.addWidget(self.status)
        gw.resize(self.w, self.PANEL_H)
        self.proxy = QGraphicsProxyWidget(self)
        self.proxy.setWidget(gw)
        self.proxy.setPos(0, self.IMG_H)

    def img_rect(self):
        return QRectF(0, 0, self.w, self.IMG_H)

    def add_result(self, path):
        self.history.append(path)
        self.show_history(len(self.history) - 1)

    def show_history(self, i):
        if self.history:
            self.hi = max(0, min(len(self.history) - 1, i))
            self.set_picture(self.history[self.hi])

    def _arrow_rects(self):
        y = self.IMG_H - 34
        return QRectF(self.w / 2 - 62, y, 34, 26), QRectF(self.w / 2 + 28, y, 34, 26)

    def paint(self, p, opt, widget=None):
        super().paint(p, opt, widget)
        if len(self.history) > 1:                                # browse earlier results, like Magnific's arrows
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
        if e.button() == Qt.MouseButton.LeftButton and len(self.history) > 1:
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
            c = dict(bg="#ffffff", tx="#1d2024", ed="#f1f2f4", bd="#c9ccd2", bt="#e6e8eb")
        else:
            c = dict(bg="#35383d", tx="#eceef0", ed="#2b2d31", bd="#4a4e55", bt="#3e4147")
        self.gw.setStyleSheet("QWidget#gw{background:%(bg)s;border-bottom-left-radius:12px;border-bottom-right-radius:12px;} QWidget{color:%(tx)s;}"
                              "QLabel{background:transparent;} QPlainTextEdit{background:%(ed)s;border:1px solid %(bd)s;border-radius:8px;padding:4px;}"
                              "QComboBox{background:%(bt)s;border:1px solid %(bd)s;border-radius:8px;padding:3px 8px;}"
                              "QPushButton{background:%(bt)s;border:1px solid %(bd)s;border-radius:8px;padding:4px 10px;}"
                              "QPushButton:hover{border-color:#86c9a0;} QPushButton#run{background:#86c9a0;border-color:#86c9a0;font-weight:700;color:#17261e;}" % c)

    def empty_text(self):
        return "Connect pictures in, write a prompt,\nthen press Generate"

    def fill_models(self, names, keep=""):
        cur = keep or self.model.currentText()
        self.model.blockSignals(True)
        self.model.clear()
        self.model.addItems(names)
        i = self.model.findText(cur)
        self.model.setCurrentIndex(i if i >= 0 else 0)
        self.model.blockSignals(False)

    def _at_menu(self):
        m = QMenu(self.at_btn)
        for n in [x for x in self.canvas.inputs_of(self) if x.kind in ('image', 'gen')]:
            m.addAction(n.title, lambda t=n.title: self.prompt.insertPlainText("@" + t.replace(" ", "_") + " "))
        if not m.actions():
            m.addAction("Connect a picture first").setEnabled(False)
        m.exec(self.at_btn.mapToGlobal(self.at_btn.rect().bottomLeft()))

    def set_busy(self, b, text=""):
        self.busy = b
        self.run_btn.setEnabled(not b)
        self.status.setText(text if len(text) < 170 else text[:167] + "...")
        self.status.setToolTip(text)

    def to_json(self):
        d = super().to_json()
        d.update(prompt=self.prompt.toPlainText(), model=self.model.currentText(), history=self.history, hi=self.hi)
        return d


class TextNode(Node):
    """A note whose text flows into generators. The List kind sends one prompt per line (a batch)."""
    kind = "text"

    def __init__(self, canvas, nid, title, is_list=False):
        super().__init__(canvas, nid, title)
        self.is_list = is_list
        if is_list:
            self.kind = "list"
        self.w, self.h = 300, 170
        self.edit = QPlainTextEdit()
        self.edit.setPlaceholderText("One prompt per line. Each line makes its own picture." if is_list else "Write a prompt, a script or a note. Connect it to a generator.")
        self.edit.textChanged.connect(canvas.touch)
        self.edit.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.edit.setStyleSheet("QPlainTextEdit{background:transparent;border:none;padding:6px;color:%s;}" % ("#1d2024" if look.light() else "#eceef0"))
        self.proxy = QGraphicsProxyWidget(self)
        self.proxy.setWidget(self.edit)
        self.proxy.setPos(6, 6)
        self.edit.resize(self.w - 12, self.h - 12)

    def apply_theme(self):
        self.edit.setStyleSheet("QPlainTextEdit{background:transparent;border:none;padding:6px;color:%s;}" % ("#1d2024" if look.light() else "#eceef0"))

    def text(self):
        return self.edit.toPlainText().strip()

    def items(self):
        return [ln.strip() for ln in self.edit.toPlainText().splitlines() if ln.strip()]

    def to_json(self):
        d = super().to_json()
        d["text"] = self.edit.toPlainText()
        return d


class Wire(QGraphicsPathItem):
    def __init__(self, src, dst):
        super().__init__()
        self.src, self.dst = src, dst
        self.setZValue(1)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        src.wires.append(self)
        dst.wires.append(self)
        self.refresh()

    def refresh(self):
        a, b = self.src.out_pos(), self.dst.in_pos()
        d = max(60.0, abs(b.x() - a.x()) * 0.5)
        pth = QPainterPath(a)
        pth.cubicTo(a + QPointF(d, 0), b - QPointF(d, 0), b)
        self.prepareGeometryChange()
        self.setPath(pth)

    def shape(self):
        st = QPainterPathStroker()
        st.setWidth(16)
        return st.createStroke(self.path())

    def paint(self, p, opt, widget=None):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(QColor(ACCENT if self.isSelected() else pal()["wire"]), 2.4 if self.isSelected() else 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(self.path())

    def detach(self):
        for n in (self.src, self.dst):
            if self in n.wires:
                n.wires.remove(self)


class NodeCanvas(QGraphicsView):
    def __init__(self, win, store, parent=None):
        super().__init__(parent)
        self.win, self.store = win, store          # store: file the workspace is saved in
        self.setScene(QGraphicsScene(self))
        self.scene().setSceneRect(-20000, -20000, 40000, 40000)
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
        self._loading = False
        self._threads = []
        self._build_bar()
        self.hint = QLabel("Press Space to add a node, or right-click the canvas.\nDrag in pictures, or paste with Ctrl+V.", self)
        self.hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.hint.setStyleSheet("color:#6c7078;font-size:15px;background:transparent;")
        self.hint.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    # ---------- floating toolbar (left, like the reference)
    def _build_bar(self):
        self.bar = QFrame(self)
        self.bar.setObjectName("nodeBar")
        lay = QVBoxLayout(self.bar)
        lay.setContentsMargins(6, 8, 6, 8)
        lay.setSpacing(4)
        self._bar_btns = []

        def btn(icon, tip, fn, check=False):
            b = QToolButton()
            b.setToolTip(tip)
            b.setCheckable(check)
            b.setFixedSize(38, 38)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False: fn())
            lay.addWidget(b)
            self._bar_btns.append((b, icon))
            return b
        self.add_btn = btn("import", "Add", self._add_menu)
        self.hand_btn = btn("compass", "Move the canvas (or use the middle mouse button)", self._toggle_hand, True)
        btn("pdf", "Add a generator", lambda: self.add_gen(self._view_center()))
        btn("export", "Save the selected picture as...", self.save_selected)
        btn("results", "Fit everything on screen", self.fit_all)
        btn("building", "Delete the selected (Delete key)", self.delete_selected)
        self.restyle()

    def restyle(self):
        c = pal()
        self.setBackgroundBrush(QBrush(QColor(c["bg"])))
        self.bar.setStyleSheet("QFrame#nodeBar{background:%s;border:1px solid %s;border-radius:14px;} QToolButton{background:transparent;border:none;border-radius:10px;}"
                               "QToolButton:hover{background:%s;} QToolButton:checked{background:%s;}" % (c["card"], c["edge"], c["edge"], ACCENT))
        for b, ic in self._bar_btns:
            b.setIcon(QIcon(look.icon_pixmap(ic, "#c7cbd1" if not look.light() else "#44474d", 20, 2)))
        for n in self.nodes:
            if isinstance(n, (GenNode, TextNode)):
                n.apply_theme()
        self.viewport().update()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.bar.adjustSize()
        self.bar.move(16, max(12, (self.height() - self.bar.height()) // 2))
        self.hint.setGeometry(0, 0, self.width(), self.height())

    def _add_menu(self):
        m = QMenu(self)
        m.addAction("Picture from a file...", self.add_images_dialog)
        m.addAction("Picture from the clipboard (Ctrl+V)", self.paste)
        m.addAction("Text", lambda: self.add_text(self._view_center()))
        m.addAction("List (one prompt per line)", lambda: self.add_text(self._view_center(), True))
        m.addAction("Generator", lambda: self.add_gen(self._view_center()))
        m.addAction("Search nodes (Space)", self.spotlight)
        b = self.add_btn
        m.exec(b.mapToGlobal(b.rect().topRight()))

    def contextMenuEvent(self, e):
        pos = self.mapToScene(e.pos())
        m = QMenu(self)
        it = self.itemAt(e.pos())
        while it is not None and not isinstance(it, Node):
            it = it.parentItem()
        if isinstance(it, Node):
            if not it.isSelected():
                self.scene().clearSelection()
                it.setSelected(True)
            if it.path:
                m.addAction("Mark up in the Render page", lambda n=it: self._markup(n))
                m.addAction("Save picture as...", self.save_selected)
            m.addAction("Duplicate", self.duplicate_selected)
            m.addAction("Delete", self.delete_selected)
        else:
            m.addAction("Add text", lambda: self.add_text(pos))
            m.addAction("Add list", lambda: self.add_text(pos, True))
            m.addAction("Add picture...", lambda: self.add_images_dialog(pos))
            m.addAction("Paste picture", lambda: self.paste(pos))
            m.addAction("Add generator", lambda: self.add_gen(pos))
        m.exec(e.globalPos())

    def spotlight(self):
        """Press Space on the canvas: type to search the nodes, Enter places one (like Magnific's Spotlight)."""
        pos = self.mapToScene(self.mapFromGlobal(self.cursor().pos())) if self.viewport().rect().contains(self.viewport().mapFromGlobal(self.cursor().pos())) else self._view_center()
        d = QDialog(self, Qt.WindowType.Popup)
        d.setObjectName("spot")
        v = QVBoxLayout(d)
        v.setContentsMargins(10, 10, 10, 10)
        ed = QLineEdit()
        ed.setPlaceholderText("Search nodes...  (Image, Text, List, Generator)")
        lst = QListWidget()
        v.addWidget(ed)
        v.addWidget(lst)
        entries = [("Image generator", "Makes pictures from a prompt and connected pictures", lambda: self.add_gen(pos)),
                   ("Text", "A prompt or note that feeds generators", lambda: self.add_text(pos)),
                   ("List", "One prompt per line: one picture per line", lambda: self.add_text(pos, True)),
                   ("Picture (upload)", "Add pictures from your computer", lambda: self.add_images_dialog(pos)),
                   ("Picture (paste)", "Paste the picture on the clipboard", lambda: self.paste(pos))]
        for t, sub, fn in entries:
            it = QListWidgetItem("%s   -   %s" % (t, sub))
            it.setData(Qt.ItemDataRole.UserRole, fn)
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
                it.data(Qt.ItemDataRole.UserRole)()
        ed.textChanged.connect(flt)
        ed.returnPressed.connect(go)
        lst.itemActivated.connect(lambda _it: go())
        d.resize(460, 250)
        d.move(self.mapToGlobal(self.rect().center()) - QPointF(230, 160).toPoint())
        ed.setFocus()
        d.exec()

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
        n.setPos(pos)
        self.scene().addItem(n)
        self.nodes.append(n)
        self.hint.hide()
        self.touch()
        return n

    def add_image(self, path, pos, nid=None, title=None):
        n = ImageNode(self, nid or self._new_id(), title or os.path.splitext(os.path.basename(path))[0])
        if not n.set_picture(path):
            return None
        return self._register(n, pos)

    def add_gen(self, pos, nid=None, title=None):
        nid = nid or self._new_id()
        n = GenNode(self, nid, title or "Image Generator #%d" % (sum(isinstance(x, GenNode) for x in self.nodes) + 1))
        n.fill_models(self.win.model_names(), "")
        return self._register(n, pos)

    def add_text(self, pos, is_list=False, nid=None, title=None):
        nid = nid or self._new_id()
        n = TextNode(self, nid, title or ("List" if is_list else "Text"), is_list)
        return self._register(n, pos)

    def add_images_dialog(self, pos=None):
        fs, _ = QFileDialog.getOpenFileNames(self, "Add pictures", os.path.expanduser("~"), "Pictures (*.png *.jpg *.jpeg *.webp *.bmp)")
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
        return [w.src for w in self.wires if w.dst is g]

    def _upstream(self, n, seen=None):
        seen = seen if seen is not None else set()
        for w in self.wires:
            if w.dst is n and w.src not in seen:
                seen.add(w.src)
                self._upstream(w.src, seen)
        return seen

    def connect_nodes(self, src, dst):
        if src is dst or not dst.has_in or any(w.src is src and w.dst is dst for w in self.wires):
            return None
        if src in self._downstream(dst):
            return None                                       # a loop
        w = Wire(src, dst)
        self.scene().addItem(w)
        self.wires.append(w)
        self.touch()
        return w

    def _downstream(self, n, seen=None):
        seen = seen if seen is not None else set()
        for w in self.wires:
            if w.src is n and w.dst not in seen:
                seen.add(w.dst)
                self._downstream(w.dst, seen)
        return seen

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
        self.hint.setVisible(not self.nodes)
        self.touch()

    def _drop_wire(self, w):
        w.detach()
        if w in self.wires:
            self.wires.remove(w)
        self.scene().removeItem(w)

    def save_selected(self):
        sel = [n for n in self.scene().selectedItems() if isinstance(n, Node) and n.path]
        if not sel:
            return
        p, _ = QFileDialog.getSaveFileName(self, "Save picture", os.path.join(os.path.expanduser("~"), "Pictures", os.path.basename(sel[0].path)), "PNG (*.png)")
        if p:
            QImage(sel[0].path).save(p, "PNG")

    # ---------- view
    def fit_all(self):
        if self.nodes:
            r = self.scene().itemsBoundingRect().adjusted(-80, -80, 80, 80)
            self.fitInView(r, Qt.AspectRatioMode.KeepAspectRatio)
            self._clamp_zoom()

    def _clamp_zoom(self):
        s = self.transform().m11()
        if s > 1.0:
            self.resetTransform()
            self.centerOn(self.scene().itemsBoundingRect().center())

    def wheelEvent(self, e):
        k = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        s = self.transform().m11() * k
        if 0.15 < s < 3.0:
            self.scale(k, k)

    def _toggle_hand(self):
        self._hand = self.hand_btn.isChecked()
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag if self._hand else QGraphicsView.DragMode.RubberBandDrag)

    def drawBackground(self, p, rect):
        c = pal()
        p.fillRect(rect, QColor(c["bg"]))
        if self.transform().m11() < 0.35:
            return
        g = 28
        p.setPen(QPen(QColor(c["dot"]), 2))
        x0, y0 = int(rect.left() // g) * g, int(rect.top() // g) * g
        pts = [QPointF(x, y) for x in range(x0, int(rect.right()) + g, g) for y in range(y0, int(rect.bottom()) + g, g)]
        p.drawPoints(pts)

    # ---------- mouse: wires, panning
    def _port_at(self, sp, out):
        for n in reversed(self.nodes):
            pos = n.out_pos() if out else (n.in_pos() if n.has_in else None)
            if pos is not None and (pos - sp).manhattanLength() < PORT_HIT * 1.2:
                return n
        return None

    def mousePressEvent(self, e):
        sp = self.mapToScene(e.position().toPoint())
        if e.button() == Qt.MouseButton.MiddleButton or (e.button() == Qt.MouseButton.LeftButton and self._space):
            self._pan = e.position().toPoint()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if e.button() == Qt.MouseButton.LeftButton and not self._hand:
            n = self._port_at(sp, True)
            if n is not None:
                self._from = n
                self._tmp = QGraphicsPathItem()
                self._tmp.setPen(QPen(QColor(ACCENT), 2, Qt.PenStyle.DashLine))
                self._tmp.setZValue(5)
                self.scene().addItem(self._tmp)
                return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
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
        if self._pan is not None:
            self._pan = None
            self.setCursor(Qt.CursorShape.ArrowCursor)
            return
        if self._tmp is not None:
            sp = self.mapToScene(e.position().toPoint())
            self.scene().removeItem(self._tmp)
            self._tmp = None
            dst = self._port_at(sp, False)
            if dst is None:                                   # dropped on the node body: also fine
                it = self.scene().itemAt(sp, self.transform())
                while it is not None and not isinstance(it, Node):
                    it = it.parentItem()
                dst = it if isinstance(it, Node) and it.has_in else None
            if dst is not None:
                self.connect_nodes(self._from, dst)
            self._from = None
            return
        super().mouseReleaseEvent(e)

    def _typing(self):
        fi = self.scene().focusItem()
        return isinstance(fi, QGraphicsProxyWidget) or isinstance(QApplication.focusWidget(), QPlainTextEdit)

    def keyPressEvent(self, e):
        if self._typing():
            return super().keyPressEvent(e)                     # the keys belong to the prompt box
        if e.key() == Qt.Key.Key_Space and not e.isAutoRepeat():
            self.spotlight()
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
        if e.mimeData().hasUrls() or e.mimeData().hasImage():
            e.acceptProposedAction()

    def dragMoveEvent(self, e):
        e.acceptProposedAction()

    def dropEvent(self, e):
        pos = self.mapToScene(e.position().toPoint())
        md = e.mimeData()
        if md.hasUrls():
            for i, u in enumerate(md.urls()):
                if u.isLocalFile():
                    self.add_image(u.toLocalFile(), pos + QPointF(40 * i, 40 * i))
        elif md.hasImage():
            self.add_image(self._store_image(QImage(md.imageData())), pos)
        e.acceptProposedAction()

    # ---------- running a generator
    def _mentioned_first(self, g, text):
        ins = self.inputs_of(g)
        order = []
        for tok in re.findall(r"@([^\s,;:!?]+)", text):
            t = tok.lower().rstrip(".")
            for n in ins:
                nm = n.title.replace(" ", "_").lower()
                if (nm.startswith(t) or t.startswith(nm)) and n not in order:
                    order.append(n)
                    break
        return order + [n for n in ins if n not in order]

    def run_node(self, g):
        if g.busy:
            return
        w = self.win.workflow_by_name(g.model.currentText())
        if not w:
            g.status.setText("Pick a model first.")
            return
        ins = self.inputs_of(g)
        texts = [n.text() for n in ins if isinstance(n, TextNode) and not n.is_list and n.text()]
        lists = [n.items() for n in ins if isinstance(n, TextNode) and n.is_list and n.items()]
        own = g.prompt.toPlainText().strip()
        ordered = [n for n in self._mentioned_first(g, own) if n.kind in ("image", "gen") and n.path and os.path.exists(n.path)]
        for i, n in enumerate(ordered):                       # @name becomes "picture 1" etc. for the model
            own = re.sub(r"@" + re.escape(n.title.replace(" ", "_")) + r"\.?", "picture %d" % (i + 1), own, flags=re.I)
        base = "\n".join(texts + ([own] if own else []))
        items = lists[0] if lists else [""]                   # a List node: one picture per line, run one after the other
        if not base and not lists:
            g.status.setText("Write a prompt first (or connect a Text node).")
            return
        if w["needs_image"] and not ordered:
            g.status.setText("Connect a picture into this generator first.")
            return
        job = {"width": 1024, "height": 1024}
        if ordered:
            img = QImage(ordered[0].path)
            if max(img.width(), img.height()) > 2048:
                img = img.scaled(2048, 2048, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            png = _png(img)
            job.update(width=img.width(), height=img.height(), image=png, markup=png)
            if w.get("router"):                               # cloud models take several reference pictures: all connected ones, @-mentioned first
                pics = [png]
                for n in ordered[1:10]:
                    im2 = QImage(n.path)
                    if max(im2.width(), im2.height()) > 2048:
                        im2 = im2.scaled(2048, 2048, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                    pics.append(_png(im2))
                job["images"] = pics
        g._batch = {"w": w, "job": job, "base": base, "items": items, "i": 0}
        g.set_busy(True, "Starting...")
        self._run_next(g)

    def _run_next(self, g):
        bt = g._batch
        item = bt["items"][bt["i"]]
        job = dict(bt["job"], prompt=(bt["base"] + ("\n" if bt["base"] and item else "") + item).strip(), seed=random.randint(0, 2 ** 31 - 1))
        tag = "" if len(bt["items"]) == 1 else "(%d of %d) " % (bt["i"] + 1, len(bt["items"]))
        th = self.win.start_job(bt["w"], job, lambda s, g=g, tag=tag: g.status.setText(tag + s), lambda imgs, err, g=g: self._done(g, imgs, err))
        self._threads.append(th)

    def _done(self, g, imgs, err):
        self._threads = [t for t in self._threads if t.isRunning()]
        bt = g._batch
        if err:
            g.set_busy(False, "Error: " + err)
            return
        for p in self.win.save_results(imgs, bt["w"]["name"]):
            g.add_result(p)                                   # every result stays in the node's history (arrows on the picture)
        bt["i"] += 1
        if bt["i"] < len(bt["items"]):
            self._run_next(g)
            return
        g.set_busy(False, "Done. Saved in Pictures > MCP Render Studio.")
        self.touch()

    # ---------- saving the workspace
    def touch(self):
        if not self._loading:
            self._save_t.start(700)

    def save(self):
        try:
            os.makedirs(os.path.dirname(self.store), exist_ok=True)
            data = {"next": self._next, "nodes": [dict(n.to_json(), kind=n.kind) for n in self.nodes], "wires": [[w.src.nid, w.dst.nid] for w in self.wires],
                    "view": [self.horizontalScrollBar().value(), self.verticalScrollBar().value(), self.transform().m11()]}
            with open(self.store, "w", encoding="utf-8") as f:
                json.dump(data, f)
        except Exception:
            pass

    def load(self):
        try:
            with open(self.store, encoding="utf-8") as f:
                data = json.load(f)
        except Exception:
            return
        self._loading = True
        by = {}
        self._next = int(data.get("next", 1))
        for d in data.get("nodes", []):
            n = self._make(d, QPointF(d.get("x", 0), d.get("y", 0)), d["id"])
            if n:
                by[d["id"]] = n
        for a, b in data.get("wires", []):
            if a in by and b in by:
                self.connect_nodes(by[a], by[b])
        self._loading = False
        self.hint.setVisible(not self.nodes)
        QTimer.singleShot(0, self.fit_all)

    def _make(self, d, pos, nid=None):
        """Build a node from its saved data (used when loading and when duplicating)."""
        k = d.get("kind")
        if k == "gen":
            n = self.add_gen(pos, nid, d.get("title"))
            n.prompt.setPlainText(d.get("prompt", ""))
            n.fill_models(self.win.model_names(), d.get("model", ""))
            n.history = [p for p in d.get("history", []) if os.path.exists(p)]
            if n.history:
                n.show_history(d.get("hi", len(n.history) - 1))
            elif d.get("path") and os.path.exists(d["path"]):
                n.set_picture(d["path"])
            return n
        if k in ("text", "list"):
            n = self.add_text(pos, k == "list", nid, d.get("title"))
            n.edit.setPlainText(d.get("text", ""))
            return n
        if d.get("path") and os.path.exists(d["path"]):
            return self.add_image(d["path"], pos, nid, d.get("title"))
        return None

    def duplicate_selected(self):
        for n in [x for x in self.scene().selectedItems() if isinstance(x, Node)]:
            d = dict(n.to_json(), kind=n.kind)
            d["title"] = n.title + " copy"
            c = self._make(d, n.pos() + QPointF(40, 40))
            if c:
                self.scene().clearSelection()
                c.setSelected(True)

    def refresh_models(self):
        names = self.win.model_names()
        for n in self.nodes:
            if isinstance(n, GenNode):
                n.fill_models(names)
