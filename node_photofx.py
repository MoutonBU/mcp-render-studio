"""Photo effects card: depth of field and Lens FX on any picture (an uploaded photo, a render, a Room shot), with no AI and no credits.
Connect a picture, press DoF (the depth map is made from the picture itself), choose the lens and the focus, add Lens FX; mark glass areas with Glass... so the blur treats windows as see-through."""
import os
import shutil
import time

from PySide6.QtCore import QPointF
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QPushButton

import node_dof
import node_canvas as _NC
from node_canvas import COSTERS, EXTRA_ENTRIES, RUNNERS, GenNode, Node, NodeCanvas
from node_media import pics_in


class PhotoFxNode(GenNode):
    kind = "photofx"
    in_types = ("image",)
    single_input = True
    PANEL_H = 96

    def build_panel(self):
        self.prompt.hide()
        self.model.hide()
        self.dof = {}
        self.dof_btn = QPushButton("DoF")
        self.dof_btn.setToolTip("Depth of field and Lens FX for the connected picture: choose the lens, click where the focus should be (the depth is worked out from the picture itself), add bloom, glare and flare.")
        self.dof_btn.clicked.connect(lambda: open_dof(self))
        self.glass_btn = QPushButton("Glass...")
        self.glass_btn.setToolTip("Click the windows and glass doors in the picture. The blur then looks through them (what is behind the glass decides how blurred it is) and the Frost slider can soften what is seen through them.")
        self.glass_btn.clicked.connect(lambda: mark_glass(self))
        self.row.insertWidget(0, self.dof_btn)
        self.row.insertWidget(1, self.glass_btn)

    def empty_text(self):
        return "Connect a picture, then press DoF\nfor depth of field and Lens FX"

    def run_label(self):
        return "Apply"

    def extra_json(self):
        return dict(dof=self.dof)

    def load_extra(self, d):
        self.dof = d.get("dof") or {}
        self.dof_btn.setText(node_dof.label(self.dof))

    def fill_models(self, names, keep=""):
        pass


def source_path(c, g):
    p = pics_in(c, g)
    return p[0].path if p else ""


def load_source(g):
    """The connected picture becomes the card's sharp picture (a copy in the outputs folder, so the blurred copies never land next to the original). False when nothing is connected."""
    c = g.canvas
    src = source_path(c, g)
    if not src:
        g.status.setText("Connect a picture first.")
        return False
    if getattr(g, "_src", "") == src and node_dof.latest_sharp(g):
        return True
    base, ext = os.path.splitext(os.path.basename(src))
    dst = os.path.join(c.win.outputs_dir(), "fx_%s_%d%s" % (base[:40], int(time.time()), ext if ext.lower() in (".png", ".jpg", ".jpeg", ".webp") else ".png"))
    if ext.lower() in (".png", ".jpg", ".jpeg", ".webp"):
        shutil.copy2(src, dst)
    else:
        QImage(src).save(dst, "PNG")
    g.history, g.hi, g._src = [], -1, src
    for k in ("zdepth", "zsrc", "fx", "fy", "metres", "focus"):
        g.dof.pop(k, None)                                    # these belonged to the previous picture
    d, g.dof = g.dof, {}                                      # the sharp copy is shown first, without any effect
    try:
        g.add_result(dst)
    finally:
        g.dof = d
    return True


def open_dof(g):
    if not load_source(g):
        return
    node_dof.open_dialog(g)


def apply_now(g):
    if not load_source(g):
        return False
    if not (g.dof.get("lens") not in (None, "deep") or (g.dof.get("lfx") or {}).get("on")):
        g.status.setText("Press DoF first: choose a lens or Lens FX.")
        return False
    g.status.setText("Working on the depth of field...")
    node_dof.reapply(g)
    g.status.setText("Done. The sharp picture is kept in the history (the arrows under the picture).")
    return True


def mark_glass(g):
    import numpy as np
    import node_mark
    if not load_source(g):
        return
    c = g.canvas
    src = node_dof.latest_sharp(g)
    d = node_mark.MarkDialog(c.window(), QImage(src), [], canvas=c, img_path=src)
    d.setWindowTitle("Click the windows and glass doors (Shift+click adds to the last one)")
    if not d.exec():
        return
    W, H = d.img.width(), d.img.height()
    acc = np.zeros((H, W), np.uint8)
    for m in d.marks:
        if m.get("kind") == "region" and m.get("mask") and os.path.exists(m["mask"]):
            gi = QImage(m["mask"]).convertToFormat(QImage.Format.Format_Grayscale8).scaled(W, H)
            a = np.frombuffer(gi.constBits(), np.uint8).reshape(H, gi.bytesPerLine())[:, :W]
            acc = np.maximum(acc, (a > 127).astype(np.uint8) * 255)
        elif m.get("kind") in ("box", "circle"):
            x1, x2 = sorted((int(m["x"] * W), int(m.get("x2", m["x"]) * W)))
            y1, y2 = sorted((int(m["y"] * H), int(m.get("y2", m["y"]) * H)))
            acc[y1:y2, x1:x2] = 255
    if not acc.any():
        g.dof.pop("glass_mask", None)
        g.status.setText("No glass marked: the blur does not treat any area as glass.")
        c.touch()
        return
    out = os.path.join(c.win.outputs_dir(), "glass_%d.png" % int(time.time()))
    QImage(np.ascontiguousarray(acc).data, W, H, W, QImage.Format.Format_Grayscale8).copy().save(out, "PNG")
    g.dof["glass_mask"] = out
    g.status.setText("Glass marked. In DoF, the Glass and Frost sliders decide how the blur treats it.")
    c.touch()
    if g.dof.get("lens") not in (None, "deep"):
        apply_now(g)


def run_photofx(c, g):
    return apply_now(g)


def menu_hook(c, m, it):
    if not isinstance(it, Node) or isinstance(it, GenNode) and getattr(it, "kind", "") == "photofx":
        return
    if not getattr(it, "path", "") or getattr(it, "is_video", False) or not os.path.exists(it.path):
        return
    m.addAction("Depth of field / Lens FX for this picture...", lambda n=it: fx_from(c, n))


def fx_from(c, src):
    g = c.add_tool("photofx", QPointF(src.pos().x() + src.w + 200, src.pos().y()))
    c.connect_nodes(src, g)
    open_dof(g)
    return g


COSTERS["photofx"] = lambda c, g: "Free"
NodeCanvas.TOOLS["photofx"] = (PhotoFxNode, "Depth of Field / Lens FX")
RUNNERS["photofx"] = run_photofx
EXTRA_ENTRIES.append(("photofx", "Depth of field / Lens FX", "Blur and lens effects on any picture, from its own depth, no credits", ("image",)))
_NC.MENU_HOOKS.append(menu_hook)
