"""Polish and onboarding for the node canvas: a guided start, sample boards and starter looks, compact view, result stars, a shortcut sheet,
tooltips that say what a run costs, a "What's new" window, "Send a report" with a cleaned log, and opt-in local usage counts.
Everything hangs on NodeCanvas (the "..." menu, right-click entries, keys) and on the Help menu of the main window."""
import look as _palette
import glob
import json
import os
import platform
import re
import sys
import time
import zipfile

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, QUrl, QVariantAnimation
from PySide6.QtGui import QColor, QDesktopServices, QFont, QImage, QLinearGradient, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPlainTextEdit, QPushButton, QSlider, QStackedWidget,
                               QTextBrowser, QVBoxLayout, QWidget)

import node_canvas as NC
import node_extras as X
import polish
from node_canvas import GenNode, ImageNode, Node, NodeCanvas, _Work


def _M():
    import mot_studio_render as M
    return M


def _app_file(name):
    for base in (getattr(sys, "_MEIPASS", ""), os.path.dirname(os.path.abspath(__file__))):
        p = os.path.join(base, name)
        if base and os.path.exists(p):
            return p
    return ""


def _data_dir():
    return _M().DATA_DIR


# ================================================================ sample pictures (drawn here, so no files ship with the program)
def make_sample_image(path, kind="exterior"):
    if kind == "exterior_b":                                   # the same drawn house seen from the other side: the first drawing, mirrored and without the sky glow
        src = make_sample_image(os.path.join(os.path.dirname(path), "sample_exterior.png"), "exterior")
        QImage(src).mirrored(True, False).save(path)
        return path
    W, H = 1280, 800
    img = QImage(W, H, QImage.Format.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    if kind == "interior":
        p.fillRect(0, 0, W, H, QColor("#d9d6cf"))
        p.fillRect(0, int(H * 0.68), W, int(H * 0.32), QColor("#b9a58a"))              # floor
        g = QLinearGradient(0, 0, 0, H * 0.5)
        g.setColorAt(0, QColor("#a9c8e6"))
        g.setColorAt(1, QColor("#e8f0f7"))
        p.fillRect(QRectF(760, 120, 380, 330), g)                                       # window
        p.setPen(QPen(QColor("#f4f4f2"), 10))
        p.drawRect(QRectF(760, 120, 380, 330))
        p.drawLine(950, 120, 950, 450)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#6d7782"))
        p.drawRoundedRect(QRectF(160, 470, 460, 160), 24, 24)                          # sofa
        p.drawRoundedRect(QRectF(160, 420, 460, 90), 24, 24)
        p.setBrush(QColor("#8a6a4a"))
        p.drawRect(QRectF(300, 650, 200, 26))                                          # table
    else:
        g = QLinearGradient(0, 0, 0, H * 0.6)
        g.setColorAt(0, QColor("#8fb8e0"))
        g.setColorAt(1, QColor("#dfeaf5"))
        p.fillRect(0, 0, W, int(H * 0.62), g)
        p.fillRect(0, int(H * 0.62), W, int(H * 0.38), QColor("#7d9a62"))              # lawn
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#f1efe9"))
        p.drawRect(QRectF(260, 300, 560, 250))                                         # walls
        p.drawRect(QRectF(700, 380, 330, 170))
        p.setBrush(QColor("#5a5f66"))
        p.drawPolygon(QPolygonF([QPointF(230, 300), QPointF(840, 300), QPointF(790, 230), QPointF(280, 230)]))
        p.setBrush(QColor("#2d3a47"))
        for x, y, w_, h_ in ((320, 350, 130, 120), (500, 350, 130, 120), (740, 430, 120, 80), (900, 430, 90, 80)):
            p.drawRect(QRectF(x, y, w_, h_))
        p.setBrush(QColor("#b98f6a"))
        p.drawRect(QRectF(660, 390, 40, 160))
        p.setBrush(QColor("#4b6b3a"))
        for cx in (150, 1120, 1180):
            p.drawEllipse(QPointF(cx, 520), 70, 90)
    p.end()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)
    return path


# ================================================================ starter looks and sample boards
LOOKS = {
    "Evening exterior": dict(note="Connect your picture to the Assistant and to the Generator, then press Generate on the Generator.",
                             nodes=[("assistant", 0, 0, dict(style="Style: exterior at dusk, deep blue sky, warm light glowing from every window and outdoor light, long soft reflections on glass and paving.")),
                                    ("gen", 560, 0, {})], wires=[(0, 1)]),
    "Interior in daylight": dict(note="Connect your interior picture to the Assistant and to the Generator, then press Generate.",
                                 nodes=[("assistant", 0, 0, dict(style="Style: photorealistic interior lit by daylight through the openings, lived-in styling, believable textures and soft depth of field.")),
                                        ("gen", 560, 0, {})], wires=[(0, 1)]),
    "Aerial view": dict(note="Connect your picture to the Assistant and to the Generator, then press Generate.",
                        nodes=[("assistant", 0, 0, dict(style="Style: elevated drone view looking down at an angle, showing the whole building in its surroundings, crisp midday light.")),
                               ("gen", 560, 0, {})], wires=[(0, 1)]),
    "Three evening options": dict(note="Connect your picture to the Assistant and to the Generator. You get three prompts and one picture each.",
                                  nodes=[("assistant", 0, 0, dict(count=3, style="Style: exterior at dusk, deep blue sky, warm light glowing from every window and outdoor light, long soft reflections on glass and paving.")),
                                         ("gen", 560, 0, {})], wires=[(0, 1)]),
    "Match another angle": dict(note="Connect the finished view and the new ArchiCAD capture to the Match Angle card, then press Match angle. Plants, trees and surroundings stay in the same places.",
                                nodes=[("angle", 0, 0, {})], wires=[]),
    "Clean up and enlarge": dict(note="Connect a picture to the upscaler. The neural enhancer then adds realism.",
                                 nodes=[("upscale", 0, 0, {}), ("rtx", 560, 0, {})], wires=[(0, 1)]),
}

SAMPLES = {
    "Exterior in three steps": dict(image="exterior", nodes=[("assistant", 360, -140, dict(style="Style: exterior at dusk, deep blue sky, warm light glowing from every window and outdoor light, long soft reflections on glass and paving.")),
                                                             ("gen", 900, 0, {})], wires=[("img", 0), ("img", 1), (0, 1)]),
    "Interior variations": dict(image="interior", nodes=[("assistant", 360, -140, dict(count=3, style="Style: photorealistic interior lit by daylight through the openings, lived-in styling, believable textures and soft depth of field.")),
                                                         ("gen", 900, 0, {})], wires=[("img", 0), ("img", 1), (0, 1)]),
    "Match another angle": dict(image="exterior", image2="exterior_b", nodes=[("angle", 360, 0, {})], wires=[("img", 0), ("img2", 0)]),
    "Enlarge and compare": dict(image="exterior", nodes=[("upscale", 360, 0, {}), ("rtx", 900, 0, {})], wires=[("img", 0), (0, 1)]),
}


def _centre(c):
    return c._view_center()


def _spawn(c, spec, anchor, img_path=None, img2_path=None):
    """Builds the nodes of a look or sample board at anchor. Returns the list of nodes (the picture node, when there is one, first)."""
    made = []
    img = None
    if img_path:
        img = c.add_image(img_path, anchor + QPointF(-460, 0))
    img2 = c.add_image(img2_path, anchor + QPointF(-460, 260)) if img2_path else None
    for kind, dx, dy, extra in spec["nodes"]:
        n = c.add_tool(kind, anchor + QPointF(dx, dy))
        if extra:
            d = n.to_json() if hasattr(n, "to_json") else {}
            d.update(extra)
            try:
                n.load_extra(d)
            except Exception:
                pass
        made.append(n)
    for a, b in spec["wires"]:
        src = img if a == "img" else (img2 if a == "img2" else made[a])
        if src is not None:
            c.connect_nodes(src, made[b])
    if spec.get("note"):
        t = c.add_text(anchor + QPointF(0, -230), "note")
        t.edit.setPlainText(spec["note"])
        made.append(t)
    if img2 is not None:
        made.insert(0, img2)
    if img is not None:
        made.insert(0, img)
    _clear_space(c, made)
    c.scene().clearSelection()
    for n in made:
        n.setSelected(True)
    c.touch()
    return made


def _clear_space(c, made):
    """Slides the new group down until it no longer sits on top of cards that were already there."""
    new = set(made)
    old = [n for n in c.nodes if n not in new]
    for _ in range(40):
        box = made[0].sceneBoundingRect()
        for n in made[1:]:
            box = box.united(n.sceneBoundingRect())
        if not any(box.intersects(o.sceneBoundingRect()) for o in old):
            return
        for n in made:
            n.setPos(n.pos() + QPointF(0, 120))


def add_look(c, name):
    return _spawn(c, LOOKS[name], _centre(c) + QPointF(-300, 0))


def build_sample(c, name="Exterior in three steps"):
    spec = SAMPLES[name]
    path = make_sample_image(os.path.join(_data_dir(), "samples", "sample_%s.png" % spec["image"]), spec["image"])
    p2 = make_sample_image(os.path.join(_data_dir(), "samples", "sample_%s.png" % spec["image2"]), spec["image2"]) if spec.get("image2") else None
    return _spawn(c, spec, _centre(c) + QPointF(-300, 0), path, p2)


# ================================================================ guided start
class GuidedStart(QDialog):
    def __init__(self, c):
        super().__init__(c.window())
        self.c = c
        self.setWindowTitle("Welcome to MOT Studio Render")
        self.resize(560, 380)
        v = QVBoxLayout(self)
        self.stack = QStackedWidget()
        v.addWidget(self.stack, 1)
        self.key_lab = QLabel()
        self.key_lab.setWordWrap(True)
        pages = [
            ("1. Your Comfy key", "Cloud models (Claude, Gemini, the image and video generators) run through one Comfy key and use Comfy credits. Local models run on this computer and are free.", self._page_key),
            ("2. Get a picture in", "Put a picture on the canvas: capture the ArchiCAD window, capture an area of the screen, or drag a picture in. Capture area also works from any program with Ctrl+Alt+A.", self._page_capture),
            ("3. Try a sample", "Makes a small board with a drawn sample building: a picture, an Assistant that writes the prompt, and a Generator. Nothing runs and nothing is spent until you press Generate; the cost shows above the card first.", self._page_sample),
        ]
        for title, text, builder in pages:
            w = QWidget()
            lv = QVBoxLayout(w)
            h = QLabel("<h2>%s</h2>" % title)
            lv.addWidget(h)
            t = QLabel(text)
            t.setWordWrap(True)
            lv.addWidget(t)
            builder(lv)
            lv.addStretch(1)
            self.stack.addWidget(w)
        row = QHBoxLayout()
        self.skip = QPushButton("Skip")
        self.back = QPushButton("Back")
        self.next = QPushButton("Next")
        self.skip.clicked.connect(self._finish)
        self.back.clicked.connect(lambda: self._go(-1))
        self.next.clicked.connect(lambda: self._go(1))
        row.addWidget(self.skip)
        row.addStretch(1)
        row.addWidget(self.back)
        row.addWidget(self.next)
        v.addLayout(row)
        self._go(0)

    def _page_key(self, lv):
        lv.addWidget(self.key_lab)
        b = QPushButton("Open Cloud account (add or change the key)")
        b.clicked.connect(lambda: self.c.win.show_page(self.c.win.account_page) if hasattr(self.c.win, "account_page") else None)
        lv.addWidget(b)
        r = QPushButton("Check the key")
        r.clicked.connect(self.check_key)
        lv.addWidget(r)
        self.check_key(quiet=True)

    def check_key(self, quiet=False):
        key = self.c.win.cloud_key()
        if not key:
            self.key_lab.setText("No key saved yet. You can still use local models. Add a key to use the cloud models.")
            return None
        self.key_lab.setText("Key found. Checking it...")
        import cloud_client
        th = _Work(lambda prog: cloud_client.balance(key), self)

        def fin(res, err, th=th):
            self.key_lab.setText(("The key did not work: %s" % err) if err else "Connected. About %s credits left." % self.c.money(res["credits"]).split(" ")[0])
        th.done.connect(fin)
        self._th = th
        th.start()
        return th

    def _page_capture(self, lv):
        r = QHBoxLayout()
        for txt, fn in (("Capture the ArchiCAD window", lambda: self.c.capture_screen()), ("Capture an area", lambda: self.c.capture_area())):
            b = QPushButton(txt)
            b.clicked.connect(lambda _=False, f=fn: f())
            r.addWidget(b)
        lv.addLayout(r)

    def _page_sample(self, lv):
        b = QPushButton("Make the sample board")
        b.clicked.connect(self._sample)
        lv.addWidget(b)
        self.sample_lab = QLabel("")
        self.sample_lab.setWordWrap(True)
        lv.addWidget(self.sample_lab)

    def _sample(self):
        build_sample(self.c, "Exterior in three steps")
        self.sample_lab.setText("Done. The board is on the canvas. Press Generate on the Generator when you are ready; its estimated cost is shown above it.")

    def _go(self, d):
        i = self.stack.currentIndex()
        if d > 0 and i == self.stack.count() - 1:
            return self._finish()
        i = max(0, min(self.stack.count() - 1, i + d))
        self.stack.setCurrentIndex(i)
        self.back.setEnabled(i > 0)
        self.next.setText("Finish" if i == self.stack.count() - 1 else "Next")

    def _finish(self):
        M = _M()
        M.SETTINGS["onboarded"] = True
        M.save_settings()
        self.close()


def show_guided(c):
    d = GuidedStart(c)
    d.show()
    c._guided = d
    return d


def maybe_guided(c):
    M = _M()
    if not M.SETTINGS.get("onboarded") and not c.nodes:
        QTimer.singleShot(1500, lambda: show_guided(c) if not c.nodes else None)


# ================================================================ compact view
def compact_on(c):
    return bool(getattr(c, "_compact", False))


def set_compact(c, on):
    on = bool(on)
    c._compact = on
    for n in c.nodes:
        if not isinstance(n, GenNode) or n.kind == "timeline":
            continue
        if on and not hasattr(n, "_full_h"):
            n._full_h = n.h
            n.proxy.setVisible(False)
            n.prepareGeometryChange()
            n.h = n.IMG_H
        elif not on and hasattr(n, "_full_h"):
            n.prepareGeometryChange()
            n.h = n._full_h
            del n._full_h
            n.proxy.setVisible(True)
        n.update()
    for w in c.wires:
        w.refresh()
    c.scene().update()


class _FullSize:
    """Saving always stores the real card sizes, never the compact ones."""

    def __init__(self, c):
        self.c = c

    def __enter__(self):
        self.saved = [(n, n.h) for n in self.c.nodes if hasattr(n, "_full_h")]
        for n, _ in self.saved:
            n.h = n._full_h
        return self

    def __exit__(self, *a):
        for n, h in self.saved:
            n.h = h


# ================================================================ result stars
def marks(n):
    if not hasattr(n, "marks"):
        n.marks = {}
    return n.marks


def current_result(n):
    return str(n.history[n.hi]) if getattr(n, "history", None) and 0 <= n.hi < len(n.history) else ""


def set_mark(n, what):
    r = current_result(n)
    if not r:
        return
    m = marks(n)
    if what and m.get(r) != what:
        m[r] = what
    else:
        m.pop(r, None)                                       # the same key again takes the mark off
    n.update()
    n.canvas.touch()


def step_filtered(n, i):
    """With the star filter on, the result arrows skip results that are not starred."""
    if not getattr(n.canvas, "star_filter", False):
        return i
    m = marks(n)
    d = 1 if i >= n.hi else -1
    j = i
    while 0 <= j < len(n.history):
        if m.get(str(n.history[j])) == "star":
            return j
        j += d
    return n.hi


def use_result_as_picture(c, n):
    r = current_result(n)
    if not r or not os.path.exists(r) or r.lower().endswith((".mp4", ".mov", ".mkv", ".webm")):
        return None
    return c.add_image(r, n.pos() + QPointF(n.w + 60, 0))


# ================================================================ keyboard sheet
SHORTCUTS = [("Space", "Add a node (search by name)"), ("Y", "Knife: cut connections"), ("G", "Snap to the grid on / off"), ("Ctrl+Enter", "Run the selected card"),
             ("Esc", "Stop what is running"), ("Ctrl+Z / Ctrl+Shift+Z", "Undo / redo"), ("Ctrl+D", "Duplicate the selected cards"), ("Delete", "Delete the selected cards"),
             ("Ctrl+V", "Paste a picture"), ("S", "Star the shown result of the selected card"), ("X", "Reject the shown result"), ("Ctrl+Alt+A", "Capture an area of the screen (from any program)"),
             ("Middle mouse / Space-drag", "Move the canvas"), ("Mouse wheel", "Zoom"), ("?", "This list"), ("Double-click a text result", "Copy it")]


def show_shortcuts(c):
    d = QDialog(c.window())
    d.setWindowTitle("Keyboard shortcuts")
    v = QVBoxLayout(d)
    t = QTextBrowser()
    t.setHtml("<table cellpadding=5>" + "".join("<tr><td><b>%s</b></td><td>%s</td></tr>" % (a, b) for a, b in SHORTCUTS) + "</table>")
    v.addWidget(t)
    d.resize(520, 520)
    d.show()
    c._sheet = d
    return d


# ================================================================ tooltips that say what a run costs
TIPS = {"model": "Which model makes the result. Cloud models use Comfy credits; local ones run on this computer and are free.",
        "ratio_cb": "Shape of the picture (Auto follows the first connected picture).",
        "tier": "Size of the picture: 1K is about 1 megapixel, 2K about 4, 4K about 16. Bigger costs more and takes longer.",
        "seed_ed": "Same seed and same prompt give the same picture. Empty means a new random one each time.",
        "prompt": "Describe what you want. Pictures and text connected to this card are used as well.",
        "scale": "How many times bigger the result is. Larger sizes cost more time.",
        "mode": "What the enhancer does. Needs an NVIDIA RTX card; it runs on this computer and is free.",
        "fpsb": "Frames per second for smooth motion.",
        "brain": "Which model answers. It runs through your Comfy key and uses Comfy credits.",
        "think": "How hard it thinks before answering: Low is quick and cheapest, High costs more.",
        "style_cb": "A look for the prompt: light, time of day and camera.",
        "count_cb": "How many prompts to write. More than one gives one prompt per line.",
        "ctl_btn": "Open the sliders: style, intensity, passes, super resolution, coloring, sharpening and grain. Free: runs on this computer."}


BUTTON_TIPS = {"@": "Insert the name of a connected picture into the prompt (@name), so the prompt can point at it.", "x1": "How many pictures to make in one run. More cost more.",
               "Reset": "Put these settings back to their start values.", "Select area...": "Choose the part of the picture to work on.",
               "\u25b2": "Move this one up.", "\u25bc": "Move this one down."}


def _guess_combo(w):
    items = [w.itemText(i) for i in range(w.count())]
    first = " ".join(items[:4])
    if re.search(r"\d:\d|Same as picture", first):
        return "The shape (aspect ratio) of the result."
    if re.search(r"^\d+ s\b", items[0] if items else ""):
        return "How long the clip is. Longer clips cost more and take longer."
    if re.search(r"\d{3,4}p", first):
        return "The size of the result. Bigger looks sharper and costs more."
    if re.search(r"Photo|Illustration", first):
        return "What kind of picture this is, so noise and detail are treated the right way."
    if re.search(r"view|Front|Back", first, re.I):
        return "Which camera position to show the scene from."
    if re.search(r"White|Black|grey", first):
        return "The colour put behind the subject."
    if re.search(r"\d x \d", first):
        return "How many variations to make (a grid of this size)."
    if re.search(r"prompt|instruction", first, re.I):
        return "What kind of text the agent writes."
    return "Choose an option."


def ensure_tips(n):
    if not isinstance(n, GenNode):
        return
    for attr, tip in TIPS.items():
        w = getattr(n, attr, None)
        if w is not None and hasattr(w, "toolTip") and not w.toolTip():
            w.setToolTip(tip)
    for b in n.gw.findChildren(QPushButton):
        if not b.toolTip() and b.text() in BUTTON_TIPS:
            b.setToolTip(BUTTON_TIPS[b.text()])
        elif not b.toolTip() and re.fullmatch(r"x\d+", b.text()):
            b.setToolTip(BUTTON_TIPS["x1"])
    for w in n.gw.findChildren(QLineEdit) + n.gw.findChildren(QCheckBox):
        if not w.toolTip() and not isinstance(w.parent(), QComboBox) and re.fullmatch(r"x\d+", w.text()):
            w.setToolTip(BUTTON_TIPS["x1"])
    for cb in n.gw.findChildren(QComboBox):
        if not cb.toolTip() and cb.count() and not isinstance(cb.parent(), QComboBox):
            cb.setToolTip(_guess_combo(cb))
    update_run_tip(n)


def update_run_tip(n):
    est = getattr(n, "est", "") or ""
    base = "Run this card (Ctrl+Enter). While it works the button says Stop (Esc)."
    if est:
        base += "\nEstimated cost: " + est
    elif n.kind in ("rtx", "upscale") and not est:
        base += "\nCost: shown here once the price is known."
    if getattr(n, "extra_tip", ""):
        base += "\n" + n.extra_tip
    if not n.busy:
        n.run_btn.setToolTip(base)


def missing_tips(c):
    """[(card title, widget text or class)] for every control in a card that still has no tooltip (used by the self-test)."""
    out = []
    for n in c.nodes:
        if isinstance(n, GenNode):
            for cls in (QComboBox, QPushButton, QCheckBox, QLineEdit, QSlider):
                for w in n.gw.findChildren(cls):
                    if w.isVisibleTo(n.gw) and not w.toolTip() and not isinstance(w.parent(), QComboBox):
                        out.append((n.title, getattr(w, "text", lambda: "")() or w.__class__.__name__))
    return out


# ================================================================ motion
def pop_in(n):
    """A new card eases in instead of appearing."""
    try:
        a = QVariantAnimation()
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.setDuration(220)
        a.valueChanged.connect(lambda v, n=n: n.setOpacity(float(v)))
        a.finished.connect(lambda n=n: n.setOpacity(1.0))
        n.setOpacity(0.0)
        n._pop = a
        a.start()
    except Exception:
        n.setOpacity(1.0)


def finish_pulse(n):
    try:
        a = QVariantAnimation()
        a.setStartValue(0.6)
        a.setEndValue(1.0)
        a.setDuration(380)
        a.valueChanged.connect(lambda v, n=n: n.setOpacity(float(v)))
        a.finished.connect(lambda n=n: n.setOpacity(1.0))
        n._pulse = a
        a.start()
    except Exception:
        pass


# ================================================================ What's new
def release_notes():
    p = _app_file("RELEASE_NOTES.md")
    try:
        with open(p, encoding="utf-8") as f:
            return f.read()
    except Exception:
        return ""


def _vkey(s):
    return tuple(int(x) for x in re.findall(r"\d+", s))


def notes_since(text, seen):
    """The '## X.Y.Z' blocks of the release notes newer than the version last seen (all of them, newest first, when none was seen)."""
    blocks = re.split(r"(?m)^(?=## )", text)
    out = []
    for b in blocks:
        m = re.match(r"## ([\d.]+)", b)
        if m and (not seen or _vkey(m.group(1)) > _vkey(seen)):
            out.append((m.group(1), b.strip()))
    return out


def current_version(text=None):
    text = release_notes() if text is None else text
    m = re.search(r"(?m)^## ([\d.]+)", text)
    return m.group(1) if m else ""


def show_whats_new(c, since=None, limit=6):
    text = release_notes()
    blocks = notes_since(text, since)[:limit]
    if not blocks:
        QMessageBox.information(c, "What's new", "No release notes found.")
        return None
    d = QDialog(c.window())
    d.setWindowTitle("What's new")
    v = QVBoxLayout(d)
    t = QTextBrowser()
    t.setMarkdown("\n\n".join(b for _, b in blocks))
    v.addWidget(t)
    b = QPushButton("Close")
    b.clicked.connect(d.accept)
    v.addWidget(b)
    d.resize(640, 560)
    d.show()
    c._news = d
    return d


def maybe_whats_new(c):
    M = _M()
    cur = current_version()
    seen = M.SETTINGS.get("seen_version", "")
    if not cur or seen == cur:
        return
    M.SETTINGS["seen_version"] = cur
    M.save_settings()
    if seen:                                                 # not on the very first start: the guided start comes then
        QTimer.singleShot(2500, lambda: show_whats_new(c, seen))


# ================================================================ reports (with a cleaned log) and opt-in usage counts
_SECRET = re.compile(r"(?i)((?:api[_-]?key|authorization|bearer|token|secret|password|x-api-key)[\"'=: ]+)[^\s\"',}]+")
_LONG = re.compile(r"\b[A-Za-z0-9_\-]{28,}\b")


def redact(text):
    text = _SECRET.sub(lambda m: m.group(1) + "[hidden]", text)
    return _LONG.sub("[hidden]", text)


def _tail(path, n=200):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-n:])
    except OSError:
        return ""


def usage_file():
    return os.path.join(_data_dir(), "usage_counts.json")


def usage_on():
    return bool(_M().SETTINGS.get("usage_opt_in"))


def usage_counts():
    try:
        with open(usage_file(), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def count_use(kind):
    if not usage_on():
        return
    d = usage_counts()
    d[kind] = d.get(kind, 0) + 1
    try:
        with open(usage_file(), "w", encoding="utf-8") as f:
            json.dump(d, f)
    except OSError:
        pass


def build_report(c, note="", error="", out_dir=None):
    """A zip with the cleaned run log, engine log, version, system and card kinds on the board (no pictures, no keys). Returns its path."""
    M = _M()
    out_dir = out_dir or os.path.join(M.DATA_DIR, "reports")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "report_%s.zip" % time.strftime("%Y%m%d_%H%M%S"))
    kinds = {}
    for n in c.nodes:
        kinds[n.kind] = kinds.get(n.kind, 0) + 1
    info = ["MOT Studio Render report", "Version: %s" % (current_version() or "unknown"), "System: %s %s" % (platform.system(), platform.version()), "Python: %s" % sys.version.split()[0],
            "Cards on the board: %s" % json.dumps(kinds), "", "What happened (your words):", note or "-", "", "The message on the card:", error or "-"]
    if usage_on():
        info += ["", "Usage counts (you opted in): %s" % json.dumps(usage_counts())]
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("report.txt", redact("\n".join(info)))
        z.writestr("last_run.log", redact(_tail(os.path.join(M.DATA_DIR, "last_run.log"))))
        z.writestr("engine.log", redact(_tail(os.path.join(M.DATA_DIR, "engine.log"))))
    return path


def show_report(c, error=""):
    M = _M()
    d = QDialog(c.window())
    d.setWindowTitle("Send a report")
    d.resize(560, 420)
    v = QVBoxLayout(d)
    v.addWidget(QLabel("Say what you were doing and what went wrong. The report holds your words, the cleaned run log and engine log, the version and the kinds of cards on the board. "
                       "No pictures and no keys are included."))
    v.itemAt(0).widget().setWordWrap(True)
    box = QPlainTextEdit()
    box.setPlaceholderText("What were you doing? What did you expect?")
    v.addWidget(box, 1)
    to = QLineEdit(M.SETTINGS.get("report_email", ""))
    to.setPlaceholderText("Email address to send it to")
    v.addWidget(to)
    st = QLabel("")
    st.setWordWrap(True)
    v.addWidget(st)
    r = QHBoxLayout()
    go = QPushButton("Create report and open an email")
    cl = QPushButton("Close")
    r.addStretch(1)
    r.addWidget(cl)
    r.addWidget(go)
    v.addLayout(r)

    def make():
        p = build_report(c, box.toPlainText(), error)
        M.SETTINGS["report_email"] = to.text().strip()
        M.save_settings()
        st.setText("Report saved: %s\nAttach this file to the email that opens." % p)
        QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(p)))
        if to.text().strip():
            QDesktopServices.openUrl(QUrl("mailto:%s?subject=%s&body=%s" % (to.text().strip(), QUrl.toPercentEncoding("MOT Studio Render report").data().decode(),
                                                                            QUrl.toPercentEncoding("Report attached: " + os.path.basename(p)).data().decode())))
        d._made = p
    go.clicked.connect(make)
    cl.clicked.connect(d.accept)
    d.show()
    c._report = d
    return d


# ================================================================ wiring
def _more_menu_plus(orig):
    def more(self):
        m = orig(self)
        m.addSeparator()
        sub = m.addMenu("Starter looks")
        for name in LOOKS:
            sub.addAction(name, lambda name=name: add_look(self, name))
        sub = m.addMenu("Sample boards")
        for name in SAMPLES:
            sub.addAction(name, lambda name=name: build_sample(self, name))
        a = m.addAction("Compact view (titles and pictures only)")
        a.setCheckable(True)
        a.setChecked(compact_on(self))
        a.triggered.connect(lambda on: set_compact(self, on))
        a = m.addAction("Only show starred results")
        a.setCheckable(True)
        a.setChecked(bool(getattr(self, "star_filter", False)))
        a.triggered.connect(lambda on: setattr(self, "star_filter", bool(on)))
        m.addSeparator()
        m.addAction("Guided start", lambda: show_guided(self))
        m.addAction("Keyboard shortcuts (?)", lambda: show_shortcuts(self))
        m.addAction("What's new", lambda: show_whats_new(self, None, 3))
        m.addAction("Send a report...", lambda: show_report(self))
        a = m.addAction("Share anonymous usage counts with reports (off by default)")
        a.setCheckable(True)
        a.setChecked(usage_on())
        a.triggered.connect(lambda on: (_M().SETTINGS.__setitem__("usage_opt_in", bool(on)), _M().save_settings()))
        return m
    return more


def menu_hook(c, m, it):
    if not isinstance(it, GenNode) or not getattr(it, "history", None):
        return
    m.addSeparator()
    r = current_result(it)
    cur = marks(it).get(r)
    m.addAction("Unstar this result\tS" if cur == "star" else "Star this result\tS", lambda: set_mark(it, "star"))
    m.addAction("Take the reject mark off\tX" if cur == "reject" else "Reject this result\tX", lambda: set_mark(it, "reject"))
    if r and os.path.exists(r) and not r.lower().endswith((".mp4", ".mov", ".mkv", ".webm")):
        m.addAction("Use this result as a new picture card", lambda: use_result_as_picture(c, it))


def install():
    NodeCanvas._more_menu = _more_menu_plus(NodeCanvas._more_menu)
    NC.MENU_HOOKS.append(menu_hook)
    polish.REPORT_HOOK = lambda err: show_report(_active_canvas(), err)
    # --- a new card eases in, and carries its tooltips
    _reg = NodeCanvas._register

    def _register(self, n, pos):
        r = _reg(self, n, pos)
        if isinstance(n, GenNode):
            ensure_tips(n)
            QTimer.singleShot(0, lambda n=n: ensure_tips(n))        # controls a card adds after it is registered
        if not self._loading:
            pop_in(n)
        if compact_on(self) and isinstance(n, GenNode):
            set_compact(self, True)
        return r
    NodeCanvas._register = _register
    # --- cost in the run button's tooltip
    _sc = NodeCanvas._show_cost

    def _show_cost(self, n):
        _sc(self, n)
        if isinstance(n, GenNode):
            update_run_tip(n)
    NodeCanvas._show_cost = _show_cost
    # --- finished runs pulse once
    _sb = GenNode.set_busy

    def set_busy(self, b, text=""):
        was = self.busy
        _sb(self, b, text)
        if was and not b and text and not text.startswith(("Stopped", "Error")):
            finish_pulse(self)
        if not b:
            update_run_tip(self)
    GenNode.set_busy = set_busy
    # --- result stars: stored with the card, shown as a badge, skipped by the arrows when the filter is on
    _tj = GenNode.to_json

    def to_json(self):
        d = _tj(self)
        if getattr(self, "marks", None):
            d["marks"] = {k: v for k, v in self.marks.items() if k in [str(h) for h in self.history]}
        return d
    GenNode.to_json = to_json
    _mk = NodeCanvas._make_

    def _make_(self, d, pos, nid=None):
        n = _mk(self, d, pos, nid)
        if n is not None and isinstance(d.get("marks"), dict) and d.get("marks"):
            n.marks = dict(d["marks"])
        return n
    NodeCanvas._make_ = _make_
    _sh = GenNode.show_history

    def show_history(self, i):
        return _sh(self, step_filtered(self, i))
    GenNode.show_history = show_history
    _paint = GenNode.paint

    def paint(self, p, opt, widget=None):
        _paint(self, p, opt, widget)
        what = marks(self).get(current_result(self)) if getattr(self, "history", None) else None
        if what:
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            r = QRectF(10, 10, 30, 30)
            p.setPen(QPen(QColor(255, 255, 255, 90), 1))
            p.setBrush(QColor(20, 18, 14, 215))
            p.drawEllipse(r)
            f = QFont(p.font())
            f.setPixelSize(17)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(_palette.theme_qss("#e0cf94")) if what == "star" else QColor("#e06a5a"))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, "★" if what == "star" else "✕")
            p.restore()
    GenNode.paint = paint
    # --- keys: S star, X reject, ? shortcut sheet
    _key = NodeCanvas.keyPressEvent

    def keyPressEvent(self, e):
        if not self._typing() and not e.isAutoRepeat():
            sel = [n for n in self.scene().selectedItems() if isinstance(n, GenNode) and getattr(n, "history", None)]
            if e.key() == Qt.Key.Key_Question or (e.key() == Qt.Key.Key_Slash and e.modifiers() & Qt.KeyboardModifier.ShiftModifier):
                show_shortcuts(self)
                return
            if sel and not (e.modifiers() & ~Qt.KeyboardModifier.ShiftModifier) and e.key() in (Qt.Key.Key_S, Qt.Key.Key_X):
                for n in sel:
                    set_mark(n, "star" if e.key() == Qt.Key.Key_S else "reject")
                return
        return _key(self, e)
    NodeCanvas.keyPressEvent = keyPressEvent
    # --- compact view never leaks into saved sizes
    _save = NodeCanvas.save

    def save(self):
        with _FullSize(self):
            _save(self)
    NodeCanvas.save = save
    _snap = NodeCanvas._snap

    def snap(self):
        with _FullSize(self):
            return _snap(self)
    NodeCanvas._snap = snap
    # --- first start and updates
    _load = NodeCanvas.load

    def load(self):
        _load(self)
        maybe_guided(self)
        maybe_whats_new(self)
    NodeCanvas.load = load
    # --- usage counts
    _run = NodeCanvas.run_node

    def run_node(self, n, chained=False):
        ok = _run(self, n, chained)
        if ok:
            count_use(n.kind)
        return ok
    NodeCanvas.run_node = run_node


def _active_canvas():
    from PySide6.QtWidgets import QApplication
    for w in QApplication.topLevelWidgets():
        c = getattr(w, "nodes", None)
        if isinstance(c, NodeCanvas):
            return c
    return None


install()
