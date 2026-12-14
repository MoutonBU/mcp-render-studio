"""Video Timeline: Fix faces. The face in the picked clip is tracked, cut out, redrawn by MiniMax H3 (reference to video + the FaceSwap LoRA) from the picture connected to the
card, and pasted back with a soft edge. The rest of the clip, and its sound, stay exactly as they were. Runs on this computer through the local engine: no credits.
The graph is in face_fix.py; the crop / paste-back nodes are ours (mot_nodes/mot_face.py)."""
import json
import os
import random
import tempfile
import time

import face_fix as FF
import node_media
import node_timeline as T
import node_vedit


def run_fix_faces(c, g):
    import mot_studio_render as M
    import model_kits
    from comfy_client import ComfyClient, ComfyError
    from node_media import local_call, pics_in, run_ffmpeg, save_clip
    items = [dict(it) for it in g.items if os.path.exists(it["path"]) and not it.get("ref")]
    row = g.lst.currentRow()
    pk = g.items[row]["path"] if 0 <= row < len(g.items) else ""
    sel = next((i for i, it in enumerate(items) if it["path"] == pk), None)
    if sel is None:
        g.status.setText("Pick the clip in the list or on the timeline first.")
        return False
    pics = pics_in(c, g)
    if not pics:
        g.status.setText("Connect a picture of the face it should be (a clear, front-on photo) to this card first.")
        return False
    roots = []
    try:
        roots = list(model_kits.model_roots())
    except Exception:
        pass
    if model_kits.models_root() not in roots:
        roots.append(model_kits.models_root())
    picks, missing = FF.pick_models(roots)
    if missing:
        g.status.setText("Missing on this computer: %s." % "; ".join(missing))
        return False
    face_png = c._png_of(pics[0].path)[0]
    src = items[sel]["path"]
    extra = g.prompt.toPlainText().strip()
    prompt = FF.prompt_for(extra)
    url, folder = M.comfy_target()
    steps_, loras_ = g.local_extras()

    def work(prog):
        prog("Preparing the clip...")
        secs, W, H = node_vedit._clip_info(src)
        W, H = W // 2 * 2, H // 2 * 2
        tmp = tempfile.mkdtemp()
        norm = os.path.join(tmp, "full.mp4")
        T._norm(src, norm, W, H)
        N = T._frames(norm)
        pieces_def, tail = FF.chunks(N)
        if not pieces_def:
            raise RuntimeError("The clip is too short (under 9 frames).")
        msg = M.ensure_comfy(url, folder)
        if msg:
            raise RuntimeError(msg)
        import obvpm_setup
        msg = obvpm_setup.ready_2d_upscaler(folder, url, prog)          # copies our own nodes (crop / paste back) into the engine and restarts it when they are new
        if msg:
            raise RuntimeError(msg)
        cl = ComfyClient(url)
        stamp = int(time.time())
        fname = cl.upload("rs_ff_%d_face.png" % stamp, face_png)
        wf0 = FF.workflow(picks["unet"], picks["clip"], picks["vae"], picks["audio_vae"], picks["speed_lora"], picks["swap_lora"], picks["sam3"], steps=picks["steps"])
        seed = random.randint(0, 2 ** 31 - 1)
        done = []
        for k, (s, L) in enumerate(pieces_def):
            if c._stopped:
                raise ComfyError("Stopped.")
            tag = "part %d of %d" % (k + 1, len(pieces_def))
            prog("Preparing %s..." % tag)
            sv = os.path.join(tmp, "src%d.mp4" % k)
            vf = "trim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS" % (s, s + L)
            try:
                run_ffmpeg(["-i", norm, "-vf", vf, "-af", "atrim=start=%.4f:duration=%.4f,asetpts=PTS-STARTPTS" % (s / 24.0, L / 24.0), "-c:v", "libx264", "-crf", "12",
                            "-pix_fmt", "yuv420p", "-c:a", "aac", sv], 900)
            except RuntimeError:
                run_ffmpeg(["-i", norm, "-vf", vf, "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-an", sv], 900)
            vname = cl.upload("rs_ff_%d_p%d.mp4" % (stamp, k), open(sv, "rb").read())
            wfx = FF.fill(wf0, vname, fname, prompt, seed, L)
            missing_f = model_kits.ensure_files(wfx, prog, lambda: c._stopped)
            if missing_f:
                raise RuntimeError("These files are missing and I do not know where to get them: %s." % ", ".join(missing_f[:4]))
            prog("%s queued in ComfyUI..." % tag.capitalize())
            pid = cl.queue(wfx)

            def tick(sec, tag=tag):
                if c._stopped:
                    cl.interrupt()
                    raise ComfyError("Stopped.")
                mm, ss = divmod(int(sec), 60)
                prog("Fixing the face, %s, on this computer...  %d:%02d%s" % (tag, mm, ss, ("   " + cl.step_text()) if cl.step_text() else ""))
            info = cl.wait(pid, tick, timeout=3600, want="video")[0]
            data = cl.fetch_image(info)
            if not info["filename"].lower().endswith((".mp4", ".mov", ".webm")):
                raise RuntimeError("The engine did not return a video.")
            gp = save_clip(c, data, None)
            gn = os.path.join(tmp, "fix%d.mp4" % k)
            T._norm(gp, gn, W, H)
            done.append((gn, T._frames(gn)))
        pieces = [(p, n, 0) for p, n in done]
        if tail < N:                                             # the last few frames that do not fill a part stay as they were
            tp = os.path.join(tmp, "tail.mp4")
            run_ffmpeg(["-i", norm, "-vf", "trim=start_frame=%d,setpts=PTS-STARTPTS" % tail, "-af", "atrim=start=%.4f,asetpts=PTS-STARTPTS" % (tail / 24.0), "-c:v", "libx264",
                        "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "aac", tp], 900)
            pieces.append((tp, N - tail, 0))
        prog("Joining the parts...")
        out = node_media.new_video_path(c, "facefix")
        T.join_pieces(pieces, out)
        node_media.make_poster(out)
        return dict(path=out, orig=src)

    def done_(r):
        it = dict(path=r["path"], gen=True, edited=True, orig=r["orig"])
        real = [i for i, x in enumerate(g.items) if x["path"] == r["orig"]]
        if real:
            g.items[real[0]] = it
        else:
            g.items.append(it)
        g.refresh()
        g.add_result(r["path"])
    return local_call(c, g, work, done_, "Done. The face is redrawn from your picture; the rest of the clip and its sound are as they were. The original file is still on disk.")
