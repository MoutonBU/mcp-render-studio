"""Decode saved-project previews away from the GUI. QPixmaps stay on the GUI thread."""
import os
from collections import OrderedDict
from functools import lru_cache
from PySide6.QtCore import QObject, Signal, Slot, QThreadPool, Qt
from PySide6.QtGui import QImage, QPixmap


def stamp(path):
    try:
        st = os.stat(path)
        return path, st.st_size, st.st_mtime_ns
    except OSError:
        return path, 0, 0


@lru_cache(maxsize=512)
def probe(stamped):
    import node_media, subprocess
    return subprocess.run([node_media.ffmpeg_exe(), "-hide_banner", "-i", stamped[0]],
                          capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                          timeout=15).stderr.decode(errors="replace")


class Loader(QObject):
    ready = Signal(object, object)

    def __init__(self):
        super().__init__()
        self.pool = QThreadPool(self)
        self.pool.setMaxThreadCount(3)
        self.pending = {}
        self.cache = OrderedDict()
        self.ready.connect(self.deliver, Qt.ConnectionType.QueuedConnection)
        from PySide6.QtCore import QCoreApplication
        QCoreApplication.instance().aboutToQuit.connect(self.shutdown)

    def shutdown(self):
        self.pool.clear()
        self.pool.waitForDone()

    @Slot(object, object)
    def deliver(self, key, image):
        callbacks = self.pending.pop(key, [])
        if image is not None and not image.isNull() and key[0]=="take":
            self.cache[key] = image
            if len(self.cache)>128:
                self.cache.popitem(last=False)
        for done in callbacks:
            try:
                done(image)
            except RuntimeError:
                pass  # owner was deleted during a project switch

    def request(self, key, work, done):
        if key in self.cache:
            done(self.cache[key])
            return
        if key in self.pending:
            self.pending[key].append(done)
            return
        self.pending[key] = [done]
        def run():
            try:
                image = work()
            except Exception:
                image = None
            self.ready.emit(key, image)
        self.pool.start(run, 1 if key[0]=="frame" else 0)


_loader = None


def request(*args):
    global _loader
    if _loader is None:
        _loader = Loader()
    _loader.request(*args)


def picture(card, path, poster=False):
    from node_canvas import _thumb_load, _THUMB_MEM
    from PySide6.QtGui import QImageReader
    store = card.canvas.store
    key = stamp(path)
    if key[1]==0:
        return False
    if not poster:
        size = QImageReader(path).size()
        if not size.isValid():
            return False
        card.path = path
        card.after_picture(size)
    card.pix = None
    def done(img):
        if getattr(card, "poster" if poster else "path", None)==path and img is not None and not img.isNull():
            card.pix = QPixmap.fromImage(img)
            card.update()
    cached = _THUMB_MEM.get((path,key[2],key[1]))
    if cached:
        done(cached[0])
    else:
        request(("image",key), lambda: _thumb_load(path,store)[0], done)
    return True
