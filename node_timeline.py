"""Video Timeline card: a row of clips you can continue (Extend), join with new footage (Bridge) or lead back into themselves (Loop), then export as one video.

It is the MiniMax H3 'timeline' idea (extend, bridge, loop) made simple. New footage is made with MiniMax H3's own clip anchors: the last CTX frames of the clip before are
anchored at the start of the new video and, for a bridge, the first CTX frames of the clip after at its end. The new video therefore begins and ends inside frames that already
exist, and the join is a dissolve over those shared frames, with the sound crossfaded the same way."""
import json
import os
import random
import re
import subprocess
import tempfile
import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QPushButton

import node_vedit
from node_canvas import COSTERS, EXTRA_ENTRIES, RUNNERS, GenNode, NodeCanvas
from node_media import SoundMixin, VideoNode, combo, has_audio, local_call, make_poster, new_video_path, pics_in, row2, run_ffmpeg, save_clip, video_paint, video_show, videos_in

CTX = 22                                                    # frames shared with a neighbour (17 + 5: the length MiniMax H3 accepts for a clip anchor)
EXT_TOTAL = (90, 141, 192)                                  # extend: frames of the new video, the first CTX of them are the clip it continues (about 2.8 / 5 / 7 s of new footage)
BRG_TOTAL = (90, 124, 158)                                  # bridge: CTX at each end are the neighbours (about 1.9 / 3.4 / 5.7 s of new footage)
ACTIONS = ("Extend: continue the selected clip", "Bridge: new footage between the selected clip and the next", "Loop: lead the last clip back into the first", "Join only: put the clips together")
LENGTHS = ("Short", "Medium", "Long")


def _flags():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def _frames(path):
    """Number of video frames in a clip (decoded, so it is exact)."""
    import node_media
    r = subprocess.run([node_media.ffmpeg_exe(), "-hide_banner", "-i", path, "-map", "0:v:0", "-f", "null", "-"], capture_output=True, text=True, creationflags=_flags())
    m = re.findall(r"frame=\s*(\d+)", r.stderr or "")
    return int(m[-1]) if m else 0


def _norm(src, dst, wd, ht):
    """The clip at one size and 24 fps (with a sound track), so every clip can be dissolved into every other."""
    vf = "scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24,format=yuv420p" % (wd, ht, wd, ht)
    try:
        run_ffmpeg(["-i", src, "-vf", vf, "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "44100", "-ac", "2", dst], 900)
    except RuntimeError:
        run_ffmpeg(["-i", src, "-vf", vf, "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-an", dst], 900)


def _cut(src, dst, start, count):
    run_ffmpeg(["-i", src, "-vf", "trim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS" % (start, start + count), "-an", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", dst], 600)


def join_pieces(pieces, out, drop_end=0):
    """pieces: [(path, frames, overlap_with_the_piece_before)]. An overlap dissolves the last frames of the piece before into the first frames of this one (video and sound);
    an overlap of 0 is a plain cut. drop_end cuts that many frames off the end (a loop). Returns the number of frames written."""
    args, vf = [], []
    for k, (p, _f, _o) in enumerate(pieces):
        args += ["-i", p]
        vf.append("[%d:v]settb=AVTB,fps=24,format=yuv420p,setpts=PTS-STARTPTS[v%d]" % (k, k))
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
    sound = all(has_audio(p) for p, _f, _o in pieces)
    af, acur = [], "[a0]"
    if sound:
        for k in range(len(pieces)):
            af.append("[%d:a]aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo,asetpts=PTS-STARTPTS[a%d]" % (k, k))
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
    """Video Timeline: clips in a row; Extend, Bridge or Loop make new footage that joins them without a visible cut."""
    kind = "timeline"
    out_type = "video"
    in_types = ("video", "image", "text")
    is_video = True
    PANEL_H = 392
    paint_body = video_paint
    show_value = video_show
    mouseDoubleClickEvent = VideoNode.mouseDoubleClickEvent
    h3_names = node_vedit.VideoEditNode.h3_names
    fill_models = node_vedit.VideoEditNode.fill_models

    def build_panel(self):
        t = self.canvas.touch
        self.items = []                                     # [{"path", "gen", "head", "tail", "loop"}]
        self._h3_pref = ""
        self.prompt.setPlaceholderText("What happens next (Extend), or in between (Bridge). Connect pictures to keep a person or a look.")
        self.model.hide()
        self.lst = QListWidget()
        self.lst.setFixedHeight(96)
        self.lst.setToolTip("The clips in order. Pick one, then choose what to do below. Pieces made by Extend, Bridge or Loop are marked 'new'.")
        self.lst.currentRowChanged.connect(lambda _=0: t())
        self.vbox.insertWidget(2, self.lst)
        br = QHBoxLayout()
        for txt, tip, fn in (("Add connected clips", "Adds the videos connected to this card to the end of the row", self.add_connected), ("Remove", "Takes the picked clip out of the row (the file stays on disk)", self.remove_one),
                             ("Up", "Moves the picked clip earlier", lambda: self.move(-1)), ("Down", "Moves the picked clip later", lambda: self.move(1))):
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
        self.res = combo(["720p", "540p (faster)", "480p (draft, fastest)"], t)
        self.res.setFixedWidth(132)
        self.res.setToolTip("Size of the new footage and of the finished video. Try 480p first, then the full size.")
        row2(self, [self.action, self.length, self.res])
        self.h3 = combo(["Automatic (the first MiniMax H3 reference model installed)"], t)
        self.vbox.insertWidget(5, self.h3)
        self.info = QLabel("")
        self.info.setStyleSheet("color:#9aa0a8;font-size:11px;")
        self.info.setWordWrap(True)
        self.vbox.insertWidget(6, self.info)
        self.add_sound_row()
        self._act_changed()
        self.refresh()

    # ----- the row of clips
    def refresh(self, keep=None):
        row = self.lst.currentRow() if keep is None else keep
        self.lst.blockSignals(True)
        self.lst.clear()
        for i, it in enumerate(self.items):
            tag = "  (new: loop)" if it.get("loop") else ("  (new)" if it.get("gen") else "")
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

    def _act_changed(self):
        a = self.action.currentIndex()
        self.length.setVisible(a < 3)
        self.prompt.setVisible(a < 3)
        self.info.setText(("Pick a clip, say what happens next, then press Make it." if a == 0 else
                           "Pick the first of the two clips, say what happens in between, then press Make it." if a == 1 else
                           "Say how the last clip leads back to the first, then press Make it." if a == 2 else "Press Make it to put the clips together, one after the other, with plain cuts."))
        self.canvas.touch()

    def empty_text(self):
        return "Connect your clips, press Add connected clips,\nthen Extend, Bridge or Loop"

    def run_label(self):
        return "Make it"

    def is_local(self):
        return False

    def extra_json(self):
        return dict(items=self.items, prompt=self.prompt.toPlainText(), action=self.action.currentIndex(), length=self.length.currentIndex(), res=self.res.currentIndex(),
                    h3=(self.h3.currentText() if self.h3.currentIndex() > 0 else self._h3_pref), prompt_h=self.prompt_h, prompt_pt=self.prompt_pt, vol=self.vol_sl.value(), muted=self.mute_btn.isChecked())

    def load_extra(self, d):
        self.items = [dict(it) for it in (d.get("items") or []) if isinstance(it, dict) and it.get("path")]
        self.prompt.setPlainText(d.get("prompt", ""))
        self.action.setCurrentIndex(int(d.get("action", 0)))
        self.length.setCurrentIndex(int(d.get("length", 1)))
        self.res.setCurrentIndex(int(d.get("res", 0)))
        self._h3_pref = d.get("h3", "") or ""
        self.fill_models([])
        self.vol_sl.setValue(int(d.get("vol", 90)))
        self.mute_btn.setChecked(bool(d.get("muted", False)))
        if d.get("prompt_h"):
            self.set_prompt_h(d["prompt_h"], keep_card=True)
        if d.get("prompt_pt"):
            self.set_prompt_pt(d["prompt_pt"])
        self.refresh()


def run_timeline(c, g):
    import mot_studio_render as M
    import model_kits
    import video_workflows as VW
    from comfy_client import ComfyClient, ComfyError, fill_workflow
    if not g.items:
        g.add_connected()
    items = [dict(it) for it in g.items if os.path.exists(it["path"])]
    if not items:
        g.status.setText("Connect your clips and press Add connected clips first.")
        return False
    act = g.action.currentIndex()
    sel = g.lst.currentRow() if g.lst.currentRow() >= 0 else len(items) - 1
    sel = max(0, min(len(items) - 1, sel))
    if act == 1 and sel + 1 >= len(items):
        g.status.setText("Bridge needs a clip after the picked one. Pick an earlier clip.")
        return False
    if act == 2 and any(it.get("loop") for it in items):
        g.status.setText("This row already has a loop. Remove the loop clip first.")
        return False
    if act == 3 and len(items) < 2:
        g.status.setText("Join needs at least two clips.")
        return False
    own = g.prompt.toPlainText().strip()
    if act < 3 and not own:
        g.status.setText("Say what happens %s." % ("next" if act == 0 else "in between"))
        return False
    w = None
    names = g.h3_names()
    pick = g.h3.currentText() if g.h3.currentIndex() > 0 else ""
    if act < 3:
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
    pics = pics_in(c, g)[:4]
    if pics and act < 3:
        base = VW.tag_prompt(base, pics, [], [])
    pngs = [c._png_of(p.path)[0] for p in pics]
    res = g.res.currentText()
    li = g.length.currentIndex()
    url, folder = M.comfy_target()
    wf_text = json.dumps(w["wf"]) if w else ""

    def work(prog):
        import node_media
        prog("Preparing the clips...")
        secs0, w0, h0 = node_vedit._clip_info(items[0]["path"])
        _n, wd, ht = node_vedit.h3_grid(secs0, w0, h0, res)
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
        if act < 3:
            a = len(items) - 1 if act == 2 else sel
            b = 0 if act == 2 else (sel + 1 if act == 1 else None)
            nA = _frames(norm[a])
            head = os.path.join(tmp, "head.mp4")
            _cut(norm[a], head, max(0, nA - CTX), min(CTX, nA))
            tail = None
            total = EXT_TOTAL[li] if act == 0 else BRG_TOTAL[li]
            if b is not None:
                nB = _frames(norm[b])
                tail = os.path.join(tmp, "tail.mp4")
                _cut(norm[b], tail, 0, min(CTX, nB))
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
            if pngs:
                wf_run = VW.set_references(wf_run, [cl.upload("rs_tl_%d_%d.png" % (stamp, k), png) for k, png in enumerate(pngs)])
            hname = cl.upload("rs_tl_%d_head.mp4" % stamp, open(head, "rb").read())
            tname = cl.upload("rs_tl_%d_tail.mp4" % stamp, open(tail, "rb").read()) if tail else None
            wf = VW.h3_context(wf_run, hname, tname, CTX)
            if wf is None:
                raise RuntimeError("This MiniMax H3 workflow cannot be used for the timeline. Pick a MiniMax H3 reference model.")
            missing = model_kits.ensure_files(wf, prog, lambda: c._stopped)
            if missing:
                raise RuntimeError("These files are missing and I do not know where to get them: %s." % ", ".join(missing[:4]))
            wfx = json.loads(json.dumps(fill_workflow(wf, dict(prompt=base, seed=random.randint(0, 2 ** 31 - 1), width=wd, height=ht, frames=total, fps=24, image=""))))
            prog("Queued in ComfyUI...")
            pid = cl.queue(wfx)

            def tick(s):
                if c._stopped:
                    cl.interrupt()
                    raise ComfyError("Stopped.")
                mm, ss = divmod(int(s), 60)
                prog("Making the new footage on this computer...  %d:%02d%s" % (mm, ss, ("   " + cl.step_text()) if cl.step_text() else ""))
            info = cl.wait(pid, tick, timeout=3600, want="video")[0]
            data = cl.fetch_image(info)
            if not info["filename"].lower().endswith((".mp4", ".mov", ".webm")):
                raise RuntimeError("The engine did not return a video.")
            gp = save_clip(c, data, None)
            gn = os.path.join(tmp, "gen.mp4")
            _norm(gp, gn, wd, ht)
            item = dict(path=gp, gen=True, head=True, tail=bool(tail), loop=(act == 2))
            if act == 2:
                new_items.append(item)
                new_norm.append(gn)
            else:
                new_items.insert(a + 1, item)
                new_norm.insert(a + 1, gn)
        prog("Joining the clips...")
        pieces, prev = [], None
        for it, p in zip(new_items, new_norm):
            n = _frames(p)
            ov = 0
            if prev is not None:
                ov = CTX if ((it.get("gen") and it.get("head")) or (prev.get("gen") and prev.get("tail"))) else 0
            pieces.append((p, n, min(ov, n, pieces[-1][1] if pieces else n)))
            prev = it
        loop = bool(new_items and new_items[-1].get("loop"))
        out = new_video_path(c, "timeline")
        join_pieces(pieces, out, drop_end=(CTX if loop else 0))
        make_poster(out)
        return dict(items=new_items, final=out)

    def done(r):
        g.items = r["items"]
        g.refresh()
        g.add_result(r["final"])
    return local_call(c, g, work, done, "Done. The clips are joined. Pick another clip to extend or bridge, or double-click to play.")


COSTERS["timeline"] = lambda c, g: "Free (this computer)"
NodeCanvas.TOOLS["timeline"] = (TimelineNode, "Video Timeline")
RUNNERS["timeline"] = run_timeline
EXTRA_ENTRIES.append(("timeline", "Video timeline", "Put clips in a row, then extend them, bridge between them or loop them with new footage and no visible cut (MiniMax H3, on this computer)", ("video", "image", "text")))
