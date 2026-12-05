"""Two helpers for delivering a matching set of views to a client.

Time-of-day set: right-click a picture, tick the times (golden hour, dusk, night ...) and one Image Generator card per time is made,
already wired to that picture and filled with a tested prompt that changes only the light and sky. They can be run straight away.

Style lock: the photographic look of one approved render (colour grade, contrast, lens feel, how materials and sky are treated) is read once,
saved with the project, and added to every later picture the project makes, so the whole set matches.
"""
import json
import os

from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import (QCheckBox, QDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QVBoxLayout)

import node_canvas as NC
from node_canvas import GenNode, Node, NodeCanvas, _Work

KEEP = ("Keep the building, camera position, framing, materials, landscaping, furniture, people and vehicles exactly as in the picture. "
        "Change only the time of day: the light, the sky and everything the light does (shadows, reflections, glow from windows and lamps). ")

TIMES = (
    ("Sunrise", "Make it sunrise: the sun just above the horizon on one side, a soft peach and pale gold sky fading to cool blue, long gentle shadows, "
                "warm light on the faces of the walls that face the sun and cool blue shadows elsewhere, a little morning haze in the distance."),
    ("Morning", "Make it a clear morning: soft warm daylight from a medium-low sun, a clean pale blue sky, soft shadows with some length, fresh and bright."),
    ("Midday", "Make it midday: a high bright sun, short crisp shadows, a clear deep blue sky with a few small clouds, strong clean light and true colours."),
    ("Golden hour", "Make it golden hour: low warm sun, long soft shadows, golden light glowing on the walls, roof and planting, a sky shading from blue to orange and pink."),
    ("Dusk", "Make it dusk, the blue hour: a deep blue sky with a last warm band at the horizon, the walls softly lit by the sky, every interior light switched on "
             "and glowing warm through the windows, outdoor lights on, with soft warm reflections on paving and glass."),
    ("Night", "Make it night: a dark blue-black sky with a few stars, the building lit by warm interior light through the windows and by garden and entrance lights, "
              "pools of warm light on the ground, soft moonlight on the walls, deep but readable shadows."),
)


def _nodes_sel(c):
    return [x for x in c.scene().selectedItems() if isinstance(x, Node)]


# ---------------------------------------------------------------- time-of-day set
def time_set(c, src):
    if not getattr(src, "path", "") or getattr(src, "is_video", False) or not os.path.exists(src.path):
        c.win.toast("Right-click a picture (not a video) to make a time-of-day set from it.")
        return None
    d = QDialog(c)
    d.setWindowTitle("Time-of-day set")
    d.resize(440, 420)
    v = QVBoxLayout(d)
    v.setContentsMargins(20, 18, 20, 18)
    v.setSpacing(10)
    t = QLabel("One Image Generator card is made for each time you tick, wired to \"%s\". Each changes only the light and sky and keeps the building, camera and landscaping." % src.title)
    t.setWordWrap(True)
    v.addWidget(t)
    boxes = []
    for nm, _txt in TIMES:
        b = QCheckBox(nm)
        b.setChecked(nm in ("Golden hour", "Dusk", "Night"))
        v.addWidget(b)
        boxes.append(b)
    n = QLabel("")
    v.addWidget(n)

    def upd():
        k = sum(b.isChecked() for b in boxes)
        n.setText("%d card%s will be made. Each run costs the same as one run of your Image Generator." % (k, "" if k == 1 else "s"))
    for b in boxes:
        b.toggled.connect(lambda _=False: upd())
    upd()
    v.addStretch(1)
    row = QHBoxLayout()
    row.addStretch(1)
    cancel, only, go = QPushButton("Cancel"), QPushButton("Make the cards only"), QPushButton("Make the cards and run them")
    go.setProperty("accent", True)
    cancel.clicked.connect(d.reject)
    res = {"run": False}
    only.clicked.connect(d.accept)
    go.clicked.connect(lambda: (res.update(run=True), d.accept()))
    for w in (cancel, only, go):
        row.addWidget(w)
    v.addLayout(row)
    if d.exec() != QDialog.DialogCode.Accepted:
        return None
    pick = [TIMES[i] for i, b in enumerate(boxes) if b.isChecked()]
    if not pick:
        c.win.toast("Tick at least one time.")
        return None
    x = src.pos().x() + src.w + 200
    y = src.pos().y()
    cards = []
    for nm, txt in pick:
        g = c.add_tool("gen", QPointF(x, y))
        g.title = "%s - %s" % (nm, src.title)
        g.prompt.setPlainText(KEEP + txt)
        c.connect_nodes(src, g)
        g.update()
        cards.append(g)
        y += g.h + 80
    c.touch()
    c.win.toast("%d card%s made." % (len(cards), "" if len(cards) == 1 else "s"))
    if res["run"]:
        c._stopped = False
        c._chain = list(cards)
        c._chain_next()
    return cards


# ---------------------------------------------------------------- style lock
LOOK_SYSTEM = ("You describe the PHOTOGRAPHIC LOOK of an architectural visualisation so other pictures of the same project can be made to match it. "
               "Describe only the treatment, never the subject: the colour grade and white balance, contrast and tonal curve, saturation, how bright and how colourful the sky is treated, "
               "the softness or hardness of the light and shadows, the lens feel (wide or normal, depth of field, sharpness), how materials such as brick, plaster, glass and timber are rendered, "
               "how vegetation is rendered, any grain, bloom or vignette, and the overall mood. Do not name the building, the place, the time of day or the weather, and do not describe the layout. "
               "Write 70 to 110 words of plain sentences, no headings, no lists, no markdown. Output only that text.")
LOCK_RULE = ("PROJECT STYLE LOCK. Give the picture this photographic treatment so it matches the other views of the same project. It changes only the grade, tone, lens feel and finish; "
             "never the subject, geometry, camera, layout or materials, and where it conflicts with an explicit instruction about time of day or weather, that instruction wins. LOOK: ")


def lock_file(c):
    pj = getattr(c.win, "projects", None)
    pid = pj.get()["id"] if hasattr(pj, "get") else "main"
    return os.path.join(os.path.dirname(c.store), "style_lock%s.json" % ("" if pid == "main" else "_" + pid))


def lock_get(c):
    try:
        with open(lock_file(c), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and d.get("text") else None
    except Exception:
        return None


def lock_put(c, d):
    try:
        with open(lock_file(c), "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1)
    except OSError:
        pass
    try:
        c.win._refresh_project()
    except Exception:
        pass


def lock_label(c):
    d = lock_get(c)
    return "" if not d else ("look locked: %s" % d.get("name", "") if d.get("on", True) else "")


def apply(c, g, base):
    """Called when a picture job starts: adds the locked look to the prompt while the project's lock is on."""
    d = lock_get(c)
    if not d or not d.get("on", True):
        return base
    return (base + "\n" if base else "") + LOCK_RULE + d["text"]


def lock_from(c, node):
    if not getattr(node, "path", "") or getattr(node, "is_video", False) or not os.path.exists(node.path):
        c.win.toast("Right-click the approved picture (not a video) to lock its look.")
        return None
    key = c.win.cloud_key()
    if not key:
        c.win.toast("Add your Comfy key first (Cloud account).")
        return None
    import cloud_llm
    png = c._png_of(node.path)[0]
    c.win.toast("Reading the look of this picture...")
    th = _Work(lambda prog: cloud_llm._ask_comfy(key, "anthropic/claude-sonnet-5-5", LOOK_SYSTEM, "Describe the photographic look of this picture.", 1200, 0.2, [png], "low"), c)

    def fin(res, err, th=th):
        c._threads = [t for t in c._threads if t.isRunning()]
        if getattr(th, "credits", 0):
            try:
                c.add_used(node, th.credits)
            except Exception:
                pass
        if err or not (res or "").strip():
            c.win.toast("Could not read the look: %s" % (err or "empty reply")[:90])
            return
        edit_lock(c, node.title, res.strip())
    th.done.connect(fin)
    c._threads.append(th)
    th.start()
    return th


def edit_lock(c, name=None, text=None):
    """Lets you read and change the look text, then saves it and switches the lock on."""
    cur = lock_get(c) or {}
    d = QDialog(c)
    d.setWindowTitle("Style lock for this project")
    d.resize(560, 420)
    v = QVBoxLayout(d)
    v.setContentsMargins(20, 18, 20, 18)
    v.setSpacing(10)
    lab = QLabel("This look is added to every picture this project makes while the lock is on. Edit it if you like.")
    lab.setWordWrap(True)
    v.addWidget(lab)
    nm = QLineEdit(name or cur.get("name", "Approved look"))
    v.addWidget(nm)
    tx = QPlainTextEdit(text or cur.get("text", ""))
    v.addWidget(tx, 1)
    row = QHBoxLayout()
    row.addStretch(1)
    cancel, ok = QPushButton("Cancel"), QPushButton("Save and lock")
    ok.setProperty("accent", True)
    cancel.clicked.connect(d.reject)
    ok.clicked.connect(d.accept)
    if cur:
        rm = QPushButton("Remove the lock")
        rm.clicked.connect(lambda: (clear(c), d.reject()))
        row.insertWidget(0, rm)
    row.addWidget(cancel)
    row.addWidget(ok)
    v.addLayout(row)
    if d.exec() != QDialog.DialogCode.Accepted or not tx.toPlainText().strip():
        return None
    out = {"name": nm.text().strip() or "Approved look", "text": tx.toPlainText().strip(), "on": True}
    lock_put(c, out)
    c.win.toast("Style lock is on: %s" % out["name"])
    return out


def toggle(c):
    d = lock_get(c)
    if not d:
        c.win.toast("No look is locked yet. Right-click an approved picture and choose Lock this look.")
        return
    d["on"] = not d.get("on", True)
    lock_put(c, d)
    c.win.toast("Style lock %s." % ("on" if d["on"] else "off"))


def clear(c):
    try:
        os.remove(lock_file(c))
    except OSError:
        pass
    try:
        c.win._refresh_project()
    except Exception:
        pass
    c.win.toast("Style lock removed.")


# ---------------------------------------------------------------- menus
def menu_hook(c, m, it):
    if not isinstance(it, Node) or not getattr(it, "path", "") or getattr(it, "is_video", False):
        return
    m.addSeparator()
    m.addAction("Time-of-day set (dawn, midday, dusk, night)...", lambda n=it: time_set(c, n))
    m.addAction("Lock this picture's look for the project...", lambda n=it: lock_from(c, n))
    d = lock_get(c)
    if d:
        m.addAction("Style lock is %s: turn %s" % ("ON" if d.get("on", True) else "OFF", "off" if d.get("on", True) else "on"), lambda: toggle(c))
        m.addAction("Edit or remove the style lock...", lambda: edit_lock(c))


NC.MENU_HOOKS.append(menu_hook)
