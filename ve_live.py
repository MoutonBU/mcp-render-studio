"""Live preview for the Video Upscaler card: one frame of the connected clip is put through the chosen settings and shown in the card's player.
Instant (ffmpeg): size, sharpen, grain. With 'Preview with Visual Enhancer' the neural rendering and the upscaler also run on that one frame."""
import glob
import os
import subprocess
import tempfile
import threading
import time

from PySide6.QtCore import QObject, QTimer, Signal

import ve_tools as VT


class Live(QObject):
    done = Signal(str, int, str)                               # picture path, request number, note

    def __init__(self, node):
        super().__init__()
        self.node = node
        self.n = 0
        self.src = ""
        self.frame = ""
        self.dir = tempfile.mkdtemp(prefix="mot_live_")
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self._go)
        self.use_ve = False
        self.done.connect(self._shown)

    def ask(self, use_ve=False, delay=250):
        """Settings moved: render a new preview shortly (a quick run of changes becomes one preview)."""
        self.use_ve = bool(use_ve)
        self.timer.start(0 if use_ve else delay)

    def _go(self):
        nd = self.node
        import node_media
        vs = node_media.videos_in(nd.canvas, nd)
        if not vs:
            nd.status.setText("Connect a video first, then the preview shows here.")
            return
        o = VT.merged(nd.ve)
        import re
        o["target"] = int(re.match(r"\d+", nd.target.currentText()).group())
        eng = nd.mode.currentIndex()
        if eng == 1 and o["sharp"] == "off":
            o["sharp"], o["sharp_amount"] = "unsharp", 50
        self.n += 1
        k, use_ve, src = self.n, self.use_ve, vs[0].path
        threading.Thread(target=self._work, args=(k, src, o, eng, use_ve), daemon=True).start()

    def _frame(self, src):
        if src == self.src and os.path.exists(self.frame):
            return self.frame
        import node_media
        import node_vedit
        secs, _w, _h = node_vedit._clip_info(src)
        t = min(1.0, max(0.0, secs / 2.0))
        fr = os.path.join(self.dir, "frame_%d.png" % int(time.time() * 1000))
        node_media.run_ffmpeg(["-ss", "%.2f" % t, "-i", src, "-frames:v", "1", fr])
        self.src, self.frame = src, fr
        return fr

    def _work(self, k, src, o, eng, use_ve):
        note = ""
        try:
            import node_media
            import video_enhance as VE
            cur = self._frame(src)
            if use_ve:
                cli = VE.ve_cli_path()
                if not cli:
                    note = "Visual Enhancer (VE_CLI.exe) was not found: size, sharpen and grain only."
                else:
                    try:
                        com = VT.common_args(o, image=True) + ["--format", "png"]
                        w0, h0 = _size(cur)
                        if o["nr_on"]:
                            cur = VT.run_ve(cli, "render", cur, VT.nr_args(o) + com, self.dir, "Neural rendering", lambda m: None, lambda: False, exts=(".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"))
                        if eng == 2:
                            cur = VT.run_ve(cli, "upscale", cur, VT.upscale_args(o, w0, h0, o["target"]) + com, self.dir, "Upscaling", lambda m: None, lambda: False, exts=(".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"))
                    except RuntimeError as ex:
                        note = "Visual Enhancer could not do this frame (%s)." % str(ex)[:100]
            w1, h1 = _size(cur)
            out = os.path.join(self.dir, "prev_%d.png" % k)
            graph, _ow, _oh = VT.finish_filter(o, w1, h1, 24)
            args = ["-i", cur, "-filter_complex", graph, "-map", "[o]", "-frames:v", "1", out]
            try:
                node_media.run_ffmpeg(args)
            except RuntimeError:
                graph, _ow, _oh = VT.finish_filter(dict(o, sharp="unsharp" if o["sharp"] == "cas" else o["sharp"]), w1, h1, 24)
                node_media.run_ffmpeg(["-i", cur, "-filter_complex", graph, "-map", "[o]", "-frames:v", "1", out])
            self.done.emit(out, k, note)
        except Exception as ex:                               # a preview must never break the card
            self.done.emit("", k, "Preview failed: %s" % str(ex)[:120])

    def _shown(self, path, k, note):
        if k != self.n:
            return                                              # a newer preview is coming
        nd = self.node
        if path and os.path.exists(path):
            from PySide6.QtCore import Qt
            from PySide6.QtGui import QImage, QPixmap
            img = QImage(path)
            if not img.isNull():
                nd.pix = QPixmap.fromImage(img.scaled(1600, 1600, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                nd.prev_on = True
                nd.prev_size = "%dx%d" % (img.width(), img.height())
                nd.update()
        if note:
            nd.status.setText(note)


def _size(path):
    from PySide6.QtGui import QImage
    i = QImage(path)
    return (i.width(), i.height()) if not i.isNull() else (1920, 1080)
