"""Director's Cut: the inputs panel. Pictures, videos, audio and text are added here with plain buttons (or dropped in), and feed the Video Timeline card beside it.
Behind the scenes each input is a card on the Director canvas, joined to the timeline card; the canvas shows only the timeline card, so there is no workspace to manage."""
import os
import look

from PySide6.QtCore import QPointF, QSize, Qt
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import (QApplication, QFileDialog, QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QScrollArea, QVBoxLayout, QWidget)

import node_canvas as NC
import node_media

KINDS = (("image", "Pictures", "Up to 9. They keep a person, a place or a look. Call them @name in your text, or they are used in order.", "Pictures (*.png *.jpg *.jpeg *.webp *.bmp)"),
         ("video", "Videos", "Clips to continue, or (marked Ref in the timeline) to copy movement from.", "Videos (*.mp4 *.mov *.webm *.m4v)"),
         ("audio", "Audio", "A voice, music or sound to follow (up to 3).", "Audio (*.mp3 *.wav *.m4a *.aac *.ogg *.flac)"))
FAR = -6000                                           # inputs sit far outside the view (and are hidden): only the timeline card is shown


def kind_of(n):
    if isinstance(n, NC.ImageNode):
        return "image"
    if getattr(n, "kind", "") == "vfile":
        return "video"
    if getattr(n, "kind", "") == "afile":
        return "audio"
    if isinstance(n, NC.TextNode):
        return "text"
    return ""


class Inputs(QWidget):
    def __init__(self, canvas, parent=None):
        super().__init__(parent)
        self.cv = canvas
        self.tnode = None
        self.lists, self.nodes = {}, {k: [] for k, *_ in KINDS}
        self.text_node = None
        self.setFixedWidth(330)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 8, 0)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.Shape.NoFrame)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sa.setStyleSheet(look.theme_qss("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }"))
        outer.addWidget(sa)
        inner = QWidget()
        sa.setWidget(inner)
        v = QVBoxLayout(inner)
        v.setContentsMargins(0, 0, 4, 0)
        v.setSpacing(12)
        head = QLabel("<span style='font-size:15px;font-weight:700;'>Your inputs</span><br><span style='color:#8a8f98;'>Add what the new footage should be made from. Everything here goes to the timeline card on the right.</span>")
        head.setWordWrap(True)
        v.addWidget(head)
        import film_studio
        studio = QPushButton("Film Studio")
        studio.clicked.connect(lambda: film_studio.show(self.cv, panel=self))
        v.addWidget(studio)
        for kind, title, hint, flt in KINDS:
            v.addWidget(self._section(kind, title, hint, flt))
        v.addWidget(self._text_section())
        v.addStretch(1)

    # ---------- sections
    def _frame(self, title, hint):
        f = QFrame()
        f.setStyleSheet(look.theme_qss("QFrame#sec{background:#151412;border:1px solid #2a2721;border-radius:10px;}"))
        f.setObjectName("sec")
        lay = QVBoxLayout(f)
        lay.setContentsMargins(10, 8, 10, 10)
        lay.setSpacing(6)
        t = QLabel(look.theme_qss("<span style='color:#e0cf94;font-weight:700;'>%s</span>" % title))
        lay.addWidget(t)
        h = QLabel(hint)
        h.setWordWrap(True)
        h.setStyleSheet(look.theme_qss("color:#8a8f98;font-size:11px;"))
        lay.addWidget(h)
        return f, lay

    def _section(self, kind, title, hint, flt):
        f, lay = self._frame(title, hint)
        lst = QListWidget()
        lst.setSelectionMode(QListWidget.SelectionMode.ExtendedSelection)
        lst.setStyleSheet(look.theme_qss("QListWidget{background:#0e0d0c;border:1px solid #2a2721;border-radius:6px;} QListWidget::item:selected{background:#2a2518;border:1px solid #b39a55;}"))
        if kind == "image":
            lst.setViewMode(QListWidget.ViewMode.IconMode)
            lst.setIconSize(QSize(72, 54))
            lst.setResizeMode(QListWidget.ResizeMode.Adjust)
            lst.setMovement(QListWidget.Movement.Static)
            lst.setSpacing(4)
            lst.setFixedHeight(130)
        else:
            lst.setFixedHeight(84)
        lst.setAcceptDrops(True)
        lst.dragEnterEvent = lambda e: e.acceptProposedAction() if e.mimeData().hasUrls() else None
        lst.dragMoveEvent = lambda e: e.acceptProposedAction()
        lst.dropEvent = lambda e, k=kind: self._dropped(k, e)
        self.lists[kind] = lst
        lay.addWidget(lst)
        row = QHBoxLayout()
        add = QPushButton("Add %s..." % title.lower())
        add.setObjectName("run")
        add.clicked.connect(lambda _=False, k=kind, fl=flt, t=title: self._add_dialog(k, fl, t))
        rm = QPushButton("Remove")
        rm.clicked.connect(lambda _=False, k=kind: self._remove(k))
        row.addWidget(add, 1)
        if kind == "image":
            ps = QPushButton("Paste")
            ps.setToolTip("Paste a picture from the clipboard (Ctrl+V)")
            ps.clicked.connect(self._paste)
            row.addWidget(ps)
        row.addWidget(rm)
        lay.addLayout(row)
        return f

    def _text_section(self):
        f, lay = self._frame("Notes (optional)", "Extra words for the footage: a script, a dialogue line, or what the pictures show. They are added to what you type in the timeline card.")
        self.text = QPlainTextEdit()
        self.text.setFixedHeight(84)
        self.text.setPlaceholderText("e.g. a quiet winter morning, the owner says: 'Welcome home.'")
        self.text.setStyleSheet(look.theme_qss("QPlainTextEdit{background:#0e0d0c;border:1px solid #2a2721;border-radius:6px;color:#eceef0;}"))
        self.text.textChanged.connect(self._text_changed)
        lay.addWidget(self.text)
        return f

    # ---------- the canvas side
    def _hide(self, n):
        n.setVisible(False)
        for w in list(n.wires):
            w.setVisible(False)

    def attach(self, tnode):
        self.tnode = tnode

    def _place(self, kind):
        return QPointF(FAR, 300 * (sum(len(v) for v in self.nodes.values()) + 1))

    def _new_node(self, kind, path):
        if kind == "image":
            n = self.cv.add_image(path, self._place(kind))
        else:
            n = self.cv.add_media("vfile" if kind == "video" else "afile", path, self._place(kind))
        if n is None:
            return None
        self.cv.connect_nodes(n, self.tnode)
        self._hide(n)
        return n

    def add_path(self, kind, path):
        if not os.path.exists(path):
            return
        cap = 9 if kind == "image" else 3
        if len(self.nodes[kind]) >= cap:
            return
        n = self._new_node(kind, path)
        if n is not None:
            self.nodes[kind].append(n)
            self._list_item(kind, n)
            self.cv.touch()

    def _list_item(self, kind, n):
        it = QListWidgetItem(os.path.basename(n.path))
        if kind == "image":
            pm = QPixmap(n.path)
            if not pm.isNull():
                it.setIcon(QIcon(pm.scaled(72, 54, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)))
            it.setText("%d" % len(self.nodes[kind]))
            it.setToolTip(os.path.basename(n.path))
        self.lists[kind].addItem(it)

    def _add_dialog(self, kind, flt, title):
        fs, _ = QFileDialog.getOpenFileNames(self, "Add " + title.lower(), os.path.expanduser("~"), flt)
        for f in fs:
            self.add_path(kind, f)

    def _dropped(self, kind, e):
        for u in e.mimeData().urls():
            if u.isLocalFile():
                self.add_path(kind, u.toLocalFile())
        e.acceptProposedAction()

    def _paste(self):
        md = QApplication.clipboard().mimeData()
        from PySide6.QtGui import QImage
        if md.hasImage():
            img = QImage(md.imageData())
            if not img.isNull():
                self.add_path("image", self.cv._store_image(img))
                return
        if md.hasUrls():
            for u in md.urls():
                if u.isLocalFile():
                    self.add_path("image", u.toLocalFile())

    def _remove(self, kind):
        lst = self.lists[kind]
        rows = sorted({lst.row(i) for i in lst.selectedItems()}, reverse=True)
        for r in rows:
            n = self.nodes[kind].pop(r)
            lst.takeItem(r)
            for w in list(n.wires):
                self.cv._drop_wire(w)
            if n in self.cv.nodes:
                self.cv.nodes.remove(n)
            self.cv.scene().removeItem(n)
        if kind == "image":                                   # the numbers shown follow the picture order
            for i in range(lst.count()):
                lst.item(i).setText("%d" % (i + 1))
        if rows:
            self.cv.touch()

    def _text_changed(self):
        t = self.text.toPlainText()
        if self.text_node is None:
            if not t.strip():
                return
            self.text_node = self.cv.add_text(QPointF(FAR, -400))
            self.text_node.title = "Director notes"
            self.cv.connect_nodes(self.text_node, self.tnode)
            self._hide(self.text_node)
        self.text_node.edit.setPlainText(t)
        self.cv.touch()

    # ---------- when the page opens: show what the saved canvas holds
    def sync(self):
        for kind in self.nodes:
            self.nodes[kind] = []
            self.lists[kind].clear()
        self.text_node = None
        ins = self.cv.inputs_of(self.tnode) if self.tnode is not None else []
        for n in ins:
            k = kind_of(n)
            if k in self.nodes:
                self.nodes[k].append(n)
                self._list_item(k, n)
                self._hide(n)
            elif k == "text":
                self.text_node = n
                self.text.blockSignals(True)
                self.text.setPlainText(n.edit.toPlainText())
                self.text.blockSignals(False)
                self._hide(n)
        if self.text_node is None:
            self.text.blockSignals(True)
            self.text.clear()
            self.text.blockSignals(False)
