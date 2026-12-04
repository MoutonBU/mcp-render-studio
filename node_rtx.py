"""The Neural Enhancer card: NVIDIA DLSS 5 neural rendering, ray reconstruction and RTX upscaling through Visual Enhancer, for a picture or a clip.
One card for both: connect a picture and it gives a picture, connect a video and it gives a video. Visual Enhancer is fetched once, by the program itself,
from its author's Releases page (it is not bundled: its license asks for written permission to redistribute it)."""
import os
import shutil
import tempfile

from PySide6.QtWidgets import QDialog, QMessageBox, QPushButton

import video_enhance as VE
from node_canvas import COSTERS, EXTRA_ENTRIES, RUNNERS, GenNode, NodeCanvas
from node_media import combo, local_call, make_poster, new_video_path, pics_in, video_paint, video_show, videos_in

VIDEO_EXT = (".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v")


class EnhanceNode(GenNode):
    """Neural Enhancer: after a generated or uploaded picture or clip."""
    kind = "rtx"
    in_types = ("image", "video")
    single_input = True
    PANEL_H = 104

    @property
    def out_type(self):
        return "video" if self.wires_in("video") else "image"

    @property
    def is_video(self):
        return self.out_type == "video"

    def build_panel(self):
        t = self.canvas.touch
        self.prompt.hide()
        self.model.hide()
        self.mode = combo([], t)
        self.mode.setToolTip("Neural rendering and ray reconstruction improve light and material realism. Upscale makes it bigger.\n"
                             "Needs an NVIDIA RTX card. The first run downloads Visual Enhancer (about 0.8 GB, once).")
        self.scale = combo(VE.SCALES, t)
        self.scale.setToolTip("How many times bigger (for the upscale modes)")
        self.fpsb = combo(VE.FPS, t)
        self.fpsb.setToolTip("Frames per second for Smooth motion (needs an RTX 40 or 50 card)")
        self.mode.currentIndexChanged.connect(lambda _=0: self.sync_opts())
        self.ve_opts = VE.merged_opts(None)
        self.ctl_btn = QPushButton("Controls...")
        self.ctl_btn.setToolTip("Style, intensity, passes, colour strength, tone, DLSS and RTX super resolution, scaling, coloring, sharpening and grain, with sliders.")
        self.ctl_btn.clicked.connect(lambda: self.open_controls())
        self.row.insertWidget(0, self.mode, 1)
        self.row.insertWidget(1, self.scale)
        self.row.insertWidget(2, self.fpsb)
        self.row.insertWidget(3, self.ctl_btn)
        self._flavour = None
        self.set_flavour("image")

    def set_flavour(self, kind, keep_code=None):
        """The mode list follows what is connected: pictures and clips each get the modes that make sense for them."""
        if kind == self._flavour:
            return
        code = keep_code if keep_code is not None else (self.mode.currentData() if self.mode.count() else 0)
        self._flavour = kind
        self.mode.blockSignals(True)
        self.mode.clear()
        for lab, c in (VE.PIC_MODES if kind == "image" else VE.VID_MODES):
            self.mode.addItem(lab, c)
        i = self.mode.findData(code)
        self.mode.setCurrentIndex(i if i >= 0 else 0)
        self.mode.blockSignals(False)
        self.sync_opts()

    def sync_opts(self):
        c = self.mode.currentData()
        self.scale.setVisible(c in (2, 3))
        self.fpsb.setVisible(c == 4)
        self.ctl_btn.setVisible(c in (0, 5, 6, 7))
        try:
            self.fit_rows()
        except Exception:
            pass

    def open_controls(self):
        d = EnhanceControls(self.ve_opts, self._flavour or "image", self.mode.currentData(), self.canvas.window())
        d.show()
        self._ctl = d
        d.finished.connect(lambda r, d=d: self._controls_done(d, r))
        return d

    def _controls_done(self, d, r):
        if r != QDialog.DialogCode.Accepted:
            return
        self.ve_opts = d.result_opts()
        if sum(1 for v in self.ve_opts["on"].values() if v) > 1 or any(self.ve_opts["on"][k] for k in ("scaling", "coloring", "sharpen", "grain")):
            i = self.mode.findData(5)                       # several sections switched on: the custom pipeline is the mode that runs them all
            if i >= 0:
                self.mode.setCurrentIndex(i)
        self.canvas.touch()

    def inputs_changed(self):
        kind = "video" if self.wires_in("video") else "image"
        self.set_flavour(kind)
        for w in [w for w in self.wires if w.src is self and self.out_type not in w.dst.in_types]:
            self.canvas._drop_wire(w)                                      # a card after this one that cannot take the new kind of result is let go
        self.update()

    def shown_video(self):
        return bool(self.path) and self.path.lower().endswith(VIDEO_EXT)

    def show_value(self, v):
        if str(v).lower().endswith(VIDEO_EXT):
            video_show(self, v)
        else:
            GenNode.show_value(self, v)

    def paint_body(self, p, ir, c):
        if self.shown_video():
            video_paint(self, p, ir, c)
        else:
            GenNode.paint_body(self, p, ir, c)

    fill_models = lambda self, names, keep="": None             # noqa: E731

    def empty_text(self):
        return "Connect a picture or a video,\nchoose what to do, then press Enhance"

    def run_label(self):
        return "Enhance"

    def extra_json(self):
        return dict(mode=self.mode.currentData(), flavour=self._flavour, scale=self.scale.currentIndex(), fps=self.fpsb.currentIndex(), ve=self.ve_opts)

    def load_extra(self, d):
        if d.get("flavour") in ("image", "video"):
            self._flavour = None
            self.set_flavour(d["flavour"], keep_code=int(d.get("mode", 0)))
        self.scale.setCurrentIndex(int(d.get("scale", 0)))
        self.fpsb.setCurrentIndex(int(d.get("fps", 0)))
        self.ve_opts = VE.merged_opts(d.get("ve"))
        self.sync_opts()


# ---------------------------------------------------------------- the Controls window (sections, toggles, sliders)
from PySide6.QtCore import Qt as _Qt
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSlider, QVBoxLayout, QWidget)

_STYLE_T = """
QDialog{background:@BG@;color:@TX@;} QLabel{color:@TX@;} QFrame#sec{background:@CARD@;border:1px solid @EDGE@;border-radius:10px;}
QCheckBox{color:@TX2@;font-size:14px;font-weight:600;spacing:8px;} QCheckBox::indicator{width:34px;height:18px;border-radius:9px;background:@OFF@;}
QCheckBox::indicator:checked{background:#2c8fd6;} QSlider::groove:horizontal{height:3px;background:@OFF@;border-radius:1px;}
QSlider::sub-page:horizontal{background:#2c8fd6;border-radius:1px;} QSlider::handle:horizontal{width:14px;height:14px;margin:-6px 0;border-radius:7px;background:#ffffff;border:3px solid #2c8fd6;}
QPushButton{background:@BTN@;border:1px solid @EDGE@;border-radius:6px;padding:6px 12px;color:@TX@;} QPushButton:hover{background:@EDGE@;}
QPushButton:checked{background:#2c8fd6;border-color:#2c8fd6;color:white;} QComboBox{background:@BTN@;border:1px solid @EDGE@;border-radius:6px;padding:4px 8px;color:@TX@;}
"""


def _style():
    """The Controls window follows the dark / light look of the program."""
    import look
    c = dict(BG="#f4f5f7", TX="#1d1f23", TX2="#101215", CARD="#ffffff", EDGE="#c9ccd2", OFF="#b9bdc5", BTN="#eceef1") if look.light() else \
        dict(BG="#1b1c1f", TX="#d7dae0", TX2="#f0f1f4", CARD="#222428", EDGE="#3d4047", OFF="#3a3d44", BTN="#2a2c31")
    s = _STYLE_T
    for k, v in c.items():
        s = s.replace("@%s@" % k, v)
    return s


class _Row(QWidget):
    """One labelled slider. Double-click the label to put it back to its default."""

    def __init__(self, text, key, o, dec=2, tip=""):
        super().__init__()
        self.key, self.dec = key, dec
        lo, hi = VE.OPT_RANGES[key]
        self.k = 10 ** dec
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 2, 0, 2)
        v.setSpacing(0)
        top = QHBoxLayout()
        self.lab = QLabel(text)
        self.val = QLabel()
        self.val.setStyleSheet("font-family:Consolas,monospace;font-size:12px;")
        self.val.setMinimumWidth(54)
        self.val.setAlignment(_Qt.AlignmentFlag.AlignRight | _Qt.AlignmentFlag.AlignVCenter)
        top.addWidget(self.lab, 1)
        top.addWidget(self.val)
        v.addLayout(top)
        self.sl = QSlider(_Qt.Orientation.Horizontal)
        self.sl.setRange(int(round(lo * self.k)), int(round(hi * self.k)))
        self.sl.setValue(int(round(o[key] * self.k)))
        self.sl.valueChanged.connect(self._shown)
        v.addWidget(self.sl)
        if tip:
            self.setToolTip(tip)
        self.lab.mouseDoubleClickEvent = lambda e: self.sl.setValue(int(round(VE.DEFAULT_OPTS[key] * self.k)))
        self._shown()

    def _shown(self):
        v = self.sl.value() / self.k
        self.val.setText(("%d" % v) if self.dec == 0 else ("%.*f" % (self.dec, v)))
        self.val.setStyleSheet("font-family:Consolas,monospace;font-size:12px;color:%s;" % ("#2c8fd6" if abs(v - VE.DEFAULT_OPTS[self.key]) > 1e-9 else ("#1d1f23" if __import__("look").light() else "#d7dae0")))

    def value(self):
        v = self.sl.value() / self.k
        return int(round(v)) if self.dec == 0 else v


class EnhanceControls(QDialog):
    """Neural Enhancer controls: the same sections as Visual Enhancer, each with its switch and sliders."""

    def __init__(self, opts, kind="image", mode=5, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Neural Enhancer controls")
        self.setStyleSheet(_style())
        self.resize(520, 760)
        o = VE.merged_opts(opts)
        self.o0, self.kind = o, kind
        self.rows, self.on, self.body = {}, {}, {}
        outer = QVBoxLayout(self)
        hint = QLabel("Switch on the sections you want. The mode 'Custom pipeline' runs every switched-on section in order; the other modes use only their own section's sliders. Double-click a slider's name to reset it.")
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#6c7078;font-size:11px;")
        outer.addWidget(hint)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.Shape.NoFrame)
        host = QWidget()
        col = QVBoxLayout(host)
        col.setSpacing(8)
        sa.setWidget(host)
        outer.addWidget(sa, 1)

        def section(key, title):
            f = QFrame()
            f.setObjectName("sec")
            v = QVBoxLayout(f)
            head = QHBoxLayout()
            cb = QCheckBox(title)
            cb.setChecked(o["on"][key])
            head.addWidget(cb, 1)
            tog = QPushButton("\u2304")
            tog.setFixedWidth(34)
            tog.setCheckable(True)
            head.addWidget(tog)
            v.addLayout(head)
            body = QWidget()
            bl = QVBoxLayout(body)
            bl.setContentsMargins(4, 0, 4, 4)
            body.setVisible(False)
            tog.toggled.connect(body.setVisible)
            v.addWidget(body)
            col.addWidget(f)
            self.on[key], self.body[key] = cb, tog
            return bl

        def rows(bl, items):
            for text, key, dec, tip in items:
                r = _Row(text, key, o, dec, tip)
                self.rows[key] = r
                bl.addWidget(r)

        def combo(bl, text, key, values, current):
            h = QHBoxLayout()
            h.addWidget(QLabel(text), 1)
            cb = QComboBox()
            for lab, val in values:
                cb.addItem(lab, val)
            cb.setCurrentIndex(max(0, cb.findData(current)))
            h.addWidget(cb)
            bl.addLayout(h)
            self.rows[key] = cb
            return cb

        bl = section("scaling", "Scaling")
        combo(bl, "Filter", "scale_filter", [(x, x) for x in VE.SCALE_FILTERS], o["scale_filter"])
        rows(bl, [("Scale factor", "scale_factor", 2, "How many times bigger (0.25 to 16). Plain resampling, no AI.")])

        bl = section("nr", "DLSS Neural Rendering")
        bl.addWidget(QLabel("NR Style"))
        sh = QHBoxLayout()
        self.style_btns = []
        for lab, val in VE.NR_STYLES:
            b = QPushButton(lab)
            b.setCheckable(True)
            b.setChecked(val == o["nr_style"])
            b.clicked.connect(lambda _=False, v=val: self._pick_style(v))
            sh.addWidget(b)
            self.style_btns.append((b, val))
        bl.addLayout(sh)
        rows(bl, [("NR Intensity", "nr_strength", 2, "0 keeps the original, 1 is full strength, up to 2 pushes further."),
                  ("NR Passes", "nr_passes", 0, "Run the neural pass more than once."),
                  ("Local Tone Strength", "local_tone", 2, ""), ("Local Structure Strength", "local_structure", 2, ""),
                  ("Skin Structure Strength", "skin_structure", 2, "")])
        self.auto_mask = QCheckBox("Automatic Mask")
        self.auto_mask.setChecked(bool(o["auto_mask"]))
        bl.addWidget(self.auto_mask)
        rows(bl, [("NR Color Strength", "nr_color", 2, "Sent in the mask group; it only has an effect if your Visual Enhancer version has this setting (the installed 27.6 does not list it)."),
                  ("Tone Preservation", "tone_keep", 2, "Sent in the mask group; it only has an effect if your Visual Enhancer version has this setting (the installed 27.6 does not list it)."),
                  ("Face / Skin Protection", "face_protect", 2, "Sent in the mask group; it only has an effect if your Visual Enhancer version has this setting (the installed 27.6 does not list it)."),
                  ("Grain Preservation", "grain_keep", 2, "Sent in the mask group; it only has an effect if your Visual Enhancer version has this setting (the installed 27.6 does not list it)."),
                  ("Mask Feather", "mask_feather", 0, "Sent in the mask group; it only has an effect if your Visual Enhancer version has this setting (the installed 27.6 does not list it).")])

        bl = section("dlss_sr", "DLSS Super Resolution")
        combo(bl, "Mode (decides the size)", "dlss_mode", [(a, b) for a, b, c in VE.DLSS_MODES], o["dlss_mode"])
        combo(bl, "Model preset", "dlss_preset", [(x, x) for x in VE.DLSS_PRESETS], o["dlss_preset"])

        bl = section("rtx_sr", "RTX Super Resolution")
        rows(bl, [("Quality (1 low, 4 ultra)", "rtx_quality", 0, ""), ("Scale factor", "rtx_scale", 2, "1x to 4x")])

        bl = section("coloring", "Coloring")
        rows(bl, [("Exposure", "exposure", 2, ""), ("Contrast", "contrast", 0, ""), ("Highlights", "highlights", 0, ""), ("Shadows", "shadows", 0, ""), ("Whites", "whites", 0, ""),
                  ("Blacks", "blacks", 0, ""), ("Midtones", "midtones", 0, ""), ("Temperature", "temperature", 0, ""), ("Tint", "tint", 0, ""), ("Hue shift", "hue", 0, ""),
                  ("Vibrance", "vibrance", 0, ""), ("Saturation", "saturation", 0, "")])

        bl = section("sharpen", "Sharpening")
        combo(bl, "Method", "sharpen_method", [("AMD CAS", "AMD CAS"), ("NVIDIA NIS", "NVIDIA NIS")], o["sharpen_method"])
        rows(bl, [("Amount", "sharpen_amount", 0, "")])

        bl = section("grain", "Grain")
        rows(bl, [("Amount", "grain_amount", 0, ""), ("Size", "grain_size", 2, ""), ("Tonal response", "grain_response", 0, "")])
        col.addStretch(1)
        # the section for the chosen mode starts open
        self.body[{0: "nr", 6: "dlss_sr", 7: "rtx_sr"}.get(mode, "nr")].setChecked(True)
        btm = QHBoxLayout()
        reset = QPushButton("Reset all")
        reset.clicked.connect(self._reset)
        ok, no = QPushButton("OK"), QPushButton("Cancel")
        ok.clicked.connect(self.accept)
        no.clicked.connect(self.reject)
        btm.addWidget(reset)
        btm.addStretch(1)
        btm.addWidget(no)
        btm.addWidget(ok)
        outer.addLayout(btm)
        self.style = o["nr_style"]

    def _pick_style(self, v):
        self.style = v
        for b, val in self.style_btns:
            b.setChecked(val == v)

    def _reset(self):
        d = VE.DEFAULT_OPTS
        for k, r in self.rows.items():
            if isinstance(r, _Row):
                r.sl.setValue(int(round(d[k] * r.k)))
            else:
                r.setCurrentIndex(max(0, r.findData(d[k])))
        for k, cb in self.on.items():
            cb.setChecked(d["on"][k])
        self.auto_mask.setChecked(False)
        self._pick_style(d["nr_style"])

    def result_opts(self):
        o = VE.merged_opts(self.o0)
        for k, r in self.rows.items():
            o[k] = r.value() if isinstance(r, _Row) else r.currentData()
        o["on"] = {k: cb.isChecked() for k, cb in self.on.items()}
        o["auto_mask"] = self.auto_mask.isChecked()
        o["nr_style"] = self.style
        return VE.merged_opts(o)


def _need_engine(c):
    """True when Visual Enhancer is ready or the person agreed to fetch it (the fetch itself runs with the card's progress)."""
    if VE.ve_cli_path():
        return True
    return QMessageBox.question(c.window(), "Neural enhancer",
                                "The neural enhancer needs Visual Enhancer, a free tool by Merserk that runs NVIDIA DLSS on your RTX card. "
                                "The program fetches it once from the author's own page (github.com/%s), about 0.8 GB, and keeps it. Download it now?" % VE.REPO) == QMessageBox.StandardButton.Yes


def _have_engine(prog, stopped):
    if not VE.ve_cli_path():
        prog("Getting Visual Enhancer (once)...")
        VE.install_ve(lambda f, t: prog("%s  %d%%" % (t, int(f * 100))), None)


def _run_ve(kind, mode, src, scale, fps, opts, need_preset, prog, stopped, exts, label, tmp):
    """One Visual Enhancer job. The fine sliders travel in a preset file (its own format). If that file's version is refused the next version is tried;
    if the file is refused for any other reason the job is repeated with the main controls only (Custom pipeline has no such fallback and says why)."""
    import json
    if not need_preset:
        return VE.ve_run(VE.ve_command(kind, mode, src, "@out", scale, fps, opts, None), prog, stopped, exts, label, tmp)
    preset = os.path.join(tmp, "controls_preset.json")
    last = None
    for ver in (1, 2, 3):
        with open(preset, "w", encoding="utf-8") as f:
            json.dump(VE.build_preset(opts, kind, mode, ver), f, indent=1)
        try:
            return VE.ve_run(VE.ve_command(kind, mode, src, "@out", scale, fps, opts, preset), prog, stopped, exts, label, tmp)
        except RuntimeError as ex:
            last = ex
            if stopped() or "schema" not in str(ex).lower():
                break
    if mode == 5 or stopped():
        raise last
    prog("Some fine sliders were not accepted by this Visual Enhancer version; using the main controls only...")
    return VE.ve_run(VE.ve_command(kind, mode, src, "@out", scale, fps, opts, None), prog, stopped, exts, label, tmp)


def run_enhance(c, g):
    vs, pics = videos_in(c, g), pics_in(c, g)
    if not vs and not pics:
        g.status.setText("Connect a picture or a video first.")
        return False
    if not _need_engine(c):
        return False
    mode, scale, fps = g.mode.currentData(), g.scale.currentText(), g.fpsb.currentText()
    label = g.mode.currentText().split(" (")[0].split(",")[0]
    opts = VE.merged_opts(g.ve_opts)
    if mode == 5 and not any(opts["on"].values()):
        g.status.setText("Custom pipeline: switch on at least one section in Controls.")
        return False
    need_preset = mode == 5 or (mode == 0 and VE.nr_extras_changed(opts)) or (mode == 6 and opts["dlss_preset"] != "Default") or (mode == 7 and opts["rtx_quality"] != 4)
    if vs:
        src, out = vs[0].path, new_video_path(c, "enhanced")

        def work(prog):
            _have_engine(prog, lambda: c._stopped)
            tmp = tempfile.mkdtemp()
            res = _run_ve("video", mode, src, scale, fps, opts, need_preset, prog, lambda: c._stopped, VE.VID_EXT, label, tmp)
            shutil.copyfile(res, out)
            shutil.rmtree(tmp, ignore_errors=True)
            make_poster(out)
            return out
        return local_call(c, g, work, g.add_result, "Done. Double-click to play.")
    src = pics[0].path

    def work_img(prog):
        _have_engine(prog, lambda: c._stopped)
        tmp = tempfile.mkdtemp()
        res = _run_ve("image", mode, src, scale, "60 fps", opts, need_preset, prog, lambda: c._stopped, VE.PIC_EXT, label, tmp)
        out = c.win.save_results([open(res, "rb").read()], "Enhanced")
        shutil.rmtree(tmp, ignore_errors=True)
        return out[0]
    return local_call(c, g, work_img, g.add_result, "Done. Saved in Pictures > MOT Studio Render.")


NodeCanvas.TOOLS.update({"rtx": (EnhanceNode, "Neural Enhancer"), "rtximg": (EnhanceNode, "Neural Enhancer"), "rtxvid": (EnhanceNode, "Neural Enhancer")})   # the two older kinds still open
RUNNERS.update({"rtx": run_enhance})
COSTERS.update({"rtx": lambda c, g: "Free (this computer)"})
EXTRA_ENTRIES.append(("rtx", "Neural enhancer", "DLSS neural rendering and upscaling for a picture or a video (on this computer, RTX card)", ("image", "video")))
