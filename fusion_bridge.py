"""The link between MOT Studio Render and Blender: finds Blender, starts it with the MOT Fusion panel (Create, Modify, Procedural, USD),
and reads USD / .blend files for the Room viewer by converting them to GLB with a hidden Blender (nothing opens on screen)."""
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


def find_blender(settings=None):
    """The blender executable: the one chosen in Settings, the one on PATH, or the newest in the usual places. '' when there is none."""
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
    """Copies the add-on to a folder in the user's data (Blender runs it from there) and returns that folder."""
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


def _startup_script(parent):
    p = os.path.join(parent, "startup.py")
    with open(p, "w", encoding="utf-8") as f:
        f.write("import sys\nsys.path.insert(0, %r)\nimport bpy\nimport mot_fusion\n"
                "try:\n    mot_fusion.register()\nexcept Exception as e:\n    print('MOT Fusion could not start:', e)\n" % parent)
    return p


def launch_studio(settings=None, open_file=None):
    """Starts Blender with the Fusion panel. Returns (ok, message)."""
    exe = find_blender(settings)
    if not exe:
        return False, "Blender was not found. Install it free from blender.org (Blender 4.2 or newer), or choose blender.exe in Settings."
    try:
        parent = addon_parent()
        cmd = [exe, "--python", _startup_script(parent)]
        if open_file:
            cmd.insert(1, open_file)
        kw = {"creationflags": 0x00000008 | 0x00000200} if os.name == "nt" else {"start_new_session": True}
        subprocess.Popen(cmd, **kw)
        return True, "Blender is starting. Look for the Fusion tab in the right-hand sidebar (press N in the 3D view)."
    except Exception as e:
        return False, "Could not start Blender: %s" % e


_CONVERT = r"""
import bpy, sys, os, addon_utils
src, out = sys.argv[sys.argv.index('--') + 1: sys.argv.index('--') + 3]
try:
    addon_utils.enable('io_scene_gltf2', default_set=False)
except Exception:
    pass
ext = os.path.splitext(src)[1].lower()
if ext == '.blend':
    bpy.ops.wm.open_mainfile(filepath=src)
else:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.usd_import(filepath=src, support_scene_instancing=False, import_materials=True, import_usd_preview=True)
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_apply=True, export_cameras=False, export_lights=False)
print('MOT_CONVERT_OK')
"""


def convert_to_glb(path, settings=None, timeout=900):
    """USD, USDZ or .blend -> GLB (cached next to the data folder). Raises RuntimeError with a plain message."""
    exe = find_blender(settings)
    if not exe:
        raise RuntimeError("USD and .blend files are read through Blender, which was not found. Install it free from blender.org, then open the file again.")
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
        raise RuntimeError("Blender could not convert %s: %s" % (os.path.basename(path), " | ".join(tail)[:400]))
    return out


def launch_with_dialog(parent=None, open_file=None):
    """The button in the program: starts Blender, asks where blender.exe is when it cannot find it. Returns the message to show."""
    from PySide6.QtWidgets import QFileDialog, QMessageBox
    import look
    exe = find_blender(look.SETTINGS)
    if not exe:
        QMessageBox.information(parent, "Studio 3D (Blender)",
                                "Studio 3D runs on Blender, which is free (blender.org, version 4.2 or newer).\n\nIf it is already installed, choose its blender.exe next.")
        fp, _ = QFileDialog.getOpenFileName(parent, "Choose blender.exe", os.path.expanduser("~"), "Blender (blender.exe blender Blender);;All files (*.*)")
        if not fp:
            return "Blender not chosen."
        look.SETTINGS["blender_path"] = fp
        try:
            import mot_studio_render as M
            M.save_settings()
        except Exception:
            pass
    return launch_studio(look.SETTINGS, open_file)[1]
