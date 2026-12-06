"""Image Upscaler and Area Upscale: presets, source matching and skin smoothing.

- Presets: four ready choices (fast, balanced, clean, maximum) that set the size and the kind in one click.
- Source matching: after the upscale the colours and brightness of the big picture are matched back to the source (per channel, from the average and spread of both), so an upscale that came out
  flatter, darker or tinted goes back to the look of the picture it came from.
- Skin smoothing (people): SAM 3 (on this computer) outlines the skin, and only that outline is softened a little, so an over-sharp upscale does not show every pore and wrinkle.
All of it is plain picture work after the upscale (Qt and the video tool), so it costs no credits.
"""
import os
import tempfile

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QWidget

import cloud_client
import node_canvas as NC
from node_canvas import UpscaleNode, _png

PRESETS = (("Preset: (custom)", None), ("Fast: 2x photo", (0, 0)), ("Balanced: 4x photo", (1, 0)), ("Clean: 4x photo, remove noise", (1, 1)), ("Maximum: 8x photo, remove noise", (2, 1)))
SKIN = (("Skin smoothing: off", 0.0), ("Skin smoothing: light", 0.35), ("Skin smoothing: medium", 0.6))


# ------------------------------------------------------------------ source matching
def _thumb(img, w=256):
    img = img.convertToFormat(QImage.Format.Format_RGB32)
    return img.scaled(w, max(8, int(w * img.height() / float(img.width()))), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)


def _stats(t):
    n = t.width() * t.height()
    s = [0.0, 0.0, 0.0]
    q = [0.0, 0.0, 0.0]
    for y in range(t.height()):
        for x in range(t.width()):
            v = t.pixel(x, y)
            for i, ch in enumerate(((v >> 16) & 255, (v >> 8) & 255, v & 255)):
                s[i] += ch
                q[i] += ch * ch
    mean = [a / n for a in s]
    std = [max(1.0, (q[i] / n - mean[i] ** 2) ** 0.5) for i in range(3)]
    return mean, std


def match_gains(up, src):
    """Per channel (gain, offset) that give the upscaled picture the source's average and spread (kept gentle: it corrects drift, it does not restyle)."""
    mu, su = _stats(_thumb(up))
    ms, ss = _stats(_thumb(src))
    out = []
    for i in range(3):
        g = min(1.25, max(0.8, ss[i] / su[i]))
        o = max(-30.0, min(30.0, ms[i] - g * mu[i]))
        out.append((g, o))
    return out


def apply_gains(img, gains):
    """The picture with each channel multiplied and shifted, done by the video tool's lutrgb filter (no extra packages). Returns the picture unchanged if the tool is missing."""
    import node_media
    tmp = tempfile.mkdtemp()
    a, b = os.path.join(tmp, "in.png"), os.path.join(tmp, "out.png")
    img.save(a, "PNG")
    expr = lambda g, o: "clip(val*%.4f+%.2f\\,0\\,255)" % (g, o)
    f = "lutrgb=r='%s':g='%s':b='%s'" % (expr(*gains[0]), expr(*gains[1]), expr(*gains[2]))
    try:
        node_media.run_ffmpeg(["-i", a, "-vf", f, b])
        out = QImage(b)
        return out if not out.isNull() else img
    except Exception:
        return img


def match_source(up, src):
    g = match_gains(up, src)
    if all(abs(x - 1.0) < 0.01 and abs(o) < 0.5 for x, o in g):
        return up, g
    return apply_gains(up, g), g


# ------------------------------------------------------------------ skin smoothing
def soften(img, mask, strength, blur=6):
    """The picture with only the masked part softened (a blurred copy blended in through the mask at `strength` 0..1)."""
    import node_sam
    W, H = img.width(), img.height()
    base = img.convertToFormat(QImage.Format.Format_ARGB32)
    k = max(2, max(W, H) // 700 * blur // 3 + 2)
    small = base.scaled(max(8, W // k), max(8, H // k), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    blurred = small.scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).convertToFormat(QImage.Format.Format_ARGB32)
    soft = node_sam.soft_mask(mask, W, H, 0).convertToFormat(QImage.Format.Format_Grayscale8)
    layer = QImage(W, H, QImage.Format.Format_Grayscale8)
    layer.fill(QColor(0, 0, 0))
    p = QPainter(layer)
    p.setOpacity(max(0.0, min(1.0, strength)))
    p.drawImage(0, 0, soft)
    p.end()
    blurred.setAlphaChannel(layer)
    q = QPainter(base)
    q.drawImage(0, 0, blurred)
    q.end()
    return base


def skin_mask(c, path, prog, folder):
    import node_sam
    mp, _share = node_sam.sam_mask(c, path, "skin of people's faces and hands", prog, folder)
    return QImage(mp)


# ------------------------------------------------------------------ the work
def refine(c, n, data, src_img, prog, folder):
    """What happens to the upscaled picture (bytes) after the cloud upscale: source matching, then skin smoothing. Returns bytes. Never raises: a step that fails is skipped and said on the card."""
    img = QImage.fromData(data)
    if img.isNull():
        return data
    notes = []
    if n.match_cb.isChecked() and src_img is not None and not src_img.isNull():
        try:
            prog("Matching the colours and brightness to the source...")
            img, g = match_source(img, src_img)
            notes.append("colours matched to the source")
        except Exception as ex:
            notes.append("source matching skipped (%s)" % str(ex)[:60])
    st = SKIN[max(0, n.skin.currentIndex())][1]
    if st > 0:
        try:
            prog("Finding the skin with SAM 3...")
            tmp = os.path.join(folder, "skin_src_%d.png" % os.getpid())
            os.makedirs(folder, exist_ok=True)
            small = img.scaled(1400, 1400, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation) if max(img.width(), img.height()) > 1400 else img
            small.save(tmp, "PNG")
            m = skin_mask(c, tmp, prog, folder)
            img = soften(img, m, st)
            notes.append("skin smoothed")
        except RuntimeError as ex:
            notes.append("no skin found" if "did not find" in str(ex) else "skin smoothing skipped (%s)" % str(ex)[:60])
        except Exception as ex:
            notes.append("skin smoothing skipped (%s)" % str(ex)[:60])
    n._refine_note = ", ".join(notes)
    return _png(img.convertToFormat(QImage.Format.Format_RGB32)) if notes else data


def make_work(c, n, png, src_img, scale, flavor):
    folder = c.win.outputs_dir()

    def work(key, prog):
        data = cloud_client.upscale(key, png, scale, flavor, prog)
        return refine(c, n, data, src_img, prog, folder)
    return work


def _done(n, label):
    def fn(data):
        out = [n.add_result(p) for p in n.canvas.win.save_results([data], label)]
        note = getattr(n, "_refine_note", "")
        n.status.setText("Done (%s). Saved in Pictures > MOT Studio Render." % note if note else "Done. Saved in Pictures > MOT Studio Render.")
        return out
    return fn


def run_upscale(self, n):
    _t, _l, pics = self._gather(n)
    if not pics:
        n.status.setText("Connect a picture first.")
        return False
    png = self._png_of(pics[0].path)[0]
    scale, flavor = int(n.scale.currentText()[:-1]), n.flavor.currentData()
    n._refine_note = ""
    return self._cloud_call(n, make_work(self, n, png, QImage(pics[0].path), scale, flavor), _done(n, "Upscale"), "Done. Saved in Pictures > MOT Studio Render.")


def run_aup(c, g):
    from node_media import pics_in
    pics = pics_in(c, g)
    if not pics:
        g.status.setText("Connect a picture first.")
        return False
    if not g.region:
        g.status.setText("Press Select area... first.")
        return False
    img = QImage(pics[0].path)
    x, y, x2, y2 = g.region
    crop = img.copy(int(x * img.width()), int(y * img.height()), max(8, int((x2 - x) * img.width())), max(8, int((y2 - y) * img.height())))
    scale, flavor = int(g.scale.currentText()[:-1]), g.flavor.currentData()
    g._refine_note = ""
    return c._cloud_call(g, make_work(c, g, _png(crop), crop, scale, flavor), _done(g, "Area upscale"), "Done. Saved in Pictures > MOT Studio Render.")


# ------------------------------------------------------------------ the card
_orig_build = UpscaleNode.build_panel
_orig_json = UpscaleNode.extra_json
_orig_load = UpscaleNode.load_extra


def build_panel(self):
    _orig_build(self)
    row = QWidget()
    hl = QHBoxLayout(row)
    hl.setContentsMargins(0, 0, 0, 0)
    self.preset = QComboBox()
    for lab, _v in PRESETS:
        self.preset.addItem(lab)
    self.preset.setToolTip("A ready choice of size and kind: Fast, Balanced, Clean (removes noise) or Maximum. You can still change the size and kind after.")
    self.preset.currentIndexChanged.connect(lambda i, s=self: _pick_preset(s, i))
    self.match_cb = QCheckBox("Match source")
    self.match_cb.setToolTip("After the upscale, the colours and brightness are matched back to the source picture, so a flatter, darker or tinted result goes back to the source's look. Free.")
    self.match_cb.toggled.connect(lambda _=False: self.canvas.touch())
    self.skin = QComboBox()
    for lab, _v in SKIN:
        self.skin.addItem(lab)
    self.skin.setToolTip("For pictures with people: SAM 3 (on this computer) outlines the skin and only that is softened a little, so the upscale does not show every pore and wrinkle. Free.")
    self.skin.currentIndexChanged.connect(lambda _=0: self.canvas.touch())
    for w in (self.preset, self.match_cb, self.skin):
        hl.addWidget(w)
    self.vbox.insertWidget(1, row)


def _pick_preset(self, i):
    v = PRESETS[i][1]
    if v is not None:
        self.scale.setCurrentIndex(v[0])
        self.flavor.setCurrentIndex(v[1])


def extra_json(self):
    d = _orig_json(self)
    d.update(preset=self.preset.currentIndex(), match=self.match_cb.isChecked(), skin=self.skin.currentIndex())
    return d


def load_extra(self, d):
    _orig_load(self, d)
    self.preset.blockSignals(True)
    self.preset.setCurrentIndex(max(0, min(len(PRESETS) - 1, int(d.get("preset", 0) or 0))))
    self.preset.blockSignals(False)
    self.match_cb.setChecked(bool(d.get("match", False)))
    self.skin.setCurrentIndex(max(0, min(len(SKIN) - 1, int(d.get("skin", 0) or 0))))


UpscaleNode.PANEL_H = 130
UpscaleNode.build_panel = build_panel
UpscaleNode.extra_json = extra_json
UpscaleNode.load_extra = load_extra
NC.NodeCanvas._run_upscale = run_upscale
try:
    import node_mark
    node_mark.AreaUpscaleNode.PANEL_H = 154
except Exception:
    pass
try:
    NC.RUNNERS["aup"] = run_aup
except Exception:
    pass
