"""The Neural Enhancer cards: NVIDIA DLSS 5 neural rendering, ray reconstruction and RTX upscaling through Visual Enhancer (the user's own download),
as a step to put after a picture or a clip. One card for pictures, one for videos, same controls."""
import os
import shutil
import tempfile

from PySide6.QtWidgets import QComboBox, QPushButton

import polish
import video_enhance as VE
from node_canvas import COSTERS, EXTRA_ENTRIES, RUNNERS, GenNode, NodeCanvas
from node_media import combo, local_call, make_poster, new_video_path, pics_in, pick_ve_cli, video_paint, video_show, videos_in


class _Enhancer(GenNode):
    PANEL_H = 104
    FLAVOUR = "image"

    def build_panel(self):
        t = self.canvas.touch
        self.prompt.hide()
        self.model.hide()
        self.mode = combo(VE.PIC_MODES if self.FLAVOUR == "image" else VE.VID_MODES, t)
        self.mode.setToolTip("Neural rendering and ray reconstruction improve light and material realism. Upscale makes it bigger.\n"
                             "Needs Visual Enhancer (your own download) and an NVIDIA RTX card.")
        self.scale = combo(VE.SCALES, t)
        self.scale.setToolTip("How many times bigger (for the upscale modes)")
        self.fpsb = combo(VE.FPS, t)
        self.fpsb.setToolTip("Frames per second for Smooth motion (needs an RTX 40 or 50 card)")
        self.ve_btn = QPushButton("Find Visual Enhancer...")
        self.ve_btn.setToolTip("Pick VE_CLI.exe from your Visual Enhancer folder (once). Not bundled: download it yourself from github.com/Merserk/dlss5-visual-enhancer.")
        self.ve_btn.clicked.connect(lambda: pick_ve_cli(self))
        self.mode.currentIndexChanged.connect(lambda _=0: self.sync_opts())
        self.row.insertWidget(0, self.mode, 1)
        self.row.insertWidget(1, self.scale)
        self.row.insertWidget(2, self.fpsb)
        self.row.insertWidget(3, self.ve_btn)
        self.sync_opts()

    def sync_opts(self):
        i = self.mode.currentIndex()
        self.scale.setVisible(i in (2, 3) if self.FLAVOUR == "image" else i == 2)
        self.fpsb.setVisible(self.FLAVOUR == "video" and i == 3)
        try:
            self.fit_rows()
        except Exception:
            pass

    fill_models = lambda self, names, keep="": None             # noqa: E731

    def run_label(self):
        return "Enhance"

    def extra_json(self):
        return dict(mode=self.mode.currentIndex(), scale=self.scale.currentIndex(), fps=self.fpsb.currentIndex())

    def load_extra(self, d):
        self.mode.setCurrentIndex(int(d.get("mode", 0)))
        self.scale.setCurrentIndex(int(d.get("scale", 0)))
        self.fpsb.setCurrentIndex(int(d.get("fps", 0)))
        self.sync_opts()


class ImageEnhanceNode(_Enhancer):
    """Neural Enhancer (picture): after a generated or uploaded picture."""
    kind = "rtximg"
    out_type = "image"
    in_types = ("image",)
    single_input = True
    FLAVOUR = "image"

    def empty_text(self):
        return "Connect a picture, choose what to do,\nthen press Enhance"


class VideoEnhanceNode(_Enhancer):
    """Neural Enhancer (video): after a generated or uploaded clip."""
    kind = "rtxvid"
    out_type = "video"
    in_types = ("video",)
    single_input = True
    is_video = True
    FLAVOUR = "video"
    show_value = video_show
    paint_body = video_paint

    def empty_text(self):
        return "Connect a video, choose what to do,\nthen press Enhance"


def run_enhance_image(c, g):
    pics = pics_in(c, g)
    if not pics:
        g.status.setText("Connect a picture first.")
        return False
    src, mode, scale = pics[0].path, g.mode.currentIndex(), g.scale.currentText()
    label = g.mode.currentText().split(" (")[0].split(",")[0]

    def work(prog):
        tmp = tempfile.mkdtemp()
        cmd = VE.ve_command("image", mode, src, "@out", scale)
        res = VE.ve_run(cmd, prog, lambda: c._stopped, VE.PIC_EXT, label, tmp)
        data = open(res, "rb").read()
        out = c.win.save_results([data], "Enhanced")
        shutil.rmtree(tmp, ignore_errors=True)
        return out[0]
    return local_call(c, g, work, g.add_result, "Done. Saved in Pictures > MOT Studio Render.")


def run_enhance_video(c, g):
    vs = videos_in(c, g)
    if not vs:
        g.status.setText("Connect a video first.")
        return False
    src, mode, scale, fps = vs[0].path, g.mode.currentIndex(), g.scale.currentText(), g.fpsb.currentText()
    label = g.mode.currentText().split(" (")[0]
    out = new_video_path(c, "enhanced")

    def work(prog):
        tmp = tempfile.mkdtemp()
        cmd = VE.ve_command("video", mode, src, "@out", scale, fps)
        res = VE.ve_run(cmd, prog, lambda: c._stopped, VE.VID_EXT, label, tmp)
        shutil.copyfile(res, out)
        shutil.rmtree(tmp, ignore_errors=True)
        make_poster(out)
        return out
    return local_call(c, g, work, g.add_result, "Done. Double-click to play.")


NodeCanvas.TOOLS.update({"rtximg": (ImageEnhanceNode, "Neural Enhancer"), "rtxvid": (VideoEnhanceNode, "Neural Enhancer Video")})
RUNNERS.update({"rtximg": run_enhance_image, "rtxvid": run_enhance_video})
COSTERS.update({"rtximg": lambda c, g: "Free (this computer)", "rtxvid": lambda c, g: "Free (this computer)"})
EXTRA_ENTRIES.extend([("rtximg", "Neural enhancer", "DLSS neural rendering and upscaling for a picture (on this computer, RTX card)", ("image",)),
                      ("rtxvid", "Neural enhancer (video)", "DLSS neural rendering, upscaling and smoother motion for a clip (on this computer, RTX card)", ("video",))])
