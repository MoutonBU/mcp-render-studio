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


def ve_cli_path():
    """VE_CLI.exe: the saved path, else a short look in the usual places."""
    import mot_studio_render as M
    p = M.SETTINGS.get("ve_cli", "")
    if p and os.path.isfile(p):
        return p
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
