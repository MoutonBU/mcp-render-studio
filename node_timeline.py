"""Video Timeline card: a row of clips you can continue (Extend), join with new footage (Bridge) or lead back into themselves (Loop), then export as one video.

It is the MiniMax H3 'timeline' idea (extend, bridge, loop) made simple. New footage is made with MiniMax H3's own clip anchors: the last CTX frames of the clip before are
anchored at the start of the new video and, for a bridge, the first CTX frames of the clip after at its end. The new video therefore begins and ends inside frames that already
exist, and the join is a dissolve over those shared frames, with the sound crossfaded the same way."""
import json
import h3_profiles as hp
import h3_quality as hq
import h3_ranking
import mot_enhance
import arch_reference
import os
import random
import shutil
import re
import subprocess
import tempfile
import time

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QPushButton, QSpinBox, QVBoxLayout, QWidget

import node_vedit
from node_canvas import COSTERS, EXTRA_ENTRIES, RUNNERS, GenNode, NodeCanvas
from node_media import has_audio, SoundMixin, VideoNode, audios_in, combo, has_audio, local_call, make_poster, new_video_path, pics_in, row2, run_ffmpeg, save_clip, video_paint, video_show, videos_in

CTX = 22                                                    # frames shared with a neighbour (17 + 5: the length MiniMax H3 accepts for a clip anchor)
EXT_TOTAL = (90, 141, 192)                                  # extend: frames of the new video, the first CTX of them are the clip it continues (about 2.8 / 5 / 7 s of new footage)

class _LiveTakes(QObject):
    """Carries each finished seed-hunt take from the worker thread to the window, so it shows in the takes tab at once.
    Made on the window thread, and its own method receives the signal, so Qt hands it over to the window thread."""
    got = Signal(object)

    def __init__(self, g):
        super().__init__()
        self.g = g
        self.got.connect(self._on)

    def _on(self, pend):
        _live_show(self.g, pend)


def _live_show(g, pend):
    """Window thread: the takes made so far appear in the takes tab; the first one is shown at the top."""
    if not getattr(g, "busy", False):
        return
    first = not (getattr(g, "pending", None) or {}).get("live")
    g.pending = pend
    try:
        import node_timeline_edit as TE
        if first:
            g.tk_sel = 0
        TE._takes_rebuild(g)
        if first and pend["takes"]:
            video_show(g, pend["takes"][0]["path"])
    except Exception:
        pass

def total_for(act, secs, li, ctx, st):
    """Frames of the whole new video for an exact length of new footage in seconds (None: the Short / Medium / Long choice).
    Extend and Prepend start with CTX frames of the neighbouring clip; Bridge and Loop have CTX at both ends. The count is snapped to what
    the model makes (a multiple of its step plus its offset) and kept under its 362 frame limit."""
    import video_workflows as VW
    fps = 24.0
    if not secs:
        return VW.frames_for((5, 8, 12)[li], 24, st["step"], st.get("offset", 1)) if act == 6 else (EXT_TOTAL[li] if act in (0, 4) else BRG_TOTAL[li])
    extra = 0 if act == 6 else (ctx if act in (0, 4) else 2 * ctx)
    n = VW.frames_for((secs * fps + extra) / fps, 24, st["step"], st.get("offset", 1))
    while n > 362 and n - st["step"] > extra + 8:
        n -= st["step"]
    return n


def secs_of(act, total, ctx):
    """The seconds of new footage in a video of this many frames."""
    return max(0.0, (total - (0 if act == 6 else (ctx if act in (0, 4) else 2 * ctx))) / 24.0)


BRG_TOTAL = (90, 124, 158)                                  # bridge: CTX at each end are the neighbours (about 1.9 / 3.4 / 5.7 s of new footage)
ACTIONS = ("Extend: continue the selected clip", "Bridge: new footage between the selected clip and the next", "Loop: lead the last clip back into the first", "Join only: put the clips together", "Prepend: new footage before the selected clip", "Remake: redo the selected new clip at full quality (same seed)", "Generate: a new clip from your references (text, pictures, videos, audio)")
LENGTHS = ("Short", "Medium", "Long")


def _flags():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def _frames(path):
    """Number of video frames in a clip (decoded, so it is exact)."""
    import node_media
    r = subprocess.run([node_media.ffmpeg_exe(), "-hide_banner", "-i", path, "-map", "0:v:0", "-f", "null", "-"], capture_output=True, text=True, creationflags=_flags())
    m = re.findall(r"frame=\s*(\d+)", r.stderr or "")
    return int(m[-1]) if m else 0


def _native_picture(src,wd,ht):
    """Only bypass video encoding for compatible progressive 24 fps H.264."""
    import node_media
    info = subprocess.run([node_media.ffmpeg_exe(),"-hide_banner","-i",src],
                          capture_output=True,creationflags=_flags()).stderr.decode(errors="replace")
    video = next((line for line in info.splitlines() if "Video:" in line),"")
    return ("Video: h264 " in video and "yuv420p" in video and f" {wd}x{ht}," in video
            and " 24 fps, 24 tbr," in video and "start: 0.000000" in info
            and "rotation" not in info and "interlaced" not in video
            and "top first" not in video and "bottom first" not in video)


def _norm(src, dst, wd, ht, *, draft_preview=False):
    """The clip at one size and 24 fps (with a sound track), so every clip can be dissolved into every other."""
    vf = "scale=%d:%d:force_original_aspect_ratio=decrease:flags=lanczos+accurate_rnd,pad=%d:%d:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24,format=yuv420p" % (wd, ht, wd, ht)
    if draft_preview:
        vf = mot_enhance.draft_filter(wd,ht)
    elif _native_picture(src,wd,ht):
        audio = [] if has_audio(src) is not False else ["-f","lavfi","-i","anullsrc=r=44100:cl=stereo"]
        try:
            run_ffmpeg(["-i",src,*audio,"-map","0:v:0","-map","1:a:0" if audio else "0:a:0",
                        "-c:v","copy","-c:a","aac","-b:a","192k","-ar","44100","-ac","2",
                        *(["-shortest"] if audio else []),dst],900)
            return
        except RuntimeError:
            pass  # unusual MP4 timestamps or a missing audio stream: use the normal path
    try:
        if has_audio(src) is False:                  # a silent clip gets a silent track, so one quiet piece does not take the sound off the whole joined clip
            run_ffmpeg(["-i", src, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo", "-vf", vf, "-map", "0:v:0", "-map", "1:a:0", "-shortest", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "44100", "-ac", "2", dst], 900)
        else:
            run_ffmpeg(["-i", src, "-vf", vf, "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "44100", "-ac", "2", dst], 900)
    except RuntimeError:
        run_ffmpeg(["-i", src, "-vf", vf, "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-an", dst], 900)


def mux_sound(video, sound_src, out=None):
    """The picture of `video` with the sound of `sound_src` (same length), picture copied untouched. Returns the new file."""
    out = out or os.path.join(tempfile.mkdtemp(), "snd.mp4")
    run_ffmpeg(["-i", video, "-i", sound_src, "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac", "-shortest", out], 600)
    return out


def _cut(src, dst, start, count):
    run_ffmpeg(["-i", src, "-vf", "trim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS" % (start, start + count), "-an", "-c:v", "libx264", "-crf", "0", "-preset", "ultrafast", "-pix_fmt", "yuv420p", dst], 600)


def join_pieces(pieces, out, drop_end=0):
    """pieces: [(path, frames, overlap_with_the_piece_before)]. An overlap dissolves the last frames of the piece before into the first frames of this one (video and sound);
    an overlap of 0 is a plain cut. drop_end cuts that many frames off the end (a loop). Returns the number of frames written."""
    args, vf = [], []
    fades = {}                                              # piece number -> (fade in seconds, fade out seconds) from an optional fourth value of the piece
    for k, pc in enumerate(pieces):
        p = pc[0]
        fi, fo = (pc[3] if len(pc) > 3 and pc[3] else (0.0, 0.0))
        fades[k] = (max(0.0, float(fi)), max(0.0, float(fo)))
        fx = ""
        if fades[k][0] > 0:
            fx += ",fade=t=in:st=0:d=%.3f" % fades[k][0]
        if fades[k][1] > 0:
            fx += ",fade=t=out:st=%.3f:d=%.3f" % (max(0.0, pc[1] / 24.0 - fades[k][1]), fades[k][1])
        args += ["-i", p]
        vf.append("[%d:v]settb=AVTB,fps=24,format=yuv420p,setpts=PTS-STARTPTS%s[v%d]" % (k, fx, k))
    if len(pieces)==1 and not drop_end and not any(fades[0]):
        shutil.copyfile(pieces[0][0],out)
        return pieces[0][1]
    cur, total = "[v0]", pieces[0][1]
    for k in range(1, len(pieces)):
        ov = pieces[k][2]
        if ov > 0:
            vf.append("%s[v%d]xfade=transition=fade:duration=%.6f:offset=%.6f[x%d]" % (cur, k, ov / 24.0, (total - ov) / 24.0, k))
        else:
            vf.append("%s[v%d]concat=n=2:v=1:a=0[x%d]" % (cur, k, k))
        cur = "[x%d]" % k
        total += pieces[k][1] - max(0, ov)
    n_out = max(1, total - max(0, drop_end))
    sound = all(has_audio(pc[0]) for pc in pieces)
    af, acur = [], "[a0]"
    if sound:
        for k in range(len(pieces)):
            ax = ""
            if fades[k][0] > 0:
                ax += ",afade=t=in:st=0:d=%.3f" % fades[k][0]
            if fades[k][1] > 0:
                ax += ",afade=t=out:st=%.3f:d=%.3f" % (max(0.0, pieces[k][1] / 24.0 - fades[k][1]), fades[k][1])
            af.append("[%d:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS%s[a%d]" % (k, ax, k))
        for k in range(1, len(pieces)):
            ov = pieces[k][2]
            if ov > 0:
                af.append("%s[a%d]acrossfade=d=%.6f:c1=tri:c2=tri[y%d]" % (acur, k, ov / 24.0, k))
            else:
                af.append("%s[a%d]concat=n=2:v=0:a=1[y%d]" % (acur, k, k))
            acur = "[y%d]" % k
    base = args + ["-filter_complex", ";".join(vf + af), "-map", cur]
    tail = ["-frames:v", str(n_out), "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p"]
    if sound:
        try:
            run_ffmpeg(base + ["-map", acur] + tail + ["-c:a", "aac", out], 1800)
            return n_out
        except RuntimeError:
            base = args + ["-filter_complex", ";".join(vf), "-map", cur]
    run_ffmpeg(base + tail + [out], 1800)
    return n_out


class TimelineNode(SoundMixin, GenNode):
    NO_ARROWS = True                                             # no browsing through earlier results at the top: it shows the clip you picked or just made
    """Video Timeline: clips in a row; Extend, Bridge or Loop make new footage that joins them without a visible cut."""
    kind = "timeline"
    out_type = "video"
    in_types = ("video", "image", "text", "audio")
    is_video = True
    PANEL_H = 392
    paint_body = video_paint
    show_value = video_show
    mouseDoubleClickEvent = VideoNode.mouseDoubleClickEvent
    h3_names = node_vedit.VideoEditNode.h3_names
    _fill_models_base = node_vedit.VideoEditNode.fill_models
    MAX_LORAS = 6
    add_lora_row = VideoNode.add_lora_row                  # the same LoRA rows as the Video Generator
    find_loras = VideoNode.find_loras
    remove_lora_row = VideoNode.remove_lora_row
    clear_lora_rows = VideoNode.clear_lora_rows

    def local_extras(self):
        return self.steps_sp.value(), [(cb.currentText(), sp.value()) for _w, cb, sp in self.lora_rows if cb.currentIndex() > 0]

    def fill_models(self, names, keep=""):
        self._fill_models_base(names, keep) if keep else self._fill_models_base(names)
        if hasattr(self, "lora_box"):
            self.sync_loras()

    def _lora_touch(self):
        self.canvas.touch()

    def sync_loras(self):
        """A newly picked model brings its suggested LoRAs (speed LoRA and the ones that came with it) onto the card, ready to change."""
        import video_workflows as VW
        names = self.h3_names()
        name = self.h3.currentText() if self.h3.currentIndex() > 0 else (names[0] if names else "")
        if name and name != self._lora_model:
            changed = self._lora_model is not None
            self._lora_model = name
            if changed or not self.lora_rows:
                self.clear_lora_rows()
                w_ = self.canvas.win.workflow_by_name(name) or {}
                for nm in VW.suggested_loras(w_.get("wf") or {})[:self.MAX_LORAS]:
                    self.add_lora_row(nm, 1.0)
        self.set_local_row(True)

    def set_local_row(self, on=True):
        self.gw.layout().activate()
        want = max(432 + 36 * len(self.lora_rows), self.gw.layout().minimumSize().height() + 4)      # never shorter than its rows need
        if self.PANEL_H == want:
            return
        grow = want - self.PANEL_H
        self.PANEL_H = want
        self.MIN_H = self.PANEL_H + 120
        self.prepareGeometryChange()
        self.h = max(self.h + grow, self.MIN_H)
        self.on_resize()
        self.update()

    def build_panel(self):
        t = self.canvas.touch
        self.items = []                                     # [{"path", "gen", "head", "tail", "loop"}]
        self._h3_pref = ""
        self.prompt.setPlaceholderText("Just type it simply, e.g. the camera glides past the sofa. It is turned into a full MiniMax H3 prompt for you.")
        self.model.hide()
        self.lst = QListWidget()
        self.lst.setFixedHeight(96)
        self.lst.setToolTip("The clips in order. Pick one, then choose what to do below. Pieces made by Extend, Bridge or Loop are marked 'new'.")
        self.lst.currentRowChanged.connect(lambda _=0: t())
        self.vbox.insertWidget(2, self.lst)
        br = QHBoxLayout()
        for txt, tip, fn in (("Add connected clips", "Adds the videos connected to this card to the end of the row", self.add_connected), ("Remove", "Takes the picked clip out of the row (the file stays on disk)", self.remove_one),
                             ("Up", "Moves the picked clip earlier", lambda: self.move(-1)), ("Down", "Moves the picked clip later", lambda: self.move(1)),
                             ("Ref", "Marks the picked clip as a reference video (up to 3, its look, motion and sound guide new footage; it is not part of the finished video). Press again to put it back in the row", self.toggle_ref), ("Trim", "Cuts seconds off the start and end of the picked clip", self.trim_one), ("Split", "Splits the picked clip into two at a time you choose", self.split_one)):
            b = QPushButton(txt)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            br.addWidget(b)
        self.vbox.insertLayout(3, br)
        self.action = combo(list(ACTIONS), self._act_changed)
        self.action.setToolTip("Extend: the picked clip carries on in a new scene made by MiniMax. Bridge: new footage that leads from the picked clip into the next one. Loop: new footage from the last clip back into the first, so the video repeats without a cut. Join only: no new footage.")
        self.length = combo(["Short", "Medium", "Long"], t)
        self.length.setCurrentIndex(1)
        self.length.setFixedWidth(96)
        self.length.setToolTip("How much new footage. Extend: about 3 / 5 / 7 seconds. Bridge and Loop: about 2 / 3.5 / 6 seconds.")
        self.ratio = combo(["16:9", "9:16", "1:1", "4:3", "3:4", "21:9"], t)
        self.ratio.setFixedWidth(72)
        self.ratio.setToolTip("Shape of the picture for Generate (clips you extend, bridge or loop keep their own shape)")
        self.res = combo(["720p", "540p (faster)", "480p (draft, fastest)", "1080p (best with dual stage: 540p, enlarged to 1080p)"], t)
        self.res.setFixedWidth(132)
        self.res.setToolTip("Size of the new footage and of the finished video. Try 480p first, then the full size.")
        row2(self, [self.action, self.length, self.ratio, self.res])
        self.draft = combo(["Quality: direct (most faithful)", "Draft: small and clean, then direct (previews at half size; made again at full size when you add it)", "Quality: dual stage (small pass, latent upscale and full-size refinement)", "Draft then dual stage (profile preview or half size)"], t)
        self.draft.setToolTip("Small and clean: every sampling step runs at half the size, so the preview keeps the picture and follows your prompt all the way through. Add to timeline then makes the take again at full size with the same seed. Direct runs every step at full size. Dual stage, as in the obvpm Timeline workflow: the first pass runs at draft size (composition and motion), the H3 latent upscaler (downloaded the first time) enlarges the result inside the model, and a short refinement finishes it at full size with your clip frames anchored again. Direct runs every step at full size.")
        self.anchor = combo(["Anchor: 22 frames (smooth motion)", "Anchor: last frame only (exact picture)"], t)
        self.anchor.setToolTip("How the new footage is tied to your clip. 22 frames carries the motion on smoothly. Last frame only starts exactly from the final picture (5 frames shared) and may move on differently.")
        self.upk = combo(["Upscaler: 3D (default)", "Upscaler: 2D (newer, sharper)", "Upscaler: Sharp (LMS, best detail)"], t)
        self.upk.setToolTip("Which H3 latent upscaler enlarges the footage (dual stage and the Upscale action). Sharp (LMS) is a 3D upscaler fine-tuned for sharpness: the best choice for crisp detail. 3D is the one tuned for 2x. 2D is the newer one by the same author: any size from 1.1x to 4x and a sharper look. The 2D node comes with the program and is added to the engine the first time (the engine restarts once).")
        hp.apply(self, hp.PROFILES[1])
        self.arch_reference = {}
        self.full_takes = False
        self.fixed_seed = -1
        self.enhance_options = mot_enhance.settings()
        self.takes = combo(["Takes: 1", "Takes: 2", "Takes: 3", "Takes: 4"], t)
        self.takes.setFixedWidth(84)
        self.takes.setToolTip("Makes this many versions with different seeds. With more than one, the takes appear under Generate until you press Add to timeline.")
        self.steps = combo(["Chain: 1", "Chain: 2", "Chain: 3", "Chain: 4"], t)
        self.steps.setFixedWidth(84)
        self.steps.setToolTip("Extend only: keeps going. Each new piece starts from the end of the one before, for a longer take (each chain step adds the length chosen above).")
        row2(self, [self.anchor, self.draft, self.upk, self.takes, self.steps])
        self.pins = []                                      # [{"path", "sec"}]: pictures that must show up at a time inside the new footage
        pr = QHBoxLayout()
        for txt, tip, fn in (("Add pin", "A picture that must appear at a chosen second of the new footage (for example the exact look of the last frame)", self.add_pin), ("Clear pins", "Removes all pins", self.clear_pins), ("Next take", "Swaps the picked clip for its next take", self.next_take)):
            b = QPushButton(txt)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            pr.addWidget(b)
        self.vbox.insertLayout(3, pr)
        self.preset = combo(["Presets: (none)"], lambda: None)
        self.preset.setToolTip("Saved settings for length, size, quality, takes and chain. Pick one to load it.")
        self.preset.activated.connect(self.load_preset)
        sv = QPushButton("Save preset")
        sv.setToolTip("Saves the current length, size, quality, takes and chain under a name")
        sv.clicked.connect(self.save_preset)
        prow = QHBoxLayout()
        prow.addWidget(self.preset, 1)
        prow.addWidget(sv)
        self.vbox.insertLayout(4, prow)
        self._fill_presets()
        self.h3 = combo(["Automatic (the first MiniMax H3 reference model installed)"], t)
        self.vbox.insertWidget(5, self.h3)
        self.full_btn = QPushButton("Open the full obvpm Timeline (the workflow itself, browser)")
        self.full_btn.setToolTip("Puts the obvpm Timeline for MiniMax H3 into this program's engine (its node packs and workflow come with the program, nothing is downloaded), restarts the engine if needed, and opens ComfyUI in your browser, where the workflow has its own timeline editor. Open it from the Workflows list (press W).")
        self.full_btn.clicked.connect(lambda: open_full(self))
        self.vbox.insertWidget(7, self.full_btn)
        self.finish = combo(["Finish: as made", "Finish: 1080p (smooth)", "Finish: 4K (smooth)", "Finish: 1080p (RTX, Visual Enhancer)", "Finish: 4K (RTX, Visual Enhancer)", "Finish: 1080p (AI picture model)", "Finish: 4K (AI picture model)"], t)
        self.finish.setToolTip("Enlarges the finished video at the end. RTX needs your own copy of Visual Enhancer (VE_CLI.exe) and an NVIDIA RTX card; set its location on the Video Upscaler card. If it is missing, the built-in smooth upscaler is used.")
        self.calm = combo(["Flicker: leave as made", "Flicker: calm (soft)", "Flicker: calm (strong, may soften fast motion)", "Texture: steady noise, keep detail, add fine film grain", "Texture: stronger, for plastic-looking skin and mushy surfaces"], t)
        self.calm.setToolTip("Smooths leaves, grass and other fine detail that flicker from frame to frame, over time and not across the frame.")
        row2(self, [self.finish, self.calm])
        from PySide6.QtWidgets import QCheckBox as _CB
        self.match = _CB("Match the source detail")
        self.match.setChecked(True)
        self.match.setToolTip("When the clip is enlarged at the end, the shapes, layout, colour and light are kept exactly from the clip before the enlarging; only the fine detail comes from the enlarger. It cannot redraw or move what you made. Switch off for the enlarger's own look.")
        self.lora_rows, self._lora_model = [], None
        self.lrow = QWidget()                               # steps and up to 6 LoRAs, added on the card (not inside the model)
        lv = QVBoxLayout(self.lrow)
        lv.setContentsMargins(0, 0, 0, 0)
        lv.setSpacing(4)
        top = QHBoxLayout()
        self.add_lora_btn = QPushButton("+ Add LoRA")
        self.add_lora_btn.setToolTip("Add a LoRA (speed, style, camera, look). Up to 6. They are added for this card only, not inside the model.")
        self.add_lora_btn.clicked.connect(lambda: (self.add_lora_row(), t()))
        self.find_lora_btn = QPushButton("Find my LoRAs...")
        self.find_lora_btn.setToolTip("Point to the folder where your LoRAs already are. They then show in every LoRA list.")
        self.find_lora_btn.clicked.connect(self.find_loras)
        self.steps_sp = QSpinBox()
        self.steps_sp.setRange(0, 100)
        self.steps_sp.setPrefix("Steps ")
        self.steps_sp.setSpecialValueText("Steps auto")
        self.steps_sp.setFixedWidth(110)
        self.steps_sp.setToolTip("Number of steps. Auto follows the model's own setting; more steps give more detail and take longer.")
        self.steps_sp.valueChanged.connect(lambda _=0: t())
        top.addWidget(self.add_lora_btn)
        top.addWidget(self.find_lora_btn)
        top.addStretch(1)
        top.addWidget(self.steps_sp)
        lv.addLayout(top)
        self.lora_box = QVBoxLayout()
        self.lora_box.setSpacing(4)
        lv.addLayout(self.lora_box)
        self.vbox.insertWidget(6, self.lrow)
        self.h3.currentIndexChanged.connect(lambda _=0: self.sync_loras())
        self.info = QLabel("")
        self.info.setStyleSheet("color:#9aa0a8;font-size:11px;")
        self.info.setWordWrap(True)
        self.vbox.insertWidget(7, self.info)
        from PySide6.QtWidgets import QCheckBox
        self.h3fmt = QCheckBox("Write my words in MiniMax format")
        self.h3fmt.setChecked(True)
        self.h3fmt.setToolTip("Just type something simple. The writing assistant turns it into the full MiniMax H3 prompt (shots, camera, sound, references, and the 'already in progress' opening when it continues a clip). A prompt you already wrote in that format is sent as it is. Needs the writing assistant (Models > Voice and assistant).")
        self.h3fmt.setVisible(False)                        # no switch: this always happens
        self.vbox.insertWidget(8, self.h3fmt)
        self.add_sound_row()
        self._act_changed()
        self.refresh()

    # ----- the row of clips
    def refresh(self, keep=None):
        row = self.lst.currentRow() if keep is None else keep
        self.lst.blockSignals(True)
        self.lst.clear()
        for i, it in enumerate(self.items):
            tag = "  (reference)" if it.get("ref") else ("  (new: loop)" if it.get("loop") else ("  (new)" if it.get("gen") else ""))
            self.lst.addItem("%d.  %s%s" % (i + 1, os.path.basename(it["path"]), tag))
        if self.items:
            self.lst.setCurrentRow(max(0, min(len(self.items) - 1, row if row >= 0 else len(self.items) - 1)))
        self.lst.blockSignals(False)
        self.canvas.touch()

    def add_connected(self):
        have = {it["path"] for it in self.items}
        for v in videos_in(self.canvas, self):
            if v.path not in have and os.path.exists(v.path):
                self.items.append(dict(path=v.path, gen=False))
        self.refresh()
        self.info.setText("%d clip(s) in the row." % len(self.items))

    def remove_one(self):
        r = self.lst.currentRow()
        if 0 <= r < len(self.items):
            del self.items[r]
            self.refresh(min(r, len(self.items) - 1))

    def move(self, d):
        r = self.lst.currentRow()
        j = r + d
        if 0 <= r < len(self.items) and 0 <= j < len(self.items):
            self.items[r], self.items[j] = self.items[j], self.items[r]
            self.refresh(j)

    def _presets(self):
        import mot_studio_render as M
        return M.SETTINGS.setdefault("tl_presets", {})

    def _fill_presets(self):
        self.preset.blockSignals(True)
        self.preset.clear()
        self.preset.addItem("Presets: (none)")
        for k in self._presets():
            self.preset.addItem(k)
        self.preset.blockSignals(False)

    def save_preset(self):
        from PySide6.QtWidgets import QInputDialog
        name, ok = QInputDialog.getText(self.canvas, "Save preset", "Name for these settings:")
        if ok and name.strip():
            self._presets()[name.strip()] = dict(h3_profile=self.h3_profile_name, upk=self.upk.currentIndex(), length=self.length.currentIndex(), res=self.res.currentIndex(), draft=self.draft.currentIndex(), takes=self.takes.currentIndex(), steps=self.steps.currentIndex())
            try:
                import mot_studio_render as M
                M.save_settings()
            except Exception:
                pass
            self._fill_presets()
            self.preset.setCurrentText(name.strip())

    def load_preset(self, _i=0):
        d = self._presets().get(self.preset.currentText())
        if d:
            self.h3_profile_name = d.get("h3_profile")
            self.upk.setCurrentIndex(d.get("upk", self.upk.currentIndex()))
            self.length.setCurrentIndex(d.get("length", 1))
            self.res.setCurrentIndex(d.get("res", 0))
            self.draft.setCurrentIndex(d.get("draft", 0))
            self.takes.setCurrentIndex(d.get("takes", 0))
            self.steps.setCurrentIndex(d.get("steps", 0))

    def add_pin(self):
        from PySide6.QtWidgets import QFileDialog, QInputDialog
        p, _ = QFileDialog.getOpenFileName(self.canvas, "Pick the picture to pin", os.path.expanduser("~"), "Pictures (*.png *.jpg *.jpeg *.webp)")
        if not p:
            return
        sec, ok = QInputDialog.getDouble(self.canvas, "Pin", "At which second of the NEW footage must it appear (the first and last second are the neighbouring clips):", 2.0, 0.9, 12.0, 2)
        if ok:
            self.pins.append(dict(path=p, sec=sec))
            self.info.setText("Pins: " + ", ".join("%s @ %.1fs" % (os.path.basename(x["path"]), x["sec"]) for x in self.pins))
            self.canvas.touch()

    def clear_pins(self):
        self.pins = []
        self.info.setText("Pins cleared.")
        self.canvas.touch()

    def next_take(self):
        r, it = self._picked()
        if it is None:
            return
        alts = it.get("alts") or []
        if not alts:
            self.info.setText("This clip has no other takes. Set Takes to 2 or more, then Extend, Bridge, Loop or Prepend.")
            return
        alts.append(dict(path=it["path"], recipe=it.get("recipe")))
        nxt = alts.pop(0)
        it["path"], it["recipe"] = nxt["path"], nxt.get("recipe")
        it["alts"] = alts
        self.refresh(r)
        self.info.setText("Swapped to the next take. Set the action to Join only and press Make it to export.")

    def toggle_ref(self):
        r, it = self._picked()
        if it is None:
            return
        it["ref"] = not it.get("ref")
        self.refresh(r)

    def _cut_secs(self, src, dst, t0, t1):
        run_ffmpeg(["-i", src, "-ss", "%.3f" % t0] + (["-to", "%.3f" % t1] if t1 else []) + ["-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-c:a", "aac", dst], 900)

    def _picked(self):
        r = self.lst.currentRow()
        if not (0 <= r < len(self.items)):
            self.info.setText("Pick a clip in the row first.")
            return None, None
        return r, self.items[r]

    def trim_one(self):
        from PySide6.QtWidgets import QInputDialog
        r, it = self._picked()
        if it is None:
            return
        secs = node_vedit._clip_info(it["path"])[0] or 0
        t0, ok = QInputDialog.getDouble(self.canvas, "Trim", "Cut this many seconds off the START:", 0.0, 0.0, max(0.0, secs - 0.5), 2)
        if not ok:
            return
        t1, ok = QInputDialog.getDouble(self.canvas, "Trim", "Cut this many seconds off the END:", 0.0, 0.0, max(0.0, secs - t0 - 0.5), 2)
        if not ok or (t0 == 0 and t1 == 0):
            return
        out = new_video_path(self.canvas, "trim")
        self._cut_secs(it["path"], out, t0, (secs - t1) if t1 else 0)
        make_poster(out)
        self.items[r] = dict(path=out, gen=False)
        self.refresh(r)

    def split_one(self):
        from PySide6.QtWidgets import QInputDialog
        r, it = self._picked()
        if it is None:
            return
        secs = node_vedit._clip_info(it["path"])[0] or 0
        t, ok = QInputDialog.getDouble(self.canvas, "Split", "Split after how many seconds:", secs / 2, 0.2, max(0.3, secs - 0.2), 2)
        if not ok:
            return
        a, b = new_video_path(self.canvas, "split_a"), new_video_path(self.canvas, "split_b")
        self._cut_secs(it["path"], a, 0, t)
        self._cut_secs(it["path"], b, t, 0)
        make_poster(a)
        make_poster(b)
        self.items[r:r + 1] = [dict(path=a, gen=False), dict(path=b, gen=False)]
        self.refresh(r)

    def _act_changed(self):
        a = self.action.currentIndex()
        self.length.setVisible(a not in (3, 5))
        self.prompt.setVisible(a not in (3, 5))
        self.ratio.setVisible(a == 6)
        self.info.setText(("Pick a clip, say what happens next, then press Generate." if a == 0 else
                           "Pick the first of the two clips, say what happens in between, then press Generate." if a == 1 else
                           "Say how the last clip leads back to the first, then press Generate." if a == 2 else "Pick a clip, say what happens just before it, then press Generate." if a == 4 else "Write the scene. Every connected picture (up to 9), every clip marked Ref (up to 3, with their sound) and every connected audio (up to 3) is a reference: call them @picturename, @ref1, @ref2 or @audioname in the prompt. The result is added to the row." if a == 6 else "Seed hunt: switch it on below and press Generate. The drafts appear under the button: click one to watch it, then Add to timeline on the one you like." if a == 5 else "Press Make it to put the clips together, one after the other, with plain cuts."))
        self.canvas.touch()

    def empty_text(self):
        return "Connect your clips, press Add connected clips,\nthen Extend, Bridge or Loop"

    def run_label(self):
        return "Make it"

    def is_local(self):
        return False

    def extra_json(self):
        return dict(items=self.items, arch_reference=dict(self.arch_reference), full_takes=self.full_takes, fixed_seed=self.fixed_seed, enhance_options=dict(self.enhance_options), h3_profile=self.h3_profile_name, upk=self.upk.currentIndex(), anchor=self.anchor.currentIndex(), finish=self.finish.currentIndex(), calm=self.calm.currentIndex(), loras=[[nm, w] for nm, w in self.local_extras()[1]], lora_model=self._lora_model, steps_n=self.steps_sp.value(), ratio=self.ratio.currentIndex(), pins=self.pins, draft=self.draft.currentIndex(), takes=self.takes.currentIndex(), steps=self.steps.currentIndex(), prompt=self.prompt.toPlainText(), h3fmt=self.h3fmt.isChecked(), match=self.match.isChecked(), action=self.action.currentIndex(), length=self.length.currentIndex(), res=self.res.currentIndex(),
                    h3=(self.h3.currentText() if self.h3.currentIndex() > 0 else self._h3_pref), prompt_h=self.prompt_h, prompt_pt=self.prompt_pt, neg=self.neg.toPlainText(), vol=self.vol_sl.value(), muted=self.mute_btn.isChecked())

    def load_extra(self, d):
        self.items = [dict(it) for it in (d.get("items") or []) if isinstance(it, dict) and it.get("path")]
        self.prompt.setPlainText(d.get("prompt", ""))
        self.neg.setPlainText(d.get("neg", ""))
        self.h3fmt.setChecked(True)
        self.match.setChecked(bool(d.get("match", True)))
        self.ratio.setCurrentIndex(int(d.get("ratio", 0)))
        self.finish.setCurrentIndex(int(d.get("finish", 0)))
        self.anchor.setCurrentIndex(int(d.get("anchor", 0)))
        self.upk.setCurrentIndex(int(d.get("upk", 2)))
        self.calm.setCurrentIndex(int(d.get("calm", 0)))
        self.clear_lora_rows()
        self._lora_model = d.get("lora_model")
        for nm, wt in (d.get("loras") or []):
            self.add_lora_row(nm, wt)
        self.steps_sp.setValue(int(d.get("steps_n", 0)))
        self.pins = [dict(x) for x in (d.get("pins") or []) if isinstance(x, dict) and x.get("path")]
        self.draft.setCurrentIndex(int(d.get("draft", 0)))
        self.arch_reference = dict(d.get("arch_reference") or {})
        self.full_takes = d.get("full_takes") is True
        seed = d.get("fixed_seed",-1)
        self.fixed_seed = seed if isinstance(seed,int) and 0 <= seed < 2147483647 else -1
        self.enhance_options = mot_enhance.settings(d.get("enhance_options"))
        self.takes.setCurrentIndex(int(d.get("takes", 0)))
        self.steps.setCurrentIndex(int(d.get("steps", 0)))
        self.action.setCurrentIndex(int(d.get("action", 0)))
        self.length.setCurrentIndex(int(d.get("length", 1)))
        self.res.setCurrentIndex(int(d.get("res", 0)))
        self.h3_profile_name = d.get("h3_profile")
        if not any(key in d for key in ("draft","res","upk","items","tl_model")):
            hp.apply(self, hp.PROFILES[1])
        self._h3_pref = d.get("h3", "") or ""
        self.fill_models([])
        self.vol_sl.setValue(int(d.get("vol", 90)))
        self.mute_btn.setChecked(bool(d.get("muted", False)))
        if d.get("prompt_h"):
            self.set_prompt_h(max(120, d["prompt_h"]), keep_card=True)
        if d.get("prompt_pt"):
            self.set_prompt_pt(d["prompt_pt"])
        self.refresh()


def open_full(g):
    """Sets up the obvpm Timeline (bundled node packs and workflow, no download) in the engine and opens ComfyUI in the browser."""
    import webbrowser
    import mot_studio_render as M
    import obvpm_setup as O
    url, folder = M.comfy_target()
    if not O.comfy_main(folder) or not os.path.isdir(O.comfy_main(folder)):
        g.status.setText("ComfyUI's folder was not found. Install the built-in engine, or set the folder under Models.")
        return
    g.full_btn.setEnabled(False)
    g.status.setText("Setting up the obvpm Timeline...")

    def job():
        try:
            changed, notes, name = O.install(folder)
            if changed:
                M.restart_engine_later()                    # new node packs are only seen after a restart
                time.sleep(2)
            msg = M.ensure_comfy(url, folder)
            if msg:
                return ("error", msg)
            return ("ok", (notes, name))
        except Exception as ex:
            return ("error", str(ex))

    th = M._Bg(job, g)
    g._bg = th

    def done(r):
        g.full_btn.setEnabled(True)
        if not r or r[0] != "ok":
            g.status.setText("Could not set up the timeline: %s" % (r[1] if r else "unknown error"))
            return
        notes, name = r[1]
        webbrowser.open(url)
        g.status.setText("Opened ComfyUI in your browser. Press W there and open '%s'. %s" % (name, " ".join(notes)))
    th.got.connect(done)
    th.start()


def run_timeline(c, g):
    import mot_studio_render as M
    import model_kits
    import video_workflows as VW
    from comfy_client import ComfyClient, ComfyError, fill_workflow
    if not g.items:
        g.add_connected()
    allv = [dict(it) for it in g.items if os.path.exists(it["path"])]
    refs = [it for it in allv if it.get("ref")][:3]
    items = [it for it in allv if not it.get("ref")]
    act = g.action.currentIndex()
    if not items and act != 6:
        g.status.setText("Connect your clips and press Add connected clips first (or choose Generate).")
        return False
    row = g.lst.currentRow()
    pk = g.items[row]["path"] if 0 <= row < len(g.items) else ""
    sel = next((i for i, it in enumerate(items) if it["path"] == pk), len(items) - 1)
    sel = max(0, min(len(items) - 1, sel)) if items else 0
    if act == 1 and sel + 1 >= len(items):
        g.status.setText("Bridge needs a clip after the picked one. Pick an earlier clip.")
        return False
    if act == 2 and any(it.get("loop") for it in items):
        g.status.setText("This row already has a loop. Remove the loop clip first.")
        return False
    if act == 3 and len(items) < 2:
        g.status.setText("Join needs at least two clips.")
        return False
    if act == 5 and not (items[sel].get("gen") and items[sel].get("recipe")):
        g.status.setText("Pick a clip that was made here (marked 'new') to remake it.")
        return False
    own = g.prompt.toPlainText().strip()
    import prompt_tools
    neg_txt = prompt_tools.neg_of(g)
    if act not in (3, 5) and not own:
        g.status.setText("Say what happens %s." % ("next" if act == 0 else "just before" if act == 4 else "in between"))
        return False
    w = None
    names = g.h3_names()
    pick = g.h3.currentText() if g.h3.currentIndex() > 0 else ""
    if act != 3:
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
    base = "\n".join(texts + ([own] if own else [])).strip()
    pics_all = pics_in(c, g)
    pics = pics_all[:9]
    auds = audios_in(c, g)[:3]
    if len(pics_all) > 9:
        g.info.setText("%d pictures are connected. MiniMax H3 takes 9, so only the first 9 are used." % len(pics_all))

    class _R:
        def __init__(self, t):
            self.title = t
    rvn = [_R("ref%d" % (i + 1)) for i in range(len(refs))]
    if act != 3:
        base = VW.tag_prompt(base, pics, rvn, auds)
        if pics and "<Picture" not in base:                 # pictures not named in the description are still used as references
            base = "Reference pictures: " + ", ".join("<Picture %d>" % (i + 1) for i in range(len(pics))) + ". " + base
    vary_camera = hq.can_vary(own+" "+" ".join(texts),act,refs) and not g.pins
    lock = dict(g.arch_reference) if act != 3 else {}
    if act == 5:
        lock = dict(items[sel]["recipe"].get("arch_reference") or {})
    paths = [p.path for p in pics]
    if act==5 and "original_images" in items[sel]["recipe"]:
        paths = list(items[sel]["recipe"]["original_images"])
        if not all(os.path.isfile(path) for path in paths):
            g.status.setText("An original H3 image is missing. Restore it before remaking this take.")
            return False
    original_images = list(paths)
    try:
        constraints, crop = arch_reference.guidance(lock,paths)
        if constraints:
            if lock.get("order",paths) != paths:
                raise ValueError("Restore the original reference order to remake this take.")
            lock["order"] = paths
    except (ValueError,KeyError,TypeError) as exc:
        g.status.setText(str(exc))
        return False
    h3_on, wkey = False, None
    if act not in (3, 5) and base.strip() and g.h3fmt.isChecked():
        import h3_prompt
        if not h3_prompt.already_formatted(base):
            import ai_ui
            import local_ai
            wkey = ai_ui.llm_key_local()
            if local_ai.llm_ready(wkey) or ai_ui.ensure_llm(c.window(), c.win):
                h3_on = True
            else:
                wkey = None
                g.status.setText("Writing assistant not installed: your words are sent as they are.")
    res = g.res.currentText()
    li = g.length.currentIndex()
    secs_n = g.secs.value() if hasattr(g, "secs") else None
    url, folder = M.comfy_target()
    wf_text = json.dumps(w["wf"]) if w else ""
    draft = g.draft.currentIndex() in (1, 3)                 # previews at half size (seed hunt)
    dual = g.draft.currentIndex() in (2, 3)                  # whatever is made for real (every action, Remake, Add to timeline) goes through dual stage
    fixed_seed = g.fixed_seed
    enhance_options = mot_enhance.with_references(g,g.enhance_options)
    if enhance_options.get("mode") in (2,3) and enhance_options.get("fusion_image")!="off":
        enhance_options["references"] = list(dict.fromkeys(original_images+enhance_options["references"]))
    n_takes = g.takes.currentIndex() + 1
    n_chain = (g.steps.currentIndex() + 1) if act == 0 else 1
    if n_chain > 1:
        n_takes = 1
    pins = [dict(x) for x in g.pins if os.path.exists(x["path"])]
    ratio = g.ratio.currentText()
    profile = hp.current(g) if act != 3 else None
    if profile and g.full_takes:
        draft = False  # the normal dual-stage pass runs for each seed before review
    upk = g.upk.currentIndex()
    up2d = upk == 1
    steps_, loras_ = g.local_extras()
    __import__("tela_engine").use_card(loras_, steps_)
    ctx = (items[sel].get("ctx", CTX) if act == 5 else (5 if g.anchor.currentIndex() == 1 else CTX))

    g._lt = _LiveTakes(g)                                  # made here on the window thread (work() runs on another one)

    def work(prog):
        import node_media
        prog("Preparing the clips...")
        st = VW.video_settings(w["wf"]) if w else {"grid": 32, "fps": 24, "step": 17, "offset": 5}
        if act == 6 or not items:
            wd, ht = VW.sizes(ratio, res.split()[0], st["grid"])
            aspect = tuple(map(float, ratio.split(":"))) if re.fullmatch(r"[1-9]\d*:[1-9]\d*", ratio) else (wd, ht)
        else:
            secs0, w0, h0 = node_vedit._clip_info(items[0]["path"])
            _n, wd, ht = node_vedit.h3_grid(secs0, w0, h0, res)
            aspect = (w0, h0) if min(w0,h0) > 0 else (wd,ht)
        if profile:
            # Preserve the intended aspect when remaking a grid-rounded draft.
            if act == 5:
                aspect = (items[sel].get("recipe") or {}).get("aspect") or aspect
            low, (wd,ht) = profile.dimensions(*aspect)
        elif draft or dual:                                         # half of it must sit on the 32 grid
            wd, ht = max(64, wd // 64 * 64), max(64, ht // 64 * 64)
        tmp = tempfile.mkdtemp()
        norm = []
        for k, it in enumerate(items):
            if c._stopped:
                raise ComfyError("Stopped.")
            prog("Preparing clip %d of %d..." % (k + 1, len(items)))
            dst = os.path.join(tmp, "n%d.mp4" % k)
            _norm(it["path"], dst, wd, ht)
            norm.append(dst)
        new_items, new_norm = list(items), list(norm)
        recipe = dict(items[sel].get("recipe") or {}) if act == 5 else {}
        soft,metrics = {},{}
        pngs = []
        if act != 3 and paths:
            prog("Preparing H3 references from original images…")
            count = len(paths)+bool(crop)
            pngs = [hq.reference(path,wd,ht,count) for path in paths]
            if crop:
                pngs.append(hq.reference(lock["path"],wd,ht,count,crop))
        if act != 3:
            a = None if act in (4, 5, 6) else (len(items) - 1 if act == 2 else sel)
            b = sel if act == 4 else (0 if act == 2 else (sel + 1 if act == 1 else None))
            head = recipe.get("head") if act == 5 and recipe.get("head") and os.path.exists(recipe["head"]) else None
            if a is not None:
                nA = _frames(norm[a])
                head = os.path.join(tmp, "head.mp4")
                _cut(norm[a], head, max(0, nA - ctx), min(ctx, nA))
            tail = None
            total = recipe.get("total", EXT_TOTAL[li]) if act == 5 else total_for(act, secs_n, li, ctx, st)
            if act == 5 and recipe.get("tail") and os.path.exists(recipe["tail"]):
                tail = recipe["tail"]
            if b is not None:
                nB = _frames(norm[b])
                tail = os.path.join(tmp, "tail.mp4")
                _cut(norm[b], tail, 0, min(ctx, nB))
            import tela_engine as TE
            tela_only = bool(not profile and TE.enabled() and "MiniMaxH3" in wf_text and not (dual and up2d))
            if not tela_only:                                         # ComfyUI is only started when Tela cannot make this clip (or fails)
                prog("Starting the engine...")
                msg = M.ensure_comfy(url, folder)
                if msg:
                    raise RuntimeError(msg)
            if dual and up2d and (act == 5 or not draft):
                import obvpm_setup as _O
                msg = _O.ready_2d_upscaler(folder, url, prog)
                if msg:
                    raise RuntimeError(msg)
            wf_run = w["wf"]
            if "RenderStudio/" in wf_text:
                wf_run = VW.strip_loras(wf_run)
                if loras_:
                    wf_run = VW.customize(wf_run, loras=loras_)
                wf_run = VW.quality(wf_run, VW.QUALITIES[0], "rs_nospeed" not in wf_text)
                if steps_:
                    wf_run = VW.customize(wf_run, steps=steps_)
            elif loras_ or steps_:
                wf_run = VW.customize(wf_run, steps=steps_, loras=loras_)
            import engine as _eng
            if "RenderStudio/" in wf_text and not M.SETTINGS.get("one_gpu"):
                wf_run = VW.multigpu(wf_run, _eng.gpu_count())
            import model_kits
            if "MiniMaxH3" in wf_text and not tela_only:
                if model_kits.ensure_preview_decoder(prog):          # the tiny taeh3 decoder that draws the live preview, downloaded once; the engine restarts to see it
                    M.restart_engine_later()
                    msg_p = M.ensure_comfy(url, folder)                          # the engine is back up, with the preview decoder
                    if msg_p:
                        raise RuntimeError(msg_p)
            cl, names_v, names_a = None, [], []
            stamp = int(time.time())

            def comfy_ready():
                """Starts ComfyUI and sends the references to it (done up front, or only when Tela fails)."""
                nonlocal cl, wf_run, names_v, names_a
                if cl is not None:
                    return
                msg_ = M.ensure_comfy(url, folder)
                if msg_:
                    raise RuntimeError(msg_)
                import model_kits as _mk
                if "MiniMaxH3" in wf_text and _mk.ensure_preview_decoder(prog):
                    M.restart_engine_later()
                    msg_p = M.ensure_comfy(url, folder)
                    if msg_p:
                        raise RuntimeError(msg_p)
                cl = ComfyClient(url)
                names_v = []
                for k, rv in enumerate(refs):
                    rt = os.path.join(tmp, "ref%d.mp4" % k)
                    run_ffmpeg(["-i", rv["path"], "-t", "15", "-r", "24", "-c:v", "libx264", "-crf", "12", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", rt], 600)
                    names_v.append((cl.upload("rs_tl_%d_ref%d.mp4" % (stamp, k), open(rt, "rb").read()), has_audio(rt) is not False))
                names_a = [cl.upload("rs_tl_%d_a%d%s" % (stamp, k, os.path.splitext(a_.path)[1] or ".mp3"), open(a_.path, "rb").read()) for k, a_ in enumerate(auds)]
                if (pngs or names_v or names_a) and not any(isinstance(n_, dict) and n_.get("class_type") == "MiniMaxH3ReferenceToVideo" for n_ in wf_run.values()):
                    raise RuntimeError("This model cannot take reference pictures, videos or audio, so they would be ignored. Pick a MiniMax H3 reference model, or disconnect the references.")
                if pngs or names_v or names_a:
                    prog("Sending %d picture(s), %d video(s) and %d audio file(s) as references..." % (len(pngs), len(names_v), len(names_a)))
                    wf_run = VW.set_references(wf_run, [cl.upload("rs_tl_%d_%d.png" % (stamp, k), png) for k, png in enumerate(pngs)], names_v, names_a)
            if not tela_only:
                comfy_ready()
            base0 = base
            if h3_on:
                import h3_prompt
                import local_ai
                n_new = secs_of(act, total, ctx)
                prog("Writing the prompt in MiniMax format...")
                imgs = []
                try:
                    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt as _Qt
                    from PySide6.QtGui import QImage
                    for png in pngs[:2]:
                        im = QImage.fromData(png)
                        if im.width() > 768 or im.height() > 768:
                            im = im.scaled(768, 768, _Qt.AspectRatioMode.KeepAspectRatio, _Qt.TransformationMode.SmoothTransformation)
                        ba, bf = QByteArray(), QBuffer()
                        bf.setBuffer(ba)
                        bf.open(QIODevice.OpenModeFlag.WriteOnly)
                        im.save(bf, "JPEG", 88)
                        bf.close()
                        imgs.append(bytes(ba))
                except Exception:
                    imgs = []
                mode_ = "ref" if pngs else "text"
                try:
                    wr = h3_prompt.write(local_ai.Llm.chat, wkey, base0, n_new, mode_, len(pngs), len(refs), len(auds), False, prog, imgs)
                    local_ai.Llm.stop()
                except Exception as ex:
                    prog("Could not write the MiniMax prompt (%s): your words are sent as they are." % str(ex)[:70])
                    wr = base0
                if wr != base0 and act in (0, 1, 2, 4):
                    wr = h3_prompt.continue_in_progress(wr, act)
                base0 = wr
            if neg_txt and act != 5:                                   # the negative prompt: "Avoid showing: ..." inside the MiniMax description
                base0 = prompt_tools.add_to_prompt(base0, neg_txt, "MiniMaxH3" in wf_text)
            base_p = recipe.get("prompt", base0) if act == 5 else base0
            if (profile or "MiniMaxH3" in wf_text) and act != 5:
                base_p = hp.guided(base_p)
            if constraints and act != 5:
                base_p += "\n" + constraints
            g.last_prompt = base_p
            g.prompt.setToolTip("Prompt sent to MiniMax for the last clip:\n\n"+base_p)
            # Chained extensions have no draft picker. Render each final directly.
            dr = draft and act != 5 and not (profile and n_chain > 1)
            nt, nc = (1, 1) if act == 5 else (n_takes, n_chain)
            pin_src = [dict(path=x[0], sec=x[1]) for x in recipe.get("pins", [])] if act == 5 else pins
            pin_names, pin_local = [], []
            for k, pn in enumerate(pin_src):
                lo = ctx if head else 1
                hi = total - (ctx + 1 if tail else 1)
                if not os.path.exists(pn["path"]):
                    continue
                idx = max(lo, min(hi, int(round(pn["sec"] * 24))))
                pin_local.append((pn["path"], idx, k))
                if cl is not None:
                    pin_names.append((cl.upload("rs_tl_%d_pin%d.png" % (stamp, k), open(pn["path"], "rb").read()), idx))
            def o_head(o):
                return o[3]
            made = []                                       # [(path, normalised path)] one per chain step

            # Detect once per shot, not per take. Preserve other presets and
            # avoid adding an implicit frame guide to extensions or pinned shots.
            line_input = (dual and upk==0 and not tela_only and not steps_ and
                          "MiniMaxH3ReferenceToVideo" in wf_text and len(pngs)==1 and
                          not refs and not pin_local and min(wd,ht)>=960 and
                          hq.repeating_lines(pngs[0]))

            line_finals = set()
            v2_finals = set()
            use_v2 = dual and not dr and not tela_only and "MiniMaxH3" in wf_text
            if use_v2 and not hp.supports_v2(cl):
                prog("H3 · standard dual stage · restart the local engine to enable V2")
                use_v2 = False

            def take_recipe(o, end):
                return dict(head=o[3], tail=end, seed=o[2], total=total, prompt=o[4],
                            aspect=aspect, arch_reference=lock, original_images=original_images,
                            line_final=o[0] in line_finals, generation_v2=o[0] in v2_finals,
                            draft_quality=metrics.get(o[0],{}) if dr else recipe.get("draft_quality",{}),
                            pins=[(x["path"], x["sec"]) for x in pin_src])

            def gen_one(hd, tl, seed, label):
                import tela_engine as TE
                if tela_only:
                    try:
                        tdir = tempfile.mkdtemp(prefix="telatl_")
                        trefs = []
                        for k_, pb in enumerate(pngs[:9]):
                            fp_ = os.path.join(tdir, "p%d.png" % k_)
                            open(fp_, "wb").write(pb)
                            trefs.append(fp_)
                        trefs += [r_["path"] for r_ in refs] + [a_.path for a_ in auds]
                        pins_csv = ""
                        if pin_local:                                 # painted pictures pinned to a frame: extra reference pictures with a frame number
                            n_plain = len(trefs)
                            trefs += [pl[0] for pl in pin_local]
                            pins_csv = ",".join(["none"] * n_plain + [str(pl[1]) for pl in pin_local])
                        cv, mk = ("", "")
                        if hd or tl:                                  # clips that continue from or join other clips: the old frames are kept (black in the mask), the new ones made (white)
                            cv, mk = TE.fill_canvas(hd, tl, ctx, total, wd, ht, tdir)
                        sd = lambda s_: prog(label_text(label) + s_)
                        stp = lambda: c._stopped
                        if dual and not dr:                           # dual stage: a quick small clip first, then the same clip made again at full size from it
                            sw, sh = node_vedit._fast_sizes(wd, ht)
                            if cv:
                                cv, mk = TE.fill_canvas(hd, tl, ctx, total, sw, sh, tdir)
                            small = TE.render_to(base_p, tdir, "small.mp4", sw, sh, total, seed, trefs, folder, "Tela, small version: ", sd, stp, cv, mk, None, pins_csv)
                            data = TE.render(base_p, "", wd, ht, total, seed, trefs, "", folder, lambda s_: sd("Tela, full size: " + s_), stp, small, "", 0.6, pins_csv)
                        else:
                            tw, th_ = node_vedit._fast_sizes(wd, ht) if dr else (wd, ht)
                            if cv and dr:
                                cv, mk = TE.fill_canvas(hd, tl, ctx, total, tw, th_, tdir)
                            data = TE.render(base_p, "", tw, th_, total, seed, trefs, "", folder, sd, stp, cv, mk, None, pins_csv)
                        gp = save_clip(c, data, None)
                        gn = os.path.join(tmp, "gen_%s.mp4" % label)
                        _norm(gp, gn, wd, ht)
                        return gp, gn
                    except Exception as ex:
                        if c._stopped or str(ex) == "Stopped.":
                            raise ComfyError("Stopped.")
                        TE.stop_server()
                        prog("Tela could not make it (%s): using ComfyUI." % str(ex)[:140])
                comfy_ready()
                if pin_local and not pin_names:
                    pin_names.extend((cl.upload("rs_tl_%d_pin%d.png" % (stamp, pl[2]), open(pl[0], "rb").read()), pl[1]) for pl in pin_local)
                hname = cl.upload("rs_tl_%d_%s_head.mp4" % (stamp, label), open(hd, "rb").read()) if hd else None
                tname = cl.upload("rs_tl_%d_%s_tail.mp4" % (stamp, label), open(tl, "rb").read()) if tl else None
                wf = VW.h3_context(wf_run, hname, tname, ctx) if (hname or tname) else json.loads(json.dumps(wf_run))
                if wf is None:
                    raise RuntimeError("This MiniMax H3 workflow cannot be used for the timeline. Pick a MiniMax H3 reference model.")
                wf = VW.h3_pins(wf, pin_names)
                original_ids = set(wf)
                refined = False
                lw, lh = wd, ht
                if dr or dual:
                    lw, lh = low if profile else node_vedit._fast_sizes(wd, ht)
                    adapted = False
                    if line_input and not hname and not tname:
                        first = hp.line_stage(wf,(lw,lh),(wd,ht),steps_)
                        adapted = first!=(lw,lh)
                        lw,lh = first
                        if adapted:
                            prog(f"H3 · repeating lines · {lw}×{lh}" + (" draft" if dr else f" → {wd}×{ht}"))
                    if adapted and not dr:
                        wf = hp.line_final(wf,(lw,lh),(wd,ht))
                    elif dual and not dr:
                        wf = hp.refine(wf, profile, low, (wd,ht)) if profile else VW.h3_dual(wf, lw, lh, wd, ht, up2d=upk)
                    if use_v2:
                        refined = hp.adaptive(wf, original_ids, recipe.get("draft_quality"), adapted)
                        if refined:
                            prog("H3 Generation V2 · adaptive second stage")
                    if profile:
                        prog(profile.name + (" draft" if dr else " dual stage · Sharp LMS") + " %dx%d" % ((lw,lh) if dr else (wd,ht)))
                wf = VW.anyflow(wf)
                missing = model_kits.ensure_files(wf, prog, lambda: c._stopped)
                if missing:
                    raise RuntimeError("These files are missing and I do not know where to get them: %s." % ", ".join(missing[:4]))
                wf = VW.sol_decode(wf)
                wfx = json.loads(json.dumps(fill_workflow(wf, dict(prompt=base_p, seed=seed, width=(lw if dr else wd), height=(lh if dr else ht), frames=total, fps=24, image=""))))
                prog("%squeued in ComfyUI..." % label_text(label))
                g._live, g._live_step = None, (0, 0)

                def on_step(v, mx):
                    if v != -1:
                        g._live_step = (v, mx)
                stop_watch = cl.watch_previews(lambda b: setattr(g, "_live", b), on_step)
                pid = cl.queue(wfx)

                def tick(s):
                    if c._stopped:
                        cl.interrupt()
                        raise ComfyError("Stopped.")
                    mm, ss = divmod(int(s), 60)
                    prog("%sMaking the new footage on this computer...  %d:%02d%s" % (label_text(label), mm, ss, ("   " + cl.step_text()) if cl.step_text() else ""))
                try:
                    info = cl.wait(pid, tick, timeout=3600, want="video")[0]
                finally:
                    stop_watch()
                    g._live = None
                data = cl.fetch_image(info)
                if not info["filename"].lower().endswith((".mp4", ".mov", ".webm")):
                    raise RuntimeError("The engine did not return a video.")
                gp = save_clip(c, data, None)
                snd = recipe.get("snd") if act == 5 else None
                if snd and os.path.exists(snd):                 # the sound of the take you picked goes on the full-quality picture
                    gp = save_clip(c, open(mux_sound(gp, snd), "rb").read(), None)
                gn = os.path.join(tmp, "gen_%s.mp4" % label)
                if dual and not dr and adapted:
                    line_finals.add(gp)
                if refined:
                    v2_finals.add(gp)
                _norm(gp, gn, wd, ht, draft_preview=bool(profile and dr))
                return gp, gn

            def label_text(label):
                return ("(%s) " % label.replace("_", " ")) if label != "0_0" else ""
            seed0 = recipe.get("seed") if act == 5 else (fixed_seed if fixed_seed >= 0 else random.randrange(2 ** 31 - 1))
            hd = head
            base_p0 = base_p
            import h3_prompt
            rater = h3_ranking.Rater(original_images if nt>1 else []) if "MiniMaxH3" in wf_text else None
            for step in range(nc):
                outs = []
                for tk in range(nt):
                    sd = (seed0 + tk * 1000003 + step * 104729) % (2 ** 31 - 1) if act != 5 else seed0      # far apart seeds
                    base_p = h3_prompt.vary(base_p0, tk) if (nt > 1 and vary_camera and M.SETTINGS.get("seed_hunt_vary", True) and "MiniMaxH3" in wf_text) else base_p0     # a different camera move per draft
                    gp_, gn_ = gen_one(hd, tail, sd, "step%d_take%d" % (step + 1, tk + 1) if (nt > 1 or nc > 1) else "0_0")
                    if rater is not None:
                        prog(f"Checking detail and motion on take {tk+1} of {nt}…")
                        metrics[gp_] = rater.measure(gp_)
                        soft[gp_] = metrics[gp_].get("soft",False)
                        if metrics[gp_].get("sky_grid"):
                            prog("Possible grid in the sky. Inspect the upper frame before export.")
                    else:
                        soft[gp_] = hq.soft_take(gp_) if "MiniMaxH3" in wf_text else False
                    outs.append((gp_, gn_, sd, hd, base_p))
                    base_p = base_p0
                    if nt > 1 and nc == 1 and act in (0, 1, 2, 4, 6):          # seed hunt: this take goes into the takes tab as soon as it is made
                        try:
                            at_l = (sel + 1 if items else 0) if act == 6 else (len(items) if act == 2 else (sel if act == 4 else a + 1))
                            g._lt.got.emit(dict(act=act, at=at_l, draft=bool(dr), loop=(act == 2), ctx=ctx, head=bool(head) and a is not None, tail=bool(tail), live=True, total_takes=nt,
                                                takes=[dict(path=o[0], soft=soft[o[0]], recipe=take_recipe(o, tail)) for o in outs]))
                            prog("Take %d of %d is ready: look at it under Generate while the rest are made." % (len(outs), nt))
                        except Exception:
                            pass
                made.append(outs)
                if step + 1 < nc:                       # the next chain step continues from the end of this one
                    nG = _frames(outs[0][1])
                    hd = os.path.join(tmp, "chain%d.mp4" % step)
                    _cut(outs[0][1], hd, max(0, nG - ctx), min(ctx, nG))
            new_items, new_norm = list(items), list(norm)
            if (nt > 1 or (profile and dr)) and nc == 1 and act in (0, 1, 2, 4, 6):          # seed hunt: the takes wait in the strip, each with a preview joined to its neighbours
                outs = made[0]
                at = (sel + 1 if items else 0) if act == 6 else (len(items) if act == 2 else (sel if act == 4 else a + 1))
                prev_secs = 3
                takes_ = []
                for k_, o in enumerate(outs):
                    prog("Building the preview of take %d..." % (k_ + 1))
                    pcs = []
                    if o[3] and a is not None:
                        nl = _frames(norm[a])
                        lp = os.path.join(tmp, "pv%d_l.mp4" % k_)
                        _cut(norm[a], lp, max(0, nl - prev_secs * 24), min(prev_secs * 24, nl))
                        pcs.append((lp, _frames(lp), 0, (0.0, 0.0)))
                    ng = _frames(o[1])
                    pcs.append((o[1], ng, min(ctx, ng, pcs[-1][1]) if pcs else 0, (0.0, 0.0)))
                    if tail is not None:
                        nr = _frames(norm[b])
                        rp = os.path.join(tmp, "pv%d_r.mp4" % k_)
                        _cut(norm[b], rp, 0, min(prev_secs * 24, nr))
                        pcs.append((rp, _frames(rp), min(ctx, _frames(rp), ng), (0.0, 0.0)))
                    pv = new_video_path(c, "preview")
                    if len(pcs)==1:
                        # The normalized take already contains the requested picture and sound.
                        shutil.copyfile(o[1],pv)
                    else:
                        join_pieces(pcs, pv, drop_end=0)
                    make_poster(pv)
                    takes_.append(dict(path=o[0], preview=pv, soft=soft[o[0]], quality=metrics.get(o[0],{}), recipe=take_recipe(o, tail)))
                h3_ranking.rank(takes_)
                return dict(items=items + refs, pending=dict(act=act, at=at, draft=bool(dr), loop=(act == 2), ctx=ctx, head=bool(head) and a is not None, tail=bool(tail), takes=takes_))
            for step, outs in enumerate(made):
                tl_ = tail if step == len(made) - 1 else None
                mk = lambda o: take_recipe(o, tl_)
                item = dict(path=outs[0][0], soft=soft[outs[0][0]], gen=True, head=bool(o_head(outs[0])), tail=bool(tl_), loop=(act == 2 or (act == 5 and items[sel].get("loop"))), recipe=mk(outs[0]), ctx=ctx, draft=bool(dr), alts=[dict(path=o[0], recipe=mk(o)) for o in outs[1:]])
                gn = outs[0][1]
                if act == 5:
                    item["orig"] = items[sel]["path"]            # the timeline swaps the old file for this one
                    item["alts"] = [dict(a_) for a_ in (items[sel].get("alts") or [])] + item["alts"]       # the other takes of the hunt stay swappable
                    new_items[sel] = item
                    new_norm[sel] = gn
                elif act == 6:
                    at = (sel + 1 if items else 0) + step
                    new_items.insert(at, item)
                    new_norm.insert(at, gn)
                elif act == 2:
                    new_items.append(item)
                    new_norm.append(gn)
                elif act == 4:
                    new_items.insert(sel + step, item)
                    new_norm.insert(sel + step, gn)
                else:
                    new_items.insert(a + 1 + step, item)
                    new_norm.insert(a + 1 + step, gn)
        prog("Joining the clips...")
        pieces, prev = [], None
        for it, p in zip(new_items, new_norm):
            n = _frames(p)
            ov = 0
            if prev is not None:
                ov = it.get("ctx", CTX) if (it.get("gen") and it.get("head")) else (prev.get("ctx", CTX) if (prev.get("gen") and prev.get("tail")) else int(round(float(it.get("xfade", 0) or 0) * 24)))
            pieces.append((p, n, min(ov, n, pieces[-1][1] if pieces else n), (float(it.get("fade_in", 0) or 0), float(it.get("fade_out", 0) or 0))))
            prev = it
        loop = bool(new_items and new_items[-1].get("loop"))
        out = new_video_path(c, "timeline")
        join_pieces(pieces, out, drop_end=(new_items[-1].get("ctx", CTX) if loop else 0))
        make_poster(out)
        # The original was used only as H3 conditioning. Keep auto finish video-only.
        if any(any((it.get("recipe") or {}).get(k) for k in ("line_final","generation_v2")) for it in new_items):
            enhance_options.update(references=[],fusion_ai=False)
        out, notice = mot_enhance.finish(c, g, out, prog, enhance_options)           # flicker calming and the 1080p / 4K enlargement (smooth or RTX)
        if any(metrics.get(i["path"],{}).get("sky_grid") for i in new_items):
            notice = ("Possible grid in the sky. Inspect the upper frame before export. " + notice).strip()
        if any(soft.get(i["path"]) for i in new_items):
            notice = ("Possible soft focus in generated footage. Inspect before export. " + notice).strip()
        return dict(items=new_items + refs, final=out, notice=notice)

    def done(r):
        old_paths = {i["path"] for i in g.items}
        g.items = r["items"]
        if r.get("pending"):
            g.pending = r["pending"]
            g.tk_sel = next((i for i,t in enumerate(g.pending["takes"]) if t.get("rank")==1),0)
            try:
                import timeline_history
                timeline_history.push(g, r["pending"], g.prompt.toPlainText())
            except Exception:
                pass
            g.refresh()
            try:
                t0 = r["pending"]["takes"][g.tk_sel]
                video_show(g, t0.get("preview") or t0["path"])
            except Exception:
                pass
            return
        g.pending = None
        g.refresh()
        g.add_result(r["final"])
        fresh = [i["path"] for i in r["items"] if i["path"] not in old_paths and not i.get("ref") and os.path.exists(i["path"])]
        if fresh:
            video_show(g, fresh[0])                               # the top shows the clip that was just made, not the whole row
    return local_call(c, g, work, done, hq.message)


COSTERS["timeline"] = lambda c, g: "Free (this computer)"
NodeCanvas.TOOLS["timeline"] = (TimelineNode, "Video Timeline")
RUNNERS["timeline"] = run_timeline
EXTRA_ENTRIES.append(("timeline", "Video timeline", "Put clips in a row, then extend them, bridge between them or loop them with new footage and no visible cut (MiniMax H3, on this computer)", ("video", "image", "text")))
