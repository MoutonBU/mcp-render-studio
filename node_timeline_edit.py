"""Video Timeline: Edit part of a clip, and the Timeline editor.

Edit part (a new action on the Video Timeline card): only a named or painted part of the picked clip is made again, the rest of the clip stays as it was.
  - name it (SAM 3 finds it and follows it through the clip), paint it on the first frame, or use a mask clip from the editor's Mask track (white = redo)
  - crop to the area: only a crop around the area goes to MiniMax H3 (so it is made at full detail), and it is put back into the full clip
  - long clips are made in windows: each window starts from the last frames of the one before, so a 30 s edit stays one continuous piece
The editor button opens the multi-track timeline (timeline_editor.py): several video and audio tracks, trims, splits, fades, Ref and Mask tracks."""
import look as _palette
import json
import math
import os
import random
import tempfile
import time

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QColor, QIcon, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSlider, QSpinBox, QVBoxLayout, QWidget
import node_media

import node_timeline as T
import node_vedit
import node_region
import timeline_history as TH

ACT_EDIT = 7
ACT_UP = 8
ACT_FACE = 9
T.ACTIONS = tuple(T.ACTIONS) + ("Edit part: redo only a named or painted area of the selected clip", "Upscale: sharpen and enlarge the selected clip inside the model (keeps its sound)", "Fix faces: redraw the face in the selected clip from a connected picture (this computer, no credits)")
CTX = T.CTX


# ------------------------------------------------------------------ plain helpers (no engine)
def window_starts(n, length, ctx=CTX):
    """Start frames of the windows that cover n frames, each `length` long (17k+5) and sharing at least ctx frames with the one before."""
    if n <= length:
        return [0]
    out, s = [0], 0
    while s + length < n:
        s = min(s + max(length // 2, length - ctx), n - length)
        out.append(s)
    return out


def window_length(n_frames, win_secs):
    """Frames per window on MiniMax H3's grid (17k+5), as near win_secs as it fits, never more than the clip has."""
    k = max(3, (int(win_secs * 24) - 5) // 17)
    L = 17 * k + 5
    while L > n_frames and k > 1:
        k -= 1
        L = 17 * k + 5
    return min(L, 17 * 21 + 5)


def feather_alpha(w, h, out, mask=None, inset=0.04):
    """The soft-edged picture the edited crop is laid back with: the painted area (grown a little, blurred) when there is one, else the crop's rectangle with soft edges."""
    img = QImage(w, h, QImage.Format.Format_Grayscale8)
    img.fill(QColor(0, 0, 0))
    if mask is not None:
        g = mask.convertToFormat(QImage.Format.Format_Grayscale8).scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        img = g
    else:
        p = QPainter(img)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(255, 255, 255))
        dx, dy = max(1, int(w * inset)), max(1, int(h * inset))
        p.drawRect(dx, dy, max(1, w - 2 * dx), max(1, h - 2 * dy))
        p.end()
    k = max(2, max(w, h) // 48)
    small = img.scaled(max(1, w // k), max(1, h // k), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    small = small.scaled(max(1, w // k // 2), max(1, h // k // 2), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    soft = small.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    soft.save(out, "PNG")
    return out


def _grab(src, t, out):
    import node_media
    node_media.run_ffmpeg(["-ss", "%.3f" % t, "-i", src, "-frames:v", "1", out], 120)
    return out


def area_of_video(c, src, secs, subject, paint, mask_clip, prog, tmp):
    """The area to redo as fractions (x0, y0, x1, y1) of the picture, joined over the whole clip. None when it cannot be found."""
    box = None
    if paint and os.path.exists(paint):
        return node_region.mask_bbox(QImage(paint))
    times = [secs * f for f in (0.0, 0.25, 0.5, 0.75, 0.98)]
    for k, t in enumerate(times):
        prog("Looking for the area (%d of %d)..." % (k + 1, len(times)))
        if mask_clip:
            fr = _grab(mask_clip, t, os.path.join(tmp, "m%d.png" % k))
            b = node_region.mask_bbox(QImage(fr))
        else:
            import node_sam
            fr = _grab(src, t, os.path.join(tmp, "f%d.png" % k))
            try:
                mp, share = node_sam.sam_mask(c, fr, subject, prog, tmp)
            except RuntimeError as ex:
                if k == 0 and "missing" in str(ex).lower():
                    raise
                continue
            b = node_region.mask_bbox(QImage(mp)) if share and share > 0 else None
        if b:
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    return box


def lay_back(orig, edited, out, rect, W, H, alpha_png=None):
    """The edited crop (or whole clip) laid over the original at rect (x, y, w, h) through a soft alpha, picture only; the sound is the original's."""
    import node_media
    x, y, w, h = rect
    if alpha_png:
        fc = "[1:v]scale=%d:%d,format=yuva420p[e];[2:v]scale=%d:%d,format=gray[a];[e][a]alphamerge[ea];[0:v][ea]overlay=%d:%d:format=auto,format=yuv420p[v]" % (w, h, w, h, x, y)
        args = ["-i", orig, "-i", edited, "-loop", "1", "-i", alpha_png, "-filter_complex", fc]
    else:
        fc = "[1:v]scale=%d:%d[e];[0:v][e]overlay=%d:%d:format=auto,format=yuv420p[v]" % (w, h, x, y)
        args = ["-i", orig, "-i", edited, "-filter_complex", fc]
    tail = ["-map", "[v]", "-shortest", "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p"]
    try:
        node_media.run_ffmpeg(args + tail + ["-map", "0:a?", "-c:a", "aac", out], 1800)
    except RuntimeError:
        node_media.run_ffmpeg(args + tail + ["-an", out], 1800)
    return out


# ------------------------------------------------------------------ the action
def run_edit_part(c, g):
    import mot_studio_render as M
    import model_kits
    import video_workflows as VW
    from comfy_client import ComfyClient, ComfyError, fill_workflow
    import node_media
    from node_media import local_call, pics_in, run_ffmpeg, save_clip
    items = [dict(it) for it in g.items if os.path.exists(it["path"]) and not it.get("ref")]
    row = g.lst.currentRow()
    pk = g.items[row]["path"] if 0 <= row < len(g.items) else ""
    sel = next((i for i, it in enumerate(items) if it["path"] == pk), len(items) - 1)
    if not items:
        g.status.setText("Connect your video, press Add connected clips, then pick it in the list.")
        return False
    own = g.prompt.toPlainText().strip()
    subject = g.ed_area.text().strip()
    paint = g.ed_paint_path if (g.ed_paint_path and os.path.exists(g.ed_paint_path)) else ""
    masks = [m for m in getattr(g, "masks", []) if os.path.exists(m)]
    mask_clip = masks[0] if (masks and not subject and not paint) else ""
    if not (subject or paint or mask_clip):
        g.status.setText("Tell me which part to change: type its name (for example: the sofa) or press Paint it instead.")
        return False
    if not own:
        g.status.setText("Say what it should become in the box above (for example: a green velvet sofa).")
        return False
    names = g.h3_names()
    pick = g.h3.currentText() if g.h3.currentIndex() > 0 else ""
    w = next((c.win.workflow_by_name(nm) for nm in ([pick] if pick else names)), None)
    if not w:
        g.status.setText("Install a MiniMax H3 reference model first (Models page: MiniMax H3 - reference to video).")
        return False
    texts, _l, _p = c._gather(g)
    base = "\n".join(texts + [own]).strip()
    pics = pics_in(c, g)[:9]
    base = VW.tag_prompt(base, pics, [], [])
    pngs = [c._png_of(p.path)[0] for p in pics]
    src = items[sel]["path"]
    res = g.res.currentText()
    keep_painted = g.ed_keep.isChecked()
    use_crop = g.ed_crop.isChecked()
    win = g.ed_win.value()
    url, folder = M.comfy_target()
    wf_text = json.dumps(w["wf"])
    steps_, loras_ = g.local_extras()
    __import__("tela_engine").use_card(loras_, steps_)

    def work(prog):
        prog("Preparing the clip...")
        secs, W, H = node_vedit._clip_info(src)
        if secs < 1.5:
            raise RuntimeError("The clip is too short to edit (under 1.5 s).")
        tmp = tempfile.mkdtemp()
        norm = os.path.join(tmp, "full.mp4")
        T._norm(src, norm, W // 2 * 2, H // 2 * 2)
        W, H = W // 2 * 2, H // 2 * 2
        N = T._frames(norm)
        area = area_of_video(c, norm, secs, subject, paint, mask_clip, prog, tmp)
        if not area:
            raise RuntimeError("I could not find %s in the clip. Try other words, or paint the area." % (("'%s'" % subject) if subject else "the area"))
        box = node_region.crop_box(area, W, H, margin=g.ed_margin.value() / 100.0, min_px=512) if use_crop and not keep_painted else None
        rect = (box.x() // 2 * 2, box.y() // 2 * 2, box.width() // 2 * 2, box.height() // 2 * 2) if box else (0, 0, W, H)
        fr = node_region.frac_rect(box, W, H) if box else (0.0, 0.0, 1.0, 1.0)
        L = window_length(N, win)
        starts = window_starts(N, L)
        _n, wd, ht = node_vedit.h3_grid(L / 24.0, rect[2], rect[3], res)
        prog("%d window(s) of %.1f s%s." % (len(starts), L / 24.0, ", cropped to the area" if box else ""))
        pm = None
        if paint:
            pm = node_region.crop_fraction(QImage(paint), fr)
            pm_path = os.path.join(tmp, "paint_crop.png")
            pm.save(pm_path, "PNG")
        msg = M.ensure_comfy(url, folder)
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
            import engine as _eng
            if not M.SETTINGS.get("one_gpu"):
                wf_run = VW.multigpu(wf_run, _eng.gpu_count())
        elif loras_ or steps_:
            wf_run = VW.customize(wf_run, steps=steps_, loras=loras_)
        cl = ComfyClient(url)
        stamp = int(time.time())
        if pngs:
            wf_run = VW.set_references(wf_run, [cl.upload("rs_ed_%d_%d.png" % (stamp, k), png) for k, png in enumerate(pngs)])
        seed = random.randint(0, 2 ** 31 - 1)
        done_w, prev_path, prev_start = [], None, 0
        for k, s in enumerate(starts):
            if c._stopped:
                raise ComfyError("Stopped.")
            tag = "window %d of %d" % (k + 1, len(starts))
            prog("Preparing %s..." % tag)
            crop = ("crop=%d:%d:%d:%d," % (rect[2], rect[3], rect[0], rect[1])) if box else ""
            vf = "trim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS,%sscale=%d:%d" % (s, s + L, crop, wd, ht)
            sv = os.path.join(tmp, "src%d.mp4" % k)
            try:
                run_ffmpeg(["-i", norm, "-vf", vf, "-af", "atrim=start=%.4f:duration=%.4f,asetpts=PTS-STARTPTS" % (s / 24.0, L / 24.0), "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-c:a", "aac", sv], 900)
            except RuntimeError:
                run_ffmpeg(["-i", norm, "-vf", vf, "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p", "-an", sv], 900)
            sname = cl.upload("rs_ed_%d_w%d_src.mp4" % (stamp, k), open(sv, "rb").read())
            mname, hname = "", None
            if mask_clip:
                mv = os.path.join(tmp, "mask%d.mp4" % k)
                run_ffmpeg(["-i", mask_clip, "-vf", "scale=%d:%d,fps=24,trim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS,%sscale=%d:%d:flags=neighbor,format=gray,format=yuv420p" % (W, H, s, s + L, crop, wd, ht), "-an", "-c:v", "libx264", "-crf", "10", mv], 900)
                mname = cl.upload("rs_ed_%d_w%d_mask.mp4" % (stamp, k), open(mv, "rb").read())
            elif paint:
                mv = os.path.join(tmp, "mask%d.mp4" % k)
                run_ffmpeg(["-loop", "1", "-framerate", "24", "-i", pm_path, "-frames:v", str(L), "-vf", "scale=%d:%d:flags=neighbor,format=yuv420p" % (wd, ht), "-c:v", "libx264", "-crf", "10", "-an", mv], 900)
                mname = cl.upload("rs_ed_%d_w%d_mask.mp4" % (stamp, k), open(mv, "rb").read())
            import tela_engine as TE
            if TE.enabled() and "MiniMaxH3" in wf_text and mname:
                try:                                              # the optional Tela engine: this window is the canvas, the mask says what to redraw
                    trefs = []
                    for k_, pb in enumerate(pngs[:9]):
                        fp_ = os.path.join(tmp, "ed_ref%d.png" % k_)
                        open(fp_, "wb").write(pb)
                        trefs.append(fp_)
                    data = TE.render(base, "", wd, ht, L, seed, trefs, "", folder, lambda s_, tag=tag: prog("%s: %s" % (tag.capitalize(), s_)), lambda: c._stopped, sv, mv + (":invert" if keep_painted else "") + ":feather=8", None, "", sv)
                    gp = save_clip(c, data, None)
                    gn = os.path.join(tmp, "win%d.mp4" % k)
                    T._norm(gp, gn, wd, ht)
                    done_w.append((gn, s))
                    prev_path, prev_start = gn, s
                    continue
                except Exception as ex:
                    if c._stopped or str(ex) == "Stopped.":
                        raise ComfyError("Stopped.")
                    prog("Tela could not edit it (%s): using ComfyUI." % str(ex)[:140])
            if k > 0 and prev_path:                                # the window starts from the end of the one before, so a long edit stays one piece
                hd = os.path.join(tmp, "head%d.mp4" % k)
                T._cut(prev_path, hd, s - prev_start, CTX)
                hname = cl.upload("rs_ed_%d_w%d_head.mp4" % (stamp, k), open(hd, "rb").read())
            wf = VW.h3_context(wf_run, hname, None, CTX) if hname else json.loads(json.dumps(wf_run))
            wf = VW.h3_mask_edit(wf, sname, mname, invert=keep_painted, subject=(subject if (subject and not paint and not mask_clip) else None)) if wf else None
            if wf is None:
                raise RuntimeError("This MiniMax H3 workflow cannot be used for editing. Pick a MiniMax H3 reference model.")
            missing = model_kits.ensure_files(wf, prog, lambda: c._stopped)
            if missing:
                raise RuntimeError("These files are missing and I do not know where to get them: %s." % ", ".join(missing[:4]))
            wfx = json.loads(json.dumps(fill_workflow(wf, dict(prompt=base, seed=seed, width=wd, height=ht, frames=L, fps=24, image=""))))
            prog("%s queued in ComfyUI..." % tag.capitalize())
            pid = cl.queue(wfx)

            def tick(sec, tag=tag):
                if c._stopped:
                    cl.interrupt()
                    raise ComfyError("Stopped.")
                mm, ss = divmod(int(sec), 60)
                prog("Editing %s on this computer...  %d:%02d%s" % (tag, mm, ss, ("   " + cl.step_text()) if cl.step_text() else ""))
            info = cl.wait(pid, tick, timeout=3600, want="video")[0]
            data = cl.fetch_image(info)
            if not info["filename"].lower().endswith((".mp4", ".mov", ".webm")):
                raise RuntimeError("The engine did not return a video.")
            gp = save_clip(c, data, None)
            gn = os.path.join(tmp, "win%d.mp4" % k)
            T._norm(gp, gn, wd, ht)
            done_w.append((gn, s))
            prev_path, prev_start = gn, s
        prog("Joining the windows...")
        pieces, prev_end = [], 0
        for k, (gn, s) in enumerate(done_w):
            n = T._frames(gn)
            pieces.append((gn, n, 0 if k == 0 else max(0, min(n, prev_end - s)), (0.0, 0.0)))
            prev_end = s + n
        edited = os.path.join(tmp, "edited.mp4")
        T.join_pieces(pieces, edited)
        prog("Putting the edit back into the clip...")
        alpha = None
        if paint and box:
            alpha = feather_alpha(rect[2], rect[3], os.path.join(tmp, "alpha.png"), mask=pm)
        elif paint:
            alpha = feather_alpha(W, H, os.path.join(tmp, "alpha.png"), mask=QImage(paint))
        elif box:
            alpha = feather_alpha(rect[2], rect[3], os.path.join(tmp, "alpha.png"))
        out = node_media.new_video_path(c, "edit")
        lay_back(norm, edited, out, rect, W, H, alpha)
        node_media.make_poster(out)
        return dict(path=out, sel=sel, orig=src)

    def done(r):
        it = dict(path=r["path"], gen=True, edited=True, orig=r["orig"])
        real = [i for i, x in enumerate(g.items) if x["path"] == r["orig"]]
        if real:
            g.items[real[0]] = it
        else:
            g.items.append(it)
        g.refresh()
        g.add_result(r["path"])
    return local_call(c, g, work, done, "Done. The area is redone and the rest of the clip is as it was. The original file is still on disk.")


# ------------------------------------------------------------------ card
_orig_build = T.TimelineNode.build_panel
_orig_act = T.TimelineNode._act_changed
_orig_extra = T.TimelineNode.extra_json
_orig_load = T.TimelineNode.load_extra
_orig_refresh = T.TimelineNode.refresh


def _paint_area(self):
    import node_brush
    row = self.lst.currentRow()
    if not (0 <= row < len(self.items)) or not os.path.exists(self.items[row]["path"]):
        self.status.setText("Pick the clip first.")
        return
    folder = self.canvas.win.outputs_dir()
    os.makedirs(folder, exist_ok=True)
    fr = os.path.join(folder, "edit_frame_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
    try:
        _grab(self.items[row]["path"], 0.0, fr)
    except RuntimeError as ex:
        self.status.setText("Could not read the clip: %s" % str(ex)[:120])
        return
    start = QImage(self.ed_paint_path) if (self.ed_paint_path and os.path.exists(self.ed_paint_path)) else None
    d = node_brush.BrushDialog(self.canvas.window(), fr, start)
    self._brush_dlg = d
    if d.exec():
        out = os.path.join(folder, "edit_area_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
        d.mask.save(out, "PNG")
        self.ed_paint_path = out if node_region.mask_bbox(d.mask) else ""
        self.status.setText("Area painted on the first frame. It is used instead of the name." if self.ed_paint_path else "Nothing painted.")
        _paint_state(self)
        self.canvas.touch()


def _paint_state(self):
    on = bool(self.ed_paint_path and os.path.exists(self.ed_paint_path))
    self.ed_paintb.setText("Painted: change..." if on else "Paint it instead...")
    self.ed_clear.setVisible(on)
    self.ed_area.setEnabled(not on)
    self.ed_area.setToolTip("You painted the area, so the name is not used. Press Clear paint to use a name again." if on else "SAM 3 finds this in the clip and follows it through every frame. Leave empty if you paint the area or use a mask clip.")


def _clear_paint(self):
    self.ed_paint_path = ""
    _paint_state(self)
    self.canvas.touch()


def _model(self):
    import timeline_editor as TE
    if not getattr(self, "tl_model", None):
        self.tl_model = TE.new_model()
    return self.tl_model


def _from_row(self):
    """Fills the timeline from the row of clips (clips one after the other on V1, reference clips on V2, mask clips on V3)."""
    import timeline_editor as TE
    size = (1280, 720)
    first = next((it["path"] for it in self.items if os.path.exists(it["path"]) and not it.get("ref")), "")
    if first:
        _s, w_, h_ = node_vedit._clip_info(first)
        size = (w_ // 2 * 2, h_ // 2 * 2)
    self.tl_model = TE.from_row(self.items, getattr(self, "masks", []), size)
    _rebind(self)


def _rebind(self):
    if hasattr(self, "tl_view"):
        self.tl_view.m = _model(self)
        self.tl_view.sel = None
        self.tl_view.undo = []
        self.tl_view.changed()
        _tl_selected(self, None)


def _show_clip(self, path):
    """The player at the top shows the clip that is picked (on the timeline or in the list), nothing else."""
    if path and os.path.exists(path) and path != getattr(self, "path", None):
        try:
            import inline_player
            inline_player.stop_node(self)
            node_media.video_show(self, path)
        except Exception:
            pass


def _tl_selected(self, c):
    if self.tl_prev.previewing:
        self.tl_prev.leave_preview()
        _tl_set_play_text(self)
        self._tl_timer.start(0)
    if c and c.get("path"):
        if c.get("inspection_source"):
            self.tl_prev.inspection = (c["inspection_source"],c["path"],False,"")
        _show_clip(self, c["path"])
    for sp, key in ((self.tl_fin, "fade_in"), (self.tl_fout, "fade_out"), (self.tl_vol, "vol")):
        sp.blockSignals(True)
        sp.setValue(float(c.get(key, 1.0 if key == "vol" else 0.0)) if c else (1.0 if key == "vol" else 0.0))
        sp.setEnabled(c is not None)
        sp.blockSignals(False)
    n = len(getattr(self.tl_view, "sels", ()))
    if n > 1:
        self.tl_info.setText("%d clips picked. Delete removes them all, drag moves them together, Esc picks none." % n)
    else:
        self.tl_info.setText(("%s   starts %.1f s, plays %.1f s" % (c["name"][:28], c["start"], c["dur"])) if c else "Click a clip (Ctrl + click picks more, or drag a box round several). Drag to move, drag its edges to trim, press S to split.")
    if hasattr(self, "tl_delbtn"):
        self.tl_delbtn.setText("Delete picked (%d)" % n if n else "Delete picked")
        self.tl_delbtn.setEnabled(n > 0)


def _up_clip(self, trial=False):
    """The inline Upscale button: the clip picked on the timeline (or in the list) is upscaled now."""
    if getattr(self, "busy", False) or self.run_btn.text() == "Stop":
        self.status.setText("Wait for the current job to finish, or press Stop.")
        return
    c = self.tl_view.get(self.tl_view.sel) if self.tl_view.sel is not None else None
    path = c["path"] if c and c.get("path") else ""
    if path and os.path.exists(path):
        row = next((i for i, it in enumerate(self.items) if it["path"] == path), None)
        if row is None:
            self.items.append(dict(path=path, gen=False))
            row = len(self.items) - 1
            self.refresh()
        self.lst.setCurrentRow(row)
    elif not (0 <= self.lst.currentRow() < len(self.items)):
        self.status.setText("Click the clip you want to upscale on the timeline first.")
        return
    self._up_trial = bool(trial)
    self._up_prev = self.action.currentIndex()
    self.action.setCurrentIndex(ACT_UP)
    self.canvas.run_or_stop(self)


def _tl_set(self, key, v):
    c = self.tl_view.get(self.tl_view.sel) if self.tl_view.sel is not None else None
    if c is not None:
        c[key] = float(v)
        self.tl_view.update()
        self.canvas.touch()


class _Proxy:
    """Stands in for a card, so the program's own inline player (Qt, or its ffmpeg player when Qt's media part is missing) draws into the timeline's picture."""

    def __init__(self, w):
        self.w = w
        self._frame = None
        self._pos = (0, 1)
        self._paused = False

    def playback_width(self):
        return min(3840,max(1920,round(self.w.width()*self.w.devicePixelRatioF())))

    def update(self):
        if self._frame is not None and self.w.previewing:
            self.w.last_preview = self._frame
        self.w.update()

    def sound_level(self):
        return 0.9


class _Player(QWidget):
    """The timeline's own picture: shows a still frame, or plays the quick preview of the whole timeline with sound."""

    def __init__(self, on_pos, on_end, on_error):
        super().__init__()
        self.setFixedSize(320, 180)
        self._still = QPixmap()
        self._text = ""
        self.proxy = _Proxy(self)
        self.on_pos, self.on_end, self.on_error = on_pos, on_end, on_error
        self.loaded = ""
        self.loop_preview = False
        self.proxy.ended = False
        self.previewing = False
        self.preview_cache = None
        self.last_preview = None
        self._was = False
        self._poll = QTimer(self)
        self._poll.setInterval(100)
        self._poll.timeout.connect(self._tick)
        self._poll.start()

    def _ip(self):
        import inline_player
        return inline_player

    def active(self):
        return bool(self.loaded) and self._ip().player().playing(self.proxy)

    def is_playing(self):
        return self.active() and not self.proxy._paused

    def _tick(self):
        act = self.active()
        if act and not self.proxy._paused and self.proxy._frame is not None:
            self.on_pos(self.proxy._pos[0] / 1000.0)
        if self._was and not act:
            if self.previewing and self.loop_preview and self.proxy.ended and self.isVisible():
                self.play_from(0)
                act = self.active()
            else:
                self.on_end()
        self._was = act

    def setPixmap(self, pm):
        self._still = pm
        self._text = ""
        self.update()

    def setText(self, t):
        self._text = t
        self.update()

    def leave_preview(self):
        if self.previewing:
            self._ip().stop_node(self.proxy)
            self.previewing = self._was = False
            self.proxy._media_bytes = None
            self.last_preview = None
            self.update()

    def load(self, path):
        self.leave_preview()
        self.loaded = path
        return True

    def play_from(self, sec):
        ip = self._ip()
        ip.stop_node(self.proxy)
        self.proxy.ended = False
        try:
            ip.toggle(self.proxy, self.loaded)
        except Exception:
            self.on_error()
            return False
        if sec > 0.05:
            path = self.loaded
            QTimer.singleShot(500, lambda: self.seek(sec) if self.loaded==path and not self.previewing else None)
        return True

    def toggle_pause(self):
        if self.active():
            self._ip().toggle(self.proxy, self.loaded)

    def pause(self):
        if self.is_playing():
            self.toggle_pause()

    def seek(self, sec):
        if self.active():
            dur = self.proxy._pos[1]
            if dur > 1:
                self._ip().player().seek(self.proxy, min(1.0, max(0.0, sec * 1000.0 / dur)))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor("#0a0a09"))
        fr = self.proxy._frame if self.is_playing() or (self.active() and self._still.isNull()) else None
        if self.previewing:
            fr = self.last_preview
        pm = QPixmap.fromImage(fr) if fr is not None else self._still
        if pm is not None and not pm.isNull():
            s = pm.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
            p.drawPixmap((self.width() - s.width()) // 2, (self.height() - s.height()) // 2, s.width(), s.height(), pm)
        elif self._text:
            p.setPen(QColor("#6c7078"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, self._text)
        p.setPen(QColor(_palette.theme_qss("#3a352b")))
        p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 6, 6)


def _pv_key(self):
    m = _model(self)
    return json.dumps(["hq2",m.get("fps"),m.get("size"), [(t["id"], t.get("mute"), t.get("ref"), t.get("mask")) for t in m["tracks"]],
                       [(c["track"], c["path"], round(c["start"], 3), round(c["in"], 3), round(c["dur"], 3), round(c.get("fade_in", 0), 2), round(c.get("fade_out", 0), 2), round(c.get("vol", 1), 2)) for c in m["clips"]]], default=str)


def _tl_playing(self):
    return self.tl_prev.is_playing()


def _tl_set_play_text(self):
    player = self.tl_prev
    label = "Pause" if player.is_playing() else "Play"
    if player.previewing and not player.active():
        label = "Replay 2s"
    self.tl_playbtn.setText(label)


def _tl_pos(self, sec):
    if _tl_playing(self) and not self.tl_prev.previewing:
        self.tl_view.set_playhead_quiet(sec)
        x = self.tl_view.x_of(sec)
        self.tl_sc.ensureVisible(int(x), 0, 60, 0)


def _tl_end(self):
    _tl_set_play_text(self)
    self.tl_info_msg("Preview ready to replay." if self.tl_prev.previewing else "Reached the end. Press Play to watch again.")


def _tl_fail(self):
    """Qt cannot decode the preview here: the program's full-size viewer (and as a last resort the computer's player) takes it."""
    if getattr(self, "_pv_file", None) and os.path.exists(self._pv_file) and not getattr(self, "_pv_failed", False):
        self._pv_failed = True
        import video_viewer
        video_viewer.open_full(self._pv_file, self.canvas.window())


def _tl_play(self):
    """Play the active Enhance preview or the cached timeline mix with sound."""
    import timeline_editor as TE
    if self.tl_prev.previewing:
        if self.tl_prev.active():
            self.tl_prev.toggle_pause()
        else:
            self.tl_prev.play_from(0)
        _tl_set_play_text(self)
        return self.tl_prev.is_playing()
    if _tl_playing(self):
        self.tl_prev.pause()
        _tl_frame(self)
        _tl_set_play_text(self)
        return False
    m = _model(self)
    if self.tl_prev.active() and _pv_key(self) == getattr(self, "_pv_key", None):          # paused: carry on from where it stopped
        self.tl_prev.toggle_pause()
        _tl_set_play_text(self)
        return True
    if TE.length(m, False) <= 0:
        self.status.setText("There is nothing on the video tracks to play yet. Add a clip first.")
        return False
    key = _pv_key(self)
    if key == getattr(self, "_pv_key", None) and getattr(self, "_pv_file", None) and os.path.exists(self._pv_file):
        if self.tl_prev.loaded != self._pv_file:
            self.tl_prev.load(self._pv_file)
        self.tl_prev.play_from(0.0 if self.tl_view.t >= TE.length(m, False) - 0.05 else self.tl_view.t)
        _tl_set_play_text(self)
        return True
    if getattr(self, "_pv_busy", False):
        return False
    self._pv_busy = True
    self.tl_playbtn.setEnabled(False)
    self.tl_playbtn.setText("Making preview...")
    out = os.path.join(tempfile.gettempdir(), "rs_tl_preview_%d.mp4" % (abs(hash(key)) % 10 ** 9))
    box = {"done": False, "err": ""}
    mm = json.loads(json.dumps(m, default=str))

    def job():
        try:
            # Older projects keep the first draft size even after replacing a
            # shot with its final. Only the playback copy should change size.
            w,h = mm.get("size",(1280,720))
            if 0 < max(w,h) < 1920:
                for c in mm["clips"]:
                    if c["track"].startswith("V") and not TE._off(mm,c):
                        source = max(node_media.video_size(c["path"]))
                        if source > max(w,h):
                            factor = min(1920,source)/max(w,h)
                            mm["size"] = [max(2,round(v*factor/2)*2) for v in (w,h)]
                            break
            TE.compose(mm, out, True)
        except Exception as ex:
            box["err"] = str(ex)
        box["done"] = True

    import threading
    threading.Thread(target=job, daemon=True).start()
    self._pv_timer = QTimer()
    self._pv_timer.setInterval(150)

    def poll():
        if not box["done"]:
            return
        self._pv_timer.stop()
        self._pv_busy = False
        self.tl_playbtn.setEnabled(True)
        if self.tl_prev.previewing:
            _tl_set_play_text(self)
            return
        if box["err"] or not os.path.exists(out):
            self.tl_playbtn.setText("Play")
            self.status.setText("Could not make the preview: %s" % (box["err"][:120] or "no file"))
            return
        self._pv_key, self._pv_file, self._pv_failed = key, out, False
        self.tl_prev.load(out)
        t0 = 0.0 if self.tl_view.t >= TE.length(m, False) - 0.05 else self.tl_view.t
        if not self.tl_prev.play_from(t0):
            _tl_fail(self)
        _tl_set_play_text(self)

    self._pv_timer.timeout.connect(poll)
    self._pv_timer.start()
    return True


def _tl_frame(self):
    import timeline_editor as TE
    import copy
    from studio_media_cache import request, QImage
    model, t = copy.deepcopy(_model(self)), self.tl_view.t
    width = self.tl_prev.proxy.playback_width()
    token = self._frame_request = object()
    def work():
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder,"frame.png")
            if TE.frame_at(model,t,path,width):
                return QImage(path)
    def done(img):
        if (self._frame_request is token and self.tl_view.t==t and
                not self.tl_prev.previewing and not _tl_playing(self) and self.scene() is not None):
            self.tl_prev.setPixmap(QPixmap.fromImage(img) if img else QPixmap())
            if not img:
                self.tl_prev.setText("nothing here")
    request(("frame",token),work,done)


def _tl_add(self, paths=None):
    import timeline_editor as TE
    if paths is None:
        paths, _ = QFileDialog.getOpenFileNames(self.canvas.window(), "Add clips", "", "Video and audio (*.mp4 *.mov *.mkv *.webm *.mp3 *.wav *.m4a)")
    m = _model(self)
    for pth in paths:
        secs = float(node_vedit._clip_info(pth)[0] or 0)
        if secs <= 0:
            self.status.setText("Could not read %s." % os.path.basename(pth))
            continue
        self.tl_view.snapshot()
        kind = "audio" if pth.lower().endswith((".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg")) else "video"
        tid = next((t["id"] for t in m["tracks"] if t["kind"] == kind and not t.get("ref") and not t.get("mask")), None) or TE.add_track(m, kind)
        TE.add_clip(m, tid, pth, secs, start=max([TE.clip_end(c) for c in TE.clips_on(m, tid)] + [0.0]))
    self.tl_view.changed()
    _tl_release(self)


def _tl_fit(self):
    """Zoom out (or in) so the whole timeline fills the width of the card."""
    vw = self.tl_view
    vw.set_pps(vw.fit_pps(self.tl_sc.viewport().width()))
    self.tl_sc.horizontalScrollBar().setValue(0)


def _tl_insert(self):
    """Adds clips at the playhead: the clip under the playhead is cut there and everything after it on that track moves along."""
    import timeline_editor as TE
    paths, _ = QFileDialog.getOpenFileNames(self.canvas.window(), "Insert clips at the playhead", "", "Video and audio (*.mp4 *.mov *.mkv *.webm *.mp3 *.wav *.m4a)")
    m = _model(self)
    t0 = float(self.tl_view.t)
    for pth in paths:
        secs = float(node_vedit._clip_info(pth)[0] or 0)
        if secs <= 0:
            self.status.setText("Could not read %s." % os.path.basename(pth))
            continue
        self.tl_view.snapshot()
        kind = "audio" if pth.lower().endswith((".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg")) else "video"
        tid = next((t["id"] for t in m["tracks"] if t["kind"] == kind and not t.get("ref") and not t.get("mask")), None) or TE.add_track(m, kind)
        for c in TE.clips_on(m, tid):
            if c["start"] < t0 < TE.clip_end(c):
                TE.split_clip(m, c, t0)
        for c in TE.clips_on(m, tid):
            if c["start"] >= t0 - 0.001:
                c["start"] += secs
                c["seam"] = False
        TE.add_clip(m, tid, pth, secs, start=t0)
        t0 += secs
    self.tl_view.changed()
    self.tl_view.set_playhead(t0)
    _tl_release(self)


def _tl_release(self):
    """After a change the card's reference and mask clips follow the Ref and Mask tracks."""
    import timeline_editor as TE
    m = _model(self)
    active_refs = {c["path"] for t in m["tracks"] if t.get("ref") for c in TE.clips_on(m,t["id"])}
    self.items[:] = [it for it in self.items if not it.get("recorded_ref") or it["path"] in active_refs]
    have = {it["path"]: it for it in self.items}
    for p in [c["path"] for t in m["tracks"] if t.get("ref") for c in TE.clips_on(m, t["id"])][:3]:
        if p in have:
            have[p]["ref"] = True
        else:
            self.items.append(dict(path=p, gen=False, ref=True))
    self.masks = [c["path"] for t in m["tracks"] if t.get("mask") for c in TE.clips_on(m, t["id"])][:1]
    self.canvas.touch()


def _tl_render(self):
    import timeline_editor as TE
    m = copy_model(_model(self))
    c = self.canvas

    def work(prog):
        prog("Rendering the timeline...")
        out = node_media.new_video_path(c, "timeline")
        TE.compose(m, out)
        node_media.make_poster(out)
        return out

    def done(out):
        self.items = [it for it in self.items if not it.get("rendered")] + [dict(path=out, gen=False, rendered=True)]
        self.refresh()
        self.add_result(out)
    node_media.local_call(c, self, work, done, "Done. The timeline is rendered and added to the row.")


def copy_model(m):
    import copy
    return copy.deepcopy(m)


def _tl_action(self, act, clip):
    """Right-click a clip on the timeline: Extend / Prepend / Bridge / Loop act on that clip, like the original Timeline's menu."""
    names = {0: "next", 4: "just before it", 1: "in between", 2: "as the clip leads back to the first"}
    row = next((i for i, it in enumerate(self.items) if it["path"] == clip["path"] and not it.get("ref")), -1)
    if row < 0:
        self.status.setText("That clip is not in the row. Press From the row, or add it to the list first.")
        return
    self.lst.setCurrentRow(row)
    self.action.setCurrentIndex(act)
    if not self.prompt.toPlainText().strip():
        self.status.setText("Say what happens %s in the box above, then right-click the clip again." % names.get(act, ""))
        return
    self.canvas.run_node(self)


def _insert_new(self):
    """New takes made by Extend, Prepend, Bridge, Loop, Generate or Edit part appear on the timeline where they belong (next to the clip they come from), pushing later clips along."""
    import timeline_editor as TE
    m = _model(self)
    v1 = lambda: TE.clips_on(m, "V1")                                           # noqa: E731
    known = {c["path"] for c in m["clips"]}
    ov = T.CTX / 24.0
    rows = [it for it in self.items if not it.get("ref")]
    for k, it in enumerate(rows):
        p = it["path"]
        if p in known or it.get("rendered") or not os.path.exists(p):
            continue
        secs = float(node_vedit._clip_info(p)[0] or 0)
        if secs <= 0:
            continue
        cand = ([it["orig"]] if it.get("orig") else []) + [a["path"] for a in (it.get("alts") or [])]
        old = next((c for c in m["clips"] if c["path"] in cand), None)
        if old is not None:                                                     # Edit part, or another take swapped in: the new file takes the old clip's place
            old.update(path=p, name=os.path.basename(p), src=secs, dur=min(old["dur"], secs))
            known.add(p)
            continue
        prev = next((c for r in reversed(rows[:k]) for c in v1() if c["path"] == r["path"]), None)
        nxt = next((c for r in rows[k + 1:] for c in v1() if c["path"] == r["path"]), None)
        head, tail = bool(it.get("head")), bool(it.get("tail"))
        if prev is None and nxt is not None:                                    # a prepend: it ends inside the clip it leads into
            start = nxt["start"] - secs + (ov if tail else 0)
            if start < 0:
                for c in v1():
                    c["start"] -= start
                start = 0.0
            c = TE.add_clip(m, "V1", p, secs, start=start)
        else:
            base = TE.clip_end(prev) if prev else 0.0
            start = max(0.0, base - (ov if head else 0))
            delta = secs - (ov if head else 0) - (ov if tail and not it.get("loop") else 0)
            for c in v1():
                if c["start"] >= base - 1e-3:
                    c["start"] += max(0.0, delta)
            c = TE.add_clip(m, "V1", p, secs, start=start)
        if head:
            c["fade_in"] = ov
        if head or tail:
            (nxt if (prev is None and nxt is not None) else c)["seam"] = True          # a seamless join: shown green on the strip
        known.add(p)
    self.tl_view.changed()


def _take_icon(button, path, sec):
    from studio_media_cache import request, stamp, QImage
    def work():
        with tempfile.TemporaryDirectory() as folder:
            out = os.path.join(folder,"take.png")
            node_media.run_ffmpeg(["-ss","%.2f" % sec,"-i",path,"-frames:v","1","-vf","scale=128:-2",out],15)
            return QImage(out)
    def done(img):
        if img and not img.isNull():
            button.setIcon(QIcon(QPixmap.fromImage(img)))
    request(("take",stamp(path),sec),work,done)


def _pend(self):
    p = getattr(self, "pending", None)
    return p if p and p.get("takes") else None


def _takes(self):
    p = _pend(self)
    if p:
        return -1, None, [dict(t) for t in p["takes"]]
    r, it = self._picked()
    if it is None or it.get("ref"):
        return r, it, []
    return r, it, [dict(path=it["path"], recipe=it.get("recipe"))] + [dict(a) for a in (it.get("alts") or [])]


def _pics_line(self):
    try:
        ps = node_media.pics_in(self.canvas, self)
    except Exception:
        ps = []
    if not ps:
        self.pic_lab.setText("Connect your pictures to this card (up to 9), say what happens, switch Seed hunt on, press Generate.")
    else:
        nm = ", ".join("@" + p.title.replace(" ", "_") for p in ps[:9])
        self.pic_lab.setText("%d picture%s connected: %s. Use these names in the description, or leave them out and all are used.%s" % (len(ps), "" if len(ps) == 1 else "s", nm, " Only the first 9 are used." if len(ps) > 9 else ""))


def _takes_rebuild(self):
    if not hasattr(self, "tk_lay"):
        return
    _pics_line(self)
    TH.refresh_combo(self)
    lay = self.tk_lay
    while lay.count():
        w = lay.takeAt(0).widget()
        if w is not None:
            w.hide()
            w.setParent(None)
            w.deleteLater()
    r, it, tk = _takes(self)
    pend = _pend(self)
    self.tk_sel = max(0, min(getattr(self, "tk_sel", 0), len(tk) - 1)) if tk else 0
    if hasattr(self, "tk_snd"):
        keep = self.tk_snd.currentIndex()
        self.tk_snd.blockSignals(True)
        self.tk_snd.clear()
        self.tk_snd.addItem("Sound: this take's own")
        for k in range(len(tk)):
            self.tk_snd.addItem("Sound: from Take %d" % (k + 1))
        self.tk_snd.setCurrentIndex(keep if 0 <= keep <= len(tk) else 0)
        self.tk_snd.setVisible(len(tk) > 1)
        self.tk_snd.blockSignals(False)
    if not tk or (len(tk) < 2 and not pend):
        hint = QLabel("No takes yet. Switch Seed hunt on and press Generate: the drafts appear here." if it is not None else "Switch Seed hunt on and press Generate.")
        hint.setStyleSheet("color:#6c7078;font-size:11px;")
        lay.addWidget(hint)
        lay.addStretch(1)
        return
    for k, t in enumerate(tk):
        if pend:
            lab = "Take %d%s" % (k + 1, " (draft)" if pend.get("draft") or t.get("draft") else "")
        else:                                                                       # no hunt waiting: the first button is the clip on the timeline, the rest are its other takes
            lab = "On the timeline" if k == 0 else "Other take %d" % k
        if t.get("rank"):
            lab += f" · Rank {t['rank']}"
        b = QPushButton(lab)
        if t.get("rank"):
            import h3_ranking
            b.setToolTip(h3_ranking.explanation(t))
        b.setCheckable(True)
        b.setChecked(k == self.tk_sel)
        _take_icon(b, t.get("preview") or t["path"], 1.0)
        b.setIconSize(QSize(128, 72))
        b.setStyleSheet(_palette.theme_qss("QPushButton{text-align:bottom;padding:3px;} QPushButton:checked{border:1px solid #b39a55;}"))
        b.clicked.connect(lambda _=False, k=k: (setattr(self, "tk_sel", k), _takes_rebuild(self), _take_show(self), _take_play(self, True)))
        lay.addWidget(b)
    if pend and pend.get("live") and int(pend.get("total_takes", 0) or 0) > len(tk):      # seed hunt still running: show the takes that are not ready yet
        for k in range(len(tk), int(pend["total_takes"])):
            w = QLabel("Take %d\nbeing made..." % (k + 1))
            w.setAlignment(Qt.AlignmentFlag.AlignCenter)
            w.setFixedSize(140, 96)
            w.setStyleSheet(_palette.theme_qss("color:#b39a55;border:1px dashed #6c7078;font-size:11px;"))
            lay.addWidget(w)
    lay.addStretch(1)


def _final_join(c, g):
    """The last passes with nothing left to generate: join the row, then Finish (enlarge) and Flicker, as set on the card."""
    items = [it for it in g.items if not it.get("ref")]
    refs = [it for it in g.items if it.get("ref")]

    import mot_enhance
    enhance_options = mot_enhance.with_references(g,g.enhance_options)
    if any(any((it.get("recipe") or {}).get(k) for k in ("line_final","generation_v2")) for it in items):
        enhance_options.update(references=[],fusion_ai=False)
    elif enhance_options.get("mode") in (2,3) and enhance_options.get("fusion_image")!="off":
        originals = [path for it in items for path in (it.get("recipe") or {}).get("original_images",[])]
        enhance_options["references"] = list(dict.fromkeys(originals+enhance_options["references"]))

    def work(prog):
        prog("Joining the clips...")
        tmp = tempfile.mkdtemp()
        _s, wd, ht = node_vedit._clip_info(items[0]["path"])[:3]
        norm = []
        for k, it in enumerate(items):
            dst = os.path.join(tmp, "n%d.mp4" % k)
            T._norm(it["path"], dst, wd, ht)
            norm.append(dst)
        pieces, prev = [], None
        for it, p in zip(items, norm):
            n = T._frames(p)
            ov = 0
            if prev is not None:
                ov = it.get("ctx", CTX) if (it.get("gen") and it.get("head")) else (prev.get("ctx", CTX) if (prev.get("gen") and prev.get("tail")) else int(round(float(it.get("xfade", 0) or 0) * 24)))
            pieces.append((p, n, min(ov, n, pieces[-1][1] if pieces else n), (float(it.get("fade_in", 0) or 0), float(it.get("fade_out", 0) or 0))))
            prev = it
        loop = bool(items and items[-1].get("loop"))
        out = node_media.new_video_path(c, "timeline")
        T.join_pieces(pieces, out, drop_end=(items[-1].get("ctx", CTX) if loop else 0))
        node_media.make_poster(out)
        final, notice = mot_enhance.finish(c, g, out, prog, enhance_options)
        return dict(final=final, notice=notice)

    def done(r):
        g.add_result(r["final"])
    return node_media.local_call(c, g, work, done, lambda r: r["notice"] or "Done. The take is on the timeline and the final passes are finished.")


def _take_add(self):
    """Add to timeline: put the picked take in the row, then the final passes (full-quality remake of that seed when it was a draft, then Finish and Flicker)."""
    p = _pend(self)
    if p and p.get("live") and getattr(self, "busy", False):
        self.status.setText("The other takes are still being made. You can watch the ones that are ready now; press Add to timeline when they are all done.")
        return
    picked_k = max(0, min(self.tk_sel, len(p["takes"]) - 1)) if p else max(0, getattr(self, "tk_sel", 0))
    if p:
        k = max(0, min(self.tk_sel, len(p["takes"]) - 1))
        t = p["takes"][k]
        item = dict(path=t["path"], gen=True, head=bool(p.get("head")), tail=bool(p.get("tail")), loop=bool(p.get("loop")), recipe=t.get("recipe"), ctx=p.get("ctx", CTX), draft=bool(p.get("draft")), alts=[dict(path=o["path"], recipe=o.get("recipe"), draft=bool(p.get("draft"))) for j, o in enumerate(p["takes"]) if j != k])
        ks = self.tk_snd.currentIndex() - 1 if hasattr(self, "tk_snd") else -1
        if 0 <= ks < len(p["takes"]) and ks != k:               # the picture of one take with the sound of another
            snd = p["takes"][ks]["path"]
            if item["draft"]:
                item["recipe"] = dict(item["recipe"] or {}, snd=snd)
            else:
                try:
                    item["path"] = T.mux_sound(item["path"], snd)
                except Exception as ex:
                    self.status.setText("Could not put that take's sound on it (%s): its own sound is kept." % str(ex)[:60])
        if TH.is_proxy(self, t["path"]):                         # a small proxy: the full-quality remake of its seed is the real clip
            if not t.get("recipe"):
                self.status.setText("This take was shrunk and has no seed left to make it again. Pick another take.")
                return
            item["draft"] = True
        at = max(0, min(int(p.get("at", len(self.items))), len(self.items)))
        self.items.insert(at, item)
        self.pending = None
        self.tk_sel = 0
        self.refresh(at)
        self.lst.setCurrentRow(at)
        drafted = item["draft"]
    else:
        r, it, tk = _takes(self)
        if it is None:
            self.status.setText("Switch Seed hunt on in step 1 and press Generate first.")
            return
        _take_use(self)
        r, it = self._picked()
        drafted = bool(it and it.get("draft"))
    if drafted:
        self.status.setText("Take %d added. Making it again at full quality with the same seed: it is the same take (same seed and words) but drawn at full size, so details can differ from the small draft..." % (picked_k + 1))
        self.action.setCurrentIndex(5)
        self.canvas.run_node(self)
    else:
        self.status.setText("Take %d added. Running the final passes..." % (picked_k + 1))
        _final_join(self.canvas, self)


def _take_use(self, k=None):
    r, it, tk = _takes(self)
    k = self.tk_sel if k is None else k
    if it is None or len(tk) < 2 or k <= 0 or k >= len(tk):
        return bool(it is not None and len(tk) >= 1 and k == 0)
    new = tk.pop(k)
    it["path"], it["recipe"] = new["path"], new.get("recipe")
    it["draft"] = bool(new.get("draft"))                           # a small draft take is made again at full quality with its own seed
    it["alts"] = tk
    self.tk_sel = 0
    self.refresh(r)
    self.status.setText("Take %d is now in the row and on the timeline." % (k + 1))
    return True


def _take_dismiss(self):
    p = _pend(self)
    if p:
        k = max(0, min(self.tk_sel, len(p["takes"]) - 1))
        del p["takes"][k]
        if not p["takes"]:
            self.pending = None
        self.tk_sel = 0
        _takes_rebuild(self)
        self.status.setText("Take dismissed (the file stays on disk)." + ("" if self.pending else " No takes left. Switch Seed hunt on and press Generate to try again."))
        return
    r, it, tk = _takes(self)
    if it is None or len(tk) < 2:
        self.status.setText("This is the only take. Use Remove to take the clip out of the row.")
        return
    k = self.tk_sel
    del tk[k]
    it["path"], it["recipe"] = tk[0]["path"], tk[0].get("recipe")
    it["alts"] = tk[1:]
    self.tk_sel = 0
    self.refresh(r)
    self.status.setText("Take dismissed (the file stays on disk).")


def _take_delete(self):
    """Delete the chosen take: off the card and out of the remembered batches, with the video file too if you say so."""
    r, it, tk = _takes(self)
    if not tk:
        self.status.setText("There is no take to delete.")
        return
    k = max(0, min(self.tk_sel, len(tk) - 1))
    path = tk[k]["path"]
    if it is not None and not _pend(self) and k == 0:
        self.status.setText("Take 1 is the one on the timeline. Pick another take to delete it, or use Remove to take the clip out of the row.")
        return
    from PySide6.QtWidgets import QMessageBox

    def ask(mb):
        q = QMessageBox.question(self.canvas.window(), "Delete take", "Also delete this take's video file from the disk (%.0f MB)?\n\nYes: file and take go.\nNo: only the take is forgotten, the file stays." % mb,
                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel)
        return None if q == QMessageBox.StandardButton.Cancel else q == QMessageBox.StandardButton.Yes
    if TH.delete_take(self, path, ask):
        self.tk_sel = 0
        _takes_rebuild(self)
        if it is not None:
            self.refresh(r)
        self.canvas.touch()
        self.status.setText("Take deleted.")


def _hist_delete(self):
    i = self.tk_hist.currentIndex() - 1
    if i < 0:
        self.status.setText("Pick an earlier batch in the Earlier takes list first, then press Delete batch.")
        return
    from PySide6.QtWidgets import QMessageBox

    def ask(n, mb):
        r = QMessageBox.question(self.canvas.window(), "Delete batch", "Also delete the %d video files of this batch from the disk (%.0f MB)?\n\nYes: files and list entry go.\nNo: only the list entry goes, the files stay.\nFiles used on your timeline are never deleted." % (n, mb),
                                 QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel)
        return None if r == QMessageBox.StandardButton.Cancel else r == QMessageBox.StandardButton.Yes
    if TH.delete_batch(self, i, ask):
        self.tk_hist.setCurrentIndex(0)
        self.canvas.touch()


def _take_show(self):
    """The chosen take is on show at the top (its first picture), as the Result Preview does in the obvpm Timeline."""
    r, it, tk = _takes(self)
    if tk:
        t = tk[min(self.tk_sel, len(tk) - 1)]
        try:
            node_media.video_show(self, t.get("preview") or t["path"])
        except Exception:
            pass


def _take_play(self, fresh=False):
    """Plays the chosen take in the card's big viewer at the top (click again to pause). For a drafted take this is the take joined to the clips next to it."""
    r, it, tk = _takes(self)
    if not tk:
        self.status.setText("There is no take to play yet. Switch Seed hunt on and press Generate.")
        return
    t = tk[min(self.tk_sel, len(tk) - 1)]
    path = t.get("preview") or t["path"]
    try:
        import inline_player
        if fresh:
            inline_player.stop_node(self)
        inline_player.toggle(self, path)
        self.update()
    except Exception:
        import video_viewer
        video_viewer.open_full(path, self.canvas.window())


def _hunt_look(self, on):
    """Gold like the Generate button while the seed hunt is on."""
    b = self.hunt_btn
    b.setObjectName("run" if on else "hunt")
    b.style().unpolish(b)
    b.style().polish(b)
    b.update()


def _hunt_apply(self):
    """The Seed hunt switch: on = Generate makes N quick drafts that wait under the button; off = Generate makes one version and puts it straight in."""
    on = self.hunt_btn.isChecked()
    n = self.hunt_n.currentIndex() + 2
    if on:
        if not hasattr(self, "_pre_draft"):
            self._pre_draft = self.draft.currentIndex()
        self.takes.blockSignals(True)
        self.takes.setCurrentIndex(n - 1)
        self.takes.blockSignals(False)
        self.draft.setCurrentIndex(3)                       # drafts at half size; the picked take is made with dual stage, then Finish
        self.steps.setCurrentIndex(0)
    else:
        self.takes.blockSignals(True)
        self.takes.setCurrentIndex(0)
        self.takes.blockSignals(False)
        if hasattr(self, "_pre_draft"):
            self.draft.setCurrentIndex(self._pre_draft)
            del self._pre_draft
    self.hunt_btn.setText("Seed hunt: ON" if on else "Seed hunt: off")
    _hunt_look(self, on)
    self.hunt_n.setEnabled(on)
    self.hunt_lab.setText(("Generate makes %d quick drafts. They appear under Generate: click one to watch it at the top, then Add to timeline on the best." % n) if on else
                          "Switch on to make several versions with different seeds and choose the best. Off: Generate makes one version and puts it straight in the row.")
    self.canvas.touch()


def _hunt_from_takes(self):
    """The Takes box under More options was changed by hand: keep the switch in step with it."""
    n = self.takes.currentIndex() + 1
    self.hunt_btn.blockSignals(True)
    self.hunt_btn.setChecked(n > 1)
    self.hunt_btn.blockSignals(False)
    if n > 1:
        self.hunt_n.blockSignals(True)
        self.hunt_n.setCurrentIndex(max(0, n - 2))
        self.hunt_n.blockSignals(False)
    self.hunt_btn.setText("Seed hunt: ON" if n > 1 else "Seed hunt: off")
    _hunt_look(self, n > 1)
    self.hunt_n.setEnabled(n > 1)
    self.hunt_lab.setText(("Generate makes %d quick drafts. They appear under Generate: click one to watch it at the top, then Add to timeline on the best." % n) if n > 1 else
                          "Switch on to make several versions with different seeds and choose the best. Off: Generate makes one version and puts it straight in the row.")


def _hunt(self):
    """Switches the seed hunt on and presses Generate."""
    self.hunt_btn.setChecked(True)
    if not self.prompt.toPlainText().strip():
        self.status.setText("Say what happens in the box above first, then press Generate.")
        return
    self.status.setText("Making %d quick drafts..." % (self.hunt_n.currentIndex() + 2))
    self.canvas.run_node(self)


def _section(num, title, sub):
    w = QWidget()
    v = QVBoxLayout(w)
    v.setContentsMargins(0, 12, 0, 0)
    v.setSpacing(2)
    line = QWidget()
    line.setFixedHeight(1)
    line.setStyleSheet(_palette.theme_qss("background:#3a352b;"))
    v.addWidget(line)
    h = QLabel(_palette.theme_qss("<span style='color:#b39a55;font-size:15px;font-weight:700;'>%s</span>&nbsp;&nbsp;<span style='color:#eceef0;font-size:14px;font-weight:700;'>%s</span>" % (num, title)))
    v.addWidget(h)
    if sub:
        t = QLabel(sub)
        t.setWordWrap(True)
        t.setStyleSheet("color:#8a8f98;font-size:11px;")
        v.addWidget(t)
    return w, v


def _restructure(self):
    """Regroups the card into numbered steps so a new user can follow it from top to bottom."""
    taken = []
    while self.vbox.count():
        taken.append(self.vbox.takeAt(0))
    self._taken_items = taken                        # kept alive: Qt would free the old layout items (and the layouts now reused) with them

    def holder(w):
        for it in taken:
            if it.widget() is w:
                return it.widget()
            lay = it.layout()
            if lay is not None and any(lay.itemAt(i).widget() is w for i in range(lay.count())):
                box = QWidget()
                nl = QHBoxLayout(box)                # a new row; only the widgets move, the old layout is left empty and untouched
                nl.setContentsMargins(0, 0, 0, 0)
                nl.setSpacing(max(4, lay.spacing()))
                k = 0
                while lay.count():
                    stretch = lay.stretch(0) if hasattr(lay, "stretch") else 0
                    x = lay.takeAt(0)
                    if x.widget() is not None:
                        nl.addWidget(x.widget(), stretch)
                    elif x.spacerItem() is not None:
                        nl.addStretch(1)
                    k += 1
                self._row_boxes = getattr(self, "_row_boxes", []) + [box]
                return box
        return w

    def widgets(ws):
        out, seen = [], set()
        for w in ws:
            h = holder(w)
            if id(h) not in seen:
                seen.add(id(h))
                out.append(h)
        return out

    flat = []
    for it in taken:
        if it.widget() is not None:
            flat.append(it.widget())
        elif it.layout() is not None:
            flat.extend(it.layout().itemAt(i).widget() for i in range(it.layout().count()) if it.layout().itemAt(i).widget() is not None)
    add_conn = next(w for w in flat if isinstance(w, QPushButton) and w.text() == "Add connected clips")
    pin_add = next(w for w in flat if isinstance(w, QPushButton) and w.text() == "Add pin")
    sound = next((w for w in flat if isinstance(w, QSlider)), None)
    grip = None
    for it in taken:
        lay = it.layout()
        if lay is not None and lay.count() and type(lay.itemAt(0).widget()).__name__ == "PromptGrip":
            grip = lay.itemAt(0).widget()
    st = next((it.widget() for it in taken if type(it.widget()).__name__ == "StatusLine"), None)
    fade = next((it.widget() for it in taken if it.widget() is not None and it.widget() not in (self.prompt, self.h3fmt, self.lrow, self.info, self.ed_row, self.ed_open, self.h3, self.full_btn, self.lst, st)), None)

    # ---- the switch and its seeds
    self.hunt_btn = QPushButton("Seed hunt: off")
    self.hunt_btn.setCheckable(True)
    self.hunt_btn.setObjectName("hunt")
    self.hunt_btn.setToolTip("Seed hunt, as in the original Timeline. On: Generate makes 2, 3 or 4 quick drafts with different seeds. They appear under Generate: click one to watch it, then add the best one, which is then made again at full quality. Off: Generate makes one version straight away.")
    self.hunt_n = QComboBox()
    self.hunt_n.addItems(["2 seeds", "3 seeds", "4 seeds"])
    self.hunt_n.setCurrentIndex(1)
    self.hunt_n.setToolTip("How many versions to choose from")
    self.hunt_lab = QLabel("")
    self.hunt_lab.setWordWrap(True)
    self.hunt_lab.setStyleSheet("color:#8a8f98;font-size:11px;")
    self.hunt_btn.toggled.connect(lambda _=False: _hunt_apply(self))
    self.hunt_n.currentIndexChanged.connect(lambda _=0: _hunt_apply(self) if self.hunt_btn.isChecked() else None)
    self.takes.currentIndexChanged.connect(lambda _=0: _hunt_from_takes(self))
    hrow = QHBoxLayout()
    hrow.setContentsMargins(0, 0, 0, 0)
    hrow.addWidget(self.hunt_btn)
    hrow.addWidget(self.hunt_n)
    hrow.addStretch(1)
    hbox = QWidget()
    hbox.setLayout(hrow)
    self.tk_box = _takes_panel(self)
    _takes_rebuild(self)

    # ---- the steps
    s1, l1 = _section("2", "Your clips", "Connect your videos to this card and press Add connected clips. Pick a clip in the list to work on it. No clips yet? Use step 1 to make a new one from your pictures.")
    for w in widgets([self.lst, add_conn]) + (widgets([sound]) if sound is not None else []):
        l1.addWidget(w)
    s2, l2 = _section("3", "Timeline", "Drag clips to move them, drag the edges to trim, S splits. Right-click a clip to Extend, Prepend, Bridge or Loop it.")
    l2.addWidget(self.ed_open)
    s3, l3 = _section("1", "Make new footage", "Pick what to make, describe it, press Generate. Connected pictures keep a person or a look.")
    l3.addWidget(self.pic_lab)
    arow = holder(self.action)
    arow.layout().insertWidget(1, self.secs)                # the exact length sits where Short / Medium / Long was
    l3.addWidget(arow)
    self.info.setMinimumHeight(34)
    l3.addWidget(self.info)
    l3.addWidget(self.ed_row)
    l3.addWidget(self.prompt)
    if grip is not None:
        l3.addWidget(holder(grip))
    import prompt_tools
    self.prompt_h = 120                                       # the words box starts taller here (the card's height already allows for it)
    self.prompt.setFixedHeight(self.prompt_h)
    pbar = QHBoxLayout()
    pbar.setContentsMargins(0, 0, 0, 0)
    pbar.setSpacing(4)
    pbar.addStretch(1)
    for txt, dlt, tip in (("Taller", 70, "Makes the words box taller"), ("Shorter", -70, "Makes the words box shorter")):
        pb = QPushButton("\u25b2 " + txt if dlt > 0 else "\u25bc " + txt)
        pb.setFixedHeight(18)
        pb.setToolTip(tip)
        pb.setStyleSheet(_palette.theme_qss("QPushButton{color:#b39a55;background:transparent;border:1px solid #4a4332;border-radius:3px;font-size:10px;padding:0 6px;}QPushButton:hover{background:#2a261c;}"))
        pb.clicked.connect(lambda _=False, d=dlt: self.set_prompt_h(self.prompt_h + d))
        pbar.addWidget(pb)
    l3.addLayout(pbar)
    l3.addWidget(self.neg_box)
    l3.addWidget(hbox)
    l3.addWidget(self.hunt_lab)
    tools = QLabel("<span style='color:#8a8f98;'>Model, LoRA and quality for this clip</span>")
    l3.addWidget(tools)
    l3.addWidget(holder(self.anchor))                         # the row: anchor, quality (direct / small draft / dual stage), 2D upscaler, takes, chain steps
    l3.addWidget(holder(self.h3))                             # the MiniMax H3 model
    l3.addWidget(self.lrow)                                   # LoRAs: add, remove, switch off
    self.step3_lay = l3
    s5, l5 = _section("4", "Finish", "The last passes, applied when a take is added or a single version is made: enlarge to 1080p or 4K, and calm flicker.")
    l5.addWidget(holder(self.finish))
    l5.addWidget(self.match)

    more = QPushButton("More options  +")
    more.setCheckable(True)
    mbox = QWidget()
    ml = QVBoxLayout(mbox)
    ml.setContentsMargins(0, 0, 0, 0)
    ml.setSpacing(6)
    for w in widgets([pin_add, self.preset]) + ([holder(fade)] if fade is not None else []) + [holder(self.full_btn)]:
        ml.addWidget(w)
    mbox.hide()
    more.toggled.connect(lambda on: (mbox.setVisible(on), more.setText("Fewer options  -" if on else "More options  +"), self.set_local_row(True)))
    for w in (s3, s1, s2, s5):
        self.vbox.addWidget(w)
    self.vbox.addWidget(more)
    self.vbox.addWidget(mbox)
    if st is not None:
        self.vbox.addWidget(st)
    self.more_btn2 = more
    _hunt_from_takes(self)


def _takes_panel(self):
    box = QWidget()
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(4)
    head = QHBoxLayout()
    self.pic_lab = QLabel("")
    self.pic_lab.setStyleSheet("color:#8a8f98;font-size:11px;")
    self.pic_lab.setWordWrap(True)
    head.addStretch(1)
    self.tk_hist = QComboBox()
    self.tk_hist.setToolTip("Every seed hunt is remembered with its seeds and words. Open an earlier one, pick another take of it, and carry on from there.")
    self.tk_hist.activated.connect(lambda i: (TH.open_batch(self, i - 1) and (_takes_rebuild(self), _take_play(self, True))) if i > 0 else None)
    head.addWidget(self.tk_hist)
    self.tk_man = QPushButton("Manage earlier takes")
    self.tk_man.setToolTip("Opens every remembered seed hunt in one window: pick one or several, then Open or Delete (with or without their video files).")
    self.tk_man.clicked.connect(lambda: TH.manage(self, self.canvas.window()))
    head.addWidget(self.tk_man)
    self.tk_del = QPushButton("Delete batch")
    self.tk_del.setToolTip("Removes the batch picked in the Earlier takes list. You are asked whether its video files go from the disk too.")
    self.tk_del.clicked.connect(lambda: _hist_delete(self))
    head.addWidget(self.tk_del)
    self.tk_snd = QComboBox()
    self.tk_snd.setToolTip("The picture and the sound of a take come from the same seed. Pick the picture with the take buttons below, and here the take whose sound you like best: its sound goes on the picture you add to the timeline.")
    self.tk_snd.addItem("Sound: this take's own")
    head.addWidget(self.tk_snd)
    for text, tip, fn in (("Free space", "Shrinks the video files of takes you are not using to small proxies (the seeds and words are kept, so you can still add them to the timeline at full quality)", lambda: TH.free_space(self)),
                          ("Play", "Plays the chosen take joined to the clips next to it", lambda: _take_play(self)),
                          ("Dismiss", "Throws the chosen take out (the file stays on disk)", lambda: _take_dismiss(self)),
                          ("Delete take", "Deletes the chosen take from every list, and from the disk too if you say yes", lambda: _take_delete(self)),
                          ("Add to timeline", "Puts the chosen take on the timeline, then runs the final passes: it is made again at full quality with the same seed, then your Finish and Flicker settings", lambda: _take_add(self))):
        b = QPushButton(text)
        if text == "Add to timeline":
            b.setObjectName("run")
        b.setToolTip(tip)
        b.clicked.connect(fn)
        head.addWidget(b)
    v.addLayout(head)
    holder = QWidget()
    holder.setStyleSheet("background:#141619;")
    self.tk_lay = QHBoxLayout(holder)
    self.tk_lay.setContentsMargins(0, 0, 0, 0)
    sc = QScrollArea()
    sc.setWidget(holder)
    sc.setWidgetResizable(True)
    sc.setFixedHeight(122)
    sc.setStyleSheet(_palette.theme_qss("QScrollArea{background:#121110;border:1px solid #3a352b;border-radius:6px;} QScrollArea>QWidget>QWidget{background:#121110;} QScrollBar:horizontal{background:#121110;height:10px;} QScrollBar::handle:horizontal{background:#3a352b;border-radius:4px;}"))
    v.addWidget(sc)
    box.setMinimumHeight(170)
    return box


def _embed(self):
    """The timeline inside the card: tracks, clips, fades, a preview, and a button that renders it into the row."""
    import timeline_editor as TE
    self.tk_sel = 0
    box = QWidget()
    v = QVBoxLayout(box)
    v.setContentsMargins(0, 0, 0, 0)
    v.setSpacing(4)
    bar = QHBoxLayout()
    bar.setSpacing(4)
    self.tl_view = TE.TimelineView(_model(self), lambda: (self.canvas.touch(), _tl_selected(self, self.tl_view.get(self.tl_view.sel) if self.tl_view.sel is not None else None)))
    import studio_capture
    for text, tip, fn in (("Record", "Capture a motion reference", lambda: studio_capture.show(self.canvas.win,node=self)),
                          ("+ Video", "Add a video track (higher tracks lie over lower ones)", lambda: (TE.add_track(_model(self), "video"), self.tl_view.changed())),
                          ("+ Audio", "Add an audio track", lambda: (TE.add_track(_model(self), "audio"), self.tl_view.changed())),
                          ("Add clip", "Add video or audio files to the timeline", lambda: _tl_add(self)),
                          ("Split", "Cut the picked clip at the playhead (key S)", lambda: (self.tl_view.split_selected(), _tl_release(self))),
                          ("Undo", "Go back one step (Ctrl+Z)", lambda: self.tl_view.undo_last()),
                          ("From the row", "Fill the timeline again from the clips in the list above", lambda: _from_row(self))):
        b = QPushButton(text)
        b.setToolTip(tip)
        b.clicked.connect(fn)
        bar.addWidget(b)
    ub = QPushButton("Upscale clip")
    ub.setToolTip("Upscale the picked clip inside the model: pick it on the timeline, press this. Sharper picture and faces, its sound is kept.")
    ub.clicked.connect(lambda: _up_clip(self))
    bar.addWidget(ub)
    from PySide6.QtWidgets import QDoubleSpinBox
    self.up_scale = QDoubleSpinBox()
    self.up_scale.setRange(1.1, 4.0)
    self.up_scale.setSingleStep(0.1)
    self.up_scale.setDecimals(2)
    self.up_scale.setValue(2.0)
    self.up_scale.setPrefix("size x ")
    self.up_scale.setToolTip("How much bigger Upscale clip makes the clip: 1.2, 1.5, 2 ... Type any value from 1.1 to 4. A smaller size is faster and uses less of the graphics card.")
    self.up_scale.valueChanged.connect(lambda _=0: self.canvas.touch())
    bar.addWidget(self.up_scale)
    self.up_steps = QSpinBox()
    self.up_steps.setRange(1, 3)
    self.up_steps.setPrefix("steps: ")
    self.up_steps.setToolTip("Stepped upscaling, inside the MiniMax H3 latent space: 1 = one jump to the full size. 2 or 3 = the size grows in smaller jumps, with a light redraw of the detail after each one (sharper fine detail on big sizes, slower).")
    self.up_steps.valueChanged.connect(lambda _=0: self.canvas.touch())
    bar.addWidget(self.up_steps)
    self.up_detail = QComboBox()
    self.up_detail.addItems(["Detail: faithful", "Detail: balanced", "Detail: maximum", "Detail: crisp (Open-H3 refiner, Tela)"])
    self.up_detail.setCurrentIndex(1)
    self.up_detail.setToolTip("How much the upscale may redraw. Faithful keeps the clip as it is and only sharpens. Balanced (default) brings back faces and surfaces from your reference pictures. Maximum redraws the most: the most detail and the closest faces to the references, with a little more change from the original. It also takes longer.")
    self.up_detail.currentIndexChanged.connect(lambda _=0: self.canvas.touch())
    bar.addWidget(self.up_detail)
    self.up_hold = QSpinBox()
    self.up_hold.setRange(0, 100)
    self.up_hold.setValue(70)
    self.up_hold.setSuffix(" %")
    self.up_hold.setToolTip("Hold people still: inside every person the picture stays the original (enlarged and sharpened) so they cannot morph or drift. 0 = off, 100 = fully the original. The rest of the picture is refined as usual.")
    self.up_ptex = QSpinBox()
    self.up_ptex.setRange(0, 100)
    self.up_ptex.setValue(60)
    self.up_ptex.setSuffix(" %")
    self.up_ptex.setToolTip("Person detail (SAM 3 finds the people): gives skin, hair and clothes their fine texture back, only inside the people, against a plastic look. 0 = off.")
    self.up_match = QSpinBox()
    self.up_match.setRange(0, 100)
    self.up_match.setValue(70)
    self.up_match.setSuffix(" %")
    self.up_match.setToolTip("Source matching: how closely the upscale follows your original clip. Higher keeps its shapes, colours and brightness and only adds fine detail, so the result stays true and crisp, not mushy. 0 = off.")
    self.up_faces = QCheckBox("Face close-ups")
    self.up_faces.setChecked(True)
    self.up_faces.setToolTip("Finds the faces in your reference pictures and sends close-ups of them as extra references, so faces match your photos.")
    self.up_far = QCheckBox("Fix distant faces")
    self.up_far.setChecked(False)
    self.up_far.setToolTip("Tela engine only. Finds small faces in wide shots (people far away), follows each one, and re-draws just that small area at high detail (Tela's face fix), then blends it back. Slower. Turn the Tela engine on in Models first.")
    self.up_tiles = QComboBox()
    self.up_tiles.addItems(["Tiles: automatic", "Tiles: off", "Tiles: 2 x 1", "Tiles: 1 x 2", "Tiles: 2 x 2", "Tiles: 3 x 2", "Tiles: 3 x 3"])
    self.up_tiles.setToolTip("Upscales a big picture in overlapping pieces with soft seams, so the model spends its full detail on every part and needs less memory. Automatic: pieces only when the result is bigger than about 1600 pixels. Slower, because every piece is a full upscale.")
    self.up_mats = QCheckBox("Material close-ups")
    self.up_mats.setChecked(True)
    self.up_mats.setToolTip("Finds the roof, stone walls and timber in your reference pictures and sends close-ups of them as extra references, so the materials match your photos.")
    self.up_fast = QCheckBox("Fast upscale")
    self.up_fast.setChecked(False)
    self.up_off = []
    ob = QPushButton("Upscale options")
    ob.setToolTip("Size, detail, upscaler, hold people still, face close-ups, which pictures are used, and Try 2 seconds first.")
    ob.clicked.connect(lambda: __import__("timeline_upscale_panel").show(self))
    bar.addWidget(ob)
    hb = QPushButton("How to")
    hb.setToolTip("Step by step: sharp footage, Upscale clip, takes and disk space")
    hb.clicked.connect(lambda: __import__("timeline_help").show(self))
    bar.addWidget(hb)
    self.tl_playbtn = QPushButton("Play")
    self.tl_playbtn.setToolTip("Plays the whole timeline here with sound (Space). The first time, and after any change, a small quick copy is made first.")
    self.tl_playbtn.setObjectName("run")
    self.tl_playbtn.clicked.connect(lambda: _tl_play(self))
    bar.insertWidget(0, self.tl_playbtn)
    v.addLayout(bar)
    zr = QHBoxLayout()
    zr.setSpacing(6)
    zr.addWidget(QLabel("Zoom"))
    self.tl_zoom = QSlider(Qt.Orientation.Horizontal)
    self.tl_zoom.setRange(0, 1000)
    self.tl_zoom.setToolTip("Slide left to squeeze the whole timeline into view, right to see the clips big. The playhead stays in view.")
    zr.addWidget(self.tl_zoom, 1)
    for text, tip, fn in (("Fit all", "Squeezes the whole timeline into the width of the card", lambda: _tl_fit(self)),
                          ("Pick all", "Picks every clip (Ctrl+A)", lambda: self.tl_view.select_all()),
                          ("Insert at playhead...", "Adds clips exactly where the playhead is. Everything after it on that track moves along to make room; a clip under the playhead is cut in two.", lambda: _tl_insert(self))):
        b = QPushButton(text)
        b.setToolTip(tip)
        b.clicked.connect(fn)
        zr.addWidget(b)
    self.tl_delbtn = QPushButton("Delete picked")
    self.tl_delbtn.setToolTip("Deletes every picked clip (Delete key). Ctrl + click or a box drag picks several. Ctrl+Z brings them back.")
    self.tl_delbtn.clicked.connect(lambda: self.tl_view.delete_selected())
    zr.addWidget(self.tl_delbtn)
    v.addLayout(zr)

    def _pps_of(val):
        return 2.0 * (200.0 ** (val / 1000.0))

    def _slider_moved(val):
        vw = self.tl_view
        t = vw.t
        sc_ = self.tl_sc
        off = vw.x_of(t) - sc_.horizontalScrollBar().value()           # keep the playhead where it is on the screen
        vw.on_zoom = lambda: None
        vw.set_pps(_pps_of(val))
        vw.on_zoom = _view_zoomed
        sc_.horizontalScrollBar().setValue(int(max(0, vw.x_of(t) - min(max(off, 20), sc_.viewport().width() - 20))))

    def _view_zoomed():
        pps = self.tl_view.pps
        self.tl_zoom.blockSignals(True)
        self.tl_zoom.setValue(int(round(1000.0 * math.log(max(pps, 2.0) / 2.0) / math.log(200.0))))
        self.tl_zoom.blockSignals(False)
    self.tl_zoom.valueChanged.connect(_slider_moved)
    self.tl_view.on_zoom = _view_zoomed
    _view_zoomed()
    sc = QScrollArea()
    self.tl_sc = sc
    sc.setWidget(self.tl_view)
    sc.setWidgetResizable(False)
    sc.setFixedHeight(214)
    sc.setStyleSheet(_palette.theme_qss("QScrollArea{background:#121110;border:1px solid #3a352b;border-radius:6px;} QScrollArea>QWidget>QWidget{background:#121110;} QScrollBar:vertical{background:#121110;width:10px;} QScrollBar::handle:vertical{background:#3a352b;border-radius:4px;min-height:20px;} QScrollBar:horizontal{background:#121110;height:10px;} QScrollBar::handle:horizontal{background:#3a352b;border-radius:4px;min-width:20px;} QScrollBar::add-line,QScrollBar::sub-line{width:0;height:0;} QScrollBar::add-page,QScrollBar::sub-page{background:transparent;}"))
    v.addWidget(sc)
    ctl = QHBoxLayout()
    self.tl_prev = _Player(lambda sec: _tl_pos(self, sec), lambda: _tl_end(self), lambda: _tl_fail(self))
    ctl.addWidget(self.tl_prev)
    col = QVBoxLayout()
    self.tl_info = QLabel("")
    self.tl_info.setWordWrap(True)
    self.tl_info.setStyleSheet("color:#9aa0a8;font-size:11px;")
    col.addWidget(self.tl_info)
    fr = QHBoxLayout()
    self.tl_fin, self.tl_fout, self.tl_vol = QDoubleSpinBox(), QDoubleSpinBox(), QDoubleSpinBox()
    for sp, lab, hi, st, key, tip in ((self.tl_fin, "in", 10.0, 0.25, "fade_in", "Fade in (picture and sound) of the picked clip"), (self.tl_fout, "out", 10.0, 0.25, "fade_out", "Fade out of the picked clip"), (self.tl_vol, "vol", 2.0, 0.1, "vol", "Volume of the picked clip")):
        sp.setRange(0.0, hi)
        sp.setSingleStep(st)
        sp.setDecimals(2)
        sp.setToolTip(tip)
        sp.setFixedWidth(70)
        sp.valueChanged.connect(lambda x, k=key: _tl_set(self, k, x))
        fr.addWidget(QLabel(lab))
        fr.addWidget(sp)
    fr.addStretch(1)
    col.addLayout(fr)
    ctl.addLayout(col, 1)
    side = QVBoxLayout()
    rb = QPushButton("Render the timeline into the row")
    rb.setToolTip("Joins everything on the video tracks (layered) and the audio tracks (mixed) into one video and puts it in the row. Ref and Mask tracks are left out.")
    rb.clicked.connect(lambda: _tl_render(self))
    side.addWidget(rb)
    hint = QLabel("Right-click a clip: Extend, Prepend, Bridge, Loop. Space plays, Ctrl+wheel zooms, a sideways wheel moves the playhead. Ref track: guides new footage. Mask track: the part Edit part redoes.")
    hint.setWordWrap(True)
    hint.setStyleSheet("color:#6c7078;font-size:10px;")
    side.addWidget(hint)
    ctl.addLayout(side, 1)
    v.addLayout(ctl)
    box.setMinimumHeight(352 + 120)
    self.tl_view.on_action = lambda act, c: _tl_action(self, act, c)
    self.tl_view.on_select = lambda c: _tl_selected(self, c)
    self.tl_view.on_release = lambda: _tl_release(self)
    self._tl_timer = QTimer()
    self._tl_timer.setSingleShot(True)
    self._tl_timer.timeout.connect(lambda: _tl_frame(self))
    self.tl_view.play_handler = lambda: _tl_play(self)
    self.tl_info_msg = lambda t: self.tl_info.setText(t)

    def moved(t):                                    # the playhead was moved by hand: the picture follows (and playback carries on from there)
        if self.tl_prev.previewing:
            self.tl_prev.leave_preview()
            _tl_set_play_text(self)
        if _tl_playing(self):
            self.tl_prev.seek(t)
        else:
            self._tl_timer.start(150)
            if getattr(self, "_pv_file", None):
                self.tl_prev.seek(t)
    self.tl_view.on_playhead = moved
    _tl_selected(self, None)
    return box


def build_panel(self):
    r = _orig_build(self)
    self.ed_paint_path, self.masks, self.tl_model = "", [], None
    self.secs = QDoubleSpinBox()
    self.secs.setRange(2.0, 14.0)
    self.secs.setSingleStep(0.5)
    self.secs.setDecimals(1)
    self.secs.setPrefix("Length ")
    self.secs.setSuffix(" s")
    self.secs.setFixedWidth(120)
    self.secs.setToolTip("How many seconds of new footage to make (up to 14). It is rounded to what MiniMax H3 can make: its clips come in steps of about 0.7 seconds. Extend and Prepend add this on top of the clip they continue.")
    self.secs_user = False
    self.secs.valueChanged.connect(lambda _=0: (setattr(self, "secs_user", True), _secs_note(self), self.canvas.touch()))
    row = QWidget()
    vl = QVBoxLayout(row)
    vl.setContentsMargins(0, 0, 0, 0)
    vl.setSpacing(4)
    hl = QHBoxLayout()
    hl.setContentsMargins(0, 0, 0, 0)
    self.ed_area = QLineEdit()
    self.ed_area.setStyleSheet("QLineEdit{background:#0d0d0c;color:#eceef0;border:1px solid #2a2a26;border-radius:6px;padding:4px 8px;}")
    self.ed_area.setPlaceholderText("What to change: its name, e.g. the sofa, the left wall, the car")
    self.ed_area.setToolTip("SAM 3 finds this in the clip and follows it through every frame. Leave empty if you paint the area or use a mask clip.")
    self.ed_area.textChanged.connect(lambda _=0: self.canvas.touch())
    self.ed_paintb = QPushButton("Paint it instead...")
    self.ed_paintb.setToolTip("Paint the area on the first frame of the picked clip. It is used instead of the name.")
    self.ed_paintb.clicked.connect(lambda: _paint_area(self))
    self.ed_crop = QCheckBox("Zoom in on it")
    self.ed_crop.setChecked(True)
    self.ed_crop.setToolTip("Sharper result for small areas: only the part around it goes to MiniMax H3 (so it is made at full detail), then it is put back into the whole clip. Turn off for large areas.")
    self.ed_margin = QSpinBox()
    self.ed_margin.setRange(5, 100)
    self.ed_margin.setValue(25)
    self.ed_margin.setSuffix(" %")
    self.ed_margin.setFixedWidth(70)
    self.ed_margin.setToolTip("Room around the area inside the crop")
    self.ed_keep = QCheckBox("Redo the rest instead")
    self.ed_keep.setToolTip("Turns it round: the named, painted or masked part is kept as it is and everything else is redone (no crop).")
    self.ed_win = QSpinBox()
    self.ed_win.setRange(3, 15)
    self.ed_win.setValue(8)
    self.ed_win.setSuffix(" s")
    self.ed_win.setToolTip("Long clips are edited in windows of this length. Each window starts from the end of the one before, so a long edit stays one continuous piece.")
    self.ed_win.setFixedWidth(70)
    self.ed_clear = QPushButton("Clear paint")
    self.ed_clear.clicked.connect(lambda: _clear_paint(self))
    self.ed_clear.hide()
    hl.addWidget(self.ed_area, 1)
    for wdg in (self.ed_paintb, self.ed_clear, self.ed_crop, self.ed_margin, self.ed_keep, QLabel("Long clips: pieces of"), self.ed_win):
        hl.addWidget(wdg)
    vl.addLayout(hl)
    self.ed_row = row
    self.vbox.insertWidget(max(0, self.vbox.indexOf(self.h3)), row)
    self.w = max(self.w, 900)                       # wide, so the timeline has room and the options sit in one row
    self.ed_open = _embed(self)
    self.lst.currentRowChanged.connect(lambda _=0, s=self: (setattr(s, "tk_sel", 0), _takes_rebuild(s), _show_clip(s, s.items[s.lst.currentRow()]["path"] if 0 <= s.lst.currentRow() < len(s.items) else "")))
    self.vbox.insertWidget(max(0, self.vbox.indexOf(self.h3)), self.ed_open)
    _restructure(self)
    self._act_changed()
    return r


_orig_init = T.TimelineNode.__init__


def _init(self, *a, **k):
    _orig_init(self, *a, **k)
    _place_generate(self)
    self._live_timer = QTimer()                         # repaints the live preview in the big picture while a take is made
    self._live_timer.timeout.connect(lambda: self.update() if self.busy and getattr(self, "_live", None) else None)
    self._live_timer.start(120)


def _place_generate(self):
    """The Generate button is added after the panel is built; put it at the end of step 1, under the seed hunt switch."""
    rb = getattr(self, "run_btn", None)
    lay = getattr(self, "step3_lay", None)
    if rb is None or lay is None:
        return
    box = QWidget()
    nl = QHBoxLayout(box)
    nl.setContentsMargins(0, 4, 0, 0)
    nl.setSpacing(6)
    self.vbox.removeItem(self.row)
    self._old_row = self.row
    while self.row.count():
        x = self.row.takeAt(0)
        if x.widget() is not None:
            nl.addWidget(x.widget(), 1 if x.widget() is rb else 0)
    lay.addWidget(box)
    self.gen_box = box
    tl = QLabel("<span style='color:#eceef0;font-weight:700;'>Your takes</span> <span style='color:#8a8f98;'>&nbsp;Click one to watch it in the picture at the top. Add to timeline puts it on the timeline and makes it again at full quality.</span>")
    tl.setWordWrap(True)
    lay.addWidget(tl)
    lay.addWidget(self.tk_box)
    if hasattr(self, "proxy"):
        self.set_local_row(True)


_SECS_DEFAULT = {0: 5.0, 1: 3.5, 2: 3.5, 4: 5.0, 6: 8.0}


def _secs_note(self):
    a = self.action.currentIndex()
    if a not in _SECS_DEFAULT:
        return
    ctx = 5 if self.anchor.currentIndex() == 1 else T.CTX
    n = T.total_for(a, self.secs.value(), self.length.currentIndex(), ctx, {"step": 17, "offset": 5})
    base = getattr(self, "_info_base", None)
    if base is None:
        base = self.info.text()
    self.info.setText(base + "   New footage: about %.1f s (%d frames at 24 per second)." % (T.secs_of(a, n, ctx), n))


def _act_changed(self):
    _orig_act(self)
    if not hasattr(self, "ed_row"):
        return
    a = self.action.currentIndex()
    self.length.setVisible(False)
    self.secs.setVisible(a not in (3, 5, ACT_EDIT, ACT_UP, ACT_FACE))
    if not self.secs_user and a in _SECS_DEFAULT:
        self.secs.blockSignals(True)
        self.secs.setValue(_SECS_DEFAULT[a])
        self.secs.blockSignals(False)
    self.ed_row.setVisible(a == ACT_EDIT)
    if hasattr(self, "proxy"):
        self.set_local_row(True)
    if a == ACT_EDIT:
        self.length.setVisible(False)
        self.prompt.setVisible(True)
        self.info.setText("1. Pick the clip in the list.  2. Type the name of the part (the sofa) or paint it.  3. Say below what it becomes, then press Generate. Only that part changes; the rest of the clip stays as it was.")
    if a == ACT_FACE:
        self.prompt.setVisible(True)
        self.info.setText("1. Connect a clear, front-on picture of the face it should be.  2. Pick the clip in the list or on the timeline.  3. Press Generate. The face is tracked, redrawn from your picture and pasted back; everything else, and the sound, stays as it was. Runs on this computer. Optional: describe the person in the box above.")
    if a == ACT_UP:
        self.prompt.setVisible(True)
        self.info.setText("Pick the clip in the list or on the timeline, then press Generate. It is encoded, enlarged 2x by the H3 latent upscaler and refined at the new size, with its own sound kept. Your Finish settings (enlarge, flicker, match the source) run after. The words box is optional.")
    self._info_base = self.info.text()
    _secs_note(self)


def extra_json(self):
    d = _orig_extra(self)
    d.update(ed_area=self.ed_area.text(), ed_paint=self.ed_paint_path, ed_crop=self.ed_crop.isChecked(), ed_margin=self.ed_margin.value(), ed_keep=self.ed_keep.isChecked(), ed_win=self.ed_win.value(), up_scale=self.up_scale.value(), up_steps=self.up_steps.value(), up_fast=self.up_fast.isChecked(), up_detail=self.up_detail.currentIndex(), up_hold=self.up_hold.value(), up_match=self.up_match.value(), up_ptex=self.up_ptex.value(), up_faces=self.up_faces.isChecked(), up_far=self.up_far.isChecked(), up_mats=self.up_mats.isChecked(), up_tiles=self.up_tiles.currentIndex(), up_off=list(self.up_off), masks=list(self.masks), tl_model=self.tl_model, pending=getattr(self, "pending", None), tk_batches=TH.hist(self)[:TH.MAX_BATCHES], proxies=TH.proxies(self), secs=self.secs.value(), secs_user=self.secs_user)
    return d


def load_extra(self, d):
    _orig_load(self, d)
    self.ed_area.setText(d.get("ed_area", ""))
    self.ed_paint_path = d.get("ed_paint", "") if os.path.exists(d.get("ed_paint", "") or "") else ""
    self.ed_crop.setChecked(bool(d.get("ed_crop", True)))
    self.ed_margin.setValue(int(d.get("ed_margin", 25)))
    self.ed_keep.setChecked(bool(d.get("ed_keep", False)))
    self.ed_win.setValue(int(d.get("ed_win", 8)))
    self.up_scale.setValue(float(d.get("up_scale", 2.0) or 2.0))
    self.up_steps.setValue(int(d.get("up_steps", 1) or 1))
    detail = int(d.get("up_detail", 1))
    self.up_detail.setCurrentIndex(detail if 0 <= detail < self.up_detail.count() else 1)
    self.up_hold.setValue(int(d.get("up_hold", 70)))
    self.up_match.setValue(int(d.get("up_match", 70)))
    self.up_ptex.setValue(int(d.get("up_ptex", 60)))
    self.up_mats.setChecked(bool(d.get("up_mats", True)))
    self.up_fast.setChecked(bool(d.get("up_fast", False)))
    self.up_tiles.setCurrentIndex(int(d.get("up_tiles", 0)))
    self.up_faces.setChecked(bool(d.get("up_faces", True)))
    self.up_far.setChecked(bool(d.get("up_far", False)))
    self.up_off = [x for x in (d.get("up_off") or []) if isinstance(x, str)]
    _paint_state(self)
    self.secs_user = bool(d.get("secs_user", False))
    if self.secs_user:
        self.secs.blockSignals(True)
        self.secs.setValue(float(d.get("secs", 5.0)))
        self.secs.blockSignals(False)
    self.tk_batches = [b for b in (d.get("tk_batches") or []) if isinstance(b, dict) and isinstance(b.get("p"), dict) and b["p"].get("takes")]
    self.proxies = [p for p in (d.get("proxies") or []) if isinstance(p, str)]
    pd = d.get("pending")
    if isinstance(pd, dict):                                          # takes whose file is gone are dropped, the others stay
        pd = dict(pd, takes=[t for t in pd.get("takes", []) if os.path.exists(t.get("path", ""))])
    self.pending = pd if isinstance(pd, dict) and pd.get("takes") else None
    self.masks = [p for p in (d.get("masks") or []) if isinstance(p, str)]
    self.tl_model = d.get("tl_model") if isinstance(d.get("tl_model"), dict) else None
    _rebind(self)
    self._act_changed()
    if hasattr(self, "tk_lay"):                                       # the Earlier takes list and the take buttons are shown as soon as the project loads
        _takes_rebuild(self)


def refresh(self, keep=None):
    _orig_refresh(self, keep)
    if hasattr(self, "tk_lay"):
        _takes_rebuild(self)
    if hasattr(self, "tl_view") and self.items:
        if not _model(self)["clips"]:
            _from_row(self)
        else:
            _insert_new(self)
    if getattr(self, "lst", None) is not None:
        for i, it in enumerate(self.items):
            if it.get("edited") and i < self.lst.count():
                self.lst.item(i).setText(self.lst.item(i).text() + "  (edited)")


_orig_run = T.RUNNERS["timeline"]


def run(c, g):
    if not [i for i in g.items if not i.get("ref")] and g.action.currentIndex() in (0, 1, 2, 3, 4, 5, ACT_EDIT, ACT_UP, ACT_FACE):
        g.action.setCurrentIndex(6)                  # no clips yet: make a new one from the connected pictures
    if g.action.currentIndex() == ACT_EDIT:
        return run_edit_part(c, g)
    if g.action.currentIndex() == ACT_FACE:
        import timeline_face
        return timeline_face.run_fix_faces(c, g)
    if g.action.currentIndex() == ACT_UP:
        import timeline_upscale
        return timeline_upscale.run_upscale(c, g)
    return _orig_run(c, g)


T.TimelineNode.build_panel = build_panel
T.TimelineNode.__init__ = _init
T.TimelineNode._act_changed = _act_changed
T.TimelineNode.extra_json = extra_json
T.TimelineNode.load_extra = load_extra
T.TimelineNode.refresh = refresh
T.TimelineNode.pending = None
T.TimelineNode.PANEL_H = T.TimelineNode.PANEL_H + 60 + 300 + 66 + 68 + 24      # taller words box, negative prompt box, button row
T.RUNNERS["timeline"] = run
