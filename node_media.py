"""More workspace nodes, modelled on Magnific Spaces: the video nodes (Video Generator, Video Combiner, Video Upscaler) and the picture-editing
nodes (Crop, Adjust, Expand, Remove Background, Variations). node_canvas imports this file at its very end and it registers everything there."""
import look as _palette
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zlib
import brands

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPixmap, QPolygonF, QTransform
from PySide6.QtWidgets import QDoubleSpinBox, QFileDialog, QWidget, QVBoxLayout, QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLabel, QListWidget, QPushButton, QSlider, QSpinBox

import cloud_client
import cloud_models
import polish
from node_canvas import COSTERS, EXTRA_ENTRIES, MAKERS, RUNNERS, GenNode, Node, NodeCanvas, _png, _Work

VIDEO_EXT = (".mp4", ".mov", ".webm", ".m4v")


# ------------------------------------------------------------------ helpers
def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        p = imageio_ffmpeg.get_ffmpeg_exe()
        if p and os.path.exists(p):
            return p
    except Exception:
        pass
    return shutil.which("ffmpeg")


def run_ffmpeg(args, timeout=1800):
    exe = ffmpeg_exe()
    if not exe:
        raise RuntimeError("The video tool (ffmpeg) is missing from this install.")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    r = subprocess.run([exe, "-y", "-hide_banner", "-loglevel", "error"] + args, capture_output=True, text=True, timeout=timeout, creationflags=flags)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or "ffmpeg failed").strip()[-400:])


def has_audio(path):
    """True when the video file has a sound track (None when it cannot be checked)."""
    exe = ffmpeg_exe()
    if not exe:
        return None
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    r = subprocess.run([exe, "-hide_banner", "-i", path], capture_output=True, text=True, creationflags=flags)
    return bool(re.search(r"Stream #.*Audio:", r.stderr or ""))


def video_size(path):
    from studio_media_cache import probe, stamp
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", probe(stamp(path)))
    return (int(m.group(1)), int(m.group(2))) if m else (1280, 720)


def new_video_path(canvas, tag="video"):
    return polish.tidy_path(canvas.win.outputs_dir(), tag, ".mp4")


def make_poster(video, last=True):
    """A still of the video for the node card (last frame, so it can start the next clip). Returns its path or ''."""
    p = os.path.splitext(video)[0] + ".png"
    try:
        run_ffmpeg((["-sseof", "-0.3"] if last else []) + ["-i", video, "-frames:v", "1", "-update", "1", p], 120)
    except Exception:
        try:
            run_ffmpeg(["-i", video, "-frames:v", "1", "-update", "1", p], 120)
        except Exception:
            return ""
    return p if os.path.exists(p) else ""


def local_call(canvas, n, fn, on_result, done_text):
    """Runs a slow local or cloud step off the window thread. fn(progress) -> result."""
    n.set_busy(True, "Working...")
    th = _Work(fn, canvas)
    th.progress.connect(n.status.setText)

    n.used = None

    def fin(res, err):
        canvas._threads = [t for t in canvas._threads if t.isRunning()]
        canvas.add_used(n, th.credits)
        if err:
            canvas._finish(n, False, "Error: " + err)
            return
        on_result(res)
        canvas._finish(n, True, done_text(res) if callable(done_text) else done_text)
    th.done.connect(lambda res, err: canvas.complete_job(n, lambda: fin(res, err)))
    th.finished.connect(th.deleteLater)
    canvas._threads.append(th)
    th.start()
    return True


def row2(g, widgets):
    r = QHBoxLayout()
    for w in widgets:
        r.addWidget(w, 1 if isinstance(w, QComboBox) else 0)
    g.vbox.insertLayout(1, r)
    return r


def combo(items, touch):
    c = QComboBox()
    for it in items:
        c.addItem(*it) if isinstance(it, tuple) else c.addItem(it)
    c.currentIndexChanged.connect(lambda _=0: touch())
    return c


def pics_in(canvas, n):
    return [x for x in canvas.inputs_of(n) if x.out_type == "image" and x.path and os.path.exists(x.path)]


def audios_in(canvas, n):
    return [x for x in canvas.inputs_of(n) if x.out_type == "audio" and x.path and os.path.exists(x.path)]


def videos_in(canvas, n):
    return [x for x in canvas.inputs_of(n) if x.out_type == "video" and x.path and os.path.exists(x.path)]


# ------------------------------------------------------------------ video nodes
def _phase_text(self):
    """What the engine is doing right now, in a few words, from the card's own status line (take number, enlarging, refining ...)."""
    try:
        t = self.status.text() if hasattr(self, "status") else ""
    except Exception:
        t = ""
    t = re.sub(r"\s+", " ", t.replace("(", "").replace(")", "")).strip()
    m = re.search(r"(?:step\s*\d+\s*)?take\s*(\d+)", t, re.I)
    if m and "queued" not in t.lower()[:3]:
        return "Take %s" % m.group(1)
    m = re.search(r"piece (\d+) of (\d+)", t, re.I)
    if m:
        return "Piece %s of %s" % (m.group(1), m.group(2))
    low = t.lower()
    for key, word in (("upscaling", "Enlarging and refining"), ("joining", "Joining"), ("building the preview", "Building the preview"), ("faces", "Finding faces"), ("making the new footage", "Forming the clip"), ("queued", "Waiting for the engine")):
        if key in low:
            return word
    return "Working"


def live_paint(self, p, ir, c):
    """While a local model works: the live preview the engine sends (a small picture of the clip forming), shown in a gold-edged frame with a glowing progress bar,
    the phase, the step and the time. New pictures fade in over the old one."""
    from PySide6.QtGui import QLinearGradient, QRadialGradient, QPen, QBrush
    b = getattr(self, "_live", None)
    if not (self.busy and b):
        return False
    now = time.time()
    if getattr(self, "_live_key", None) is not b:
        img = QImage()
        img.loadFromData(b)
        if not img.isNull():
            self._live_prev, self._live_prev_t = getattr(self, "_live_img", None), now
            self._live_img = img
        self._live_key = b
    img = getattr(self, "_live_img", None)
    if img is None:
        return False
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    frame = QRectF(ir)
    bg = QLinearGradient(frame.topLeft(), frame.bottomLeft())
    bg.setColorAt(0, QColor(10, 9, 8))
    bg.setColorAt(1, QColor(20, 18, 14))
    p.fillRect(frame, bg)
    s = img.size().scaled(ir.size().toSize(), Qt.AspectRatioMode.KeepAspectRatio)
    pic = QRectF(ir.x() + (ir.width() - s.width()) / 2, ir.y() + (ir.height() - s.height()) / 2, s.width(), s.height())
    prev = getattr(self, "_live_prev", None)
    fade = min(1.0, (now - getattr(self, "_live_prev_t", 0)) / 0.35)
    if prev is not None and fade < 1.0:
        p.drawImage(pic, prev)
        p.setOpacity(fade)
    p.drawImage(pic, img)
    p.setOpacity(1.0)
    vg = QRadialGradient(frame.center(), max(frame.width(), frame.height()) * 0.75)          # a soft vignette pulls the eye to the middle
    vg.setColorAt(0.6, QColor(0, 0, 0, 0))
    vg.setColorAt(1.0, QColor(0, 0, 0, 120))
    p.fillRect(frame, QBrush(vg))
    st, mx = getattr(self, "_live_step", (0, 0))
    bar_h = 56
    shade = QLinearGradient(frame.left(), frame.bottom() - bar_h, frame.left(), frame.bottom())
    shade.setColorAt(0, QColor(0, 0, 0, 0))
    shade.setColorAt(1, QColor(0, 0, 0, 190))
    p.fillRect(QRectF(frame.left(), frame.bottom() - bar_h, frame.width(), bar_h), shade)
    gold, pale = QColor(_palette.theme_qss("#b39a55")), QColor(_palette.theme_qss("#e0cf94"))
    frac = min(1.0, st / float(mx)) if mx else 0.0
    bx, bw, by = frame.left() + 14, frame.width() - 28, frame.bottom() - 16
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255, 38))
    p.drawRoundedRect(QRectF(bx, by, bw, 4), 2, 2)
    if mx:
        pulse = 0.5 + 0.5 * math.sin(now * 3.2)                                              # the tip of the bar glows
        fw = max(4.0, bw * frac)
        grad = QLinearGradient(bx, 0, bx + fw, 0)
        grad.setColorAt(0, QColor(139, 117, 58))
        grad.setColorAt(1, pale)
        p.setBrush(_palette.tc("#b39a55", int(40 + 50 * pulse)))
        p.drawRoundedRect(QRectF(bx - 2, by - 3, fw + 4, 10), 5, 5)
        p.setBrush(QBrush(grad))
        p.drawRoundedRect(QRectF(bx, by, fw, 4), 2, 2)
    f = QFont(p.font())
    f.setPixelSize(12)
    f.setBold(True)
    p.setFont(f)
    p.setPen(pale)
    p.drawText(QRectF(bx, by - 24, bw * 0.6, 18), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, _phase_text(self).upper())
    f.setBold(False)
    p.setFont(f)
    p.setPen(QColor(236, 238, 240, 200))
    right = ("Step %d of %d" % (min(st, mx), mx) if mx else "Starting") + ("   %d%%" % int(frac * 100) if mx else "")
    p.drawText(QRectF(bx + bw * 0.4, by - 24, bw * 0.6, 18), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, right)
    tag = "LIVE"                                                                              # a small pulsing badge, top left
    f.setPixelSize(10)
    f.setBold(True)
    p.setFont(f)
    tw = p.fontMetrics().horizontalAdvance(tag) + 30
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(0, 0, 0, 150))
    p.drawRoundedRect(QRectF(frame.x() + 10, frame.y() + 10, tw, 20), 10, 10)
    p.setBrush(QColor(224, 82, 82, int(150 + 105 * (0.5 + 0.5 * math.sin(now * 5)))))
    p.drawEllipse(QPointF(frame.x() + 22, frame.y() + 20), 3.5, 3.5)
    p.setPen(pale)
    p.drawText(QRectF(frame.x() + 30, frame.y() + 10, tw - 22, 20), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, tag)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(_palette.tc("#b39a55", 150), 1.2))                                           # the gold hairline frame
    p.drawRect(frame.adjusted(0.6, 0.6, -0.6, -0.6))
    p.restore()
    return True


def video_paint(self, p, ir, c):
    import inline_player
    if live_paint(self, p, ir, c) or inline_player.paint_frame(self, p, ir):
        return
    GenNode.paint_body(self, p, ir, c)
    if self.path:                                               # a play button over the still
        cx, cy = ir.center().x(), ir.center().y()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 140))
        p.drawEllipse(QPointF(cx, cy), 26, 26)
        p.setBrush(QColor("#eceef0"))
        p.drawPolygon(QPolygonF([QPointF(cx - 8, cy - 13), QPointF(cx - 8, cy + 13), QPointF(cx + 14, cy)]))


def video_show(self, v):
    self.path = v
    self.poster = os.path.splitext(v)[0] + ".png"
    self.pix = None
    if os.path.exists(self.poster):
        if getattr(self.canvas, "_loading", False):
            from studio_media_cache import picture
            if picture(self, self.poster, True):
                return
        img = QImage(self.poster)
        if not img.isNull():
            self.pix = QPixmap.fromImage(img.scaled(1280, 1280, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            if not getattr(self.canvas, "_loading", False) and self.scene() is not None:
                import polish
                polish.reveal(self)
    else:
        self.poster = ""
    self.update()


class SoundMixin:
    """Mute button and volume slider under a video card's options (the preview only: the clip file keeps its sound)."""

    def add_sound_row(self):
        arow = QHBoxLayout()
        self.mute_btn = QPushButton("\U0001F50A")
        self.mute_btn.setCheckable(True)
        self.mute_btn.setFixedSize(30, 24)
        self.mute_btn.setToolTip("Mute the sound while previewing this clip (the video file itself keeps its sound)")
        self.vol_sl = QSlider(Qt.Orientation.Horizontal)
        self.vol_sl.setRange(0, 100)
        self.vol_sl.setValue(90)
        self.vol_sl.setToolTip("Volume of the preview")
        self.vol_lab = QLabel("90%")
        self.vol_lab.setFixedWidth(36)
        self.vol_lab.setStyleSheet("color:#9aa0a8;font-size:11px;")
        self.mute_btn.toggled.connect(self._sound_changed)
        self.vol_sl.valueChanged.connect(self._sound_changed)
        arow.addWidget(self.mute_btn)
        arow.addWidget(self.vol_sl, 1)
        arow.addWidget(self.vol_lab)
        self.vbox.insertLayout(self.vbox.count() - 1, arow)

    def _sound_changed(self, *_a):
        import inline_player
        self.mute_btn.setText("\U0001F507" if self.mute_btn.isChecked() else "\U0001F50A")
        self.vol_lab.setText("%d%%" % self.vol_sl.value())
        inline_player.apply_sound(self)
        self.canvas.touch()

    def sound_level(self):
        """0.0 to 1.0, 0 when muted."""
        return 0.0 if self.mute_btn.isChecked() else self.vol_sl.value() / 100.0


class VideoNode(SoundMixin, GenNode):
    """Video Generator: prompt (+ @pictures) and optional start / end frame or reference pictures in, a clip out."""
    kind = "video"
    out_type = "video"
    in_types = ("image", "text", "video", "audio")
    is_video = True
    PANEL_H = 238
    USES = ("Start frame", "Start + end frame", "References")
    RATIOS = ("16:9", "9:16", "1:1", "4:3", "3:4", "21:9", "9:21", "adaptive")
    DURS = ("4", "5", "8", "10")
    RESS = ("720p", "1080p", "480p")

    def __init__(self, canvas, nid, title):
        super().__init__(canvas, nid, title)
        self._live_timer = QTimer()                     # repaints the live preview while a local model works
        self._live_timer.timeout.connect(lambda: self.update() if self.busy and getattr(self, "_live", None) else None)
        self._live_timer.start(120)

    def mousePressEvent(self, e):
        """Click the picture to play the clip here (with sound); click again to pause. Click the line at the bottom to jump."""
        import inline_player
        if e.button() == Qt.MouseButton.LeftButton and self.path and not self.busy and self.path.lower().endswith((".mp4", ".mov", ".webm", ".m4v")):
            ir = self.img_rect()
            pt = e.pos()
            playing = getattr(self, "_frame", None) is not None
            if playing and QRectF(ir.x(), ir.bottom() - 14, ir.width(), 14).contains(pt):
                inline_player.player().seek(self, (pt.x() - ir.x()) / max(1.0, ir.width()))
                e.accept()
                return
            near = (pt - ir.center()).manhattanLength() < 60
            if len(self.history) > 1:
                a, b = self._arrow_rects()
                if a.contains(pt) or b.contains(pt):
                    inline_player.stop_node(self)
                    return GenNode.mousePressEvent(self, e)
            if near or (playing and ir.contains(pt)):
                inline_player.toggle(self, self.path)
                e.accept()
                return
        GenNode.mousePressEvent(self, e)

    def mouseDoubleClickEvent(self, e):
        if self.path and self._edit_on() and os.path.exists(self.path):
            self.edit_further()                          # the "Edit" tick is on: double-click opens the markup editor on the last frame
            e.accept()
            return
        if self.path and self.path.lower().endswith((".mp4", ".mov", ".webm", ".m4v")) and os.path.exists(self.path):
            import inline_player
            import video_viewer
            inline_player.stop_node(self)
            self.canvas.open_video_full(self)                              # double-click: the clip in a large window
            e.accept()
            return
        if self.path and self._edit_on():
            self.edit_further()                          # the "Edit" tick is on: double-click opens the markup editor on the last frame
            e.accept()
            return
        if self.path:
            return                                       # single click plays here; the right-click menu can open the computer's player
        GenNode.mouseDoubleClickEvent(self, e)

    def build_panel(self):
        t = self.canvas.touch
        self.prompt.setPlaceholderText("Describe the motion. Use @picture-name for a connected picture.")
        self.at_btn = QPushButton("@")
        self.at_btn.setFixedWidth(34)
        self.at_btn.clicked.connect(self._at_menu)
        self.row.addWidget(self.at_btn)
        self.count = QSpinBox()
        self.count.setRange(1, 10)
        self.count.setPrefix("x")
        self.count.setToolTip("Number of clips per run (all go to the history)")
        self.count.setFixedWidth(58)
        self.count.valueChanged.connect(lambda _=0: t())
        self.row.addWidget(self.count)
        self.draft_btn = QPushButton("Draft")
        self.draft_btn.setToolTip("Test the prompt cheaply: runs this card at the lowest resolution (480p where the model has it)")
        self.draft_btn.clicked.connect(lambda: self.run_at("draft"))
        self.row.addWidget(self.draft_btn)
        self.final_btn = QPushButton("Final")
        self.kling_drafts = {}
        self.final_btn.clicked.connect(lambda: self.run_at("final"))
        self.row.addWidget(self.final_btn)
        import film_studio
        studio = QPushButton("Studio")
        studio.setToolTip("Camera presets, architecture, storyboard and Comfy queue")
        studio.clicked.connect(lambda: film_studio.show(self.canvas, card=self))
        self.row.addWidget(studio)
        self.use = combo(self.USES, t)
        self.use.setToolTip("How the connected pictures are used")
        self.ratio = combo(self.RATIOS, t)
        self.dur = combo([x + " s" for x in self.DURS], t)
        self.res = combo(self.RESS, t)
        self.dur.setCurrentIndex(1)
        self.sound = QCheckBox("Sound")
        self.sound.setToolTip("Let the model make sound too (costs more on some models)")
        self.sound.toggled.connect(lambda _=False: t())
        import video_workflows as _VW
        self.qual = combo(list(_VW.QUALITIES), t)
        self.qual.setToolTip("Quality (models on this computer). Fast: speed LoRA (MiniMax H3: 8 steps, steady motion; others with sparse attention). Balanced: twice the steps, full attention, sharper references. Best: full steps without the speed LoRA, best detail (Wan and LTX skip near-identical steps with EasyCache to save time).")
        self.qual.setVisible(False)
        r2_ = row2(self, [self.use, self.ratio, self.dur, self.res, self.qual, self.sound])
        self.vbox.insertWidget(1, polish.heading("Clip"))
        self.add_sound_row()
        self.vbox.insertWidget(self.vbox.count() - 2, polish.heading("Preview sound"))   # just above the sound row, which sits above the status line
        # models on this computer: an extra LoRA and the number of steps
        self.lrow = QWidget()                     # models on this computer: steps, and up to 6 LoRAs added on the card (not inside the model)
        lv = QVBoxLayout(self.lrow)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(4)
        top = QHBoxLayout()
        self.add_lora_btn = QPushButton("+ Add LoRA")
        self.add_lora_btn.setToolTip("Add a LoRA (speed, style, camera, look). Up to 6. They are added for this card only, not inside the model.")
        self.add_lora_btn.clicked.connect(lambda: (self.add_lora_row(), t()))
        self.steps = QSpinBox()
        self.steps.setRange(0, 100)
        self.steps.setPrefix("Steps ")
        self.steps.setSpecialValueText("Steps auto")
        self.steps.setFixedWidth(110)
        self.steps.setToolTip("Number of steps. Auto follows the quality choice; more steps give more detail and take longer.")
        self.steps.valueChanged.connect(lambda _=0: t())
        self.find_lora_btn = QPushButton("Find my LoRAs...")
        self.find_lora_btn.setToolTip("Point to the folder where your LoRAs already are (for example your ComfyUI folder). They then show in every LoRA list.")
        self.find_lora_btn.clicked.connect(self.find_loras)
        top.addWidget(self.add_lora_btn)
        top.addWidget(self.find_lora_btn)
        top.addStretch(1)
        top.addWidget(self.steps)
        self.adv = QWidget()                     # expert options (steps, LoRAs) fold away behind "More options"
        av = QVBoxLayout(self.adv)
        av.setContentsMargins(0, 0, 0, 0)
        av.setSpacing(4)
        av.addLayout(top)
        self.more_btn = QPushButton("More options  +")
        self.more_btn.setFlat(True)
        self.more_btn.setToolTip("Steps and LoRAs. The defaults are good for most clips.")
        self.more_btn.setStyleSheet("text-align:left;padding:2px 4px;")
        self._more = False
        self.more_btn.clicked.connect(self._toggle_more)
        lv.addWidget(self.more_btn)
        lv.addWidget(self.adv)
        self.h3row = QWidget()                    # MiniMax H3 only: plain words become an H3 prompt, and a camera taken from another clip
        hr = QHBoxLayout(self.h3row)
        hr.setContentsMargins(0, 0, 0, 0)
        self.h3fmt = QCheckBox("Write my words in MiniMax format")
        self.h3fmt.setToolTip("Type what you want in plain words. The writing assistant turns it into the prompt format MiniMax H3 reads (shots, camera moves, sound, references). Needs the writing assistant (Models > Voice and assistant). A prompt you already wrote in that format is sent as it is.")
        self.h3fmt.setChecked(True)
        self.camref = QCheckBox("Camera from the connected video (same length)")
        self.camref.setToolTip("Connect the old animation (video) and the new still picture. The new clip uses the picture as its first frame and follows the camera movement of the video, for the same length. Nothing else from the video is used (not its season, colours or people).")
        for cb_ in (self.h3fmt, self.camref):
            cb_.toggled.connect(lambda _=False: t())
            hr.addWidget(cb_)
        hr.addStretch(1)
        lv.insertWidget(0, self.h3row)           # the MiniMax choices come first: they are the ones people need
        lv.insertWidget(0, polish.heading("Model options"))
        self.h3row.setVisible(False)
        self.lora_box = QVBoxLayout()
        self.lora_box.setSpacing(4)
        av.addLayout(self.lora_box)
        self.adv.setVisible(False)
        self.lora_rows = []
        self._lora_model = None
        self._lora_touch = t
        self.vbox.insertWidget(3, self.lrow)
        self.lrow.setVisible(False)
        self.model.currentTextChanged.connect(lambda _=None: self.sync_opts())
        self.use.currentIndexChanged.connect(lambda _=0: self.update())
        self.w = 540                                      # wider than a picture node: the options of a video model need room
        import node_mark
        node_mark.add_preset_button(self)                 # prompt builder and the microphone
        self.fit_panel()
        self.MIN_W = 540
        self.MIN_H = self.PANEL_H + 120
        self.gw.resize(self.w, self.PANEL_H)
        self.prepareGeometryChange()

    caps = (4, 3, 3)

    def port_enabled(self, t):
        """Which input ports this model uses (pictures, videos, audio depend on the model)."""
        mi, mv, ma = self.caps
        sp = cloud_client.VIDEO_MODELS.get(self.model.currentText()) or {}
        if sp.get("text_only"):
            return t == "text"
        return {"text": True, "image": True, "video": mv > 0, "audio": ma > 0}.get(t, True)

    def inputs_changed(self):
        """Connecting a video, a sound or more than two pictures switches to the References mode by itself."""
        ins = self.canvas.inputs_of(self)
        if self.use.model().item(2).isEnabled() and self.use.currentIndex() != 2 and (any(x.out_type in ("video", "audio") for x in ins) or sum(x.out_type == "image" for x in ins) > 2):
            self.use.setCurrentIndex(2)
        super().inputs_changed()

    def sync_opts(self, want=None):
        """Ratio, length and quality choices of the chosen model (every model offers different ones)."""
        sp = cloud_client.VIDEO_MODELS.get(self.model.currentText())
        if not sp and self.is_local():
            import video_workflows as _VW
            w0 = self.canvas.win.workflow_by_name(self.model.currentText()) or {}
            sp = dict(ratios=["16:9", "9:16", "1:1", "4:3", "3:4"], durs=_VW.local_durations(w0.get("wf") or {}), ress=["480p", "720p", "1080p"], text_only=False, local=True)
        if not sp:
            return
        want = want or {}
        for cb, items, key in ((self.ratio, list(sp["ratios"]), "ratio"), (self.dur, ["%d s" % d for d in sp["durs"]], "dur"), (self.res, list(sp["ress"]), "res")):
            cur = want.get(key) or cb.currentText()
            cb.blockSignals(True)
            cb.clear()
            cb.addItems(items or ["auto"])
            cb.setEnabled(bool(items))
            i = cb.findText(cur)
            if i < 0 and key == "dur":
                i = cb.findText("5 s")
            cb.setCurrentIndex(i if i >= 0 else 0)
            cb.blockSignals(False)
        if sp.get("local"):
            import video_workflows as _VW
            w_ = self.canvas.win.workflow_by_name(self.model.currentText()) or {}
            mi, mv, ma = _VW.local_caps(w_.get("wf") or {})
        else:
            mi, mv, ma = cloud_client.ref_caps(sp)
        self.caps = (mi, mv, ma)
        self.update()
        self.final_btn.setToolTip("Convert the selected 480p draft to 1080p within 14 days on the same Comfy account."
                                  if sp.get("id") == cloud_client.KLING_PREVIEW else
                                  "Run the prompt and pictures again at the best resolution up to 1080p.")
        self.use.setVisible(not sp.get("text_only"))
        self.use.setEnabled(not sp.get("text_only"))
        self.sound.setVisible(not sp.get("local") and bool(sp.get("audio") or sp.get("sound") or sp.get("fam") in ("kling", "veo", "ltx", "pixverse")))
        self.qual.setVisible(bool(sp.get("local")))
        self.set_local_row(bool(sp.get("local")))
        tip = "This model works from the prompt only." if sp.get("text_only") else "How the connected media are used. References: up to %d pictures, %d videos, %d audio files." % (mi, mv, ma)
        if sp.get("id") == cloud_client.KLING_PREVIEW:
            tip = "Kling 4.5 Preview takes a start frame, a start and end frame, or up to 9 reference pictures. Name a connected picture in the prompt with @."
        for index, flag in ((1, "frames"), (2, "refs")):
            enabled = sp.get("fam") != "kling_contents" or sp[flag]
            if index == 2 and not any(self.caps):
                enabled = False
            self.use.model().item(index).setEnabled(enabled)
            if not enabled and self.use.currentIndex() == index:
                self.use.setCurrentIndex(0)
        self.use.setToolTip(tip)

    MAX_LORAS = 6

    def add_lora_row(self, name="", weight=1.0):
        """One LoRA slot: pick from your LoRAs, set the strength, x to take it off."""
        if len(self.lora_rows) >= self.MAX_LORAS:
            return
        import my_models
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 0, 0, 0)
        cb = QComboBox()
        from node_canvas import narrow_combo
        narrow_combo(cb)
        cb.setToolTip("LoRA")
        cb.currentTextChanged.connect(lambda t, cb=cb: cb.setToolTip(t))
        cb.addItem("(choose a LoRA)")
        cb.addItems(my_models.lora_files())
        if name and cb.findText(name) < 0:
            cb.addItem(name)
        if name:
            cb.setCurrentText(name)
        sp = QDoubleSpinBox()
        sp.setRange(-2.0, 3.0)
        sp.setSingleStep(0.05)
        sp.setValue(float(weight))
        sp.setFixedWidth(72)
        sp.setToolTip("Strength")
        x = QPushButton("x")
        x.setFixedWidth(30)
        x.setToolTip("Take this LoRA off")
        h.addWidget(cb, 1)
        h.addWidget(sp)
        h.addWidget(x)
        row = (w, cb, sp)
        cb.currentIndexChanged.connect(lambda _=0: self._lora_touch())
        sp.valueChanged.connect(lambda _=0: self._lora_touch())
        x.clicked.connect(lambda _=False, r=row: self.remove_lora_row(r))
        self.lora_box.addWidget(w)
        self.lora_rows.append(row)
        import card_fx
        card_fx.install(w)
        self.add_lora_btn.setEnabled(len(self.lora_rows) < self.MAX_LORAS)
        self.set_local_row(True)

    def find_loras(self):
        import my_models
        d = my_models.find_lora_folder(self.canvas.win)
        if not d:
            return
        names = my_models.lora_files()
        for _w, cb, _s in self.lora_rows:               # every LoRA list on this card gets the new ones
            keep = cb.currentText()
            cb.blockSignals(True)
            cb.clear()
            cb.addItem("(choose a LoRA)")
            cb.addItems(names)
            i = cb.findText(keep)
            cb.setCurrentIndex(i if i >= 0 else 0)
            cb.blockSignals(False)
        if not self.lora_rows:
            self.add_lora_row()
        self.status.setText("Found %d LoRAs. Folder added: %s" % (len(names), d))

    def remove_lora_row(self, row):
        if row in self.lora_rows:
            self.lora_rows.remove(row)
            row[0].setParent(None)
            row[0].deleteLater()
        self.add_lora_btn.setEnabled(True)
        self.set_local_row(True)
        self._lora_touch()

    def clear_lora_rows(self):
        for r in list(self.lora_rows):
            r[0].setParent(None)
            r[0].deleteLater()
        self.lora_rows = []
        self.add_lora_btn.setEnabled(True)

    def set_local_row(self, on):
        """Shows the steps / LoRA area for models on this computer and makes the card taller or shorter to fit it."""
        if on:
            name = self.model.currentText()
            if name and name != self._lora_model:
                # a newly chosen model: its suggested LoRAs (speed LoRA and the ones that came with it) go on the card, ready to change
                import video_workflows as VW
                changed = self._lora_model is not None
                self._lora_model = name
                if changed or not self.lora_rows:
                    self.clear_lora_rows()
                    w_ = self.canvas.win.workflow_by_name(name) or {}
                    for nm in VW.suggested_loras(w_.get("wf") or {})[:self.MAX_LORAS]:
                        self.add_lora_row(nm, 1.0)
        h3 = bool(on and self._is_h3())
        self.h3row.setVisible(h3)
        self.adv.setVisible(bool(on and self._more))
        self.more_btn.setVisible(bool(on))
        k_ = len(self.lora_rows)
        self.more_btn.setText(("Fewer options  -" if self._more else "More options  +") + (("   (%d LoRA%s on)" % (k_, "" if k_ == 1 else "s")) if k_ and not self._more else ""))
        shown = self.lrow.isVisible()
        self.lrow.setVisible(on)
        self.gw.layout().activate()
        want = self.gw.layout().minimumSize().height() + 4       # the panel is as tall as its rows need: nothing is squeezed or cut off
        if shown == on and self.PANEL_H == want:
            return
        grow = want - self.PANEL_H                       # the card grows with its panel, so the picture keeps its size
        self.PANEL_H = want
        self.MIN_H = self.PANEL_H + 120
        self.prepareGeometryChange()
        self.h = max(self.h + grow, self.MIN_H)
        self.on_resize()
        self.update()

    def local_extras(self):
        """(steps, [(lora, strength)]) chosen on the card for a model on this computer."""
        return self.steps.value(), [(cb.currentText(), sp.value()) for _w, cb, sp in self.lora_rows if cb.currentIndex() > 0]

    def _toggle_more(self):
        self._more = not self._more
        self.set_local_row(True)

    def _is_h3(self):
        w = self.canvas.win.workflow_by_name(self.model.currentText()) if self.model.count() else None
        return bool(w and w.get("video") and "MiniMaxH3" in json.dumps(w.get("wf") or {}))

    def is_local(self):
        w = self.canvas.win.workflow_by_name(self.model.currentText()) if self.model.count() else None
        return bool(w and w.get("video"))

    def run_at(self, which):
        """Draft: the lowest resolution the model offers. Final: the best one up to 1080p ("pro" for Kling's std / pro). Then the card runs."""
        sp = cloud_client.VIDEO_MODELS.get(self.model.currentText()) or {}
        if which == "final" and sp.get("id") == cloud_client.KLING_PREVIEW:
            if self.busy:
                return
            draft = self.kling_drafts.get(getattr(self, "path", None))
            if not draft or not draft.get("id"):
                self.status.setText("Select a saved Kling 4.5 draft in history or make a new 480p Draft.")
                return
            if time.time() >= draft.get("created", 0) + 14 * 86400:
                self.status.setText("This draft has expired. Make a new 480p Draft.")
                return
            from PySide6.QtWidgets import QMessageBox
            msg = ("Convert the selected %s-second draft to 1080p? Comfy charges the 1080p rate for the full clip. "
                   "This uses the original take and ignores changes to the prompt, inputs and count.") % draft["duration"]
            if QMessageBox.question(self.canvas, "Kling 4.5 Final", msg) == QMessageBox.StandardButton.Yes:
                self.canvas._stopped = False
                self.canvas._chain = []
                run_kling_final(self.canvas, self, draft)
            return
        items = [self.res.itemText(i) for i in range(self.res.count())]
        def px(x):
            d = "".join(ch for ch in x if ch.isdigit())
            return int(d) if d and "k" not in x.lower() else (9999 if x.lower() == "4k" else 0)
        num = [x for x in items if px(x)]
        if num:
            pool = sorted(num, key=px)
            pick = pool[0] if which == "draft" else ([x for x in pool if px(x) <= 1080] or pool)[-1]
        else:
            low = [x for x in items if x.lower() in ("std", "standard")]
            high = [x for x in items if x.lower() in ("pro",)]
            pick = (low or items[:1])[0] if which == "draft" else (high or items[-1:])[0] if items else ""
        i = self.res.findText(pick)
        if i >= 0:
            self.res.setCurrentIndex(i)
        self.canvas.run_or_stop(self)

    def empty_text(self):
        return "Write a prompt (and connect a start picture),\nthen press Generate video"

    def run_label(self):
        return "Generate video"

    def fill_models(self, names, keep=""):
        cur = cloud_models.current_name(keep or self.model.currentText(), list(cloud_client.VIDEO_MODELS) + list(names or []))
        self.model.blockSignals(True)
        brands.group_combo(self.model, list(cloud_client.VIDEO_MODELS), list(getattr(self.canvas.win, "local_video_names", lambda: [])()), cur)
        brands.mark_combo(self.model)
        self.model.setMaxVisibleItems(24)
        self.model.blockSignals(False)
        self.sync_opts()

    show_value = video_show
    paint_body = video_paint

    def extra_json(self):
        return dict(prompt=self.prompt.toPlainText(), model=self.model.currentText(), n=self.count.value(), use=self.use.currentIndex(),
                    kling_drafts={p: self.kling_drafts[p] for p in self.history if p in self.kling_drafts},
                    ratio_t=self.ratio.currentText(), dur_t=self.dur.currentText(), res_t=self.res.currentText(), sound=self.sound.isChecked(), qual=self.qual.currentIndex(),
                    loras=[[nm, w] for nm, w in self.local_extras()[1]], lora_model=self._lora_model, steps=self.steps.value(), prompt_h=self.prompt_h, prompt_pt=self.prompt_pt, h3fmt=self.h3fmt.isChecked(), camref=self.camref.isChecked(), vol=self.vol_sl.value(), muted=self.mute_btn.isChecked(), neg=self.neg.toPlainText())

    def load_extra(self, d):
        super().load_extra(d)
        self.vol_sl.setValue(int(d.get("vol", 90)))
        self.mute_btn.setChecked(bool(d.get("muted", False)))
        self.kling_drafts = dict(d.get("kling_drafts") or {})
        self.h3fmt.setChecked(bool(d.get("h3fmt", True)))
        self.camref.setChecked(bool(d.get("camref", False)))
        self.use.setCurrentIndex(int(d.get("use", 0)))
        self.sync_opts(dict(ratio=d.get("ratio_t"), dur=d.get("dur_t"), res=d.get("res_t")))
        self.sound.setChecked(bool(d.get("sound", False)))
        self.qual.setCurrentIndex(int(d.get("qual", 0)))
        saved = d.get("loras") or ([[d["lora"], d.get("lora_w", 1.0)]] if d.get("lora") else [])
        if saved or d.get("lora_model"):
            self.clear_lora_rows()
            self._lora_model = d.get("lora_model") or self.model.currentText()
            for nm, w in saved[:self.MAX_LORAS]:
                self.add_lora_row(nm, w)
        self.steps.setValue(int(d.get("steps", 0)))


def save_clip(canvas, vid, lastb):
    p = new_video_path(canvas)
    with open(p, "wb") as f:
        f.write(vid)
    ok = False
    if lastb:
        img = QImage.fromData(lastb)
        ok = (not img.isNull()) and img.save(os.path.splitext(p)[0] + ".png", "PNG")
    if not ok:
        make_poster(p)
    return p


def run_local_video(c, g, w):
    """A video model on this computer, through ComfyUI (a workflow in Models > My models)."""
    import mot_studio_render as M
    import video_workflows as VW
    from comfy_client import ComfyClient, ComfyError, fill_workflow
    import prompt_tools
    neg_txt = prompt_tools.neg_of(g)                         # read here, on the window thread
    texts, lists, pics = c._gather(g)
    own = g.prompt.toPlainText().strip()
    import studio_review
    base = studio_review.guided(c,g,"\n".join(texts + ([own] if own else [])))
    wf_text = json.dumps(w["wf"])
    qual = g.qual.currentText() if hasattr(g, "qual") else "Low"
    is_ref = "MiniMaxH3ReferenceToVideo" in wf_text
    needs_pic = "{{image}}" in wf_text and not is_ref
    ordered = c._mentioned_first(pics, own)
    ref_vids = videos_in(c, g)[:3] if is_ref else []
    ref_auds = audios_in(c, g)[:3] if is_ref else []
    ref_pics = ordered[:9] if is_ref else []
    h3 = "MiniMaxH3" in wf_text and hasattr(g, "h3fmt")
    camref = bool(h3 and is_ref and g.camref.isChecked())
    if camref:
        if not ref_vids or not ref_pics:
            g.status.setText("Camera from a video: connect the old animation (a video) and the new still picture.")
            return False
        ref_vids = ref_vids[:1]                              # one video gives the camera; the picture is the first frame
    if is_ref:
        base = VW.tag_prompt(base, ref_pics, ref_vids, ref_auds)
    if needs_pic and not ordered:
        g.status.setText("This model starts from a picture: connect one.")
        return False
    if not base and not lists and not camref:
        g.status.setText("Write a prompt first (or connect a Text node).")
        return False
    st = VW.video_settings(w["wf"])
    wd, ht = VW.sizes(g.ratio.currentText(), g.res.currentText(), st["grid"])
    secs_sel = float(g.dur.currentText().split()[0])
    if camref:                                               # the new clip is as long as the camera clip
        try:
            import node_vedit
            secs_sel = max(1.0, min(15.0, float(node_vedit._clip_info(ref_vids[0].path)[0] or secs_sel)))
        except Exception:
            pass
    frames = VW.frames_for(secs_sel, st["fps"], st["step"], st.get("offset", 1))
    use_fmt = bool(h3 and g.h3fmt.isChecked() and base.strip())
    wkey = None
    if use_fmt:
        import h3_prompt
        if h3_prompt.already_formatted(base):
            use_fmt = False                                  # already in MiniMax format: send it as it is
        else:
            import ai_ui
            import local_ai
            wkey = ai_ui.llm_key_local()
            if not local_ai.llm_ready(wkey) and not ai_ui.ensure_llm(c.window(), c.win):
                use_fmt, wkey = False, None
                g.status.setText("Writing assistant not installed: your words are sent as they are.")
    h3_mode = None
    if h3 and (use_fmt or camref):
        import h3_prompt
        h3_mode = h3_prompt.mode_for(is_ref, len(ref_pics), len(ref_vids), len(ref_auds), camref, needs_pic)
    import h3_quality as hq
    def picture(path):
        if h3:
            return hq.reference(path,wd,ht,len(ref_pics) if is_ref else 1)
        return c._png_of(path)[0]
    items = [it for it in (lists[0] if lists else [""]) for _ in range(g.count.value())]
    url, folder = M.comfy_target()

    def work(prog):
        png = picture(ordered[0].path) if (needs_pic and ordered) else None
        prompt_text = base
        if h3_mode:
            import h3_prompt
            real_secs = max(1.0, (frames - st.get("offset", 1)) / float(st["fps"]))
            counts = (len(ref_pics) if h3_mode == "ref" else (1 if h3_mode == "image" else 0), len(ref_vids), len(ref_auds))
            try:
                if not use_fmt:
                    raise RuntimeError("plain")
                import local_ai
                prog("Writing the prompt in MiniMax format...")
                imgs = []
                for pn in (ref_pics or ordered)[:2]:                  # the writer looks at the connected pictures (small JPEGs), so the prompt is about what is really in them
                    try:
                        im = QImage.fromData(c._png_of(pn.path)[0])
                        if im.width() > 768 or im.height() > 768:
                            im = im.scaled(768, 768, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                        ba, bf = QByteArray(), QBuffer()
                        bf.setBuffer(ba)
                        bf.open(QIODevice.OpenModeFlag.WriteOnly)
                        im.save(bf, "JPEG", 88)
                        bf.close()
                        imgs.append(bytes(ba))
                    except Exception:
                        pass
                prompt_text = h3_prompt.write(local_ai.Llm.chat, wkey, base, real_secs, h3_mode, counts[0], counts[1], counts[2], camref, prog, imgs)
                local_ai.Llm.stop()                              # gives the graphics card back before the video model loads
            except Exception as ex:
                if str(ex) != "plain":
                    prog("Could not write the MiniMax prompt (%s): using a plain version." % str(ex)[:70])
                prompt_text = h3_prompt.build(h3_mode, {"SHOTS": base}, real_secs, counts[0], counts[1], counts[2], camref)
            import prompt_tools
            prompt_text = prompt_tools.add_to_prompt(prompt_text, neg_txt, True)      # the negative prompt: "Avoid showing: ..." inside the description
            g.last_prompt = prompt_text
            g.prompt.setToolTip("Prompt sent to MiniMax for the last clip:\n\n" + prompt_text)
        if h3:
            import h3_profiles
            prompt_text = h3_profiles.guided(prompt_text)
            g.last_prompt = prompt_text
        import tela_engine as TE
        if "MiniMaxH3" in wf_text:
            if TE.enabled():
                prog("Engine: Tela")
            elif TE.installed():
                prog("Engine: ComfyUI (Tela is installed but switched off: tick it on the Models page)")
            elif M.SETTINGS.get("tela_on"):
                prog("Engine: ComfyUI (Tela is ticked but not installed: press Check Tela on the Models page)")
            else:
                prog("Engine: ComfyUI (the Tela engine is off: Models page)")
        if "MiniMaxH3" in wf_text and not TE.enabled():
            import model_kits
            if model_kits.ensure_preview_decoder(prog):     # the small H3 preview decoder (taeh3), downloaded once; the engine restarts to see it
                M.restart_engine_later()
                msg_p = M.ensure_comfy(url, folder)                          # the engine is back up, with the preview decoder
                if msg_p:
                    raise RuntimeError(msg_p)
        st_, lo_ = g.local_extras() if hasattr(g, "local_extras") else (0, [])
        TE.use_card(lo_, st_)
        if h3 and TE.enabled():                                       # the optional Tela engine (Models page); any trouble falls back to ComfyUI below
            why = TE.can_do(camref, lo_, st_, h3_mode)
            if why:
                import model_kits
                if model_kits.ensure_preview_decoder(prog):
                    M.restart_engine_later()
                prog("Tela skipped (%s): using ComfyUI." % why)
            else:
                try:
                    tela_done = []
                    stamp_t = int(time.time())
                    tmpd = tempfile.mkdtemp(prefix="telaref_")
                    refs_t, first_t = [], ""

                    def dump(data, nm):
                        fp = os.path.join(tmpd, nm)
                        open(fp, "wb").write(data)
                        return fp
                    if is_ref:
                        refs_t += [dump(picture(p_.path), "p%d.png" % k) for k, p_ in enumerate(ref_pics)]
                        refs_t += [vn.path for vn in ref_vids] + [an.path for an in ref_auds]
                    elif png:
                        first_t = dump(png, "first.png")
                    for i, it in enumerate(items):
                        if c._stopped:
                            break
                        tag = "" if len(items) == 1 else "Clip %d of %d: " % (i + 1, len(items))
                        txt = (prompt_text + ("\n" if prompt_text and it else "") + it).strip()
                        tw, th_ = wd, ht
                        if wd * ht > 1300 * 740 and not qual.lower().startswith(("best", "high")):     # 1080p and up: made at 540p, then enlarged (cost grows with pixels x frames)
                            tw, th_ = VW.sizes(g.ratio.currentText(), "540p", st["grid"])
                            prog(tag + "1080p: making it at 540p, then enlarging (much faster)...")
                        data = TE.render(txt, "", tw, th_, frames, random.randint(0, 2 ** 31 - 1), refs_t, first_t, folder, lambda s_, tag=tag: prog(tag + s_), lambda: c._stopped)
                        if (tw, th_) != (wd, ht):
                            prog(tag + "Enlarging to %dx%d..." % (wd, ht))
                            data = TE.enlarge(data, wd, ht)
                        tela_done.append((data, None))
                    return tela_done, ""
                except Exception as ex:
                    if c._stopped or str(ex) == "Stopped.":
                        raise
                    TE.stop_server()
                    prog("Tela could not make it (%s): using ComfyUI." % str(ex)[:140])
        prog("Starting the engine...")
        msg = M.ensure_comfy(url, folder)
        if msg:
            raise RuntimeError(msg)
        import model_kits
        wf_run = w["wf"]
        if "RenderStudio/" in wf_text:
            wf_run = VW.strip_loras(wf_run)                         # the LoRAs come from the card, never from inside the model
            if lo_:
                wf_run = VW.customize(wf_run, loras=lo_)
            wf_run = VW.quality(wf_run, qual, "rs_nospeed" not in wf_text)   # Fast / Balanced / Best (Best leaves speed LoRAs out)
            if st_:
                wf_run = VW.customize(wf_run, steps=st_)
        elif lo_ or st_:
            wf_run = VW.customize(wf_run, steps=st_, loras=lo_)
        res_t = g.res.currentText()
        if "RenderStudio/" in wf_text and "MiniMaxH3" in wf_text and res_t == "1080p" and not qual.lower().startswith(("best", "high")):
            lw, lh = VW.sizes(g.ratio.currentText(), "540p", st["grid"])         # made at half size, then enlarged in latent space and refined
            wf_run = VW.h3_upscale(wf_run, lw, lh, wd, ht)
            prog("1080p: making it at 540p, then enlarging (much faster)...")
        import engine as _eng
        _t = _eng.tier()
        if _t == "low" and res_t in ("1080p", "2K", "4K"):
            prog("Your graphics card has %.0f GB: %s may run out of memory. If it stops, use 720p or a shorter clip." % (_eng.vram_gb(), res_t))
        elif _t == "mid" and res_t in ("2K", "4K"):
            prog("%s on a %.0f GB card is heavy: if it runs out of memory, use 1080p (made at 540p and enlarged)." % (res_t, _eng.vram_gb()))
        if "RenderStudio/" in wf_text and not M.SETTINGS.get("one_gpu"):
            wf_run = VW.multigpu(wf_run, _eng.gpu_count())          # a second graphics card takes the text encoder and VAE (and shares the steps)
        wf_run = VW.anyflow(wf_run)
        missing = model_kits.ensure_files(wf_run, prog, lambda: c._stopped)        # text encoder, VAE, LoRAs... come by themselves
        if missing:
            raise RuntimeError("These files are missing and I do not know where to get them: %s. Put them in your models folder." % ", ".join(missing[:4]))
        wf_run = VW.sol_decode(wf_run)
        cl = ComfyClient(url)
        if is_ref:                     # MiniMax H3 reference: every connected picture, video and audio clip goes in (up to 9 / 3 / 3)
            prog("Sending the references...")
            stamp = int(time.time())
            names_i = [cl.upload("rs_ref_%d_%d.png" % (stamp, k), picture(p.path)) for k, p in enumerate(ref_pics)]
            names_v, names_a = [], []
            for k, vn in enumerate(ref_vids):
                tmp = tempfile.mkdtemp()
                dst = os.path.join(tmp, "v.mp4")
                run_ffmpeg(["-i", vn.path, "-t", "15", "-r", "24", "-c:v", "libx264", "-crf", "12", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", dst], 600)   # 24 fps, at most 15 s
                names_v.append((cl.upload("rs_ref_%d_v%d.mp4" % (stamp, k), open(dst, "rb").read()), has_audio(dst) is not False))
            for k, an in enumerate(ref_auds):
                names_a.append(cl.upload("rs_ref_%d_a%d%s" % (stamp, k, os.path.splitext(an.path)[1] or ".mp3"), open(an.path, "rb").read()))
            wf_run = VW.set_references(wf_run, names_i, names_v, names_a)
            if camref and names_i:                                   # the still picture is exactly the first frame
                wf_run = VW.h3_firstframe(wf_run, names_i[0]) or wf_run
        done = []
        for i, it in enumerate(items):
            if c._stopped:
                break
            tag = "" if len(items) == 1 else "Clip %d of %d: " % (i + 1, len(items))
            name = cl.upload("rs_vid_%d.png" % int(time.time()), png) if png else ""
            wfx = json.loads(json.dumps(fill_workflow(wf_run, dict(prompt=(prompt_text + ("\n" if prompt_text and it else "") + it).strip(), seed=random.randint(0, 2 ** 31 - 1), width=wd, height=ht,
                                                                    frames=frames, fps=st["fps"], image=name))))
            if not h3_mode and neg_txt:                      # a model with a real negative input gets the words there; otherwise they go into the prompt
                wfx, n_neg = prompt_tools.apply_negative(wfx, neg_txt)
                if not n_neg:
                    wfx = json.loads(json.dumps(fill_workflow(wf_run, dict(prompt=prompt_tools.add_to_prompt((prompt_text + ("\n" if prompt_text and it else "") + it).strip(), neg_txt), seed=random.randint(0, 2 ** 31 - 1), width=wd, height=ht,
                                                                            frames=frames, fps=st["fps"], image=name))))
            prog(tag + "Queued in ComfyUI...")
            g._live = None
            g._live_step = (0, 0)
            STAGE = {"UNETLoader": "Loading the video model (the first time takes a few minutes)", "CLIPLoader": "Loading the text encoder",
                     "MiniMaxH3ReferenceToVideo": "Reading the prompt and references", "MiniMaxH3ImageToVideo": "Reading the prompt and picture",
                     "VAELoader": "Loading the VAE", "VAEDecode": "Turning it into video frames", "VAEDecodeAudio": "Making the sound",
                     "MiniMaxH3LatentUpscaleWithModel": "Enlarging to full size", "CreateVideo": "Saving the clip", "SaveVideo": "Saving the clip",
                     "LoraLoaderModelOnly": "Adding the LoRAs", "LoadImage": "Loading the pictures", "LoadVideo": "Loading the reference videos"}
            g._stage = ""
            g._stage_t0, g._stage_name = None, ""
            ref_pass = [k for k, x in wfx.items() if x.get("class_type") == "SamplerCustomAdvanced"]

            def on_step(v, mx, wfx=wfx):
                if v == -1:                                      # a new part of the job started
                    ct = (wfx.get(mx) or {}).get("class_type", "")
                    if ct in ("SamplerCustomAdvanced", "KSampler", "KSamplerAdvanced"):
                        g._stage = "Refining at full size" if (len(ref_pass) > 1 and mx == ref_pass[-1]) else "Making the clip"
                    elif ct in STAGE:
                        g._stage = STAGE[ct]
                    return
                g._live_step = (v, mx)
            stop_watch = cl.watch_previews(lambda b: setattr(g, "_live", b), on_step)
            pid = cl.queue(wfx)

            def tick(s, tag=tag):
                if c._stopped:
                    cl.interrupt()
                    raise ComfyError("Stopped.")
                st_, mx_ = getattr(g, "_live_step", (0, 0))
                stage = getattr(g, "_stage", "") or "Making the clip"
                mm, ss = divmod(int(s), 60)
                show = mx_ and stage in ("Making the clip", "Refining at full size")
                left = ""
                if show and st_ >= 2:                            # time left from how long the steps took so far in this stage
                    t0 = getattr(g, "_stage_t0", None)
                    if t0 is None or getattr(g, "_stage_name", "") != stage:
                        g._stage_name, g._stage_t0, g._stage_s0 = stage, time.time(), st_
                    elif st_ > getattr(g, "_stage_s0", st_):
                        per = (time.time() - t0) / float(st_ - g._stage_s0)
                        rem = int(per * (mx_ - st_)) + (30 if stage == "Making the clip" and len(ref_pass) > 1 else 0)
                        left = "  -  about %s left" % ("%d min %02d s" % divmod(rem, 60) if rem >= 60 else "%d s" % max(5, rem))
                prog("%s%s...  %d:%02d%s%s" % (tag, stage, mm, ss, ("   step %d of %d" % (st_, mx_)) if show else "", left))
            try:
                info = cl.wait(pid, tick, timeout=3600, want="video")[0]
            finally:
                stop_watch()
                g._live = None
            data = cl.fetch_image(info)
            if not info["filename"].lower().endswith((".mp4", ".mov", ".webm")):     # an animated picture: turn it into a video
                tmp = tempfile.mkdtemp()
                src, dst = os.path.join(tmp, "in" + os.path.splitext(info["filename"])[1]), os.path.join(tmp, "out.mp4")
                open(src, "wb").write(data)
                run_ffmpeg(["-i", src, "-pix_fmt", "yuv420p", dst], 600)
                data = open(dst, "rb").read()
            done.append((data, None))
        return done, ""

    def checked(prog):
        results,notice = work(prog)
        if h3 and results and not c._stopped:
            try:
                with tempfile.TemporaryDirectory() as temp:
                    path = os.path.join(temp,"take.mp4")
                    soft = []
                    for i,(video,_) in enumerate(results,1):
                        with open(path,"wb") as file:
                            file.write(video)
                        if hq.soft_take(path):
                            soft.append(str(i))
                    if soft:
                        notice = "Possible soft focus on clip " + ", ".join(soft) + ". Inspect before export."
            except OSError:
                notice = "Softness check unavailable. Review the saved clip."
        return results,notice

    def got(res):
        for vid, lastb in res[0]:
            g.add_result(save_clip(c, vid, lastb))
    return local_call(c, g, checked, got, lambda res: "Stopped." if c._stopped else res[1] or "Done. Saved in Pictures > MOT Studio Render. Double-click to play.")


def run_kling_final(c, g, draft):
    import openrouter
    key = c.win.cloud_key()
    if not key or openrouter.is_sentinel(key):
        g.status.setText("Use the Comfy account that made this draft.")
        return False

    def work(prog):
        return cloud_client.kling_final(key, draft, prog, lambda: c._stopped)

    def got(vid):
        g.add_result(save_clip(c, vid, None))

    return local_call(c, g, work, got, "1080p final saved. The draft is still in history.")


def run_video(c, g):
    lw = c.win.workflow_by_name(g.model.currentText())
    if lw and lw.get("video"):
        return run_local_video(c, g, lw)
    key = c.win.cloud_key()
    if not key:
        g.status.setText("Add your Comfy API key under Cloud account first.")
        return False
    texts, lists, pics = c._gather(g)
    own = g.prompt.toPlainText().strip()
    ordered = c._mentioned_first(pics, own)
    for i, n in enumerate(ordered):
        own = re.sub(r"@" + re.escape(n.title.replace(" ", "_")) + r"\.?", "picture %d" % (i + 1), own, flags=re.I)
    import studio_review
    base = studio_review.guided(c,g,"\n".join(texts + ([own] if own else [])))
    if not base and not lists and not ordered:
        g.status.setText("Write a prompt first (or connect a start picture or a Text node).")
        return False
    import prompt_tools
    if base:
        base = prompt_tools.add_to_prompt(base, prompt_tools.neg_of(g))             # cloud video models have no negative input: "Avoid: ..." goes into the prompt
    use = g.use.currentIndex()
    sp = cloud_client.VIDEO_MODELS.get(g.model.currentText()) or {}
    mi, mv, ma = cloud_client.ref_caps(sp)
    pngs = [c._png_of(n.path)[0] for n in ordered[:10]]
    first = pngs[0] if pngs and use in (0, 1) else None
    last = pngs[1] if len(pngs) > 1 and use == 1 else None
    refs = pngs[:mi] if use == 2 else []
    vids = [open(n.path, "rb").read() for n in videos_in(c, g)[:mv]] if use == 2 else []
    auds = [open(n.path, "rb").read() for n in audios_in(c, g)[:ma]] if use == 2 else []
    sound = g.sound.isChecked()
    if not base and not lists and not ordered and not vids and not auds:
        g.status.setText("Write a prompt first (or connect a start picture or a Text node).")
        return False
    items = [it for it in (lists[0] if lists else [""]) for _ in range(g.count.value())]
    model, ratio, res, dur = g.model.currentText(), g.ratio.currentText(), g.res.currentText(), int(g.dur.currentText().split()[0])
    import happywan_prompt as HWP
    hw_key = None
    if HWP.is_target(sp):                                      # HappyWan: your plain words are always turned into the HappyWan prompt (the engine), behind the scenes
        import ai_ui
        import local_ai
        hw_key = ai_ui.llm_key()
        if not local_ai.llm_ready(hw_key) and not ai_ui.ensure_llm(c.window(), c.win):
            hw_key = None
            g.status.setText("Writing assistant not installed: your words are sent as they are.")
    hw_pics = [n.path for n in ordered[:4]]
    hw_mode = "ref" if refs else ("start" if first is not None else "text")

    def hw_write(text, prog):
        """One HappyWan prompt from plain words; any trouble sends the words as typed."""
        if not hw_key or not text.strip() or HWP.already_formatted(text):
            return text
        try:
            import local_ai
            prog("Writing the HappyWan prompt...")
            imgs = []
            for pth in hw_pics:                                    # the writer looks at the connected pictures (small JPEGs)
                try:
                    im = QImage.fromData(c._png_of(pth)[0])
                    if im.width() > 768 or im.height() > 768:
                        im = im.scaled(768, 768, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                    ba, bf = QByteArray(), QBuffer()
                    bf.setBuffer(ba)
                    bf.open(QIODevice.OpenModeFlag.WriteOnly)
                    im.save(bf, "JPEG", 88)
                    bf.close()
                    imgs.append(bytes(ba))
                except Exception:
                    pass
            out = HWP.write(local_ai.Llm.chat, hw_key, text, dur, hw_mode, len(refs), prog, imgs)
            if not str(hw_key).startswith("cloud:"):
                local_ai.Llm.stop()                                # gives the graphics card back
            g.last_prompt = out
            g.prompt.setToolTip("HappyWan prompt sent for the last clip:\n\n" + out)
            return out
        except Exception as ex:
            prog("Could not write the HappyWan prompt (%s): your words are sent as typed." % str(ex)[:80])
            return text

    def work(prog):
        done, err = [], ""
        for i, it in enumerate(items):
            if c._stopped:
                break
            tag = "" if len(items) == 1 else "Clip %d of %d: " % (i + 1, len(items))
            try:
                draft = {}
                vid, lastb = cloud_client.video(key, model, hw_write((base + ("\n" if base and it else "") + it).strip(), lambda s, tag=tag: prog(tag + s)), first, last, refs, dur, ratio, res,
                                                lambda s, tag=tag: prog(tag + s), lambda: c._stopped, vids, auds, sound, draft_info=draft)
            except Exception as ex:
                err = str(ex)
                if "max_length" in err and "image" in err:           # the cloud limits the length of the picture text: it was shrunk, but still too long
                    err += " (This model takes only small pictures or web links for references.)"
                break
            done.append((vid, lastb, draft))
        return done, err

    silent = []

    def got(res):
        for vid, lastb, draft in res[0]:
            p = save_clip(c, vid, lastb)
            if draft:
                g.kling_drafts[p] = draft
            g.add_result(p)
            if sound and has_audio(p) is False:
                silent.append(p)

    def text(res):
        if silent and not res[1]:
            sp_ = cloud_client.VIDEO_MODELS.get(model) or {}
            why = "The program asked the cloud for sound, and the cloud left it out." if (sp_.get("sound") or sp_.get("audio") or sp_.get("fam") != "auto") else \
                "The cloud's settings for this model show no sound option, so the program could not ask for it."
            return "Done, but this clip has no sound track although Sound is ticked. " + why + " Saved in Pictures > MOT Studio Render."
        if res[1].startswith("REMOVE:"):
            cloud_client.VIDEO_MODELS.pop(model, None)
            c.win.refresh_workflows()
            return res[1][7:]
        if res[1] and res[1] != "Stopped.":
            return "Finished %d clip(s), then: %s" % (len(res[0]), res[1])
        return "Stopped." if c._stopped else "Done. Saved in Pictures > MOT Studio Render. Double-click to play."
    return local_call(c, g, work, got, text)


class CombineNode(GenNode):
    """Video Combiner: several clips in one order become one video (joined with ffmpeg on this computer)."""
    kind = "combine"
    out_type = "video"
    in_types = ("video",)
    is_video = True
    PANEL_H = 150

    def build_panel(self):
        self.prompt.hide()
        self.model.hide()
        self.order = []
        self._saved = []
        self.clips = QListWidget()
        self.clips.setFixedHeight(58)
        up, dn = QPushButton("▲"), QPushButton("▼")
        for b in (up, dn):
            b.setFixedWidth(34)
        up.clicked.connect(lambda: self._move(-1))
        dn.clicked.connect(lambda: self._move(1))
        self.vbox.insertWidget(1, self.clips)
        self.row.insertWidget(0, up)
        self.row.insertWidget(1, dn)
        self.row.addStretch(1)

    def empty_text(self):
        return "Connect two or more videos, put them in order,\nthen press Combine"

    def run_label(self):
        return "Combine"

    fill_models = lambda self, names, keep="": None             # noqa: E731

    show_value = video_show
    paint_body = video_paint

    def inputs_changed(self):
        ins = [x for x in self.canvas.inputs_of(self) if x.out_type == "video"]
        by = {x.nid: x for x in ins}
        base = [i for i in self._saved if i in by]                  # the saved order wins, even while the wires are still being re-made on load
        base += [i for i in self.order if i in by and i not in base]
        self.order = base + [x.nid for x in ins if x.nid not in base]
        self._fill()

    def _fill(self, sel=-1):
        by = {x.nid: x for x in self.canvas.inputs_of(self)}
        self.clips.clear()
        for i, nid in enumerate(self.order):
            if nid in by:
                self.clips.addItem("%d.  %s" % (i + 1, by[nid].title))
        if 0 <= sel < self.clips.count():
            self.clips.setCurrentRow(sel)

    def _move(self, d):
        r = self.clips.currentRow()
        j = r + d
        if r < 0 or not (0 <= j < len(self.order)):
            return
        self.order[r], self.order[j] = self.order[j], self.order[r]
        self._saved = list(self.order)
        self._fill(j)
        self.canvas.touch()

    def extra_json(self):
        return dict(order=list(self.order))

    def load_extra(self, d):
        self._saved = list(d.get("order", []))
        self.order = list(self._saved)


def run_combine(c, g):
    by = {x.nid: x for x in videos_in(c, g)}
    clips = [by[i].path for i in g.order if i in by]
    if len(clips) < 2:
        g.status.setText("Connect at least two videos first.")
        return False
    if not ffmpeg_exe():
        g.status.setText("The video tool (ffmpeg) is missing from this install.")
        return False
    out = new_video_path(c, "combined")

    def work(prog):
        prog("Joining %d clips..." % len(clips))
        w, h = video_size(clips[0])
        w, h = w - w % 2, h - h % 2
        ins = []
        for p in clips:
            ins += ["-i", p]
        v = "".join("[%d:v]scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24,format=yuv420p[v%d];" % (i, w, h, w, h, i) for i in range(len(clips)))
        a = "".join("[%d:a]aresample=44100,aformat=channel_layouts=stereo[a%d];" % (i, i) for i in range(len(clips)))
        outs = ["-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p", out]
        try:                                                # with sound when every clip has it, else picture only
            run_ffmpeg(ins + ["-filter_complex", v + a + "".join("[v%d][a%d]" % (i, i) for i in range(len(clips))) + "concat=n=%d:v=1:a=1[v][a]" % len(clips),
                              "-map", "[v]", "-map", "[a]", "-c:a", "aac"] + outs)
        except RuntimeError:
            run_ffmpeg(ins + ["-filter_complex", v + "".join("[v%d]" % i for i in range(len(clips))) + "concat=n=%d:v=1:a=0[v]" % len(clips), "-map", "[v]"] + outs)
        make_poster(out)
        return out
    return local_call(c, g, work, g.add_result, "Done. Double-click to play.")


class VideoUpscaleNode(GenNode):
    """Video Upscaler: bigger and optionally smoother. Runs on this computer (ffmpeg)."""
    kind = "vupscale"
    out_type = "video"
    in_types = ("video",)
    single_input = True
    is_video = True
    PANEL_H = 108
    SIDE_W = 430

    def show_value(self, v):
        self.prev_on = False                                     # a finished clip replaces the live preview
        video_show(self, v)

    def paint_body(self, p, ir, c):
        video_paint(self, p, ir, c)
        if getattr(self, "prev_on", False) and self.pix is not None:
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            r = QRectF(ir.x() + 10, ir.y() + 10, 250, 22)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(20, 18, 14, 210))
            p.drawRoundedRect(r, 11, 11)
            p.setPen(QColor(_palette.theme_qss("#e0cf94")))
            f = QFont(p.font())
            f.setPixelSize(11)
            f.setBold(True)
            p.setFont(f)
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, "LIVE PREVIEW  %s  (one frame)" % getattr(self, "prev_size", ""))
            p.restore()

    def build_panel(self):
        t = self.canvas.touch
        self.prompt.hide()
        self.model.hide()
        self.target = combo(["1080p", "1440p", "2160p (4K)", "720p"], t)
        import video_enhance as VE
        self.mode = combo(VE.ENGINES, t)
        self.mode.setToolTip("Smooth and Sharpen are built in. RTX Super Resolution uses your own copy of Visual Enhancer (VE_CLI.exe) and an NVIDIA RTX card; if it is missing or fails, the built-in upscaler runs instead.")
        self.ve_btn = QPushButton("Find Visual Enhancer...")
        self.ve_btn.setToolTip("Pick VE_CLI.exe from your Visual Enhancer folder (once). Not bundled: download it yourself from github.com/Merserk/dlss5-visual-enhancer.")
        self.ve_btn.clicked.connect(lambda: pick_ve_cli(self))
        self.ve = {}
        self.ve_set = QPushButton("Controls")
        self.ve_set.setCheckable(True)
        self.ve_set.setChecked(True)
        self.ve_set.setToolTip("Show or hide the Enhancer controls beside the card (upscaler engine, neural rendering, sharpen, film grain, frame generation). The picture above updates as you move them.")
        self.prev_on = False
        self.build_side()
        self.ve_set.toggled.connect(lambda on: (self.side.setVisible(on), self.canvas.touch()))
        self.target.currentIndexChanged.connect(lambda _=0: self.live.ask())
        self.mode.currentIndexChanged.connect(lambda _=0: self.live.ask())
        self.fps = QCheckBox("60 fps")
        self.fps.setToolTip("FPS boost: adds in-between frames (slower)")
        self.fps.toggled.connect(lambda _=False: t())
        self.row.insertWidget(0, self.target)
        self.row.insertWidget(1, self.mode, 1)
        self.row.insertWidget(2, self.ve_btn)
        self.row.insertWidget(3, self.ve_set)
        self.row.insertWidget(4, self.fps)

    def build_side(self):
        """The Enhancer controls, docked to the right of the card (the area beside it on the canvas). Every control that moves asks for a new live preview."""
        import ve_live
        import ve_panel
        from PySide6.QtWidgets import QGraphicsProxyWidget
        self.live = ve_live.Live(self)
        root = QWidget()
        root.setObjectName("vepanel")
        root.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        root.setStyleSheet(_palette.theme_qss(ve_panel.STYLE.replace("QDialog{background:#121110;}", "") + "#vepanel{background:#161410;border:1px solid #3a352b;border-radius:10px;}"))
        v = QVBoxLayout(root)
        v.setContentsMargins(10, 10, 10, 10)
        v.addWidget(QLabel(_palette.theme_qss("<b style='color:#b39a55;font-size:14px;'>Visual Enhancer</b>  <span style='color:#8a8f98;'>the picture on the left follows these controls</span>")))
        row = QHBoxLayout()
        cmp_ = QPushButton("Show original")
        cmp_.setCheckable(True)
        cmp_.setToolTip("Hold the original frame in the player to compare. Untick to see the preview again.")
        vb = QPushButton("Preview with Visual Enhancer")
        vb.setToolTip("Runs neural rendering and the upscaler of Visual Enhancer on the preview frame too (a few seconds). Size, sharpen and grain are always live.")
        row.addWidget(cmp_)
        row.addWidget(vb, 1)
        v.addLayout(row)
        body, _collect = ve_panel.make_body(self, lambda: (self.canvas.touch(), self.live.ask() if not cmp_.isChecked() else None))
        v.addWidget(body, 1)
        note = QLabel("Live: size, sharpen, grain. Needs the Upscale button: neural rendering, upscaler engine and frame generation (use 'Preview with Visual Enhancer' to try them on one frame).")
        note.setWordWrap(True)
        note.setStyleSheet("color:#8a8f98;font-size:11px;")
        v.addWidget(note)
        self.side_body, self.side_cmp = body, cmp_

        def compare(on):
            if on and getattr(self.live, "frame", ""):
                from PySide6.QtGui import QImage
                im = QImage(self.live.frame)
                if not im.isNull():
                    self.pix = QPixmap.fromImage(im.scaled(1600, 1600, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                    self.prev_on = False
                    self.update()
            elif not on:
                self.live.ask()
        cmp_.toggled.connect(compare)
        vb.clicked.connect(lambda: self.live.ask(use_ve=True))
        self.side = QGraphicsProxyWidget(self)
        self.side.setWidget(root)
        self.side.setPos(self.w + 14, 0)
        self.side.resize(self.SIDE_W, max(self.h, 420))

    def on_resize(self):
        GenNode.on_resize(self)
        if getattr(self, "side", None) is not None:
            self.side.setPos(self.w + 14, 0)
            self.side.resize(self.SIDE_W, max(self.h, 420))

    def empty_text(self):
        return "Connect a video, choose the size,\nthen press Upscale"

    def run_label(self):
        return "Upscale"

    fill_models = lambda self, names, keep="": None             # noqa: E731

    def extra_json(self):
        import video_enhance as VE
        return dict(target=self.target.currentIndex(), mode=VE.ENGINE_IDS[self.mode.currentIndex()], fps=self.fps.isChecked(), ve=dict(self.ve), ve_open=self.ve_set.isChecked())

    def load_extra(self, d):
        self.target.setCurrentIndex(int(d.get("target", 0)))
        # Keep the existing project IDs for the remaining engines.
        import video_enhance as VE
        engine_id = int(d.get("mode", 0))
        self.mode.setCurrentIndex(VE.ENGINE_IDS.index(engine_id) if engine_id in VE.ENGINE_IDS else 0)
        self.fps.setChecked(bool(d.get("fps", False)))
        self.ve = dict(d.get("ve") or {})
        old = self.side
        old.setParentItem(None)
        if old.scene() is not None:
            old.scene().removeItem(old)
        self.build_side()                                        # the controls show the saved settings
        self.ve_set.setChecked(bool(d.get("ve_open", True)))
        self.side.setVisible(self.ve_set.isChecked())


def run_vupscale(c, g):
    vs = videos_in(c, g)
    if not vs:
        g.status.setText("Connect a video first.")
        return False
    if not ffmpeg_exe():
        g.status.setText("The video tool (ffmpeg) is missing from this install.")
        return False
    src, out = vs[0].path, new_video_path(c, "upscaled")
    hgt = int(re.match(r"\d+", g.target.currentText()).group())
    eng = g.mode.currentIndex()
    fps60 = g.fps.isChecked()
    ve_o = dict(getattr(g, "ve", {}) or {})
    ve_o["target"] = hgt
    def work(prog):
        import video_enhance as VE
        prog("Upscaling to %dp on this computer... this can take a few minutes." % hgt)
        mid = out if not fps60 else os.path.splitext(out)[0] + "_pre.mp4"
        if eng == 3:                                           # MOT Enhancer: our own system (ESRGAN upscale, RIFE / FILM frame generation, sharpen, grain), no third-party program
            note = VE.enhance_own(src, mid, ve_o, prog, lambda: c._stopped, run_ffmpeg)
        else:
            note = VE.enhance_pro(src, mid, eng, ve_o, prog, lambda: c._stopped, run_ffmpeg)
        if fps60:
            prog("Adding in-between frames (60 fps)...")
            try:
                run_ffmpeg(["-i", mid, "-vf", "minterpolate=fps=60:mi_mode=mci", "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", out])
            except RuntimeError:
                run_ffmpeg(["-i", mid, "-vf", "minterpolate=fps=60:mi_mode=mci", "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p", "-an", out])
        make_poster(out)
        if note:
            prog(note)
        return out
    return local_call(c, g, work, g.add_result, "Done. Double-click to play.")


def pick_ve_cli(g):
    import video_enhance as VE
    p, _ = QFileDialog.getOpenFileName(g.canvas.win if hasattr(g.canvas, "win") else None, "Find VE_CLI.exe (in your Visual Enhancer folder)", os.path.expanduser("~"), "VE_CLI.exe (VE_CLI.exe);;All files (*)")
    if p:
        VE.remember_cli(p)
        g.status.setText("Visual Enhancer found. Choose 'RTX Super Resolution' and press Upscale.")


# ------------------------------------------------------------------ picture nodes
class _Pic:
    def __init__(self, path):
        self.path = path


def _save(c, data, name):
    return c.win.save_results([data], name)


class CropNode(GenNode):
    kind = "crop"
    in_types = ("image",)
    single_input = True
    PANEL_H = 96
    RATIOS = (("Same as picture", 0), ("1:1", 1.0), ("4:3", 4 / 3.0), ("3:4", 3 / 4.0), ("16:9", 16 / 9.0), ("9:16", 9 / 16.0), ("3:2", 1.5), ("2:3", 2 / 3.0))

    def build_panel(self):
        self.prompt.hide()
        self.model.hide()
        self.ratio = QComboBox()
        for lab, val in self.RATIOS:
            self.ratio.addItem(lab, val)
        self.angle = QSpinBox()
        self.angle.setRange(-45, 45)
        self.angle.setSuffix("°")
        self.angle.setToolTip("Rotate before cropping")
        self.ratio.currentIndexChanged.connect(lambda _=0: self.canvas.touch())
        self.angle.valueChanged.connect(lambda _=0: self.canvas.touch())
        self.row.insertWidget(0, self.ratio, 1)
        self.row.insertWidget(1, self.angle)

    def empty_text(self):
        return "Connect a picture, choose the shape,\nthen press Crop"

    def run_label(self):
        return "Crop"

    fill_models = lambda self, names, keep="": None             # noqa: E731

    def extra_json(self):
        return dict(ratio=self.ratio.currentIndex(), angle=self.angle.value())

    def load_extra(self, d):
        self.ratio.setCurrentIndex(int(d.get("ratio", 0)))
        self.angle.setValue(int(d.get("angle", 0)))


def crop_image(img, ratio, angle):
    """Rotate (no empty corners) and cut the biggest centred area of the wanted shape."""
    w, h = img.width(), img.height()
    r = ratio or (w / float(h))
    th = math.radians(abs(angle))
    cs, sn = math.cos(th), math.sin(th)
    s = min(w / (r * cs + sn), h / (r * sn + cs)) if angle else min(w / r, float(h))
    cw, ch = max(1, int(s * r)), max(1, int(s))
    if angle:
        img = img.transformed(QTransform().rotate(angle), Qt.TransformationMode.SmoothTransformation)
    x, y = (img.width() - cw) // 2, (img.height() - ch) // 2
    return img.copy(max(0, x), max(0, y), cw, ch)


def run_crop(c, g):
    pics = pics_in(c, g)
    if not pics:
        g.status.setText("Connect a picture first.")
        return False
    img = crop_image(QImage(pics[0].path), g.ratio.currentData(), g.angle.value())
    c._finish(g, True, "Done. Saved in Pictures > MOT Studio Render.")
    for p in _save(c, _png(img), "Crop"):
        g.add_result(p)
    return True


class AdjustNode(GenNode):
    kind = "adjust"
    in_types = ("image",)
    single_input = True
    PANEL_H = 190
    SLIDERS = (("Exposure", "exposure", -100, 100), ("Brightness", "brightness", -100, 100), ("Contrast", "contrast", -100, 100), ("Saturation", "saturation", -100, 100),
               ("Temperature", "temperature", -100, 100), ("Highlights", "highlights", -100, 100), ("Shadows", "shadows", -100, 100), ("Grain", "grain", 0, 100))

    def build_panel(self):
        self.prompt.hide()
        self.model.hide()
        self.sl = {}
        g = QGridLayout()
        g.setHorizontalSpacing(10)
        g.setVerticalSpacing(2)
        for i, (lab, key, lo, hi) in enumerate(self.SLIDERS):
            s = QSlider(Qt.Orientation.Horizontal)
            s.setRange(lo, hi)
            s.setValue(0)
            s.valueChanged.connect(self._changed)
            self.sl[key] = s
            col = (i // 4) * 2
            g.addWidget(QLabel(lab), i % 4, col)
            g.addWidget(s, i % 4, col + 1)
        self.vbox.insertLayout(1, g)
        reset = QPushButton("Reset")
        reset.clicked.connect(self.reset_sliders)
        self.row.insertWidget(0, reset)
        self.row.addStretch(1)
        self._t = QTimer(self.canvas)
        self._t.setSingleShot(True)
        self._t.timeout.connect(self.preview)
        self._src = (None, None)

    def values(self):
        return {k: s.value() for k, s in self.sl.items()}

    def reset_sliders(self):
        for s in self.sl.values():
            s.setValue(0)

    def _changed(self, _v=0):
        self.canvas.touch()
        self._t.start(140)

    def preview(self):
        """Quick look at the settings on a small copy (the real picture is made when you press Apply)."""
        pics = pics_in(self.canvas, self)
        if not pics:
            return
        try:
            from PIL import Image
            if self._src[0] != pics[0].path:
                im = Image.open(pics[0].path)
                im.thumbnail((640, 640))
                self._src = (pics[0].path, im.convert("RGBA"))
            out = adjust_image(self._src[1], self.values()).convert("RGBA")
            qi = QImage(out.tobytes("raw", "RGBA"), out.width, out.height, QImage.Format.Format_RGBA8888)
            self.pix = QPixmap.fromImage(qi.copy())
            self.path = ""
            self.update()
        except Exception as ex:
            self.status.setText("Preview failed: %s" % ex)

    def empty_text(self):
        return "Connect a picture, move the sliders,\nthen press Apply"

    def run_label(self):
        return "Apply"

    fill_models = lambda self, names, keep="": None             # noqa: E731

    def extra_json(self):
        return dict(values=self.values())

    def load_extra(self, d):
        for k, v in (d.get("values") or {}).items():
            if k in self.sl:
                self.sl[k].blockSignals(True)
                self.sl[k].setValue(int(v))
                self.sl[k].blockSignals(False)

    def inputs_changed(self):
        self._t.start(200)


def adjust_image(im, v):
    from PIL import Image, ImageChops, ImageEnhance
    alpha = im.getchannel("A") if im.mode == "RGBA" else None
    im = im.convert("RGB")

    def sm(a, b, x):
        t = max(0.0, min(1.0, (x - a) / (b - a)))
        return t * t * (3 - 2 * t)
    lut = []
    for i in range(256):
        y = i / 255.0 * 2 ** (v["exposure"] / 50.0) + v["brightness"] / 250.0
        y = (y - 0.5) * (1 + v["contrast"] / 100.0) + 0.5
        y += v["highlights"] / 100.0 * 0.25 * sm(0.5, 1.0, y) + v["shadows"] / 100.0 * 0.25 * (1 - sm(0.0, 0.5, y))
        lut.append(int(max(0.0, min(1.0, y)) * 255 + 0.5))
    im = im.point(lut * 3)
    if v["saturation"]:
        im = ImageEnhance.Color(im).enhance(max(0.0, 1 + v["saturation"] / 100.0))
    if v["temperature"]:
        r, g, b = im.split()
        k = v["temperature"] / 250.0
        r = r.point([min(255, int(x * (1 + k))) for x in range(256)])
        b = b.point([min(255, int(x * (1 - k))) for x in range(256)])
        im = Image.merge("RGB", (r, g, b))
    if v["grain"]:
        noise = Image.blend(Image.new("L", im.size, 128), Image.effect_noise(im.size, 40), v["grain"] / 100.0)
        im = ImageChops.add(im, noise.convert("RGB"), 1.0, -128)
    if alpha is not None:
        im.putalpha(alpha)
    return im


def run_adjust(c, g):
    pics = pics_in(c, g)
    if not pics:
        g.status.setText("Connect a picture first.")
        return False
    try:
        import io

        from PIL import Image
        out = adjust_image(Image.open(pics[0].path).convert("RGBA"), g.values())
        b = io.BytesIO()
        out.save(b, "PNG")
    except Exception as ex:
        g.status.setText("Error: %s" % ex)
        return False
    c._finish(g, True, "Done. Saved in Pictures > MOT Studio Render.")
    for p in _save(c, b.getvalue(), "Adjust"):
        g.add_result(p)
    return True


class ExpandNode(GenNode):
    """Expand Image: the canvas grows to the chosen shape and the model fills the new area."""
    kind = "expand"
    in_types = ("image", "text")
    single_input = False
    PANEL_H = 132
    RATIOS = (("16:9", 16 / 9.0), ("4:3", 4 / 3.0), ("3:2", 1.5), ("1:1", 1.0), ("3:4", 3 / 4.0), ("2:3", 2 / 3.0), ("9:16", 9 / 16.0))

    def build_panel(self):
        self.prompt.setPlaceholderText("Optional: what should appear in the new area? Empty = continue the scene.")
        self.aspect = QComboBox()
        for lab, val in self.RATIOS:
            self.aspect.addItem(lab, val)
        self.aspect.currentIndexChanged.connect(lambda _=0: self.canvas.touch())
        self.row.insertWidget(0, self.aspect)
        self.count = QSpinBox()
        self.count.hide()

    def empty_text(self):
        return "Connect a picture, choose the new shape,\nthen press Expand"

    def run_label(self):
        return "Expand"

    def extra_json(self):
        return dict(prompt=self.prompt.toPlainText(), model=self.model.currentText(), aspect=self.aspect.currentIndex())

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        self.fill_models(self.canvas.win.model_names(), d.get("model", ""))
        self.aspect.setCurrentIndex(int(d.get("aspect", 0)))


def run_expand(c, g):
    w = c.win.workflow_by_name(g.model.currentText())
    pics = pics_in(c, g)
    if not w:
        g.status.setText("Pick a model first.")
        return False
    if not pics:
        g.status.setText("Connect a picture first.")
        return False
    img = QImage(pics[0].path)
    r = g.aspect.currentData()
    nw, nh = (int(round(img.height() * r)), img.height()) if r > img.width() / float(img.height()) else (img.width(), int(round(img.width() / r)))
    canvas = QImage(nw, nh, QImage.Format.Format_RGB32)
    canvas.fill(QColor("#808080"))
    p = QPainter(canvas)
    p.drawImage((nw - img.width()) // 2, (nh - img.height()) // 2, img)
    p.end()
    tmp = os.path.join(tempfile.gettempdir(), "mcp_expand_%d.png" % os.getpid())
    canvas.save(tmp, "PNG")
    extra = g.prompt.toPlainText().strip()
    texts = [t.text() for t in c.inputs_of(g) if t.out_type == "text" and hasattr(t, "text") and t.text()]
    prompt = ("The picture has plain flat grey bands where the canvas was extended. Fill the grey bands by continuing the scene naturally "
              "(same style, light, perspective and materials), and keep the original part exactly as it is, with no visible seam or border.")
    prompt += " " + " ".join(texts + ([extra] if extra else []))
    return c._start_batch(g, w, [_Pic(tmp)], prompt.strip(), [""])


class RemoveBgNode(GenNode):
    kind = "removebg"
    in_types = ("image", "text")
    single_input = False
    PANEL_H = 160
    COLORS = (("White", "#ffffff"), ("Black", "#000000"), ("Light grey", "#d8dade"), ("Green screen", "#00b140"))

    def build_panel(self):
        t = self.canvas.touch
        self.prompt.setPlaceholderText("Replace mode: describe the new background.")
        self.mode = combo(["Remove (transparent)", "Color", "Replace (AI)"], t)
        self.color = QComboBox()
        for lab, val in self.COLORS:
            self.color.addItem(lab, val)
        self.color.currentIndexChanged.connect(lambda _=0: t())
        row2(self, [self.mode, self.color])
        self.count = QSpinBox()
        self.count.hide()

    def empty_text(self):
        return "Connect a picture, choose Remove, Color or Replace,\nthen press Run"

    def run_label(self):
        return "Run"

    def extra_json(self):
        return dict(prompt=self.prompt.toPlainText(), model=self.model.currentText(), mode=self.mode.currentIndex(), color=self.color.currentIndex())

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        self.fill_models(self.canvas.win.model_names(), d.get("model", ""))
        self.mode.setCurrentIndex(int(d.get("mode", 0)))
        self.color.setCurrentIndex(int(d.get("color", 0)))


def run_removebg(c, g):
    pics = pics_in(c, g)
    if not pics:
        g.status.setText("Connect a picture first.")
        return False
    mode = g.mode.currentIndex()
    if mode == 2:
        w = c.win.workflow_by_name(g.model.currentText())
        own = g.prompt.toPlainText().strip()
        texts = [t.text() for t in c.inputs_of(g) if t.out_type == "text" and hasattr(t, "text") and t.text()]
        desc = " ".join(texts + ([own] if own else []))
        if not w or not desc:
            g.status.setText("Pick a model and describe the new background.")
            return False
        return c._start_batch(g, w, pics[:1], "Replace the background of this picture with: %s. Keep the main subject and its edges exactly as they are, and match the light." % desc, [""])
    key = c.win.cloud_key()
    if not key:
        g.status.setText("Add your Comfy API key under Cloud account first.")
        return False
    png = c._png_of(pics[0].path)[0]
    col = g.color.currentData()

    def work(prog):
        cut = cloud_client.remove_background(key, png, prog)
        if mode == 1:
            fg = QImage.fromData(cut).convertToFormat(QImage.Format.Format_ARGB32)
            bg = QImage(fg.size(), QImage.Format.Format_ARGB32)
            bg.fill(QColor(col))
            q = QPainter(bg)
            q.drawImage(0, 0, fg)
            q.end()
            return _png(bg)
        return cut
    return local_call(c, g, work, lambda data: [g.add_result(p) for p in _save(c, data, "Remove background")], "Done. Saved in Pictures > MOT Studio Render.")


class VariationsNode(GenNode):
    """Variations: one run makes a grid of alternatives and can split it into separate pictures."""
    kind = "variations"
    in_types = ("image", "text")
    single_input = False
    PANEL_H = 160
    MODES = (("Angles", "different camera angles and viewpoints of the same scene"), ("Time of day", "the same scene at different times of day: sunrise, morning, noon, afternoon, golden hour, dusk, night"),
             ("Seasons", "the same scene in different seasons and weather"), ("Materials", "different facade materials, finishes and colour schemes"),
             ("Storyboard", ""), ("Custom", ""))

    def build_panel(self):
        t = self.canvas.touch
        self.prompt.setPlaceholderText("Storyboard / Custom: describe what should change between the pictures.")
        self.mode = combo([m[0] for m in self.MODES], t)
        self.grid = combo(["2 x 2", "3 x 3", "4 x 4"], t)
        self.split = QCheckBox("Split")
        self.split.setChecked(True)
        self.split.setToolTip("Save every cell as its own picture")
        self.split.toggled.connect(lambda _=False: t())
        row2(self, [self.mode, self.grid, self.split])
        self.count = QSpinBox()
        self.count.hide()

    def empty_text(self):
        return "Connect a picture, choose a mode and grid,\nthen press Create"

    def run_label(self):
        return "Create"

    def grid_n(self):
        return self.grid.currentIndex() + 2

    def post_process(self, imgs):
        if not self.split.isChecked():
            return imgs
        n, out = self.grid_n(), []
        for b in imgs:
            im = QImage.fromData(b)
            if im.isNull():
                out.append(b)
                continue
            cw, ch = im.width() // n, im.height() // n
            for r in range(n):
                for k in range(n):
                    out.append(_png(im.copy(k * cw, r * ch, cw, ch)))
        return out

    def extra_json(self):
        return dict(prompt=self.prompt.toPlainText(), model=self.model.currentText(), mode=self.mode.currentIndex(), grid=self.grid.currentIndex(), split=self.split.isChecked())

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        self.fill_models(self.canvas.win.model_names(), d.get("model", ""))
        self.mode.setCurrentIndex(int(d.get("mode", 0)))
        self.grid.setCurrentIndex(int(d.get("grid", 0)))
        self.split.setChecked(bool(d.get("split", True)))


def run_variations(c, g):
    w = c.win.workflow_by_name(g.model.currentText())
    pics = pics_in(c, g)
    if not w:
        g.status.setText("Pick a model first.")
        return False
    if not pics:
        g.status.setText("Connect a picture first.")
        return False
    mi = g.mode.currentIndex()
    own = " ".join([t.text() for t in c.inputs_of(g) if t.out_type == "text" and hasattr(t, "text") and t.text()] + [g.prompt.toPlainText().strip()]).strip()
    if mi >= 4 and not own:
        g.status.setText("This mode needs a prompt: say what should change.")
        return False
    n = g.grid_n()
    what = g.MODES[mi][1] or own
    if mi < 4 and own:
        what += ". " + own
    prompt = ("Make one image that is a %dx%d grid of %d equal cells with no gaps, borders, text or numbers. Each cell shows a variation of the given picture: %s. "
              "Keep the same design and subject recognisable in every cell, and make each cell different." % (n, n, n * n, what))
    return c._start_batch(g, w, pics[:1], prompt, [""])


# ------------------------------------------------------------------ files as inputs: a video or a sound from the computer
class MediaFileNode(Node):
    """A video file or a sound file from this computer, as a reference for the Video Generator."""
    kind = "afile"
    out_type = "audio"
    W = 220

    def __init__(self, canvas, nid, title):
        super().__init__(canvas, nid, title)
        self.w, self.h = 220, 120
        self.poster = ""

    def set_media(self, path):
        self.path = path
        self.pix = None
        if self.kind == "vfile":
            self.is_video = True
            p = os.path.join(self.canvas.win.outputs_dir(), "ref_%x.png" % (zlib.crc32(path.encode("utf-8"))))
            try:
                if not os.path.exists(p):
                    run_ffmpeg(["-i", path, "-frames:v", "1", "-update", "1", p], 120)
                img = QImage(p)
                if not img.isNull():
                    self.pix = QPixmap.fromImage(img.scaled(480, 480, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                    self.h = max(100, min(300, int(self.w * img.height() / max(1, img.width()))))
                    self.prepareGeometryChange()
            except Exception:
                pass
        self.update()
        return True

    def paint_body(self, p, ir, c):
        import inline_player
        if self.kind == "vfile" and inline_player.paint_frame(self, p, ir):
            return
        Node.paint_body(self, p, ir, c)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        cx, cy = ir.center().x(), ir.center().y()
        if self.kind == "vfile":
            if self.pix is None:
                p.setPen(QColor(c["sub"]))
                p.drawText(ir, Qt.AlignmentFlag.AlignCenter, os.path.basename(self.path))
                return
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 140))
            p.drawEllipse(QPointF(cx, cy), 20, 20)
            p.setBrush(QColor("#eceef0"))
            p.drawPolygon(QPolygonF([QPointF(cx - 6, cy - 10), QPointF(cx - 6, cy + 10), QPointF(cx + 11, cy)]))
        else:
            f = p.font()
            f.setPixelSize(34)
            p.setFont(f)
            p.setPen(QColor(TYPE_AUDIO))
            p.drawText(QRectF(ir.x(), ir.y() + 8, ir.width(), 50), Qt.AlignmentFlag.AlignCenter, "\u266a")
            f.setPixelSize(12)
            p.setFont(f)
            p.setPen(QColor(c["sub"]))
            p.drawText(QRectF(ir.x() + 8, ir.y() + 62, ir.width() - 16, 40), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, os.path.basename(self.path))

    def mouseDoubleClickEvent(self, e):
        if self.path:
            import inline_player
            if self.kind == "vfile":
                inline_player.toggle(self, self.path)         # plays inside the card
            else:
                from PySide6.QtCore import QUrl
                from PySide6.QtGui import QDesktopServices
                QDesktopServices.openUrl(QUrl.fromLocalFile(self.path))


class VideoFileNode(MediaFileNode):
    kind = "vfile"
    out_type = "video"
    is_video = True


TYPE_AUDIO = "#8aa5c4"
MEDIA_CLS = {"afile": MediaFileNode, "vfile": VideoFileNode}
MEDIA_TITLE = {"afile": "Audio", "vfile": "Video"}


def add_media(self, kind, path, pos, nid=None, title=None):
    n = MEDIA_CLS[kind](self, nid or self._new_id(), title or os.path.splitext(os.path.basename(path))[0])
    n.set_media(path)
    return self._register(n, pos)


def add_media_dialog(self, kind, pos=None):
    flt = "Videos (*.mp4 *.mov *.webm *.m4v)" if kind == "vfile" else "Audio (*.mp3 *.wav *.m4a *.aac *.ogg *.flac)"
    fs, _ = QFileDialog.getOpenFileNames(self, "Add " + MEDIA_TITLE[kind].lower(), os.path.expanduser("~"), flt)
    p = pos or self._view_center()
    for i, f in enumerate(fs):
        self.add_media(kind, f, p + QPointF(40 * i, 40 * i))


NodeCanvas.add_media = add_media
NodeCanvas.add_media_dialog = add_media_dialog
for _k in MEDIA_CLS:
    MAKERS[_k] = lambda cv, d, pos, nid, k=_k: (cv.add_media(k, d["path"], pos, nid, d.get("title")) if d.get("path") and os.path.exists(d["path"]) else None)


# ------------------------------------------------------------------ price quotes (what a run will cost, asked from the Router before running)
_TINY = []


def tiny_png():
    """A 64x64 stand-in picture: the Router prices by settings, not by picture bytes, so quotes stay small and quick."""
    if not _TINY:
        img = QImage(64, 64, QImage.Format.Format_RGB32)
        img.fill(QColor("#888888"))
        _TINY.append(_png(img))
    return _TINY[0]


def _img_cost(c, g, ordered_cnt=None, runs=None):
    w = c.win.workflow_by_name(g.model.currentText())
    if not w:
        return None
    if not w.get("router"):
        return "Cloud workflow · price unavailable" if w.get("cloud") else "Free (this computer)"
    pics = pics_in(c, g)
    if hasattr(g,"prompt"):
        pics = c._mentioned_first(pics,g.prompt.toPlainText())
    wd = ht = None
    if pics:
        _p, wd, ht = c._png_of(pics[0].path)
    opts = dict(g.image_opts() or {}) if hasattr(g,"image_opts") else {}
    inputs = [standin_png(c,q) for q in pics[:10]]
    editing = opts.get("cont") and g.history and 0 <= g.hi < len(g.history) and os.path.exists(str(g.history[g.hi]))
    if editing:
        from types import SimpleNamespace
        prev = SimpleNamespace(path=str(g.history[g.hi]))
        _, wd, ht = c._png_of(prev.path)
        inputs = [standin_png(c,prev)] + inputs[:9]
    texts, lists, _pp = c._gather(g)
    n = max(1, len(lists[0]) if lists else 1) * (g.count.value() if runs is None else runs)
    if editing and n==1 and not lists:
        base = "\n".join(texts+[g.prompt.toPlainText()])
        n = max(1,len([line for line in base.splitlines() if line.strip()]))
    final_tier = None
    if editing and opts.get("tier") in ("4K","8K") and not opts.get("up"):
        if n>1 and not lists and g.count.value()==1:
            final_tier = opts["tier"]
        opts["tier"] = "2K"
    size = cloud_client.size_for(wd,ht)
    body = cloud_client.image_body(w["router"],"x",inputs,1,size,opts)
    return w["router"], body, n, 1, "", dict(opts,final_tier=final_tier,estimate_size=size,n_pics=len(inputs))


_STAND = {}


def standin_png(c, p):
    """A flat grey picture with the same width and height as the real one. Some models are priced by picture size, so a 64 px stand-in
    made the Router quote a huge range (0.2 to 700 credits); a same-size flat picture compresses to a few KB and quotes tightly."""
    try:
        _b, wd, ht = c._png_of(p.path)
        if not wd or not ht:
            return tiny_png()
        k = (int(wd), int(ht))
        if k not in _STAND:
            img = QImage(k[0], k[1], QImage.Format.Format_Grayscale8)
            img.fill(QColor("#888888"))
            _STAND[k] = _png(img)
            if len(_STAND) > 24:
                _STAND.pop(next(iter(_STAND)))
        return _STAND[k]
    except Exception:
        return tiny_png()


def cost_video(c, g):
    sp = cloud_client.VIDEO_MODELS.get(g.model.currentText())
    if not sp:
        return "Free (this computer)" if g.is_local() else None
    pics = pics_in(c, g)
    use = g.use.currentIndex()
    t = tiny_png()
    first = t if pics and use in (0, 1) else None
    last = t if len(pics) > 1 and use == 1 else None
    mi, mv, ma = cloud_client.ref_caps(sp)
    refs = [t] * min(len(pics), mi) if use == 2 else []
    vf, af = videos_in(c, g)[:mv], audios_in(c, g)[:ma]
    big = sum(os.path.getsize(x.path) for x in vf + af) > 40 * 1024 * 1024
    vids = ([b"0" * 64] * len(vf) if big else [open(x.path, "rb").read() for x in vf]) if use == 2 else []      # the price can depend on the real clip lengths
    auds = ([b"0" * 64] * len(af) if big else [open(x.path, "rb").read() for x in af]) if use == 2 else []
    try:
        mid, body = cloud_client.video_body(g.model.currentText(), "x", first, last, refs, int(g.dur.currentText().split()[0]), g.ratio.currentText(), g.res.currentText(),
                                            vids, auds, g.sound.isChecked())
    except cloud_client.CloudError as ex:
        return str(ex)[:40]
    _t, lists, _pp = c._gather(g)
    dur = int(g.dur.currentText().split()[0])
    variant = "%s|%s|%s" % (g.res.currentText(), "snd" if g.sound.isChecked() else "mute", "ref" if use == 2 else "frm")
    opts = dict(video_name=g.model.currentText(),ratio=g.ratio.currentText(),images=int(bool(first))+int(bool(last))+len(refs),refs=len(refs),video=bool(vids))
    return mid, body, max(1, len(lists[0]) if lists else 1) * g.count.value(), dur, variant, opts


def cost_upscale(c, g):
    if not pics_in(c, g):
        return None
    return cloud_client.UPSCALER, cloud_client.upscale_body(tiny_png(), int(g.scale.currentText()[:-1]), g.flavor.currentData()), 1


def cost_assistant(c, g):
    import cloud_llm
    mid = g.brain.currentData()
    return mid, cloud_llm.comfy_body(mid, g.prompt.toPlainText() or "x", "x", 3000, 0.7, [], g.think.currentData()), 1


def cost_removebg(c, g):
    if g.mode.currentIndex() == 2:
        return _img_cost(c, g, runs=1)
    if not pics_in(c, g):
        return None
    return cloud_client.REMOVE_BG, cloud_client.remove_bg_body(tiny_png()), 1


COSTERS.update({"gen": _img_cost, "camera": lambda c, g: _img_cost(c, g, runs=1), "expand": lambda c, g: _img_cost(c, g, runs=1),
                "variations": lambda c, g: _img_cost(c, g, runs=1), "video": cost_video, "upscale": cost_upscale, "assistant": cost_assistant,
                "removebg": cost_removebg, "combine": lambda c, g: "Free (this computer)", "vupscale": lambda c, g: "Free (this computer)",
                "crop": lambda c, g: "Free", "adjust": lambda c, g: "Free"})


# ------------------------------------------------------------------ register with the canvas
NodeCanvas.TOOLS.update({"video": (VideoNode, "Video Generator"), "combine": (CombineNode, "Video Combiner"), "vupscale": (VideoUpscaleNode, "Video Upscaler"),
                         "crop": (CropNode, "Crop"), "adjust": (AdjustNode, "Adjust"), "expand": (ExpandNode, "Expand Image"),
                         "removebg": (RemoveBgNode, "Remove Background"), "variations": (VariationsNode, "Variations")})
RUNNERS.update({"video": run_video, "combine": run_combine, "vupscale": run_vupscale, "crop": run_crop, "adjust": run_adjust, "expand": run_expand,
                "removebg": run_removebg, "variations": run_variations})
EXTRA_ENTRIES.extend([("video", "Video generator", "Makes a video clip from a prompt and pictures (cloud)", ("image", "text")),
                      ("combine", "Video combiner", "Joins clips into one video", ("video",)),
                      ("vupscale", "Video upscaler", "Makes a video bigger and sharper (on this computer)", ("video",)),
                      ("variations", "Variations", "A grid of alternatives of a picture", ("image", "text")),
                      ("crop", "Crop", "Cut and rotate a picture", ("image",)),
                      ("adjust", "Adjust", "Exposure, contrast, colour, grain", ("image",)),
                      ("expand", "Expand image", "Make the picture wider or taller, the AI fills the new area", ("image", "text")),
                      ("removebg", "Remove background", "Cut-out, solid colour or a new AI background", ("image", "text"))])
