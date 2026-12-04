"""Keeps the local ComfyUI engine from outliving the program or hogging the graphics card.
- The engine is put in a Windows job object that kills it when this program ends for any reason (closed, crashed, killed from Task Manager).
- Its process id is written to a file; at the next start any engine left over from an earlier run is stopped.
- Idle engines give the graphics card back: models are unloaded after a while, and the whole engine is stopped after a longer while
  (it starts again by itself the next time a local run needs it)."""
import atexit
import json
import os
import subprocess
import sys
import time
import urllib.request

_job = {"h": None}
WIN = sys.platform == "win32"
NOWIN = 0x08000000


def _pidfile(data_dir):
    return os.path.join(data_dir, "engine.pid")


# ---------------------------------------------------------------- job object (Windows)
def _make_job():
    import ctypes
    from ctypes import POINTER, Structure, byref, c_int64, c_size_t, c_uint32, c_ulonglong, sizeof, windll

    class IO(Structure):
        _fields_ = [(n, c_ulonglong) for n in ("r", "w", "o", "rb", "wb", "ob")]

    class BASIC(Structure):
        _fields_ = [("PerProcessUserTimeLimit", c_int64), ("PerJobUserTimeLimit", c_int64), ("LimitFlags", c_uint32), ("MinimumWorkingSetSize", c_size_t),
                    ("MaximumWorkingSetSize", c_size_t), ("ActiveProcessLimit", c_uint32), ("Affinity", c_size_t), ("PriorityClass", c_uint32), ("SchedulingClass", c_uint32)]

    class EXT(Structure):
        _fields_ = [("Basic", BASIC), ("Io", IO), ("ProcessMemoryLimit", c_size_t), ("JobMemoryLimit", c_size_t), ("PeakProcessMemoryUsed", c_size_t), ("PeakJobMemoryUsed", c_size_t)]

    k = windll.kernel32
    k.CreateJobObjectW.restype = ctypes.c_void_p
    h = k.CreateJobObjectW(None, None)
    if not h:
        return None
    info = EXT()
    info.Basic.LimitFlags = 0x2000                       # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    k.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, c_uint32]
    if not k.SetInformationJobObject(h, 9, byref(info), sizeof(info)):
        return None
    return h


def adopt(proc, data_dir):
    """Call right after the engine is started: it will die with this program, and its id is remembered for the next start."""
    try:
        with open(_pidfile(data_dir), "w", encoding="utf-8") as f:
            json.dump({"pid": proc.pid, "image": _image_of(proc.pid) or ""}, f)
    except OSError:
        pass
    if not WIN:
        return False
    try:
        import ctypes
        if _job["h"] is None:
            _job["h"] = _make_job()
        if not _job["h"]:
            return False
        k = ctypes.windll.kernel32
        k.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        return bool(k.AssignProcessToJobObject(_job["h"], int(proc._handle)))
    except Exception:
        return False


# ---------------------------------------------------------------- stopping
def _image_of(pid):
    """Full path of the program a process id belongs to (None when it is gone or unreadable)."""
    if WIN:
        try:
            import ctypes
            k = ctypes.windll.kernel32
            k.OpenProcess.restype = ctypes.c_void_p
            h = k.OpenProcess(0x1000, False, int(pid))              # PROCESS_QUERY_LIMITED_INFORMATION
            if not h:
                return None
            buf = ctypes.create_unicode_buffer(1024)
            n = ctypes.c_uint32(1024)
            k.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_wchar_p, ctypes.POINTER(ctypes.c_uint32)]
            ok = k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n))
            k.CloseHandle.argtypes = [ctypes.c_void_p]
            k.CloseHandle(h)
            return buf.value if ok else None
        except Exception:
            return None
    p = "/proc/%d/exe" % int(pid)
    try:
        return os.readlink(p)
    except OSError:
        return None


def kill_pid(pid):
    """The process and everything it started."""
    try:
        if WIN:
            subprocess.run(["taskkill", "/PID", str(int(pid)), "/T", "/F"], creationflags=NOWIN, capture_output=True, timeout=20)
        else:
            os.kill(int(pid), 9)
        return True
    except Exception:
        return False


def kill_proc(proc, wait=8):
    """Stops a Popen engine, its helpers included, and waits for it to be gone."""
    if proc is None or proc.poll() is not None:
        return True
    kill_pid(proc.pid)
    try:
        proc.wait(wait)
    except Exception:
        pass
    return proc.poll() is not None


def clear_orphan(data_dir):
    """At start: an engine this program started in an earlier run and that is still running is stopped. Returns the pid stopped, or 0.
    It is only stopped when the program behind that id is still the same one that was recorded, so a reused id never kills something else."""
    try:
        with open(_pidfile(data_dir), encoding="utf-8") as f:
            d = json.load(f)
        pid, image = int(d["pid"]), d.get("image") or ""
    except Exception:
        return 0
    try:
        os.remove(_pidfile(data_dir))
    except OSError:
        pass
    now = _image_of(pid)
    if not now or not image or os.path.normcase(now) != os.path.normcase(image):
        return 0
    return pid if kill_pid(pid) else 0


def forget(data_dir):
    try:
        os.remove(_pidfile(data_dir))
    except OSError:
        pass


# ---------------------------------------------------------------- the graphics card
def free_memory(url, timeout=15):
    """Asks the engine to drop its models and give the graphics card memory back (it keeps running)."""
    try:
        req = urllib.request.Request(url.rstrip("/") + "/free", data=json.dumps({"unload_models": True, "free_memory": True}).encode("utf-8"), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


class Idle:
    """Decides what an idle engine should do. Call tick(busy) every 20 seconds or so; it returns 'free', 'stop' or '' (nothing)."""

    def __init__(self, free_min=1, stop_min=3, clock=time.time):
        self.free_min, self.stop_min, self.clock = free_min, stop_min, clock
        self.last, self.freed = clock(), False

    def touch(self):
        self.last, self.freed = self.clock(), False

    def tick(self, busy):
        if busy or busy is None:                    # running, queued, or not answering yet (still loading)
            self.touch()
            return ""
        idle = self.clock() - self.last
        if self.stop_min and idle >= self.stop_min * 60:
            return "stop"
        if self.free_min and idle >= self.free_min * 60 and not self.freed:
            self.freed = True
            return "free"
        return ""


def register_exit(get_proc):
    """Last resort when the program ends normally: stop the engine."""
    atexit.register(lambda: kill_proc(get_proc(), 5))
