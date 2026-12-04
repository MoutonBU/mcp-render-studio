"""The Neural Enhancer card: NVIDIA DLSS 5 neural rendering, ray reconstruction and RTX upscaling through Visual Enhancer, for a picture or a clip.
One card for both: connect a picture and it gives a picture, connect a video and it gives a video. Visual Enhancer is fetched once, by the program itself,
from its author's Releases page (it is not bundled: its license asks for written permission to redistribute it)."""
import os
import shutil
import tempfile

from PySide6.QtWidgets import QMessageBox

import video_enhance as VE
from node_canvas import COSTERS, EXTRA_ENTRIES, RUNNERS, GenNode, NodeCanvas
from node_media import combo, local_call, make_poster, new_video_path, pics_in, video_paint, video_show, videos_in

VIDEO_EXT = (".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v")


class EnhanceNode(GenNode):
    """Neural Enhancer: after a generated or uploaded picture or clip."""
    kind = "rtx"
    in_types = ("image", "video")
    single_input = True
    PANEL_H = 104

    @property
    def out_type(self):
        return "video" if self.wires_in("video") else "image"

    @property
    def is_video(self):
        return self.out_type == "video"

    def build_panel(self):
        t = self.canvas.touch
        self.prompt.hide()
        self.model.hide()
        self.mode = combo([], t)
        self.mode.setToolTip("Neural rendering and ray reconstruction improve light and material realism. Upscale makes it bigger.\n"
                             "Needs an NVIDIA RTX card. The first run downloads Visual Enhancer (about 0.8 GB, once).")
        self.scale = combo(VE.SCALES, t)
        self.scale.setToolTip("How many times bigger (for the upscale modes)")
        self.fpsb = combo(VE.FPS, t)
        self.fpsb.setToolTip("Frames per second for Smooth motion (needs an RTX 40 or 50 card)")
        self.mode.currentIndexChanged.connect(lambda _=0: self.sync_opts())
        self.row.insertWidget(0, self.mode, 1)
        self.row.insertWidget(1, self.scale)
        self.row.insertWidget(2, self.fpsb)
        self._flavour = None
        self.set_flavour("image")

    def set_flavour(self, kind, keep_code=None):
        """The mode list follows what is connected: pictures and clips each get the modes that make sense for them."""
        if kind == self._flavour:
            return
        code = keep_code if keep_code is not None else (self.mode.currentData() if self.mode.count() else 0)
        self._flavour = kind
        self.mode.blockSignals(True)
        self.mode.clear()
        for lab, c in (VE.PIC_MODES if kind == "image" else VE.VID_MODES):
            self.mode.addItem(lab, c)
        i = self.mode.findData(code)
        self.mode.setCurrentIndex(i if i >= 0 else 0)
        self.mode.blockSignals(False)
        self.sync_opts()

    def sync_opts(self):
        c = self.mode.currentData()
        self.scale.setVisible(c in (2, 3))
        self.fpsb.setVisible(c == 4)
        try:
            self.fit_rows()
        except Exception:
            pass

    def inputs_changed(self):
        kind = "video" if self.wires_in("video") else "image"
        self.set_flavour(kind)
        for w in [w for w in self.wires if w.src is self and self.out_type not in w.dst.in_types]:
            self.canvas._drop_wire(w)                                      # a card after this one that cannot take the new kind of result is let go
        self.update()

    def shown_video(self):
        return bool(self.path) and self.path.lower().endswith(VIDEO_EXT)

    def show_value(self, v):
        if str(v).lower().endswith(VIDEO_EXT):
            video_show(self, v)
        else:
            GenNode.show_value(self, v)

    def paint_body(self, p, ir, c):
        if self.shown_video():
            video_paint(self, p, ir, c)
        else:
            GenNode.paint_body(self, p, ir, c)

    fill_models = lambda self, names, keep="": None             # noqa: E731

    def empty_text(self):
        return "Connect a picture or a video,\nchoose what to do, then press Enhance"

    def run_label(self):
        return "Enhance"

    def extra_json(self):
        return dict(mode=self.mode.currentData(), flavour=self._flavour, scale=self.scale.currentIndex(), fps=self.fpsb.currentIndex())

    def load_extra(self, d):
        if d.get("flavour") in ("image", "video"):
            self._flavour = None
            self.set_flavour(d["flavour"], keep_code=int(d.get("mode", 0)))
        self.scale.setCurrentIndex(int(d.get("scale", 0)))
        self.fpsb.setCurrentIndex(int(d.get("fps", 0)))
        self.sync_opts()


def _need_engine(c):
    """True when Visual Enhancer is ready or the person agreed to fetch it (the fetch itself runs with the card's progress)."""
    if VE.ve_cli_path():
        return True
    return QMessageBox.question(c.window(), "Neural enhancer",
                                "The neural enhancer needs Visual Enhancer, a free tool by Merserk that runs NVIDIA DLSS on your RTX card. "
                                "The program fetches it once from the author's own page (github.com/%s), about 0.8 GB, and keeps it. Download it now?" % VE.REPO) == QMessageBox.StandardButton.Yes


def _have_engine(prog, stopped):
    if not VE.ve_cli_path():
        prog("Getting Visual Enhancer (once)...")
        VE.install_ve(lambda f, t: prog("%s  %d%%" % (t, int(f * 100))), None)


def run_enhance(c, g):
    vs, pics = videos_in(c, g), pics_in(c, g)
    if not vs and not pics:
        g.status.setText("Connect a picture or a video first.")
        return False
    if not _need_engine(c):
        return False
    mode, scale, fps = g.mode.currentData(), g.scale.currentText(), g.fpsb.currentText()
    label = g.mode.currentText().split(" (")[0].split(",")[0]
    if vs:
        src, out = vs[0].path, new_video_path(c, "enhanced")

        def work(prog):
            _have_engine(prog, lambda: c._stopped)
            tmp = tempfile.mkdtemp()
            res = VE.ve_run(VE.ve_command("video", mode, src, "@out", scale, fps), prog, lambda: c._stopped, VE.VID_EXT, label, tmp)
            shutil.copyfile(res, out)
            shutil.rmtree(tmp, ignore_errors=True)
            make_poster(out)
            return out
        return local_call(c, g, work, g.add_result, "Done. Double-click to play.")
    src = pics[0].path

    def work_img(prog):
        _have_engine(prog, lambda: c._stopped)
        tmp = tempfile.mkdtemp()
        res = VE.ve_run(VE.ve_command("image", mode, src, "@out", scale), prog, lambda: c._stopped, VE.PIC_EXT, label, tmp)
        out = c.win.save_results([open(res, "rb").read()], "Enhanced")
        shutil.rmtree(tmp, ignore_errors=True)
        return out[0]
    return local_call(c, g, work_img, g.add_result, "Done. Saved in Pictures > MOT Studio Render.")


NodeCanvas.TOOLS.update({"rtx": (EnhanceNode, "Neural Enhancer"), "rtximg": (EnhanceNode, "Neural Enhancer"), "rtxvid": (EnhanceNode, "Neural Enhancer")})   # the two older kinds still open
RUNNERS.update({"rtx": run_enhance})
COSTERS.update({"rtx": lambda c, g: "Free (this computer)"})
EXTRA_ENTRIES.append(("rtx", "Neural enhancer", "DLSS neural rendering and upscaling for a picture or a video (on this computer, RTX card)", ("image", "video")))
