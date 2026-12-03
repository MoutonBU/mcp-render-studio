"""Draw on a picture (pen, highlighter, arrow, box, note, in any colour) and keep the marked-up picture. Used by picture cards in the Workspace."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QButtonGroup, QColorDialog, QDialog, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout

from markup_canvas import MarkupCanvas

TOOLS = (("pen", "Pen", "Draw freehand lines"), ("highlight", "Highlighter", "A wide see-through marker to highlight an area"), ("arrow", "Arrow", "Drag to point at something"),
         ("box", "Box", "Drag a rectangle around something"), ("text", "Note", "Click on the picture to write a note"))
COLOURS = (("#ff3b30", "Red"), ("#ff9f0a", "Orange"), ("#ffd60a", "Yellow"), ("#34c759", "Green"), ("#0a84ff", "Blue"), ("#bf5af2", "Purple"), ("#ffffff", "White"), ("#000000", "Black"))
BTN = "QPushButton{padding:4px 10px;} QPushButton:checked{background:#b39a55;border:1px solid #b39a55;color:#1a1608;}"


class MarkupDialog(QDialog):
    def __init__(self, parent, path):
        super().__init__(parent)
        self.setWindowTitle("Draw on the picture")
        self.resize(1100, 760)
        self.result_image = None
        v = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.canvas = MarkupCanvas()
        self.canvas.tool = "pen"
        self.canvas.size = 16
        self.canvas.hint.hide()
        self.group = QButtonGroup(self)
        for key, txt, tip in TOOLS:
            b = QPushButton(txt)
            b.setCheckable(True)
            b.setToolTip(tip)
            b.setStyleSheet(BTN)
            b.setProperty("tool", key)
            b.setChecked(key == "pen")
            self.group.addButton(b)
            bar.addWidget(b)
        self.group.buttonClicked.connect(lambda b: setattr(self.canvas, "tool", b.property("tool")))
        bar.addSpacing(10)
        self.swatches = []
        for hx, name in COLOURS:
            b = QPushButton("")
            b.setFixedSize(24, 24)
            b.setCheckable(True)
            b.setToolTip(name)
            b.setStyleSheet("QPushButton{background:%s;border:2px solid #3a3a36;border-radius:12px;}QPushButton:checked{border:2px solid #ffffff;}" % hx)
            b.clicked.connect(lambda _=False, h=hx, bb=b: self._colour(h, bb))
            self.swatches.append(b)
            bar.addWidget(b)
        self.swatches[0].setChecked(True)
        more = QPushButton("More...")
        more.setToolTip("Pick any other colour")
        more.clicked.connect(self._more)
        bar.addWidget(more)
        bar.addSpacing(10)
        bar.addWidget(QLabel("Size"))
        self.size = QSlider(Qt.Orientation.Horizontal)
        self.size.setRange(2, 80)
        self.size.setValue(16)
        self.size.setFixedWidth(130)
        self.size.valueChanged.connect(lambda x: setattr(self.canvas, "size", x))
        bar.addWidget(self.size)
        bar.addStretch(1)
        for txt, fn in (("Undo", self.canvas.undo), ("Clear all", self.canvas.clear_markup)):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, f=fn: f())
            bar.addWidget(b)
        v.addLayout(bar)
        v.addWidget(self.canvas, 1)
        foot = QHBoxLayout()
        self.info = QLabel("Draw what should change and where. The marks are used as instructions: models are told to follow them, not to draw them. Ctrl + wheel zooms.")
        self.info.setWordWrap(True)
        self.info.setStyleSheet("color:#9aa0a8;font-size:11px;")
        foot.addWidget(self.info, 1)
        ok = QPushButton("Use this picture")
        ok.setObjectName("run")
        ok.clicked.connect(self._done)
        no = QPushButton("Cancel")
        no.clicked.connect(self.reject)
        foot.addWidget(no)
        foot.addWidget(ok)
        v.addLayout(foot)
        img = QImage(path)
        self.canvas.set_image(img)

    def _colour(self, hx, btn):
        for b in self.swatches:
            b.setChecked(b is btn)
        self.canvas.color = QColor(hx)

    def _more(self):
        c = QColorDialog.getColor(self.canvas.color, self, "Colour")
        if c.isValid():
            for b in self.swatches:
                b.setChecked(False)
            self.canvas.color = c

    def _done(self):
        self.result_image = self.canvas.export_markup() if self.canvas.markup_items else None
        self.notes = self.canvas.notes()
        self.accept()
