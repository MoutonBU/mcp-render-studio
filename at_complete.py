"""Typing @ in a prompt box lists the pictures, videos and sounds connected to the card; pick one (arrows + Enter / Tab, or click) and its @name is put in.
Names that match a connected item are shown in blue in the box, a name that matches nothing is shown in orange."""
import re

from PySide6.QtCore import QEvent, QObject, QPoint, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QSyntaxHighlighter, QTextCharFormat, QPixmap
from PySide6.QtWidgets import QListWidget, QListWidgetItem

KINDS = (("image", "Picture", "#5aa9ff"), ("video", "Video", "#7fd48a"), ("audio", "Audio", "#e0a84f"))
TOKEN = re.compile(r"@([\w\-.]*)$")                         # names can hold dots (Seedream5.0_Pro_image_edit_00047)
MENTION = re.compile(r"@[\w\-]+(?:\.[\w\-]+)*")


def sources(node):
    """[(kind label, colour, name with underscores, node)] for everything connected to the card, pictures first."""
    out = []
    try:
        ins = node.canvas.inputs_of(node)
    except Exception:
        return out
    for typ, label, col in KINDS:
        for n in ins:
            if getattr(n, "out_type", None) == typ:
                out.append((label, col, n.title.replace(" ", "_"), n))
    return out


class _Light(QSyntaxHighlighter):
    def __init__(self, doc, node):
        super().__init__(doc)
        self.node = node

    def highlightBlock(self, text):
        known = {nm.lower(): col for _l, col, nm, _n in sources(self.node)}
        taken = []
        for nm in sorted(known, key=len, reverse=True):                # connected names first, longest first: the WHOLE name is marked, dots and all
            for m in re.finditer(r"@" + re.escape(nm) + r"(?![\w\-])", text, re.I):
                if any(a < m.end() and m.start() < b for a, b in taken):
                    continue
                taken.append((m.start(), m.end()))
                f = QTextCharFormat()
                f.setForeground(QColor(known[nm]))
                f.setBackground(QColor(90, 169, 255, 60) if known[nm] == "#5aa9ff" else QColor(255, 255, 255, 30))
                f.setFontWeight(QFont.Weight.Bold)
                self.setFormat(m.start(), m.end() - m.start(), f)
        for m in MENTION.finditer(text):
            if any(a < m.end() and m.start() < b for a, b in taken):
                continue
            f = QTextCharFormat()                                       # matches nothing connected
            f.setForeground(QColor("#e08a4f"))
            f.setFontUnderline(True)
            self.setFormat(m.start(), m.end() - m.start(), f)


class _Pop(QObject):
    def __init__(self, node, edit):
        super().__init__(edit)
        self.node, self.edit = node, edit
        self.lst = QListWidget()
        self.lst.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.lst.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.lst.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.lst.setStyleSheet("QListWidget{background:#16140f;color:#eceef0;border:1px solid #5aa9ff;border-radius:6px;font-size:13px;outline:0;}"
                               "QListWidget::item{padding:4px 8px;}QListWidget::item:selected{background:#1f4f86;color:#ffffff;}")
        self.lst.itemClicked.connect(lambda it: self.accept(it))
        self.light = _Light(edit.document(), node)
        self._sig = ""
        edit.installEventFilter(self)
        edit.textChanged.connect(self.update)
        edit.cursorPositionChanged.connect(self.update)
        self.tick = QTimer(self)
        self.tick.timeout.connect(self._retint)
        self.tick.start(1500)

    def _retint(self):
        sig = "|".join(nm for _l, _c, nm, _n in sources(self.node))
        if sig != self._sig:
            self._sig = sig
            self.light.rehighlight()

    def token(self):
        c = self.edit.textCursor()
        pre = self.edit.toPlainText()[:c.position()]
        m = TOKEN.search(pre)
        return (m.group(1), c.position() - len(m.group(0))) if m else None

    def update(self, *_a):
        t = self.token() if (self.edit.hasFocus() or self.edit.viewport().hasFocus() or getattr(self, "force", False)) else None
        if t is None:
            self.lst.hide()
            return
        part = t[0].lower()
        items = [s for s in sources(self.node) if part in s[2].lower()]
        if not items:
            self.lst.hide()
            return
        self.lst.clear()
        for label, col, nm, n in items:
            it = QListWidgetItem("%s   @%s" % (label, nm))
            it.setForeground(QColor(col))
            it.setData(Qt.ItemDataRole.UserRole, nm)
            pm = getattr(n, "pix", None)
            if isinstance(pm, QPixmap) and not pm.isNull():
                it.setIcon(QIcon(pm.scaledToHeight(30, Qt.TransformationMode.SmoothTransformation)))
            self.lst.addItem(it)
        self.lst.setCurrentRow(0)
        r = self.edit.cursorRect()
        g = self.edit.viewport().mapToGlobal(QPoint(r.left(), r.bottom() + 4))
        self.lst.setIconSize(self.lst.iconSize().expandedTo(self.lst.iconSize()))
        self.lst.resize(max(240, self.lst.sizeHintForColumn(0) + 30), min(8, len(items)) * 38 + 8)
        self.lst.move(g)
        self.lst.show()

    def accept(self, it=None):
        it = it or self.lst.currentItem()
        t = self.token()
        if it is None or t is None:
            return
        c = self.edit.textCursor()
        c.setPosition(t[1])
        c.setPosition(self.edit.textCursor().position(), c.MoveMode.KeepAnchor)
        c.insertText("@" + it.data(Qt.ItemDataRole.UserRole) + " ")
        self.edit.setTextCursor(c)
        self.lst.hide()

    def eventFilter(self, o, e):
        if o is self.edit and e.type() == QEvent.Type.KeyPress and self.lst.isVisible():
            k = e.key()
            if k in (Qt.Key.Key_Down, Qt.Key.Key_Up):
                row = self.lst.currentRow() + (1 if k == Qt.Key.Key_Down else -1)
                self.lst.setCurrentRow(max(0, min(self.lst.count() - 1, row)))
                return True
            if k in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Tab):
                self.accept()
                return True
            if k == Qt.Key.Key_Escape:
                self.lst.hide()
                return True
        if o is self.edit and e.type() == QEvent.Type.FocusOut:
            QTimer.singleShot(150, self.lst.hide)
        return False


def attach(node, edit):
    """Gives a prompt box the @ list and the blue names."""
    edit._at = _Pop(node, edit)
