"""Finishing step for clips: RTX Video Super Resolution through Visual Enhancer's command line (VE_CLI.exe, the user's own download, never bundled), then a clean resize to the exact size asked for. Falls back to ffmpeg Lanczos when the tool is missing or fails."""
import glob
import os
import re
import subprocess
import sys
import time

ENGINES = ["Smooth (Lanczos, built in)", "Sharpen (built in)", "RTX Super Resolution (Visual Enhancer, this computer)", "Topaz Video (command, runs by itself)", "Send to Topaz Video (opens the app, e.g. Starlight)", "MOT Enhancer (our own: AI upscale, frame generation, sharpen, grain)"]
TARGETS = [("1080p", 1080), ("1440p", 1440), ("2160p (4K)", 2160), ("720p", 720)]


def _flags():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


REPO = "Merserk/dlss5-visual-enhancer"


def ve_dir():
    import local_ai
    return os.path.join(local_ai.ai_dir(), "visual_enhancer")


def pick_ve_asset(assets):
    """The release file to take: the plain Windows ZIP ('Visual.Enhancer.v27.6.zip'), not the installer, the 7-Zip variant or sources. assets: {name: url}. Returns the name or ''."""
    plain = [n for n in assets if re.match(r"^Visual\.Enhancer\.v[\d.]+\.zip$", n, re.I)]
    if plain:
        return plain[0]
    other = [n for n in assets if n.lower().endswith(".zip") and "ultra" not in n.lower() and "source" not in n.lower()]
    return other[0] if other else ""


def install_ve(progress=None, cancel=None):
    """Fetches Visual Enhancer from its author's own Releases page into this program's folder (once) and remembers VE_CLI.exe. About 0.8 GB. Not bundled with the program:
    its license asks for the author's written permission to redistribute it, so every computer fetches its own copy."""
    import zipfile
    import local_ai
    if os.name != "nt":
        raise RuntimeError("Visual Enhancer and DLSS run on Windows with an NVIDIA RTX card.")
    rels = local_ai._github_json("https://api.github.com/repos/%s/releases?per_page=8" % REPO)
    name, url = "", ""
    for rel in rels:
        if rel.get("draft") or rel.get("prerelease"):
            continue
        assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}
        name = pick_ve_asset(assets)
        if name:
            url = assets[name]
            break
    if not name:
        raise RuntimeError("No Windows download was found on the Releases page of github.com/%s." % REPO)
    dest = ve_dir()
    os.makedirs(dest, exist_ok=True)
    z = os.path.join(dest, name)
    local_ai.download(url, z, (lambda f, t: progress(f * 0.85, t)) if progress else None, cancel, "Visual Enhancer")
    if progress:
        progress(0.9, "Unpacking Visual Enhancer...")
    with zipfile.ZipFile(z) as zf:
        zf.extractall(dest)
    os.remove(z)
    hit = glob.glob(os.path.join(dest, "**", "VE_CLI.exe"), recursive=True)
    if not hit:
        raise RuntimeError("The download did not contain VE_CLI.exe.")
    remember_cli(hit[0])
    return hit[0]


def ve_cli_path():
    """VE_CLI.exe: the saved path, else a short look in the usual places."""
    import mot_studio_render as M
    p = M.SETTINGS.get("ve_cli", "")
    if p and os.path.isfile(p):
        return p
    own = glob.glob(os.path.join(ve_dir(), "**", "VE_CLI.exe"), recursive=True)           # the copy this program fetched itself
    if own:
        M.SETTINGS["ve_cli"] = own[0]
        M.save_settings()
        return own[0]
    home = os.path.expanduser("~")
    for base in (home + "/Desktop", home + "/Downloads", home + "/Documents", home + "/MOT_Studio_Render", "C:/Program Files", "C:/Visual Enhancer", "D:/Visual Enhancer"):
        for pat in ("VE_CLI.exe", "*/VE_CLI.exe", "*/*/VE_CLI.exe"):
            hit = glob.glob(os.path.join(base, pat))
            if hit:
                M.SETTINGS["ve_cli"] = hit[0]
                M.save_settings()
                return hit[0]
    return ""


def remember_cli(path):
    import mot_studio_render as M
    M.SETTINGS["ve_cli"] = path
    M.save_settings()


def _vf(height, sharpen):
    return "scale=-2:%d:flags=lanczos" % height + (",unsharp=5:5:0.9:5:5:0.0" if sharpen else "")


def _encode(run_ffmpeg, src, out, height, sharpen):
    args = ["-i", src, "-vf", _vf(height, sharpen), "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p"]
    try:
        run_ffmpeg(args + ["-c:a", "copy", out])
    except RuntimeError:
        run_ffmpeg(args + ["-an", out])


def _ve_pass(cli, src, tmp, prog, stopped, scale=2):
    """One RTX Super Resolution pass. Returns the new file or ''. Output lands in its own folder so the newest video there is ours."""
    od = os.path.join(tmp, "ve_out_%d" % int(time.time()))
    os.makedirs(od, exist_ok=True)
    cmd = [cli, "upscale", src, "--scale", str(scale), "--json", "--quiet", "-o", od]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=_flags(), cwd=os.path.dirname(cli))
    t0 = time.time()
    while p.poll() is None:
        if stopped():
            p.kill()
            raise RuntimeError("Stopped.")
        s = int(time.time() - t0)
        prog("RTX Super Resolution (Visual Enhancer)...  %d:%02d" % (s // 60, s % 60))
        time.sleep(1)
    vids = [f for f in glob.glob(os.path.join(od, "**", "*"), recursive=True) if f.lower().endswith((".mp4", ".mov", ".mkv", ".webm"))]
    if p.returncode != 0 or not vids:
        return ""
    return max(vids, key=os.path.getmtime)


def enhance(src, out, height, engine, prog, stopped=lambda: False, run_ffmpeg=None):
    """src -> out at `height` p. engine: 0 smooth, 1 sharpen, 2 RTX through Visual Enhancer. Returns a short note about what ran (empty when all went as chosen)."""
    if run_ffmpeg is None:
        from node_media import run_ffmpeg
    note = ""
    work = src
    if engine == 2:
        cli = ve_cli_path()
        if not cli:
            note = "Visual Enhancer (VE_CLI.exe) was not found, so the built-in upscaler was used. Choose it with 'Find Visual Enhancer...'."
        else:
            try:
                big = _ve_pass(cli, src, os.path.dirname(out), prog, stopped)
            except RuntimeError:
                raise
            except Exception as ex:
                big, note = "", "Visual Enhancer failed (%s), so the built-in upscaler was used." % str(ex)[:60]
            if big:
                work = big
            elif not note:
                note = "Visual Enhancer gave no video (update your NVIDIA driver, or check it runs on its own), so the built-in upscaler was used."
    prog("Finishing at %dp..." % height)
    _encode(run_ffmpeg, work, out, height, engine == 1)
    return note


def enhance_pro(src, out, engine, opts, prog, stopped=lambda: False, run_ffmpeg=None):
    """The Visual Enhancer tool set (see ve_tools): neural rendering, upscale, frame generation through VE_CLI.exe, then size, sharpening and grain through ffmpeg.
    engine: 0 smooth, 1 sharpen, 2 Visual Enhancer upscaler. Neural rendering and frame generation need Visual Enhancer with any engine. Returns a short note (empty when all went as chosen)."""
    import ve_tools as VT
    import node_vedit
    if run_ffmpeg is None:
        from node_media import run_ffmpeg
    o = VT.merged(opts)
    if engine == 1 and o["sharp"] == "off":
        o["sharp"], o["sharp_amount"] = "unsharp", 50                     # the old "Sharpen (built in)" choice
    note = []
    cur = src
    tmp = os.path.dirname(out)
    _s, w0, h0 = node_vedit._clip_info(src)
    cli = ve_cli_path() if (engine == 2 or VT.needs_cli(o)) else ""
    if (engine == 2 or VT.needs_cli(o)) and not cli:
        note.append("Visual Enhancer (VE_CLI.exe) was not found, so its steps were skipped. Choose it with 'Find Visual Enhancer...'.")
    elif cli:
        com = VT.common_args(o)
        if o["nr_on"]:
            cur = VT.run_ve(cli, "render", cur, VT.nr_args(o) + com, tmp, "Neural rendering", prog, stopped)
        if engine == 2:
            try:
                cur = VT.run_ve(cli, "upscale", cur, VT.upscale_args(o, w0, h0, o["target"]) + com, tmp, "Upscaling", prog, stopped)
            except RuntimeError as ex:
                if str(ex) == "Stopped.":
                    raise
                big = _ve_pass(cli, cur, tmp, prog, stopped)                         # the plain 2x pass that always worked
                if big:
                    cur = big
                    note.append("Visual Enhancer refused your upscaler settings (%s): a plain 2x pass was used." % str(ex)[:90])
                else:
                    note.append("Visual Enhancer could not upscale (%s): the built-in upscaler was used." % str(ex)[:90])
        if o["fi_on"]:
            cur = VT.run_ve(cli, "interpolate", cur, VT.fi_args(o) + com, tmp, "Frame generation", prog, stopped)
    _s, w1, h1 = node_vedit._clip_info(cur)
    fps = VT.fps_of(cur)
    prog("Finishing: size%s%s..." % (", sharpening" if o["sharp"] != "off" else "", ", grain" if o["grain_on"] else ""))
    VT.finish(cur, out, o, w1, h1, fps, run_ffmpeg)
    return " ".join(note)


def _frames(p_):
    """(width, height, frame count) of a clip."""
    import re
    import node_media
    w_, h_ = node_media.video_size(p_)
    r = subprocess.run([node_media.ffmpeg_exe(), "-hide_banner", "-i", p_, "-map", "0:v:0", "-f", "null", "-"], capture_output=True, text=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0)
    m = re.findall(r"frame=\s*(\d+)", r.stderr or "")
    return (w_, h_, int(m[-1]) if m else 0)


def own_interpolate(src, out, kind, mult, prog, stopped, run_ffmpeg, piece=48):
    """Frame generation with ComfyUI's own RIFE / FILM nodes: the clip goes through in pieces of `piece` frames that share one frame, so there is no seam and memory stays low."""
    import tempfile
    import mot_studio_render as M
    import model_kits
    import video_workflows as VW
    from comfy_client import ComfyClient, ComfyError
    url, folder = M.comfy_target()
    msg = M.ensure_comfy(url, folder)
    if msg:
        raise RuntimeError(msg)
    fps = 24.0
    try:
        import ve_tools as VT
        fps = VT.fps_of(src)
    except Exception:
        pass
    _w, _h, n = _frames(src)
    cl = ComfyClient(url)
    tmp = tempfile.mkdtemp()
    stamp = int(time.time())
    step = max(2, piece - 1)
    starts = list(range(0, max(1, n - 1), step))
    parts = []
    first = True
    for i, a0 in enumerate(starts):
        if stopped():
            raise ComfyError("Stopped.")
        a1 = min(n, a0 + piece)
        a = os.path.join(tmp, "ia_%d.mp4" % i)
        run_ffmpeg(["-i", src, "-vf", "trim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS" % (a0, a1), "-r", str(fps), "-an", "-c:v", "libx264", "-crf", "8", "-pix_fmt", "yuv420p", a], 600)
        name = cl.upload("rs_if_%d_%d.mp4" % (stamp, i), open(a, "rb").read())
        wf = VW.interp_wf(name, kind, mult, fps)
        if first:
            missing = model_kits.ensure_files(wf, prog, stopped)
            if missing:
                raise RuntimeError("These files are missing and I do not know where to get them: %s." % ", ".join(missing[:4]))
            first = False
        pid = cl.queue(wf)

        def tick(sec, i=i):
            if stopped():
                cl.interrupt()
                raise ComfyError("Stopped.")
            prog("Making in-between frames (%s), part %d of %d...  %d s" % (kind.upper(), i + 1, len(starts), int(sec)))
        info = cl.wait(pid, tick, timeout=3600, want="video")[0]
        raw = os.path.join(tmp, "io_%d%s" % (i, os.path.splitext(info["filename"])[1] or ".mp4"))
        open(raw, "wb").write(cl.fetch_image(info))
        if i > 0:                                                  # the first frame of this piece is the last frame of the one before
            cut = os.path.join(tmp, "ic_%d.mp4" % i)
            run_ffmpeg(["-i", raw, "-vf", "trim=start_frame=1,setpts=PTS-STARTPTS", "-r", str(fps * mult), "-an", "-c:v", "libx264", "-crf", "8", "-pix_fmt", "yuv420p", cut], 600)
            raw = cut
        parts.append(raw)
    lst = os.path.join(tmp, "iparts.txt")
    with open(lst, "w") as f:
        for p_ in parts:
            f.write("file '%s'\n" % p_.replace("\\", "/"))
    joined = os.path.join(tmp, "ijoined.mp4")
    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", lst, "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", "-an", joined], 3600)
    try:
        run_ffmpeg(["-i", joined, "-i", src, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-shortest", out], 1800)
    except RuntimeError:
        run_ffmpeg(["-i", joined, "-c", "copy", out], 600)
    return out


def enhance_own(src, out, opts, prog, stopped=lambda: False, run_ffmpeg=None):
    """MOT's own enhancer, no third-party program: frame generation (RIFE / FILM), AI upscale (ESRGAN model, blended with a plain enlarge by the AI-strength slider), sharpening and film grain.
    Everything runs through this program's own engine and ffmpeg."""
    import tempfile
    import ve_tools as VT
    if run_ffmpeg is None:
        from node_media import run_ffmpeg
    o = VT.merged(opts)
    tmp = tempfile.mkdtemp()
    cur = src
    notes = []
    cli = ve_cli_path() if (o["nr_on"] or o.get("own_rtx")) else ""
    if (o["nr_on"] or o.get("own_rtx")) and not cli:
        notes.append("Visual Enhancer (VE_CLI.exe) was not found, so neural rendering / RTX upscale were skipped.")
    w0, h0, _n = _frames(cur)
    if cli:
        com = VT.common_args(o)
        if o["nr_on"]:
            cur = VT.run_ve(cli, "render", cur, VT.nr_args(o) + com, tmp, "Neural rendering", prog, stopped)
    if o["fi_on"]:
        mid = os.path.join(tmp, "own_fi.mp4")
        mult = max(2, int(o["fi_mult"])) if o["fi_mode"] == "multiplier" else max(2, int(round(float(o["fi_fps"]) / max(1.0, VT.fps_of(cur)))))
        cur = own_interpolate(cur, mid, o["own_fi"], min(8, mult), prog, stopped, run_ffmpeg)
    w0, h0, _n = _frames(cur)
    tgt = int(o["target"]) or h0
    ai = max(0.0, min(100.0, float(o["own_ai"]))) / 100.0
    big = cur
    if cli and o.get("own_rtx") and tgt > h0:
        try:
            big = VT.run_ve(cli, "upscale", cur, VT.upscale_args(o, w0, h0, tgt) + VT.common_args(o), tmp, "Upscaling", prog, stopped)
            ai = 1.0
        except RuntimeError as ex:
            if str(ex) == "Stopped.":
                raise
            notes.append("Visual Enhancer could not upscale (%s): the AI model was used." % str(ex)[:90])
    if big is cur and ai > 0 and tgt > h0:
        mid = os.path.join(tmp, "own_up.mp4")
        try:
            model_upscale(cur, mid, tgt, prog, stopped, run_ffmpeg, _frames, fps=VT.fps_of(cur))
            big = mid
        except Exception as ex:
            if "Stopped" in str(ex):
                raise
            notes.append("The AI upscale did not run (%s): a plain enlarge was used." % str(ex)[:100])
            ai = 0.0
    if big is not cur and ai < 1.0:                                # AI strength: part AI picture, part plain enlarge
        bw, bh, _n = _frames(big)
        mixed = os.path.join(tmp, "own_mix.mp4")
        run_ffmpeg(["-i", big, "-i", cur, "-filter_complex", "[1:v]scale=%d:%d:flags=lanczos[b];[0:v][b]blend=all_mode=normal:all_opacity=%.3f,format=yuv420p[o]" % (bw, bh, ai),
                    "-map", "[o]", "-map", "1:a?", "-c:v", "libx264", "-crf", "10", "-c:a", "copy", mixed], 3600)
        big = mixed
    w1, h1, _n = _frames(big)
    prog("Finishing: size%s%s..." % (", sharpening" if o["sharp"] != "off" else "", ", grain" if o["grain_on"] else ""))
    VT.finish(big, out, o, w1, h1, VT.fps_of(big), run_ffmpeg)
    return " ".join(notes)


def height_of(text):
    m = re.match(r"\d+", text)
    return int(m.group()) if m else 1080


def model_upscale(src, out, height, prog, stopped, run_ffmpeg, probe, fps=24, piece=16):
    """Enlarge src to `height` p with the ESRGAN-type model in the engine, in pieces of `piece` frames (keeps memory low), then join them and put the sound back.
    probe(path) -> (w, h, n) of the source. Needs the engine (the caller has started it)."""
    import random, tempfile
    import mot_studio_render as M
    import model_kits
    import video_workflows as VW
    from comfy_client import ComfyClient, ComfyError
    url, folder = M.comfy_target()
    msg = M.ensure_comfy(url, folder)
    if msg:
        raise RuntimeError(msg)
    w, h, n = probe(src)
    th = int(height) // 2 * 2
    tw = int(round(w * th / float(h))) // 2 * 2
    cl = ComfyClient(url)
    tmp = tempfile.mkdtemp()
    stamp = int(time.time())
    parts = []
    count = max(1, -(-n // piece))
    first = True
    for i in range(count):
        if stopped():
            raise ComfyError("Stopped.")
        a = os.path.join(tmp, "in_%d.mp4" % i)
        run_ffmpeg(["-i", src, "-vf", "trim=start_frame=%d:end_frame=%d,setpts=PTS-STARTPTS" % (i * piece, min(n, (i + 1) * piece)), "-r", str(fps), "-an", "-c:v", "libx264", "-crf", "8", "-pix_fmt", "yuv420p", a], 600)
        name = cl.upload("rs_up_%d_%d.mp4" % (stamp, i), open(a, "rb").read())
        wf = VW.model_upscale_wf(name, tw, th, fps)
        if first:
            missing = model_kits.ensure_files(wf, prog, stopped)
            if missing:
                raise RuntimeError("These files are missing and I do not know where to get them: %s." % ", ".join(missing[:4]))
            first = False
        pid = cl.queue(wf)

        def tick(sec, i=i):
            if stopped():
                cl.interrupt()
                raise ComfyError("Stopped.")
            prog("Enlarging with the picture model, part %d of %d...  %d s" % (i + 1, count, int(sec)))
        info = cl.wait(pid, tick, timeout=3600, want="video")[0]
        raw = os.path.join(tmp, "up_%d%s" % (i, os.path.splitext(info["filename"])[1] or ".mp4"))
        open(raw, "wb").write(cl.fetch_image(info))
        parts.append(raw)
    lst = os.path.join(tmp, "parts.txt")
    with open(lst, "w") as f:
        for p_ in parts:
            f.write("file '%s'\n" % p_.replace("\\", "/"))
    joined = os.path.join(tmp, "joined.mp4")
    run_ffmpeg(["-f", "concat", "-safe", "0", "-i", lst, "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-an", joined], 3600)
    try:
        run_ffmpeg(["-i", joined, "-i", src, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-shortest", out], 1800)
    except RuntimeError:
        run_ffmpeg(["-i", joined, "-c", "copy", out], 600)
    return out


# ---------------------------------------------------------------- Neural enhancer (pictures and clips), Visual Enhancer command line
PIC_EXT = (".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff", ".bmp", ".avif", ".jxl")
VID_EXT = (".mp4", ".mov", ".mkv", ".webm")
# mode codes: 0 neural rendering, 1 ray reconstruction, 2 upscale (pictures: VisionNext, clips: RTX Super Resolution), 3 upscale with SharpNext (pictures), 4 smooth motion (clips)
PIC_MODES = [("Neural rendering (DLSS 5)", 0), ("Custom pipeline (my sections and sliders)", 5), ("DLSS Super Resolution", 6), ("RTX Super Resolution", 7),
             ("Ray reconstruction (cleaner light)", 1), ("Upscale, clean (VisionNext)", 2), ("Upscale, sharp detail (SharpNext)", 3)]
VID_MODES = [("Neural rendering (DLSS 5)", 0), ("Custom pipeline (my sections and sliders)", 5), ("DLSS Super Resolution", 6), ("RTX Super Resolution", 7),
             ("Ray reconstruction (cleaner light)", 1), ("Upscale (RTX Super Resolution, simple)", 2), ("Smooth motion (more frames per second)", 4)]
SCALES = ["2x", "4x", "1x", "6x", "8x"]
FPS = ["60 fps", "48 fps", "30 fps"]

# ---- the sliders and sections of the Controls window (names and defaults follow Visual Enhancer's own settings)
NR_STYLES = [("Default", 0), ("Natural", 1), ("Cinematic", 2)]
SCALE_FILTERS = ["Lanczos4", "Spline36", "Lanczos", "Area", "Bicubic", "Bilinear", "Nearest"]
DLSS_MODES = [("DLAA", "dlaa", "DLAA"), ("Quality", "quality", "Quality"), ("Balanced", "balanced", "Balanced"), ("Performance", "performance", "Performance"), ("Ultra Performance", "ultra-performance", "Ultra Performance")]
DLSS_PRESETS = ["Default", "J", "K", "L", "M"]
SECTIONS = ("scaling", "nr", "dlss_sr", "rtx_sr", "coloring", "sharpen", "grain")
DEFAULT_OPTS = dict(
    on=dict(scaling=False, nr=True, dlss_sr=False, rtx_sr=False, coloring=False, sharpen=False, grain=False),
    nr_style=1, nr_strength=1.0, nr_passes=1, local_tone=1.0, local_structure=1.0, skin_structure=1.0, auto_mask=False,
    nr_color=1.0, tone_keep=0.6, face_protect=0.0, grain_keep=0.0, mask_feather=0,
    scale_filter="Lanczos4", scale_factor=2.0,
    dlss_mode="quality", dlss_preset="Default",
    rtx_quality=4, rtx_scale=2.0,
    exposure=0.0, contrast=0, highlights=0, shadows=0, whites=0, blacks=0, midtones=0, temperature=0, tint=0, hue=0, vibrance=0, saturation=0,
    sharpen_method="AMD CAS", sharpen_amount=50,
    grain_amount=20, grain_size=1.0, grain_response=70)
OPT_RANGES = dict(nr_strength=(0.0, 2.0), nr_passes=(1, 4), local_tone=(0.0, 2.0), local_structure=(0.0, 2.0), skin_structure=(-1.0, 2.0), nr_color=(0.0, 1.0), tone_keep=(0.0, 1.0),
                  face_protect=(0.0, 1.0), grain_keep=(0.0, 1.0), mask_feather=(0, 64), scale_factor=(0.25, 16.0), rtx_quality=(1, 4), rtx_scale=(1.0, 4.0),
                  exposure=(-3.0, 3.0), sharpen_amount=(0, 100), grain_amount=(0, 100), grain_size=(0.5, 4.0), grain_response=(0, 100))
for _k in ("contrast", "highlights", "shadows", "whites", "blacks", "midtones", "temperature", "tint", "hue", "vibrance", "saturation"):
    OPT_RANGES[_k] = (-100, 100)


def merged_opts(d=None):
    """Saved options laid over the defaults, each value held inside its range (an old or damaged save never breaks the card)."""
    o = {k: (dict(v) if isinstance(v, dict) else v) for k, v in DEFAULT_OPTS.items()}
    for k, v in (d or {}).items():
        if k == "on" and isinstance(v, dict):
            o["on"].update({a: bool(b) for a, b in v.items() if a in SECTIONS})
        elif k in o and k != "on" and type(v) in (int, float, str, bool):
            o[k] = v
    for k, (lo, hi) in OPT_RANGES.items():
        try:
            o[k] = min(hi, max(lo, type(DEFAULT_OPTS[k])(o[k])))
        except (TypeError, ValueError):
            o[k] = DEFAULT_OPTS[k]
    return o


def nr_extras_changed(o):
    """True when a slider that only the preset file can carry has moved off its default."""
    return any(o[k] != DEFAULT_OPTS[k] for k in ("nr_passes", "local_tone", "local_structure", "skin_structure", "auto_mask", "nr_color", "tone_keep", "face_protect", "grain_keep", "mask_feather"))


PRESET_FORMAT = "dlss5-visual-enhancer-settings-preset"
_DOUBLES = ("nr_intensity", "local_tone_strength", "local_structure_strength", "skin_structure_strength", "upscaling_factor", "upscale_image_scale_factor", "upscale_scale_factor", "lut_exposure", "grain_size")


def build_preset(o, kind="image", mode=5, version=1):
    """The JSON preset file for what the Controls window holds, in Visual Enhancer's own preset format
    (a 'format' tag, a 'schema_version', a 'name' and a 'settings' object using its own setting names, each with the right type).
    Used by Custom pipeline and by any mode whose fine sliders left their defaults."""
    on = o["on"]
    stages = []
    if mode == 5:
        for key, name in (("nr", "neural_model"), ("scaling", "scale_method"), ("dlss_sr", "dlss_super_resolution"), ("rtx_sr", "super_resolution"),
                          ("coloring", "coloring"), ("sharpen", "cas_sharpening"), ("grain", "grain")):
            if on.get(key):
                stages.append(name)
    elif mode == 0:
        stages = ["neural_model"]
    elif mode == 6:
        stages = ["dlss_super_resolution"]
    elif mode == 7:
        stages = ["super_resolution"]
    dm = {b: c for a, b, c in DLSS_MODES}[o["dlss_mode"]]
    st = {"image_enabled_stages" if kind == "image" else "video_enabled_stages": stages,
          "nr_style": "Style %d" % o["nr_style"], "nr_intensity": o["nr_strength"], "nr_passes": int(o["nr_passes"]),
          "local_tone_strength": o["local_tone"], "local_structure_strength": o["local_structure"], "skin_structure_strength": o["skin_structure"],
          "automatic_mask": bool(o["auto_mask"]),
          "upscaling_factor": o["scale_factor"], "image_scaling_filter": o["scale_filter"], "video_scaling_filter": o["scale_filter"],
          "nr_dlss_mode": dm, "nr_dlss_preset": o["dlss_preset"], "upscale_image_dlss_mode": dm, "upscale_dlss_mode": dm,
          "upscale_image_dlss_preset": o["dlss_preset"], "upscale_dlss_preset": o["dlss_preset"],
          "upscale_image_vsr_quality": int(o["rtx_quality"]), "upscale_vsr_quality": int(o["rtx_quality"]),
          "upscale_image_scale_factor": o["rtx_scale"], "upscale_scale_factor": o["rtx_scale"],
          "lut_exposure": o["exposure"], "lut_contrast": int(o["contrast"]), "lut_highlights": int(o["highlights"]), "lut_shadows": int(o["shadows"]), "lut_whites": int(o["whites"]),
          "lut_blacks": int(o["blacks"]), "lut_midtones": int(o["midtones"]), "lut_temperature": int(o["temperature"]), "lut_tint": int(o["tint"]), "lut_hue": int(o["hue"]),
          "lut_vibrance": int(o["vibrance"]), "lut_saturation": int(o["saturation"]),
          "sharpening_method": o["sharpen_method"], "cas_sharpness": int(o["sharpen_amount"]),
          "grain_amount": int(o["grain_amount"]), "grain_size": o["grain_size"], "grain_response": int(o["grain_response"])}
    for k in _DOUBLES:
        st[k] = float(st[k])
    extra = {k: v for k, v in (("color_strength", o["nr_color"]), ("tone_preservation", o["tone_keep"]), ("face_protection", o["face_protect"]),
                               ("grain_preservation", o["grain_keep"]), ("feather", o["mask_feather"])) if v != DEFAULT_OPTS[{"color_strength": "nr_color", "tone_preservation": "tone_keep", "face_protection": "face_protect",
                                                                                                                              "grain_preservation": "grain_keep", "feather": "mask_feather"}[k]]}
    if extra:
        st["nr_mask"] = {k: (float(v) if isinstance(v, float) else v) for k, v in extra.items()}      # the mask group: only sent when you moved one of these
    return {"format": PRESET_FORMAT, "schema_version": version, "name": "MOT Studio Render", "settings": st}


def ve_command(kind, mode, src, od, scale="2x", fps="60 fps", opts=None, preset=None):
    """The VE_CLI.exe command line for one job. kind: 'image' or 'video'. mode: a code from PIC_MODES / VID_MODES.
    opts: the Controls window's values (style, strength, DLSS mode ...); preset: path of a JSON preset file for the sliders the command line has no flag for."""
    o = merged_opts(opts)
    pre = ["--preset", preset] if preset else []
    if mode == 5:                                                    # the preset carries style and strength; the flags would be refused when Neural Rendering is switched off in it
        return ["render", src] + pre + ["-o", od]
    if mode == 0:
        return ["render", src] + pre + ["--style", str(o["nr_style"]), "--strength", "%.2f" % o["nr_strength"], "-o", od]
    if mode == 1:
        return ["reconstruct", src, "-o", od]
    n = re.match(r"\d+", scale).group()
    if mode == 4:
        return ["interpolate", src, "--fps", re.match(r"\d+", fps).group(), "-o", od]
    if mode == 6:                                                    # DLSS Super Resolution: its mode decides the size, so no --scale
        return ["upscale", src, "--engine", "dlss", "--mode", o["dlss_mode"]] + pre + ["-o", od]
    if mode == 7:
        return ["upscale", src, "--engine", "rtx", "--scale", ("%g" % o["rtx_scale"])] + pre + ["-o", od]
    if kind == "image":
        return ["upscale", src, "--engine", "visionnext" if mode == 2 else "sharpnext", "--scale", n, "--tile", "auto", "-o", od]
    return ["upscale", src, "--scale", n, "-o", od]


def ve_run(args, prog, stopped, exts, label, workdir):
    """Runs VE_CLI.exe with args. The output goes into its own new folder; returns the newest file in it with one of exts, or raises a plain sentence."""
    cli = ve_cli_path()
    if not cli:
        raise RuntimeError("Visual Enhancer is not on this computer yet. Run the card again and say yes to the one-time download.")
    od = os.path.join(workdir, "ve_out_%d" % int(time.time() * 1000))
    os.makedirs(od, exist_ok=True)
    args = [a if a != "@out" else od for a in args]
    p = subprocess.Popen([cli] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=_flags(), cwd=os.path.dirname(cli))
    t0 = time.time()
    while p.poll() is None:
        if stopped():
            p.kill()
            raise RuntimeError("Stopped.")
        s = int(time.time() - t0)
        prog("%s (Visual Enhancer)...  %d:%02d" % (label, s // 60, s % 60))
        time.sleep(0.5)
    tail = (p.stdout.read() or b"").decode("utf-8", "replace").strip()[-800:] if p.stdout else ""
    files = [f for f in glob.glob(os.path.join(od, "**", "*"), recursive=True) if f.lower().endswith(exts)]
    if p.returncode != 0 or not files:
        lines = [ln.strip() for ln in tail.splitlines() if ln.strip() and not ln.strip().startswith("Run VE_CLI.exe")]
        why = " It said: %s" % " / ".join(lines[-3:])[:300] if lines else ""
        raise RuntimeError("Visual Enhancer gave no result. It needs an NVIDIA RTX card with an up-to-date driver (Neural rendering is checked on your card).%s" % why)
    return max(files, key=os.path.getmtime)
