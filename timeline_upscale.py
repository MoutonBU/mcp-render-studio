"""Upscale a finished clip of the Video Timeline inside MiniMax H3's latent space (as the Timeline workflow's upscale does). The clip is encoded, enlarged 2x by the H3 latent upscaler and
refined at the new size; its sound is kept. Then the card's Finish settings (enlarge, calm flicker, match the source detail) run on it."""
import json
import os
import random
import subprocess
import sys
import tempfile
import time

import node_media
import node_timeline as T
import node_vedit


def _r32(v):
    return max(32, int(round(v / 32.0)) * 32)


def detect_text(c, g):
    """One plain line saying which model the upscale will refine with and how it is set up for it."""
    import video_workflows as VW
    try:
        names = g.h3_names()
        pick = g.h3.currentText() if g.h3.currentIndex() > 0 else ""
        w = next((c.win.workflow_by_name(nm) for nm in ([pick] if pick else names)), None)
        if not w:
            return "No MiniMax H3 model found."
        kind, steps = VW.h3_profile(w["wf"])
        what = {"fused": "Fused Turbo model (%d steps)", "fusion": "Turbo Fusion LoRA (%d steps)", "turbo": "turbo LoRA (%d steps)"}.get(kind)
        nm = pick or (names[0] if names else "")
        return "Model: %s. %s" % (nm[:60], ("Detected a " + what % steps + ": the refine takes the end of its own noise schedule and uses a plain sampler.") if what else "Detected a full-step model: the refine takes part of its own noise schedule.")
    except Exception:
        return ""


def _deband(c, gp, tmp, prog):
    """Crisp results: smooth areas (sky, walls, shadows) can show contour bands after the refiner. A light debanding filter plus a little fine grain (dither) breaks the steps up. Off with "crisp_deband": false in settings.json."""
    import mot_studio_render as M
    from node_media import run_ffmpeg, save_clip
    if not M.SETTINGS.get("crisp_deband", True):
        return gp
    try:
        dst = os.path.join(tmp, "deband_%d.mp4" % random.randint(0, 10 ** 8))
        run_ffmpeg(["-i", gp, "-vf", "deband=1thr=0.03:2thr=0.03:3thr=0.03:range=24:blur=1,noise=alls=2:allf=t+u", "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", "-c:a", "copy", dst], 1800)
        prog("Smoothed colour banding.")
        return save_clip(c, open(dst, "rb").read(), None)
    except Exception:
        return gp


def run_upscale(c, g):
    import mot_studio_render as M
    import model_kits
    import video_workflows as VW
    from comfy_client import ComfyClient, ComfyError, fill_workflow
    from node_media import local_call, pics_in, run_ffmpeg, save_clip
    import starlight
    detail = g.up_detail.currentIndex() if hasattr(g,"up_detail") else 0
    if starlight.choice(detail):
        trial = bool(getattr(g,"_up_trial",False))
        g._up_trial = False
        return starlight.send(g,trial)
    items = [dict(it) for it in g.items if os.path.exists(it["path"]) and not it.get("ref")]
    row = g.lst.currentRow()
    pk = g.items[row]["path"] if 0 <= row < len(g.items) else ""
    sel = next((i for i, it in enumerate(items) if it["path"] == pk), None)
    if sel is None:
        g.status.setText("Pick the clip to upscale in the list or on the timeline first.")
        return False
    names = g.h3_names()
    pick = g.h3.currentText() if g.h3.currentIndex() > 0 else ""
    topaz = detail in (4, 5, 6)                # Topaz Video does the upscale (no MiniMax model needed)
    w = {"wf": {}} if topaz else next((c.win.workflow_by_name(nm) for nm in ([pick] if pick else names)), None)
    if not w:
        g.status.setText("Install a MiniMax H3 reference model first (Models page: MiniMax H3 - reference to video).")
        return False
    picked = items[sel]["path"]                                 # the file the timeline holds now
    lo = items[sel].get("lo")
    src = lo if lo and os.path.exists(lo) else picked          # an upscaled clip is upscaled again from its ORIGINAL small clip, never from the big one
    typed = g.prompt.toPlainText().strip()
    off = set(getattr(g, "up_off", []) or [])
    pics = [p for p in pics_in(c, g)[:9] if p.title not in off]          # your reference pictures (the ones switched off in the Upscale options are left out)
    pngs = [c._png_of(p.path)[0] for p in pics]
    base = typed or (items[sel].get("recipe") or {}).get("prompt") or "Sharp, natural detail. The picture and the movement stay exactly as they are."
    if pics:
        base = VW.tag_prompt(base, pics, [], [])
        if "<Picture" not in base:                                   # pictures the words do not name are still the references, as in Generate
            base = "Reference pictures: " + ", ".join("<Picture %d>" % (i + 1) for i in range(len(pics))) + ". " + base
        if not typed:
            base += "\nKeep every face exactly like the reference pictures: crisp eyes, skin texture, teeth and hair."
    upk = g.upk.currentIndex()
    up2d = upk == 1
    kind, base_steps = VW.h3_profile(w["wf"])
    crisp = bool(hasattr(g, "up_detail") and g.up_detail.currentIndex() == 3)            # NVIDIA's Open-H3 refiner through Tela
    lvl = max(0, min(2, g.up_detail.currentIndex())) if hasattr(g, "up_detail") else 1
    frac = (0.25, 0.5, 0.75)[lvl]                                # how much of the model's own noise schedule the refine takes: faithful, balanced, maximum
    samp_name = "euler" if kind else "er_sde"                    # a turbo model is sampled plainly; a full model keeps the stochastic refine
    sig_levels = ("0.4400, 0.2900, 0.1400, 0.0000", "0.7250, 0.5900, 0.4400, 0.2900, 0.1400, 0.0000", "0.8500, 0.7400, 0.6200, 0.5000, 0.3800, 0.2600, 0.1300, 0.0000")
    sig = sig_levels[lvl]   # only used when the model has no scheduler of its own to take it from
    model_note = {"fused": "Fused Turbo model", "fusion": "Turbo Fusion LoRA", "turbo": "turbo LoRA", "": "full-step model"}[kind or ""]
    trial = bool(getattr(g, "_up_trial", False))
    g._up_trial = False
    hold = (g.up_hold.value() / 100.0) if hasattr(g, "up_hold") else 0.0
    want_faces = bool(g.up_faces.isChecked()) if hasattr(g, "up_faces") else False
    want_mats = bool(g.up_mats.isChecked()) if hasattr(g, "up_mats") else False
    fast = bool(g.up_fast.isChecked()) if hasattr(g, "up_fast") else False        # Fast: one piece, no close-up pictures, the lightest refine
    if fast:
        want_mats = False                      # the face close-ups stay: without them the refine draws a different face
        frac = min(frac, 0.25)
        lvl = 0
        sig = sig_levels[0]
    crisp_c = False                                              # crisp through ComfyUI (Tela off): NVIDIA's refiner LoRA at 1.0, 3 Euler steps from sigma 0.909, no CFG
    crisp_file = ""
    if crisp and "MiniMaxH3" in json.dumps(w["wf"]):
        try:
            import shutil
            import model_kits
            import tela_engine as _T
            for nm in ((_T.REFINER_FAST, _T.REFINER) if fast else (_T.REFINER,)):      # Fast: the small refiner (loads much faster)
                dstl = os.path.join(model_kits.models_root(), "loras", nm)
                srcl = os.path.join(_T.models_home(), "loras", nm)
                if not os.path.isfile(dstl) and os.path.isfile(srcl):
                    shutil.copy2(srcl, dstl)
                if os.path.isfile(dstl):
                    crisp_file = nm
                    break
            crisp_c = bool(crisp_file)
        except Exception:
            crisp_c = False
    up_x = max(1.1, min(4.0, float(g.up_scale.value()))) if hasattr(g, "up_scale") else 2.0
    url, folder = M.comfy_target()
    wf_text = json.dumps(w["wf"])
    steps_, loras_ = g.local_extras()
    __import__("tela_engine").use_card(loras_, steps_)

    if trial and detail in (4,5):
        if getattr(g, "_up_prev", None) is not None:
            g.action.setCurrentIndex(g._up_prev)
            g._up_prev = None
        g.status.setText("Choose Topaz Proteus 4 for a two-second test. Custom commands and handoff are full-clip only.")
        return False

    def topaz_work(prog):
        import topaz_up
        if detail == 6:
            if not topaz_up.find_exe(M.SETTINGS):
                raise ComfyError("Install Topaz Video and its Proteus 4 model first.")
            with tempfile.TemporaryDirectory() as folder:
                dst = os.path.join(folder, "proteus.mp4")
                err = topaz_up.run(src, dst, topaz_up.proteus_command(trial), M.SETTINGS, prog, lambda: c._stopped)
                if err:
                    raise ComfyError(err)
                with open(dst, "rb") as result:
                    gp = save_clip(c, result.read(), None)
                return dict(path=gp, orig=picked, lo=src, base=gp, trial=trial, note="Topaz Proteus 4 · 2×")
        if detail == 5:                         # Send to Topaz Video: the clip goes to a folder and Topaz opens on it
            msg = topaz_up.send(src, M.SETTINGS)
            return dict(path=None, send=msg, orig=picked, lo=src, base=None, trial=False, note="")
        tmp = tempfile.mkdtemp()
        dst = os.path.join(tmp, "topaz_up.mp4")
        err = topaz_up.run(src, dst, M.SETTINGS.get("topaz_cmd", ""), M.SETTINGS, prog, lambda: c._stopped)
        if err:
            if err == "Stopped.":
                raise ComfyError("Stopped.")
            try:                                                    # fallback: the clip is put where Topaz can open it
                if sys.platform == "win32":
                    subprocess.Popen(["explorer", "/select,", os.path.normpath(src)])
            except Exception:
                pass
            raise ComfyError(err)
        gp = save_clip(c, open(dst, "rb").read(), None)
        out = node_vedit._finish(c, g, gp, prog)
        return dict(path=out, orig=picked, lo=src, base=gp, trial=False, note="Made with Topaz Video.")

    def work(prog):
        nonlocal sig, frac, samp_name                                   # the Crisp branch below changes them; without this the other paths found them empty ("cannot access free variable 'sig'")
        prog("Model detected: %s. The refine uses its own noise schedule (%s)." % (model_note, ("faithful", "balanced", "maximum")[lvl]))
        prog(("Preparing the clip... using %d reference picture%s for faces and detail (%s)" % (len(pics), "" if len(pics) == 1 else "s", ", ".join("@" + x.title.replace(" ", "_") for x in pics[:4]))) if pics
             else "Preparing the clip... no pictures are connected to this card, so nothing is drawn back from references")
        secs, W, H = node_vedit._clip_info(src)
        st = VW.video_settings(w["wf"])
        n = max(5, min(15 * 24, ((int(secs * 24) - 5) // 17) * 17 + 5))              # a frame count the model takes (17k + 5)
        if trial:
            n = min(n, 49)                                                           # a test piece: the first two seconds
        lo_w, lo_h = _r32(W), _r32(H)
        hi_w, hi_h = _r32(lo_w * up_x), _r32(lo_h * up_x)                               # the size you chose (1.1x to 4x), on the model's 32 pixel grid
        prog("Upscaling %dx%d to %dx%d (%.2fx)..." % (lo_w, lo_h, hi_w, hi_h, up_x))
        tmp = tempfile.mkdtemp()
        sv = os.path.join(tmp, "src.mp4")
        vf = "scale=%d:%d,fps=24,trim=start_frame=0:end_frame=%d,setpts=PTS-STARTPTS,format=yuv420p" % (lo_w, lo_h, n)
        try:
            run_ffmpeg(["-i", src, "-vf", vf, "-af", "atrim=start=0:duration=%.4f,asetpts=PTS-STARTPTS" % (n / 24.0), "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "aac", sv], 900)
        except RuntimeError:
            run_ffmpeg(["-i", src, "-vf", vf, "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-an", sv], 900)
        import tela_engine as TE
        if TE.enabled() and "MiniMaxH3" in wf_text:
            try:                                                      # the optional Tela engine: the clip, enlarged, is re-made from itself with part of the noise (a refine)
                big = os.path.join(tmp, "src_big.mp4")
                run_ffmpeg(["-i", sv, "-vf", "scale=%d:%d:flags=lanczos,format=yuv420p" % (hi_w, hi_h), "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", "-c:a", "aac", big], 1800)
                trefs = []
                for k_, pb in enumerate(pngs[:9]):
                    fp_ = os.path.join(tmp, "up_ref%d.png" % k_)
                    open(fp_, "wb").write(pb)
                    trefs.append(fp_)
                keep = base + "\nKeep everything exactly as in the source clip. Do not add any person, face or object that is not in it."
                den = (0.35, 0.5, 0.65)[lvl]
                prog("Upscaling %dx%d to %dx%d with Tela..." % (lo_w, lo_h, hi_w, hi_h))
                data = None
                used_crisp = False
                if crisp:
                    if TE.refiner_ready(fast):                              # (used_crisp is set below when it ran)                              # the draft is re-noised to sigma 0.909 and redrawn in 3 steps with the refiner LoRA and the turbo LoRA (NVIDIA's recipe)
                        try:
                            prog("Crisp: Open-H3 refiner through Tela (%dx%d)..." % (hi_w, hi_h))
                            data = TE.render(keep, "", hi_w, hi_h, n, random.randint(0, 2 ** 31 - 1), [], "", folder, prog, lambda: c._stopped, big, "", 0.909, "", big, TE.refiner_args(fast), "fl2va")
                            used_crisp = True
                        except Exception as ex2:
                            if c._stopped or str(ex2) == "Stopped.":
                                raise
                            prog("Crisp refiner could not run (%s): normal Tela refine instead." % str(ex2)[:100])
                    else:
                        prog("Crisp needs the refiner LoRA: press Get extra H3 LoRAs on the Models page. Normal Tela refine instead.")
                if data is None:
                    data = TE.render(keep, "", hi_w, hi_h, n, random.randint(0, 2 ** 31 - 1), trefs, "", folder, prog, lambda: c._stopped, big, "", den, "", big)
                gp = save_clip(c, data, None)
                if hasattr(g, "up_far") and g.up_far.isChecked():
                    import face_far
                    if face_far.available():                          # small faces in wide shots: Tela's face fix re-draws each one at high detail
                        gp, nf = face_far.fix(gp, tmp, folder, random.randint(0, 2 ** 30), trefs, prog, lambda: c._stopped)
                        if nf:
                            prog("Fixed %d distant face%s." % (nf, "" if nf == 1 else "s"))
                    else:
                        prog("Distant faces: the face finder is not in this build.")
                if used_crisp:
                    gp = _deband(c, gp, tmp, prog)
                out = node_vedit._finish(c, g, gp, prog)
                return dict(path=out, orig=picked, lo=src, base=gp, trial=trial, note="Made with Tela" + (" and the Open-H3 refiner (crisp)." if used_crisp else "."))
            except Exception as ex:
                if c._stopped or str(ex) == "Stopped.":
                    raise ComfyError("Stopped.")
                prog("Tela could not upscale it (%s): using ComfyUI." % str(ex)[:140])
        msg = M.ensure_comfy(url, folder)
        if msg:
            raise RuntimeError(msg)
        import obvpm_setup as _O
        msg = _O.ready_2d_upscaler(folder, url, prog)                 # MOT Studio's own nodes (the 2D upscaler and the blotch guard) are in the engine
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
        if crisp_c:
            import tela_engine as _T2
            wf_run = VW.customize(wf_run, loras=[(crisp_file, 1.0)])
            sig, frac, samp_name = "0.9091, 0.8571, 0.6667, 0.0000", None, "euler"
            prog("Crisp: NVIDIA Open-H3 refiner in ComfyUI (3 steps from sigma 0.909)%s." % (", small fast file" if "rank_16" in crisp_file else ""))
        elif crisp:
            prog("Crisp needs the refiner LoRA: press Get extra H3 LoRAs on the Models page. Using Detail: maximum instead.")
        if "MiniMaxH3" in wf_text:
            import model_kits
            if model_kits.ensure_preview_decoder(prog):                   # the tiny decoder that draws the live preview, fetched once; the engine restarts to see it
                M.restart_engine_later()
                msg = M.ensure_comfy(url, folder)
                if msg:
                    raise RuntimeError(msg)
        cl = ComfyClient(url)
        sname = cl.upload("rs_up_%d_src.mp4" % int(time.time()), open(sv, "rb").read())
        base_p, ref_pngs = base, list(pngs)
        face_n, face_txt, mat_n, mat_txt = 0, "", 0, ""
        if pngs and want_faces:
            import timeline_faces
            crops, notes = timeline_faces.face_crops(cl, pngs, prog, lambda: c._stopped)
            if crops:
                ref_pngs = pngs[:9 - len(crops)] + [cr for _i, cr in crops]
                first = len(pngs[:9 - len(crops)]) + 1
                face_n, face_txt = len(crops), "\nClose-ups of the faces: " + ", ".join("<Picture %d>" % (first + k) for k in range(len(crops))) + ". Draw every face exactly like these close-ups: eyes, skin, teeth, hair."
                base_p += face_txt
                prog("Found %d face%s in your reference pictures: close-ups are used as extra references." % (len(crops), "" if len(crops) == 1 else "s"))
            elif notes:
                prog(notes[0])
        if pngs and want_mats and len(ref_pngs) < 9:
            import timeline_faces
            mats, mnotes = timeline_faces.material_crops(cl, pngs, prog, lambda: c._stopped, max_total=min(3, 9 - len(ref_pngs)))
            if mats:
                first = len(ref_pngs) + 1
                ref_pngs = ref_pngs + [cr for _i, cr in mats]
                mat_n, mat_txt = len(mats), "\nClose-ups of the materials: " + ", ".join("<Picture %d>" % (first + k) for k in range(len(mats))) + ". Draw the roof, walls and timber with exactly this texture and colour."
                base_p += mat_txt
                prog("Found %d material close-up%s in your reference pictures." % (len(mats), "" if len(mats) == 1 else "s"))
            elif mnotes:
                prog(mnotes[0])
        if ref_pngs:
            wf_run = VW.set_references(wf_run, [cl.upload("rs_up_%d_r%d.png" % (int(time.time()), k), png) for k, png in enumerate(ref_pngs)])
        match = (g.up_match.value() / 100.0) if hasattr(g, "up_match") else 0.7     # Source matching: how closely the result follows the original clip's shapes, colours, brightness
        import timeline_tiles as TT
        cols, rows = TT.pick_grid(1 if fast else (g.up_tiles.currentIndex() if hasattr(g, "up_tiles") else 0), hi_w, hi_h)
        tiles = TT.layout(hi_w, hi_h, cols, rows) if cols * rows > 1 else [dict(x=0, y=0, w=hi_w, h=hi_h, col=0, row=0, ox=0, oy=0)]
        seed = random.randint(0, 2 ** 31 - 1)
        tile_files = []

        def one(tag, up_name, tlw, tlh, thw, thh, tile=False):
            """The full upscale of one piece (or of the whole picture): returns the finished mp4 as bytes."""
            anc_sigma = thw / (100.0 + 300.0 * match) if match > 0 else 0.0            # only detail finer than this comes from the refine
            wf = VW.h3_enhance(wf_run, up_name, tlw, tlh, thw, thh, up2d=upk, sigmas=sig, hold=hold, sampler=samp_name, frac=frac, anchor=anc_sigma, crisp=0.3 * match, smatch=match, dehalo=1.0 if match > 0 else 0.0, person_tex=(g.up_ptex.value() / 100.0) if hasattr(g, "up_ptex") else 0.0, stages=(1 if crisp_c else (g.up_steps.value() if hasattr(g, "up_steps") else 1)))
            if wf is None:
                raise RuntimeError("This MiniMax H3 workflow cannot be used to upscale. Pick a MiniMax H3 reference model.")
            missing = model_kits.ensure_files(wf, prog, lambda: c._stopped)
            if missing:
                raise RuntimeError("These files are missing and I do not know where to get them: %s." % ", ".join(missing[:4]))
            pt = base_p
            n_base = len(pngs[:9 - face_n]) if face_n else len(pngs)
            if tile:
                # A piece (tile) sees only the material close-ups: with the whole photos or the faces a piece that holds no person invents one (a boy on the path, a ghost by the car).
                mats_k = ref_pngs[n_base + face_n:]
                wf = VW.set_references(wf, [cl.upload("rs_up_%d_c%d.png" % (int(time.time()), i), p) for i, p in enumerate(mats_k)])
                for old in (face_txt, mat_txt, "\nKeep every face exactly like the reference pictures: crisp eyes, skin texture, teeth and hair."):
                    if old:
                        pt = pt.replace(old, "")
                if mats_k:
                    pt += "\nClose-ups of the materials: " + ", ".join("<Picture %d>" % (1 + k) for k in range(len(mats_k))) + ". Draw the roof, walls and timber with exactly this texture and colour."
            pt += "\nKeep everything exactly as in the source clip. Do not add any person, face or object that is not in it."
            wfx = json.loads(json.dumps(fill_workflow(wf, dict(prompt=pt + (tag.split('|', 1)[1] if '|' in tag else tag), seed=seed, width=tlw, height=tlh, frames=n, fps=24, image=""))))
            prog("Queued in ComfyUI...")
            g._live, g._live_step = None, (0, 0)
            marks = []                                       # when each part of the job started, so the log can say where the time went

            def _step(v, mx):
                if v != -1:
                    g._live_step = (v, mx)
                else:
                    marks.append((time.time(), str(mx)))
            stop_watch = cl.watch_previews(lambda b: setattr(g, "_live", b), _step)
            pid = cl.queue(wfx)
            label = ("Upscaling piece %s of %d to %dx%d" % (tag.split("|")[0], len(tiles), thw, thh)) if len(tiles) > 1 else "Upscaling %dx%d to %dx%d inside the model" % (tlw, tlh, thw, thh)

            def tick(sec):
                if c._stopped:
                    cl.interrupt()
                    raise ComfyError("Stopped.")
                mm, ss = divmod(int(sec), 60)
                prog("%s...  %d:%02d%s" % (label, mm, ss, ("   " + cl.step_text()) if cl.step_text() else ""))
            try:
                info = cl.wait(pid, tick, timeout=3600, want="video")[0]
            finally:
                stop_watch()
                g._live = None
                try:
                    marks.append((time.time(), None))
                    per = {}
                    for (t0, nd), (t1, _n) in zip(marks, marks[1:]):
                        cls = str((wfx.get(nd) or {}).get("class_type", "other"))
                        per[cls] = per.get(cls, 0.0) + (t1 - t0)
                    top = sorted(per.items(), key=lambda kv: -kv[1])[:6]
                    if top:
                        prog("Time per stage: " + ", ".join("%s %ds" % (k, round(v)) for k, v in top))
                except Exception:
                    pass
            data = cl.fetch_image(info)
            if not info["filename"].lower().endswith((".mp4", ".mov", ".webm")):
                raise RuntimeError("The engine did not return a video.")
            return data
        if len(tiles) == 1:
            data = one("", sname, lo_w, lo_h, hi_w, hi_h)
            gp = save_clip(c, data, None)
        else:
            prog("Upscaling in %d pieces (%d x %d) with soft seams, so every part gets the model's full detail." % (len(tiles), cols, rows))
            tpaths, mpaths = [], []
            for k, t in enumerate(tiles):
                tlw, tlh = _r32(t["w"] * lo_w / float(hi_w)), _r32(t["h"] * lo_h / float(hi_h))
                tsv = os.path.join(tmp, "tile%d_src.mp4" % k)
                run_ffmpeg(["-i", sv, "-vf", TT.crop_args(t, hi_w, hi_h, lo_w, lo_h, tlw, tlh), "-an", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", tsv], 900)
                tname = cl.upload("rs_up_%d_t%d.mp4" % (int(time.time()), k), open(tsv, "rb").read())
                data = one("%d|\nThis is one part of the whole scene: keep it exactly as in the source. Do not add any person, face or object that is not in the source." % (k + 1), tname, tlw, tlh, t["w"], t["h"], tile=True)
                tp = os.path.join(tmp, "tile%d_out.mp4" % k)
                open(tp, "wb").write(data)
                tpaths.append(tp)
                mpaths.append(TT.mask_png(os.path.join(tmp, "tile%d_mask.png" % k), t["w"], t["h"], t["ox"], t["oy"]))
            prog("Joining the pieces...")
            joined = os.path.join(tmp, "tiles_joined.mp4")
            run_ffmpeg(TT.blend_args(tiles, tpaths, mpaths, hi_w, hi_h, sv, joined), 1800)
            gp = save_clip(c, open(joined, "rb").read(), None)
        if crisp_c:
            gp = _deband(c, gp, tmp, prog)
        out = node_vedit._finish(c, g, gp, prog)                      # the Finish settings: enlarge, calm flicker, match the source
        return dict(path=out, orig=picked, lo=src, base=gp, trial=trial, note="Made with ComfyUI" + (" and the NVIDIA Open-H3 refiner (crisp, 3 steps)." if crisp_c else "."))

    def done(r):
        prev = getattr(g, "_up_prev", None)
        if prev is not None:
            g.action.setCurrentIndex(prev)
            g._up_prev = None
        if r.get("send"):
            g.status.setText(r["send"])
            return
        if r.get("trial"):                                            # a test piece: shown at the top, nothing in the row is changed
            node_media.video_show(g, r["path"])
            g.status.setText("Test of the first 2 seconds is at the top. Happy with it? Press Upscale clip for the whole clip. Your clip is unchanged.")
            return
        old = next((x for x in g.items if x["path"] == r["orig"]), None)
        it = dict(path=r["path"], gen=True, upscaled=True, orig=r["orig"], lo=r["lo"])
        if old is not None:
            for k in ("loop", "ctx", "xfade", "fade_in", "fade_out"):
                if k in old:
                    it[k] = old[k]
            g.items[g.items.index(old)] = it
        else:
            g.items.append(it)
        g.refresh()
        g.add_result(r["path"])
    return local_call(c, g, topaz_work if topaz else work, done, lambda r: "Test of the first 2 seconds is at the top. Happy with it? Press Upscale clip for the whole clip. Your clip is unchanged." if r.get("trial") else ("Done. The clip is upscaled inside the model, with its own sound. The original file is still on disk." + ((" " + r["note"]) if r.get("note") else "")))
