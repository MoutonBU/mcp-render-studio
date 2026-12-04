"""Finishing step for clips: RTX Video Super Resolution through Visual Enhancer's command line (VE_CLI.exe, the user's own download, never bundled), then a clean resize to the exact size asked for. Falls back to ffmpeg Lanczos when the tool is missing or fails."""
import glob
import os
import re
import subprocess
import time

ENGINES = ["Smooth (Lanczos, built in)", "Sharpen (built in)", "RTX Super Resolution (Visual Enhancer, this computer)"]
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
PIC_MODES = [("Neural rendering (DLSS 5)", 0), ("Ray reconstruction (cleaner light)", 1), ("Upscale, clean (VisionNext)", 2), ("Upscale, sharp detail (SharpNext)", 3)]
VID_MODES = [("Neural rendering (DLSS 5)", 0), ("Ray reconstruction (cleaner light)", 1), ("Upscale (RTX Super Resolution)", 2), ("Smooth motion (more frames per second)", 4)]
SCALES = ["2x", "4x", "1x", "6x", "8x"]
FPS = ["60 fps", "48 fps", "30 fps"]


def ve_command(kind, mode, src, od, scale="2x", fps="60 fps"):
    """The VE_CLI.exe command line for one job. kind: 'image' or 'video'. mode: a code from PIC_MODES / VID_MODES."""
    if mode == 0:
        return ["render", src, "-o", od]
    if mode == 1:
        return ["reconstruct", src, "-o", od]
    n = re.match(r"\d+", scale).group()
    if mode == 4:
        return ["interpolate", src, "--fps", re.match(r"\d+", fps).group(), "-o", od]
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
    tail = (p.stdout.read() or b"").decode("utf-8", "replace").strip()[-300:] if p.stdout else ""
    files = [f for f in glob.glob(os.path.join(od, "**", "*"), recursive=True) if f.lower().endswith(exts)]
    if p.returncode != 0 or not files:
        why = " It said: %s" % tail.splitlines()[-1][:160] if tail else ""
        raise RuntimeError("Visual Enhancer gave no result. It needs an NVIDIA RTX card with an up-to-date driver (Neural rendering is checked on your card).%s" % why)
    return max(files, key=os.path.getmtime)
