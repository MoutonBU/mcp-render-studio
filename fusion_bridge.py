"""The link to the 3D engine inside MOT Studio (it comes with the installer and runs hidden): finds it, and reads USD / .blend files for the Room viewer
by converting them to GLB in the background (nothing opens on screen)."""
import glob
import hashlib
import os
import shutil
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))


def _data_dir():
    try:
        import update_core as UC
        return UC._user_data_dir()
    except Exception:
        return os.path.join(os.path.expanduser("~"), "MOT_Studio_Render")


def bundled_engine():
    """The 3D engine that comes inside the installer (engine/core next to the program), hidden. '' when this install does not carry it."""
    try:
        import engine_update
        u = engine_update.user_engine()
        if u:
            return u                    # an engine installed by an in-program update (it passed its self-test)
    except Exception:
        pass
    names = ("mot_engine.exe", "blender.exe", "blender")
    for base in (os.path.dirname(os.path.abspath(sys.executable)) if getattr(sys, "frozen", False) else "", _HERE, getattr(sys, "_MEIPASS", "")):
        for n in names:
            p = os.path.join(base, "engine", "core", n) if base else ""
            if p and os.path.isfile(p):
                return p
    return ""


def find_blender(settings=None):
    """The blender executable: the one inside the installer first, then the one chosen in Settings, on PATH, or the newest in the usual places. '' when there is none."""
    b = bundled_engine()
    if b:
        return b
    s = (settings or {}).get("blender_path", "")
    if s and os.path.exists(s):
        return s
    p = shutil.which("blender")
    if p:
        return p
    cands = []
    for root in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
        cands += glob.glob(os.path.join(root, "Blender Foundation", "Blender *", "blender.exe"))
    cands += glob.glob(os.path.join(os.path.expanduser("~"), "AppData", "Local", "Programs", "Blender Foundation", "Blender *", "blender.exe"))
    cands += glob.glob("/Applications/Blender.app/Contents/MacOS/Blender") + glob.glob("/usr/local/bin/blender") + glob.glob("/opt/blender*/blender")

    def ver(p):
        import re
        m = re.search(r"Blender (\d+)\.(\d+)", p)
        return (int(m.group(1)), int(m.group(2))) if m else (0, 0)
    cands.sort(key=ver, reverse=True)
    return cands[0] if cands else ""


def _addon_source():
    for base in (_HERE, getattr(sys, "_MEIPASS", ""), os.path.join(_data_dir(), "code_update")):
        p = os.path.join(base, "mot_fusion")
        if base and os.path.isfile(os.path.join(p, "__init__.py")):
            return p
    return ""


def addon_parent():
    """Copies the add-on to a folder in the user's data (the engine runs it from there) and returns that folder."""
    src = _addon_source()
    if not src:
        raise RuntimeError("The MOT Fusion add-on files are missing from this installation.")
    parent = os.path.join(_data_dir(), "fusion")
    dst = os.path.join(parent, "mot_fusion")

    def sig(d):
        h = hashlib.md5()
        for f in sorted(glob.glob(os.path.join(d, "*.py"))):
            h.update(os.path.basename(f).encode())
            h.update(open(f, "rb").read())
        return h.hexdigest()
    if not os.path.isdir(dst) or sig(dst) != sig(src):
        os.makedirs(parent, exist_ok=True)
        shutil.rmtree(dst, ignore_errors=True)
        shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    return parent


def convert_to_glb(path, settings=None, timeout=900):
    """USD, USDZ or .blend -> GLB (cached next to the data folder). Raises RuntimeError with a plain message."""
    exe = find_blender(settings)
    if not exe:
        raise RuntimeError("USD files are read by the 3D engine, which comes with the full installer. Update with the full installer (Check for updates, then Full update) and open the file again.")
    cache = os.path.join(_data_dir(), "fusion", "cache")
    os.makedirs(cache, exist_ok=True)
    key = hashlib.md5(("%s|%s" % (path, os.path.getmtime(path))).encode()).hexdigest()[:10]
    out = os.path.join(cache, "%s_%s.glb" % (os.path.splitext(os.path.basename(path))[0], key))
    if os.path.exists(out) and os.path.getsize(out) > 0:
        return out
    script = os.path.join(cache, "convert.py")
    with open(script, "w", encoding="utf-8") as f:
        f.write(_CONVERT)
    kw = {"creationflags": 0x08000000} if os.name == "nt" else {}
    r = subprocess.run([exe, "-b", "--factory-startup", "--python", script, "--", path, out], capture_output=True, text=True, timeout=timeout, **kw)
    if "MOT_CONVERT_OK" not in (r.stdout or "") or not os.path.exists(out):
        tail = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-4:]
        raise RuntimeError("The 3D engine could not convert %s: %s" % (os.path.basename(path), " | ".join(tail)[:400]))
    return out
