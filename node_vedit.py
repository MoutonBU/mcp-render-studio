"""Video Editor card: change a clip with Beeble SwitchX (through the Comfy cloud). Keep the subject, change the setting: sunny to rainy, day to night, new background.
Auto keeps the main subject by itself; or paint the part to keep (or the part to change) on the first frame."""
import base64
import os
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSlider, QVBoxLayout, QWidget

import cloud_client
from markup_canvas import MarkupCanvas
from node_canvas import COSTERS, EXTRA_ENTRIES, RUNNERS, GenNode, NodeCanvas, _png
from node_media import SoundMixin, VideoNode, combo, make_poster, new_video_path, local_call, pics_in, row2, run_ffmpeg, save_clip, video_paint, video_show, videos_in

ENGINES = ("MiniMax H3 (this computer, free)", "Beeble SwitchX (cloud, credits)")
SEASONS = (
    ("Season presets: pick one to fill the prompt", ""),
    ("Late autumn", "Late autumn: the lawn is dry and golden-brown, the plants have orange and rust leaves, the climbers are red and orange, the trees are yellow and bare."),
    ("Winter, heavy snow", "Heavy snowfall: everything is covered in thick white snow, the lawn, the garden, all the roofs, the pergola, the tops of the walls, the plants and the trees. Grey overcast sky, flat cold light."),
    ("Winter, dry and cold", "Cold dry winter: the lawn is pale straw-coloured with a light frost, the plants are brown, the trees are bare. Clear cold sky, low pale sun."),
    ("Rain", "Heavy rain: dark grey rain clouds, wet shiny ground and walls with puddles, the plants dark green and dripping, soft grey light, rain falling."),
    ("Misty morning", "Misty early morning: thick white mist over the lawn and the hills, soft pale light, dew on the plants, the distance fading into fog."),
    ("Spring", "Early spring: the lawn is fresh bright green, the plants have new growth and small flowers, the trees have light-green leaves and blossom. Soft blue sky, gentle morning light."),
    ("Summer", "High summer: the lawn is lush deep green, the plants are full and flowering, the trees are dark green. Clear blue sky, bright warm sunlight."),
    ("Golden hour", "Golden hour: warm low evening sun, long soft shadows, golden light on the walls and the lawn, orange and pink sky."),
    ("Night", "Night: deep blue sky with stars, moonlight, the windows and wall lights glowing warm, the lawn and plants dark blue-green."),
)
MODES = ("No mask: keep the subject exactly, change the environment", "Whole frame: redraw everything (relight, restyle)", "Keep what I paint, change the rest", "Change only what I paint", "Restyle: change the environment, keep the layout (snow, rain, night)")
MODE_KEY = ("auto", "fill", "select", "select", "auto")
MAX_FRAMES = 240                          # the SwitchX limit
MAX_BYTES = 36 * 1024 * 1024              # a 50 MB limit on the encoded request


class MaskDialog(QDialog):
    """Paint on the first frame of the clip."""

    def __init__(self, parent, frame_path, keep=True):
        super().__init__(parent)
        self.setWindowTitle("Paint the mask on the first frame")
        self.resize(1000, 700)
        self.mask = None
        v = QVBoxLayout(self)
        bar = QHBoxLayout()
        self.canvas = MarkupCanvas()
        self.canvas.tool = "brush"
        self.canvas.size = 40
        self.canvas.hint.hide()
        bar.addWidget(QLabel("Brush size"))
        sl = QSlider(Qt.Orientation.Horizontal)
        sl.setRange(4, 160)
        sl.setValue(40)
        sl.setFixedWidth(180)
        sl.valueChanged.connect(lambda x: setattr(self.canvas, "size", x))
        bar.addWidget(sl)
        for txt, fn in (("Undo", self.canvas.undo), ("Clear", self.canvas.clear_mask)):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, f=fn: f())
            bar.addWidget(b)
        bar.addStretch(1)
        v.addLayout(bar)
        v.addWidget(self.canvas, 1)
        foot = QHBoxLayout()
        lab = QLabel(("Paint the person or object that must stay exactly as filmed. Everything outside the paint is changed by your prompt." if keep else
                      "Paint only the part that should change (for example the sky or a car). Everything else stays as filmed.") + " It is tracked through the clip from this frame. Ctrl + wheel zooms.")
        lab.setWordWrap(True)
        lab.setStyleSheet("color:#9aa0a8;font-size:11px;")
        foot.addWidget(lab, 1)
        no = QPushButton("Cancel")
        no.clicked.connect(self.reject)
        ok = QPushButton("Use this mask")
        ok.setObjectName("run")
        ok.clicked.connect(self._done)
        foot.addWidget(no)
        foot.addWidget(ok)
        v.addLayout(foot)
        self.canvas.set_image(QImage(frame_path))

    def _done(self):
        self.mask = self.canvas.export_mask()
        self.accept()


CMP_FPS = 12


def _cmp_frames(node, before, after):
    """Background step: both clips as small JPEG frames (12 per second) so the before / after view can be dragged and scrubbed smoothly. Sets node._cmp when done."""
    import tempfile
    import node_media
    try:
        wd, ht = node_media.video_size(after)
        W = min(wd, 720) // 2 * 2
        H = int(round(ht * W / float(wd) / 2.0)) * 2
        d = tempfile.mkdtemp(prefix="rs_cmp_")
        for tag, path in (("a", before), ("b", after)):
            run_ffmpeg(["-i", path, "-vf", "fps=%d,scale=%d:%d" % (CMP_FPS, W, H), "-q:v", "5", os.path.join(d, tag + "_%04d.jpg")], 600)
        a = sorted(f for f in os.listdir(d) if f.startswith("a_"))
        b = sorted(f for f in os.listdir(d) if f.startswith("b_"))
        n = min(len(a), len(b))
        if n:
            node._cmp = dict(dir=d, n=n, idx=0, div=0.5, play=True, key=(before, after), cache={})
            node._cmp_for = (before, after)
    except Exception as ex:
        node._cmp_err = str(ex)[:80]


def _cmp_img(cm, tag, i):
    from PySide6.QtGui import QImage
    k = (tag, i)
    if k not in cm["cache"]:
        if len(cm["cache"]) > 12:
            cm["cache"].clear()
        cm["cache"][k] = QImage(os.path.join(cm["dir"], "%s_%04d.jpg" % (tag, i + 1)))
    return cm["cache"][k]


def cmp_paint(self, p, ir):
    """Before on the left, after on the right, a draggable divider between them; a thin bar at the bottom scrubs the time."""
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QFont, QPen
    cm = self._cmp
    a, b = _cmp_img(cm, "a", cm["idx"]), _cmp_img(cm, "b", cm["idx"])
    p.fillRect(ir, QColor(0, 0, 0))
    if a.isNull() or b.isNull():
        return
    from PySide6.QtCore import Qt
    sz = a.size().scaled(ir.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
    r = QRectF(ir.x() + (ir.width() - sz.width()) / 2, ir.y() + (ir.height() - sz.height()) / 2, sz.width(), sz.height())
    p.drawImage(r, a)
    x = r.x() + r.width() * cm["div"]
    p.save()
    p.setClipRect(QRectF(x, r.y(), r.right() - x, r.height()))
    p.drawImage(r, b)
    p.restore()
    p.setPen(QPen(QColor("#eceef0"), 2))
    p.drawLine(int(x), int(r.y()), int(x), int(r.bottom()))
    p.setBrush(QColor(12, 12, 11, 220))
    p.drawEllipse(QRectF(x - 14, r.center().y() - 14, 28, 28))
    p.setPen(QColor("#eceef0"))
    f = QFont(p.font())
    f.setPixelSize(13)
    f.setBold(True)
    p.setFont(f)
    p.drawText(QRectF(x - 14, r.center().y() - 14, 28, 28), int(Qt.AlignmentFlag.AlignCenter), "\u25c0\u25b6")
    f.setPixelSize(11)
    p.setFont(f)
    for txt, left in (("BEFORE", True), ("AFTER", False)):
        tw = 62
        bx = r.x() + 8 if left else r.right() - tw - 8
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(12, 12, 11, 200))
        p.drawRoundedRect(QRectF(bx, r.y() + 8, tw, 20), 5, 5)
        p.setPen(QColor("#b8a45a") if not left else QColor("#eceef0"))
        p.drawText(QRectF(bx, r.y() + 8, tw, 20), int(Qt.AlignmentFlag.AlignCenter), txt)
    p.fillRect(QRectF(r.x(), r.bottom() - 5, r.width(), 5), QColor(0, 0, 0, 170))
    p.fillRect(QRectF(r.x(), r.bottom() - 5, r.width() * (cm["idx"] + 1) / float(cm["n"]), 5), QColor("#b39a55"))
    cm["rect"] = r


def vedit_paint(self, p, ir, c):
    """The clip (or the empty card), and while a run is going a big readable box on top: what it is doing now, a bar when a download has a percentage, the time so far."""
    import re
    if self.cmp_btn.isChecked() and getattr(self, "_cmp", None) and not self.busy:
        cmp_paint(self, p, ir)
        return
    video_paint(self, p, ir, c)
    if not self.busy:
        return
    from PySide6.QtCore import QRectF
    from PySide6.QtGui import QColor, QFont
    text = self.status.text() or "Working..."
    m = re.search(r"(\d{1,3})\s*%", text)
    ms = re.search(r"step (\d+) of (\d+)", text)
    frac = (int(m.group(1)) / 100.0) if m else ((int(ms.group(1)) / float(ms.group(2))) if ms else None)
    t0 = getattr(self, "_t_start", None)
    el = int(time.time() - t0) if t0 else 0
    box = QRectF(ir.x() + 8, ir.center().y() - 62, ir.width() - 16, 124)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(12, 12, 11, 225))
    p.drawRoundedRect(box, 10, 10)
    f = QFont(p.font())
    f.setPointSizeF(9.5)
    p.setFont(f)
    p.setPen(QColor("#eceef0"))
    p.drawText(box.adjusted(12, 8, -12, -40), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop) | int(Qt.TextFlag.TextWordWrap), text)
    bar = QRectF(box.x() + 12, box.bottom() - 30, box.width() - 24, 8)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#2a2a26"))
    p.drawRoundedRect(bar, 4, 4)
    if frac is not None:
        p.setBrush(QColor("#b8a45a"))
        p.drawRoundedRect(QRectF(bar.x(), bar.y(), bar.width() * max(0.0, min(1.0, frac)), bar.height()), 4, 4)
    p.setPen(QColor("#9aa0a8"))
    p.drawText(QRectF(box.x() + 12, box.bottom() - 20, box.width() - 24, 16), int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), "%d:%02d" % divmod(el, 60) + ("   (a model download is a one-time step)" if m else ""))


class VideoEditNode(SoundMixin, GenNode):
    """Video Editor: a clip in (and optionally a style picture and text), the clip with its setting changed out."""
    kind = "vedit"
    out_type = "video"
    in_types = ("video", "image", "text")
    is_video = True
    PANEL_H = 402
    paint_body = vedit_paint
    mouseDoubleClickEvent = VideoNode.mouseDoubleClickEvent

    def build_panel(self):
        t = self.canvas.touch
        self.prompt.setPlaceholderText("Describe the new setting, e.g. heavy rain, wet streets, grey overcast sky. Connect a picture for a look to copy.")
        self.model.hide()
        self.engine = combo(list(ENGINES), self._mode_changed)
        self.engine.setToolTip("MiniMax H3: runs on this computer with ComfyUI's own mask-edit nodes (the model SwitchX 3 is built on). Beeble SwitchX: the cloud service, with automatic subject tracking.")
        self.mode = combo(list(MODES), self._mode_changed)
        self.mode.setToolTip("What SwitchX keeps and what it changes. It keeps the subject's pixels and motion and rebuilds the world around it, with matching light.")
        self.res = combo(["720p", "1080p", "540p (faster)", "480p (draft, fastest)"], self._mode_changed)
        self.res.setFixedWidth(132)
        self.res.setToolTip("Size of the edited clip. Time grows fast with size: 480p is about 2.5x quicker than 720p. Try a draft first, then the full size. SwitchX (cloud) only does 720p and 1080p.")
        self.mask_btn = QPushButton("Paint mask...")
        self.mask_btn.setToolTip("Paint on the first frame of the connected video which part to keep (or to change)")
        self.mask_btn.clicked.connect(self.paint_mask)
        self.mask_lab = QLabel("")
        self.mask_lab.setStyleSheet("color:#9aa0a8;font-size:11px;")
        self.mask_path = ""
        row2(self, [self.engine, self.mode, self.res])
        mr = QHBoxLayout()
        mr.addWidget(self.mask_btn)
        mr.addWidget(self.mask_lab, 1)
        self.vbox.insertLayout(2, mr)
        self._h3_pref = ""
        self.h3 = combo(["Automatic (the first MiniMax H3 reference model installed)"], t)
        self.h3.setToolTip("Which MiniMax H3 model edits the clip on this computer. Only the reference models can edit a clip under a mask; add or change them on the Models page.")
        self.vbox.insertWidget(3, self.h3)
        self.amount = combo(["Change: light (keeps the most)", "Change: medium", "Change: strong (the prompt wins)"], t)
        self.amount.setCurrentIndex(1)
        self.amount.setToolTip("Restyle mode: how much of your clip MiniMax redraws, and how much of your first frame the picture model repaints (FLUX Klein starts from your picture). Light keeps almost everything but changes the weather less; strong changes the scene a lot but may drift from your layout.")
        self.vbox.insertWidget(4, self.amount)
        self.ref_frame = ""
        import video_enhance as VE
        self.finish = combo(["Finish: as made", "Finish: 1080p (smooth)", "Finish: 4K (smooth)", "Finish: 1080p (RTX, Visual Enhancer)", "Finish: 4K (RTX, Visual Enhancer)", "Finish: 1080p (AI picture model)", "Finish: 4K (AI picture model)"], t)
        self.finish.setToolTip("Make the clip small and fast, then enlarge it at the end. RTX needs your own copy of Visual Enhancer (VE_CLI.exe) and an NVIDIA RTX card; set its location on the Video Upscaler card ('Find Visual Enhancer...'). If it is missing, the built-in smooth upscaler is used.")
        self.vbox.insertWidget(5, self.finish)
        self.calm = combo(["Flicker: leave as made", "Flicker: calm (soft)", "Flicker: calm (strong, may soften fast motion)", "Texture: steady noise, keep detail, add fine film grain", "Texture: stronger, for plastic-looking skin and mushy surfaces"], t)
        self.calm.setToolTip("Leaves, grass and other fine detail can flicker or crawl from frame to frame. This smooths the picture over time, not across the frame, so the sharpness stays. Strong calms more but can leave a faint trail behind fast movement; try soft first.")
        self.vbox.insertWidget(5, self.calm)
        self.fast = combo(["Speed: normal (most faithful)", "Speed: fast draft (half size, enlarged in the model; may lose small details)"], t)
        self.fast.setToolTip("Restyle from an approved frame: MiniMax makes the clip at half the size (about a quarter of the work), enlarges it in its own latent space with the H3 latent upscaler (about 0.7 GB, downloaded the first time), then refines it at full size with the approved frame anchored again. Off by default; if the new season drifts from your frame, switch it back to normal.")
        self.vbox.insertWidget(5, self.fast)
        self.upk = combo(["Upscaler: 3D (default)", "Upscaler: 2D (newer, sharper)"], t)
        self.upk.setToolTip("Fast draft only: which H3 latent upscaler enlarges the clip inside the model. 3D is tuned for 2x. 2D is the newer one by the same author (any size from 1.1x to 4x, sharper). The 2D node comes with the program and is added to the engine the first time (the engine restarts once).")
        self.vbox.insertWidget(6, self.upk)
        self.motion = combo(["Motion: keep the original's (people, camera)", "Motion: new (follows the outlines only)"], t)
        self.motion.setToolTip("Restyle with an approved picture: 'keep' starts the engine from your clip (70% redrawn), so the camera move and what the people do stay as they were. 'New' lets the model invent the motion from the outlines only, which can jiggle the camera and freeze people.")
        self.vbox.insertWidget(6, self.motion)
        self.whole = combo(["Pieces: automatic (about 6.6 s each, joined)", "Pieces: none, the whole clip in one go (no joins; needs a lot of memory, try 480p)"], t)
        self.whole.setToolTip("Long clips are normally made in pieces of about 6.6 seconds that are dissolved into each other. One go has no joins at all, so nothing can shift or shimmer where pieces meet, but the card needs enough memory for the whole clip. If it runs out of memory, use 480p or the fast draft, or go back to automatic.")
        self.vbox.insertWidget(6, self.whole)
        self.season = combo([x[0] for x in SEASONS], lambda *_a: self._season_pick())
        self.season.setToolTip("Restyle mode: fills the prompt with a tested description of that season. You can still edit the text afterwards.")
        self.vbox.insertWidget(5, self.season)
        self.prev_model = combo(["Choice: 1 from FLUX Klein (this computer, free)", "Choices: 4 from FLUX Klein (this computer, free)", "Choices: 2 from Seedream 5.5 (cloud, paid)", "Choices: 2 FLUX + 2 Seedream, side by side", "Choice: 1 from Seedream 5.5 (cloud, paid)", "Choices: 4 from Seedream 5.5 (cloud, paid)"], t)
        self.prev_model.setToolTip("Which picture-edit model changes the season on the first frame. FLUX Klein runs on this computer. Seedream 5.5 runs in the cloud (needs your Comfy API key, a few cents per picture) and follows 'change only this' instructions more closely.")
        self.vbox.insertWidget(5, self.prev_model)
        self.prev_btn = QPushButton("1. Preview the new season on one frame (choose from several)...")
        self.prev_btn.setToolTip("Restyle mode: changes the season on the first frame only (about 20 s) with your picture-edit model, which keeps the layout far better than a video model. If you like it, the whole clip is then made to match that frame.")
        self.prev_btn.clicked.connect(lambda: run_frame_preview(self.canvas, self))
        self.prev_lab = QLabel("")
        self.prev_lab.setStyleSheet("color:#9aa0a8;font-size:11px;")
        self.prev_thumb = QLabel("")
        pr = QHBoxLayout()
        pr.addWidget(self.prev_btn)
        pr.addWidget(self.prev_thumb)
        pr.addWidget(self.prev_lab, 1)
        self.vbox.insertLayout(5, pr)
        self.fill_models([])
        self.matter = combo(["Find the subject with SAM 3 (fast, hard edge)", "LTX Alpha Gen matte (soft edges, slower, 40 GB of models)"], self._mode_changed)
        self.matter.setToolTip("How Auto finds the subject on this computer. SAM 3: type what to keep. LTX Alpha Gen: Lightricks' matte model, soft edges on hair, glass and motion blur; it works in pieces of 5 s at reduced size.")
        self.vbox.insertWidget(4, self.matter)
        self.subject = QLineEdit()
        self.subject.setPlaceholderText("Empty = the sky and light change (Restyle: the building stays). Or name what to keep, e.g. building, trees")
        self.subject.setToolTip("Auto on this computer: empty = only the sky and the light change, everything on the ground stays as filmed. Or type what must stay as filmed, and the rest is redrawn. Several: separate with commas, e.g. person, dog. Up to 4 objects.")
        self.subject.setStyleSheet("QLineEdit{background:#0d0d0c;color:#eceef0;border:1px solid #2a2a26;border-radius:6px;padding:5px 8px;}")
        self.subject.textChanged.connect(lambda _=None: self.canvas.touch())
        self.vbox.insertWidget(5, self.subject)
        cr = QHBoxLayout()
        self.cmp_btn = QPushButton("Before / after")
        self.cmp_btn.setCheckable(True)
        self.cmp_btn.setToolTip("Show your original and the edited clip on top of each other with a slider: drag the divider to compare, click the thin bar at the bottom to scrub")
        self.cmp_btn.toggled.connect(self._cmp_toggled)
        self.cmp_play = QPushButton("\u23ef")
        self.cmp_play.setFixedWidth(34)
        self.cmp_play.setToolTip("Play or pause the comparison")
        self.cmp_play.clicked.connect(self._cmp_playpause)
        cr.addWidget(self.cmp_btn, 1)
        cr.addWidget(self.cmp_play)
        self.vbox.addLayout(cr)
        self.befores = {}
        self._cmp = None
        self._cdrag = False
        self.add_sound_row()
        self._mode_changed()

    def port_enabled(self, t):
        return True

    # ---- before / after
    def set_before(self, result_path, before_path):
        """Remember which clip a result came from, and open the comparison for it."""
        self.befores[str(result_path)] = before_path
        self.cmp_btn.blockSignals(True)
        self.cmp_btn.setChecked(True)
        self.cmp_btn.blockSignals(False)
        self._cmp_prepare()

    def _cmp_toggled(self, on):
        if on:
            self._cmp_prepare()
        self._cmp_timer_sync()
        self.update()

    def _cmp_prepare(self):
        import threading
        after = self.path
        before = self.befores.get(str(after)) if after else None
        if not (before and after and os.path.exists(before) and os.path.exists(after)):
            self._cmp = None
            self.status.setText("Nothing to compare yet: make an edit first." if not before else "The original clip is not there any more.")
            return
        if self._cmp and self._cmp.get("key") == (before, after):
            self._cmp_timer_sync()
            return
        self._cmp = None
        self.status.setText("Getting the comparison ready...")
        th = threading.Thread(target=_cmp_frames, args=(self, before, after), daemon=True)
        th.start()
        self._cmp_wait(th)

    def _cmp_wait(self, th):
        from PySide6.QtCore import QTimer
        if th.is_alive():
            QTimer.singleShot(300, lambda: self._cmp_wait(th))
            return
        if self._cmp:
            self.status.setText("Drag the divider to compare. Click the thin bar at the bottom to scrub.")
        else:
            self.status.setText("Could not make the comparison (%s)." % getattr(self, "_cmp_err", "no frames"))
        self._cmp_timer_sync()
        self.update()

    def _cmp_timer_sync(self):
        from PySide6.QtCore import QTimer
        t = getattr(self, "_cmp_clock", None)
        if t is None:
            t = self._cmp_clock = QTimer()
            t.timeout.connect(self._cmp_tick)
        if self.cmp_btn.isChecked() and self._cmp and self._cmp.get("play"):
            t.start(int(1000 / CMP_FPS))
        else:
            t.stop()

    def _cmp_tick(self):
        cm = self._cmp
        if not cm or not cm.get("play") or not self.cmp_btn.isChecked():
            return
        cm["idx"] = (cm["idx"] + 1) % cm["n"]
        self.update()

    def _cmp_playpause(self):
        if self._cmp:
            self._cmp["play"] = not self._cmp["play"]
            self._cmp_timer_sync()

    def show_value(self, v):
        video_show(self, v)
        if self.cmp_btn.isChecked() and v:
            self._cmp_prepare()

    def _cmp_hit(self, e):
        cm = self._cmp
        r = cm.get("rect") if cm else None
        return r if (r is not None and r.adjusted(-6, -6, 6, 6).contains(e.pos())) else None

    def mousePressEvent(self, e):
        r = self._cmp_hit(e) if (self.cmp_btn.isChecked() and self._cmp) else None
        if r is not None and e.button() == Qt.MouseButton.LeftButton:
            cm = self._cmp
            if e.pos().y() > r.bottom() - 14:                                   # the thin bar: scrub, and pause there
                cm["idx"] = max(0, min(cm["n"] - 1, int((e.pos().x() - r.x()) / max(1.0, r.width()) * cm["n"])))
                cm["play"] = False
                self._cmp_timer_sync()
            else:
                cm["div"] = max(0.0, min(1.0, (e.pos().x() - r.x()) / max(1.0, r.width())))
            self._cdrag = e.pos().y() <= r.bottom() - 14
            self._cscrub = not self._cdrag
            e.accept()
            self.update()
            return
        VideoNode.mousePressEvent(self, e)

    def mouseMoveEvent(self, e):
        if (self._cdrag or getattr(self, "_cscrub", False)) and self._cmp and self._cmp.get("rect") is not None:
            r, cm = self._cmp["rect"], self._cmp
            fx = max(0.0, min(1.0, (e.pos().x() - r.x()) / max(1.0, r.width())))
            if self._cdrag:
                cm["div"] = fx
            else:
                cm["idx"] = max(0, min(cm["n"] - 1, int(fx * cm["n"])))
            e.accept()
            self.update()
            return
        GenNode.mouseMoveEvent(self, e)

    def mouseReleaseEvent(self, e):
        if self._cdrag or getattr(self, "_cscrub", False):
            self._cdrag = self._cscrub = False
            e.accept()
            return
        GenNode.mouseReleaseEvent(self, e)

    def h3_names(self):
        """Installed MiniMax H3 reference models (the only kind that can edit under a mask)."""
        import json
        win = self.canvas.win
        out = []
        for nm in list(getattr(win, "local_video_names", lambda: [])()):
            x = win.workflow_by_name(nm)
            if x and "MiniMaxH3ReferenceToVideo" in json.dumps(x.get("wf") or {}):
                out.append(nm)
        return out

    def fill_models(self, names, keep=""):
        if not hasattr(self, "h3"):
            return
        cur = self.h3.currentText() if self.h3.currentIndex() > 0 else self._h3_pref
        self.h3.blockSignals(True)
        self.h3.clear()
        self.h3.addItem("Automatic (the first MiniMax H3 reference model installed)")
        self.h3.addItems(self.h3_names())
        i = self.h3.findText(cur) if cur else 0
        self.h3.setCurrentIndex(i if i >= 0 else 0)
        self.h3.blockSignals(False)

    def empty_text(self):
        return "Connect a video, say what the setting should\nbecome, then press Edit video"

    def run_label(self):
        return "Edit video"

    def is_local(self):
        return False

    def _mode_changed(self, *_a):
        sel = self.mode.currentIndex() in (2, 3, 4)
        self.mask_btn.setVisible(sel)
        self.mask_lab.setVisible(sel)
        self.h3.setVisible(self.engine.currentIndex() == 0)
        auto = self.mode.currentIndex() == 0 and self.engine.currentIndex() == 0
        self.matter.setVisible(auto)
        self.amount.setVisible(self.mode.currentIndex() == 4 and self.engine.currentIndex() == 0)
        rs = self.mode.currentIndex() == 4 and self.engine.currentIndex() == 0
        self.prev_btn.setVisible(rs)
        self.season.setVisible(rs)
        self.prev_model.setVisible(rs)
        self.finish.setVisible(self.engine.currentIndex() == 0)
        self.calm.setVisible(self.engine.currentIndex() == 0)
        self.fast.setVisible(rs and self.engine.currentIndex() == 0)
        self.whole.setVisible(rs and self.engine.currentIndex() == 0)
        self.upk.setVisible(rs and self.engine.currentIndex() == 0 and self.fast.currentIndex() == 1)
        self.motion.setVisible(rs and self.engine.currentIndex() == 0)
        self.prev_lab.setVisible(rs)
        okf = bool(self.ref_frame and os.path.exists(self.ref_frame))
        self.prev_lab.setText("1 Preview  >  2 Approved  >  3 Press Edit video to make the clip" if okf else "1 Preview  >  2 Approve  >  3 Make the clip")
        self.prev_thumb.setVisible(rs and okf)
        if okf:
            from PySide6.QtGui import QPixmap
            self.prev_thumb.setPixmap(QPixmap(self.ref_frame).scaledToHeight(44, Qt.TransformationMode.SmoothTransformation))
        self.subject.setVisible((auto and self.matter.currentIndex() == 0) or (self.mode.currentIndex() == 4 and self.engine.currentIndex() == 0))
        self._mask_text()
        self.canvas.touch()

    def _season_pick(self):
        i = self.season.currentIndex()
        if i > 0:
            self.prompt.setPlainText(SEASONS[i][1])
            self.season.blockSignals(True)
            self.season.setCurrentIndex(0)
            self.season.blockSignals(False)
            self.canvas.touch()

    def _mask_text(self):
        have = bool(self.mask_path and os.path.exists(self.mask_path))
        if self.mode.currentIndex() == 4:
            self.mask_btn.setText("Paint what must stay exact...")
            self.mask_lab.setText("Painted area stays exactly as filmed" if have else "Optional: paint the house or anything that must not change")
        else:
            self.mask_btn.setText("Paint mask...")
            self.mask_lab.setText("Mask painted" if have else "No mask yet: paint one before you press Edit video")

    def paint_mask(self):
        vs = videos_in(self.canvas, self)
        if not vs:
            self.status.setText("Connect a video first.")
            return
        frame = os.path.splitext(vs[0].path)[0] + "_first.png"
        try:
            run_ffmpeg(["-i", vs[0].path, "-frames:v", "1", "-update", "1", frame], 120)
        except Exception as ex:
            self.status.setText("Could not read the first frame (%s)." % str(ex)[:60])
            return
        dlg = MaskDialog(self.canvas.win, frame, self.mode.currentIndex() == 2)
        if dlg.exec() and dlg.mask is not None:
            self.mask_path = os.path.join(self.canvas.win.outputs_dir(), "mask_%d.png" % int(time.time()))
            dlg.mask.save(self.mask_path, "PNG")
            self._mask_text()
            self.canvas.touch()
        elif dlg.mask is None and dlg.result() == QDialog.DialogCode.Accepted:
            self.status.setText("Nothing was painted.")

    def extra_json(self):
        return dict(prompt=self.prompt.toPlainText(), mode=self.mode.currentIndex(), engine=self.engine.currentIndex(), res=self.res.currentIndex(), mask=self.mask_path, subject=self.subject.text(), matter=self.matter.currentIndex(), h3=(self.h3.currentText() if self.h3.currentIndex() > 0 else self._h3_pref), prompt_h=self.prompt_h, amount=self.amount.currentIndex(), ref_frame=self.ref_frame, prev_model=self.prev_model.currentIndex(), prev_v=2, finish=self.finish.currentIndex(), calm=self.calm.currentIndex(), fast=self.fast.currentIndex(), upk=self.upk.currentIndex(), motion=self.motion.currentIndex(), whole=self.whole.currentIndex(),
                    prompt_pt=self.prompt_pt, vol=self.vol_sl.value(), muted=self.mute_btn.isChecked(), befores=self.befores, cmp_on=self.cmp_btn.isChecked())

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        self.mode.setCurrentIndex(int(d.get("mode", 0)))
        self.engine.setCurrentIndex(int(d.get("engine", 0)))
        self.res.setCurrentIndex(int(d.get("res", 0)))
        self.mask_path = d.get("mask", "") or ""
        self.subject.setText(d.get("subject", "") or "")
        self.matter.setCurrentIndex(int(d.get("matter", 0)))
        self.amount.setCurrentIndex(int(d.get("amount", 1)))
        self.ref_frame = d.get("ref_frame", "") or ""
        self.prev_model.setCurrentIndex(int(d["prev_model"]) if d.get("prev_v") else (int(d["prev_model"]) + 1 if "prev_model" in d else 0))   # older saves had no "1 from FLUX" choice in front
        self.finish.setCurrentIndex(int(d.get("finish", 0)))
        self.fast.setCurrentIndex(int(d.get("fast", 0)))
        self.calm.setCurrentIndex(int(d.get("calm", 0)))
        self.whole.setCurrentIndex(int(d.get("whole", 0)))
        self.upk.setCurrentIndex(int(d.get("upk", 0)))
        self.motion.setCurrentIndex(int(d.get("motion", 0)))
        self._h3_pref = d.get("h3", "") or ""
        self.befores = dict(d.get("befores") or {})
        self.fill_models([])
        self._mask_text()
        self.vol_sl.setValue(int(d.get("vol", 90)))
        self.mute_btn.setChecked(bool(d.get("muted", False)))
        if d.get("prompt_h"):
            self.set_prompt_h(d["prompt_h"], keep_card=True)
        if d.get("prompt_pt"):
            self.set_prompt_pt(d["prompt_pt"])


def prepare_clip(src, out):
    """The clip as SwitchX takes it: at most 240 frames, H.264, small enough for the request. Returns (bytes, width, height)."""
    import node_media
    for w, crf in ((1920, 20), (1280, 24), (960, 28)):
        vf = "scale='min(%d,iw)':-2" % w
        try:
            run_ffmpeg(["-i", src, "-frames:v", str(MAX_FRAMES), "-vf", vf, "-c:v", "libx264", "-crf", str(crf), "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", out])
        except RuntimeError:
            run_ffmpeg(["-i", src, "-frames:v", str(MAX_FRAMES), "-vf", vf, "-c:v", "libx264", "-crf", str(crf), "-preset", "veryfast", "-pix_fmt", "yuv420p", "-an", out])
        if os.path.getsize(out) <= MAX_BYTES:
            break
    wd, ht = node_media.video_size(out)
    with open(out, "rb") as f:
        return f.read(), wd, ht


def mask_for(path, size, keep):
    """The painted mask as a PNG at the clip's size: white = keep. 'Change only what I paint' flips it, so the painted part is the part that changes."""
    img = QImage(path).convertToFormat(QImage.Format.Format_RGB32).scaled(size[0], size[1], Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    if not keep:
        img.invertPixels()
    return _png(img)


def _show_result(g, res, before):
    g.add_result(res)
    try:
        g.set_before(res, before)                  # open the before / after view for this result
    except Exception:
        pass
    if g.mode.currentIndex() == 4 and g.engine.currentIndex() == 0 and before and os.path.exists(before):     # restyle: did the layout hold?
        import fidelity
        msg = fidelity.text(before, res)
        g.status.setText(msg)
        QTimer.singleShot(400, lambda: g.status.setText(msg))


def run_vedit(c, g):
    if g.engine.currentIndex() == 0:
        return run_vedit_local(c, g)
    vs = videos_in(c, g)
    if not vs:
        g.status.setText("Connect a video first.")
        return False
    key = c.win.cloud_key()
    if not key:
        g.status.setText("Add your Comfy API key under Cloud account first.")
        return False
    mi = g.mode.currentIndex()
    mode = MODE_KEY[mi]
    if mode == "select" and not (g.mask_path and os.path.exists(g.mask_path)):
        g.status.setText("Paint the mask first (Paint mask...).")
        return False
    texts, _lists, _pics = c._gather(g)
    own = g.prompt.toPlainText().strip()
    prompt = "\n".join(texts + ([own] if own else [])).strip()
    pics = pics_in(c, g)
    if not prompt and not pics:
        g.status.setText("Say what the setting should become, or connect a picture with the look you want.")
        return False
    ref = c._png_of(pics[0].path)[0] if pics else None
    src = vs[0].path
    res = 1080 if g.res.currentText().startswith("1080") else 720
    mpath = g.mask_path

    def work(prog):
        tmp = os.path.splitext(src)[0] + "_sx.mp4"
        prog("Preparing the clip...")
        data, wd, ht = prepare_clip(src, tmp)
        try:
            os.remove(tmp)
        except OSError:
            pass
        alpha = mask_for(mpath, (wd, ht), mi == 2) if mode == "select" else None
        vid = cloud_client.switchx_video(key, data, prompt, mode, res, alpha, ref, prog, lambda: c._stopped)
        return save_clip(c, vid, None)
    return local_call(c, g, work, lambda res, b=vs[0].path: _show_result(g, res, b), "Done. Drag the divider to compare with your original.")


def _clip_info(path):
    """(seconds, width, height) of a video, read with ffmpeg."""
    import re
    import subprocess
    import sys
    import node_media
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    info = subprocess.run([node_media.ffmpeg_exe(), "-hide_banner", "-i", path], capture_output=True, text=True, creationflags=flags).stderr or ""
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", info)
    secs = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0
    wd, ht = node_media.video_size(path)
    return secs, wd, ht


def h3_grid(secs, wd, ht, res):
    """Frame count on H3's 17k+5 grid (at most 15 s) and a size on its grid of 32, from the clip's own shape."""
    short = {"720p": 720, "1080p": 1080, "540p": 544, "480p": 480}.get(res.split()[0], 720)
    if wd >= ht:
        h, w = short, short * wd / float(ht)
    else:
        w, h = short, short * ht / float(wd)
    r = lambda v: max(32, int(round(v / 32.0)) * 32)       # noqa: E731
    avail = int(secs * 24)
    n = max(5, min(17 * 21 + 5, ((avail - 5) // 17) * 17 + 5))
    return n, r(w), r(h)


def _ltx_sizes(wd, ht, base=640):
    """Size of the reference clip for the LTX matte (the matte itself is made at twice this): the clip's shape on a grid of 32, long side about 640."""
    r = lambda v: max(32, int(round(v / 32.0)) * 32)       # noqa: E731
    if wd >= ht:
        return r(base), r(base * ht / float(wd))
    return r(base * wd / float(ht)), r(base)


def alpha_matte(c, sv, n, wd, ht, tmp, prog, url, folder):
    """The subject matte of the clip from LTX-2.5 Alpha Gen, made in pieces (the model takes up to 145 frames), at reduced size. Returns a video file, white = the subject."""
    import math
    import random
    import mot_studio_render as M
    import model_kits
    import video_workflows as VW
    from comfy_client import ComfyClient, ComfyError
    gw, gh = _ltx_sizes(wd, ht)
    pieces_n = max(1, int(math.ceil(n / 121.0)))
    step = int(math.ceil(n / float(pieces_n)))
    size = min(145, max(9, ((step - 1 + 7) // 8) * 8 + 1))                 # frames per piece, 8k+1
    msg = M.ensure_comfy(url, folder)
    if msg:
        raise RuntimeError(msg)
    cl = ComfyClient(url)
    stamp = int(time.time())
    parts = []
    first = True
    for i in range(pieces_n):
        if c._stopped:
            raise ComfyError("Stopped.")
        lo = i * step
        hi = min(n, lo + step)
        st = max(0, min(lo, n - size))
        g_in = os.path.join(tmp, "ltx_in_%d.mp4" % i)
        vf = "trim=start_frame=%d,setpts=PTS-STARTPTS,scale=%d:%d,tpad=stop_mode=clone:stop=%d" % (st, gw, gh, size)
        run_ffmpeg(["-i", sv, "-vf", vf, "-frames:v", str(size), "-r", "24", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-an", g_in], 600)
        name = cl.upload("rs_ltx_%d_%d.mp4" % (stamp, i), open(g_in, "rb").read())
        wf = VW.ltx_alpha_wf(name, gw, gh, size, random.randint(0, 2 ** 31 - 1))
        if first:
            missing = model_kits.ensure_files(wf, prog, lambda: c._stopped)
            if missing:
                raise RuntimeError("These files are missing and I do not know where to get them: %s." % ", ".join(missing[:4]))
            first = False
        pid = cl.queue(wf)

        def tick(sec, i=i):
            if c._stopped:
                cl.interrupt()
                raise ComfyError("Stopped.")
            mm, ss = divmod(int(sec), 60)
            prog("Making the subject matte with LTX Alpha Gen, part %d of %d...  %d:%02d%s" % (i + 1, pieces_n, mm, ss, ("   " + cl.step_text()) if cl.step_text() else ""))
        info = cl.wait(pid, tick, timeout=3600, want="video")[0]
        raw = os.path.join(tmp, "ltx_out_%d%s" % (i, os.path.splitext(info["filename"])[1] or ".mp4"))
        open(raw, "wb").write(cl.fetch_image(info))
        piece = os.path.join(tmp, "ltx_part_%d.mp4" % i)
        a, b = lo - st, hi - st
        run_ffmpeg(["-i", raw, "-vf", "trim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS,format=gray,format=yuv420p" % (a, b), "-r", "24", "-c:v", "libx264", "-crf", "8", "-pix_fmt", "yuv420p", "-an", piece], 600)
        parts.append(piece)
    lst = os.path.join(tmp, "ltx_parts.txt")
    with open(lst, "w") as f:
        for p_ in parts:
            f.write("file '%s'\n" % p_.replace("\\", "/"))
    out = os.path.join(tmp, "ltx_matte.mp4")
    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", out], 600)
    return out


OVERLAP = 12                     # frames two neighbouring pieces share; they are dissolved into each other there
CHUNK = 158                      # 17 x 9 + 5 frames: about 6.6 s at 24 fps, the length that runs well on a 24 GB card at 720p


def _chunks(n, chunk=None):
    """Pieces of at most CHUNK frames covering n frames. Every piece after the first starts OVERLAP frames before the end of the one before it (that frame is its anchor), so the two can be dissolved into each other."""
    out, pos = [], 0
    while True:
        rest = n - pos
        ck = chunk or CHUNK
        ln = ck if rest >= ck else max(5, ((rest - 5 + 16) // 17) * 17 + 5)
        out.append((pos, ln))
        if pos + ln >= n:
            return out
        pos += ln - OVERLAP


def _fast_sizes(wd, ht):
    """Exactly half the final size (the final size is on a grid of 64 in fast mode, so the half is on H3's grid of 32). The upscaler is at its best at exactly 2x, the scale it was trained for."""
    return max(32, wd // 2), max(32, ht // 2)


def _is_fast(g):
    return g.fast.currentIndex() == 1 and g.mode.currentIndex() == 4 and bool(g.ref_frame)


def _match_join(prev, cur, out, wd, ht, keep=24, ref=-1):
    """The next piece starts from the last picture of the one before but is drawn again, so its light and colour can step at the join (a wobble in the middle).
    The first picture of `cur` is matched to the last picture of `prev` (per colour channel: average and spread), and the correction fades to nothing over `keep` pictures."""
    import subprocess
    import numpy as np
    import node_media
    ff = node_media.ffmpeg_exe()
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
    size = wd * ht * 3

    def grab(path, args):
        r = subprocess.run([ff, "-v", "error", "-i", path] + args + ["-vf", "scale=%d:%d,format=rgb24" % (wd, ht), "-frames:v", "1", "-f", "rawvideo", "-"], capture_output=True, creationflags=flags)
        if len(r.stdout) < size:
            return None
        return np.frombuffer(r.stdout[:size], np.uint8).reshape(ht, wd, 3).astype(np.float32)
    r = subprocess.run([ff, "-v", "error", "-i", prev, "-vf", "scale=%d:%d,format=rgb24" % (wd, ht), "-f", "rawvideo", "-"], capture_output=True, creationflags=flags)
    nb = len(r.stdout) // size
    if nb < 1:
        return False
    ri = nb - 1 if ref < 0 or ref >= nb else ref
    last = np.frombuffer(r.stdout[ri * size:(ri + 1) * size], np.uint8).reshape(ht, wd, 3).astype(np.float32)
    first = grab(cur, [])
    if first is None:
        return False
    m1, s1 = last.reshape(-1, 3).mean(0), last.reshape(-1, 3).std(0) + 1e-3
    m2, s2 = first.reshape(-1, 3).mean(0), first.reshape(-1, 3).std(0) + 1e-3
    gain = np.clip(s1 / s2, 0.85, 1.18)
    off = m1 - m2 * gain
    if float(np.abs(off).max()) < 1.5 and float(np.abs(gain - 1).max()) < 0.01:
        return False
    rd = subprocess.Popen([ff, "-v", "error", "-i", cur, "-vf", "scale=%d:%d,format=rgb24" % (wd, ht), "-f", "rawvideo", "-"], stdout=subprocess.PIPE, creationflags=flags)
    wr = subprocess.Popen([ff, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (wd, ht), "-r", "24", "-i", "-", "-i", cur, "-map", "0:v", "-map", "1:a?", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "copy", out], stdin=subprocess.PIPE, creationflags=flags)
    k = 0
    while True:
        buf = rd.stdout.read(size)
        if len(buf) < size:
            break
        fr = np.frombuffer(buf, np.uint8).reshape(ht, wd, 3).astype(np.float32)
        w = max(0.0, 1.0 - k / float(keep))
        if w > 0:
            fr = fr * (1 + (gain - 1) * w) + off * w
        wr.stdin.write(np.clip(fr, 0, 255).astype(np.uint8).tobytes())
        k += 1
    wr.stdin.close()
    rd.wait()
    wr.wait()
    return wr.returncode == 0


def _run_anchored(c, g, prog, cl, wf_run, base, sv, n, wd, ht, tmp, stamp):
    """Restyle from the approved frame. A clip longer than one piece is made piece by piece: each piece starts from the last picture of the one before
    (so the new season carries on), follows its own part of your clip's edges, and the pieces are joined with your original sound."""
    import random
    import json
    import video_workflows as VW
    from comfy_client import ComfyError, fill_workflow
    parts = _chunks(n, 17 * 21 + 5 if g.whole.currentIndex() == 1 else None)
    seed = random.randint(0, 2 ** 31 - 1)
    anchor = g.ref_frame
    outs = []
    for i, (pos, ln) in enumerate(parts):
        if c._stopped:
            raise ComfyError("Stopped.")
        head = ("Part %d of %d: " % (i + 1, len(parts))) if len(parts) > 1 else ""
        if len(parts) > 1:
            seg = os.path.join(tmp, "seg%d.mp4" % i)
            run_ffmpeg(["-i", sv, "-vf", "trim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS" % (pos, pos + ln), "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-an", seg], 900)
        else:
            seg = sv
        sname = cl.upload("rs_ve_%d_seg%d.mp4" % (stamp, i), open(seg, "rb").read())
        ff = cl.upload("rs_ve_%d_ff%d.png" % (stamp, i), open(anchor, "rb").read())
        wf = VW.h3_firstframe(wf_run, ff)
        wf = VW.h3_mask_edit(wf, sname, "", invert=False, whole=True) if wf else None
        if wf is None:
            raise RuntimeError("This MiniMax H3 workflow cannot be used for editing.")
        if g.motion.currentIndex() == 0:                          # start from the clip itself so the camera move and the people's movement carry over
            sn2 = sname
            if _is_fast(g):
                lo = os.path.join(tmp, "seglo%d.mp4" % i)
                run_ffmpeg(["-i", seg, "-vf", "scale=%d:%d:flags=area" % _fast_sizes(wd, ht), "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-an", lo], 900)
                sn2 = cl.upload("rs_ve_%d_lo%d.mp4" % (stamp, i), open(lo, "rb").read())
            wf = VW.h3_vid2vid(wf, sn2, 0.7) or wf
        if _is_fast(g):
            lw, lh = _fast_sizes(wd, ht)
            wf = VW.h3_upscale(wf, lw, lh, wd, ht, reanchor=True, up2d=g.upk.currentIndex() == 1)
        wfx = json.loads(json.dumps(fill_workflow(wf, dict(prompt=base, seed=seed, width=wd, height=ht, frames=ln, fps=24, image=""))))
        prog(head + "queued in ComfyUI...")
        t_run = time.time()
        pid = cl.queue(wfx)

        def tick(sec, head=head):
            if c._stopped:
                cl.interrupt()
                raise ComfyError("Stopped.")
            mm, ss = divmod(int(sec), 60)
            prog("%sediting the clip on this computer...  %d:%02d%s" % (head, mm, ss, ("   " + cl.step_text()) if cl.step_text() else ""))
        info = cl.wait(pid, tick, timeout=3600, want="video")[0]
        _note_speed("anchorfast" if _is_fast(g) else "anchor", ln, wd, ht, time.time() - t_run)
        out = os.path.join(tmp, "out%d.mp4" % i)
        open(out, "wb").write(cl.fetch_image(info))
        if i > 0:
            try:                                                   # no step in light or colour where the pieces meet
                fixed = os.path.join(tmp, "fix%d.mp4" % i)
                if _match_join(outs[-1], out, fixed, wd, ht, ref=parts[i - 1][1] - OVERLAP):
                    out = fixed
            except Exception:
                pass
        outs.append(out)
        if i + 1 < len(parts):                                   # the last picture of this piece starts the next one
            anchor = os.path.join(tmp, "last%d.png" % i)
            run_ffmpeg(["-i", out, "-vf", "select=eq(n\\,%d)" % (ln - OVERLAP), "-frames:v", "1", "-update", "1", anchor], 300)
    if len(outs) == 1:
        return open(outs[0], "rb").read()
    prog("Joining the parts...")
    args = []
    for o in outs:
        args += ["-i", o]
    args += ["-i", sv]
    flt = ";".join("[%d:v]settb=AVTB,fps=24,format=yuv420p,setpts=PTS-STARTPTS[v%d]" % (k, k) for k in range(len(outs)))
    cur, total = "[v0]", parts[0][1]
    for k in range(1, len(outs)):                             # the shared OVERLAP frames dissolve from the earlier piece into the later one
        flt += ";%s[v%d]xfade=transition=fade:duration=%.6f:offset=%.6f[x%d]" % (cur, k, OVERLAP / 24.0, (total - OVERLAP) / 24.0, k)
        cur = "[x%d]" % k
        total += parts[k][1] - OVERLAP
    final = os.path.join(tmp, "final.mp4")
    try:
        run_ffmpeg(args + ["-filter_complex", flt, "-map", cur, "-map", "%d:a?" % len(outs), "-frames:v", str(n), "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", final], 900)
    except RuntimeError:
        run_ffmpeg(args + ["-filter_complex", flt, "-map", cur, "-frames:v", str(n), "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", final], 900)
    return open(final, "rb").read()


def _restore_shape(path, wd0, ht0, prog=lambda s: None):
    """The engine works on sizes that are multiples of 32 or 64, so its clip can be a few percent narrower or wider than the original (the house looks squeezed). Put the original's
    proportions back, keeping the height. Returns the path to use."""
    import node_media
    w, h = node_media.video_size(path)
    if not (wd0 and ht0 and w and h) or abs((w / float(h)) / (wd0 / float(ht0)) - 1.0) < 0.012:
        return path
    nw = int(round(h * wd0 / float(ht0) / 2.0)) * 2
    out = os.path.splitext(path)[0] + "_shape.mp4"
    prog("Putting the original proportions back...")
    try:
        run_ffmpeg(["-i", path, "-vf", "scale=%d:%d:flags=lanczos" % (nw, h), "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "copy", out], 1800)
    except RuntimeError:
        return path
    return out


def source_match(src, up, out, prog=None):
    """Source matching for an enlargement: the coarse picture (shapes, layout, colour, light) is taken from the source clip enlarged plainly, and only the fine detail (the high frequencies)
    from the AI-enlarged clip. The enlarger can then sharpen and add texture but cannot move or redraw what the source showed (a map stays the same map)."""
    import node_media
    sw, sh = node_media.video_size(src)
    uw, uh = node_media.video_size(up)
    if not (sw and uw):
        return False
    sig = max(1.5, 1.6 * uw / float(sw))
    # Near strong edges (a person against the sky, a roof line) the swap is NOT made: there the AI-enlarged picture is kept as it is. Swapping the coarse picture across an edge that sits a pixel
    # or two differently in the two clips is what drew a pale ring round people and buildings that flickered from frame to frame. Flat areas (sky, walls) are matched as before.
    # grainextract / grainmerge are exactly A-B+128 and A+B-128 (clipped) but run as fast built-in blends; the edge map is made at half size (it is blurred anyway): about 5 times faster than before, the same picture
    fc = ("[1:v]scale=%d:%d:flags=lanczos,format=gbrp,gblur=sigma=%.2f[sl];"
          "[0:v]format=gbrp,split=4[a][b][e][u];[b]gblur=sigma=%.2f[al];"
          "[a][al]blend=all_mode=grainextract[hf];"
          "[sl][hf]blend=all_mode=grainmerge[sw];"
          "[e]format=gray,scale=%d:%d:flags=bilinear,edgedetect=low=0.05:high=0.14,dilation,dilation,gblur=sigma=%.2f,scale=%d:%d:flags=bilinear,format=gbrp[m];"
          "[sw][u][m]maskedmerge,format=yuv420p[o]") % (uw, uh, sig, sig, max(2, uw // 2 // 2 * 2), max(2, uh // 2 // 2 * 2), max(1.5, (0.6 * sig + 2.0) / 2.0), uw, uh)
    if prog:
        prog("Matching the enlarged picture to the source...")
    try:
        run_ffmpeg(["-i", up, "-i", src, "-filter_complex", fc, "-map", "[o]", "-map", "0:a?", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-c:a", "copy", out], 3600)
    except RuntimeError:
        run_ffmpeg(["-i", up, "-i", src, "-filter_complex", fc, "-map", "[o]", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-an", out], 3600)
    return os.path.exists(out)


def _finish(c, g, path, prog):
    r = _finish_(c, g, path, prog)
    mt = getattr(g, "match", None)
    if mt is not None and mt.isChecked() and r and r != path and os.path.exists(r) and os.path.exists(path):
        try:
            out = new_video_path(c, "matched")
            if source_match(path, r, out, prog):
                make_poster(out)
                return out
        except Exception as ex:
            if "Stopped" in str(ex):
                raise
            prog("Source matching was skipped (%s)." % str(ex)[:60])
    return r


def _finish_(c, g, path, prog):
    """Optional last step: enlarge the finished clip (1080p or 4K, smooth or RTX through Visual Enhancer). Returns the path to show."""
    k = g.finish.currentIndex()
    lv = g.calm.currentIndex()
    if lv:                                                  # flicker in leaves and grass: smooth the picture over time (not across the frame), then carry on
        calm = new_video_path(c, "calm")
        if lv == 4:        # plastic skin and mushy surfaces: steady the noise over time, lift local contrast (pores, stone, fabric) and lay a heavier fine grain over it
            vf = "hqdn3d=0:0:7:7,unsharp=5:5:0.6:5:5:0.0,unsharp=3:3:0.4:3:3:0.0,noise=alls=6:allf=u"      # the grain is the same on every frame: grain that changes each frame (allf=t) made the sky and edges shimmer, and the wide strong sharpening drew a halo round edges
            prog("Adding skin and surface texture...")
        elif lv == 3:        # AI noise that dances and a too smooth look: smooth only over time (no blur across the frame), bring the edges back a little, then lay one fine steady film grain over it
            vf = "hqdn3d=0:0:9:9,unsharp=5:5:0.6:5:5:0.0,noise=alls=4:allf=u"                                                # fixed grain, not changing from frame to frame (that shimmered)
            prog("Steadying the noise and adding fine grain...")
        else:
            t = (6, 12)[min(lv, 2) - 1]
            vf = "hqdn3d=2:2:%d:%d" % (t, t)
            prog("Calming the flicker...")
        try:
            run_ffmpeg(["-i", path, "-vf", vf, "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-c:a", "copy", calm], 1800)
        except RuntimeError:
            run_ffmpeg(["-i", path, "-vf", vf, "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-an", calm], 1800)
        path = calm
        if k == 0:
            make_poster(path)
            return path
    if k == 0:
        return path
    import video_enhance as VE
    out = new_video_path(c, "finished")
    if k >= 5:                                              # ESRGAN-type model through the engine, in small pieces
        def _probe(p_):
            import re
            import subprocess
            import sys
            import node_media
            w_, h_ = node_media.video_size(p_)
            r = subprocess.run([node_media.ffmpeg_exe(), "-hide_banner", "-i", p_, "-map", "0:v:0", "-f", "null", "-"], capture_output=True, text=True,
                               creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0)
            m = re.findall(r"frame=\s*(\d+)", r.stderr or "")
            return (w_, h_, int(m[-1]) if m else 0)
        try:
            VE.model_upscale(path, out, 1080 if k == 5 else 2160, prog, lambda: c._stopped, run_ffmpeg, _probe)
            make_poster(out)
            return out
        except Exception as ex:
            if "Stopped" in str(ex):
                raise
            prog("The picture model could not run (%s), so the smooth upscaler was used." % str(ex)[:80])
    note = VE.enhance(path, out, 1080 if k in (1, 3, 5) else 2160, 2 if k in (3, 4) else 0, prog, lambda: c._stopped, run_ffmpeg)
    make_poster(out)
    if note:
        prog(note)
    return out


def run_vedit_local(c, g):
    """MiniMax H3 on this computer: ComfyUI's own mask-edit nodes (Fun ControlNet). The painted mask (or a connected matte video) says what to keep, the prompt rebuilds the rest."""
    import json
    import random
    import tempfile
    import mot_studio_render as M
    import model_kits
    import video_workflows as VW
    from comfy_client import ComfyClient, ComfyError, fill_workflow
    vs = videos_in(c, g)
    if not vs:
        g.status.setText("Connect a video first.")
        return False
    mi = g.mode.currentIndex()
    matte = vs[1].path if (mi == 0 and len(vs) > 1) else ""
    whole = (mi == 1)
    restyle = (mi == 4)
    use_ltx = bool(mi == 0 and not matte and g.matter.currentIndex() == 1)
    typed = g.subject.text().strip()
    sky = (mi == 0 and not matte and not use_ltx and not typed)      # nothing typed: only the sky is redrawn, the buildings, trees and garden stay exactly as filmed
    subject = ("sky" if sky else typed) if (mi == 0 and not matte and not use_ltx) else None
    if mi in (2, 3) and not (g.mask_path and os.path.exists(g.mask_path)):
        g.status.setText("Paint the mask first (Paint mask...).")
        return False
    w = None
    names = g.h3_names()
    pick = g.h3.currentText() if g.h3.currentIndex() > 0 else ""
    if pick and pick not in names:
        g.status.setText("The MiniMax H3 model you chose (%s) is not installed any more. Pick another one." % pick[:50])
        return False
    for nm in ([pick] if pick else names):
        w = c.win.workflow_by_name(nm)
        break
    if not w:
        g.status.setText("Install a MiniMax H3 reference model first (Models page: MiniMax H3 - reference to video).")
        return False
    texts, _l, _p = c._gather(g)
    own = g.prompt.toPlainText().strip()
    pics = pics_in(c, g)[:4]                           # SwitchX takes up to four reference pictures; so does this
    base = "\n".join(texts + ([own] if own else [])).strip()
    if not base and not pics:
        g.status.setText("Say what the changed part should become, or connect a picture with the look you want.")
        return False
    if pics:
        base = VW.tag_prompt(base, pics, [], [])
        if mi == 4 and "<Picture" not in base:          # restyle: say what the pictures are for, the way SwitchX reads its reference images
            tags = ", ".join("<Picture %d>" % (i + 1) for i in range(len(pics)))
            base = ("Restyle this video so its season, weather, light and surfaces look like %s. Keep the same layout, the same camera and the same objects. " % tags + base).strip()
    src, res = vs[0].path, g.res.currentText()
    keep_painted = (mi == 2)
    url, folder = M.comfy_target()
    wf_text = json.dumps(w["wf"])

    def work(prog):
        import node_media
        prog("Preparing the clip...")
        secs, wd0, ht0 = _clip_info(src)
        n, wd, ht = h3_grid(secs, wd0, ht0, res)
        if restyle and g.ref_frame and g.fast.currentIndex() == 1:
            wd, ht = max(64, int(round(wd / 64.0)) * 64), max(64, int(round(ht / 64.0)) * 64)
        if secs < 5:
            prog("The clip is %.1f s: MiniMax H3 is made for 5 to 15 s, so a shorter clip may look odd." % secs)
        tmp = tempfile.mkdtemp()
        sv, mv = os.path.join(tmp, "src.mp4"), os.path.join(tmp, "mask.mp4")
        src_ltx = sv
        vf = "scale=%d:%d" % (wd, ht)
        try:
            run_ffmpeg(["-i", src, "-r", "24", "-frames:v", str(n), "-vf", vf, "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-c:a", "aac", sv], 900)
        except RuntimeError:
            run_ffmpeg(["-i", src, "-r", "24", "-frames:v", str(n), "-vf", vf, "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-an", sv], 900)
        if whole or subject or restyle:
            mv = sv                                   # not used: the clip's edges (whole frame) or SAM 3 (subject) steer the edit inside the engine
        elif matte or use_ltx:
            run_ffmpeg(["-i", matte or alpha_matte(c, src_ltx, n, wd, ht, tmp, prog, url, folder), "-r", "24", "-frames:v", str(n), "-vf", vf + ",format=gray,format=yuv420p", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", "-an", mv], 900)
        else:                                     # the painted frame, the same on every frame of the clip
            run_ffmpeg(["-loop", "1", "-framerate", "24", "-i", g.mask_path, "-frames:v", str(n), "-vf", vf + ":flags=neighbor,format=yuv420p", "-c:v", "libx264", "-crf", "10", "-an", mv], 900)
        import tela_engine as TE
        if TE.enabled() and "MiniMaxH3" in wf_text and not subject and not whole and not (restyle and g.ref_frame):
            try:                                          # the optional Tela engine: the clip is the canvas; a painted mask says where to redraw, or a part of the noise restyles all of it
                trefs = []
                for k_, p_ in enumerate(pics):
                    fp_ = os.path.join(tmp, "ve_ref%d.png" % k_)
                    open(fp_, "wb").write(c._png_of(p_.path)[0])
                    trefs.append(fp_)
                if restyle:
                    mk_, dn_ = "", (0.35, 0.5, 0.65)[g.amount.currentIndex()]
                else:
                    inv_ = keep_painted or bool(matte) or use_ltx
                    mk_, dn_ = mv + (":invert" if inv_ else "") + ":feather=8", None
                prog("Editing the clip with Tela...")
                data = TE.render(base, "", wd, ht, n, random.randint(0, 2 ** 31 - 1), trefs, "", folder, prog, lambda: c._stopped, sv, mk_, dn_, "", sv)
                return _finish(c, g, _restore_shape(save_clip(c, data, None), wd0, ht0, prog), prog)
            except Exception as ex:
                if c._stopped or str(ex) == "Stopped.":
                    raise ComfyError("Stopped.")
                prog("Tela could not edit it (%s): using ComfyUI." % str(ex)[:140])
        prog("Starting the engine...")
        msg = M.ensure_comfy(url, folder)
        if msg:
            raise RuntimeError(msg)
        wf_run = w["wf"]
        if "RenderStudio/" in wf_text:
            wf_run = VW.strip_loras(wf_run)
            wf_run = VW.quality(wf_run, VW.QUALITIES[0], "rs_nospeed" not in wf_text)
        import engine as _eng
        if "RenderStudio/" in wf_text and not M.SETTINGS.get("one_gpu"):
            wf_run = VW.multigpu(wf_run, _eng.gpu_count())
        cl = ComfyClient(url)
        stamp = int(time.time())
        names_i = [cl.upload("rs_ve_%d_%d.png" % (stamp, k), c._png_of(p.path)[0]) for k, p in enumerate(pics)]
        wf_run = VW.set_references(wf_run, names_i)
        sname = cl.upload("rs_ve_%d_src.mp4" % stamp, open(sv, "rb").read())
        mname = "" if (subject or whole or restyle) else cl.upload("rs_ve_%d_mask.mp4" % stamp, open(mv, "rb").read())
        if restyle and g.ref_frame and os.path.exists(g.ref_frame):     # the approved season frame is the first frame; the clip's own edges carry its layout and motion through the rest
            probe = VW.h3_mask_edit(VW.h3_firstframe(wf_run, "x.png"), "x.mp4", "", invert=False, whole=True) or wf_run
            if _is_fast(g):
                probe = VW.h3_upscale(probe, *_fast_sizes(wd, ht), wd, ht, reanchor=True, up2d=g.upk.currentIndex() == 1)
                if g.upk.currentIndex() == 1:
                    import obvpm_setup
                    msg2 = obvpm_setup.ready_2d_upscaler(folder, url, prog)
                    if msg2:
                        raise RuntimeError(msg2)
            missing = model_kits.ensure_files(probe, prog, lambda: c._stopped)
            if missing:
                raise RuntimeError("These files are missing and I do not know where to get them: %s." % ", ".join(missing[:4]))
            data = _run_anchored(c, g, prog, cl, wf_run, base, sv, n, wd, ht, tmp, stamp)
            return _finish(c, g, _restore_shape(save_clip(c, data, None), wd0, ht0, prog), prog)
        elif restyle:                                  # start from the clip (partial redraw) AND hold the kept subject: SAM 3 finds it, the engine is told to keep it, and it is pasted back pixel for pixel
            wf_run = VW.h3_vid2vid(wf_run, sname, (0.35, 0.5, 0.65)[g.amount.currentIndex()])
            wf_run = VW.h3_mask_edit(wf_run, sname, "", invert=True, subject=(typed or "building, wall, person, child, table, chair, pool"), edges=True) if wf_run else None
        else:
            wf_run = VW.h3_mask_edit(wf_run, sname, mname, invert=(keep_painted or bool(matte) or (bool(subject) and not sky) or use_ltx), subject=subject, whole=whole)
        if wf_run is None:
            raise RuntimeError("This MiniMax H3 workflow cannot be used for editing.")
        missing = model_kits.ensure_files(wf_run, prog, lambda: c._stopped)
        if missing:
            raise RuntimeError("These files are missing and I do not know where to get them: %s." % ", ".join(missing[:4]))
        wfx = json.loads(json.dumps(fill_workflow(wf_run, dict(prompt=base, seed=random.randint(0, 2 ** 31 - 1), width=wd, height=ht, frames=n, fps=24, image=""))))
        prog("Queued in ComfyUI...")
        t_run = time.time()
        pid = cl.queue(wfx)

        def tick(s):
            if c._stopped:
                cl.interrupt()
                raise ComfyError("Stopped.")
            mm, ss = divmod(int(s), 60)
            prog("Editing the clip on this computer...  %d:%02d%s" % (mm, ss, ("   " + cl.step_text()) if cl.step_text() else ""))
        info = cl.wait(pid, tick, timeout=3600, want="video")[0]
        _note_speed(_speed_key(g), n, wd, ht, time.time() - t_run)
        data = cl.fetch_image(info)
        if not info["filename"].lower().endswith((".mp4", ".mov", ".webm")):
            src2, dst2 = os.path.join(tmp, "o" + os.path.splitext(info["filename"])[1]), os.path.join(tmp, "o.mp4")
            open(src2, "wb").write(data)
            run_ffmpeg(["-i", src2, "-pix_fmt", "yuv420p", dst2], 600)
            data = open(dst2, "rb").read()
        return _finish(c, g, _restore_shape(save_clip(c, data, None), wd0, ht0, prog), prog)
    return local_call(c, g, work, lambda res, b=src: _show_result(g, res, b), "Done. Drag the divider to compare with your original.")


def full_view(parent, items, start=0):
    """Full size viewer: items = [(label, path)]. Fit or 100%, and the left/right keys (or the buttons) flip between the pictures so they can be compared in the same place."""
    from PySide6.QtGui import QPixmap
    from PySide6.QtWidgets import QScrollArea
    dlg = QDialog(parent)
    lay = QVBoxLayout(dlg)
    top = QHBoxLayout()
    prev_b, next_b, mode_b = QPushButton("< Previous"), QPushButton("Next >"), QPushButton("100%")
    title = QLabel("")
    top.addWidget(prev_b)
    top.addWidget(next_b)
    top.addWidget(title, 1)
    top.addWidget(mode_b)
    lay.addLayout(top)
    sc = QScrollArea()
    sc.setWidgetResizable(False)
    lab = QLabel()
    sc.setWidget(lab)
    sc.setStyleSheet("background:#111;")
    lay.addWidget(sc, 1)
    st = {"i": start, "fit": True}
    pix = [QPixmap(p) for _l, p in items]

    def show():
        pm = pix[st["i"]]
        title.setText("%s    (%d x %d)" % (items[st["i"]][0], pm.width(), pm.height()))
        if st["fit"]:
            vp = sc.viewport().size()
            pm = pm.scaled(max(100, vp.width() - 4), max(100, vp.height() - 4), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        lab.setPixmap(pm)
        lab.resize(pm.size())
        mode_b.setText("100%" if st["fit"] else "Fit to window")

    def step(d):
        st["i"] = (st["i"] + d) % len(items)
        show()

    def mode():
        st["fit"] = not st["fit"]
        show()
    prev_b.clicked.connect(lambda: step(-1))
    next_b.clicked.connect(lambda: step(1))
    mode_b.clicked.connect(mode)
    orig_key = dlg.keyPressEvent

    def key(e):
        if e.key() == Qt.Key.Key_Left:
            step(-1)
        elif e.key() in (Qt.Key.Key_Right, Qt.Key.Key_Space):
            step(1)
        else:
            orig_key(e)
    dlg.keyPressEvent = key
    dlg.resize(1500, 900)
    dlg.show()
    show()
    dlg.exec()


def keep_layout(wf, denoise):
    """Picture-edit workflow that starts from your picture instead of from nothing: the (scaled) picture is encoded and the sampler runs only the last `denoise` part of its steps
    on it, so the layout, every tree and every window stay where they are and only the season, light and colours are repainted. Returns the workflow unchanged when it has
    no KSampler or no way to read the picture."""
    import json
    wf = json.loads(json.dumps(wf))
    ks = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "KSampler"), None)
    vae = next((n["inputs"].get("vae") for n in wf.values() if isinstance(n, dict) and n.get("class_type") == "VAEDecode"), None)
    sc = next((k for k, n in wf.items() if isinstance(n, dict) and n.get("class_type") == "ImageScale"), None)
    if not ks or not vae or not sc:
        return wf
    nid = str(max(int(k) for k in wf if k.isdigit()) + 1)
    wf[nid] = {"class_type": "VAEEncode", "inputs": {"pixels": [sc, 0], "vae": vae}, "_meta": {"title": "Your picture as the start"}}
    wf[ks]["inputs"]["latent_image"] = [nid, 0]
    wf[ks]["inputs"]["denoise"] = float(denoise)
    return wf


def run_frame_preview(c, g):
    """Restyle, step one: the new season on the first frame, in several variations (picture-edit models keep the layout far better than a video model). You pick the best one."""
    import random
    import tempfile
    import mot_studio_render as M
    import model_kits
    from comfy_client import ComfyClient, ComfyError, fill_workflow
    vs = videos_in(c, g)
    if not vs:
        g.status.setText("Connect a video first.")
        return False
    win = c.win
    pm = g.prev_model.currentIndex() - 1                   # -1 FLUX x1, 0 FLUX x4, 1 Seedream x2, 2 both (2 + 2)
    jobs = [("Seedream 5.5", 1)] if pm == 3 else [("Seedream 5.5", 1)] * 4 if pm == 4 else [("FLUX Klein", 0)] if pm < 0 else [("FLUX Klein", 0)] * 4 if pm == 0 else ([("Seedream 5.5", 1)] * 2 if pm == 1 else [("FLUX Klein", 0), ("Seedream 5.5", 1), ("FLUX Klein", 0), ("Seedream 5.5", 1)])
    key = win.cloud_key()
    if any(k == 1 for _n, k in jobs) and not key:
        g.status.setText("Add your Comfy API key under Cloud account first (Seedream 5.5 runs in the cloud).")
        return False
    ew = None
    if any(k == 0 for _n, k in jobs):
        ew = next((w for w in win.workflows if "from picture" in w["name"].lower() and "klein" in w["name"].lower()), None) or next((w for w in win.workflows if "from picture" in w["name"].lower()), None)
        if not ew:
            g.status.setText("Install a picture-edit model first (Models page: FLUX 3 Image Klein - from your picture), or pick Seedream 5.5 (cloud).")
            return False
    texts, _l, _p = c._gather(g)
    own = "\n".join(texts + ([g.prompt.toPlainText().strip()] if g.prompt.toPlainText().strip() else [])).strip()
    if not own:
        g.status.setText("Say what the new season should look like first (the prompt).")
        return False
    instr = ("Change this photograph so that it looks like this: %s. Make the change big and obvious on the ground, roofs, walls, plants, trees, sky and light. "
             "Keep the same camera angle, the same buildings, trees and people in the same places." % own.rstrip(". "))
    src = vs[0].path
    url, folder = M.comfy_target()
    dn = getattr(g, "_dn", None) or (0.65, 0.85, 1.0)[g.amount.currentIndex()]
    g._last_dn = dn                     # strong = the model's own edit from nothing (the prompt wins); lighter ones start from your picture
    g._dn = None
    keep_png = ""
    if g.mode.currentIndex() == 4 and g.mask_path and os.path.exists(g.mask_path):
        keep_png = g.mask_path                                # painted = must stay exactly as filmed
    wfj = (keep_layout(ew["wf"], dn) if dn < 1.0 else ew["wf"]) if ew else None

    def work(prog):
        prog("Reading the first frame...")
        secs, wd0, ht0 = _clip_info(src)
        k = min(1.0, 1280.0 / wd0)
        wd, ht = max(64, int(wd0 * k) // 16 * 16), max(64, int(ht0 * k) // 16 * 16)
        tmp = tempfile.mkdtemp()
        fr = os.path.join(tmp, "f.png")
        run_ffmpeg(["-i", src, "-frames:v", "1", "-vf", "scale=%d:%d" % (wd, ht), "-update", "1", fr], 120)
        cl = None
        if wfj:
            prog("Starting the engine...")
            msg = M.ensure_comfy(url, folder)
            if msg:
                raise RuntimeError(msg)
            missing = model_kits.ensure_files(wfj, prog, lambda: c._stopped)
            if missing:
                raise RuntimeError("These files are missing and I do not know where to get them: %s." % ", ".join(missing[:4]))
            cl = ComfyClient(url)
        nm = cl.upload("rs_ve_%d_first.png" % int(time.time()), open(fr, "rb").read()) if cl else ""
        out, last_err, stamp = [], "", int(time.time())
        for i, (label, kind) in enumerate(jobs):
            if c._stopped:
                break
            head = "Variation %d of %d (%s)" % (i + 1, len(jobs), label)
            seed = random.randint(0, 2 ** 31 - 1)
            try:
                if kind == 1:
                    import io
                    import cloud_client
                    from PIL import Image
                    prog(head + ": sending to Seedream 5.5, about a minute...")
                    imgs = cloud_client.generate(key, "byteplus/seedream-5-5-261028", instr, [open(fr, "rb").read()], seed, cloud_client.size_for(wd0, ht0), prog)
                    buf = io.BytesIO()
                    Image.open(io.BytesIO(imgs[0])).convert("RGB").save(buf, "PNG")
                    data = buf.getvalue()
                else:
                    pid = cl.queue(fill_workflow(wfj, dict(prompt=instr, seed=seed, width=wd, height=ht, image=nm)))

                    def tick(s, head=head):
                        if c._stopped:
                            cl.interrupt()
                            raise ComfyError("Stopped.")
                        prog("%s: %ds%s" % (head, s, ("   " + cl.step_text()) if cl.step_text() else ""))
                    data = cl.fetch_image(cl.wait(pid, tick, timeout=900, want="image")[0])
            except Exception as ex:
                last_err = str(ex)
                continue
            if keep_png:                                       # the painted area is put back exactly as it was (soft edge)
                try:
                    import io
                    import maskblend
                    from PIL import Image, ImageOps
                    inv = io.BytesIO()
                    ImageOps.invert(Image.open(keep_png).convert("L")).save(inv, "PNG")
                    data = maskblend.blend(open(fr, "rb").read(), data, inv.getvalue())
                except Exception as ex:
                    last_err = "Could not keep the painted area (%s)." % str(ex)[:60]
            path = os.path.join(win.outputs_dir(), "restyle_frame_%d_%d.png" % (stamp, i + 1))
            open(path, "wb").write(data)
            out.append((label, path))
        if not out:
            raise RuntimeError(last_err or "No picture was made.")
        return dict(original=fr, items=out)

    def shown(res):
        from PySide6.QtGui import QPixmap
        from PySide6.QtWidgets import QGridLayout, QToolButton
        dlg = QDialog(c.win)
        dlg.setWindowTitle("Choose the new season")
        lay = QVBoxLayout(dlg)
        lay.addWidget(QLabel("Pick the one that kept your layout and has the look you want. The whole clip is then made from it."))
        grid = QGridLayout()
        chosen = {"p": ""}
        btns = []
        cells = [("Your original frame", res["original"])] + [("%d. %s" % (i + 1, lb), p) for i, (lb, p) in enumerate(res["items"])]
        for i, (lb, p) in enumerate(cells):
            b = QToolButton()
            b.setText(lb)
            b.setCheckable(i > 0)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            from PySide6.QtGui import QIcon
            pm_ = QPixmap(p).scaledToWidth(430, Qt.TransformationMode.SmoothTransformation)
            b.setIcon(QIcon(pm_))
            b.setIconSize(pm_.size())
            if i > 0:
                def pick(_chk=False, bb=b, pp=p):
                    for o in btns:
                        o.setChecked(o is bb)
                    chosen["p"] = pp
                b.clicked.connect(pick)
                btns.append(b)
            fb = QPushButton("Full size")
            fb.setToolTip("Open this picture at full size (use the left and right keys to flip between your original and the new ones)")
            fb.clicked.connect(lambda _=False, k=i: full_view(dlg, cells, k))
            cellw = QWidget()
            cv_ = QVBoxLayout(cellw)
            cv_.setContentsMargins(0, 0, 0, 0)
            cv_.setSpacing(2)
            cv_.addWidget(b)
            cv_.addWidget(fb)
            grid.addWidget(cellw, i // 3, i % 3)
        lay.addLayout(grid)
        row = QHBoxLayout()
        ok, no = QPushButton("Use the selected one for the whole clip"), QPushButton("Discard all")
        ok.clicked.connect(dlg.accept)
        no.clicked.connect(dlg.reject)
        row.addWidget(ok)
        row.addWidget(no)
        rr = QHBoxLayout()
        rr.addWidget(QLabel("Not enough change?  Repaint amount"))
        rs_ = QSlider(Qt.Orientation.Horizontal)
        rs_.setRange(40, 100)
        rs_.setValue(min(100, int(round(((getattr(g, "_last_dn", None) or (0.65, 0.85, 1.0)[g.amount.currentIndex()]) + 0.1) * 100))))
        rs_.setToolTip("How much of the picture is repainted. 100% is the model's own edit from nothing: the prompt wins, the layout may move.")
        rl = QLabel("%d%%" % rs_.value())
        rs_.valueChanged.connect(lambda v: rl.setText("%d%%" % v))
        rb = QPushButton("Try again")
        rb.setToolTip("Makes the picture again with this repaint amount")
        rr.addWidget(rs_, 1)
        rr.addWidget(rl)
        rr.addWidget(rb)
        retry = {"on": False}

        def again():
            retry["on"] = True
            g._dn = rs_.value() / 100.0
            dlg.reject()
        rb.clicked.connect(again)
        lay.addLayout(rr)
        lay.addLayout(row)
        if dlg.exec() and chosen["p"]:
            g.ref_frame = chosen["p"]
        else:
            g.ref_frame = ""
        g._mode_changed()
        if retry["on"]:
            QTimer.singleShot(0, lambda: run_frame_preview(c, g))
    return local_call(c, g, work, shown, "Choices ready.")


NodeCanvas.TOOLS["vedit"] = (VideoEditNode, "Video Editor")
RUNNERS["vedit"] = run_vedit
_CLIP_SECS = {}


def node_media_video_size(path):
    import node_media
    return node_media.video_size(path)


def _speed_key(g):
    """Runs are timed per way of working: the restyle clip built from an approved frame is much heavier than the others."""
    if g.mode.currentIndex() == 4 and g.ref_frame and os.path.exists(g.ref_frame):
        return "anchorfast" if _is_fast(g) else "anchor"
    return "restyle" if g.mode.currentIndex() == 4 else "edit"


def _note_speed(key, frames, wd, ht, secs):
    import mot_studio_render as M
    if secs < 20:
        return
    d = M.SETTINGS.setdefault("vedit_speed", {})
    d[key] = dict(t=float(secs), f=int(frames), px=int(wd) * int(ht))
    try:
        M.save_settings()
    except Exception:
        pass


def _est_seconds(key, frames, wd, ht):
    """From your last real run of this kind: time grows a little faster than the frame count (attention) and about with the picture size. None until you have one."""
    import mot_studio_render as M
    h = (M.SETTINGS.get("vedit_speed") or {}).get(key)
    if not h or not h.get("f") or not h.get("px"):
        return None
    return h["t"] * (frames / float(h["f"])) ** 1.6 * (wd * ht / float(h["px"]))


def _est_text(secs):
    m = int(round(secs / 60.0))
    return "under a minute" if secs < 50 else ("about %d min" % max(1, m))


def _vedit_cost(c, g):
    """Free on this computer; SwitchX from the Comfy price list: 30.17 credits per 30 frames at 720p, 90.52 at 1080p (a clip is at most 240 frames)."""
    if g.engine.currentIndex() == 0:
        try:
            vs0 = videos_in(c, g)
            if vs0 and os.path.exists(vs0[0].path):
                key0 = (vs0[0].path, os.path.getmtime(vs0[0].path))
                if key0 not in _CLIP_SECS:
                    _CLIP_SECS[key0] = _clip_info(vs0[0].path)[0]
                secs0 = _CLIP_SECS[key0]
                wd0, ht0 = node_media_video_size(vs0[0].path)
                n0, w0, h0 = h3_grid(secs0, wd0, ht0, g.res.currentText())
                key1 = _speed_key(g)
                one = g.whole.currentIndex() == 1
                e = _est_seconds(key1, n0 if one else min(n0, CHUNK), w0, h0)
                if e and key1 in ("anchor", "anchorfast") and n0 > CHUNK and not one:
                    e = e * len(_chunks(n0))
                if e:
                    return "Free (this computer), %s for %.0f s at %s, from your last run%s" % (_est_text(e), n0 / 24.0, g.res.currentText().split()[0], ("  -  try 480p first" if e > 600 and not g.res.currentText().startswith("480") else ""))
        except Exception:
            pass
        return "Free (this computer)"
    vs = videos_in(c, g)
    if not vs or not os.path.exists(vs[0].path):
        return "connect a video to see the price"
    import math
    try:
        key = (vs[0].path, os.path.getmtime(vs[0].path))
        if key not in _CLIP_SECS:
            _CLIP_SECS[key] = _clip_info(vs[0].path)[0]
        secs = _CLIP_SECS[key]
    except Exception:
        return None
    frames = min(MAX_FRAMES, max(1, int(math.ceil(secs * 24))))
    rate = 90.52 if g.res.currentText().startswith("1080") else 30.17
    credits = math.ceil(frames / 30.0) * rate
    return "about %s (%d frames at %s, %.2f credits per 30 frames)" % (c.money(credits), frames, "1080p" if g.res.currentText().startswith("1080") else "720p", rate)


COSTERS["vedit"] = _vedit_cost
# The Video editor card is on hold (taken out of the menus; old saved cards are skipped on load). Its code stays: the Video Timeline card builds on it.
