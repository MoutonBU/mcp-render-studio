"""Optional second engine for MiniMax H3 clips: Tela (Sfumato AI, Apache 2.0), one native program with no Python and no ComfyUI.
Off by default (Models page). When it is on and installed, H3 clips from the Video Generator go through it; anything it cannot do, or any failure, falls back to ComfyUI."""
import glob
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import zipfile

ZIP = "https://github.com/sfumato-ai/tela/releases/latest/download/tela-windows-x86_64-%s.zip"
NOWIN = 0x08000000 if os.name == "nt" else 0


def _settings():
    import mot_studio_render as M
    return M.SETTINGS


def home():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.local")
    return os.path.join(base, "tela")


def exe():
    """Path of tela(.exe), or ''."""
    cands = [_settings().get("tela_exe", "")]
    for d in (home(), os.path.join(home(), "bin")):
        cands += [os.path.join(d, "tela.exe"), os.path.join(d, "tela")]
    cands += glob.glob(os.path.join(home(), "**", "tela.exe"), recursive=True)
    cands.append(shutil.which("tela") or "")
    for p in cands:
        if p and os.path.isfile(p):
            return p
    return ""


def installed():
    return bool(exe())


def enabled():
    return bool(_settings().get("tela_on")) and installed()


def _cuda_variant():
    try:
        out = subprocess.run(["nvidia-smi"], capture_output=True, text=True, timeout=15, creationflags=NOWIN).stdout
        m = re.search(r"CUDA Version:\s*(\d+)", out)
        if m and int(m.group(1)) >= 13:
            return "cu134"
    except Exception:
        pass
    return "cu128"


def install(progress=None, cancel=None):
    """Downloads the Windows build from GitHub into %LOCALAPPDATA%\\tela. Returns '' or an error text."""
    import urllib.request
    say = progress or (lambda s: None)
    if os.name != "nt":
        return "The Tela engine download here is for Windows. Put tela in your PATH or set its path."
    var = _cuda_variant()
    os.makedirs(home(), exist_ok=True)
    zp = os.path.join(home(), "tela.zip")
    try:
        req = urllib.request.Request(ZIP % var, headers={"User-Agent": "MOT-Studio-Render"})
        with urllib.request.urlopen(req, timeout=60) as r, open(zp, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            got, t0 = 0, time.time()
            while True:
                if cancel and cancel():
                    return "Stopped."
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b)
                got += len(b)
                say("Downloading Tela (%s)... %d MB%s" % (var, got >> 20, (" of %d MB" % (total >> 20)) if total else ""))
        with zipfile.ZipFile(zp) as z:
            z.extractall(home())
        os.remove(zp)
    except Exception as ex:
        return "Could not download Tela: %s" % str(ex)[:120]
    return "" if installed() else "Tela was downloaded but tela.exe was not found in %s." % home()


def doctor():
    """(ok, text): what `tela doctor` says about this computer."""
    p = exe()
    if not p:
        return False, "Tela is not installed."
    try:
        r = subprocess.run([p, "doctor"], capture_output=True, text=True, timeout=90, creationflags=NOWIN)
        txt = re.sub(r"\x1b\[[0-9;]*m", "", (r.stdout + r.stderr)).strip()
        return r.returncode == 0, txt[-600:]
    except Exception as ex:
        return False, str(ex)[:200]


def models_dir(comfy_folder):
    """The ComfyUI models folder Tela should read, or '' to let Tela find it."""
    for d in (os.path.join(comfy_folder or "", "models"), os.path.join(comfy_folder or "", "ComfyUI", "models")):
        if os.path.isdir(os.path.join(d, "diffusion_models")):
            return d
    return ""


def can_do(camref, loras, steps, mode):
    """Why Tela is not used for this clip ('' when it can do it)."""
    if camref:
        return "camera-from-video clips"
    if loras or steps:
        return "extra LoRAs or steps from the card"
    return ""


def render(prompt, out, width, height, frames, seed, refs=(), first_frame="", comfy_folder="", prog=None, stopped=None):
    """One clip through `tela render`. Returns the mp4 bytes; raises RuntimeError with a short reason on failure."""
    say = prog or (lambda s: None)
    tmp = tempfile.mkdtemp(prefix="tela_")
    pf = os.path.join(tmp, "prompt.txt")
    open(pf, "w", encoding="utf-8").write(prompt)
    dst = os.path.join(tmp, "out.mp4")
    cmd = [exe(), "render", "--prompt", "@" + pf, "-o", dst, "--size", "%dx%d" % (width, height), "--frames", str(int(frames)), "--seed", str(int(seed))]
    md = models_dir(comfy_folder)
    if md:
        cmd += ["--models", md]
    if first_frame:
        cmd += ["--first-frame", first_frame]
    for r in refs:
        cmd += ["--ref", r]
    env = dict(os.environ, NO_COLOR="1", TELA_PREVIEW_PROTO="off")
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=env, creationflags=NOWIN)
    tail, t0 = [], time.time()
    state = {"line": ""}

    def pump():
        for ln in p.stdout:
            ln = ln.rstrip()
            if ln:
                state["line"] = ln
                tail.append(ln)
                del tail[:-12]
    th = threading.Thread(target=pump, daemon=True)
    th.start()
    while p.poll() is None:
        if stopped and stopped():
            p.terminate()
            raise RuntimeError("Stopped.")
        s = time.time() - t0
        ln = state["line"]
        m = re.search(r"(\d+)\s*/\s*(\d+)", ln)
        say("Tela: %s...  %d:%02d%s" % ("making the clip", s // 60, s % 60, ("   step %s of %s" % m.groups()) if m else ""))
        time.sleep(0.5)
    th.join(2)
    if p.returncode != 0 or not os.path.isfile(dst):
        raise RuntimeError("Tela stopped: " + " | ".join(tail[-3:])[:220])
    data = open(dst, "rb").read()
    shutil.rmtree(tmp, ignore_errors=True)
    return data
