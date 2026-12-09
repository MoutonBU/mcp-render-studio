"""Draw on a picture: pens, highlighter, lines, arrows, boxes, circles, written notes, stamps ('person', 'car' ...), an eraser, in any colour, size, font and see-through level.
The marked-up picture goes to the model together with a list of what each note means and where it sits. Used by picture cards in the Workspace."""
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QKeySequence, QShortcut
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QColorDialog, QDialog, QFontComboBox, QHBoxLayout, QLabel, QMenu, QPushButton, QSlider, QSpinBox, QToolButton, QVBoxLayout)

from markup_canvas import STAMPS, MarkupCanvas

TOOLS = (("move", "Move", "Click a mark to select it and drag it. Delete removes it. Font, size and colour changes apply to the selected note."),
         ("pen", "Pen", "Draw freehand lines"), ("highlight", "Highlighter", "A wide see-through marker to highlight an area"),
         ("line", "Line", "Drag a straight line"), ("arrow", "Arrow", "Drag to point at something"),
         ("box", "Box", "Drag a rectangle around something"), ("ellipse", "Circle", "Drag a circle or oval around something"),
         ("text", "Text", "Click on the picture to write a note"), ("eraser", "Eraser", "Rub out marks (the ring shows how big it is)"))
COLOURS = (("#ff3b30", "Red"), ("#ff9f0a", "Orange"), ("#ffd60a", "Yellow"), ("#34c759", "Green"), ("#30d5c8", "Teal"), ("#0a84ff", "Blue"), ("#bf5af2", "Purple"),
           ("#ff2d92", "Pink"), ("#ffffff", "White"), ("#000000", "Black"))
BTN = "QPushButton,QToolButton{padding:4px 10px;} QPushButton:checked,QToolButton:checked{background:#b39a55;border:1px solid #b39a55;color:#1a1608;}"
_KEEP = {"tool": "pen", "color": "#ff3b30", "radius": 8, "opacity": 100, "text_px": 26, "font": "", "bold": True, "italic": False, "pill": False, "fill": False, "stamp": "Person"}


class MarkupDialog(QDialog):
    def __init__(self, parent, path, gen_models=None):
        super().__init__(parent)
        self.gen_model = ""
        self.setWindowTitle("Mark up the picture")
        self.resize(1200, 820)
        self.result_image = None
        self.notes, self.legend = [], []
        v = QVBoxLayout(self)
        self.canvas = MarkupCanvas()
        self.canvas.hint.hide()
        k = _KEEP
        # ---- row 1: tools
        bar = QHBoxLayout()
        self.group = QButtonGroup(self)
        self.tool_btns = {}
        for key, txt, tip in TOOLS:
            b = QPushButton(txt)
            b.setCheckable(True)
            b.setToolTip(tip)
            b.setStyleSheet(BTN)
            b.setProperty("tool", key)
            self.group.addButton(b)
            self.tool_btns[key] = b
            bar.addWidget(b)
        self.stamp_btn = QToolButton()
        self.stamp_btn.setCheckable(True)
        self.stamp_btn.setText("Stamp: " + k["stamp"])
        self.stamp_btn.setToolTip("Place a pointer with a label such as Person or Car. The label is told to the model with its position, so you can say 'a person here, a car there'.")
        self.stamp_btn.setStyleSheet(BTN)
        self.stamp_btn.setProperty("tool", "stamp")
        self.stamp_btn.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        m = QMenu(self.stamp_btn)
        for s in STAMPS + ("Custom...",):
            m.addAction(s, lambda s=s: self._stamp(s))
        self.stamp_btn.setMenu(m)
        self.group.addButton(self.stamp_btn)
        self.tool_btns["stamp"] = self.stamp_btn
        bar.addWidget(self.stamp_btn)
        self.group.buttonClicked.connect(lambda b: self._tool(b.property("tool")))
        bar.addStretch(1)
        for txt, fn in (("Undo", self.canvas.undo), ("Clear all", self.canvas.clear_markup)):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, f=fn: f())
            bar.addWidget(b)
        v.addLayout(bar)
        # ---- row 2: colour, brush, see-through
        row = QHBoxLayout()
        self.swatches = []
        for hx, name in COLOURS:
            b = QPushButton("")
            b.setFixedSize(24, 24)
            b.setCheckable(True)
            b.setToolTip(name)
            b.setStyleSheet("QPushButton{background:%s;border:2px solid #3a3a36;border-radius:12px;padding:0;}QPushButton:checked{border:3px solid #ffffff;}" % hx)
            b.clicked.connect(lambda _=False, h=hx, bb=b: self._colour(h, bb))
            self.swatches.append(b)
            row.addWidget(b)
        more = QPushButton("More colours...")
        more.clicked.connect(self._more)
        row.addWidget(more)
        row.addSpacing(14)
        self.rad_lab = QLabel("")
        self.rad_lab.setMinimumWidth(92)
        self.size = QSlider(Qt.Orientation.Horizontal)
        self.size.setRange(1, 80)
        self.size.setFixedWidth(150)
        self.size.setToolTip("Radius of the brush, pen and eraser. The ring on the picture shows it.")
        self.size.valueChanged.connect(self._radius)
        row.addWidget(self.rad_lab)
        row.addWidget(self.size)
        row.addSpacing(10)
        self.op_lab = QLabel("")
        self.op_lab.setMinimumWidth(88)
        self.op = QSlider(Qt.Orientation.Horizontal)
        self.op.setRange(10, 100)
        self.op.setFixedWidth(110)
        self.op.setToolTip("How solid the marks are (lower = see-through)")
        self.op.valueChanged.connect(self._opacity)
        row.addWidget(self.op_lab)
        row.addWidget(self.op)
        self.fill = QCheckBox("Fill shapes")
        self.fill.setToolTip("Boxes and circles are filled with a see-through colour")
        self.fill.toggled.connect(lambda x: self._text_opt("fill", x))
        row.addWidget(self.fill)
        row.addStretch(1)
        v.addLayout(row)
        # ---- row 3: text
        trow = QHBoxLayout()
        trow.addWidget(QLabel("Text"))
        self.font = QFontComboBox()
        self.font.setToolTip("Font of notes and stamps")
        self.font.setMaximumWidth(210)
        self.font.currentFontChanged.connect(lambda f: self._text_opt("font_family", f.family()))
        trow.addWidget(self.font)
        self.tsize = QSpinBox()
        self.tsize.setRange(10, 120)
        self.tsize.setSuffix(" px")
        self.tsize.setToolTip("Size of the text on screen")
        self.tsize.valueChanged.connect(lambda x: self._text_opt("text_px", x))
        trow.addWidget(self.tsize)
        self.bold = QPushButton("B")
        self.italic = QPushButton("I")
        for b, attr, tip, st in ((self.bold, "bold", "Bold", "font-weight:700;"), (self.italic, "italic", "Italic", "font-style:italic;")):
            b.setCheckable(True)
            b.setFixedWidth(34)
            b.setToolTip(tip)
            b.setStyleSheet(BTN + "QPushButton{%s}" % st)
            b.toggled.connect(lambda x, a=attr: self._text_opt(a, x))
            trow.addWidget(b)
        self.pill = QCheckBox("Text on a label")
        self.pill.setToolTip("Write notes on a coloured label instead of an outlined text")
        self.pill.toggled.connect(lambda x: self._text_opt("pill", x))
        trow.addWidget(self.pill)
        trow.addStretch(1)
        v.addLayout(trow)
        v.addWidget(self.canvas, 1)
        foot = QHBoxLayout()
        self.info = QLabel("Mark what should be added or changed and where: a stamp for 'a person here', a circle and a note for 'a car'. The model is told what each note says and where it is, "
                           "and not to draw the marks themselves. Ctrl + wheel zooms.")
        self.info.setWordWrap(True)
        self.info.setStyleSheet("color:#9aa0a8;font-size:11px;")
        foot.addWidget(self.info, 1)
        ok = QPushButton("Use this picture")
        ok.setObjectName("run")
        ok.clicked.connect(self._done)
        no = QPushButton("Cancel")
        no.clicked.connect(self.reject)
        foot.addWidget(no)
        if gen_models:
            from PySide6.QtWidgets import QComboBox
            self.gen_combo = QComboBox()
            self.gen_combo.addItems(gen_models)
            self.gen_combo.setMinimumWidth(220)
            self.gen_combo.setToolTip("The AI model that makes the new picture from this one")
            foot.addWidget(self.gen_combo)
            gb = QPushButton("Generate")
            gb.setObjectName("run")
            gb.setToolTip("Use this picture and send it straight to an Image Generator with this model, and generate")
            gb.clicked.connect(self._generate)
            foot.addWidget(gb)
        foot.addWidget(ok)
        v.addLayout(foot)
        QShortcut(QKeySequence("Ctrl+Z"), self, activated=self.canvas.undo)
        self.canvas.set_image(QImage(path))
        # remembered from last time
        self.canvas.opacity = k["opacity"] / 100.0
        self.canvas.fill, self.canvas.text_px, self.canvas.font_family = k["fill"], k["text_px"], k["font"]
        self.canvas.bold, self.canvas.italic, self.canvas.pill, self.canvas.stamp = k["bold"], k["italic"], k["pill"], k["stamp"]
        for b in (self.fill, self.tsize, self.bold, self.italic, self.pill):
            b.blockSignals(True)
        self.fill.setChecked(k["fill"])
        self.tsize.setValue(k["text_px"])
        self.bold.setChecked(k["bold"])
        self.italic.setChecked(k["italic"])
        self.pill.setChecked(k["pill"])
        for b in (self.fill, self.tsize, self.bold, self.italic, self.pill):
            b.blockSignals(False)
        if k["font"]:
            from PySide6.QtGui import QFont
            self.font.blockSignals(True)
            self.font.setCurrentFont(QFont(k["font"]))
            self.font.blockSignals(False)
        self.op.setValue(k["opacity"])
        self.size.setValue(k["radius"])
        hit = next((b for b, (hx, _n) in zip(self.swatches, COLOURS) if hx == k["color"]), None)
        if hit:
            self._colour(k["color"], hit)
        else:
            self.canvas.color = QColor(k["color"])
        self.tool_btns[k["tool"]].setChecked(True)
        self._tool(k["tool"])

    # ---- handlers
    def _tool(self, t):
        _KEEP["tool"] = t
        self.canvas.set_tool(t)

    def _stamp(self, s):
        self.canvas.stamp = _KEEP["stamp"] = s
        self.stamp_btn.setText("Stamp: " + s)
        self.stamp_btn.setChecked(True)
        self._tool("stamp")

    def _radius(self, r):
        self.canvas.size = r * 2
        _KEEP["radius"] = r
        self.rad_lab.setText("Radius: %d px" % r)
        self.canvas.viewport().update()

    def _opacity(self, x):
        self.canvas.opacity = x / 100.0
        _KEEP["opacity"] = x
        self.op_lab.setText("Solid: %d%%" % x)

    def _text_opt(self, attr, val):
        setattr(self.canvas, attr, val)
        _KEEP[{"font_family": "font"}.get(attr, attr)] = val
        self.canvas.restyle_selected()

    def _colour(self, hx, btn):
        for b in self.swatches:
            b.setChecked(b is btn)
        self.canvas.color = QColor(hx)
        _KEEP["color"] = hx
        self.canvas.restyle_selected()

    def _more(self):
        c = QColorDialog.getColor(self.canvas.color, self, "Colour")
        if c.isValid():
            for b in self.swatches:
                b.setChecked(False)
            self.canvas.color = c
            _KEEP["color"] = c.name()
            self.canvas.restyle_selected()

    def _generate(self):
        self.gen_model = self.gen_combo.currentText()
        self._done()

    def _done(self):
        self.result_image = self.canvas.export_markup() if self.canvas.markup_items else None
        self.notes = self.canvas.notes()
        self.legend = self.canvas.legend()
        self.accept()
