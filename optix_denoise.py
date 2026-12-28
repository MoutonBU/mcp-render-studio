"""NVIDIA OptiX AI denoiser for the MOT Flora path tracer.

OptiX and its trained network come with the NVIDIA display driver (535 or newer), so nothing is installed or downloaded. The calls run in a
small helper process: if a driver fails, only the helper stops and the page falls back to its own denoiser.
The layouts below are those of the OptiX 8.0 interface (ABI 87), which newer drivers keep supporting."""
import ctypes as C
import os
import subprocess
import sys
import threading

ABI = 87
CREATE, ERROR_TEXT, CTX_CREATE, CTX_DESTROY, DESTROY, MEMORY, SETUP, INVOKE = 40, 1, 2, 3, 41, 42, 43, 44     # places in the function table
TABLE = 48
HALF4, MODEL_AOV = 0x2202, 0x2324
P, U, Z, Ptr = C.c_void_p, C.c_uint, C.c_size_t, C.c_uint64


class Image(C.Structure):
    _fields_ = [("data", Ptr), ("width", U), ("height", U), ("row", U), ("pixel", U), ("format", U)]


class Options(C.Structure):
    _fields_ = [("albedo", U), ("normal", U), ("alpha", U)]


class Guides(C.Structure):
    _fields_ = [("albedo", Image), ("normal", Image), ("flow", Image), ("before", Image), ("after", Image), ("trust", Image)]


class Layer(C.Structure):
    _fields_ = [("input", Image), ("before", Image), ("output", Image), ("kind", U)]


class Params(C.Structure):
    _fields_ = [("intensity", Ptr), ("blend", C.c_float), ("average", Ptr), ("previous", U)]


class Sizes(C.Structure):
    _fields_ = [("state", Z), ("tiled", Z), ("scratch", Z), ("overlap", U), ("average", Z), ("intensity", Z), ("guide", Z)]


class ContextOptions(C.Structure):
    _fields_ = [("log", P), ("data", P), ("level", C.c_int), ("check", C.c_int)]


def library():
    """nvoptix.dll sits in System32 or beside the display driver."""
    test = os.environ.get("MOT_OPTIX_LIB")
    if test:
        return test
    if os.name != "nt":
        return ""
    path = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "nvoptix.dll")
    if os.path.isfile(path):
        return path
    try:
        import winreg
        root = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root) as cards:
            for i in range(winreg.QueryInfoKey(cards)[0]):
                try:
                    with winreg.OpenKey(cards, winreg.EnumKey(cards, i)) as card:
                        found = winreg.QueryValueEx(card, "OpenGLDriverName")[0]
                except OSError:
                    continue
                for f in [found] if isinstance(found, str) else found or []:
                    path = os.path.join(os.path.dirname(f), "nvoptix.dll")
                    if os.path.isfile(path):
                        return path
    except OSError:
        pass
    return ""


class Denoiser:
    def __init__(self):
        path = library()
        if not path:
            raise RuntimeError("No NVIDIA OptiX driver was found.")
        load = C.WinDLL if os.name == "nt" else C.CDLL
        self.cuda = load(os.environ.get("MOT_CUDA_LIB") or "nvcuda.dll")
        self.lib = load(path)
        self.cu("cuInit", U(0))
        device, cards = C.c_int(), C.c_int(1)
        try:
            self.cu("cuDeviceGetCount", C.byref(cards))
        except (AttributeError, RuntimeError):
            pass
        # with two cards the second one cleans, so that the first stays free for the view
        self.cu("cuDeviceGet", C.byref(device), C.c_int(1 if cards.value > 1 else 0))
        self.ctx = P()
        self.cu("cuDevicePrimaryCtxRetain", C.byref(self.ctx), device)
        self.cu("cuCtxPushCurrent_v2", self.ctx)
        self.table = (P * TABLE)()
        query = self.lib.optixQueryFunctionTable
        query.restype = C.c_int
        query.argtypes = [C.c_int, U, P, P, P, Z]
        code = query(ABI, 0, None, None, C.cast(self.table, P), C.sizeof(self.table))
        if code:
            raise RuntimeError("The NVIDIA driver is too old for this denoiser. Version 535 or newer is needed. (%d)" % code)
        self.optix = P()
        self.call(CTX_CREATE, [P, P, P], self.ctx, C.byref(ContextOptions()), C.byref(self.optix))
        self.handle = P()
        self.call(CREATE, [P, U, P, P], self.optix, MODEL_AOV, C.byref(Options(1, 1, 0)), C.byref(self.handle))
        self.size, self.held = None, []

    def cu(self, name, *args):
        f = getattr(self.cuda, name)
        f.restype = C.c_int
        code = f(*args)
        if code:
            raise RuntimeError("%s failed (%d). The graphics card may be out of memory." % (name, code) if name.startswith("cuMem") else "%s failed (%d)" % (name, code))

    def call(self, place, types, *args):
        code = C.CFUNCTYPE(C.c_int, *types)(self.table[place])(*args)
        if code:
            text = C.CFUNCTYPE(C.c_char_p, C.c_int)(self.table[ERROR_TEXT])(code)
            raise RuntimeError("OptiX: %s (%d)" % ((text or b"unknown").decode(errors="replace"), code))

    def room(self, n):
        a = Ptr()
        self.cu("cuMemAlloc_v2", C.byref(a), Z(n))
        self.held.append(a)
        return a

    def prepare(self, w, h):
        if self.size == (w, h):
            return
        self.drop()
        need = Sizes()
        self.call(MEMORY, [P, U, U, P], self.handle, w, h, C.byref(need))
        self.state, self.scratch, self.need = self.room(need.state), self.room(need.scratch), need
        self.color, self.albedo, self.normal, self.out = (self.room(w * h * 8) for _ in range(4))
        self.call(SETUP, [P, P, U, U, Ptr, Z, Ptr, Z], self.handle, None, w, h, self.state, need.state, self.scratch, need.scratch)
        self.size = (w, h)

    def drop(self):
        for a in self.held:
            self.cuda.cuMemFree_v2(a)
        self.held, self.size = [], None

    def run(self, w, h, color, albedo, normal):
        """color: linear light, four half floats a pixel. albedo and normal: four bytes a pixel. Returns linear light again."""
        import numpy as np
        if len(color) != w * h * 8 or len(albedo) != w * h * 4 or len(normal) != w * h * 4 or not 16 <= w <= 8192 or not 16 <= h <= 8192:
            raise ValueError("The picture arrived incomplete.")
        a = (np.frombuffer(albedo, np.uint8).astype(np.float32) / 255).astype(np.float16)
        v = np.frombuffer(normal, np.uint8).astype(np.float32).reshape(-1, 4) / 127.5 - 1
        v[np.abs(v[:, :3]).max(1) < .02] = 0                  # sky has no surface
        v = v.astype(np.float16)
        self.prepare(w, h)
        for to, data in ((self.color, np.frombuffer(color, np.float16)), (self.albedo, a), (self.normal, np.ascontiguousarray(v))):
            self.cu("cuMemcpyHtoD_v2", to, P(data.ctypes.data), Z(w * h * 8))
        im = lambda p: Image(p.value, w, h, w * 8, 8, HALF4)
        guides, layer = Guides(albedo=im(self.albedo), normal=im(self.normal)), Layer(input=im(self.color), output=im(self.out))
        self.call(INVOKE, [P, P, P, Ptr, Z, P, P, U, U, U, Ptr, Z], self.handle, None, C.byref(Params()), self.state, self.need.state,
                  C.byref(guides), C.byref(layer), 1, 0, 0, self.scratch, self.need.scratch)
        self.cu("cuCtxSynchronize")
        back = C.create_string_buffer(w * h * 8)
        self.cu("cuMemcpyDtoH_v2", back, self.out, Z(w * h * 8))
        return back.raw


def serve():
    """The helper: answers pictures until the program goes."""
    from multiprocessing.connection import Client
    with Client(os.environ["MOT_OPTIX_ADDRESS"], authkey=bytes.fromhex(os.environ["MOT_OPTIX_KEY"])) as line:
        try:
            tool = Denoiser()
            line.send(("ready", ""))
        except Exception as e:
            line.send(("no", str(e)))
            return
        while True:
            try:
                w, h = line.recv()
                parts = [line.recv_bytes() for _ in range(3)]
            except EOFError:
                return
            try:
                out = tool.run(w, h, *parts)
                line.send(("ok", ""))
                line.send_bytes(out)
            except Exception as e:
                line.send(("bad", str(e)))


def command():
    if not getattr(sys, "frozen", False):
        return [sys.executable, os.path.abspath(__file__)]
    main = sys.modules.get("__main__")
    return [sys.executable, "--optix-helper"] if getattr(main, "OPTIX_HELPER", False) else None     # an older start-up file does not know the helper


class Helper:
    """The program's side. Slow work, so call it from a thread."""
    def __init__(self):
        self.lock, self.proc, self.line, self.why = threading.Lock(), None, None, ""

    def start(self):
        if self.line is not None and self.proc.poll() is None:
            return
        self.stop()
        if not library():
            raise RuntimeError("No NVIDIA OptiX driver was found.")
        cmd = command()
        if not cmd:
            raise RuntimeError("Install the full MOT Studio Render package to use OptiX.")
        from multiprocessing.connection import Listener
        key = os.urandom(24)
        with Listener(None, authkey=key) as door:
            env = dict(os.environ, MOT_OPTIX_ADDRESS=door.address, MOT_OPTIX_KEY=key.hex())
            env.pop("QTWEBENGINE_CHROMIUM_FLAGS", None)
            self.proc = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08000000 if os.name == "nt" else 0)
            got = []
            t = threading.Thread(target=lambda: got.append(door.accept()), daemon=True)
            t.start()
            t.join(40)
            if not got:
                self.proc.kill()
                raise RuntimeError("The OptiX helper did not start.")
            self.line = got[0]
        if not self.line.poll(60):
            self.stop()
            raise RuntimeError("OptiX did not answer.")
        word, why = self.line.recv()
        if word != "ready":
            self.stop()
            raise RuntimeError(why)

    def run(self, w, h, color, albedo, normal):
        with self.lock:
            try:
                self.start()
                self.line.send((w, h))
                for part in (color, albedo, normal):
                    self.line.send_bytes(part)
                if not self.line.poll(60):
                    raise RuntimeError("OptiX did not answer.")
                word, why = self.line.recv()
                if word != "ok":
                    raise ValueError(why)
                return self.line.recv_bytes()
            except (EOFError, OSError) as e:
                self.stop()
                raise RuntimeError("The OptiX helper stopped. %s" % e)

    def stop(self):
        if self.line is not None:
            self.line.close()
        if self.proc is not None and self.proc.poll() is None:
            try:
                self.proc.wait(2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
        self.line = self.proc = None


if __name__ == "__main__":
    serve()
