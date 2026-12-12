"""The 3D engine behind MOT Forge: a hidden background process (it comes inside the installer) that evaluates modifiers and procedural nodes,
reads and writes USD, and renders. One request at a time; a newer request of the same kind replaces one that is still waiting."""
import base64
import json
import os
import subprocess
import sys
import threading

import numpy as np
from PySide6.QtCore import QObject, Signal

import fusion_bridge


class Engine(QObject):
    _line = Signal(str)
    state_changed = Signal(str)         # "off", "starting", "ready", "working", "error"

    def __init__(self, settings=None):
        super().__init__()
        self.settings = settings if settings is not None else {}
        self.proc = None
        self.state = "off"
        self.err = ""
        self._id = 0
        self._busy = None               # (id, key, callback)
        self._wait = []                 # [(key, msg, callback)]
        self._was_ready = False
        self._line.connect(self._on_line)

    def available(self):
        return bool(fusion_bridge.find_blender(self.settings))

    def _set(self, st):
        self.state = st
        self.state_changed.emit(st)

    def start(self):
        if self.proc is not None and self.proc.poll() is None:
            return True
        exe = fusion_bridge.find_blender(self.settings)
        if not exe:
            self.err = "The 3D engine is not part of this install. Update with the full installer."
            self._set("error")
            return False
        try:
            parent = fusion_bridge.addon_parent()
            script = os.path.join(parent, "mot_fusion", "engine_server.py")
            env = dict(os.environ)
            env["BLENDER_USER_RESOURCES"] = os.path.join(fusion_bridge._data_dir(), "fusion", "engine_user")
            kw = {}
            if sys.platform == "win32":
                kw["creationflags"] = 0x08000000        # no console window
            self._set("starting")
            self._was_ready = False
            self.proc = subprocess.Popen([exe, "-b", "--factory-startup", "--python", script], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                         text=True, bufsize=1, env=env, **kw)
        except Exception as e:
            self.err = str(e)
            self._set("error")
            return False
        threading.Thread(target=self._reader, args=(self.proc,), daemon=True).start()
        return True

    def _reader(self, p):
        try:
            for line in p.stdout:
                if line.startswith("MOTJ "):
                    self._line.emit(line[5:])
        except Exception:
            pass
        try:
            self._line.emit(json.dumps({"id": -1, "closed": True}))
        except RuntimeError:
            pass                        # the window is already gone

    def _on_line(self, text):
        try:
            m = json.loads(text)
        except Exception:
            return
        if m.get("closed"):
            if not self._was_ready and self.proc is not None:       # an engine from an in-program update that cannot even start: go back to the one from the installer
                try:
                    import engine_update
                    if fusion_bridge.find_blender(self.settings) == engine_update.user_engine():
                        os.remove(os.path.join(engine_update.user_core(), "ok.txt"))
                except Exception:
                    pass
            if self.state != "off":
                self._set("off")
            cb = self._busy
            self._busy = None
            if cb and cb[2]:
                cb[2]({"ok": False, "error": "The 3D engine stopped."})
            return
        if m.get("ready"):
            self._was_ready = True
            self._set("ready")
            self._pump()
            return
        b = self._busy
        if b and m.get("id") == b[0]:
            self._busy = None
            self._set("ready")
            if b[2]:
                b[2](m)
            self._pump()

    def request(self, msg, callback=None, key=None):
        """queue a command; with the same key a waiting older request is replaced by this one"""
        if not self.start():
            if callback:
                callback({"ok": False, "error": self.err})
            return False
        if key is not None:
            self._wait = [w for w in self._wait if w[0] != key]
        self._wait.append((key, msg, callback))
        self._pump()
        return True

    def _pump(self):
        if self._busy is not None or not self._wait or self.state not in ("ready",):
            return
        key, msg, cb = self._wait.pop(0)
        self._id += 1
        msg = dict(msg, id=self._id)
        self._busy = (self._id, key, cb)
        self._set("working")
        try:
            self.proc.stdin.write(json.dumps(msg) + "\n")
            self.proc.stdin.flush()
        except Exception as e:
            self._busy = None
            self._set("error")
            self.err = str(e)
            if cb:
                cb({"ok": False, "error": str(e)})

    def stop(self):
        p, self.proc = self.proc, None
        self._wait.clear()
        self._busy = None
        if p is not None:
            try:
                p.kill()
            except Exception:
                pass
        self._set("off")

    def cancel(self):
        """throws away what is running (a long render) and starts a fresh engine for the next request"""
        self.stop()


def decode_geo(g):
    v = np.frombuffer(base64.b64decode(g["v"]), np.float32).reshape(-1, 3).astype(np.float64)
    t = np.frombuffer(base64.b64decode(g["t"]), np.int32).reshape(-1, 3)
    e = np.frombuffer(base64.b64decode(g["e"]), np.int32).reshape(-1, 2)
    return v, t, e


def decode_polys(g):
    """for each triangle, the number of the polygon it belongs to (used to pick faces)"""
    try:
        return np.frombuffer(base64.b64decode(g.get("p", "")), np.int32)
    except Exception:
        return np.zeros(0, np.int32)
