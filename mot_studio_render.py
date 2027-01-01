"""MOT Studio Render: an ArchiCAD screenshot + markup -> an AI picture, through ComfyUI (local models) or the Comfy account (cloud models such as Seedream 5.5).
Same look, logo, installer and update system as the MCP Practice Suite."""
import glob
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QProcess, QSize, Qt, QThread, QTimer, QUrl, QVariantAnimation, Signal
from PySide6.QtGui import QAction, QColor, QDesktopServices, QFont, QIcon, QImage, QImageReader, QKeySequence, QPixmap
from PySide6.QtWidgets import (QApplication, QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFrame, QGridLayout, QGroupBox, QMenu, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit, QProgressDialog, QPushButton, QScrollArea,
                               QSizePolicy, QSpinBox, QStackedWidget, QToolButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

import brands
import look
import secrets_store
import update_core as UC
import workflow_templates as WT
import video_workflows as VW
import cloud_catalog
import cloud_client
from comfy_client import ComfyClient, ComfyError, fill_workflow, is_cloud_workflow, needs_image
from markup_canvas import MarkupCanvas
from node_canvas import NodeCanvas

APP_NAME = "MOT Studio Render"
FROZEN = UC.FROZEN
DATA_DIR = UC._user_data_dir()
CATALOG_FILE = os.path.join(DATA_DIR, "cloud_models.json")
cloud_catalog.load_learned(os.path.join(DATA_DIR, "url_only_models_v2.json"))
try:
    cloud_catalog.apply(cloud_catalog.load(CATALOG_FILE))        # the models found the last time, ready at start-up
except Exception:
    pass
def _profile():
    """Start a second copy with its own sign-in and settings:  MOT_Studio_Render.exe --profile test"""
    a = sys.argv
    for i, x in enumerate(a):
        if x == "--profile" and i + 1 < len(a):
            return re.sub(r"[^A-Za-z0-9_-]", "", a[i + 1])[:20]
        if x.startswith("--profile="):
            return re.sub(r"[^A-Za-z0-9_-]", "", x.split("=", 1)[1])[:20]
    return ""


PROFILE = _profile()
_SFX = ("_" + PROFILE) if PROFILE else ""
SETTINGS_PATH = os.path.join(DATA_DIR, "settings%s.json" % _SFX)
USER_WF_DIR = os.path.join(DATA_DIR, "workflows")
EXTRA_PATHS_FILE = os.path.join(DATA_DIR, "extra_model_paths.yaml")
OUT_DIR = os.path.join(os.path.expanduser("~"), "Pictures", "MOT Studio Render")
SETTINGS = {}
look.SETTINGS = SETTINGS
UC.SETTINGS = SETTINGS


def load_settings():
    try:
        with open(SETTINGS_PATH, encoding="utf-8") as f:
            SETTINGS.update(json.load(f))
    except Exception:
        pass


def save_settings():
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(SETTINGS, f, indent=1)
    except Exception:
        pass


def lq(css):
    """A style sheet written for the dark look, in the current look."""
    return look.light_qss(css) if look.light() else look.theme_qss(css)


def final_qss():
    base = look.STUDIO_QSS + look.design_qss() + look.density_qss()                 # the colours and the button shape are separate choices
    q = look.light_qss(base) if look.light() else look.theme_qss(base)
    if look.graphite():
        q += look.GRAPHITE_QSS
    return q.replace("@TICK@", look._tick_png()).replace("@UP@", look._arrow_png(True)).replace("@DOWN@", look._arrow_png(False))


def apply_look(app):
    look.mode_palette(app)
    app.setStyleSheet(final_qss())


def qimage_png(img):
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba.data())


def gpu_info():
    """(name, video memory in MB) of the first NVIDIA card, or None."""
    try:
        flags = 0x08000000 if sys.platform == "win32" else 0
        out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=6, creationflags=flags).stdout
        name, mem = [x.strip() for x in out.strip().split("\n")[0].split(",")]
        return name, int(mem)
    except Exception:
        return None


def ago(ts):
    s = max(0, time.time() - ts)
    if s < 90:
        return "just now"
    for n, u in ((86400, "day"), (3600, "hour"), (60, "minute")):
        if s >= n:
            k = int(s // n)
            return "%d %s%s ago" % (k, u, "" if k == 1 else "s")
    return "just now"


# ---------------------------------------------------------------- workflows
def list_workflows():
    out = [{"id": "r:" + mid, "name": n, "wf": None, "router": mid, "builtin": True, "cloud": True, "needs_image": False} for n, mid in cloud_client.MODELS.items()]
    out += [{"id": "b:" + n, "name": n, "wf": wf, "builtin": True} for n, wf in WT.BUILTIN.items()]
    for f in sorted(glob.glob(os.path.join(USER_WF_DIR, "*.json"))):
        try:
            with open(f, encoding="utf-8") as fh:
                wf = json.load(fh)
            out.append({"id": "u:" + os.path.basename(f), "name": os.path.splitext(os.path.basename(f))[0].replace("_", " "), "wf": wf, "builtin": False, "file": f})
        except Exception:
            pass
    for w in out:
        if not w.get("router"):
            w["cloud"], w["needs_image"] = is_cloud_workflow(w["wf"]), needs_image(w["wf"])
            w["video"] = VW.is_video_wf(w["wf"])
    return out


# ---------------------------------------------------------------- ComfyUI process
_COMFY = {"proc": None}


def stop_engine():
    """Stops the engine this program started, helpers included. It starts again by itself on the next local run."""
    import engine_guard
    p = _COMFY.get("proc")
    engine_guard.kill_proc(p)
    _COMFY["proc"] = None
    engine_guard.forget(DATA_DIR)


def restart_engine_later():
    """Stops the engine this program started, so it starts again (and sees new model folders) on the next local video."""
    stop_engine()


def free_gpu(stop=False):
    """Gives the graphics card back: the engine drops its models (stop=False) or is stopped altogether (stop=True). Returns a plain sentence."""
    import engine_guard
    p = _COMFY.get("proc")
    mine = p is not None and p.poll() is None
    url = comfy_target()[0]
    if stop and mine:
        stop_engine()
        return "The local engine is stopped and the graphics card is free. It starts again by itself when a local run needs it."
    if ComfyClient(url).alive():
        return "The engine gave its models back." if engine_guard.free_memory(url) else "The engine did not answer the request to free memory."
    return "The local engine is not running." if not mine else "The engine did not answer."


def engine_idle_tick():
    """About once a minute (off the window thread): an idle engine frees the graphics card, a long-idle one is stopped."""
    import engine_guard
    p = _COMFY.get("proc")
    if p is None or p.poll() is not None:
        return ""
    idle = _COMFY.setdefault("idle", engine_guard.Idle())
    idle.free_min = int(SETTINGS.get("engine_free_min", 1))
    idle.stop_min = int(SETTINGS.get("engine_stop_min", 3))
    busy = ComfyClient(comfy_target()[0])._running()
    act = idle.tick(busy)
    if act == "free":
        engine_guard.free_memory(comfy_target()[0])
    elif act == "stop":
        stop_engine()
    return act


def comfy_target():
    """(url, folder) of the ComfyUI engine to use: the built-in one when it is installed, otherwise the folder set under Cloud account."""
    import engine
    if engine.installed() and not SETTINGS.get("use_own_comfy"):
        return engine.URL, engine.folder()
    return SETTINGS.get("comfy_url", "http://127.0.0.1:8188"), SETTINGS.get("comfy_dir", "")


def _single_gpu_engine(url):
    """True when the engine this program started shows itself only one card although the computer has two and both are wanted (checked once per session)."""
    if _COMFY.get("gpu_checked"):
        return False
    _COMFY["gpu_checked"] = True
    try:
        import engine
        p = _COMFY.get("proc")
        if p is None or p.poll() is not None or not engine.want_both_gpus():
            return False
        import urllib.request
        with urllib.request.urlopen(url.rstrip("/") + "/system_stats", timeout=5) as r:
            devs = json.loads(r.read().decode("utf-8", "replace")).get("devices") or []
        return len([d for d in devs if "cuda" in str(d.get("type", d.get("name", ""))).lower() or "cuda" in str(d.get("name", "")).lower()]) < 2 and len(devs) < 2
    except Exception:
        return False


def ensure_comfy(url, folder):
    """Make sure ComfyUI answers. Starts it from the chosen folder when it is not running. Returns '' or a plain message."""
    import enhance_gpu
    enhance_gpu.release_idle()
    c = ComfyClient(url)
    if _COMFY.get("idle") is not None:
        _COMFY["idle"].touch()                              # a local run is starting: the idle clock starts again
    if c.alive() and _single_gpu_engine(url):
        stop_engine()                                       # started before 'both graphics cards' was possible: it starts again below and sees both
        for _ in range(40):
            if not c.alive():
                break
            time.sleep(0.25)
    if c.alive():
        return ""
    if not folder or not os.path.isdir(folder):
        return "ComfyUI is not running and its folder is not set. Open Models and set the ComfyUI folder under Local models."
    main_dir = folder if os.path.exists(os.path.join(folder, "main.py")) else os.path.join(folder, "ComfyUI")
    py = next((p for p in (os.path.join(folder, "..", "python_embeded", "python.exe"), os.path.join(folder, "python_embeded", "python.exe"),
                           os.path.join(folder, ".venv", "Scripts", "python.exe"), os.path.join(folder, "standalone-env", "python.exe")) if os.path.exists(p)), "python")
    port = re.search(r":(\d+)", url)
    extra = ["--extra-model-paths-config", EXTRA_PATHS_FILE] if os.path.exists(EXTRA_PATHS_FILE) else []
    import engine
    own = engine.installed() and os.path.normpath(folder) == os.path.normpath(engine.folder())
    if own:
        import h3_profiles
        h3_profiles.install_v2(folder)
    base = [py] + (["-s"] if own else []) + ["main.py", "--listen", "127.0.0.1", "--port", port.group(1) if port else "8188", "--disable-auto-launch", "--preview-method", "taesd", "--preview-size", "720"] + extra + (engine.extra_args() if own else [])
    # speed: NVIDIA cards get ComfyUI's fp16 accumulation; if ComfyUI refuses to start with it, it is started again without
    # speed-ups, best first; when the engine will not start with them it is started again with fewer:
    #   fp16 accumulation, Comfy Kitchen INT8 attention (NVIDIA and AMD), Comfy Kitchen Triton kernels (used when Triton is there)
    if shutil.which("nvidia-smi"):
        fast = [["--fast", "fp16_accumulation", "--use-ck-attention", "--enable-triton-backend"], ["--fast", "fp16_accumulation", "--use-ck-attention"], ["--fast", "fp16_accumulation"]]
    elif own and engine.package() == "amd":
        fast = [["--use-ck-attention"]]
    else:
        fast = []
    for opts in fast + [[]]:
        try:
            try:
                logf = open(os.path.join(DATA_DIR, "engine.log"), "w", encoding="utf-8", errors="replace")     # what the engine says, for when something is slow or fails
            except OSError:
                logf = subprocess.DEVNULL
            _COMFY["proc"] = subprocess.Popen(base + opts, cwd=main_dir, creationflags=0x08000000 if sys.platform == "win32" else 0, stdout=logf, stderr=subprocess.STDOUT)
            import engine_guard
            engine_guard.adopt(_COMFY["proc"], DATA_DIR)          # it ends with this program, whatever way that happens
            _COMFY["idle"] = engine_guard.Idle()
        except Exception as ex:
            return "ComfyUI could not be started: %s" % ex
        for _ in range(120):
            time.sleep(1)
            if c.alive():
                return ""
            if _COMFY["proc"].poll() is not None:
                break
        else:
            break
    return "ComfyUI did not start within two minutes. Check the ComfyUI folder."


def _or_check(k):
    import openrouter
    try:
        return openrouter.check_key(k)
    except Exception as ex:
        return str(ex)


from worker_lifetime import StudioThread


class _Bg(StudioThread):
    """Runs a slow call (network, nvidia-smi) off the window thread so clicks never wait."""
    got = Signal(object)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            self.got.emit(self.fn())
        except Exception:
            self.got.emit(None)


class RenderThread(StudioThread):
    progress = Signal(str)
    done = Signal(object, str)          # list of PNG bytes, error text

    credits = None            # what the run cost on the Comfy account (the Router tells us), None when unknown

    def __init__(self, wf, job, parent=None):
        super().__init__(parent)
        self.wf, self.job = wf, job

    def run(self):
        try:
            if self.wf.get("router"):                          # cloud model: just the API key, no ComfyUI
                key = secrets_store.unprotect(SETTINGS.get("key_enc", ""))
                if not key:
                    raise ComfyError("Add your Comfy API key under Cloud account first (it also needs credits on your Comfy account).")
                j = self.job
                imgs = list(j.get("images") or [p for p in (j.get("markup"), ) if p is not None])
                cloud_client.pop_credits()
                import prompt_tools
                from node_canvas import _Work
                _Work._log("Cloud image: preparing request")
                def report(message):
                    # Record phases only, never request contents, credentials or URLs.
                    for prefix in ("Uploading image", "Upload complete", "Cloud response received", "Sending to OpenRouter", "The cloud is slow"):
                        if message.startswith(prefix):
                            _Work._log("Cloud image: " + prefix)
                            break
                    self.progress.emit(message)
                res = cloud_client.generate(key, self.wf["router"], prompt_tools.add_to_prompt(j["prompt"], j.get("negative")), imgs, j["seed"], cloud_client.size_for(j.get("width"), j.get("height")), report, j.get("opts"))
                _Work._log("Cloud image: received %d result(s)" % len(res))
                self.credits = cloud_client.pop_credits()
                self.done.emit(res, "")
                return
            url, folder = comfy_target()
            self.progress.emit("Starting the engine...")
            msg = ensure_comfy(url, folder)
            if msg:
                raise ComfyError(msg)
            key = secrets_store.unprotect(SETTINGS.get("key_enc", ""))
            if self.wf["cloud"] and not key:
                raise ComfyError("This model runs in the cloud. Add your Comfy API key under Cloud account first (it also needs credits on your Comfy account).")
            c = ComfyClient(url)
            stamp = int(time.time() * 1000)
            names = {}
            self.progress.emit("Sending the pictures...")
            for k in ("image", "markup", "mask"):
                if self.job.get(k) is not None:
                    names[k] = c.upload("rs_%d_%s.png" % (stamp, k), self.job[k])
            lo = self.job.get("local") or {}
            wf = fill_workflow(self.wf["wf"], dict(prompt=self.job["prompt"], seed=self.job["seed"], width=self.job["width"], height=self.job["height"], steps=lo.get("steps"), cfg=lo.get("cfg"), **names))
            if self.job.get("negative"):                       # a model with a real negative input gets the words there; otherwise they go into the prompt
                import prompt_tools
                wf, n_neg = prompt_tools.apply_negative(wf, self.job["negative"])
                if not n_neg:
                    wf = fill_workflow(self.wf["wf"], dict(prompt=prompt_tools.add_to_prompt(self.job["prompt"], self.job["negative"]), seed=self.job["seed"], width=self.job["width"], height=self.job["height"], steps=lo.get("steps"), cfg=lo.get("cfg"), **names))
            self.progress.emit("Queued...")
            pid = c.queue(wf, key if self.wf["cloud"] else "")
            imgs = c.wait(pid, lambda s: self.progress.emit("Generating... %ds" % s))
            out = [c.fetch_image(im) for im in imgs]
            if lo.get("refine") and out:
                try:
                    out = [self._detail_pass(c, out[0], stamp)] + out[1:]
                except Exception as ex:                    # keep the first picture if the second pass fails
                    self.progress.emit("Detail pass failed (%s): kept the first picture." % ex)
            self.done.emit(out, "")
        except Exception as ex:
            self.credits = cloud_client.pop_credits()
            self.done.emit([], str(ex))

    def _detail_pass(self, c, first_png, stamp):
        """2x enlarge of the first result (Lanczos), then the same model again at low denoise so it adds fine detail and texture."""
        from comfy_client import refine_workflow, DETAIL_PROMPT
        from PIL import Image
        import io
        wf2 = refine_workflow(self.wf["wf"], 0.35)
        if wf2 is None:
            return first_png
        im = Image.open(io.BytesIO(first_png)).convert("RGB")
        w2, h2 = (im.width * 2) // 16 * 16, (im.height * 2) // 16 * 16
        big = im.resize((w2, h2), Image.LANCZOS)
        buf = io.BytesIO()
        big.save(buf, "PNG")
        name = c.upload("rs_%d_pass1.png" % stamp, buf.getvalue())
        lo = self.job.get("local") or {}
        self.progress.emit("Detail pass...")
        f2 = fill_workflow(wf2, dict(prompt=DETAIL_PROMPT, seed=self.job["seed"], width=w2, height=h2, steps=lo.get("steps"), cfg=lo.get("cfg"), image=name))
        pid = c.queue(f2, "")
        out = c.wait(pid, lambda s: self.progress.emit("Detail pass... %ds" % s))
        return c.fetch_image(out[0])


# ---------------------------------------------------------------- main window
class MainWindow(QMainWindow):
    adm_ready = Signal()
    def __init__(self):
        super().__init__()
        self.setWindowTitle("MOT Studio")
        self.setWindowIcon(look.app_icon())
        self.setObjectName("rsMain")
        self._icons = []            # (label, name, colour, size) re-drawn when the look changes
        self._sheets = []           # (widget, dark css) re-applied when the look changes
        self._update_ready = False
        self._gh_new = None
        self._gh_busy = False
        self._thread = None
        self._nodes_loaded = False
        self._set_workflows()
        self.base_path = ""

        self.sheet(self, "QMainWindow#rsMain{background:#0d0d0c;}")
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        import projects
        self.projects = projects.Projects(DATA_DIR, _SFX)
        self.dprojects = projects.Projects(DATA_DIR, _SFX, "director")          # the Director's Cut has its own project folders
        self.studio_header = self._build_header()
        root.addWidget(self.studio_header)
        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.side = self._build_sidebar()
        root.addWidget(self.side)
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        root.addLayout(body, 1)
        self.update_btn = QPushButton()
        self.update_btn.setProperty("accent", True)
        self.update_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.update_btn.clicked.connect(self.update_now)
        self.update_btn.hide()
        root.addWidget(self.update_btn)

        self.home_page = self._build_home()
        self.render_page = self._build_render()
        self.models_page = self._build_models()
        self.account_page = self._build_account()
        self.gallery_page = self._build_gallery()
        self.nodes_page = self._build_nodes()
        self.director_page = self._build_director()
        for p in (self.home_page, self.render_page, self.models_page, self.account_page, self.gallery_page, self.nodes_page, self.director_page):
            self.stack.addWidget(p)
        self._build_menu()
        self._build_statusbar()
        self.refresh_workflows()
        self.refresh_recent()
        QTimer.singleShot(2500, lambda: self.catalog_refresh(False))
        self.flora_link = None
        QTimer.singleShot(5000, self._link_flora)
        self.show_page(self.home_page)
        self.refresh_status()
        if SETTINGS.get("text_size", "normal") != "normal":
            self._apply_text_size()

    # ---------- small helpers
    def _dp(self, lay, l, t, r, b):
        """Sets a layout's margins and remembers them, so the Density choice can scale every page together."""
        if not hasattr(self, "_dens"):
            self._dens = []
        self._dens.append((lay, (l, t, r, b)))
        s = look.dscale()
        lay.setContentsMargins(int(l * s), int(t * s), int(r * s), int(b * s))

    def _apply_density(self):
        s = look.dscale()
        for lay, (l, t, r, b) in getattr(self, "_dens", []):
            try:
                lay.setContentsMargins(int(l * s), int(t * s), int(r * s), int(b * s))
            except RuntimeError:
                pass

    def sheet(self, w, css):
        self._sheets.append((w, css))
        w.setStyleSheet(lq(css))

    def icon_label(self, name, col, size, box=None):
        lab = QLabel()
        lab.setPixmap(look.icon_pixmap(name, col, size, 4))
        lab.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lab.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        if box:
            lab.setFixedSize(box, box)
        self._icons.append((lab, name, col, size))
        return lab

    def page(self, title):
        w = QWidget()
        w.setObjectName("studioPage")
        v = QVBoxLayout(w)
        self._dp(v, 24, 18, 24, 18)
        v.setSpacing(16)
        top = QHBoxLayout()
        bb = QPushButton("\u2039  Back")
        bb.setCursor(Qt.CursorShape.PointingHandCursor)
        bb.clicked.connect(lambda: self.show_page(self.home_page))
        top.addWidget(bb)
        top.addWidget(QLabel("<span style='font-size:20px; font-weight:700;'>%s</span>" % title))
        top.addStretch(1)
        v.addLayout(top)
        return w, v

    def show_page(self, p):
        prev = self.stack.currentWidget()
        self.stack.setCurrentWidget(p)
        self._workspace_visibility()
        if prev is not p:
            self._fade_in(p)
        compact = p is not self.home_page
        if compact != getattr(self, "_compact", None) or not getattr(self, "_hdr_done", False):
            self._compact = compact
            self._style_header()
            self._hdr_done = True
        if getattr(self, "_nav", None):
            self._style_sidebar()
            self.sb_page.setText(next((n for n, _i, a in self.NAV if getattr(self, a, None) is p), ""))
        self.section_lab.setText(("Forge" if SETTINGS.get("suite_tab") == "forge" else "Studio AI")
                                 if p is self.home_page else "Director’s Cut" if p is self.director_page else self.sb_page.text())
        if p is self.render_page:
            self._wf_hint()
        if p is self.gallery_page:
            self.refresh_gallery()
        if p is self.models_page:
            self.refresh_comfy_state()
        if p is self.nodes_page and not self._nodes_loaded:
            self._nodes_loaded = True
            self.nodes.load()
        if p is self.director_page:
            self._director_open()
        elif prev is self.director_page:
            self.desk.detach()
            self.director.save()
        if p is self.home_page:
            self.refresh_recent()

    def group(self, title):
        g = QGroupBox(title)
        g.setObjectName("xaGroup")
        v = QVBoxLayout(g)
        v.setContentsMargins(16, 12, 16, 12)
        v.setSpacing(8)
        return g, v

    # ---------- sidebar and status bar
    NAV = (("Home", "home", "home_page"), ("Workspace", "board", "nodes_page"), ("Render", "image", "render_page"),
           ("Models", "cube", "models_page"), ("Gallery", "layers", "gallery_page"), ("Director", "film", "director_page"), ("Account", "user", "account_page"))

    def _build_sidebar(self):
        f = QFrame()
        f.setObjectName("rsSide")
        f.setFixedHeight(42)
        v = QHBoxLayout(f)
        v.setContentsMargins(10, 1, 10, 1)
        v.setSpacing(6)
        self._nav = []
        grp = QButtonGroup(f)
        grp.setExclusive(True)
        for label, icon, attr in self.NAV:
            b = QToolButton()
            b.setText(label)
            b.setCheckable(True)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setToolTip(label)
            b.setFixedHeight(38)
            b.clicked.connect(lambda _=False, a=attr: self.show_page(getattr(self, a)))
            grp.addButton(b)
            v.addWidget(b)
            self._nav.append((b, icon, attr))
        for title, fn in (("Forge", self.open_forge), ("360°", self._nav_panorama)):
            tool = QToolButton()
            tool.setText(title)
            tool.setFixedHeight(38)
            tool.setCursor(Qt.CursorShape.PointingHandCursor)
            tool.clicked.connect(lambda checked=False, action=fn: action())
            v.addWidget(tool)
        v.addStretch(1)
        self.sheet(f, "QFrame#rsSide{background:#141517;border-bottom:1px solid #34363c;}"
                      "QToolButton{background:transparent;border:0;border-bottom:2px solid transparent;color:#c7cbd1;font-size:12px;font-weight:600;padding:4px 8px;}"
                      "QToolButton:hover{background:#292b30;color:#eceef0;}"
                      "QToolButton:checked{border-bottom:2px solid #e5bd70;color:#e5bd70;}")
        return f

    def _nav_panorama(self):
        import pano_ui
        self.show_page(self.nodes_page)
        pano_ui.show(self.nodes)

    def _style_sidebar(self):
        cur = self.stack.currentWidget()
        light = look.light()
        for b, icon, attr in self._nav:
            if getattr(b, "_icon_light", None) != light:             # the icons are drawn once per look, not on every page change
                b.setIcon(look.make_icon(icon, "#b8bec6" if not light else "#4a525c", 24))
                b.setIconSize(QSize(16, 16))
                b._icon_light = light
            on = cur is getattr(self, attr, None)
            if b.isChecked() != on:
                b.setChecked(on)

    def _build_statusbar(self):
        sb = self.statusBar()
        sb.setSizeGripEnabled(False)
        self.sb_page = QLabel("")
        self.sb_job = QLabel("")
        self.sb_cost = QLabel("")
        self.sb_cloud = QLabel("")
        self.sb_proj = QPushButton("")
        self.sb_proj.setFlat(True)
        self.sb_proj.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sb_proj.setToolTip("The current project. Click to switch, start a new one or see what each has cost.")
        self.sb_proj.clicked.connect(self.projects_dialog)
        self.sheet(self.sb_proj, "QPushButton{background:transparent;border:none;color:#cdb675;padding:0 10px;font-weight:700;min-height:0;}QPushButton:hover{color:#eceef0;}")
        self._refresh_project()
        for lab in (self.sb_page, self.sb_job):
            sb.addWidget(lab)
        sb.addWidget(QLabel(""), 1)
        for lab in (self.sb_proj, self.sb_cost, self.sb_cloud):
            sb.addPermanentWidget(lab)
        self.sheet(sb, "QStatusBar{background:#0a0a09;border-top:1px solid #2a2721;color:#b8bec6;} QStatusBar QLabel{color:#b8bec6;padding:0 10px;font-size:11px;}")
        self._style_sidebar()

    def _fade_in(self, w):
        """No fade between pages any more: a fade makes the whole page (the workspace with all its pictures) render into a picture on every frame, which was a big part of the slow page switching."""
        return
        try:
            from PySide6.QtWidgets import QGraphicsOpacityEffect
            from PySide6.QtCore import QPropertyAnimation
            fx = QGraphicsOpacityEffect(w)
            fx.setOpacity(0.0)
            w.setGraphicsEffect(fx)
            an = QPropertyAnimation(fx, b"opacity", w)
            an.setDuration(160)
            an.setStartValue(0.0)
            an.setEndValue(1.0)
            an.finished.connect(lambda w=w: w.setGraphicsEffect(None))
            self._page_anim = an
            an.start()
        except Exception:
            pass

    def toast(self, text, ms=3600):
        """A small message that fades in at the bottom and out again by itself, in place of a box you have to close."""
        from PySide6.QtWidgets import QGraphicsOpacityEffect
        from PySide6.QtCore import QPropertyAnimation
        t = getattr(self, "_toast", None)
        if t is None:
            t = QLabel(self)
            t.setWordWrap(True)
            t.setAlignment(Qt.AlignmentFlag.AlignCenter)
            t.setMaximumWidth(620)
            t.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            self._toast = t
            self._toast_fx = QGraphicsOpacityEffect(t)
            t.setGraphicsEffect(self._toast_fx)
            self._toast_anim = QPropertyAnimation(self._toast_fx, b"opacity", self)
            self._toast_timer = QTimer(self)
            self._toast_timer.setSingleShot(True)
            self._toast_timer.timeout.connect(self._toast_out)
        t.setStyleSheet(lq("QLabel{background:#1e1c18;border:1px solid #b39a55;border-radius:12px;color:#eceef0;padding:10px 18px;font-size:13px;font-weight:600;}"))
        t.setText(text)
        t.adjustSize()
        t.move(max(8, (self.width() - t.width()) // 2), self.height() - t.height() - 56)
        t.show()
        t.raise_()
        self._toast_anim.stop()
        self._toast_anim.setDuration(180)
        self._toast_anim.setStartValue(self._toast_fx.opacity())
        self._toast_anim.setEndValue(1.0)
        self._toast_anim.start()
        self._toast_timer.start(ms)

    def _toast_out(self):
        self._toast_anim.stop()
        self._toast_anim.setDuration(450)
        self._toast_anim.setStartValue(self._toast_fx.opacity())
        self._toast_anim.setEndValue(0.0)
        self._toast_anim.start()

    def set_job(self, text="", node=None):
        if getattr(self, "sb_job", None) is None:
            return
        self._job_text = text or ""
        if text:
            if node is not None and node is not getattr(self, "_job_node", None):
                self._job_t0 = time.time()
            elif getattr(self, "_job_t0", None) is None:
                self._job_t0 = time.time()
            self._job_node = node if node is not None else getattr(self, "_job_node", None)
            if getattr(self, "_job_timer", None) is None:
                self._job_timer = QTimer(self)
                self._job_timer.timeout.connect(self._job_tick)
            if not self._job_timer.isActive():
                self._job_timer.start(1000)
        else:
            self._job_t0, self._job_node = None, None
            if getattr(self, "_job_timer", None) is not None:
                self._job_timer.stop()
        self._job_tick()

    def _job_tick(self):
        t = getattr(self, "_job_text", "")
        if not t:
            self.sb_job.setText("")
            self.sb_job.setToolTip("")
            return
        sec = int(time.time() - (getattr(self, "_job_t0", None) or time.time()))
        self.sb_job.setText("\u25cf  %s   %d:%02d" % (t, sec // 60, sec % 60))
        tip = ""
        nd = getattr(self, "_job_node", None)
        try:
            hist = nd.status.stage_history() if nd is not None else []
            tip = "\n".join("%d. %s  (%d s)" % (i + 1, nm, round(s_)) for i, (nm, s_) in enumerate(hist))
        except Exception:
            tip = ""
        self.sb_job.setToolTip(("Stages so far:\n" + tip) if tip else "")

    def set_cost(self, text=""):
        if getattr(self, "sb_cost", None) is not None:
            self.sb_cost.setText(text or "")

    def _build_header(self):
        h = QFrame()
        h.setObjectName("studioHeader")
        lay = QHBoxLayout(h)
        lay.setContentsMargins(16, 8, 16, 8)
        lay.setSpacing(9)
        self.logo_lab = QLabel()
        lay.addWidget(self.logo_lab)
        self.title_lab = QLabel("MOT")
        self.title_lab.setStyleSheet("font-family:'Arial Black', Arial; font-size:21px; font-weight:900; letter-spacing:-1px; padding-right:14px; border-right:1px solid #42464c;")
        lay.addWidget(self.title_lab)
        self.section_lab = QLabel("Studio AI")
        self.section_lab.setStyleSheet("font-size:16px; font-weight:700; padding:0 10px 0 5px;")
        lay.addWidget(self.section_lab)
        self._hdr = h
        self.mode_btn = QPushButton()
        self.mode_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.mode_btn.clicked.connect(self.pick_look)
        self.mode_btn.setToolTip("Change the look of the whole program")
        self.sheet(self.mode_btn, "QPushButton{background:#151412;border:1px solid #3a352b;border-radius:6px;padding:5px 14px;}")
        lay.addWidget(self.mode_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        self.goto_btn = QPushButton("  Search…   Ctrl+K")
        self.goto_btn.setToolTip("Jump to a page or run a common action")
        self.goto_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.goto_btn.clicked.connect(self.quick_menu)
        self.sheet(self.goto_btn, "QPushButton{background:#151412;border:1px solid #3a352b;border-radius:6px;padding:5px 10px;color:#b8bec6;}QPushButton:hover{border:1px solid #b39a55;color:#eceef0;}")
        lay.addWidget(self.goto_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        from PySide6.QtGui import QShortcut, QKeySequence
        QShortcut(QKeySequence("Ctrl+K"), self, activated=self.quick_menu)
        lay.addStretch(1)
        self.or_bal = QPushButton("")
        self.or_bal.setCursor(Qt.CursorShape.PointingHandCursor)
        self.or_bal.setToolTip("Credit left on your OpenRouter account. Click to refresh.")
        self.or_bal.clicked.connect(lambda: self.refresh_balance())
        self.or_bal.hide()
        lay.addWidget(self.or_bal, 0, Qt.AlignmentFlag.AlignVCenter)
        self.bal = QPushButton("")
        self.bal.setCursor(Qt.CursorShape.PointingHandCursor)
        self.bal.setToolTip("Credits left on your Comfy account. Click to refresh.")
        self.bal.clicked.connect(lambda: self.refresh_balance())
        self.bal.hide()
        lay.addWidget(self.bal, 0, Qt.AlignmentFlag.AlignVCenter)
        import download_manager
        self.dl_btn = QPushButton("")
        self.dl_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.dl_btn.setToolTip("Downloads running in the background. Click to see them.")
        self.sheet(self.dl_btn, "QPushButton{background:#1e1c18;border:1px solid #b39a55;border-radius:14px;color:#e0cf94;font-weight:600;padding:5px 14px;}")
        self.dl_btn.clicked.connect(download_manager.show_active)
        self.dl_btn.hide()
        lay.addWidget(self.dl_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        download_manager.hub.changed.connect(lambda t: (self.dl_btn.setText("\u2193  " + t), self.dl_btn.setVisible(bool(t))))
        self.users_btn = QPushButton("Users")
        self.users_btn.setToolTip("Who may use MOT Studio Render (administrator only)")
        self.users_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.users_btn.hide()
        self.users_btn.clicked.connect(lambda: __import__("account").UsersDialog(self).exec())
        lay.addWidget(self.users_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        self.models_btn = QPushButton("New models")
        self.models_btn.setToolTip("Check for new AI cloud models: asks the Comfy cloud which picture and video models your key can use now and adds any new ones to every model list in the tool.")
        self.models_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.models_btn.clicked.connect(lambda: self.catalog_refresh(manual=True))
        lay.addWidget(self.models_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        self.out_btn = QPushButton("Sign out")
        self.out_btn.setToolTip("Signed in as " + (SETTINGS.get("acct_email") or "-"))
        self.out_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.out_btn.clicked.connect(self.sign_out)
        lay.addWidget(self.out_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        _th = __import__("threading")

        self._adm_n = -1
        self.adm_ready.connect(self._adm_show)

        def _adm():
            import account
            try:
                u = account.fresh_token()
                account.remember(u)
                n = sum(1 for x in account.admin_call(u["token"]) if x["status"] == "pending")
            except Exception:
                return
            self._adm_n = n
            self.adm_ready.emit()
        _th.Thread(target=_adm, daemon=True).start()
        self._bal_t = QTimer(self)
        self._bal_t.setSingleShot(True)
        self._bal_t.timeout.connect(self._balance_now)
        self._bal_every = QTimer(self)
        self._bal_every.timeout.connect(self._balance_now)
        self._bal_every.start(60000)
        self._idle_every = QTimer(self)                     # an idle local engine gives the graphics card back
        self._idle_every.timeout.connect(self._engine_idle)
        self._idle_every.start(20000)
        self.pill = QPushButton()
        self.pill.setCursor(Qt.CursorShape.PointingHandCursor)
        self.pill.clicked.connect(lambda: self.show_page(self.account_page))
        lay.addWidget(self.pill, 0, Qt.AlignmentFlag.AlignVCenter)
        self._style_header()
        return h

    def _style_header(self):
        compact = getattr(self, "_compact", False)          # inside a tool the header shrinks, as in the Practice Suite
        self.logo_lab.setPixmap(look.logo_pixmap().scaledToHeight(29 if compact else 32, Qt.TransformationMode.SmoothTransformation))
        self.title_lab.setVisible(True)
        self.mode_btn.setIcon(look.make_icon("sun", "#eceef0", 16))
        self.mode_btn.setText("  " + look.THEMES[look.look_key()][0])

    def _build_menu(self):
        mb = self.menuBar()
        fm = mb.addMenu("File")
        for txt, fn in (("Workspace (nodes)", lambda: self.show_page(self.nodes_page)), ("New render", self.new_render), ("Open image...", self.open_image), ("Open the renders folder", self.open_outputs), (None, None), ("Exit", self.close)):
            if txt is None:
                fm.addSeparator()
                continue
            a = QAction(txt, self)
            a.triggered.connect(lambda _=False, f=fn: f())
            fm.addAction(a)
        a = QAction("Projects...", self)
        a.triggered.connect(lambda _=False: self.projects_dialog())
        fm.insertAction(fm.actions()[0], a)
        mm = mb.addMenu("Models")
        for txt, fn in (("Models and workflows...", lambda: self.show_page(self.models_page)), ("Import ComfyUI workflow...", self.import_workflow),
                        ("Cloud account...", lambda: self.show_page(self.account_page)), ("Refresh cloud models", lambda: self.catalog_refresh(True))):
            a = QAction(txt, self)
            a.triggered.connect(lambda _=False, f=fn: f())
            mm.addAction(a)
        hm = mb.addMenu("Help")
        import ux_pack
        for txt, fn in (("Guided start", lambda: ux_pack.show_guided(self.nodes)), ("What's new", lambda: ux_pack.show_whats_new(self.nodes, None, 3)),
                        ("Keyboard shortcuts", lambda: ux_pack.show_shortcuts(self.nodes)), ("Send a report...", lambda: ux_pack.show_report(self.nodes)), (None, None),
                        ("Check for updates", self.gh_settings), ("Version", self.show_version)):
            if txt is None:
                hm.addSeparator()
                continue
            a = QAction(txt, self)
            a.triggered.connect(lambda _=False, f=fn: f())
            hm.addAction(a)
        # the Windows menu strip goes away: File, Models and Help sit in the header instead (the window keeps its normal title bar, so snapping and resizing work as usual)
        mb.setVisible(False)
        lay = self._hdr.layout()
        for i, (nm, mn) in enumerate((("File", fm), ("Models", mm), ("Help", hm))):
            b = QPushButton(nm)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFlat(True)
            b.clicked.connect(lambda _=False, b=b, mn=mn: mn.exec(b.mapToGlobal(b.rect().bottomLeft())))
            self.sheet(b, "QPushButton{background:transparent;border:none;border-bottom:2px solid transparent;border-radius:0;padding:5px 8px;color:#b8bec6;}"
                          "QPushButton:hover{color:#eceef0;border-bottom:2px solid #b39a55;background:transparent;}")
            lay.insertWidget(i, b, 0, Qt.AlignmentFlag.AlignTop)

    # ---------- home
    def _tile(self, title, sub, ico, col, target):
        b = QPushButton()
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        b.setMinimumSize(225, 146)
        b.setToolTip("Open " + title + "\n" + sub)
        self.sheet(b, "QPushButton{background:#151412;border:1px solid #2a2721;border-radius:9px;} QPushButton:hover{background:#1e1c18;border-color:#b39a55;}")
        layout = QVBoxLayout(b)
        layout.setContentsMargins(19, 16, 19, 16)
        layout.setSpacing(6)
        top = QHBoxLayout()
        top.addWidget(self.icon_label(ico, "#b39a55", 28, 32))
        top.addStretch()
        arrow = QLabel("↗")
        self.sheet(arrow, "font-size:18px;color:#9aa0a8;")
        top.addWidget(arrow)
        layout.addLayout(top)
        layout.addStretch()
        heading = QLabel(title)
        heading.setStyleSheet("font-size:18px;font-weight:650;")
        layout.addWidget(heading)
        lab = QLabel(sub)
        lab.setWordWrap(True)
        self.sheet(lab, "font-size:12px;color:#b0b6be;")
        layout.addWidget(lab)
        for widget in b.findChildren(QLabel):
            widget.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        b.clicked.connect(lambda _=False: self.show_page(target))
        return b

    def _suite_tabs(self):
        """MOT Studio suite: two programs side by side. MOT Studio AI is everything that was here (workspace, render, models, cloud, director's cut, gallery); MOT Forge is the 3D program."""
        row = QHBoxLayout()
        row.setSpacing(12)
        self.suite_btns = {}
        for key, title, sub in (("ai", "MOT Studio AI", "Workspace, Render, Models, Cloud, Director's Cut, Gallery"), ("forge", "MOT Forge", "3D modelling: shapes, nodes and USD")):
            b = QPushButton("%s\n%s" % (title, sub))
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setMinimumHeight(64)
            self.sheet(b, "QPushButton{text-align:left;padding:8px 18px;border-radius:7px;border:1px solid #2a2721;background:#121110;color:#b8bec6;font-size:12px;}"
                            "QPushButton:hover{background:#1e1c18;color:#eceef0;}QPushButton:checked{background:#2a2721;border:1px solid #c9b36e;color:#e0cf94;font-weight:700;}")
            b.clicked.connect(lambda _=False, k=key: self._suite_set(k, True))
            self.suite_btns[key] = b
            row.addWidget(b, 1)
        return row

    def _suite_set(self, key, user):
        key = key if key in ("ai", "forge") else "ai"
        SETTINGS["suite_tab"] = key
        self.section_lab.setText("Forge" if key == "forge" else "Studio AI")
        for k, b in self.suite_btns.items():
            b.setChecked(k == key)
        self.suite_stack.setCurrentIndex(0 if key == "ai" else 1)
        if user:
            try:
                save_settings()
            except Exception:
                pass
            if key == "forge":
                self.open_forge()

    def open_forge(self):
        try:
            import forge_window
            forge_window.open_forge(self)
        except Exception as e:
            self.toast("MOT Forge could not open: %s" % e)

    def _forge_panel(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 8, 0, 0)
        h.setSpacing(28)
        lg = QLabel()
        try:
            import forge_window
            lp = forge_window.logo_path()
            if lp:
                lg.setPixmap(QPixmap(lp).scaledToHeight(150, Qt.TransformationMode.SmoothTransformation))
        except Exception:
            pass
        lg.setAlignment(Qt.AlignmentFlag.AlignTop)
        lg.setFixedWidth(140)
        lg.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        h.addWidget(lg, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        col = QVBoxLayout()
        col.setSpacing(10)
        t = QLabel("MOT Forge")
        self.sheet(t, "font-size:24px;font-weight:700;color:#eceef0;")
        col.addWidget(t)
        d = QLabel("The 3D program of MOT Studio. Build shapes, move and change them in four views, and grow them with nodes and USD assets. "
                   "It opens in its own window so you have the whole screen.<br><br>"
                   "<b>Now:</b> shapes, four views, move / rotate / scale, size and colour.<br>"
                   "<b>Coming:</b> modifiers, procedural nodes, USD library, lights and rendering.")
        d.setWordWrap(True)
        d.setStyleSheet("color:#b8bec6;font-size:13px;")
        d.setMinimumWidth(460)
        d.setMaximumWidth(560)
        col.addWidget(d)
        b = QPushButton("Open MOT Forge")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setMinimumHeight(44)
        b.setMaximumWidth(260)
        self.sheet(b, "QPushButton{background:#c9b36e;color:#1b1710;border:0;border-radius:7px;font-weight:700;font-size:14px;}QPushButton:hover{background:#e0cf94;}")
        b.clicked.connect(lambda _=False: self.open_forge())
        col.addWidget(b)
        col.addStretch(1)
        h.addLayout(col)
        h.addStretch(1)
        return w

    def _build_home(self):
        w = QWidget()
        outer = QVBoxLayout(w)
        outer.setContentsMargins(0, 0, 0, 0)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.Shape.NoFrame)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sa.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        outer.addWidget(sa)
        inner = QWidget()
        sa.setWidget(inner)
        v = QVBoxLayout(inner)
        self._dp(v, 36, 24, 36, 24)
        v.setSpacing(16)
        v.addLayout(self._suite_tabs())
        self.suite_stack = QStackedWidget()
        v.addWidget(self.suite_stack, 1)
        ai = QWidget()
        av = QVBoxLayout(ai)
        av.setContentsMargins(0, 0, 0, 0)
        av.setSpacing(16)
        self.suite_stack.addWidget(ai)
        self.suite_stack.addWidget(self._forge_panel())
        self._suite_set(SETTINGS.get("suite_tab", "ai"), False)
        v = av
        import studio_start
        studio_start.home(self,v)
        g = QGridLayout()
        g.setSpacing(12)
        import studio_assets
        import pano_ui
        tiles = (("Workspace", "Connect images, generators and edits on a node canvas.", "plan", "#c9b36e", lambda: self.show_page(self.nodes_page)),
                 ("Render", "Mark up an Archicad view and generate a finished render.", "image", "#b39a55", lambda: self.show_page(self.render_page)),
                 ("Models", "Manage local models, GPU settings and ComfyUI workflows.", "layers", "#cdb675", lambda: self.show_page(self.models_page)),
                 ("Cloud account", "Manage providers, API keys and credit balances.", "globe", "#e0cf94", lambda: self.show_page(self.account_page)),
                 ("Gallery", "Browse saved renders and reuse your favourite images.", "folder", "#9a8446", lambda: self.show_page(self.gallery_page)),
                 ("3D Model", "Create a model from a reference image or text.", "layers", "#a7cc8d", lambda: studio_assets.show(self,True)),
                 ("Audio", "Generate voice, music and sound effects.", "sound", "#a7cc8d", lambda: studio_assets.show(self)),
                 ("Director's Cut", "Generate shots, review takes and edit your timeline.", "film", "#d8c27a", lambda: self.show_page(self.director_page)))
        for i, (t, s, ic, col, tgt) in enumerate(tiles):
            b = self._tile(t, s, ic, col, None)
            b.clicked.disconnect()
            b.clicked.connect(lambda _=False, f=tgt: f())
            g.addWidget(b, i // 4, i % 4)
        for k in (0, 1):
            g.setRowStretch(k, 1)
            g.setColumnStretch(k, 1)
        g.setColumnStretch(2, 1)
        g.setColumnStretch(3, 1)
        v.addLayout(g, 1)
        rh = QHBoxLayout()
        rh.addWidget(QLabel("<span style='font-size:15px; font-weight:700;'>Jump back in</span>"))
        rh.addStretch(1)
        for txt, fn in (("MOT 360 Studio",lambda:pano_ui.show(self.nodes)),("New render", self.new_render), ("Open an image...", self.open_image)):
            rb = QPushButton(txt)
            rb.setCursor(Qt.CursorShape.PointingHandCursor)
            rb.clicked.connect(lambda _=False, f=fn: f())
            rh.addWidget(rb)
        v.addLayout(rh)
        self.recent_grid = QGridLayout()
        self.recent_grid.setSpacing(16)
        v.addLayout(self.recent_grid)
        v.addStretch(1)
        return w

    def refresh_recent(self):
        import studio_start
        studio_start.refresh(self)
        while self.recent_grid.count():
            it = self.recent_grid.takeAt(0)
            wd = it.widget()
            if wd is not None:
                wd.hide()
                wd.setParent(None)
                wd.deleteLater()
        items = [r for r in SETTINGS.get("recent", []) if os.path.exists(r.get("path", ""))][:8]
        if not items:
            lab = QLabel("Nothing yet. Your renders will appear here.")
            lab.setStyleSheet("color:#858b94;")
            self.recent_grid.addWidget(lab, 0, 0)
            return
        for i, r in enumerate(items):
            b = QPushButton()
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setMinimumHeight(110)
            self.sheet(b, "QPushButton{background:#151412;border:1px solid #2a2721;border-left:3px solid #b39a55;border-radius:12px;text-align:left;padding:0;}"
                          "QPushButton:hover{border:1px solid #b39a55;border-left:3px solid #b39a55;}")
            hl = QHBoxLayout(b)
            self._dp(hl, 16, 12, 16, 12)
            th = QLabel()
            th.setFixedSize(84, 84)
            th.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            pm = QPixmap(r["path"]).scaled(84, 84, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            th.setPixmap(pm)
            th.setAlignment(Qt.AlignmentFlag.AlignCenter)
            hl.addWidget(th)
            tx = QLabel("<b style='font-size:14px'>%s</b><br><span style='color:#8a9099'>Made %s</span><br><span style='color:#8a9099'>%s</span>" % (
                os.path.basename(r["path"]), ago(r.get("when", 0)), r.get("wf", "")))
            tx.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
            tx.setWordWrap(True)
            hl.addWidget(tx, 1)
            b.clicked.connect(lambda _=False, p=r["path"]: self.load_path(p))
            self.recent_grid.addWidget(b, i // 4, i % 4)
        for c in range(4):
            self.recent_grid.setColumnStretch(c, 1)

    # ---------- render page
    def _build_render(self):
        w = QWidget()
        h = QHBoxLayout(w)
        self._dp(h, 16, 12, 16, 12)
        h.setSpacing(12)
        # tools
        tools = QWidget()
        tools.setFixedWidth(150)
        tv = QVBoxLayout(tools)
        tv.setContentsMargins(0, 0, 0, 0)
        tv.setSpacing(6)
        back = QPushButton("\u2039  Back")
        back.clicked.connect(lambda: self.show_page(self.home_page))
        tv.addWidget(back)
        self.tool_group = QButtonGroup(self)
        self.tool_group.setExclusive(True)
        for key, txt, ico, tip in (("brush", "Mask brush", "layers", "Paint the area the AI may change"), ("pen", "Pen", "edit", "Freehand line"), ("arrow", "Arrow", "north", "Arrow"),
                                   ("box", "Box", "plan", "Rectangle"), ("text", "Note", "clipboard", "Click on the picture to place a note")):
            b = QPushButton(txt)
            b.setIcon(look.make_icon(ico, "#eceef0", 16))
            b.setCheckable(True)
            b.setToolTip(tip)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setProperty("tool", key)
            self.sheet(b, "QPushButton:checked{background:#2a2518;border:1px solid #b39a55;color:#eceef0;}")
            self.tool_group.addButton(b)
            tv.addWidget(b)
            if key == "brush":
                b.setChecked(True)
        self.tool_group.buttonClicked.connect(lambda b: setattr(self.canvas, "tool", b.property("tool")))
        tv.addSpacing(6)
        tv.addWidget(QLabel("Size"))
        self.size_sp = QSpinBox()
        self.size_sp.setRange(2, 120)
        self.size_sp.setValue(24)
        self.size_sp.valueChanged.connect(lambda v: setattr(self.canvas, "size", v))
        tv.addWidget(self.size_sp)
        self.color_cb = QComboBox()
        for name, hx in (("Red", "#ff3b30"), ("Yellow", "#ffd60a"), ("Green", "#34c759"), ("Blue", "#0a84ff"), ("White", "#ffffff"), ("Black", "#000000")):
            self.color_cb.addItem(name, hx)
        self.color_cb.currentIndexChanged.connect(lambda _: setattr(self.canvas, "color", QColor(self.color_cb.currentData())))
        tv.addWidget(QLabel("Colour"))
        tv.addWidget(self.color_cb)
        tv.addSpacing(6)
        for txt, fn in (("Undo", lambda: self.canvas.undo()), ("Clear mask", lambda: self.canvas.clear_mask()), ("Clear markup", lambda: self.canvas.clear_markup()),
                        ("Open image...", self.open_image), ("Paste (Ctrl+V)", lambda: self.canvas.paste_image())):
            b = QPushButton(txt)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, f=fn: f())
            tv.addWidget(b)
        tv.addStretch(1)
        h.addWidget(tools)
        # canvas
        self.canvas = MarkupCanvas()
        self.canvas.imageDropped.connect(self.set_base_image)
        h.addWidget(self.canvas, 1)
        # right panel
        panel = QWidget()
        panel.setFixedWidth(350)
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(0, 0, 0, 0)
        pv.setSpacing(12)
        g1, l1 = self.group("Model")
        self.wf_cb = QComboBox()
        self.wf_cb.currentIndexChanged.connect(self._wf_hint)
        l1.addWidget(self.wf_cb)
        self.wf_hint = QLabel()
        self.wf_hint.setWordWrap(True)
        self.wf_hint.setObjectName("xaSub")
        l1.addWidget(self.wf_hint)
        pv.addWidget(g1)
        g2, l2 = self.group("What to make")
        self.preset_cb = QComboBox()
        self.preset_cb.addItems(list(WT.PRESETS))
        self.preset_cb.currentTextChanged.connect(lambda t: self.prompt.setPlainText(WT.PRESETS.get(t, "")))
        l2.addWidget(self.preset_cb)
        self.prompt = QPlainTextEdit()
        self.prompt.setPlainText(WT.PRESETS["Photoreal exterior"])
        self.prompt.setMinimumHeight(130)
        l2.addWidget(self.prompt)
        sr = QHBoxLayout()
        sr.addWidget(QLabel("Seed"))
        self.seed_sp = QSpinBox()
        self.seed_sp.setRange(-1, 2147483647)
        self.seed_sp.setValue(-1)
        self.seed_sp.setToolTip("-1 = a new random one each time")
        sr.addWidget(self.seed_sp)
        l2.addLayout(sr)
        self.use_mask = QCheckBox("Only change the painted (mask) area")
        self.use_mask.setToolTip("Paint with the red brush: only that part is replaced by what you write; the rest of the picture stays exactly as it is.")
        self.use_mask.setChecked(True)
        l2.addWidget(self.use_mask)
        self.refine_cb = QCheckBox("Detail pass (2x bigger, adds fine texture)")
        self.refine_cb.setToolTip("Local models only: makes the picture, enlarges it 2x, then a light second pass adds fine detail and texture. Takes about twice as long and needs more video memory.")
        l2.addWidget(self.refine_cb)
        pv.addWidget(g2)
        self.gen_btn = QPushButton("Generate")
        self.gen_btn.setProperty("accent", True)
        self.gen_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.gen_btn.clicked.connect(self.generate)
        pv.addWidget(self.gen_btn)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setObjectName("xaSub")
        pv.addWidget(self.status)
        g3, l3 = self.group("Results")
        self.results = QListWidget()
        self.results.setViewMode(QListWidget.ViewMode.IconMode)
        self.results.setIconSize(QSize(150, 110))
        self.results.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.results.setMovement(QListWidget.Movement.Static)
        self.results.itemDoubleClicked.connect(lambda it: self.load_path(it.data(Qt.ItemDataRole.UserRole)))
        self.results.setToolTip("Double-click a result to use it as the new starting picture")
        l3.addWidget(self.results)
        pv.addWidget(g3, 1)
        h.addWidget(panel)
        self._quote_timer = QTimer(self)
        self._quote_timer.setSingleShot(True)
        self._quote_timer.timeout.connect(self._render_quote)
        self.canvas.changed.connect(self._wf_hint)
        return w

    def _wf_hint(self):
        w = self.current_wf()
        if not w:
            self.wf_hint.setText("No workflows found. Add one with Models > Import ComfyUI workflow.")
        elif w.get("router"):
            self.wf_hint.setText("Checking generation price…")
            self._quote_revision = getattr(self,"_quote_revision",0)+1
            if hasattr(self,"_quote_timer"):
                self._quote_timer.start(400)
        elif w["cloud"]:
            self.wf_hint.setText("Cloud workflow · price unavailable")
        else:
            self.wf_hint.setText("Runs on your own graphics card.")

    def _render_quote(self):
        import render_pricing
        w = self.current_wf()
        if not w or not w.get("router") or not getattr(self,"render_page",None) or not self.render_page.isVisible():
            return
        key = self.cloud_key()
        if not key:
            self.wf_hint.setText("Connect a provider to check pricing.")
            return
        revision = self._quote_revision
        img = self.canvas.base_image if self.canvas.has_image() else None
        size = (img.width(),img.height()) if img is not None else (1024,1024)
        def quote():
            # Keep the original image local. Only its dimensions affect this quote.
            refs = []
            if img is not None:
                blank = QImage(*size,QImage.Format.Format_Grayscale8)
                blank.fill(128)
                refs.append(qimage_png(blank))
            body = cloud_client.image_body(w["router"],"x",refs,1,cloud_client.size_for(*size))
            return cloud_client.estimate(key,w["router"],body)
        def display(result):
            if self.current_wf() is w and revision == self._quote_revision:
                self.wf_hint.setText("Estimate · " + render_pricing.describe(result))
        worker = _Bg(quote,self)
        worker.got.connect(display)
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def current_wf(self):
        i = self.wf_cb.currentIndex()
        return self.workflows[i] if 0 <= i < len(self.workflows) else None

    def _set_workflows(self):
        allw = list_workflows()
        self.workflows = [w for w in allw if not w.get("video")]
        self.vworkflows = [w for w in allw if w.get("video")]

    def refresh_workflows(self):
        keep = self.wf_cb.currentText()
        self._set_workflows()
        self.wf_cb.blockSignals(True)
        self.wf_cb.clear()
        for w in self.workflows:
            self.wf_cb.addItem(brands.badge(*(brands.brand_of(w["name"], w.get("router", "")) if w["cloud"] else ("PC", "This computer"))[:1], 36, (brands.brand_of(w["name"], w.get("router", ""))[1] if w["cloud"] else "")), w["name"])
        i = self.wf_cb.findText(keep.replace("\u2601 ", ""))
        if i >= 0:
            self.wf_cb.setCurrentIndex(i)
        self.wf_cb.blockSignals(False)
        self._wf_hint()
        self._fill_workflow_table()
        if hasattr(self, "nodes"):
            self.nodes.refresh_models()
        if getattr(self, "_director_loaded", False):
            self.director.refresh_models()

    def set_base_image(self, img):
        self.canvas.set_image(img)
        self.show_page(self.render_page)

    def load_path(self, path):
        img = QImage(path)
        if img.isNull():
            QMessageBox.warning(self, APP_NAME, "That picture could not be opened.")
            return
        self.base_path = path
        self.set_base_image(img)

    def open_image(self):
        p, _ = QFileDialog.getOpenFileName(self, "Open a screenshot", os.path.expanduser("~"), "Pictures (*.png *.jpg *.jpeg *.webp *.bmp)")
        if p:
            self.load_path(p)

    def new_render(self):
        self.show_page(self.render_page)

    def keyPressEvent(self, e):
        if e.matches(QKeySequence.StandardKey.Paste) and self.stack.currentWidget() in (self.render_page, self.home_page):
            if self.canvas.paste_image():
                return
        if e.matches(QKeySequence.StandardKey.Undo) and self.stack.currentWidget() is self.render_page:
            self.canvas.undo()
            return
        super().keyPressEvent(e)

    def generate(self):
        w = self.current_wf()
        if not w:
            self.status.setText("Pick a model first.")
            return
        if w["needs_image"] and not self.canvas.has_image():
            self.status.setText("Open or paste a screenshot first.")
            return
        prompt = self.prompt.toPlainText().strip()
        job = {"width": 1024, "height": 1024}
        if self.canvas.has_image():
            notes = self.canvas.notes()
            if notes:
                prompt += "\nFollow the annotations drawn on the image: %s." % "; ".join(notes)
            im = self.canvas.base_image
            job.update(width=im.width(), height=im.height(), image=qimage_png(self.canvas.export_original()), markup=qimage_png(self.canvas.export_markup()))
            if "{{width}}" in json.dumps(w.get("wf") or {}) and not w.get("cloud"):
                from node_canvas import local_size
                job["width"], job["height"] = local_size("Auto", "1K", (im.width(), im.height()))        # a local model works at about 1 megapixel, in the picture's shape
            if self.use_mask.isChecked():
                m = self.canvas.export_mask()
                if m is not None:
                    job["mask"] = qimage_png(m)
        if self.refine_cb.isChecked():
            job["local"] = dict(refine=True)
        seed = self.seed_sp.value()
        job["seed"] = seed if seed >= 0 else random.randint(0, 2 ** 31 - 1)
        job["prompt"] = prompt
        self.gen_btn.setEnabled(False)
        # a model without a mask input of its own redraws the whole picture: then the result is blended back over the original, only where the mask is painted
        keep = (job["image"], job["mask"]) if job.get("mask") and "{{mask}}" not in json.dumps(w.get("wf") or {}) and job.get("image") else None
        self._thread = RenderThread(w, job, self)
        self._thread.progress.connect(self.status.setText)
        self._thread.done.connect(lambda imgs, err, wn=w["name"], k=keep: self._generated(imgs, err, wn, k))
        self._thread.start()

    # ---------- used by the node workspace
    def _build_nodes(self):
        w = QWidget()
        w.setObjectName("studioPage")
        v = QVBoxLayout(w)
        v.setContentsMargins(0,0,0,0)
        v.setSpacing(0)
        self.ws_strip = QWidget()
        self.ws_lay = QHBoxLayout(self.ws_strip)
        self.ws_lay.setContentsMargins(14,6,14,6)
        self.ws_lay.setSpacing(8)
        v.addWidget(self.ws_strip)
        self.nodes = NodeCanvas(self, self.projects.workspace())
        v.addWidget(self.nodes, 1)
        self._refresh_ws_strip()
        return w

    def _workspace_visibility(self):
        canvas = getattr(self, "nodes", None)
        simple = bool(getattr(canvas, "single_row", False))
        active = simple and self.stack.currentWidget() is getattr(self, "nodes_page", None) and self.stack.currentWidget() is not None
        self.studio_header.setVisible(not active)
        self.side.setVisible(not active)
        for button in getattr(self, "_simple_buttons", ()):
            button.setVisible(simple)
        for button in getattr(self, "_full_buttons", ()):
            button.setVisible(not simple)

    def _refresh_ws_strip(self):
        """Use a bounded picker so folder count never pushes actions off screen."""
        for lay, store, here in ((getattr(self, "ws_lay", None), self.projects, None), (getattr(self, "dir_lay", None), getattr(self, "dprojects", None), "director")):
            if lay is None or store is None:
                continue
            if not here:
                self._simple_buttons = []
                self._full_buttons = []
            while lay.count():
                it = lay.takeAt(0)
                if it.widget():
                    it.widget().hide()
                    it.widget().deleteLater()
            cur = store.get()["id"]
            if not here:
                back = QPushButton("‹  Home")
                back.clicked.connect(lambda:self.show_page(self.home_page))
                lay.addWidget(back)
            label = QLabel("Director’s Cut  /" if here else "Project")
            lay.addWidget(label)
            picker = QComboBox()
            picker.setAccessibleName("Switch folders")
            picker.setMinimumWidth(100)
            picker.setMaximumWidth(260)
            for project in store.all():
                picker.addItem(project["name"],project["id"])
            picker.setCurrentIndex(picker.findData(cur))
            picker.activated.connect(lambda i, box=picker, h=here:
                                     self.switch_director(box.itemData(i)) if h else self.switch_project(box.itemData(i)))
            lay.addWidget(picker,1)
            if here:
                manage = QPushButton("Manage…")
                manage.setToolTip("Rename or remove the current folder")
                manage.clicked.connect(lambda checked=False, b=manage, pid=cur, h=here:
                                       self._ws_menu(pid,b.mapToGlobal(b.rect().bottomLeft()),h))
                lay.addWidget(manage)
            else:
                project = QPushButton("Project options")
                options = QMenu(project)
                project.setMenu(options)
                options.addAction("New project…",self._ws_new)
                options.addAction("Save a copy…",self._ws_copy)
                options.addAction("Manage project…",lambda checked=False,b=project,pid=cur:
                                  self._ws_menu(pid,b.mapToGlobal(b.rect().bottomLeft())))
                options.addSeparator()
                for text,opening,pack in (("Save linked scene…",False,False),("Pack scene…",False,True),("Open scene…",True,False)):
                    def invoke(checked=False,load=opening,portable=pack):
                        from mot_scene import action
                        action(self.nodes,load,portable)
                    options.addAction(text,invoke)
                lay.addWidget(project)
            if here:
                extra = (("+", "A new empty folder", self._dws_new),)
            else:
                import studio_assets
                import studio_capture
                create = QPushButton("Capture && media")
                media = QMenu(create)
                create.setMenu(media)
                lay.addWidget(create)
                extra = (("Capture","Record a screen region or save a screenshot",lambda: studio_capture.show(self,canvas=self.nodes)),
                          ("Audio","Generate audio",lambda: studio_assets.show(self,canvas=self.nodes)),
                          ("3D Model","Create a 3D asset",lambda: studio_assets.show(self,True)))
            for txt, tip, fn in extra:
                if not here:
                    media.addAction(tip+"…",fn)
                    continue
                nb = QPushButton(txt)
                nb.setToolTip(tip)
                nb.setCursor(Qt.CursorShape.PointingHandCursor)
                nb.setStyleSheet(lq("QPushButton{background:transparent;border:1px dashed #5a5238;border-radius:6px;color:#cdb675;font-weight:600;padding:5px 12px;}QPushButton:hover{border-color:#cdb675;}"))
                nb.clicked.connect(lambda _=False, f=fn: f())
                lay.addWidget(nb)
            lay.addStretch(1)
            if not here:
                self._full_buttons = [label, project, create]
                for title,key in (("Create","Quick Create"),("Import","Import"),("Frame","Fit")):
                    button = QPushButton(title)
                    button.clicked.connect(lambda checked=False,k=key:self.nodes._quick[k].trigger())
                    self._simple_buttons.append(button)
                    lay.addWidget(button)
                more = QPushButton("More")
                menu = QMenu(more)
                more.setMenu(menu)
                options.setTitle("Project")
                media.setTitle("Capture && media")
                menu.addMenu(options)
                menu.addMenu(media)
                menu.addSeparator()
                for key in ("Search","Tidy","Run","Run workflow"):
                    menu.addAction(self.nodes._quick[key])
                menu.addSeparator()
                menu.addActions(self.nodes.small_menu.actions())
                self._simple_buttons.append(more)
                lay.addWidget(more)
                lay.addStretch(1)
                modes = QComboBox()
                modes.setAccessibleName("Workspace mode")
                modes.addItems(["Simple","Studio","Advanced","Custom"])
                modes.setToolTip("Simple hides side panels. Studio shows the Inspector. Advanced also opens tools.")
                modes.model().item(3).setEnabled(False)
                modes.activated.connect(lambda i:self.nodes._layout_preset((2,0,1)[i]) if i<3 else None)
                self.nodes.mode_picker = modes
                lay.addWidget(modes)
                self.nodes._place_properties()

    def _ws_new(self):
        from PySide6.QtWidgets import QInputDialog
        nm, ok = QInputDialog.getText(self, "New workspace", "Name (for example the room or the client):")
        if ok and nm.strip():
            self.switch_project(self.projects.add(nm))

    def _dws_new(self):
        from PySide6.QtWidgets import QInputDialog
        nm, ok = QInputDialog.getText(self, "New Director's Cut folder", "Name (for example the house or the client):")
        if ok and nm.strip():
            self.switch_director(self.dprojects.add(nm))

    def switch_director(self, pid):
        """Opens another Director's Cut folder: its own inputs, notes and timeline."""
        if pid == self.dprojects.get()["id"]:
            return
        if self._director_loaded:
            self.director.save()
        self.dprojects.set_current(pid)
        self._refresh_ws_strip()
        self.show_page(self.director_page)
        self.toast("Director's Cut folder: %s" % self.dprojects.name())

    def _ws_copy(self):
        from PySide6.QtWidgets import QInputDialog
        if self._nodes_loaded:
            self.nodes.save()
        nm, ok = QInputDialog.getText(self, "Save a copy", "Name for the copy:", text=self.projects.name() + " copy")
        if ok and nm.strip():
            self.switch_project(self.projects.duplicate(self.projects.get()["id"], nm))

    def _ws_menu(self, pid, pos, here=None):
        from PySide6.QtWidgets import QInputDialog
        mn = QMenu(self)
        st = self.dprojects if here else self.projects
        what = "Director's Cut folder" if here else "workspace"

        def ren():
            nm, ok = QInputDialog.getText(self, "Rename " + what, "Name:", text=st.name(pid))
            if ok:
                st.edit(pid, nm)
                self._refresh_ws_strip()
                self._refresh_project()

        def rem():
            if QMessageBox.question(self, APP_NAME, "Take %s '%s' off the list? Its file stays on your computer." % (what, st.name(pid))) == QMessageBox.StandardButton.Yes:
                was = st.get()["id"]
                if st.remove(pid):
                    if was == pid:
                        if here:
                            self._director_open()
                        else:
                            self.nodes.open_store(self.projects.workspace())
                    self._refresh_ws_strip()
                    self._refresh_project()
                else:
                    self.toast("The first %s cannot be removed." % what)
        mn.addAction("Rename...", ren)
        mn.addAction("Remove from the list", rem)
        mn.exec(pos)

    def _build_director(self):
        """Director's Cut: a page of its own. Inputs (pictures, videos, audio, notes) are added with plain buttons on the left; the Video Timeline card is on the right.
        The card sits on a canvas with its own saved file, but nothing of the workspace is shown."""
        import director
        w, v = self.page("Director's Cut")
        v.setContentsMargins(0, 12, 0, 0)
        top = v.itemAt(0).layout()
        top.setContentsMargins(36, 0, 36, 0)
        from cut_workspace import Desk
        v.setSpacing(5)
        top.setContentsMargins(12, 0, 12, 0)
        self.cut_switch = QPushButton("Advanced tools")
        self.cut_switch.clicked.connect(self.toggle_cut)
        top.addWidget(self.cut_switch)
        self.cut_stack = QStackedWidget()
        self.desk = Desk(self)
        self.cut_stack.addWidget(self.desk)
        classic = QWidget()
        self.cut_stack.addWidget(classic)
        self.cut_stack.setCurrentIndex(1 if SETTINGS.get("cut_advanced") else 0)
        self.cut_switch.setText("Studio view" if self.cut_stack.currentIndex() else "Advanced tools")
        body = QHBoxLayout()
        body.setContentsMargins(36, 0, 36, 0)
        body.setSpacing(12)
        self.dir_strip = QWidget()
        self.dir_lay = QHBoxLayout(self.dir_strip)
        self.dir_lay.setContentsMargins(12, 0, 12, 2)
        self.dir_lay.setSpacing(6)
        v.addWidget(self.dir_strip)
        self.director = NodeCanvas(self, self._director_store())
        self.director.chrome.disabled = True
        self.director._place_properties()
        for x in (self.director.bar, self.director.minimap, self.director.hint, self.director.start, self.director.credit_lab, self.director.total_lab):
            x.hide()
            x.setVisible = lambda *_a, **_k: None                  # these workspace helpers stay hidden here
        self.dir_inputs = director.Inputs(self.director)
        body.addWidget(self.dir_inputs)
        body.addWidget(self.director, 1)
        classic.setLayout(body)
        v.addWidget(self.cut_stack, 1)
        self._director_loaded = False
        self._director_pid = self.dprojects.get()["id"]
        self._refresh_ws_strip()
        return w

    def _director_store(self, pid=None):
        """The Director's Cut file of one of its own folders. The first folder keeps the original workspace_director.json, so nothing already made moves."""
        return self.dprojects.workspace(pid)

    def _director_open(self):
        d = self.director
        if self._director_loaded and self._director_pid != self.dprojects.get()["id"]:       # another Director's Cut folder was opened: load it
            self.desk.detach()
            self._director_pid = self.dprojects.get()["id"]
            d.open_store(self._director_store())
            n = next((x for x in d.nodes if getattr(x, "kind", "") == "timeline"), None)
            if n is None:
                from PySide6.QtCore import QPointF
                n = d.add_tool("timeline", QPointF(0, 0))
                d.save()
            self.dir_inputs.attach(n)
            self.dir_inputs.sync()
        if not self._director_loaded:
            self._director_pid = self.dprojects.get()["id"]
            d.store = self._director_store()
            self._director_loaded = True
            d.load()
            n = next((x for x in d.nodes if getattr(x, "kind", "") == "timeline"), None)
            if n is None:
                from PySide6.QtCore import QPointF
                n = d.add_tool("timeline", QPointF(0, 0))
                d.save()
            self.dir_inputs.attach(n)
            self.dir_inputs.sync()
        if self.cut_stack.currentIndex()==0:
            self.desk.mount(self.dir_inputs.tnode)
        else:
            QTimer.singleShot(0, self._director_zoom)

    def toggle_cut(self):
        advanced = self.cut_stack.currentIndex()==0
        if advanced:
            self.desk.detach()
        self.cut_stack.setCurrentIndex(int(advanced))
        self.cut_switch.setText("Studio view" if advanced else "Advanced tools")
        SETTINGS["cut_advanced"] = advanced
        save_settings()
        self._director_open()

    def _director_zoom(self):
        """Readable size: the card fills about 70% of the width and the view starts at its top (scroll or drag down for the rest)."""
        d = self.director
        n = next((x for x in d.nodes if getattr(x, "kind", "") == "timeline"), None)
        if n is None:
            d.fit_all()
            return
        vp = d.viewport()
        k = max(0.4, min(1.6, vp.width() * 0.9 / max(1, n.w)))
        d.resetTransform()
        d.scale(k, k)
        d.centerOn(n.x() + n.w / 2, n.y() + vp.height() / 2 / k - 30)

    def comfy_key(self):
        """The Comfy API key itself ('' when there is none)."""
        return secrets_store.unprotect(SETTINGS.get("key_enc", ""))

    def cloud_key(self):
        """What the cards use to run cloud models: the Comfy key, or, with only an OpenRouter key saved, a marker that opens the cards. Models that exist on OpenRouter run there; anything only Comfy has stops with a plain message."""
        k = self.comfy_key()
        if k:
            return k
        import openrouter
        return openrouter.SENTINEL if openrouter.has_key() else ""

    def outputs_dir(self):
        os.makedirs(OUT_DIR, exist_ok=True)
        return OUT_DIR

    def catalog_refresh(self, manual=False):
        """Asks the Comfy Router which picture and video models this key can use and adds them everywhere (in the background)."""
        key = self.comfy_key()
        if not key:
            if manual:
                self.toast("Add your Comfy API key under Cloud account first.")
            return
        if getattr(self, "_cat_busy", False):
            return
        self._cat_busy = True
        if manual and getattr(self, "models_btn", None) is not None:
            self.models_btn.setText("Checking...")
            self.models_btn.setEnabled(False)

        def work():
            try:
                return cloud_catalog.refresh(key, CATALOG_FILE)
            except Exception as ex:
                return {"error": str(ex)}
        th = _Bg(work, self)

        def done(data):
            self._cat_busy = False
            if getattr(self, "models_btn", None) is not None:
                self.models_btn.setText("New models")
                self.models_btn.setEnabled(True)
            if not data or data.get("error"):
                if manual:
                    QMessageBox.warning(self, APP_NAME, "Could not read the model list:\n%s" % ((data or {}).get("error") or "no answer"))
                return
            before = set(cloud_client.MODELS) | set(cloud_client.VIDEO_MODELS)
            cloud_catalog.apply(data)
            self.refresh_workflows()
            if getattr(self, "models_btn", None) is not None:
                self.models_btn.setText("New models")
                self.models_btn.setEnabled(True)
            if manual:
                fresh = sorted((set(cloud_client.MODELS) | set(cloud_client.VIDEO_MODELS)) - before)
                msg = "Found %d picture models and %d video models for your key." % (len(cloud_client.MODELS), len(cloud_client.VIDEO_MODELS))
                msg += ("\n\nNew since last time (%d):\n%s" % (len(fresh), "\n".join(fresh[:25]))) if fresh else "\n\nNothing new: the lists are up to date."
                if fresh and len(fresh) > 4:
                    QMessageBox.information(self, APP_NAME, msg)
                else:
                    self.toast(("New models: " + ", ".join(fresh)) if fresh else "Models are up to date (%d picture, %d video)." % (len(cloud_client.MODELS), len(cloud_client.VIDEO_MODELS)), 5000)
        th.got.connect(done)
        th.finished.connect(th.deleteLater)
        self._cat_th = th
        th.start()

    def model_names(self):
        return [w["name"] for w in self.workflows]

    def local_video_names(self):
        return [w["name"] for w in self.vworkflows]

    def workflow_by_name(self, name):
        return next((w for w in self.workflows + self.vworkflows if w["name"] == name), None)

    def start_job(self, w, job, progress, done):
        th = RenderThread(w, job, self)
        th.progress.connect(progress)
        th.done.connect(done)
        th.finished.connect(th.deleteLater)
        th.start()
        return th

    def save_results(self, imgs, wf_name):
        os.makedirs(OUT_DIR, exist_ok=True)
        stamp = time.strftime("%Y%m%d_%H%M%S")
        rec = SETTINGS.setdefault("recent", [])
        out = []
        for i, data in enumerate(imgs):
            import polish
            p = polish.tidy_path(OUT_DIR, wf_name or "Render", ".png")
            with open(p, "wb") as f:
                f.write(data)
            rec.insert(0, {"path": p, "when": time.time(), "wf": wf_name})
            out.append(p)
        del rec[40:]
        save_settings()
        return out

    def _generated(self, imgs, err, wf_name, keep=None):
        self.gen_btn.setEnabled(True)
        if err:
            self.status.setText("Error: " + err)
            return
        if keep:
            try:
                import maskblend
                imgs = [maskblend.blend(keep[0], d, keep[1]) for d in imgs]
            except Exception as ex:
                self.status.setText("Made the picture, but could not limit it to the painted area (%s)." % ex)
        for p in self.save_results(imgs, wf_name):
            it = QListWidgetItem(QIcon(QPixmap(p)), "")
            it.setData(Qt.ItemDataRole.UserRole, p)
            self.results.insertItem(0, it)
        self.status.setText("Done. Saved in Pictures > MOT Studio Render.")
        self.refresh_gallery()

    # ---------- models page
    def _build_models(self):
        w, v = self.page("Models")
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.Shape.NoFrame)
        sa.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        inner = QWidget()
        sa.setWidget(inner)
        iv = QVBoxLayout(inner)
        iv.setContentsMargins(0, 0, 8, 0)
        iv.setSpacing(16)
        self.gpu_lab = QLabel("")
        self.gpu_lab.setWordWrap(True)
        iv.addWidget(self.gpu_lab)
        g, gl = self.group("Your workflows (the models the program can run)")
        self.wf_table = QTableWidget(0, 3)
        self.wf_table.setHorizontalHeaderLabels(["Name", "Runs", "From"])
        self.wf_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.wf_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.wf_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        self.wf_table.verticalHeader().hide()
        self.wf_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.wf_table.setMinimumHeight(170)
        gl.addWidget(self.wf_table)
        br = QHBoxLayout()
        for txt, fn in (("Import ComfyUI workflow...", self.import_workflow), ("Open the workflows folder", self.open_workflows_folder)):
            b = QPushButton(txt)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, f=fn: f())
            br.addWidget(b)
        br.addStretch(1)
        gl.addLayout(br)
        gl.addWidget(self._note("To add a model: in ComfyUI open its workflow, choose Save (API format), then Import it here. Put {{prompt}} where the text goes and {{markup}} where the screenshot goes (see the built-in ones)."))
        iv.addWidget(g)
        gw, gwl = self.group("Where files are saved")
        self.dl_dir_lbl = QLabel("")
        self.dl_dir_lbl.setWordWrap(True)
        self.dl_dir_lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        gwl.addWidget(self.dl_dir_lbl)
        wr = QHBoxLayout()
        for txt, fn in (("Change download folder...", self.change_download_dir), ("Open download folder", self.open_download_dir),
                        ("Add a LoRA folder...", self.add_lora_folder), ("Remove LoRA folders", self.clear_lora_folders)):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, f=fn: f())
            wr.addWidget(b)
        wr.addStretch(1)
        gwl.addLayout(wr)
        iv.addWidget(gw)
        self.refresh_where()
        ge, gel = self.group("Built-in engine (runs local image and video models inside this program)")
        import engine
        self.engine_msg = QLabel("")
        self.engine_msg.setWordWrap(True)
        gel.addWidget(self.engine_msg)
        self.engine_btn = QPushButton("")
        self.engine_btn.clicked.connect(self.install_engine)
        gel.addWidget(self.engine_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.gpu_msg = QLabel("Looking for your graphics card...")
        self.gpu_msg.setWordWrap(True)
        gel.addWidget(self.gpu_msg)
        QTimer.singleShot(300, lambda: self.gpu_msg.setText("Your graphics card: " + engine.gpu_summary()))
        self.two_gpu = QCheckBox("Use both graphics cards when this computer has two or more (text encoder and VAE on the second card, steps shared)")
        self.two_gpu.setChecked(not SETTINGS.get("one_gpu"))
        self.two_gpu.toggled.connect(lambda on: (SETTINGS.__setitem__("one_gpu", not on), save_settings()))
        gel.addWidget(self.two_gpu)
        self.tela_cb = QCheckBox("Use the Tela engine for MiniMax H3 clips (experimental: faster and lighter on graphics memory; if it fails, ComfyUI makes the clip)")
        self.tela_cb.setChecked(bool(SETTINGS.get("tela_on")))
        self.tela_cb.toggled.connect(self.tela_toggled)
        gel.addWidget(self.tela_cb)
        self.tela_hq = QCheckBox("Tela: best quality (W4A8, slower). Off = fastest (W4A4)")
        self.tela_hq.setChecked(bool(SETTINGS.get("tela_hq")))
        self.tela_hq.toggled.connect(lambda on: (SETTINGS.__setitem__("tela_hq", bool(on)), save_settings()))
        gel.addWidget(self.tela_hq)
        self.tela_af = QCheckBox("AnyFlow 2 four-step mode for clips with reference images (ComfyUI and Tela; needs Get extra H3 LoRAs below; replaces other speed LoRAs)")
        self.tela_af.setChecked(bool(SETTINGS.get("tela_anyflow")))
        self.tela_af.toggled.connect(lambda on: (SETTINGS.__setitem__("tela_anyflow", bool(on)), save_settings()))
        gel.addWidget(self.tela_af)
        self.tela_sv = QCheckBox("Tela: keep the model loaded between clips (much faster from the 2nd clip; gives the memory back after 10 minutes unused)")
        self.tela_sv.setChecked(bool(SETTINGS.get("tela_serve", True)))
        self.tela_sv.toggled.connect(lambda on: (SETTINGS.__setitem__("tela_serve", bool(on)), save_settings()))
        gel.addWidget(self.tela_sv)
        self.tela_msg = QLabel("")
        self.tela_msg.setWordWrap(True)
        self.tela_msg.setStyleSheet("color:#9aa0a8;")
        gel.addWidget(self.tela_msg)
        self.tela_get = QPushButton("Get Tela models (about 41 GB)")
        self.tela_get.setToolTip("Downloads the model files Tela itself needs (INT4 models, text encoder, VAEs) into your user folder (.tela\\models). Your ComfyUI files are not touched.")
        self.tela_get.clicked.connect(self.tela_models)
        gel.addWidget(self.tela_get, 0, Qt.AlignmentFlag.AlignLeft)
        self.sol_cb = QCheckBox("ComfyUI: decode MiniMax H3 clips with Sol-H3-VAE (much faster decoding; needs a recent ComfyUI and the file below)")
        self.sol_cb.setChecked(bool(SETTINGS.get("sol_vae")))
        self.sol_cb.toggled.connect(lambda on: (SETTINGS.__setitem__("sol_vae", bool(on)), save_settings()))
        gel.addWidget(self.sol_cb)
        self.sol_get = QPushButton("Get Sol-H3-VAE (about 2 GB)")
        self.sol_get.clicked.connect(self.sol_download)
        gel.addWidget(self.sol_get, 0, Qt.AlignmentFlag.AlignLeft)
        self.tela_ex = QPushButton("Get extra H3 LoRAs (AnyFlow, Turbo 4-step, Crisp refiner, about 13 GB)")
        self.tela_ex.setToolTip("Optional speed LoRAs for Singularity v1.3 / v2 and the fused turbo model. They go into Tela's loras folder and the app's own ComfyUI loras folder. Use only ONE speed LoRA at a time. The fused turbo model already has one built in.")
        self.tela_ex.clicked.connect(self.tela_extras)
        gel.addWidget(self.tela_ex, 0, Qt.AlignmentFlag.AlignLeft)
        self.tela_btn = QPushButton("Check Tela on this computer")
        self.tela_btn.clicked.connect(self.tela_check)
        gel.addWidget(self.tela_btn, 0, Qt.AlignmentFlag.AlignLeft)
        self.tela_state()
        iv.addWidget(ge)
        self.refresh_engine_state()
        gm, gml = self.group("My models (the models you already have in ComfyUI)")
        import my_models
        self.my_models = my_models.MyModelsWidget(self)
        gml.addWidget(self.my_models)
        iv.addWidget(gm)
        ga, gal = self.group("Voice and writing assistant (speak what you want, the assistant writes the prompt)")
        import ai_ui
        self.assist = ai_ui.AssistantSetup(self)
        gal.addWidget(self.assist)
        iv.addWidget(ga)
        gp, gpl = self.group("Find offline models (image and video you can run on your own card)")
        import model_portal
        self.portal = model_portal.PortalWidget(self)
        gpl.addWidget(self.portal)
        iv.addWidget(gp)
        self._comfy_group(iv)
        for tier, rows in WT.MODEL_GUIDE:
            g2, l2 = self.group(tier)
            for name, note, lic in rows:
                l2.addWidget(self._note("<b>%s</b> - %s <span style='color:#8a9099'>(%s)</span>" % (name, note, lic)))
            iv.addWidget(g2)
        iv.addStretch(1)
        v.addWidget(sa, 1)
        self._refresh_gpu()
        return w

    def _note(self, html):
        lab = QLabel(html)
        lab.setWordWrap(True)
        lab.setTextFormat(Qt.TextFormat.RichText)
        return lab

    def _refresh_gpu(self):
        self.gpu_lab.setText("Looking for your graphics card...")
        th = _Bg(gpu_info, self)
        th.got.connect(self._gpu_done)
        th.finished.connect(th.deleteLater)
        self._gpu_th = th
        th.start()

    def comfy_models_dir(self):
        d = (comfy_target()[1] or "").strip()
        for cand in (os.path.join(d, "models"), os.path.join(d, "ComfyUI", "models")):
            if d and os.path.isdir(cand):
                return cand
        return ""

    def _gpu_done(self, g):
        self.gpu_gb = (g[1] / 1024.0) if g else 0
        if hasattr(self, "assist"):
            self.assist.recommend(self.gpu_gb)
        if g is None:
            self.gpu_lab.setText("<b>No NVIDIA graphics card found.</b> Cloud models (Seedream 5.5) work on any computer; local models need an NVIDIA card.")
            return
        gb = g[1] / 1024
        tier = "small (about 8 GB): MOSS Image, FLUX 3 Image Klein, SDXL" if gb < 10 else ("medium (12 to 16 GB): FLUX.2 klein 4B, Z-Image-Turbo, MOSS Image, LongCat" if gb < 20 else "large (24 GB or more): everything below, plus Ideogram 4.0, ERNIE-Image and Qwen-Image")
        self.gpu_lab.setText("<b>%s - %.0f GB.</b> Suits the %s." % (g[0], gb, tier))

    def _fill_workflow_table(self):
        t = self.wf_table
        allw = self.workflows + self.vworkflows
        t.setRowCount(len(allw))
        for r, w in enumerate(allw):
            for c, val in enumerate((w["name"], "In the cloud (needs key)" if w["cloud"] else "On your graphics card", "Built in" if w["builtin"] else "Imported")):
                t.setItem(r, c, QTableWidgetItem(val))

    def import_workflow(self):
        files, _ = QFileDialog.getOpenFileNames(self, "Choose ComfyUI workflow files (API format)", os.path.expanduser("~"), "Workflow (*.json)")
        if not files:
            return
        os.makedirs(USER_WF_DIR, exist_ok=True)
        n = 0
        for f in files:
            try:
                with open(f, encoding="utf-8") as fh:
                    wf = json.load(fh)
                if not isinstance(wf, dict) or not any(isinstance(v, dict) and "class_type" in v for v in wf.values()):
                    raise ValueError("This is not an API-format workflow. In ComfyUI use Save (API format).")
                with open(os.path.join(USER_WF_DIR, os.path.basename(f)), "w", encoding="utf-8") as out:
                    json.dump(wf, out, indent=1)
                n += 1
            except Exception as ex:
                QMessageBox.warning(self, APP_NAME, "%s:\n%s" % (os.path.basename(f), ex))
        if n:
            self.refresh_workflows()
            self.toast("%d workflow(s) added. Pick them in the Model list on the Render page." % n)

    def open_workflows_folder(self):
        os.makedirs(USER_WF_DIR, exist_ok=True)
        self._open_folder(USER_WF_DIR)

    @staticmethod
    def _open_folder(p):
        try:
            if sys.platform == "win32":
                os.startfile(p)       # noqa
            else:
                subprocess.Popen(["xdg-open", p])
        except Exception:
            pass

    def open_outputs(self):
        os.makedirs(OUT_DIR, exist_ok=True)
        self._open_folder(OUT_DIR)

    # ---------- cloud and ComfyUI page
    def _build_account(self):
        w, v = self.page("Cloud account")
        go, lo = self.group("OpenRouter API key (main key: most picture models and the writing assistant)")
        lo.addWidget(self._note("Paste your <b>OpenRouter API key</b> (from openrouter.ai/settings/keys). The program uses OpenRouter first for everything it has: Nano Banana, Seedream, FLUX, GPT Image, Grok Imagine, Recraft, plus Claude, ChatGPT and Gemini for writing. Anything only Comfy can do (video, upscalers, remove background, layered SVG, 3D) automatically uses your Comfy key below. The key is kept encrypted for your Windows user."))
        rowo = QHBoxLayout()
        self.or_ed = QLineEdit()
        self.or_ed.setEchoMode(QLineEdit.EchoMode.Password)
        self.or_ed.setPlaceholderText("Paste the OpenRouter key here (sk-or-...)")
        rowo.addWidget(self.or_ed, 1)
        self.or_show = QPushButton("Show")
        self.or_show.setCheckable(True)
        self.or_show.toggled.connect(lambda on: self.or_ed.setEchoMode(QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password))
        rowo.addWidget(self.or_show)
        for txt, fn in (("Save key", self.save_or_key), ("Test key", self.test_or_key), ("Remove key", self.remove_or_key)):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, f=fn: f())
            rowo.addWidget(b)
        lo.addLayout(rowo)
        self.or_pref = QCheckBox("Use OpenRouter first (untick to spend Comfy credits for everything)")
        self.or_pref.setChecked(True)
        try:
            import openrouter
            self.or_pref.setChecked(openrouter.prefer())
        except Exception:
            pass
        self.or_pref.toggled.connect(self._or_pref)
        lo.addWidget(self.or_pref)
        self.or_cheap = QCheckBox("Always pick the cheaper of OpenRouter and Comfy for each run (needs both keys)")
        self.or_cheap.setToolTip("Before every picture or video, the program compares OpenRouter's price with Comfy's quote and uses the lower one. If either price is unknown, OpenRouter is used first.")
        try:
            import openrouter
            self.or_cheap.setChecked(openrouter.cheapest())
        except Exception:
            self.or_cheap.setChecked(True)
        self.or_cheap.toggled.connect(self._or_cheap)
        lo.addWidget(self.or_cheap)
        self.or_msg = QLabel("")
        self.or_msg.setObjectName("xaSub")
        self.or_msg.setWordWrap(True)
        lo.addWidget(self.or_msg)
        rowl = QHBoxLayout()
        b = QPushButton("Get or manage OpenRouter keys and credit")
        b.clicked.connect(lambda _=False: QDesktopServices.openUrl(QUrl("https://openrouter.ai/settings/keys")))
        rowl.addWidget(b)
        rowl.addStretch(1)
        lo.addLayout(rowl)
        v.addWidget(go)
        g2, l2 = self.group("Comfy API key (video, upscaling, remove background, 3D and anything OpenRouter does not have)")
        l2.addWidget(self._note("Paste your <b>Comfy API key</b> (from platform.comfy.org). That is all the cloud models need: the program talks straight to the Comfy cloud, nothing has to be installed. The key is kept encrypted for your Windows user and is only sent when you run a cloud model. Runs use credits on your Comfy account."))
        row3 = QHBoxLayout()
        self.key_ed = QLineEdit()
        self.key_ed.setEchoMode(QLineEdit.EchoMode.Password)
        self.key_ed.setPlaceholderText("Paste the key here")
        row3.addWidget(self.key_ed, 1)
        self.key_show = QPushButton("Show")
        self.key_show.setCheckable(True)
        self.key_show.setToolTip("Show or hide the key")
        self.key_show.toggled.connect(self._toggle_key)
        row3.addWidget(self.key_show)
        for txt, fn in (("Save key", self.save_key), ("Remove key", self.remove_key)):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, f=fn: f())
            row3.addWidget(b)
        l2.addLayout(row3)
        self.key_msg = QLabel("")
        self.key_msg.setObjectName("xaSub")
        l2.addWidget(self.key_msg)
        row4 = QHBoxLayout()
        for txt, tip in (("Open my Comfy account (add credits)", "Opens platform.comfy.org in your browser: sign in, then use your profile menu > Manage plan to add credits and see your credit history."),
                         ("Get or manage API keys", "Opens platform.comfy.org in your browser, where API keys are made and removed.")):
            b = QPushButton(txt)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False: QDesktopServices.openUrl(QUrl("https://platform.comfy.org/")))
            row4.addWidget(b)
        row4.addStretch(1)
        l2.addLayout(row4)
        v.addWidget(g2)
        g3, l3 = self.group("Updates")
        b = QPushButton("Check for updates")
        b.clicked.connect(self.gh_settings)
        l3.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)
        v.addWidget(g3)
        v.addStretch(1)
        self._refresh_key_msg()
        self._refresh_or_msg()
        return w

    def _comfy_group(self, iv):
        g1, l1 = self.group("Local models: your own ComfyUI (optional, not needed for cloud models)")
        l1.addWidget(QLabel("Address"))
        self.url_ed = QLineEdit(SETTINGS.get("comfy_url", "http://127.0.0.1:8188"))
        l1.addWidget(self.url_ed)
        l1.addWidget(QLabel("ComfyUI folder (so this program can start it for you)"))
        row = QHBoxLayout()
        self.dir_ed = QLineEdit(SETTINGS.get("comfy_dir", ""))
        row.addWidget(self.dir_ed, 1)
        bb = QPushButton("Browse...")
        bb.clicked.connect(lambda: self.dir_ed.setText(QFileDialog.getExistingDirectory(self, "ComfyUI folder") or self.dir_ed.text()))
        row.addWidget(bb)
        l1.addLayout(row)
        row2 = QHBoxLayout()
        for txt, fn in (("Save", self.save_comfy), ("Start ComfyUI now", self.start_comfy)):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, f=fn: f())
            row2.addWidget(b)
        row2.addStretch(1)
        l1.addLayout(row2)
        self.comfy_msg = QLabel("")
        self.comfy_msg.setObjectName("xaSub")
        self.comfy_msg.setWordWrap(True)
        l1.addWidget(self.comfy_msg)
        self.comfy_state = QLabel("")
        self.comfy_state.setObjectName("xaSub")
        l1.addWidget(self.comfy_state)
        iv.addWidget(g1)

    def save_comfy(self):
        SETTINGS["comfy_url"] = self.url_ed.text().strip() or "http://127.0.0.1:8188"
        SETTINGS["comfy_dir"] = self.dir_ed.text().strip()
        save_settings()
        self.comfy_msg.setText("Saved.")
        self.refresh_comfy_state()

    def refresh_where(self):
        import model_kits
        import my_models
        lf = my_models.lora_folders()
        self.dl_dir_lbl.setText("Downloaded models go to:  %s\nYour own LoRA folders:  %s\nFinished pictures and videos:  %s" % (
            model_kits.models_root(), "; ".join(lf) if lf else "(none yet - add your ComfyUI LoRA folder to use those LoRAs)", OUT_DIR))

    def open_download_dir(self):
        import download_manager
        import model_kits
        download_manager.open_folder(model_kits.models_root())

    def change_download_dir(self):
        """Pick a new download folder; offers to move what is already downloaded there."""
        import ai_ui
        import download_manager
        import model_kits
        old = model_kits.models_root()
        p = QFileDialog.getExistingDirectory(self, "Where should downloaded models be saved? (pick a drive with plenty of space)", old)
        if not p or os.path.normpath(p) == os.path.normpath(old):
            return
        if download_manager.busy():
            QMessageBox.information(self, "Download folder", "Wait for the running download to finish (or pause it) before changing the folder.")
            return
        new = os.path.normpath(p)
        files = []
        for root, _d, fs in os.walk(old):
            for f in fs:
                files.append(os.path.join(root, f))
        size = sum(os.path.getsize(f) for f in files if os.path.exists(f))
        move = bool(files) and QMessageBox.question(self, "Download folder", "Move the %d files already downloaded (%.1f GB) to the new folder too?" % (
            len(files), size / 1e9)) == QMessageBox.StandardButton.Yes

        def do_move(prog, cancel):
            import shutil
            done = 0
            for f in files:
                if cancel():
                    raise ai_ui.local_ai.Cancelled()
                rel = os.path.relpath(f, old)
                dst = os.path.join(new, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                prog(done / max(1, size), "Moving %s" % rel)
                b = os.path.getsize(f)
                shutil.move(f, dst)
                done += b
        if move:
            _r, err = ai_ui.run_with_progress(self, "Moving your models", do_move)
            if err:
                QMessageBox.warning(self, "Download folder", err + "\nThe files that were moved are in the new folder; the rest stayed.")
        SETTINGS["download_dir"] = new
        lst = SETTINGS.setdefault("model_folders", [])
        if new not in lst:
            lst.append(new)
        left = os.path.isdir(old) and any(fs for _r, _d, fs in os.walk(old))
        if not left:                                  # nothing left in the old folder: stop looking there
            SETTINGS["model_folders"] = [d for d in lst if os.path.normpath(d) != os.path.normpath(old)]
        save_settings()
        model_kits.models_root()
        self.my_models.save()
        self.my_models.reload()
        restart_engine_later()
        self.refresh_where()

    def add_lora_folder(self):
        import my_models
        if my_models.find_lora_folder(self):
            self.my_models.save()
            self.refresh_where()

    def clear_lora_folders(self):
        SETTINGS["lora_folders"] = []
        self.my_models.save()
        restart_engine_later()
        self.refresh_where()

    def refresh_engine_state(self):
        import engine
        if engine.installed():
            self.engine_msg.setText("The engine is installed. It starts by itself when a local model runs and stops when you close the program. Nothing to set up.")
            self.engine_btn.setText("Reinstall the engine")
        else:
            self.engine_msg.setText("Not installed yet. Local models need it. It is a one-time download of about 2 GB (about 6 GB on disk) into this program's own folder.")
            self.engine_btn.setText("Install the engine")

    def tela_state(self):
        import tela_engine
        if tela_engine.installed():
            self.tela_msg.setText("Tela is installed (%s). Its own model files: %s." % (tela_engine.exe(), "all here" if tela_engine.models_ready() else "not downloaded yet (press Get Tela models)"))
        else:
            self.tela_msg.setText("Tela is not installed yet. Ticking the box downloads it (about 1 GB, from github.com/sfumato-ai/tela, Apache 2.0). Needs an NVIDIA RTX 30, 40 or 50 series card.")

    def tela_toggled(self, on):
        import ai_ui
        import tela_engine
        if on and not tela_engine.installed():
            _res, err = ai_ui.run_with_progress(self, "Installing Tela", lambda p, c: tela_engine.install(lambda t: p(0.0, t), c))
            msg = err or _res
            if not tela_engine.installed():
                self.tela_cb.blockSignals(True)
                self.tela_cb.setChecked(False)
                self.tela_cb.blockSignals(False)
                SETTINGS["tela_on"] = False
                save_settings()
                QMessageBox.warning(self, "Tela", (msg if isinstance(msg, str) and msg else "Tela could not be installed.") + "\n\nThe app keeps using ComfyUI.")
                self.tela_state()
                return
        SETTINGS["tela_on"] = bool(on)
        save_settings()
        self.tela_state()

    def tela_models(self):
        import ai_ui
        import tela_engine
        miss = tela_engine.missing_models()
        if not miss:
            QMessageBox.information(self, "Tela", "Tela's model files are all here.")
            return
        gb = sum(f[3] for f in miss)
        if QMessageBox.question(self, "Tela", "Download %d file(s), about %.0f GB, into %s ?\n\nIt carries on where it stopped if you cancel." % (len(miss), gb, tela_engine.models_home())) != QMessageBox.StandardButton.Yes:
            return
        _res, err = ai_ui.run_with_progress(self, "Getting Tela models", lambda p, c: tela_engine.get_models(p, c))
        msg = err or (_res if isinstance(_res, str) else "")
        self.tela_state()
        QMessageBox.information(self, "Tela", msg or "Done. Press Check Tela on this computer.")

    def sol_download(self):
        import ai_ui
        import video_workflows as VW
        if VW.sol_path():
            QMessageBox.information(self, "Sol-H3-VAE", "Sol-H3-VAE is already here:\n" + VW.sol_path())
            return
        _res, err = ai_ui.run_with_progress(self, "Getting Sol-H3-VAE", lambda p, c: VW.get_sol(p, c))
        msg = err or (_res if isinstance(_res, str) else "")
        if not msg:
            SETTINGS["sol_vae"] = True
            save_settings()
            self.sol_cb.setChecked(True)
        QMessageBox.information(self, "Sol-H3-VAE", msg or "Done. ComfyUI now decodes H3 clips with Sol-H3-VAE. If ComfyUI says it cannot load it, update ComfyUI and untick the box.")

    def tela_extras(self):
        import ai_ui
        import tela_engine
        miss = tela_engine.missing_extras()
        if not miss:
            QMessageBox.information(self, "LoRAs", "The extra H3 LoRAs are all here.")
            return
        if QMessageBox.question(self, "LoRAs", "Download %d LoRA file(s), about %.1f GB?\n\nUse only one speed LoRA at a time. The fused turbo model already contains one." % (len(miss), sum(f[3] for f in miss))) != QMessageBox.StandardButton.Yes:
            return
        _res, err = ai_ui.run_with_progress(self, "Getting H3 LoRAs", lambda p, c: tela_engine.get_extras(p, c))
        QMessageBox.information(self, "LoRAs", err or (_res if isinstance(_res, str) else "") or "Done. The LoRAs are in your LoRA lists.")

    def tela_check(self):
        import ai_ui
        import tela_engine
        res, err = ai_ui.run_with_progress(self, "Checking Tela", lambda p, c: (tela_engine.ensure_ffmpeg(lambda t: p(0.0, t), c), tela_engine.doctor())[1])
        ok, txt = res if isinstance(res, tuple) else (False, err or "No answer.")
        bad = [" ".join(l.split()) for l in txt.splitlines() if "missing" in l or "not found" in l]
        box = QMessageBox(self)
        box.setWindowTitle("Tela")
        box.setIcon(QMessageBox.Icon.Information if ok else QMessageBox.Icon.Warning)
        e_ = tela_engine.env()
        info = "\nModel folder Tela reads besides its own: %s\nTela's own folder: %s (%s)" % (e_.get("TELA_COMFY_PICK", "none found"), tela_engine.models_home(), "all files here" if tela_engine.models_ready() else "files missing: press Get Tela models")
        box.setText(("Tela works on this computer." if ok else "Tela reported a problem.") + ("\n\n" + "\n".join(bad) if bad else "") + "\n" + info)
        box.setDetailedText(txt)
        box.exec()

    def install_engine(self):
        """One click: downloads and unpacks the engine with a progress window. Returns True when it is ready."""
        import ai_ui
        import engine
        _res, err = ai_ui.run_with_progress(self, "Installing the engine", lambda p, c: engine.install(p, c))
        self.refresh_engine_state()
        if err or not engine.installed():
            QMessageBox.warning(self, "Engine", (err or "The engine could not be installed.") + "\n\nPress the button again to carry on where it stopped.")
            return False
        return True

    def start_comfy(self):
        self.save_comfy()
        self.comfy_msg.setText("Starting ComfyUI... this can take a minute.")
        QApplication.processEvents()
        m = ensure_comfy(SETTINGS["comfy_url"], SETTINGS["comfy_dir"])
        self.comfy_msg.setText(m or "ComfyUI is running.")
        self.refresh_comfy_state()

    def _toggle_key(self, on):
        self.key_ed.setEchoMode(QLineEdit.EchoMode.Normal if on else QLineEdit.EchoMode.Password)
        self.key_show.setText("Hide" if on else "Show")

    def save_or_key(self):
        import cloud_llm
        k = self.or_ed.text().strip()
        if not k:
            return
        try:
            cloud_llm.set_api_key("openrouter", k)
        except Exception as ex:
            QMessageBox.warning(self, APP_NAME, "The key could not be saved safely:\n%s" % ex)
            return
        self._refresh_or_msg()
        self.refresh_status()
        try:
            import openrouter
            self._or_models_th = _Bg(lambda: (openrouter.image_models(force=True), openrouter.video_models(force=True)), self)
            self._or_models_th.start()      # fetch OpenRouter's picture model list once, so new models appear
            QTimer.singleShot(4000, lambda: cloud_catalog.apply(cloud_catalog.load(CATALOG_FILE)))
        except Exception:
            pass

    def remove_or_key(self):
        import cloud_llm
        cloud_llm.set_api_key("openrouter", "")
        self.or_ed.clear()
        self._refresh_or_msg()
        self.refresh_status()

    def test_or_key(self):
        import openrouter
        k = self.or_ed.text().strip() or openrouter.key()
        if not k:
            self.or_msg.setText("Paste a key first.")
            return
        self.or_msg.setText("Asking OpenRouter...")
        th = _Bg(lambda: _or_check(k), self)
        th.got.connect(lambda r: self.or_msg.setText(r or "Could not test the key."))
        th.finished.connect(th.deleteLater)
        th.start()
        self._or_th = th

    def _or_cheap(self, on):
        SETTINGS["or_cheapest"] = bool(on)
        save_settings()

    def _or_pref(self, on):
        import openrouter
        openrouter.set_prefer(on)

    def _refresh_or_msg(self):
        try:
            import openrouter
            if openrouter.has_key() and not self.or_ed.text():
                self.or_ed.setText(openrouter.key())
            self.or_msg.setText("An OpenRouter key is saved. Picture models and the writing assistant use it first." if openrouter.has_key() else "No OpenRouter key saved yet.")
        except Exception:
            pass

    def save_key(self):
        k = self.key_ed.text().strip()
        if not k:
            return
        try:
            SETTINGS["key_enc"] = secrets_store.protect(k)
        except Exception as ex:
            QMessageBox.warning(self, APP_NAME, "The key could not be saved safely:\n%s" % ex)
            return
        save_settings()
        self._refresh_key_msg()
        self.refresh_status()
        self.catalog_refresh(False)

    def remove_key(self):
        SETTINGS.pop("key_enc", None)
        save_settings()
        self.key_ed.clear()
        self._refresh_key_msg()
        self.refresh_status()

    def _refresh_key_msg(self):
        try:
            if SETTINGS.get("key_enc") and not self.key_ed.text():
                self.key_ed.setText(secrets_store.unprotect(SETTINGS.get("key_enc", "")) or "")      # the saved key shows (hidden dots until you press Show)
        except Exception:
            pass
        self.key_msg.setText("A key is saved. Cloud models are ready." if SETTINGS.get("key_enc") else "No key saved yet. Paste one above to use cloud models.")

    def _engine_idle(self):
        if getattr(self, "_idle_busy", False) or _COMFY.get("proc") is None:
            return
        self._idle_busy = True
        th = _Bg(engine_idle_tick, self)
        th.got.connect(lambda _r: setattr(self, "_idle_busy", False))
        th.finished.connect(lambda: setattr(self, "_idle_busy", False))
        self._idle_th = th
        th.start()

    def refresh_balance(self, delay=300):
        """Live balance: now, a moment after every run, and once a minute."""
        self._bal_t.start(delay)

    def _or_balance_now(self):
        import openrouter
        k = openrouter.key()
        if not k:
            self.or_bal.hide()
            return
        if getattr(self, "_orb_busy", False):
            return
        self._orb_busy = True
        th = _Bg(lambda: openrouter.balance(k), self)

        def done(b):
            self._orb_busy = False
            if not b:
                if not getattr(self, "_orb_last", None):
                    self.or_bal.hide()
                return
            self._orb_last = b
            if b.get("usd") is None:
                txt, tip, low = "OpenRouter  \u00b7  $%.2f used" % b.get("used", 0.0), "Spent so far with this OpenRouter key (the key has no spending limit, so no credit figure is available). Click to refresh.", False
            else:
                txt = "OpenRouter  \u00b7  $%.2f left" % b["usd"]
                tip = "Credit left on your OpenRouter %s. Add credit at openrouter.ai/credits. Click to refresh." % b["what"]
                low = b["usd"] < 1.0
            col = "#d9822b" if low else "#cdb675"
            self.or_bal.setText(txt)
            self.or_bal.setToolTip(tip)
            self.or_bal.setStyleSheet(look.theme_qss("QPushButton{background:transparent;border:1px solid #2a2721;border-radius:14px;color:%s;font-weight:600;padding:5px 14px;}QPushButton:hover{border-color:%s;}" % (col, col)))
            self.or_bal.show()
        th.got.connect(done)
        th.finished.connect(th.deleteLater)
        self._orb_th = th
        th.start()

    def _balance_now(self):
        self._or_balance_now()
        key = self.comfy_key()
        if not key:
            self.bal.hide()
            return
        if getattr(self, "_bal_busy", False):
            return
        self._bal_busy = True
        th = _Bg(lambda: cloud_client.balance(key), self)

        def done(b):
            self._bal_busy = False
            if not b:
                if not getattr(self, "_bal_last", None):
                    self.bal.hide()
                return
            self._bal_last = b
            low = b["usd"] < 1.0
            col = "#d9822b" if low else "#cdb675"
            self.bal.setText("Comfy  \u00b7  %.0f cr  \u00b7  $%.2f left" % (b["credits"], b["usd"]))
            self.bal.setToolTip("Credits left on your Comfy account: $%.2f in total (top-ups $%.2f, plan $%.2f). Click to refresh." % (b["usd"], b["prepaid_usd"], b["plan_usd"]))
            self.bal.setStyleSheet(look.theme_qss("QPushButton{background:transparent;border:1px solid #2a2721;border-radius:14px;color:%s;font-weight:600;padding:5px 14px;}QPushButton:hover{border-color:%s;}" % (col, col)))
            self.bal.show()
        th.got.connect(done)
        th.finished.connect(th.deleteLater)
        self._bal_th = th
        th.start()

    def refresh_status(self):
        """The header pill shows whether a Comfy API key is saved (what cloud models need). Local ComfyUI is only checked on the Models page."""
        import openrouter
        ok = bool(SETTINGS.get("key_enc")) or openrouter.has_key()
        self.pill.setText("Cloud  \u00b7  " + ("ready" if ok else "add your key"))
        if getattr(self, "sb_cloud", None) is not None:
            self.sb_cloud.setText("Cloud: " + ("ready" if ok else "add your key"))
        if SETTINGS.get("key_enc") or openrouter.has_key():
            self.refresh_balance(1500)
        if not SETTINGS.get("key_enc"):
            self.bal.hide()
        if not openrouter.has_key():
            self.or_bal.hide()
        col, tx = ("#b39a55", "#1a1608") if ok else ("#8a4b3a", "#ffffff")
        self.pill.setStyleSheet(look.theme_qss("QPushButton{background:%s;border:1px solid %s;border-radius:14px;color:%s;font-weight:600;padding:5px 16px;}" % (col, col, tx)))

    def refresh_comfy_state(self):
        if getattr(self, "_st_busy", False):
            return
        self._st_busy = True
        url = comfy_target()[0]
        th = _Bg(lambda: ComfyClient(url).alive(), self)
        th.got.connect(self._comfy_state_done)
        th.finished.connect(th.deleteLater)
        self._st_th = th
        th.start()

    def _comfy_state_done(self, ok):
        self._st_busy = False
        self.comfy_state.setText("ComfyUI is running." if ok else "ComfyUI is not running (only needed for local models).")

    # ---------- gallery
    def _build_gallery(self):
        import gallery
        w, v = self.page("Gallery")
        self.gal = gallery.GalleryWidget(self, OUT_DIR, self.edit_in_render)
        v.addWidget(self.gal, 1)
        return w

    def refresh_gallery(self):
        if hasattr(self, "gal"):
            self.gal.refresh()

    def edit_in_render(self, path):
        """From the gallery: opens the picture in the Render tab with the mask brush ready (paint the part to change, write what it should become, Generate)."""
        self.load_path(path)
        self.canvas.tool = "brush"
        for b in self.tool_group.buttons():
            if b.property("tool") == "brush":
                b.setChecked(True)
        self.use_mask.setChecked(True)
        self.status.setText("Paint over the part you want to change, write what it should become in the box on the right, then press Generate. Only the painted part changes.")
        self.prompt.setFocus()

    # ---------- look
    def _refresh_project(self):
        if getattr(self, "sb_proj", None) is not None:
            lk = ""
            try:
                import node_looklock
                lk = node_looklock.lock_label(self.nodes)
            except Exception:
                lk = ""
            self.sb_proj.setText("Project: " + self.projects.name() + (("  \u00b7  " + lk) if lk else ""))

    def switch_project(self, pid):
        if pid == self.projects.get()["id"]:
            return
        if self._nodes_loaded and any(getattr(x, "busy", False) for x in self.nodes.nodes):
            self.toast("A job is still running. Wait for it, or stop it, before switching project.")
            return
        if self._nodes_loaded:
            self.nodes.save()
        self.projects.set_current(pid)
        if self._nodes_loaded:
            self.nodes.open_store(self.projects.workspace())
        else:
            self.nodes.store = self.projects.workspace()
        try:
            import node_extras
            self.nodes.credit_lab.setText(node_extras.tally_text(self.nodes))
            self.nodes.credit_lab.adjustSize()
        except Exception:
            pass
        self._refresh_project()
        self._refresh_ws_strip()
        self.show_page(self.nodes_page)
        self.toast("Workspace: %s" % self.projects.name())

    def projects_dialog(self):
        from PySide6.QtWidgets import QDialog, QListWidget, QListWidgetItem, QInputDialog
        d = QDialog(self)
        d.setWindowTitle("Projects")
        d.resize(560, 420)
        v = QVBoxLayout(d)
        v.setContentsMargins(20, 18, 20, 18)
        v.setSpacing(12)
        t = QLabel("Each project keeps its own workspace and its own credit total. Pictures stay where they are.")
        t.setWordWrap(True)
        v.addWidget(t)
        lst = QListWidget()
        v.addWidget(lst, 1)

        def fill():
            lst.clear()
            cur = self.projects.get()["id"]
            for p in self.projects.all():
                tot = self.projects.total(p["id"])
                it = QListWidgetItem("%s%s%s     %s     %s" % ("\u25cf  " if p["id"] == cur else "     ", p["name"], ("  (" + p["client"] + ")") if p.get("client") else "",
                                                          self.nodes.money(tot) if hasattr(self.nodes, "money") else "%.1f cr" % tot, p.get("created", "")))
                it.setData(Qt.ItemDataRole.UserRole, p["id"])
                lst.addItem(it)
                if p["id"] == cur:
                    lst.setCurrentItem(it)
        fill()
        row = QHBoxLayout()
        v.addLayout(row)

        def sel():
            it = lst.currentItem()
            return it.data(Qt.ItemDataRole.UserRole) if it else None

        def new():
            nm, ok = QInputDialog.getText(d, "New project", "Project name (for example the street or the client):")
            if not ok or not nm.strip():
                return
            cl, ok2 = QInputDialog.getText(d, "New project", "Client (optional):")
            pid = self.projects.add(nm, cl if ok2 else "")
            d.accept()
            self.switch_project(pid)

        def rename():
            pid = sel()
            if not pid:
                return
            nm, ok = QInputDialog.getText(d, "Rename project", "Project name:", text=self.projects.name(pid))
            if ok:
                cl, ok2 = QInputDialog.getText(d, "Rename project", "Client (optional):", text=self.projects.client(pid))
                self.projects.edit(pid, nm, cl if ok2 else None)
                fill()
                self._refresh_project()

        def open_():
            pid = sel()
            d.accept()
            if pid:
                self.switch_project(pid)
        for txt, fn in (("Open", open_), ("New project...", new), ("Rename...", rename)):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, f=fn: f())
            row.addWidget(b)
        row.addStretch(1)
        c = QPushButton("Close")
        c.clicked.connect(d.accept)
        row.addWidget(c)
        lst.itemDoubleClicked.connect(lambda _i: open_())
        d.exec()

    def quick_menu(self):
        m = QMenu(self)
        m.addSection("Go to")
        for label, _icon, attr in self.NAV:
            m.addAction(label, lambda checked=False, a=attr: self.show_page(getattr(self, a)))
        m.addSection("Do")
        m.addAction("Projects...", self.projects_dialog)
        m.addAction("Style lock: switch on or off", self._style_lock_toggle)
        m.addAction("Client pack (several views in one PDF)...", self._client_pack)
        m.addAction("Open the Site viewer", self._open_site_viewer)
        m.addAction("Open the Room viewer (walk round a 3D room, take a shot)", self._open_room_viewer)
        m.addAction("Open Photo match (3D model on a photo of the site)", self._open_photo_match)
        m.addAction("Check for new AI models", lambda: self.catalog_refresh(manual=True))
        m.addAction("Change the look...", self.pick_look)
        director = self.stack.currentWidget() is self.director_page and getattr(self, "_director_loaded", False)
        canvas = self.director if director else self.nodes
        page = self.director_page if director else self.nodes_page
        navigation = [(a.text(), a.trigger) for a in m.actions() if not a.isSeparator()]
        try:
            canvas._commands(navigation, lambda: self.show_page(page))
        finally:
            m.deleteLater()

    def _style_lock_toggle(self):
        self.show_page(self.nodes_page)
        import node_looklock
        node_looklock.toggle(self.nodes)
        self._refresh_project()

    def _client_pack(self):
        self.show_page(self.nodes_page)
        import node_extras
        node_extras.client_pack(self.nodes)

    def _open_site_viewer(self):
        self.show_page(self.nodes_page)
        import node_angle
        node_angle.open_site_viewer(self.nodes)

    def _open_room_viewer(self):
        self.show_page(self.nodes_page)
        import node_angle
        node_angle.open_room_viewer(self.nodes)

    def _open_photo_match(self):
        self.show_page(self.nodes_page)
        import node_angle
        node_angle.open_photo_match(self.nodes)

    def pick_look(self):
        m = QMenu(self)
        cur = look.look_key()
        m.addSection("Colours")
        for k, (nm, _p) in look.THEMES.items():
            a = m.addAction(("\u2713  " if k == cur else "      ") + nm)
            a.triggered.connect(lambda _=False, k=k: self.set_look(k))
        m.addSection("Buttons")
        cb = look.button_style()
        for k, nm in look.BUTTONS.items():
            a = m.addAction(("\u2713  " if k == cb else "      ") + nm)
            a.triggered.connect(lambda _=False, k=k: self.set_buttons(k))
        m.addSection("Text size")
        cs = SETTINGS.get("text_size", "normal")
        for k, nm in (("normal", "Normal"), ("large", "Larger"), ("xlarge", "Largest")):
            a = m.addAction(("\u2713  " if k == cs else "      ") + nm)
            a.triggered.connect(lambda _=False, k=k: self.set_text_size(k))
        m.addSection("Workspace background")
        for k, nm in look.GRIDS.items():
            a = m.addAction(("\u2713  " if k == look.grid_style() else "      ") + nm)
            a.triggered.connect(lambda _=False, k=k: self.set_opt("grid", k))
        m.addSection("Wires")
        for k, nm in look.WIRES.items():
            a = m.addAction(("\u2713  " if k == look.wire_style() else "      ") + nm)
            a.triggered.connect(lambda _=False, k=k: self.set_opt("wires", k))
        m.addSection("Spacing and corners")
        for k, nm in look.DENSITIES.items():
            a = m.addAction(("\u2713  " if k == look.density() else "      ") + nm)
            a.triggered.connect(lambda _=False, k=k: self.set_opt("density", k))
        m.addSection("Sound")
        a = m.addAction(("\u2713  " if SETTINGS.get("sound") else "      ") + "Soft chime when a job finishes")
        a.triggered.connect(lambda _=False: self.set_opt("sound", not SETTINGS.get("sound")))
        m.exec(self.mode_btn.mapToGlobal(self.mode_btn.rect().bottomLeft()))

    def set_opt(self, key, val):
        SETTINGS[key] = val
        save_settings()
        if key == "sound":
            if val:
                self.chime(True)
            return
        self.set_look(look.look_key())
        self._apply_density()

    def chime(self, ok=True):
        """A short, soft tone when a job finishes (a lower one when it failed); off unless switched on in the Look menu."""
        if not SETTINGS.get("sound"):
            return
        try:
            import wave, struct, math as _m
            d = os.path.join(DATA_DIR, "sounds")
            os.makedirs(d, exist_ok=True)
            fp = os.path.join(d, "ok.wav" if ok else "fail.wav")
            if not os.path.exists(fp):
                notes = ((880, 0.11), (1320, 0.2)) if ok else ((330, 0.16), (247, 0.24))
                fr = []
                for hz, sec in notes:
                    n_ = int(22050 * sec)
                    for i in range(n_):
                        env = min(1.0, i / 400.0) * (1.0 - i / float(n_)) ** 1.5
                        fr.append(int(9000 * env * _m.sin(2 * _m.pi * hz * i / 22050.0)))
                with wave.open(fp, "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(22050)
                    wf.writeframes(b"".join(struct.pack("<h", v) for v in fr))
            from PySide6.QtMultimedia import QSoundEffect
            from PySide6.QtCore import QUrl
            if not hasattr(self, "_fx"):
                self._fx = {}
            fx = self._fx.get(ok)
            if fx is None:
                fx = QSoundEffect(self)
                fx.setSource(QUrl.fromLocalFile(fp))
                fx.setVolume(0.5)
                self._fx[ok] = fx
            fx.play()
        except Exception:
            try:
                QApplication.beep()
            except Exception:
                pass

    def set_buttons(self, k):
        SETTINGS["btn"] = k
        save_settings()
        self.set_look(look.look_key())

    def _apply_text_size(self):
        k = SETTINGS.get("text_size", "normal")
        f = QApplication.instance().font()
        base = SETTINGS.get("_base_pt")
        if not base:
            base = f.pointSizeF() if f.pointSizeF() > 0 else 9.0
            SETTINGS["_base_pt"] = base
        f.setPointSizeF(base * {"normal": 1.0, "large": 1.15, "xlarge": 1.3}.get(k, 1.0))
        QApplication.instance().setFont(f)

    def set_text_size(self, k):
        SETTINGS["text_size"] = k
        self._apply_text_size()
        save_settings()
        self.set_look(look.look_key())

    def toggle_mode(self):
        self.set_look("" if look.light() else "light")

    def set_look(self, k):
        SETTINGS["mode"] = "light" if k == "light" else "dark"
        SETTINGS["theme"] = "" if k in ("", "light") else k
        look._TINT_CACHE.clear()
        save_settings()
        apply_look(QApplication.instance())
        look._ICON_CACHE.clear()
        for w, css in self._sheets:
            w.setStyleSheet(lq(css))
        for lab, name, col, size in self._icons:
            lab.setPixmap(look.icon_pixmap(name, col, size, 4))
        self._style_header()
        self._style_sidebar()
        self._refresh_ws_strip()
        self.nodes.restyle()
        if hasattr(self, "director"):
            self.director.restyle()
        self.refresh_recent()
        self.refresh_status()

    # ---------- updates (same system as the Practice Suite: full installer or quick code update)
    def show_version(self):
        QMessageBox.information(self, APP_NAME, "Running: %s\nInstaller: %s\nCode update in use: %s" % (UC.vtext(UC.app_version()), UC.vtext(UC.installed_version()), os.environ.get("MOT_CODE_VER", "-")))

    def gh_settings(self):
        self.gh_check(manual=True)

    def gh_check(self, manual=False):
        if self._gh_busy:
            return
        self._gh_busy = True
        th = UC._GhThread("check", UC.gh_repo_name(), SETTINGS.get("gh_token", ""), parent=self)
        self._gh_th = th

        def done(res, err):
            self._gh_busy = False
            if err:
                if manual:
                    QMessageBox.information(self, APP_NAME, "Could not check for updates.\n" + err)
                return
            cur = UC.app_version()
            if cur and res["ver"] > cur:
                self._gh_new = res
                self._update_ready = True
                self.update_btn.setText("\u27F3  Update available (you have %s, new version %s) - click to update" % (UC.vtext(cur), UC.vtext(res["ver"])))
                self.update_btn.show()
                if manual:
                    QMessageBox.information(self, APP_NAME, "Version %s is available (you have %s). Click the red update button at the bottom." % (UC.vtext(res["ver"]), UC.vtext(cur)))
                else:
                    self._offer_update(res)
            else:
                if manual:
                    self.toast("You have the latest version (%s)." % UC.vtext(cur))
                self._engine_hook(manual)
        th.done.connect(done)
        th.start()

    def _engine_hook(self, manual):
        """the 3D engine of MOT Forge updates with the same Update: look for a newer one (once a day on its own, always when asked)"""
        import threading
        import time as _t
        import engine_update as EU
        if not manual and _t.time() - float(SETTINGS.get("engine_check_ts", 0)) < 86400:
            return
        SETTINGS["engine_check_ts"] = _t.time()
        box = {}
        threading.Thread(target=lambda: box.update(res=EU.newer_available(), done=True), daemon=True).start()
        tm = QTimer(self)

        def poll():
            if not box.get("done"):
                return
            tm.stop()
            tm.deleteLater()
            if box.get("res"):
                EU.run_dialog(self, quiet=True)
            elif manual:
                self.toast("The 3D engine is up to date (%s)." % (EU.installed_version() or "built in"))
        tm.timeout.connect(poll)
        tm.start(500)

    def _offer_update(self, res):
        if getattr(self, "_offered", None) == res["ver"]:
            return
        self._offered = res["ver"]
        mb = QMessageBox(self)
        mb.setIcon(QMessageBox.Icon.Information)
        mb.setWindowTitle("New update")
        mb.setText("A new version of %s is ready: %s (you have %s)." % (APP_NAME, UC.vtext(res["ver"]), UC.vtext(UC.app_version())))
        mb.setInformativeText("Update now? The program opens again by itself. Choose Later to keep working; the red update button at the bottom stays until you update.")
        now_b = mb.addButton("Update now", QMessageBox.ButtonRole.AcceptRole)
        mb.addButton("Later", QMessageBox.ButtonRole.RejectRole)
        mb.exec()
        if mb.clickedButton() is now_b:
            self._gh_install()

    def update_now(self):
        if self._gh_new:
            self._gh_install()
        else:
            self.gh_check(manual=True)

    def _download(self, info, dest):
        dlg = QProgressDialog("Downloading version %s..." % UC.vtext(info["ver"]), "Cancel", 0, 100, self)
        dlg.setWindowModality(Qt.WindowModality.WindowModal)
        dlg.setMinimumDuration(0)
        th = UC._GhThread("download", UC.gh_repo_name(), SETTINGS.get("gh_token", ""), info["asset_id"], dest, parent=self)
        self._gh_th = th
        st = {"err": None, "path": None, "fin": False}
        th.prog.connect(lambda g, t: dlg.setValue(int(100 * g / t)) if t else None)
        dlg.canceled.connect(lambda: setattr(th, "stop", True))

        def done(res, err):
            st.update(fin=True, path=res, err=err)
        th.done.connect(done)
        th.start()
        while not st["fin"]:
            QApplication.processEvents()
            th.wait(40)
        dlg.close()
        if st["err"] or not st["path"]:
            self.update_btn.setText("\u27F3  Update failed - click to retry")
            if st["err"] and st["err"] != "Cancelled.":
                QMessageBox.warning(self, APP_NAME, "The update could not be downloaded:\n" + st["err"])
            return None
        return st["path"]

    def _gh_install(self):
        info = self._gh_new
        if info.get("alt"):
            mb = QMessageBox(self)
            mb.setWindowTitle("Update to %s" % UC.vtext(info["ver"]))
            mb.setText("Version %s can be installed in two ways." % UC.vtext(info["ver"]))
            mb.setInformativeText("Full update: the new installer, with everything new in it (a few minutes, the program restarts).\n\n"
                                  "Quick update: only the program code (about a minute). Anything that needs the installer waits for a later full update.")
            full_b = mb.addButton("Full update (recommended)", QMessageBox.ButtonRole.AcceptRole)
            quick_b = mb.addButton("Quick update", QMessageBox.ButtonRole.ActionRole)
            mb.addButton("Not now", QMessageBox.ButtonRole.RejectRole)
            mb.exec()
            if mb.clickedButton() is quick_b:
                info = dict(info["alt"])
            elif mb.clickedButton() is not full_b:
                return
        dest = os.path.join(tempfile.gettempdir(), info["name"])
        path = self._download(info, dest)
        if not path:
            return
        if info.get("kind") == "code":
            return self._code_install(path, info)
        ok = QProcess.startDetached(path, ["/SILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CLOSEAPPLICATIONS", "/LOG=" + os.path.join(tempfile.gettempdir(), "mcp_render_setup.log")])
        if isinstance(ok, tuple):
            ok = ok[0]
        if ok:
            self.hide()
            QTimer.singleShot(600, lambda: os._exit(0))
        else:
            QMessageBox.warning(self, APP_NAME, "The installer could not be started:\n" + path)

    def _code_install(self, zip_path, info):
        import shutil
        import zipfile
        d = UC.code_update_dir()
        tmp = d + ".new"
        try:
            shutil.rmtree(tmp, ignore_errors=True)
            with zipfile.ZipFile(zip_path) as z:
                names = z.namelist()
                if "meta.json" not in names or "mot_studio_render.py" not in names:
                    raise RuntimeError("The update file is not complete.")
                z.extractall(tmp)
            UC._precompile(tmp)
            UC.install_code_folder(tmp, d)
        except Exception as ex:
            shutil.rmtree(tmp, ignore_errors=True)
            self.update_btn.setText("\u27F3  Update failed - click to retry")
            QMessageBox.warning(self, APP_NAME, "The update could not be installed:\n%s" % ex)
            return
        self.restart_app()

    def restart_app(self):
        args = ["--after-update"]
        if FROZEN:
            ok = QProcess.startDetached(sys.executable, args)
        else:
            ok = QProcess.startDetached(sys.executable, [os.path.join(os.path.dirname(os.path.abspath(__file__)), "launcher.py")] + args)
        if isinstance(ok, tuple):
            ok = ok[0]
        if ok:
            self.hide()
            QTimer.singleShot(400, lambda: os._exit(0))

    def _adm_show(self):
        """Administrator only: the Users button (with the number of people waiting); the panel opens by itself when someone is waiting."""
        n = self._adm_n
        self.users_btn.setText("Admin  \u2022  %d waiting" % n if n else "Admin")
        self.users_btn.setStyleSheet(look.theme_qss("QPushButton{background:#2e2818;border:1px solid #b39a55;border-radius:14px;color:#f3ecd5;font-weight:700;padding:5px 14px;}"
                                     "QPushButton:hover{background:#3a3320;border:1px solid #e0cf94;}" if n else ""))
        self.users_btn.show()
        if n and not getattr(self, "_adm_opened", False):
            self._adm_opened = True
            QTimer.singleShot(600, self.users_btn.click)

    def sign_out(self):
        if QMessageBox.question(self, "MOT Studio Render", "Sign out of %s?\nThe program closes and opens again at the sign-in screen." % (SETTINGS.get("acct_email") or "this account")) != QMessageBox.StandardButton.Yes:
            return
        if self.close():                     # closeEvent asks about running downloads and can refuse
            import account
            account.forget()
            QProcess.startDetached(sys.executable, sys.argv[1:] if FROZEN else sys.argv)

    def _link_flora(self):
        """MOT Flora, when it is installed, sends plants and pictures here and follows the scene of MOT Forge"""
        try:
            import flora_link
            self.flora_link = flora_link.install(self, DATA_DIR)
        except Exception as e:
            print("flora link:", e)

    def closeEvent(self, e):
        import download_manager
        if download_manager.busy():
            if QMessageBox.question(self, "Downloads", "A download is still running. Close anyway? It carries on from the same point next time.") != QMessageBox.StandardButton.Yes:
                e.ignore()
                return
            for j in list(download_manager.JOBS):
                if j.worker and j.worker.isRunning():
                    j.worker.mode = "pause"
                    j.worker.wait(15000)
        if self.flora_link is not None:
            self.flora_link.stop()
        stop_engine()
        super().closeEvent(e)


def crash_log():
    """If the program dies without a message, the place where it stood is written to program_crash.log in its data folder. A start that is not followed
    by an 'end' line was a crash or a forced close."""
    try:
        import atexit
        import faulthandler
        import update_core as UC
        path = os.path.join(DATA_DIR, "program_crash.log")
        if os.path.exists(path) and os.path.getsize(path) > 400000:
            os.replace(path, path + ".old")
        f = open(path, "a", encoding="utf-8")
        f.write("\n=== start %s, version %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), UC.vtext(UC.app_version())))
        f.flush()
        faulthandler.enable(file=f, all_threads=True)
        atexit.register(lambda: (f.write("=== end %s\n" % time.strftime("%Y-%m-%d %H:%M:%S")), f.flush()))
        crash_log.file = f
    except Exception:
        pass


def main():
    try:
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    except Exception:
        pass
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)      # the 3D views share their graphics; it only counts before the application exists
    app = QApplication.instance() or QApplication(sys.argv)
    crash_log()
    load_settings()
    app.setWindowIcon(look.app_icon())
    try:
        import engine_guard
        engine_guard.clear_orphan(DATA_DIR)                # an engine left running by an earlier run (crash, forced close) is stopped
        engine_guard.register_exit(lambda: _COMFY.get("proc"))
    except Exception:
        pass
    try:
        import button_fx
        button_fx.install(app)                        # the same soft glow on every button as the Practice Suite
    except Exception:
        pass
    apply_look(app)
    import account
    account.SETTINGS, account.save_settings = SETTINGS, save_settings
    spl0 = getattr(app, "_splash", None)
    if spl0 is not None:
        spl0.hide()                                   # the sign-in window shows first; the splash comes back after
    if not account.gate(app):
        sys.exit(0)
    if spl0 is not None:
        # Also refresh the early splash on installations using a code update.
        import studio_splash
        spl0.paintEvent = lambda event: studio_splash.paint(spl0)
        spl0.t.restart()
        spl0.show()
    win = MainWindow()
    if PROFILE:
        win.setWindowTitle(win.windowTitle() + "  [" + PROFILE + "]")
    app.aboutToQuit.connect(lambda: win._nodes_loaded and win.nodes.save())
    app.aboutToQuit.connect(lambda: getattr(win, "_director_loaded", False) and win.director.save())
    try:
        av = app.primaryScreen().availableGeometry()
        win.resize(min(1400, av.width() - 40), min(860, av.height() - 60))
    except Exception:
        win.resize(1300, 800)
    spl = getattr(app, "_splash", None)

    def reveal():
        if win.isVisible():
            return
        win.show()
        if spl is not None:
            an = QVariantAnimation(spl)
            an.setStartValue(1.0)
            an.setEndValue(0.0)
            an.setDuration(320)
            an.valueChanged.connect(lambda v: spl.setWindowOpacity(float(v)))
            an.finished.connect(spl.close)
            an.start()
            spl._fade = an
    if spl is not None and hasattr(spl, "t"):
        spl.mousePressEvent = lambda event: reveal()
        spl.keyPressEvent = lambda event: reveal()
        QTimer.singleShot(max(0, 2300 - spl.t.elapsed()), reveal)      # the splash stays long enough to enjoy the animation
    else:
        reveal()
    if FROZEN:
        QTimer.singleShot(4000, win.gh_check)
        t = QTimer(win)
        t.timeout.connect(lambda: (not win._update_ready) and win.gh_check())
        t.start(30 * 60 * 1000)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
