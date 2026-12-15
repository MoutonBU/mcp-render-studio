"""The Enhancer settings window of the Video Upscaler card: the Visual Enhancer tool set (see ve_tools). Settings are kept on the card (g.ve)."""
import look as _palette
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QGroupBox, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSlider, QSpinBox, QVBoxLayout, QWidget)

import ve_tools as VT

STYLE = ("QDialog{background:#121110;} QLabel{color:#eceef0;} QCheckBox{color:#eceef0;} QGroupBox{color:#b39a55;border:1px solid #3a352b;border-radius:6px;margin-top:12px;padding:10px 8px 6px 8px;font-weight:700;}"
         "QGroupBox::title{subcontrol-origin:margin;left:10px;padding:0 4px;} QPushButton{background:#1c1a16;color:#eceef0;border:1px solid #3a352b;padding:6px 14px;}"
         "QPushButton#go{background:#b39a55;color:#121110;font-weight:700;} QComboBox,QSpinBox{background:#0c0b0a;color:#eceef0;border:1px solid #3a352b;padding:3px;}")


class _Row:
    """A slider with its name and value; scale > 1 gives decimals."""

    def __init__(self, parent_layout, label, lo, hi, val, scale=1, fmt="%d", tip="", unit=""):
        self.scale, self.fmt, self.unit = scale, fmt, unit
        self.w = QWidget()
        r = QHBoxLayout(self.w)
        r.setContentsMargins(0, 0, 0, 0)
        t = QLabel(label)
        t.setMinimumWidth(110)
        self.s = QSlider(Qt.Orientation.Horizontal)
        self.s.setRange(int(round(lo * scale)), int(round(hi * scale)))
        self.s.setValue(int(round(val * scale)))
        self.v = QLabel("")
        self.v.setMinimumWidth(52)
        self.v.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.s.valueChanged.connect(self._show)
        self._show()
        r.addWidget(t)
        r.addWidget(self.s, 1)
        r.addWidget(self.v)
        if tip:
            self.w.setToolTip(tip)
        parent_layout.addWidget(self.w)

    def _show(self):
        self.v.setText((self.fmt % (self.s.value() / float(self.scale))) + self.unit)

    def value(self):
        return self.s.value() / float(self.scale)


def _combo(layout, label, items, current, tip=""):
    r = QHBoxLayout()
    t = QLabel(label)
    t.setMinimumWidth(110)
    c = QComboBox()
    c.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    c.setMinimumContentsLength(8)
    for text, val in items:
        c.addItem(text, val)
    i = c.findData(current)
    c.setCurrentIndex(max(0, i))
    r.addWidget(t)
    r.addWidget(c, 1)
    if tip:
        c.setToolTip(tip)
    layout.addLayout(r)
    return c


def make_body(g, changed=lambda: None):
    """The controls (scrolling list of groups). Returns (widget, collect): collect() gives the settings dict. changed() is called whenever any control moves."""
    o = VT.merged(getattr(g, "ve", None))
    sc = QScrollArea()
    sc.setWidgetResizable(True)
    sc.setStyleSheet("QScrollArea{border:0;background:transparent;} QScrollArea>QWidget>QWidget{background:transparent;}")
    sc.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    body = QWidget()
    body.setMinimumWidth(0)
    v = QVBoxLayout(body)
    sc.setWidget(body)

    # -- our own enhancer
    gb = QGroupBox("MOT Enhancer (our own, no third-party app)")
    gl = QVBoxLayout(gb)
    own_ai = _Row(gl, "AI strength", 0, 100, o["own_ai"], unit=" %", tip="Used when the card's list says MOT Enhancer. How much of the picture comes from the AI upscale (ESRGAN model) and how much from a plain enlarge: 100 = all AI, 0 = plain.")
    own_fi = _combo(gl, "Frame model", VT.OWN_FI, o["own_fi"], "Frame generation of the MOT Enhancer: RIFE is sharp and quick, FILM copes better with large movements.")
    own_rtx = QCheckBox("Upscale with Visual Enhancer (RTX / DLSS) instead")
    own_rtx.setToolTip("MOT Enhancer then uses the engine chosen under 'Visual Enhancer: upscaler' for the enlarge. Neural rendering below also runs first when it is ticked. Needs Visual Enhancer.")
    own_rtx.setChecked(bool(o.get("own_rtx")))
    gl.addWidget(own_rtx)
    v.addWidget(gb)

    # -- upscaler
    gb = QGroupBox("Visual Enhancer: upscaler")
    gl = QVBoxLayout(gb)
    eng = _combo(gl, "Engine", VT.ENGINES, o["engine"], "RTX Super Resolution and DLSS give an exact size on your RTX card. The AI models (VisionNext, RazorNext, ResolveNext, PeakMagnetar, OptiPulsar) enlarge 2x or 4x and add detail. Used when the card's list says RTX Super Resolution.")
    dm = _combo(gl, "DLSS mode", VT.DLSS_MODES, o["dlss_mode"], "Only for DLSS Super Resolution.")
    imag = _Row(gl, "Detail generation", 0, 8, o["imagination"], tip="ResolveNext only: how much new detail it invents (0 = none, 8 = most).")
    qual = _combo(gl, "Encode quality", VT.QUALITY, o["quality"], "How well Visual Enhancer saves its in-between files.")
    v.addWidget(gb)

    # -- neural rendering
    gb = QGroupBox("Visual Enhancer: neural rendering")
    gl = QVBoxLayout(gb)
    nr_on = QCheckBox("Apply before upscaling")
    nr_on.setChecked(o["nr_on"])
    gl.addWidget(nr_on)
    nr_style = _combo(gl, "Style", VT.NR_STYLES, o["nr_style"])
    nr_str = _Row(gl, "Strength", 0, 2, o["nr_strength"], scale=100, fmt="%.2f", tip="How strongly the neural rendering changes the picture (0 = nothing, 2 = most).")
    nr_pre = _combo(gl, "Model preset", [("A", "a"), ("B", "b")], o["nr_preset"])
    v.addWidget(gb)

    # -- sharpen
    gb = QGroupBox("Sharpen")
    gl = QVBoxLayout(gb)
    sh = _combo(gl, "Method", VT.SHARP, o["sharp"], "AMD CAS sharpens only where there is detail and avoids halos. Unsharp mask is the classic filter.")
    sh_a = _Row(gl, "Amount", 0, 100, o["sharp_amount"], unit=" %")
    v.addWidget(gb)

    # -- grain
    gb = QGroupBox("Film grain")
    gl = QVBoxLayout(gb)
    gr_on = QCheckBox("Add film grain")
    gr_on.setChecked(o["grain_on"])
    gl.addWidget(gr_on)
    gr_amt = _Row(gl, "Grain amount", 0, 100, o["grain_amount"], unit=" %")
    gr_size = _Row(gl, "Grain size", 0.5, 4.0, o["grain_size"], scale=20, fmt="%.2f", unit=" px")
    gr_col = _Row(gl, "Colour grain", 0, 100, o["grain_color"], unit=" %", tip="0 = black-and-white grain, 100 = coloured grain.")
    gr_seed = _Row(gl, "Grain seed", 0, 65535, o["grain_seed"], tip="Same seed = the same grain pattern.")
    gr_anim = QCheckBox("Animated grain")
    gr_anim.setChecked(o["grain_animated"])
    gl.addWidget(gr_anim)
    v.addWidget(gb)

    # -- frame generation
    gb = QGroupBox("Frame generation")
    gl = QVBoxLayout(gb)
    fi_on = QCheckBox("Add in-between frames (smoother motion)")
    fi_on.setChecked(o["fi_on"])
    gl.addWidget(fi_on)
    fi_mode = _combo(gl, "Set by", [("Multiplier (2x ... 8x)", "multiplier"), ("Target frame rate", "fps")], o["fi_mode"])
    fi_mult = _Row(gl, "Multiplier", 2, 8, o["fi_mult"], fmt="%dx")
    fi_fps = _Row(gl, "Target frame rate", 24, 240, o["fi_fps"], unit=" fps")
    fi_int = _combo(gl, "Provider", VT.INTERP, o["fi_interp"], "DLSS needs an RTX 40 or 50 card. FSR 3 and Glide work on other cards too.")
    v.addWidget(gb)
    v.addStretch(1)

    def collect():
        return dict(engine=eng.currentData(), dlss_mode=dm.currentData(), imagination=int(imag.value()), quality=qual.currentData(),
                    nr_on=nr_on.isChecked(), nr_style=nr_style.currentData(), nr_strength=nr_str.value(), nr_preset=nr_pre.currentData(),
                    sharp=sh.currentData(), sharp_amount=sh_a.value(),
                    grain_on=gr_on.isChecked(), grain_amount=gr_amt.value(), grain_size=gr_size.value(), grain_color=gr_col.value(), grain_animated=gr_anim.isChecked(), grain_seed=int(gr_seed.value()),
                    fi_on=fi_on.isChecked(), fi_mode=fi_mode.currentData(), fi_mult=int(fi_mult.value()), fi_fps=int(fi_fps.value()), fi_interp=fi_int.currentData(),
                    own_ai=int(own_ai.value()), own_fi=own_fi.currentData(), own_rtx=own_rtx.isChecked())

    def moved(*_a):
        g.ve = collect()
        changed()
    for w in body.findChildren(QSlider):
        w.valueChanged.connect(moved)
    for w in body.findChildren(QComboBox):
        w.currentIndexChanged.connect(moved)
    for w in body.findChildren(QCheckBox):
        w.toggled.connect(moved)
    return sc, collect


def show(g):
    """The same controls in a window (kept for the Director's cut and as a fallback)."""
    d = QDialog(g.canvas.window())
    d.setWindowTitle("Enhancer settings")
    d.setStyleSheet(STYLE)
    d.resize(560, 760)
    outer = QVBoxLayout(d)
    outer.addWidget(QLabel(_palette.theme_qss("<b style='color:#b39a55;font-size:15px;'>Enhancer settings</b>")))
    sc, collect = make_body(g)
    outer.addWidget(sc, 1)
    row = QHBoxLayout()
    row.addStretch(1)
    ok = QPushButton("Save")
    ok.setObjectName("go")
    ok.clicked.connect(lambda: (setattr(g, "ve", collect()), g.canvas.touch(), d.accept()))
    row.addWidget(ok)
    outer.addLayout(row)
    d.exec()
