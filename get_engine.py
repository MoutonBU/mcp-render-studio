"""Fetches the open-source 3D engine that MOT Forge runs on (hidden, in the background) and unpacks it into engine/core, so the installer carries it.
Used by the build workflow. Blender is free software (GPL), so it may be shipped inside the installer. Run:  python get_engine.py"""
import os
import re
import shutil
import sys
import urllib.request
import zipfile

VERSION = "5.3.1"
HERE = os.path.dirname(os.path.abspath(__file__))
DEST = os.path.join(HERE, "engine", "core")


def url(ver):
    major = ".".join(ver.split(".")[:2])
    return "https://download.blender.org/release/Blender%s/blender-%s-windows-x64.zip" % (major, ver)


def unpack(zp, dest, version=""):
    """unzip the engine download into `dest`, rename and tidy it. True when dest/mot_engine.exe exists afterwards"""
    parent = os.path.dirname(dest)
    shutil.rmtree(dest, ignore_errors=True)
    os.makedirs(dest)
    with zipfile.ZipFile(zp) as z:
        top = {n.split("/")[0] for n in z.namelist() if "/" in n}
        z.extractall(parent)
    src = os.path.join(parent, sorted(top)[0])
    return _tidy(src, dest, version)


def main():
    if os.path.exists(os.path.join(DEST, "mot_engine.exe")):
        print("engine already there:", DEST)
        return 0
    zp = os.path.join(HERE, "engine_download.zip")
    u = url(VERSION)
    print("downloading", u)
    urllib.request.urlretrieve(u, zp)
    ok = unpack(zp, DEST, VERSION)
    os.remove(zp)
    if not ok:
        print("blender.exe missing after unpacking")
        return 1
    print("engine ready:", DEST)
    return 0


def _tidy(src, DEST, version=""):
    for name in os.listdir(src):                        # the zip holds one folder: move its content to engine/core
        shutil.move(os.path.join(src, name), os.path.join(DEST, name))
    shutil.rmtree(src, ignore_errors=True)
    try:
        os.replace(os.path.join(DEST, "blender.exe"), os.path.join(DEST, "mot_engine.exe"))      # the program calls its 3D engine by our name
    except OSError:
        pass
    for junk in ("blender-launcher.exe", "blender.crt"):
        try:
            os.remove(os.path.join(DEST, junk))
        except OSError:
            pass
    for d in glob_dirs(DEST, ("locale", "studiolights")):          # not needed when Blender runs in the background
        shutil.rmtree(d, ignore_errors=True)
    try:
        open(os.path.join(DEST, "version.txt"), "w").write(version)
    except OSError:
        pass
    return os.path.exists(os.path.join(DEST, "mot_engine.exe"))


def glob_dirs(root, names):
    out = []
    for dp, dn, _f in os.walk(root):
        for d in dn:
            if d in names:
                out.append(os.path.join(dp, d))
    return out


if __name__ == "__main__":
    sys.exit(main())
