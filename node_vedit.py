"""Video Editor card: change a clip with Beeble SwitchX (through the Comfy cloud). Keep the subject, change the setting: sunny to rainy, day to night, new background.
Auto keeps the main subject by itself; or paint the part to keep (or the part to change) on the first frame."""
import base64
import os
import time

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSlider, QVBoxLayout

import cloud_client
from markup_canvas import MarkupCanvas
from node_canvas import COSTERS, EXTRA_ENTRIES, RUNNERS, GenNode, NodeCanvas, _png
from node_media import SoundMixin, VideoNode, combo, local_call, pics_in, row2, run_ffmpeg, save_clip, video_paint, video_show, videos_in

ENGINES = ("MiniMax H3 (this computer, free)", "Beeble SwitchX (cloud, credits)")
MODES = ("Auto: keep the main subject, change the rest", "Whole frame: redraw everything (relight, restyle)", "Keep what I paint, change the rest", "Change only what I paint")
MODE_KEY = ("auto", "fill", "select", "select")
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


def vedit_paint(self, p, ir, c):
    """The clip (or the empty card), and while a run is going a big readable box on top: what it is doing now, a bar when a download has a percentage, the time so far."""
    import re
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
    PANEL_H = 296
    show_value = video_show
    paint_body = vedit_paint
    mousePressEvent = VideoNode.mousePressEvent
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
        self.fill_models([])
        self.matter = combo(["Find the subject with SAM 3 (fast, hard edge)", "LTX Alpha Gen matte (soft edges, slower, 40 GB of models)"], self._mode_changed)
        self.matter.setToolTip("How Auto finds the subject on this computer. SAM 3: type what to keep. LTX Alpha Gen: Lightricks' matte model, soft edges on hair, glass and motion blur; it works in pieces of 5 s at reduced size.")
        self.vbox.insertWidget(4, self.matter)
        self.subject = QLineEdit()
        self.subject.setPlaceholderText("Subject to keep, e.g. building, person (empty = building, person)")
        self.subject.setToolTip("Auto on this computer: the name of the subject that must stay as filmed. Several: separate with commas, e.g. person, dog. Up to 4 objects.")
        self.subject.setStyleSheet("QLineEdit{background:#0d0d0c;color:#eceef0;border:1px solid #2a2a26;border-radius:6px;padding:5px 8px;}")
        self.subject.textChanged.connect(lambda _=None: self.canvas.touch())
        self.vbox.insertWidget(5, self.subject)
        self.add_sound_row()
        self._mode_changed()

    def port_enabled(self, t):
        return True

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
        sel = self.mode.currentIndex() >= 2
        self.mask_btn.setVisible(sel)
        self.mask_lab.setVisible(sel)
        self.h3.setVisible(self.engine.currentIndex() == 0)
        auto = self.mode.currentIndex() == 0 and self.engine.currentIndex() == 0
        self.matter.setVisible(auto)
        self.subject.setVisible(auto and self.matter.currentIndex() == 0)
        self._mask_text()
        self.canvas.touch()

    def _mask_text(self):
        self.mask_lab.setText("Mask painted" if self.mask_path and os.path.exists(self.mask_path) else "No mask yet: paint one before you press Edit video")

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
        return dict(prompt=self.prompt.toPlainText(), mode=self.mode.currentIndex(), engine=self.engine.currentIndex(), res=self.res.currentIndex(), mask=self.mask_path, subject=self.subject.text(), matter=self.matter.currentIndex(), h3=(self.h3.currentText() if self.h3.currentIndex() > 0 else self._h3_pref), prompt_h=self.prompt_h,
                    prompt_pt=self.prompt_pt, vol=self.vol_sl.value(), muted=self.mute_btn.isChecked())

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        self.mode.setCurrentIndex(int(d.get("mode", 0)))
        self.engine.setCurrentIndex(int(d.get("engine", 0)))
        self.res.setCurrentIndex(int(d.get("res", 0)))
        self.mask_path = d.get("mask", "") or ""
        self.subject.setText(d.get("subject", "") or "")
        self.matter.setCurrentIndex(int(d.get("matter", 0)))
        self._h3_pref = d.get("h3", "") or ""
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
    return local_call(c, g, work, g.add_result, "Done. Click the picture to play.")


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
    short = {"720p": 720, "1080p": 1080, "540p": 544, "480p": 480}.get(res[:4], 720)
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
    use_ltx = bool(mi == 0 and not matte and g.matter.currentIndex() == 1)
    subject = (g.subject.text().strip() or "building, person") if (mi == 0 and not matte and not use_ltx) else None
    if mi >= 2 and not (g.mask_path and os.path.exists(g.mask_path)):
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
    pics = pics_in(c, g)[:3]
    base = "\n".join(texts + ([own] if own else [])).strip()
    if not base and not pics:
        g.status.setText("Say what the changed part should become, or connect a picture with the look you want.")
        return False
    if pics:
        base = VW.tag_prompt(base, pics, [], [])
    src, res = vs[0].path, g.res.currentText()
    keep_painted = (mi == 2)
    url, folder = M.comfy_target()
    wf_text = json.dumps(w["wf"])

    def work(prog):
        import node_media
        prog("Preparing the clip...")
        secs, wd0, ht0 = _clip_info(src)
        n, wd, ht = h3_grid(secs, wd0, ht0, res)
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
        if whole or subject:
            mv = sv                                   # not used: the clip's edges (whole frame) or SAM 3 (subject) steer the edit inside the engine
        elif matte or use_ltx:
            run_ffmpeg(["-i", matte or alpha_matte(c, src_ltx, n, wd, ht, tmp, prog, url, folder), "-r", "24", "-frames:v", str(n), "-vf", vf + ",format=gray,format=yuv420p", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", "-an", mv], 900)
        else:                                     # the painted frame, the same on every frame of the clip
            run_ffmpeg(["-loop", "1", "-framerate", "24", "-i", g.mask_path, "-frames:v", str(n), "-vf", vf + ":flags=neighbor,format=yuv420p", "-c:v", "libx264", "-crf", "10", "-an", mv], 900)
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
        mname = "" if (subject or whole) else cl.upload("rs_ve_%d_mask.mp4" % stamp, open(mv, "rb").read())
        wf_run = VW.h3_mask_edit(wf_run, sname, mname, invert=(keep_painted or bool(matte) or bool(subject) or use_ltx), subject=subject, whole=whole)
        if wf_run is None:
            raise RuntimeError("This MiniMax H3 workflow cannot be used for editing.")
        missing = model_kits.ensure_files(wf_run, prog, lambda: c._stopped)
        if missing:
            raise RuntimeError("These files are missing and I do not know where to get them: %s." % ", ".join(missing[:4]))
        wfx = json.loads(json.dumps(fill_workflow(wf_run, dict(prompt=base, seed=random.randint(0, 2 ** 31 - 1), width=wd, height=ht, frames=n, fps=24, image=""))))
        prog("Queued in ComfyUI...")
        pid = cl.queue(wfx)

        def tick(s):
            if c._stopped:
                cl.interrupt()
                raise ComfyError("Stopped.")
            mm, ss = divmod(int(s), 60)
            prog("Editing the clip on this computer...  %d:%02d%s" % (mm, ss, ("   " + cl.step_text()) if cl.step_text() else ""))
        info = cl.wait(pid, tick, timeout=3600, want="video")[0]
        data = cl.fetch_image(info)
        if not info["filename"].lower().endswith((".mp4", ".mov", ".webm")):
            src2, dst2 = os.path.join(tmp, "o" + os.path.splitext(info["filename"])[1]), os.path.join(tmp, "o.mp4")
            open(src2, "wb").write(data)
            run_ffmpeg(["-i", src2, "-pix_fmt", "yuv420p", dst2], 600)
            data = open(dst2, "rb").read()
        return save_clip(c, data, None)
    return local_call(c, g, work, g.add_result, "Done. Click the picture to play.")


NodeCanvas.TOOLS["vedit"] = (VideoEditNode, "Video Editor")
RUNNERS["vedit"] = run_vedit
_CLIP_SECS = {}


def _vedit_cost(c, g):
    """Free on this computer; SwitchX from the Comfy price list: 30.17 credits per 30 frames at 720p, 90.52 at 1080p (a clip is at most 240 frames)."""
    if g.engine.currentIndex() == 0:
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
EXTRA_ENTRIES.append(("vedit", "Video editor (SwitchX)", "Changes the setting of a video (sunny to rainy, day to night, new background) and keeps the subject (cloud)", ("video", "image", "text")))
