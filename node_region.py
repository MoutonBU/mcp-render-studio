"""Redo Region: re-draw only a boxed part of a picture and leave the rest exactly as it was.

The edit model gets the picture and a copy with a red box on it, and is told to change only what is inside the box. Whatever it sends back, the program
pastes only the boxed part (with a soft edge) onto the original, so every pixel outside the box stays identical. The project's style lock, when it is on,
is added by the normal job start, so the new part keeps the same look.
"""
import os
import time

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QLineEdit, QPushButton, QSpinBox

import node_media
from node_canvas import COSTERS, EXTRA_ENTRIES, RUNNERS, ENTRY_STYLE, GenNode, Node, NodeCanvas, _png, _Work
import node_mark
import node_sam
from node_mark import MarkDialog, SourceOverlay, add_preset_button
from node_media import _img_cost, pics_in

BOX = "#ff4d4d"


def region_prompt(own, has_text, tinted=False):
    what = own.strip() or "draw it again with fresh detail, in the same style, lighting, materials and colour grade as the rest of the picture"
    if tinted:
        return ("Picture 1 is the original architectural image. Picture 2 is the same image with one area tinted red. "
                "Redo ONLY what is inside the red tinted area: " + what + ".\n"
                "Everything outside the red area must stay exactly as in picture 1: same camera, framing, composition, perspective, lighting and geometry. "
                "The new part must follow the outline of the red area and blend in with its surroundings at the edges. The result must be the same picture at the same size and must not contain any red tint.")
    return ("Picture 1 is the original architectural image. Picture 2 is the same image with a red rectangle drawn on it. "
            "Redo ONLY what is inside the red rectangle: " + what + ".\n"
            "Everything outside the red rectangle must stay exactly as in picture 1: same camera, framing, composition, perspective, lighting and geometry. "
            "The new part must blend in with its surroundings at the edges of the rectangle. The result must be the same picture at the same size and must not contain the red rectangle.")


def tinted_image(img, mask):
    """A copy of the picture with the found area tinted red (what the model is shown as picture 2 when SAM 3 outlined the part)."""
    import numpy as np
    out = img.convertToFormat(QImage.Format.Format_RGB32)
    w, h = out.width(), out.height()
    m = node_sam._gray(mask, w, h).astype(np.float32) / 255.0
    a = np.frombuffer(bytes(out.constBits()), dtype=np.uint8).reshape(h, out.bytesPerLine() // 4, 4)[:, :w, :].astype(np.float32).copy()     # B, G, R, X
    t = 0.55 * m[:, :, None]
    red = np.array([60.0, 77.0, 255.0, 255.0], dtype=np.float32)
    a = a * (1 - t) + red * t
    a = np.ascontiguousarray(np.clip(a, 0, 255).astype(np.uint8))
    return QImage(a.data, w, h, w * 4, QImage.Format.Format_RGB32).copy()


def paste_mask(orig, new, mask):
    """The original with only the outlined part taken from the model's picture; the edge is soft."""
    base = orig.convertToFormat(QImage.Format.Format_ARGB32)
    w, h = base.width(), base.height()
    if new.width() != w or new.height() != h:
        new = new.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    top = new.convertToFormat(QImage.Format.Format_ARGB32)
    top.setAlphaChannel(node_sam.soft_mask(mask, w, h))
    p = QPainter(base)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawImage(0, 0, top)
    p.end()
    return base


def boxed_image(img, region):
    """A copy of the picture with the red box drawn on it (what the model is shown as picture 2)."""
    out = img.convertToFormat(QImage.Format.Format_RGB32)
    p = QPainter(out)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    u = max(out.width(), out.height()) / 1000.0
    p.setPen(QPen(QColor(BOX), max(3.0, 4.0 * u)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    x, y, x2, y2 = region
    p.drawRect(QRectF(x * out.width(), y * out.height(), (x2 - x) * out.width(), (y2 - y) * out.height()))
    p.end()
    return out


def feather_mask(w, h, region, feather):
    """A grey mask the size of the picture: white inside the region, fading to black over `feather` pixels at its edge."""
    x, y, x2, y2 = region
    m = QImage(w, h, QImage.Format.Format_Grayscale8)
    m.fill(QColor(0, 0, 0))
    p = QPainter(m)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(255, 255, 255))
    f = feather / 2.0
    p.drawRect(QRectF(x * w + f, y * h + f, max(1.0, (x2 - x) * w - 2 * f), max(1.0, (y2 - y) * h - 2 * f)))
    p.end()
    k = max(2, int(feather / 3))
    sw, sh = max(8, w // k), max(8, h // k)
    for _ in range(2):                                   # shrink and grow back: a cheap soft blur
        m = m.scaled(sw, sh, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).scaled(
            w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    return m.convertToFormat(QImage.Format.Format_Grayscale8)


def paste_region(orig, new, region):
    """The original with only the boxed part taken from the model's picture."""
    base = orig.convertToFormat(QImage.Format.Format_ARGB32)
    w, h = base.width(), base.height()
    if new.width() != w or new.height() != h:
        new = new.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    top = new.convertToFormat(QImage.Format.Format_ARGB32)
    x, y, x2, y2 = region
    feather = max(6, int(min((x2 - x) * w, (y2 - y) * h) * 0.08))
    top.setAlphaChannel(feather_mask(w, h, region, feather))
    p = QPainter(base)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.drawImage(0, 0, top)
    p.end()
    return base


class RegionNode(SourceOverlay, GenNode):
    """Redo Region: draw a box on a picture, say what should change (or nothing), and only the box is redone."""
    kind = "redo"
    in_types = ("image", "text")
    PANEL_H = 182

    def build_panel(self):
        self.region = None
        self.sam_path = ""                                # the mask SAM 3 made for the typed words (used instead of the box)
        self.sam_key = ""
        self.prompt.setPlaceholderText("What should change in the box? (empty: redo it with fresh detail, same look)")
        self.count = QSpinBox()
        self.count.hide()
        self.region_btn = QPushButton("Select region...")
        self.region_btn.setToolTip("Open the picture and draw a box around the part to redo")
        self.region_btn.clicked.connect(self.pick_region)
        self.row.insertWidget(1, self.region_btn)
        self.subject = QLineEdit()
        self.subject.setPlaceholderText("Or name it and SAM 3 outlines it, e.g. the lawn, the trees")
        self.subject.setToolTip("Instead of a box: type what to redo and SAM 3 (running on this computer, no credits) finds it and cuts round its exact outline. Empty = use the box.")
        self.subject.setStyleSheet("QLineEdit{background:#0d0d0c;color:#eceef0;border:1px solid #2a2a26;border-radius:6px;padding:4px 8px;}")
        self.subject.textChanged.connect(lambda _=None: self.canvas.touch())
        self.vbox.insertWidget(1, self.subject)
        add_preset_button(self)

    def empty_text(self):
        return "Connect a picture, press Select region...,\ndraw a box around the part to redo"

    def run_label(self):
        return "Redo region"

    def overlay(self, p, r):
        if self.subject.text().strip() and self.sam_path and os.path.exists(self.sam_path):      # what SAM 3 found, tinted red on the picture
            tp = getattr(self, "_sam_tint", None)
            if tp is None or tp[0] != self.sam_path:
                sp = self.source_path()
                try:
                    t = tinted_image(QImage(sp), QImage(self.sam_path)).scaledToWidth(700) if sp else None
                except Exception:
                    t = None
                self._sam_tint = tp = (self.sam_path, t)
            if tp[1] is not None:
                p.setOpacity(0.9)
                p.drawImage(r, tp[1])
                p.setOpacity(1.0)
            return
        if self.region:
            x, y, x2, y2 = self.region
            p.setPen(QPen(QColor(BOX), 2))
            p.setBrush(QColor(255, 77, 77, 36))
            p.drawRect(QRectF(x * r.width(), y * r.height(), (x2 - x) * r.width(), (y2 - y) * r.height()))

    def pick_region(self):
        sp = self.source_path()
        if not sp:
            self.status.setText("Connect a picture first.")
            return
        marks = []
        if self.region:
            marks = [dict(kind="box", x=self.region[0], y=self.region[1], x2=self.region[2], y2=self.region[3])]
        d = MarkDialog(self.canvas.window(), QImage(sp), marks, region=True)
        if d.exec():
            m = d.marks[0] if d.marks else None
            self.region = (min(m["x"], m["x2"]), min(m["y"], m["y2"]), max(m["x"], m["x2"]), max(m["y"], m["y2"])) if m else None
            self.status.setText("Region selected." if m else "No region selected.")
            self.canvas.touch()
            self.update()

    def mouseDoubleClickEvent(self, e):
        if self.pix is None and self.source_path() and e.pos().y() < self.IMG_H:
            self.pick_region()
            return
        super().mouseDoubleClickEvent(e)

    def post_process(self, imgs):
        """Pastes only the boxed part of each result onto the original."""
        sp = self.source_path()
        use_sam = bool(self.subject.text().strip() and self.sam_path and os.path.exists(self.sam_path))
        if not sp or not (self.region or use_sam):
            return imgs
        orig = QImage(sp)
        mask = QImage(self.sam_path) if use_sam else None
        out = []
        for b in imgs:
            try:
                new = QImage.fromData(b if isinstance(b, (bytes, bytearray)) else bytes(b))
                if new.isNull():
                    out.append(b)
                    continue
                out.append(_png(paste_mask(orig, new, mask) if use_sam else paste_region(orig, new, self.region)))
            except Exception:
                out.append(b)
        return out

    def extra_json(self):
        return dict(prompt=self.prompt.toPlainText(), model=self.model.currentText(), region=list(self.region) if self.region else None, subject=self.subject.text(), sam_path=self.sam_path, sam_key=self.sam_key, n=1)

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        self.fill_models(self.canvas.win.model_names(), d.get("model", ""))
        r = d.get("region")
        self.region = tuple(r) if r else None
        self.subject.setText(d.get("subject", "") or "")
        self.sam_path = d.get("sam_path", "") or ""
        self.sam_key = d.get("sam_key", "") or ""


def run_redo(c, g):
    w = c.win.workflow_by_name(g.model.currentText())
    pics = pics_in(c, g)
    if not w:
        g.status.setText("Pick an edit model first.")
        return False
    if not pics:
        g.status.setText("Connect a picture first.")
        return False
    subject = g.subject.text().strip()
    if not g.region and not subject:
        g.status.setText("Press Select region... and draw a box, or type what to redo.")
        return False
    texts, _l, _p = c._gather(g)
    own = "\n".join(texts + ([g.prompt.toPlainText().strip()] if g.prompt.toPlainText().strip() else []))
    folder = c.win.outputs_dir()
    os.makedirs(folder, exist_ok=True)
    from types import SimpleNamespace
    if not subject:
        mp = os.path.join(folder, "region_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
        boxed_image(QImage(pics[0].path), g.region).save(mp, "PNG")
        return c._start_batch(g, w, [pics[0], SimpleNamespace(path=mp)], region_prompt(own, bool(texts)), [""])
    key = "%s|%s|%s" % (pics[0].path, os.path.getmtime(pics[0].path) if os.path.exists(pics[0].path) else 0, subject.lower())
    if g.sam_path and g.sam_key == key and os.path.exists(g.sam_path):         # the same words on the same picture: the outline is already made
        return _go_sam(c, g, w, pics, own, folder)
    g.set_busy(True, "Finding '%s' with SAM 3..." % subject[:30])
    src = pics[0].path

    def work(prog):
        return node_sam.sam_mask(c, src, subject, prog, folder)
    th = _Work(work, c)
    th.progress.connect(g.status.setText)

    def fin(res, err, g=g):
        c._threads = [t for t in c._threads if t.isRunning()]
        g.set_busy(False)
        if c._stopped:
            c._finish(g, False, "Stopped.")
            return
        if err or not res:
            c._finish(g, False, str(err or "SAM 3 found nothing.")[:300])
            return
        g.sam_path, g.sam_key = res[0], key
        g.status.setText("SAM 3 outlined '%s' (%d%% of the picture)." % (subject[:30], int(round(res[1] * 100))))
        c.touch()
        _go_sam(c, g, w, pics, own, folder)
    th.done.connect(fin)
    th.finished.connect(th.deleteLater)
    c._threads.append(th)
    th.start()
    return True


def _go_sam(c, g, w, pics, own, folder):
    from types import SimpleNamespace
    mp = os.path.join(folder, "region_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
    tinted_image(QImage(pics[0].path), QImage(g.sam_path)).save(mp, "PNG")
    return c._start_batch(g, w, [pics[0], SimpleNamespace(path=mp)], region_prompt(own, False, tinted=True), [""])


def menu_hook(c, m, it):
    if not isinstance(it, Node) or not getattr(it, "path", "") or getattr(it, "is_video", False) or not os.path.exists(it.path):
        return
    m.addAction("Redo a region of this picture...", lambda n=it: redo_from(c, n))


def redo_from(c, src):
    g = c.add_tool("redo", QPointF(src.pos().x() + src.w + 200, src.pos().y()))
    c.connect_nodes(src, g)
    g.pick_region()
    return g


COSTERS["redo"] = lambda c, g: _img_cost(c, g, runs=1)
NodeCanvas.TOOLS["redo"] = (RegionNode, "Redo Region")
RUNNERS["redo"] = run_redo
ENTRY_STYLE["Redo region"] = ("edit", "Image")
EXTRA_ENTRIES.append(("redo", "Redo region", "Re-draw only a boxed part of a picture; the rest stays identical", ("image", "text")))
import node_canvas as _NC  # noqa: E402
_NC.MENU_HOOKS.append(menu_hook)
