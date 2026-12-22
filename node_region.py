"""Redo Region: re-draw only a boxed part of a picture and leave the rest exactly as it was.

The edit model gets the picture and a copy with a red box on it, and is told to change only what is inside the box. Whatever it sends back, the program
pastes only the boxed part (with a soft edge) onto the original, so every pixel outside the box stays identical. The project's style lock, when it is on,
is added by the normal job start, so the new part keeps the same look.
"""
import os
import time

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox, QWidget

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
    return node_sam.tint(img, mask, (255, 77, 60), 0.55).convertToFormat(QImage.Format.Format_RGB32)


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


def paste_inside(orig, new, mask):
    """The new picture blended in along a soft edge that stays INSIDE the painted area: nothing outside it can change."""
    import cv2
    import numpy as np
    base = orig.convertToFormat(QImage.Format.Format_ARGB32)
    w, h = base.width(), base.height()
    if new.width() != w or new.height() != h:
        new = new.scaled(w, h, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    top = new.convertToFormat(QImage.Format.Format_ARGB32)
    m = mask.convertToFormat(QImage.Format.Format_Grayscale8)
    grey = np.frombuffer(m.constBits(), np.uint8).reshape(h, m.bytesPerLine())[:, :w]
    dist = cv2.distanceTransform((grey > 0).astype(np.uint8), cv2.DIST_L2, 5)
    feather = max(1.0, min(min(w, h) * 0.012, float(min(dist.max(), min(w, h))) * 0.5))      # thin strokes get a narrower edge
    alpha = np.rint(np.clip(dist / feather, 0, 1) * grey).astype(np.uint8)
    top.setAlphaChannel(QImage(alpha.data, w, h, w, QImage.Format.Format_Grayscale8).copy())
    p = QPainter(base)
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


def mask_bbox(mask, thr=60):
    """The white part of a mask as (x0, y0, x1, y1) in 0..1, read on a small copy. None when nothing is white."""
    m = mask.convertToFormat(QImage.Format.Format_Grayscale8)
    k = max(1, max(m.width(), m.height()) // 256)
    s = m.scaled(max(1, m.width() // k), max(1, m.height() // k), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    x0, y0, x1, y1 = s.width(), s.height(), -1, -1
    for y in range(s.height()):
        for x in range(s.width()):
            if (s.pixel(x, y) & 0xFF) > thr:
                x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
    if x1 < 0:
        return None
    return (x0 / float(s.width()), y0 / float(s.height()), (x1 + 1) / float(s.width()), (y1 + 1) / float(s.height()))


def crop_box(area, W, H, margin=0.25, min_px=768):
    """The part of a W x H picture to send to the model: the area (fractions x0, y0, x1, y1) with room around it (margin x the area's longer side), at least min_px each way,
    kept inside the picture. Returns a QRect, or None when it would be most of the picture anyway (no gain from cropping)."""
    x0, y0, x1, y1 = area[0] * W, area[1] * H, area[2] * W, area[3] * H
    m = margin * max(x1 - x0, y1 - y0)
    x0, y0, x1, y1 = x0 - m, y0 - m, x1 + m, y1 + m

    def grow(a, b, size, lim):
        if b - a < min(size, lim):
            mid = (a + b) / 2.0
            a, b = mid - min(size, lim) / 2.0, mid + min(size, lim) / 2.0
        if a < 0:
            a, b = 0, b - a
        if b > lim:
            a, b = a - (b - lim), lim
        return max(0.0, a), min(float(lim), b)
    x0, x1 = grow(x0, x1, min_px, W)
    y0, y1 = grow(y0, y1, min_px, H)
    r = QRect(int(x0), int(y0), max(2, int(x1 - x0)), max(2, int(y1 - y0)))
    if r.width() * r.height() > 0.6 * W * H:
        return None
    return r


def frac_rect(r, W, H):
    return (r.x() / float(W), r.y() / float(H), (r.x() + r.width()) / float(W), (r.y() + r.height()) / float(H))


def crop_fraction(img, fr):
    """A crop of any picture given as fractions of the whole (so a depth map of another size is cut at the same place)."""
    w, h = img.width(), img.height()
    return img.copy(QRect(int(fr[0] * w), int(fr[1] * h), max(2, int((fr[2] - fr[0]) * w)), max(2, int((fr[3] - fr[1]) * h))))


def region_in_crop(region, W, H, r):
    """A box given as fractions of the whole picture, as fractions of the crop r."""
    return ((region[0] * W - r.x()) / float(r.width()), (region[1] * H - r.y()) / float(r.height()), (region[2] * W - r.x()) / float(r.width()), (region[3] * H - r.y()) / float(r.height()))


class RegionNode(SourceOverlay, GenNode):
    """Redo Region: draw a box on a picture, say what should change (or nothing), and only the box is redone."""
    kind = "redo"
    in_types = ("image", "text")
    PANEL_H = 214

    def build_panel(self):
        self.region = None
        self.sam_path = ""                                # the mask SAM 3 made for the typed words (used instead of the box)
        self.sam_key = ""
        self.paint_path = ""                              # the outline painted by hand (it wins over the box and over SAM 3)
        self.crop = None                                  # the crop sent to the model for the run in progress (a QRect), used when the result is pasted back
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
        row = QWidget()
        hl = QHBoxLayout(row)
        hl.setContentsMargins(0, 0, 0, 0)
        self.paint_btn = QPushButton("Paint the area...")
        self.paint_btn.setToolTip("A brush and an eraser: paint the part to redo by hand, or correct the outline SAM 3 found (it starts from the box or from SAM 3's outline when there is one).")
        self.paint_btn.clicked.connect(self.paint_area)
        self.crop_cb = QCheckBox("Crop to the area")
        self.crop_cb.setChecked(True)
        self.crop_cb.setToolTip("Sends the model only the part round the area, at full resolution (a small plant or lamp gets all of the model's detail), then pastes the fixed part back into the whole picture. "
                                "Cheaper and sharper for small areas. Ignored when the area is most of the picture.")
        self.crop_cb.toggled.connect(lambda _=False: self.canvas.touch())
        self.margin = QSpinBox()
        self.margin.setRange(0, 100)
        self.margin.setValue(25)
        self.margin.setSuffix(" % room")
        self.margin.setToolTip("How much picture to keep round the area, as a share of the area's longer side. More room = more context for the model.")
        self.margin.valueChanged.connect(lambda _=0: self.canvas.touch())
        for w_ in (self.paint_btn, self.crop_cb, self.margin):
            hl.addWidget(w_)
        self.vbox.insertWidget(2, row)
        add_preset_button(self)

    def empty_text(self):
        return "Connect a picture, press Select region...,\ndraw a box around the part to redo"

    def run_label(self):
        return "Redo region"

    def overlay(self, p, r):
        mf = self.mask_file()
        if mf:                                                                                   # what SAM 3 found (or what you painted), tinted red on the picture
            tp = getattr(self, "_sam_tint", None)
            if tp is None or tp[0] != mf:
                sp = self.source_path()
                try:
                    t = tinted_image(QImage(sp), QImage(mf)).scaledToWidth(700) if sp else None
                except Exception:
                    t = None
                self._sam_tint = tp = (mf, t)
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

    def mask_file(self):
        """The outline in use: the one painted by hand, else what SAM 3 found for the typed words, else none (the box is used)."""
        if self.paint_path and os.path.exists(self.paint_path):
            return self.paint_path
        if self.subject.text().strip() and self.sam_path and os.path.exists(self.sam_path):
            return self.sam_path
        return ""

    def paint_area(self):
        sp = self.source_path()
        if not sp:
            self.status.setText("Connect a picture first.")
            return None
        subject = self.subject.text().strip()
        if subject and not self.mask_file():                    # words typed but SAM 3 has not outlined them yet: do that first (free), then open the brush
            self.set_busy(True, "Finding '%s' with SAM 3..." % subject[:30])
            folder = self.canvas.win.outputs_dir()
            os.makedirs(folder, exist_ok=True)
            th = _Work(lambda prog: node_sam.sam_mask(self.canvas, sp, subject, prog, folder), self.canvas)
            th.progress.connect(self.status.setText)

            def fin(res, err):
                self.canvas._threads = [t for t in self.canvas._threads if t.isRunning()]
                self.set_busy(False)
                if res and not err:
                    self.sam_path = res[0]
                    self.sam_key = "%s|%s|%s" % (sp, os.path.getmtime(sp) if os.path.exists(sp) else 0, subject.lower())
                else:
                    self.status.setText(str(err or "SAM 3 found nothing.")[:200] + " You can still paint it by hand.")
                self._open_brush(sp)
            th.done.connect(fin)
            th.finished.connect(th.deleteLater)
            self.canvas._threads.append(th)
            th.start()
            return th
        return self._open_brush(sp)

    def _open_brush(self, sp):
        import node_brush
        start = None
        mf = self.mask_file()
        if mf:
            start = QImage(mf)
        elif self.region:
            img = QImage(sp)
            start = QImage(max(2, img.width() // 4), max(2, img.height() // 4), QImage.Format.Format_Grayscale8)
            start.fill(QColor(0, 0, 0))
            q = QPainter(start)
            q.setPen(Qt.PenStyle.NoPen)
            q.setBrush(QColor(255, 255, 255))
            x, y, x2, y2 = self.region
            q.drawRect(QRectF(x * start.width(), y * start.height(), (x2 - x) * start.width(), (y2 - y) * start.height()))
            q.end()
        d = node_brush.BrushDialog(self.canvas.window(), sp, start)
        self._brush_dlg = d
        if d.exec():
            folder = self.canvas.win.outputs_dir()
            os.makedirs(folder, exist_ok=True)
            out = os.path.join(folder, "painted_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
            d.mask.save(out, "PNG")
            self.paint_path = out if mask_bbox(d.mask) else ""
            self.status.setText("Painted area saved. It is used instead of the box." if self.paint_path else "Nothing painted: the box or SAM 3's outline is used.")
            self._sam_tint = None
            self.canvas.touch()
            self.update()
        return d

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
        """Copy only selected pixels from the feathered result, even for cropped jobs."""
        import math
        import re

        orig = QImage(self.source_path() or "").convertToFormat(QImage.Format.Format_ARGB32)
        mf = self.mask_file()
        if orig.isNull() or not (mf or self.region):
            raise ValueError("Restore the original image and selection.")
        W, H = orig.width(), orig.height()
        cr = self.crop
        if cr is None or cr.isNull():
            cr = orig.rect()
        if not cr.isValid() or not orig.rect().contains(cr):
            raise ValueError("Select the edit area again.")
        cp = orig.copy(cr)
        mask = None
        if mf:
            # Nearest sampling keeps black pixels and holes locked at the source resolution.
            mask = QImage(mf).convertToFormat(QImage.Format.Format_Grayscale8).scaled(W, H).copy(cr)
            if mask.isNull():
                raise ValueError("Restore the edit mask.")
            rows = mask.constBits()
            stride = mask.bytesPerLine()
            selected = re.compile(rb"[\x01-\xff]+")
        else:
            x, y, right, bottom = self.region
            box = QRect(math.ceil(x * W), math.ceil(y * H),
                        math.floor(right * W) - math.ceil(x * W),
                        math.floor(bottom * H) - math.ceil(y * H))
            if not box.isValid() or not box.intersects(cr):
                raise ValueError("Draw a larger selection.")
            box = box.intersected(cr).translated(-cr.x(), -cr.y())
        out = []
        for b in imgs:
            new = QImage.fromData(bytes(b))
            if new.isNull():
                raise ValueError("Could not read the generated image.")
            comp = (paste_inside(cp, new, mask) if mask is not None else
                    paste_region(cp, new, region_in_crop(self.region, W, H, cr)))
            # Straight ARGB copies avoid blending the source alpha twice.
            full = orig.copy()
            dst, src = full.bits(), comp.constBits()
            copied = False
            for row in range(cr.height()):
                if mask is not None:
                    start = row * stride
                    spans = (m.span() for m in selected.finditer(rows[start:start + cr.width()]))
                elif box.top() <= row <= box.bottom():
                    spans = [(box.left(), box.right() + 1)]
                else:
                    continue
                a = (row + cr.y()) * full.bytesPerLine() + cr.x() * 4
                s = row * comp.bytesPerLine()
                for left, right in spans:
                    dst[a + left*4:a + right*4] = src[s + left*4:s + right*4]
                    copied = True
            if not copied:
                raise ValueError("Paint an area to edit.")
            data = _png(full)
            if not data:
                raise ValueError("Could not encode the edited image.")
            out.append(data)
        return out

    def extra_json(self):
        return dict(prompt=self.prompt.toPlainText(), model=self.model.currentText(), region=list(self.region) if self.region else None, subject=self.subject.text(), sam_path=self.sam_path, sam_key=self.sam_key, paint_path=self.paint_path, crop=self.crop_cb.isChecked(), margin=self.margin.value(), n=1)

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        self.fill_models(self.canvas.win.model_names(), d.get("model", ""))
        r = d.get("region")
        self.region = tuple(r) if r else None
        self.subject.setText(d.get("subject", "") or "")
        self.sam_path = d.get("sam_path", "") or ""
        self.sam_key = d.get("sam_key", "") or ""
        self.paint_path = d.get("paint_path", "") or ""
        self.crop_cb.setChecked(bool(d.get("crop", True)))
        self.margin.setValue(int(d.get("margin", 25) or 0))


def _extras(pics, fr):
    """The connected pictures after the first two: a depth map is cut at the same place as the crop (so it still lines up), anything else goes in whole."""
    from types import SimpleNamespace
    out = []
    for q in list(pics[1:3]):
        if fr is not None and getattr(q, "depth", False):
            try:
                folder = os.path.dirname(q.path)
                dst = os.path.join(folder, "crop_depth_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
                crop_fraction(QImage(q.path), fr).save(dst, "PNG")
                out.append(SimpleNamespace(path=dst, depth=True))
                continue
            except Exception:
                pass
        out.append(q)
    return out


def _plan_crop(g, sp, mask):
    """The crop for this run (a QRect, or None for the whole picture); also remembered on the card so the result is pasted back in the right place."""
    g.crop = None
    if not g.crop_cb.isChecked():
        return None
    img = QImage(sp)
    if img.isNull():
        return None
    area = mask_bbox(mask) if mask is not None else g.region
    if not area:
        return None
    g.crop = crop_box(area, img.width(), img.height(), g.margin.value() / 100.0)
    return g.crop


CROP_NOTE = "\nPicture 1 is a close-up crop of a larger picture: keep its exact framing and edges, and redo only the area as asked."


def selection_problem(picture, region, mask_path=""):
    """Why this selection cannot be edited, or None. Checked BEFORE the run, so a bad selection never costs credits."""
    import math
    img = QImage(picture or "")
    if img.isNull():
        return "The connected picture cannot be read. Connect it again."
    W, H = img.width(), img.height()
    if mask_path:
        import numpy as np
        mask = QImage(mask_path).convertToFormat(QImage.Format.Format_Grayscale8)
        if mask.isNull():
            return "The painted selection cannot be read. Select the area again."
        mask = mask.scaled(W, H)
        grey = np.frombuffer(mask.constBits(), np.uint8).reshape(H, mask.bytesPerLine())[:, :W]
        if not grey.any():
            return "The selection is empty. Paint the area to edit."
    elif region:
        x, y, right, bottom = region
        if min(math.floor(right * W) - math.ceil(x * W), math.floor(bottom * H) - math.ceil(y * H)) < 4:
            return "The box is too small. Draw a larger selection."
    return None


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
    if not g.region and not subject and not g.mask_file():
        g.status.setText("Press Select region... and draw a box, or type what to redo, or paint the area.")
        return False
    painted = g.paint_path if g.paint_path and os.path.exists(g.paint_path) else ""
    problem = selection_problem(pics[0].path, None if painted or subject else g.region, painted)
    if problem:
        g.status.setText(problem)
        return False
    texts, _l, _p = c._gather(g)
    own = "\n".join(texts + ([g.prompt.toPlainText().strip()] if g.prompt.toPlainText().strip() else []))
    folder = c.win.outputs_dir()
    os.makedirs(folder, exist_ok=True)
    from types import SimpleNamespace
    if g.paint_path and os.path.exists(g.paint_path):                  # painted by hand: no SAM 3 needed
        return _go_sam(c, g, w, pics, own, folder)
    if not subject:
        mp = os.path.join(folder, "region_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
        cr = _plan_crop(g, pics[0].path, None)
        if cr is not None:
            img = QImage(pics[0].path)
            W, H = img.width(), img.height()
            cp = os.path.join(folder, "region_crop_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
            crop_img = img.copy(cr)
            crop_img.save(cp, "PNG")
            boxed_image(crop_img, region_in_crop(g.region, W, H, cr)).save(mp, "PNG")
            first = SimpleNamespace(path=cp)
            extra = _extras(pics, frac_rect(cr, W, H))
        else:
            boxed_image(QImage(pics[0].path), g.region).save(mp, "PNG")
            first, extra = pics[0], list(pics[1:3])
        return c._start_batch(g, w, [first, SimpleNamespace(path=mp)] + extra, region_prompt(own, bool(texts)) + (CROP_NOTE if cr is not None else "") + (("\nPicture 3 is a reference sheet; use it only as the prompt says.") if len(pics) > 1 else ""), [""])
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
    mf = g.mask_file()
    problem = selection_problem(pics[0].path, None, mf) if mf else "The painted selection cannot be read. Select the area again."
    if problem:                                                  # an outline SAM 3 just made can be empty too
        c._finish(g, False, problem)
        return False
    mask = QImage(mf)
    img = QImage(pics[0].path)
    mp = os.path.join(folder, "region_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
    cr = _plan_crop(g, pics[0].path, mask)
    if cr is not None:
        W, H = img.width(), img.height()
        crop_img = img.copy(cr)
        mk = mask.scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).copy(cr)
        cp = os.path.join(folder, "region_crop_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
        crop_img.save(cp, "PNG")
        tinted_image(crop_img, mk).save(mp, "PNG")
        first, extra = SimpleNamespace(path=cp), _extras(pics, frac_rect(cr, W, H))
    else:
        tinted_image(img, mask).save(mp, "PNG")
        first, extra = pics[0], list(pics[1:3])                  # connected extras (a depth map, a site picture) go in after the two; the prompt says what they are
    return c._start_batch(g, w, [first, SimpleNamespace(path=mp)] + extra, region_prompt(own, False, tinted=True) + (CROP_NOTE if cr is not None else "") + (("\nPictures 3 and after are extra pictures; use them only as the prompt says.") if extra else ""), [""])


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
EXTRA_ENTRIES.append(("redo", "Redo region", "Precision edit with a box, brush or subject mask. Protect pixels outside the selection.", ("image", "text")))
import node_canvas as _NC  # noqa: E402
_NC.MENU_HOOKS.append(menu_hook)

