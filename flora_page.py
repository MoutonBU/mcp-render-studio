"""MOT Flora, the tree modeller, as a page of the program. It runs from the installed files, with no web browser and no internet.

The drawing surface is Qt's own WebEngine, built into this program and run on the graphics card. Trees, textures and meshes are kept in
~/MOT_Studio_Render/flora on this computer. Naming a species from a photo is the only thing that leaves it, and only when it is ticked."""
import base64
import json
import os
import sys

import second_card

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QThread, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QGuiApplication
from PySide6.QtWidgets import QFileDialog, QLabel, QPushButton, QVBoxLayout, QWidget

# the last two: the page has a window of its own on Windows, and Chromium must not think that it is covered and stop drawing it for a moment
GPU_FLAGS = ("--ignore-gpu-blocklist", "--enable-gpu-rasterization", "--force_high_performance_gpu",
             "--disable-features=CalculateNativeWinOcclusion", "--disable-backgrounding-occluded-windows")
BRIDGE = """
(function(){
  var n=0,wait={};
  window.MOT_HOST=new Promise(function(ok){
    new QWebChannel(qt.webChannelTransport,function(c){
      var h=c.objects.host;
      h.answered.connect(function(id,good,text){var w=wait[id];delete wait[id];if(w)(good?w[0]:w[1])(good?text:new Error(text))});
      var back={};h.piece.connect(function(id,text){(back[id]=back[id]||[]).push(text)});
      h.denoised.connect(function(id,good,text){var w=wait[id],p=back[id]||[];delete wait[id];delete back[id];if(!w)return;if(!good){w[1](new Error(text));return}
        var s=atob(p.join('')),a=new Uint8Array(s.length);for(var i=0;i<s.length;i++)a[i]=s.charCodeAt(i);w[0](a)});
      function b64(a){return new Promise(function(y){var r=new FileReader();r.onload=function(){y(r.result.split(',')[1]||'')};r.readAsDataURL(new Blob([a]))})}
      function denoise(w,tall,color,albedo,normal){return Promise.all([b64(color),b64(albedo),b64(normal)]).then(function(l){return new Promise(function(y,no){
        var id=++n;wait[id]=[y,no];l.forEach(function(t,k){for(var i=0;i<t.length;i+=3e6)h.put(id,k,t.slice(i,i+3e6))});h.denoise(id,w,tall)})})}
      var got=[],api={scenePick:function(){h.scene_pick()},sceneLink:function(w){h.scene_link(w)},toForge:function(name,bytes){return b64(bytes).then(function(t){for(var i=0;i<t.length;i+=3e6)h.keep(t.slice(i,i+3e6));h.to_forge(name)})},toWork:function(name,bytes){return b64(bytes).then(function(t){for(var i=0;i<t.length;i+=3e6)h.keep(t.slice(i,i+3e6));h.to_work(name)})},toPics:function(run,name,bytes){return b64(bytes).then(function(t){return new Promise(function(y,no){for(var i=0;i<t.length;i+=3e6)h.keep(t.slice(i,i+3e6));h.to_pics(run,name,function(p){if(p.charAt(0)==='!')no(new Error(p.slice(1)));else y(p)})})})}};
      h.scene_piece.connect(function(t){if(t==='')got=[];else got.push(t)});
      h.scene_ready.connect(function(name,link){var l=got;got=[];var n=0,u=l.map(function(t){var s=atob(t),a=new Uint8Array(s.length);for(var i=0;i<s.length;i++)a[i]=s.charCodeAt(i);n+=a.length;return a}),o=new Uint8Array(n),k=0;u.forEach(function(a){o.set(a,k);k+=a.length});if(api.onScene)api.onScene(name,o,link)});
      api.fab=function(what,arg){h.fab(what,String(arg||''))};h.fab_got.connect(function(t){if(api.onFab)api.onFab(JSON.parse(t))});h.fab_state.connect(function(t){if(api.onFabState)api.onFabState(JSON.parse(t))});h.fab_say.connect(function(t){if(api.onFabSay)api.onFabSay(t)});
      h.scene_say.connect(function(t){if(api.onSceneSay)api.onSceneSay(t)});
      var part=[];h.second_piece.connect(function(t){part.push(t)});h.second_said.connect(function(kind,text){var p=part,a=null;part=[];if(p.length){var s=atob(p.join(''));a=new Uint8Array(s.length);for(var i=0;i<s.length;i++)a[i]=s.charCodeAt(i)}if(api.onSecond)api.onSecond(kind,JSON.parse(text),a)});
      api.cards=function(){return new Promise(function(y){h.cards(y)})};
      h.has_second(function(two){if(two)api.second=function(kind,o){h.second(kind,JSON.stringify(o))};h.optix(function(can){h.writer(function(name){ok(Object.assign(api,{writer:name,optix:can,denoise:denoise,ask:function(q,jpeg){return new Promise(function(y,no){var id=++n;wait[id]=[y,no];h.ask(id,q,jpeg)})}}))})})});
    });
  });
})();
"""


def program_file():
    base = getattr(sys, "_MEIPASS", None)
    here = os.path.dirname(os.path.abspath(__file__))
    for folder in (base, here):
        if folder and os.path.isfile(os.path.join(folder, "MOT-Flora.html")):
            return os.path.join(folder, "MOT-Flora.html")
    return ""


def save_picture(folder, run, name, text):
    """One file of "Test and make pictures". Returns its path, or ! and the reason."""
    def clean(t):
        return "".join(c for c in t if c.isalnum() or c in "._- ").strip(". ")
    try:
        folder = os.path.join(folder, "pictures", clean(run) or "run")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, clean(name) or "picture.jpg")
        with open(path, "wb") as f:
            for t in text:
                f.write(base64.b64decode(t))
        return path
    except (OSError, ValueError) as e:
        return "!%s" % e


def program_version():
    try:
        with open(os.path.join(getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__)), "version.txt"), encoding="utf-8") as f:
            return f.read().strip() or "1"
    except OSError:
        return "1"


def gpu_flags():
    """Use the graphics card. This has to be set before the first WebEngine page exists."""
    have = os.environ.get("QTWEBENGINE_CHROMIUM_FLAGS", "").split()
    os.environ["QTWEBENGINE_CHROMIUM_FLAGS"] = " ".join(have + [f for f in GPU_FLAGS if f not in have])


def writer():
    """The writing model that can look at a photo: (key, label), or None when no key is saved."""
    try:
        import cloud_llm
        for p in ("anthropic", "comfy", "openrouter", "openai", "gemini"):
            if cloud_llm.api_key(p):
                return cloud_llm.PREFIX + p, cloud_llm.PROVIDERS[p]["short"]
    except Exception:
        pass
    return None


class _Ask(QThread):
    done = Signal(int, bool, str)

    def __init__(self, parent, n, key, question, picture):
        super().__init__(parent)
        self.n, self.key, self.question, self.picture = n, key, question, picture

    def run(self):
        try:
            import cloud_llm
            text = cloud_llm.chat(self.key, "You are a botanist. Answer with one JSON object and nothing else.", self.question, max_tokens=1500, images=[self.picture])
            self.done.emit(self.n, True, str(text))
        except Exception as e:
            self.done.emit(self.n, False, str(e))


class _Clean(QThread):
    """One path-traced picture through the OptiX denoiser of the graphics driver."""
    done = Signal(int, bool, str)
    piece = Signal(int, str)

    def __init__(self, parent, helper, n, w, h, parts):
        super().__init__(parent)
        self.helper, self.n, self.w, self.h, self.parts = helper, n, w, h, parts

    def run(self):
        try:
            text = base64.b64encode(self.helper.run(self.w, self.h, *[base64.b64decode("".join(p)) for p in self.parts])).decode()
            for i in range(0, len(text), 3000000):
                self.piece.emit(self.n, text[i:i + 3000000])
            self.done.emit(self.n, True, "")
        except Exception as e:
            self.done.emit(self.n, False, str(e))


SCENE_TYPES = "Models (*.usd *.usda *.usdc *.usdz *.abc *.fbx *.obj *.glb *.gltf *.stl *.ply *.blend)"


class SceneLink(QObject):
    """Brings a model into MOT Flora as one GLB: a file from Houdini, Blender or Maya, or the scene of the MOT Forge window.
    It keeps watching, so every save in Houdini and every change in MOT Forge comes through by itself. The reading is done by the
    3D engine of MOT Forge, in a process of its own, so Forge can carry on meanwhile."""
    piece = Signal(str)
    ready = Signal(str, str)
    say = Signal(str)
    PIECE = 3000000                       # three bytes are four characters, so a piece can be read by itself

    def __init__(self, parent, folder):
        super().__init__(parent)
        self.folder, self.what, self.seen, self.sent, self.busy, self.engine, self.quiet = folder, "", None, None, False, None, False
        self.timer = QTimer(self)
        self.timer.setInterval(700)
        self.timer.timeout.connect(self._look)
        self.rest = QTimer(self)
        self.rest.setSingleShot(True)
        self.rest.setInterval(120000)
        self.rest.timeout.connect(self._sleep)

    def _eng(self):
        if self.engine is None:
            import forge_engine
            import look
            self.engine = forge_engine.Engine(getattr(look, "SETTINGS", None) or {})
        return self.engine

    def follow(self, what):
        self.what, self.seen, self.sent, self.quiet = what, None, None, False
        if what:
            self.timer.start()
            self._look()
        else:
            self.timer.stop()

    def _forge(self):
        import forge_window
        return forge_window._WIN[0] if forge_window._WIN and forge_window._WIN[0].isVisible() else None

    def _state(self):
        """What the linked scene looks like now: anything that differs after a change."""
        if self.what != "forge":
            try:
                st = os.stat(self.what)
                return (st.st_mtime_ns, st.st_size) if st.st_size else None
            except OSError:
                return None                              # Houdini is replacing the file just now
        w = self._forge()
        if w is None:
            return None
        specs, _ = w._scene_parts(False)
        for sp in specs:
            if sp.get("src"):
                try:
                    sp["mtime"] = os.path.getmtime(sp["src"])
                except OSError:
                    pass
        self.specs = specs
        return hash(json.dumps(specs, sort_keys=True, default=str))

    def _look(self):
        if self.busy or not self.what:
            return
        try:
            now = self._state()
        except Exception:
            return                                       # a shape is half made; look again in a moment
        still, self.seen = now == self.seen, now
        if now is None or now == self.sent or not (still or self.sent is None and self.what != "forge"):
            return
        if self.what == "forge" and not any(s.get("visible", True) for s in self.specs):
            if not self.quiet:
                self.quiet = True
                self.say.emit("MOT Forge is linked. Make or import a shape there and it appears here.")
            return
        self.quiet, self.sent = False, now
        self._read()

    def _read(self):
        what, out = self.what, os.path.join(self.folder, "scene.glb")
        if what.lower().endswith(".glb"):
            self._send(what, what)
            return
        eng = self._eng()
        if not eng.available():
            self.say.emit("This needs the 3D engine, which comes with the full installer. A GLB file works without it.")
            self.follow("")
            return
        os.makedirs(self.folder, exist_ok=True)
        self.busy = True
        self.rest.stop()
        self.say.emit("Reading %s" % ("the scene of MOT Forge" if what == "forge" else os.path.basename(what)))
        msg = {"cmd": "scene_glb", "specs": self.specs, "path": out} if what == "forge" else {"cmd": "convert", "src": what, "path": out}
        eng.request(msg, lambda r: self._made(r, what, out), key="scene")

    def _made(self, r, what, out):
        self.busy = False
        self.rest.start()
        if what != self.what:
            return
        if not r.get("ok"):
            self.say.emit("That model could not be read. %s" % str(r.get("error", "")).split(": ", 1)[-1])
            return
        self._send(out, what)

    def _send(self, path, what):
        try:
            with open(path, "rb") as f:
                self.piece.emit("")
                while True:
                    b = f.read(self.PIECE)
                    if not b:
                        break
                    self.piece.emit(base64.b64encode(b).decode())
        except OSError as e:
            self.say.emit("That model could not be read. %s" % e)
            return
        self.ready.emit("MOT Forge" if what == "forge" else os.path.basename(what), what)

    def _sleep(self):
        if self.engine is not None and not self.busy:
            self.engine.stop()                           # gives its memory back; the next change starts it again

    def stop(self):
        self.timer.stop()
        self.rest.stop()
        if self.engine is not None:
            self.engine.stop()


class Host(QObject):
    """What the page may ask of the program: which writing model there is, one question about one photo, a denoised picture, and a scene from outside."""
    answered = Signal(int, bool, str)
    denoised = Signal(int, bool, str)
    piece = Signal(int, str)
    scene_piece = Signal(str)
    scene_ready = Signal(str, str)
    scene_say = Signal(str)
    second_piece = Signal(str)
    second_said = Signal(str, str)
    _heard = Signal(str, str, bytes)
    fab_got = Signal(str)
    fab_state = Signal(str)
    fab_say = Signal(str)
    _fab_in = Signal(object)

    def __init__(self, parent):
        super().__init__(parent)
        self.jobs, self.pictures = set(), {}
        import optix_denoise
        self.optix_tool, self.helper = optix_denoise, optix_denoise.Helper()
        self.link = SceneLink(self, os.path.join(parent.data_dir, "scene"))
        self.link.piece.connect(self.scene_piece)
        self.link.ready.connect(self.scene_ready)
        self.link.say.connect(self.scene_say)
        self.kept = []
        self.other, self.scene, self.held = None, 0, None
        self.shelf = None                                 # Megascans, made when the page asks for it the first time
        self.rest = QTimer(self)                          # five quiet minutes: the second card gets its memory back
        self.rest.setSingleShot(True)
        self.rest.timeout.connect(self.second_stop)

    # ---- Megascans from Fab
    def _shelf(self):
        if self.shelf is None:
            import fab_link
            folder = os.path.join(self.parent().data_dir, "megascans")
            self.shelf = fab_link.Link(os.path.join(folder, "files"), self._fab_in.emit, self.fab_say.emit, program_version())
            self.fab_file, self.fab_keep = os.path.join(folder, "list.json"), {"on": False, "watch": False, "list": []}
            try:
                with open(self.fab_file, encoding="utf-8") as f:
                    self.fab_keep.update(json.load(f))
            except (OSError, ValueError):
                pass
            self._fab_in.connect(self._fab_arrived)
            if self.fab_keep["on"]:
                self.shelf.start()
            self.shelf.watch(self.fab_keep["watch"])
        return self.shelf

    def _fab_page(self, a):
        """an asset with addresses the page can read"""
        url = lambda p: QUrl.fromLocalFile(p).toString(QUrl.ComponentFormattingOption.FullyEncoded)
        return dict(a, maps=[dict(m, url=url(m["path"])) for m in a["maps"]], meshes=[{"name": os.path.basename(p), "url": url(p)} for p in a["meshes"]])

    def _fab_tell(self):
        s, k = self._shelf(), self.fab_keep
        here = [a for a in k["list"] if any(os.path.isfile(m["path"]) for m in a["maps"]) or any(os.path.isfile(p) for p in a["meshes"])]
        self.fab_state.emit(json.dumps({"on": bool(k["on"]), "watch": bool(k["watch"]), "ports": s.ports, "list": [self._fab_page(a) for a in here]}))

    def _fab_write(self):
        try:
            os.makedirs(os.path.dirname(self.fab_file), exist_ok=True)
            with open(self.fab_file + ".new", "w", encoding="utf-8") as f:
                json.dump(self.fab_keep, f)
            os.replace(self.fab_file + ".new", self.fab_file)
        except OSError:
            pass

    @Slot(object)
    def _fab_arrived(self, a):
        first = [m["path"] for m in a["maps"]] + a["meshes"]
        self.fab_keep["list"] = ([a] + [b for b in self.fab_keep["list"] if [m["path"] for m in b["maps"]] + b["meshes"] != first])[:80]
        self._fab_write()
        self._fab_tell()
        self.fab_got.emit(json.dumps(self._fab_page(a)))

    @Slot(str, str)
    def fab(self, what, arg):
        s, page = self._shelf(), self.parent()
        if what == "on":
            self.fab_keep["on"] = bool(s.start())
            if not self.fab_keep["on"]:
                self.fab_say.emit("The ports of Fab are in use by another program. Close it and try again.")
        elif what == "off":
            s.stop()
            self.fab_keep["on"] = False
            s.watch(self.fab_keep["watch"])
        elif what in ("watch", "unwatch"):
            self.fab_keep["watch"] = what == "watch"
            s.watch(what == "watch")
        elif what == "del":
            self.fab_keep["list"] = [a for a in self.fab_keep["list"] if a["id"] != arg]      # only off the list; the files stay
        elif what == "web":
            from PySide6.QtGui import QDesktopServices
            from urllib.parse import quote
            page_at = "https://www.fab.com/search?q=%s&seller=Quixel%%20Megascans" % quote(arg[:80]) if arg else "https://www.fab.com/sellers/Quixel%20Megascans"
            QDesktopServices.openUrl(QUrl(page_at, QUrl.ParsingMode.StrictMode))
            return
        elif what in ("zip", "folder"):
            start = page._folder(kind="megascans_from")
            if what == "zip":
                path, _ = QFileDialog.getOpenFileName(page, "Open a Megascans zip", start, "Zip files (*.zip)")
            else:
                path = QFileDialog.getExistingDirectory(page, "Open the folder of a Megascans asset", start)
            if path:
                page._folder(os.path.dirname(path), "megascans_from")
                s.open(path)
            return
        if what != "state":
            self._fab_write()
        self._fab_tell()

    @Slot()
    def scene_pick(self):
        page = self.parent()
        path, _ = QFileDialog.getOpenFileName(page, "Import a scene into MOT Flora", page._folder(kind="scene"), SCENE_TYPES)
        if path:
            page._folder(os.path.dirname(path), "scene")
            self.link.follow(path)

    @Slot(str)
    def scene_link(self, what):
        """follow the MOT Forge window, or a file again after the program was closed, or nothing"""
        if what == "forge":
            if self.link._forge() is None:
                try:
                    import forge_window
                    forge_window.open_forge(self.parent().window())
                except Exception as e:
                    self.scene_say.emit("MOT Forge could not be opened. %s" % e)
                    return
        elif what and not os.path.isfile(what):
            self.scene_say.emit("%s is not there any more, so the link is off." % os.path.basename(what))
            return
        self.link.follow(what)

    @Slot(str)
    def keep(self, text):
        self.kept.append(text)

    def _write(self, name):
        text, self.kept = self.kept, []
        safe = "".join(c for c in name if c.isalnum() or c in "._- ").strip(". ") or "scene.glb"
        folder = os.path.join(self.parent().data_dir, "sent")
        os.makedirs(folder, exist_ok=True)
        stem, ext = os.path.splitext(safe)
        path, n = os.path.join(folder, safe), 1
        while os.path.exists(path):
            n += 1
            path = os.path.join(folder, "%s_%d%s" % (stem, n, ext))
        with open(path, "wb") as f:
            for t in text:
                f.write(base64.b64decode(t))
        return path

    @Slot(str, str, result=str)
    def to_pics(self, run, name):
        """a picture or the report of "Test and make pictures", in a folder of its own per run. Returns the path, or ! and the reason"""
        text, self.kept = self.kept, []
        return save_picture(self.parent().data_dir, run, name, text)

    @Slot(result=bool)
    def has_second(self):
        return second_card.other() is not None

    @Slot(result=str)
    def cards(self):
        return second_card.busy()

    @Slot(str, str)
    def second(self, kind, text):
        """to MOT Flora on the second graphics card"""
        self.rest.start(300000)
        if kind == "start":
            if self.other is None:
                self.other = second_card.Second(self.parent().data_dir, lambda k, t, d: self._heard.emit(k, t, d))
                self._heard.connect(self._hear)
            self.other.start()
        elif self.other is not None:
            if kind == "go":                              # the picture waits until the file with the scene is written
                o = json.loads(text)
                path = os.path.join(self.parent().data_dir, "second", "mot2-scene-%d.bin" % o["id"])
                if o["id"] != self.scene:
                    self.held = (kind, text)
                    return
                o["file"] = QUrl.fromLocalFile(path).toString()
                text = json.dumps(o)
            elif kind in ("stop", "rest"):
                self.held = None
            self.other.say(kind, text)

    def scene_written(self, n):
        self.scene, held, self.held = n, self.held, None
        if held:
            self.second(*held)

    @Slot(str, str, bytes)
    def _hear(self, kind, text, data):
        self.rest.start(300000)
        t = base64.b64encode(data).decode()
        for i in range(0, len(t), 3000000):
            self.second_piece.emit(t[i:i + 3000000])
        self.second_said.emit(kind, text)

    def second_stop(self):
        if self.other is not None:
            self.other.stop()

    @Slot(str)
    def to_forge(self, name):
        try:
            import forge_window
            path = self._write(name)
            forge_window.open_forge(self.parent().window())._place_usd(path)
            self.scene_say.emit("%s is in MOT Forge." % os.path.splitext(name)[0])
        except Exception as e:
            self.scene_say.emit("It could not be sent to MOT Forge. %s" % e)

    @Slot(str)
    def to_work(self, name):
        try:
            path = self._write(name)
            if self.parent().place is None:
                raise RuntimeError("The Workspace is not open.")
            self.parent().place(path)
            self.scene_say.emit("%s is in the Workspace." % os.path.splitext(name)[0])
        except Exception as e:
            self.scene_say.emit("It could not be sent to the Workspace. %s" % e)

    @Slot(result=bool)
    def optix(self):
        return bool(self.optix_tool.library() and self.optix_tool.command())

    @Slot(int, int, str)
    def put(self, n, part, text):
        if 0 <= part < 3:
            if n not in self.pictures and len(self.pictures) > 2:
                self.pictures.clear()
            self.pictures.setdefault(n, ([], [], []))[part].append(text)

    @Slot(int, int, int)
    def denoise(self, n, w, h):
        job = _Clean(self, self.helper, n, w, h, self.pictures.pop(n, ([], [], [])))
        self.jobs.add(job)
        job.piece.connect(self.piece)
        job.done.connect(self.denoised)
        job.finished.connect(lambda j=job: self.jobs.discard(j))
        job.start()

    @Slot(result=str)
    def writer(self):
        w = writer()
        return w[1] if w else ""

    @Slot(int, str, str)
    def ask(self, n, question, jpeg):
        w = writer()
        if not w:
            self.answered.emit(n, False, "No key is saved.")
            return
        try:
            job = _Ask(self, n, w[0], question, base64.b64decode(jpeg))
        except ValueError as e:
            self.answered.emit(n, False, str(e))
            return
        self.jobs.add(job)
        job.done.connect(self.answered)
        job.finished.connect(lambda j=job: self.jobs.discard(j))
        job.start()


class FloraPage(QWidget):
    """An empty page until it is opened the first time, so the program starts as fast as before."""

    def __init__(self, data_dir, toast=None, parent=None, place=None):
        super().__init__(parent)
        self.setObjectName("floraPage")
        self.place = place                               # puts a picture or a model file on the Workspace
        self.data_dir, self.toast = os.path.join(data_dir, "flora"), toast or (lambda text: None)
        self.view = self.web = self.profile = self.top = None
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(0)
        self.note = QLabel()
        self.note.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.note.setWordWrap(True)
        self.again = QPushButton("Open MOT Flora again")
        self.again.clicked.connect(self.restart)
        self.lay.addWidget(self.note, 1)
        self.lay.addWidget(self.again, 0, Qt.AlignmentFlag.AlignHCenter)
        self.note.hide()
        self.again.hide()

    def open(self):
        if self.view is None:
            try:
                self._build()
            except Exception as e:
                self._say("MOT Flora could not start: %s\nInstall the full MOT Studio Render package to repair it." % e)
        if self.view is not None:
            self.view.setFocus()

    def _say(self, text, again=False):
        self.note.setText(text)
        self.note.show()
        self.again.setVisible(again)

    def _build(self):
        path = program_file()
        if not path:
            raise RuntimeError("MOT-Flora.html is missing.")
        gpu_flags()
        from PySide6.QtWebChannel import QWebChannel
        from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineScript, QWebEngineSettings
        from PySide6.QtWebEngineWidgets import QWebEngineView
        from PySide6.QtCore import QFile, QIODevice

        home = os.path.normcase(QUrl.fromLocalFile(path).toLocalFile())

        class Page(QWebEnginePage):
            def acceptNavigationRequest(self, url, kind, main):
                return url.scheme() == "blob" or url.isLocalFile() and os.path.normcase(url.toLocalFile()) == home     # nothing else ever opens here

            def createWindow(self, kind):
                return None

        os.makedirs(self.data_dir, exist_ok=True)
        self.profile = QWebEngineProfile("MOTFlora", self)
        self.profile.setPersistentStoragePath(os.path.join(self.data_dir, "data"))
        self.profile.setCachePath(os.path.join(self.data_dir, "cache"))
        self.profile.downloadRequested.connect(self._save)
        self.web = Page(self.profile, self)
        self.web.setBackgroundColor(QColor("#0e1113"))      # white by default, which shows as a flash when a frame comes late
        opt, attr = self.web.settings(), QWebEngineSettings.WebAttribute
        opt.setAttribute(attr.WebGLEnabled, True)
        opt.setAttribute(attr.Accelerated2dCanvasEnabled, True)
        opt.setAttribute(attr.LocalContentCanAccessRemoteUrls, False)
        opt.setAttribute(attr.ShowScrollBars, True)
        lib = QFile(":/qtwebchannel/qwebchannel.js")
        if lib.open(QIODevice.OpenModeFlag.ReadOnly):
            script = QWebEngineScript()
            script.setName("mot-host")
            script.setSourceCode(bytes(lib.readAll()).decode("utf-8") + BRIDGE)
            script.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
            script.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
            self.web.scripts().insert(script)
            self.host = Host(self)
            self.channel = QWebChannel(self)
            self.channel.registerObject("host", self.host)
            self.web.setWebChannel(self.channel)
        self.web.renderProcessTerminated.connect(self._stopped)
        self.view = QWebEngineView(self)
        self.view.setStyleSheet("background:#0e1113")
        self.view.setPage(self.web)
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self._attach()
        self.note.hide()
        self.again.hide()
        self.web.load(QUrl.fromLocalFile(path))

    def _attach(self):
        """Windows cannot mix Direct3D (this page) and OpenGL (the Workspace canvas) in one window: the page stays black. There the page
        gets a frameless window of its own that belongs to the program's window and is kept exactly over this tab."""
        self.lost, self.live = False, True
        if QGuiApplication.platformName() != "windows":
            self.lay.insertWidget(0, self.view, 1)
            return
        self.top = self.window()
        self.view.setParent(self.top, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.NoDropShadowWindowHint)
        self.top.installEventFilter(self)
        self._place()

    def _place(self):
        """Keeps the page over the tab. On other tabs it is parked outside the screen and paused, not hidden: a hidden page can come back black."""
        if self.view is None or self.top is None or self.lost:
            return
        here = self.isVisible() and self.top.isVisible()
        if self.top.isMinimized():
            here = False                                  # Windows takes the page down and up together with the program's window
        box = QRect(self.mapToGlobal(QPoint(0, 0)), self.size()) if here else QRect(QPoint(-20000, -20000), self.view.size())
        if self.view.geometry() != box:
            self.view.setGeometry(box)
        if not self.view.isVisible() and here:
            self.view.show()
        if here != self.live:
            self.live = here
            self.web.runJavaScript("window.__still=%d" % (not here))

    def eventFilter(self, who, e):
        if who is self.top and e.type() in (QEvent.Type.Move, QEvent.Type.Resize, QEvent.Type.Show, QEvent.Type.Hide, QEvent.Type.WindowStateChange):
            self._place()
            QTimer.singleShot(0, self._place)
        return super().eventFilter(who, e)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._place()

    def moveEvent(self, e):
        super().moveEvent(e)
        self._place()

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(0, self._place)

    def hideEvent(self, e):
        super().hideEvent(e)
        self._place()

    def _save(self, item):
        name = item.downloadFileName()
        if name.startswith("mot2-scene-") and name.endswith(".bin") and name[11:-4].isdigit():        # for the second graphics card, not for the user
            folder = os.path.join(self.data_dir, "second")
            os.makedirs(folder, exist_ok=True)
            for old in os.listdir(folder):
                try:
                    os.remove(os.path.join(folder, old))
                except OSError:
                    pass
            item.setDownloadDirectory(folder)
            item.setDownloadFileName(name)
            item.stateChanged.connect(lambda s, n=int(name[11:-4]): self.host.scene_written(n) if s == type(item).DownloadState.DownloadCompleted else None)
            item.accept()
            return
        start = self._folder()
        path, _ = QFileDialog.getSaveFileName(self, "Save from MOT Flora", os.path.join(start, item.downloadFileName()))
        if not path:
            item.cancel()
            return
        self._folder(os.path.dirname(path))
        item.setDownloadDirectory(os.path.dirname(path))
        item.setDownloadFileName(os.path.basename(path))

        def state(s, item=item, path=path):
            kind = type(item).DownloadState
            if s == kind.DownloadCompleted:
                self.toast("Saved %s" % path)
            elif s == kind.DownloadInterrupted:
                self.toast("Could not save %s: %s" % (os.path.basename(path), item.interruptReasonString()))
        item.stateChanged.connect(state)
        item.accept()

    def _folder(self, new=None, kind=""):
        """Remembers the folder of the last save, and of the last scene that was opened."""
        f = os.path.join(self.data_dir, (kind or "folder") + ".json")
        try:
            if new:
                with open(f, "w", encoding="utf-8") as h:
                    json.dump(new, h)
                return new
            with open(f, encoding="utf-8") as h:
                old = json.load(h)
            if os.path.isdir(old):
                return old
        except (OSError, ValueError):
            pass
        return os.path.join(os.path.expanduser("~"), "Documents")

    def _stopped(self, how, code):
        self.lost = True
        try:
            with open(os.path.join(os.path.dirname(self.data_dir.rstrip("\\/")), "program_crash.log"), "a", encoding="utf-8") as f:
                f.write("MOT Flora's page stopped: %s, code %s\n" % (how, code))
        except OSError:
            pass
        self.view.hide()
        self._say("MOT Flora stopped, most likely because the graphics card ran out of memory. Your last settings are kept.", True)

    def restart(self):
        self.note.hide()
        self.again.hide()
        self.lost = False
        self.view.show()
        self._place()
        self.web.triggerAction(self.web.WebAction.Reload)

    def shutdown(self):
        """The page has to go before its profile, or its storage may not be written."""
        if self.view is not None:
            if getattr(self, "host", None):
                for job in list(self.host.jobs):
                    job.wait(3000)
                self.host.helper.stop()
                self.host.second_stop()
                self.host.link.stop()
                if self.host.shelf is not None:
                    self.host.shelf.stop()
            if self.top is not None:
                self.top.removeEventFilter(self)
            self.view.setPage(None)
            self.view.deleteLater()
            self.web.deleteLater()
            self.view = self.web = None
