"""The built-in engine: a private copy of the ComfyUI portable package, installed and run by the program itself (no window, nothing to configure).
It lives in the program's own data folder, uses its own port, and is started only when a local model needs it."""
import os
import re
import shutil
import subprocess
import sys

import local_ai

PORT = 8189
URL = "http://127.0.0.1:%d" % PORT
RELEASE = "https://github.com/Comfy-Org/ComfyUI/releases/latest/download/ComfyUI_windows_portable_%s.7z"
SEVENZIP = "https://www.7-zip.org/a/7zr.exe"


def root():
    import mot_studio_render as M
    return os.path.join(M.DATA_DIR, "engine")


def folder():
    """The portable folder (the one that holds python_embeded and ComfyUI)."""
    return os.path.join(root(), "ComfyUI_windows_portable")


def installed():
    f = folder()
    return os.path.exists(os.path.join(f, "ComfyUI", "main.py")) and os.path.exists(os.path.join(f, "python_embeded", "python.exe"))


def _flags():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


def has_nvidia():
    if not shutil.which("nvidia-smi"):
        return False
    try:
        return subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True, creationflags=_flags(), timeout=20).returncode == 0
    except Exception:
        return False


_GPUS = []


def gpu_count():
    """How many NVIDIA graphics cards this computer has (0 when it cannot tell)."""
    if not _GPUS:
        n = 0
        if shutil.which("nvidia-smi"):
            try:
                r = subprocess.run(["nvidia-smi", "-L"], capture_output=True, text=True, creationflags=_flags(), timeout=20)
                n = len([l for l in r.stdout.splitlines() if l.strip().startswith("GPU ")])
            except Exception:
                n = 0
        _GPUS.append(n)
    return _GPUS[0]


def gpu_names():
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", "(Get-CimInstance Win32_VideoController).Name"], capture_output=True, text=True, creationflags=_flags(), timeout=30)
        return r.stdout.strip().lower()
    except Exception:
        return ""


def package():
    """Which portable package suits this computer: nvidia, amd or intel (anything else runs the nvidia package on the processor)."""
    if has_nvidia():
        return "nvidia"
    n = gpu_names()
    if re.search(r"radeon|amd", n):
        return "amd"
    if re.search(r"intel.*arc|arc", n):
        return "intel"
    return "nvidia"


def extra_args():
    """Start-up flags for the engine: the processor when there is no graphics card it can use."""
    a = ["--windows-standalone-build", "--disable-auto-launch"]      # never opens a web browser
    if package() == "nvidia" and not has_nvidia():
        a.append("--cpu")
    return a


def install(progress=None, cancel=None):
    os.makedirs(root(), exist_ok=True)
    free = shutil.disk_usage(root()).free
    if free < 9 * 1024 ** 3:
        raise RuntimeError("Not enough free disk space for the engine: about 9 GB are needed, %.1f GB are free." % (free / 1024 ** 3))
    pkg = package()
    arc = os.path.join(root(), "engine_%s.7z" % pkg)
    sz = os.path.join(root(), "7zr.exe")
    if not os.path.exists(sz):
        local_ai.download(SEVENZIP, sz, None, cancel, "Unpacking tool")
    try:
        local_ai.download(RELEASE % pkg, arc, (lambda f, t: progress(f * 0.85, t)) if progress else None, cancel, "Engine")
    except RuntimeError:
        local_ai.download(RELEASE.replace("Comfy-Org", "comfyanonymous") % pkg, arc, (lambda f, t: progress(f * 0.85, t)) if progress else None, cancel, "Engine")
    if progress:
        progress(0.85, "Unpacking the engine (a few minutes)...")
    p = subprocess.Popen([sz, "x", "-y", "-bsp1", "-o" + root(), arc], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=_flags())
    buf = b""
    while True:
        ch = p.stdout.read(1)
        if not ch:
            break
        if cancel and cancel():
            p.kill()
            raise local_ai.Cancelled()
        buf = (buf + ch)[-40:]
        m = re.search(rb"(\d{1,3})%", buf)
        if m and ch == b"%" and progress:
            progress(0.85 + 0.14 * min(100, int(m.group(1))) / 100.0, "Unpacking the engine... %s%%" % m.group(1).decode())
    p.wait()
    if not installed():
        raise RuntimeError("The engine could not be unpacked. Try again, and make sure there is enough disk space.")
    try:
        os.remove(arc)
    except OSError:
        pass
    if progress:
        progress(1.0, "Engine ready.")
