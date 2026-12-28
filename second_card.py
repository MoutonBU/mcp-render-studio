"""MOT Flora on the second graphics card: a process of its own with a hidden page. It collects light for the Real light picture, and grows and draws
every other plant of "Test and make pictures". Without a second card, or when it does not start, MOT Flora works on one card as before."""
import base64
import ctypes as C
import json
import os
import subprocess
import sys
import threading


class _Luid(C.Structure):
    _fields_ = [("low", C.c_uint32), ("high", C.c_int32)]


class _Desc(C.Structure):
    _fields_ = [("name", C.c_wchar * 128), ("vendor", C.c_uint32), ("device", C.c_uint32), ("sub", C.c_uint32), ("rev", C.c_uint32),
                ("video", C.c_size_t), ("system", C.c_size_t), ("shared", C.c_size_t), ("luid", _Luid), ("flags", C.c_uint32)]


def cards():
    """The graphics cards as Windows lists them, the one with the main screen first: [(place in the list, high, low, name, memory)]"""
    if os.environ.get("MOT_CARDS_TEST"):
        return [tuple(c) for c in json.loads(os.environ["MOT_CARDS_TEST"])]
    if os.name != "nt":
        return []
    out = []
    try:
        class Guid(C.Structure):
            _fields_ = [("a", C.c_uint32), ("b", C.c_uint16), ("c", C.c_uint16), ("d", C.c_uint8 * 8)]
        want = Guid(0x770AAE78, 0xF26F, 0x4DBA, (C.c_uint8 * 8)(0xA8, 0x29, 0x25, 0x3C, 0x83, 0xD1, 0xB3, 0x87))      # IDXGIFactory1
        factory = C.c_void_p()
        if C.WinDLL("dxgi").CreateDXGIFactory1(C.byref(want), C.byref(factory)) < 0:
            return []

        def method(ob, n, *types):
            table = C.cast(C.cast(ob, C.POINTER(C.c_void_p))[0], C.POINTER(C.c_void_p))
            return C.WINFUNCTYPE(C.c_int32, C.c_void_p, *types)(table[n])
        for i in range(16):
            card = C.c_void_p()
            if method(factory, 12, C.c_uint32, C.POINTER(C.c_void_p))(factory, i, C.byref(card)) != 0:                 # EnumAdapters1
                break
            d = _Desc()
            if method(card, 10, C.POINTER(_Desc))(card, C.byref(d)) == 0 and not d.flags & 2:                              # GetDesc1; 2 is software
                out.append((i, d.luid.high, d.luid.low, d.name, d.video))
            method(card, 2)(card)
        method(factory, 2)(factory)
    except (OSError, AttributeError, ValueError):
        return []
    seen, own = set(), []
    for c in out:
        if (c[1], c[2]) not in seen:
            seen.add((c[1], c[2]))
            own.append(c)
    return own


def other():
    """The card that helps: not the one with the main screen, and strong enough to be worth it"""
    l = cards()
    rest = [c for c in l[1:] if c[4] >= 5 << 30]
    return max(rest, key=lambda c: c[4]) if rest else None


def command():
    if not getattr(sys, "frozen", False):
        return [sys.executable, os.path.abspath(__file__)]
    main = sys.modules.get("__main__")
    return [sys.executable, "--second-card"] if getattr(main, "SECOND_CARD", False) else None     # an older start-up file does not know it


def busy():
    """How hard each NVIDIA card works at this moment, for the report"""
    try:
        r = subprocess.run(["nvidia-smi", "--query-gpu=index,name,utilization.gpu,memory.used", "--format=csv,noheader"], capture_output=True, text=True,
                           timeout=5, creationflags=0x08000000 if os.name == "nt" else 0)
        return r.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


class Second:
    """The program's side. tell(kind, text, data) is called from a thread."""
    def __init__(self, folder, tell):
        self.folder, self.tell = folder, tell
        self.lock, self.proc, self.line, self.ready, self.starting = threading.Lock(), None, None, False, False

    def start(self):
        with self.lock:
            if self.starting or self.line is not None and self.proc.poll() is None:
                return
            self.starting = True
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        why = ""
        try:
            card, cmd = other(), command()
            if not card or not cmd:
                raise RuntimeError("Install the full MOT Studio Render package to use both graphics cards." if card else "There is no second graphics card.")
            from multiprocessing.connection import Listener
            key = os.urandom(24)
            import flora_page
            flags = [f for f in flora_page.GPU_FLAGS if f != "--force_high_performance_gpu"] + ["--disable-background-timer-throttling", "--disable-renderer-backgrounding"]
            if os.name == "nt":
                flags += ["--use-angle=d3d11", "--use-adapter-luid=%d,%d" % (card[1], card[2])]
            with Listener(None, authkey=key) as door:
                env = dict(os.environ, MOT_SECOND_ADDRESS=door.address, MOT_SECOND_KEY=key.hex(), MOT_SECOND_FOLDER=self.folder,
                           QTWEBENGINE_CHROMIUM_FLAGS=" ".join(flags), QT_D3D_ADAPTER_INDEX=str(card[0]))
                log = open(os.environ["MOT_SECOND_LOG"], "w") if os.environ.get("MOT_SECOND_LOG") else None
                self.proc = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=log or subprocess.DEVNULL,
                                             creationflags=0x08000000 if os.name == "nt" else 0)
                got = []
                t = threading.Thread(target=lambda: got.append(door.accept()), daemon=True)
                t.start()
                t.join(60)
                if not got:
                    self.proc.kill()
                    raise RuntimeError("MOT Flora did not start on the second graphics card.")
            line = self.line = got[0]
            self.starting = False
            while True:
                kind, text, data = line.recv()
                if kind == "ready":
                    self.ready = True
                    o = json.loads(text)
                    o["card"] = card[3]
                    text = json.dumps(o)
                self.tell(kind, text, data)
        except (EOFError, OSError):
            pass
        except Exception as e:
            why = str(e)
        self.ready = self.starting = False
        self.line = None
        self.tell("gone", json.dumps({"why": why}), b"")

    def say(self, kind, text):
        line = self.line
        if line is None:
            return False
        try:
            line.send((kind, text))
            return True
        except (OSError, ValueError):
            return False

    def stop(self):
        line, self.line = self.line, None
        if line is not None:
            try:
                line.send(("quit", "{}"))
            except (OSError, ValueError):
                pass
        if self.proc is not None and self.proc.poll() is None:
            try:
                self.proc.wait(3)
            except subprocess.TimeoutExpired:
                self.proc.kill()


BRIDGE = """
(function(){window.__still=1;window.MOT_SECOND=new Promise(function(ok){new QWebChannel(qt.webChannelTransport,function(c){var h=c.objects.host;
  function b64(a){return new Promise(function(y){var r=new FileReader();r.onload=function(){y(r.result.split(',')[1]||'')};r.readAsDataURL(new Blob([a]))})}
  function put(t){for(var i=0;i<t.length;i+=3e6)h.keep(t.slice(i,i+3e6))}
  var line=Promise.resolve(),early=[],api={on:null,say:function(kind,o,bytes){return line=line.then(function(){return bytes?b64(bytes):''}).then(function(t){put(t);h.say(kind,JSON.stringify(o))})},
    toPics:function(run,name,bytes){return line=line.then(function(){return b64(bytes)}).then(function(t){put(t);return new Promise(function(y,no){h.to_pics(run,name,function(p){if(p.charAt(0)==='!')no(new Error(p.slice(1)));else y(p)})})})}};
  h.heard.connect(function(kind,text){var o=JSON.parse(text);if(api.on)api.on(kind,o)});ok(api)})})})();
"""


def serve():
    """The hidden page. It lives until the program closes the line."""
    from multiprocessing.connection import Client
    from PySide6.QtCore import QFile, QIODevice, QObject, QSize, QUrl, Signal, Slot
    from PySide6.QtWebChannel import QWebChannel
    from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineScript, QWebEngineSettings
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QApplication
    import flora_page
    line = Client(os.environ["MOT_SECOND_ADDRESS"], authkey=bytes.fromhex(os.environ["MOT_SECOND_KEY"]))
    folder = os.environ["MOT_SECOND_FOLDER"]
    app = QApplication(sys.argv[:1])
    app.setQuitOnLastWindowClosed(False)

    class Host(QObject):
        heard = Signal(str, str)
        leave = Signal()

        def __init__(self):
            super().__init__()
            self.kept = []

        @Slot(str)
        def keep(self, text):
            self.kept.append(text)

        @Slot(str, str)
        def say(self, kind, text):
            data, self.kept = b"".join(base64.b64decode(t) for t in self.kept), []
            if kind == "taken":
                try:
                    os.remove(os.path.join(folder, "second", "mot2-scene-%d.bin" % json.loads(text)["id"]))
                except (OSError, ValueError, KeyError):
                    pass
            try:
                line.send((kind, text, data))
            except (OSError, ValueError):
                app.quit()

        @Slot(str, str, result=str)
        def to_pics(self, run, name):
            text, self.kept = self.kept, []
            return flora_page.save_picture(folder, run, name, text)

    host = Host()

    def listen():
        while True:
            try:
                kind, text = line.recv()
            except (EOFError, OSError):
                break
            if kind == "quit":
                break
            host.heard.emit(kind, text)
        host.leave.emit()
    host.leave.connect(app.quit)

    path = flora_page.program_file()
    home = os.path.normcase(QUrl.fromLocalFile(path).toLocalFile())

    class Page(QWebEnginePage):
        def acceptNavigationRequest(self, url, kind, main):
            return url.scheme() == "blob" or url.isLocalFile() and os.path.normcase(url.toLocalFile()) == home

        def createWindow(self, kind):
            return None

    profile = QWebEngineProfile()                       # nothing is stored
    page = Page(profile)
    for a, on in (("WebGLEnabled", True), ("LocalContentCanAccessRemoteUrls", False), ("LocalContentCanAccessFileUrls", True)):
        page.settings().setAttribute(getattr(QWebEngineSettings.WebAttribute, a), on)
    lib = QFile(":/qtwebchannel/qwebchannel.js")
    lib.open(QIODevice.OpenModeFlag.ReadOnly)
    script = QWebEngineScript()
    script.setSourceCode(bytes(lib.readAll()).decode("utf-8") + BRIDGE)
    script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
    script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
    page.scripts().insert(script)
    channel = QWebChannel(page)
    channel.registerObject("host", host)
    page.setWebChannel(channel)
    page.renderProcessTerminated.connect(lambda *a: app.quit())
    view = QWebEngineView()
    view.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)      # laid out and alive, but never on the screen
    view.resize(QSize(1500, 1100))
    view.setPage(page)
    view.show()
    page.load(QUrl.fromLocalFile(path))
    threading.Thread(target=listen, daemon=True).start()
    app.exec()
    view.setPage(None)
    os._exit(0)


if __name__ == "__main__":
    serve()
