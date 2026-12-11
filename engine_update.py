"""Keeps the 3D engine of MOT Forge up to date from inside the program.
Finds a newer engine, downloads it, runs it through a self-test of every Forge modifier and node, and only then switches to it. The one that came with the installer stays as the fallback."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request

import get_engine

LIST_URL = "https://download.blender.org/release/"


def _data():
    import fusion_bridge
    return fusion_bridge._data_dir()


def user_root():
    return os.path.join(_data(), "engine")


def user_core():
    return os.path.join(user_root(), "core")


def user_engine():
    """the engine installed by an in-program update ('' when none, or when it did not pass its self-test)"""
    p = os.path.join(user_core(), "mot_engine.exe")
    return p if os.path.isfile(p) and os.path.isfile(os.path.join(user_core(), "ok.txt")) else ""


def _vt(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def read_version(core):
    try:
        return open(os.path.join(core, "version.txt")).read().strip()
    except OSError:
        return ""


def installed_version():
    import fusion_bridge
    u = user_engine()
    if u:
        return read_version(user_core()) or "?"
    b = fusion_bridge.bundled_engine()
    return (read_version(os.path.dirname(b)) or get_engine.VERSION) if b else ""


def _get(url, timeout=20):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "MOT-Studio"}), timeout=timeout) as r:
        return r.read().decode("utf-8", "ignore")


def latest_version():
    """(version, url) of the newest stable Windows engine on the Blender download site, or None"""
    try:
        dirs = sorted({m for m in re.findall(r'href="Blender(\d+\.\d+)/"', _get(LIST_URL))}, key=_vt, reverse=True)
        for d in dirs[:3]:
            vs = sorted({m for m in re.findall(r'href="blender-(\d+\.\d+\.\d+)-windows-x64\.zip"', _get(LIST_URL + "Blender%s/" % d))}, key=_vt, reverse=True)
            if vs:
                return vs[0], get_engine.url(vs[0])
    except Exception:
        return None
    return None


def newer_available():
    """(version, url) when the site has a newer engine than the one in use, else None"""
    cur = installed_version()
    lv = latest_version()
    if lv and (not cur or _vt(lv[0]) > _vt(cur)):
        return lv
    return None


# ---------------------------------------------------------------- self-test of a candidate engine
def selftest(exe, log=lambda s: None):
    """runs every Forge modifier and node on a test shape. Returns (ok, problems list)."""
    import forge_scene as FS
    PR = FS.PR
    here = os.path.dirname(os.path.abspath(__file__))
    script = os.path.join(here, "mot_fusion", "engine_server.py")
    if not os.path.exists(script):
        script = os.path.join(getattr(sys, "_MEIPASS", here), "mot_fusion", "engine_server.py")
    env = dict(os.environ, BLENDER_USER_RESOURCES=os.path.join(tempfile.gettempdir(), "mot_engine_test"))
    kw = {"creationflags": 0x08000000} if sys.platform == "win32" else {}
    p = subprocess.Popen([exe, "-b", "--factory-startup", "--python", script], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env, **kw)

    def rd(t=120):
        t0 = time.time()
        while time.time() - t0 < t:
            line = p.stdout.readline()
            if not line:
                return None
            if line.startswith("MOTJ "):
                return json.loads(line[5:])
        return None
    problems = []
    try:
        if not (rd() or {}).get("ready"):
            return False, ["the engine did not start"]
        n = [0]

        def ask(msg):
            n[0] += 1
            msg["id"] = n[0]
            p.stdin.write(json.dumps(msg) + "\n")
            p.stdin.flush()
            while True:
                r = rd()
                if r is None:
                    return {"ok": False, "error": "no answer"}
                if r.get("id") == n[0]:
                    return r
        sc = FS.Scene()
        a, b = sc.add("Box"), sc.add("Sphere")
        for typ, table in (("max", PR.MODS), ("node", PR.NODES)):
            for name, (_doc, spec) in table.items():
                log("Testing %s..." % name)
                a.mods = [{"type": typ, "name": name, "on": True, "params": PR.defaults(spec)}]
                for k in ("Instance", "object"):
                    if k in a.mods[0]["params"]:
                        a.mods[0]["params"][k] = b.name
                specs = [x.spec() for x in sc.closure([a.name])]
                r = ask({"cmd": "geometry", "specs": specs, "want": [a.name]})
                g = (r.get("geo") or {}).get(a.name) if r.get("ok") else None
                if not g or "error" in g or not g.get("v"):
                    problems.append("%s: %s" % (name, (g or r).get("error", "no shape came back") if isinstance(g or r, dict) else "failed"))
        r = ask({"cmd": "catalog"})
        if not r.get("ok"):
            problems.append("catalog: " + str(r.get("error")))
        return (not problems), problems
    finally:
        try:
            p.stdin.close()
            p.kill()
        except Exception:
            pass


# ---------------------------------------------------------------- download and switch
def install(version, url, progress=lambda done, total: True, log=lambda s: None):
    """downloads, tests and switches. progress returns False to cancel. Returns (ok, message)."""
    root = user_root()
    os.makedirs(root, exist_ok=True)
    zp = os.path.join(root, "download.zip")
    nxt = os.path.join(root, "next", "core")
    shutil.rmtree(os.path.dirname(nxt), ignore_errors=True)
    try:
        log("Downloading the 3D engine %s..." % version)
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "MOT-Studio"}), timeout=60) as r, open(zp, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            got = 0
            while True:
                blk = r.read(1 << 20)
                if not blk:
                    break
                f.write(blk)
                got += len(blk)
                if progress(got, total) is False:
                    return False, "Cancelled."
        log("Unpacking...")
        if not get_engine.unpack(zp, nxt, version):
            return False, "The download did not contain the engine."
        log("Testing the new engine with every modifier and node...")
        ok, problems = selftest(os.path.join(nxt, "mot_engine.exe"), log)
        if not ok:
            return False, "The new engine %s did not pass the test, so the current one stays. Problems: %s" % (version, "; ".join(problems[:4]))
        open(os.path.join(nxt, "ok.txt"), "w").write(version)
        old = os.path.join(root, "old")
        shutil.rmtree(old, ignore_errors=True)
        if os.path.isdir(user_core()):
            os.replace(user_core(), old)
        os.replace(nxt, user_core())
        shutil.rmtree(old, ignore_errors=True)
        shutil.rmtree(os.path.dirname(nxt), ignore_errors=True)
        return True, "The 3D engine is now %s. Open MOT Forge again to use it." % version
    except Exception as e:
        return False, "Engine update failed: %s" % e
    finally:
        try:
            os.remove(zp)
        except OSError:
            pass


# ---------------------------------------------------------------- the list of modifiers the engine offers
def catalog_file():
    return os.path.join(_data(), "fusion", "catalog.json")


def stamp():
    import fusion_bridge
    exe = fusion_bridge.find_blender({})
    try:
        return "%s|%d" % (exe, int(os.path.getmtime(exe))) if exe else ""
    except OSError:
        return ""


def load_catalog():
    """{label: {"bl", "doc", "params"}} as last found by the engine in use ({} when none yet)"""
    try:
        d = json.load(open(catalog_file(), encoding="utf-8"))
        return d.get("catalog", {}), d.get("stamp", "")
    except Exception:
        return {}, ""


def save_catalog(cat):
    os.makedirs(os.path.dirname(catalog_file()), exist_ok=True)
    with open(catalog_file(), "w", encoding="utf-8") as f:
        json.dump({"stamp": stamp(), "catalog": cat}, f)


# ---------------------------------------------------------------- the dialog (used by MOT Forge and by the suite's Update)
def run_dialog(parent, quiet=False):
    """look for a newer engine; ask; download with a progress bar, test, switch. quiet: say nothing when there is nothing new."""
    from PySide6.QtWidgets import QMessageBox, QProgressDialog, QApplication
    from PySide6.QtCore import Qt
    found = newer_available()
    if not found:
        if not quiet:
            QMessageBox.information(parent, "3D engine", "The 3D engine is up to date (%s)." % (installed_version() or "built in"))
        return False
    ver, url = found
    cur = installed_version() or "built in"
    if QMessageBox.question(parent, "3D engine update", "A newer 3D engine is available: %s (you have %s).\n\nIt is downloaded (about 450 MB), tested against every modifier and node, and only used if all pass. Update now?" % (ver, cur)) != QMessageBox.StandardButton.Yes:
        return False
    dlg = QProgressDialog("Downloading the 3D engine %s..." % ver, "Cancel", 0, 100, parent)
    dlg.setWindowModality(Qt.WindowModality.WindowModal)
    dlg.setMinimumDuration(0)
    state = {"cancel": False}
    dlg.canceled.connect(lambda: state.update(cancel=True))

    import threading
    import time as _t
    box = {"got": 0, "total": 0, "text": "", "res": None}

    def work():
        def pg(got, total):
            box["got"], box["total"] = got, total
            return not state["cancel"]
        box["res"] = install(ver, url, pg, lambda t: box.update(text=t))
    th = threading.Thread(target=work, daemon=True)
    th.start()
    while th.is_alive():
        if box["total"]:
            dlg.setValue(int(100 * box["got"] / box["total"]))
        if box["text"]:
            dlg.setLabelText(box["text"])
        QApplication.processEvents()
        _t.sleep(0.05)
    ok, msg = box["res"] or (False, "Engine update failed.")
    dlg.close()
    if state["cancel"]:
        return False
    (QMessageBox.information if ok else QMessageBox.warning)(parent, "3D engine", msg)
    return ok
