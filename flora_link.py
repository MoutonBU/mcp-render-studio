"""The link with MOT Flora, which is a program of its own. The two talk through one folder, MOT_Studio_Render/flora_link:
  render.json            this program touches it every few seconds while it is open
  want.json              MOT Flora touches it while it follows the scene of MOT Forge
  forge/scene.glb        that scene, and forge/state.json, which counts up with every change
  inbox/<id>/<file>      a plant for MOT Forge or a picture for the Workspace, and inbox/<id>.json, written last, which says what it is"""
import json
import os
import shutil
import time
import uuid

from PySide6.QtCore import QObject, QTimer

KINDS = {"forge": (".glb",), "work": (".png", ".jpg", ".jpeg", ".webp")}


def link_folder():
    return os.environ.get("MOT_FLORA_LINK") or os.path.join(os.path.expanduser("~"), "MOT_Studio_Render", "flora_link")


def swap(tmp, path):
    """puts a finished file in its place, also while the other program is just reading the old one"""
    for _ in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            time.sleep(.02)
    os.replace(tmp, path)


def put(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + "." + uuid.uuid4().hex[:6]
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f)
    swap(tmp, path)


def get(path):
    try:
        with open(path, encoding="utf-8") as f:
            o = json.load(f)
        return o if isinstance(o, dict) else {}
    except (OSError, ValueError):
        return {}


class FloraLink(QObject):
    """to_forge(path) and to_work(path) show what MOT Flora sent; forge() gives the open MOT Forge window or None, open_forge() opens it."""

    def __init__(self, parent, keep, to_forge, to_work, forge, open_forge, say, engine=None):
        super().__init__(parent)
        self.keep, self.to, self.forge, self.open_forge, self.say, self.engine = keep, {"forge": to_forge, "work": to_work}, forge, open_forge, say, engine
        self.busy = self.reading = False
        self.turn, self.opened, self.seen, self.sent, self.beat, self.used = 0, 0, None, None, 0, 0
        self.count = int(time.time())                        # goes up with every change, also over two starts
        self.timer = QTimer(self)
        self.timer.setInterval(700)
        self.timer.timeout.connect(self.look)

    def start(self):
        self.timer.start()
        self.look()

    def look(self):
        if self.busy:                                        # a message box of MOT Forge is open
            return
        self.busy = True
        try:
            if time.time() - self.beat > 5:
                self.beat = time.time()
                put(os.path.join(link_folder(), "render.json"), {"time": self.beat})
            self.take()
            self.scene()
        except Exception as e:                               # a full or locked disk must never stop the program
            print("flora link:", e)
        finally:
            self.busy = False

    # ---- what MOT Flora sends
    def take(self):
        box = os.path.join(link_folder(), "inbox")
        try:
            notes = [os.path.join(box, n) for n in os.listdir(box) if n.endswith(".json")]
        except OSError:
            return
        for note in sorted(notes, key=os.path.getmtime):
            job, folder = get(note), note[:-5]
            os.remove(note)                                  # once only, whatever happens next
            to, name = job.get("to"), os.path.basename(str(job.get("file", "")).replace("\\", "/"))
            src = os.path.join(folder, name)
            try:
                if to not in KINDS or not name.lower().endswith(KINDS[to]) or not os.path.isfile(src):
                    continue
                path = self.keep_file(src, name)
            finally:
                shutil.rmtree(folder, ignore_errors=True)
            try:
                self.to[to](path)
                self.say("%s from MOT Flora is in %s." % (os.path.splitext(name)[0], "MOT Forge" if to == "forge" else "the Workspace"))
            except Exception as e:
                self.say("%s from MOT Flora could not be placed. %s" % (os.path.splitext(name)[0], e))

    def keep_file(self, src, name):
        """scenes and workspaces refer to the file later, so it gets a lasting place and never replaces another"""
        os.makedirs(self.keep, exist_ok=True)
        stem, ext = os.path.splitext(name)
        path, n = os.path.join(self.keep, name), 1
        while os.path.exists(path):
            n += 1
            path = os.path.join(self.keep, "%s_%d%s" % (stem, n, ext))
        shutil.move(src, path)
        return path

    # ---- the scene of MOT Forge, for MOT Flora
    def wanted(self):
        path = os.path.join(link_folder(), "want.json")
        try:
            if time.time() - os.stat(path).st_mtime > 15:
                return 0
        except OSError:
            return 0
        return get(path).get("open") or 0

    def scene(self):
        want = self.wanted()
        if not want:
            self.opened = 0
            if self.engine is not None and self.used and not self.reading and time.time() - self.used > 120:
                self.engine.stop()                           # gives its memory back; the next change starts it again
                self.engine, self.used = None, 0
            return
        if want != self.opened:                              # the button was pressed in MOT Flora
            self.opened, self.seen, self.sent = want, None, None
            self.turn += 1
            if self.forge() is None:
                self.open_forge()
        w = self.forge()
        if self.reading and getattr(self.engine, "state", "") == "off":      # it stopped before it could answer
            self.reading, self.used = False, time.time()
            return self.tell(error="The 3D engine did not start. Change something in MOT Forge to try again.")
        if w is None or self.reading:
            return
        try:
            specs, _ = w._scene_parts(False)
        except Exception:
            return                                           # a shape is half made; look again in a moment
        for sp in specs:
            if sp.get("src"):
                try:
                    sp["mtime"] = os.path.getmtime(sp["src"])
                except OSError:
                    pass
        now = json.dumps(specs, sort_keys=True, default=str)
        still, self.seen = now == self.seen, now
        if not still or now == self.sent:
            return
        self.sent = now
        if not any(s.get("visible", True) for s in specs):
            return self.tell(empty=True)
        self.read(specs, w)

    def tell(self, empty=False, error=""):
        self.count += 1
        put(os.path.join(link_folder(), "forge", "state.json"), {"n": self.count, "time": time.time(), "empty": empty, "error": error})

    def read(self, specs, w):
        if self.engine is None:                              # one of its own, so MOT Forge can carry on meanwhile
            import forge_engine
            self.engine = forge_engine.Engine(w.engine.settings)
        if not self.engine.available():
            return self.tell(error="MOT Studio Render needs its 3D engine for this. Update it with the full installer.")
        out = os.path.join(link_folder(), "forge", "scene.glb")
        os.makedirs(os.path.dirname(out), exist_ok=True)
        tmp, turn, self.reading = out[:-4] + "_new.glb", self.turn, True

        def done(r):
            self.reading, self.used = False, time.time()
            try:
                if turn != self.turn:
                    self.sent = None
                elif r.get("ok"):
                    swap(tmp, out)
                    self.tell()
                else:
                    self.tell(error="The scene of MOT Forge could not be read. %s" % str(r.get("error", "")).split(": ", 1)[-1])
            except OSError as e:
                self.sent = None
                print("flora link:", e)
        self.engine.request({"cmd": "scene_glb", "specs": specs, "path": tmp}, done, key="scene")

    def stop(self):
        self.timer.stop()
        if self.engine is not None:
            self.engine.stop()
        try:
            os.remove(os.path.join(link_folder(), "render.json"))      # MOT Flora then knows at once
        except OSError:
            pass


def install(win, data_dir):
    """called once by the main window"""
    import forge_window
    link = FloraLink(win, os.path.join(data_dir, "flora", "sent"),
                     to_forge=lambda path: forge_window.open_forge(win)._place_usd(path),
                     to_work=lambda path: win.nodes.add_image(path, win.nodes._view_center()),
                     forge=lambda: forge_window._WIN[0] if forge_window._WIN and forge_window._WIN[0].isVisible() else None,
                     open_forge=lambda: forge_window.open_forge(win), say=win.toast)
    link.start()
    return link
