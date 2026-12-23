"""MOT Flora, the tree modeller, as a page of the program. It runs from the installed files, with no web browser and no internet.

The drawing surface is Qt's own WebEngine, built into this program and run on the graphics card. Trees, textures and meshes are kept in
~/MOT_Studio_Render/flora on this computer. Naming a species from a photo is the only thing that leaves it, and only when it is ticked."""
import base64
import json
import os
import sys

from PySide6.QtCore import QEvent, QObject, QPoint, QRect, QThread, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFileDialog, QLabel, QPushButton, QVBoxLayout, QWidget

GPU_FLAGS = ("--ignore-gpu-blocklist", "--enable-gpu-rasterization", "--force_high_performance_gpu")
BRIDGE = """
(function(){
  var n=0,wait={};
  window.MOT_HOST=new Promise(function(ok){
    new QWebChannel(qt.webChannelTransport,function(c){
      var h=c.objects.host;
      h.answered.connect(function(id,good,text){var w=wait[id];delete wait[id];if(w)(good?w[0]:w[1])(good?text:new Error(text))});
      h.writer(function(name){ok({writer:name,ask:function(q,jpeg){return new Promise(function(y,no){var id=++n;wait[id]=[y,no];h.ask(id,q,jpeg)})}})});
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


class Host(QObject):
    """What the page may ask of the program: which writing model there is, and one question about one photo."""
    answered = Signal(int, bool, str)

    def __init__(self, parent):
        super().__init__(parent)
        self.jobs = set()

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

    def __init__(self, data_dir, toast=None, parent=None):
        super().__init__(parent)
        self.setObjectName("floraPage")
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

    def _folder(self, new=None):
        """Remembers the folder of the last save."""
        f = os.path.join(self.data_dir, "folder.json")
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
            if self.top is not None:
                self.top.removeEventFilter(self)
            self.view.setPage(None)
            self.view.deleteLater()
            self.web.deleteLater()
            self.view = self.web = None
