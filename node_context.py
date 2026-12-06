"""Context fill: redraw the grey neighbours, the empty plot and the street of a finished view as believable surroundings.

It is a Redo Region card that is set up for you: SAM 3 outlines the grey massing blocks (or the bare plot, or the road) by name, only that outline is redrawn, and everything else of the picture
stays identical. The depth map of the view (when the card has one) goes in so every building keeps the footprint, height and scale of its block; a connected site picture gives the local look.
Use it from the right-click menu of a Match angle card or any picture: "Fill the surroundings...".
"""
import os

from PySide6.QtCore import QPointF, QTimer
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QFormLayout, QComboBox, QLabel, QLineEdit, QVBoxLayout

import node_canvas as NC
from node_canvas import GenNode

DEPTH_NOTE = ("Picture 3 is the DEPTH MAP of picture 1 (white is near, black is far; it is not a reference and must never appear in the result). Use it for scale and order: a building twice as far is half as big, "
              "and a nearer surface hides what is behind it. ")
SITE_NOTE = "Picture %d shows the real surroundings of the site; copy the architecture, materials, colours, roofs, trees and the feel of the street from it. "

STEPS = {
    "buildings": ("the grey neighbouring buildings", "plain grey or untextured neighbouring buildings and massing blocks",
                  "turn every highlighted grey block into a believable, finished neighbouring building with exactly the footprint, height, roof line and position of the block (never bigger, smaller or moved): real walls, windows, doors, roofs, gutters, boundary walls and gates, "
                  "built in the style of the area%s, lit and shaded like the rest of the picture, with the same sun direction, sky reflection and colour grade. Add their gardens, hedges and trees inside their own plots only"),
    "plot": ("the empty plot", "bare empty ground and the flat plain grey plot",
             "cover every highlighted bare or plain grey ground area with believable ground: grass, scattered shrubs and trees, gravel, sand or paving as suits the area%s, with natural variation, boundary edges and soft shadows that match the rest of the picture. Build no new buildings there and keep the open area open"),
    "road": ("the street", "road, street, pavement and kerb",
             "redraw every highlighted road and pavement as a real street: asphalt or the local surface%s, kerbs, edges, a pavement, road markings, drains and verges, with correct perspective and the same light as the rest of the picture. Put no vehicles or people on it unless asked"),
}
CHOICES = (("The neighbouring buildings (grey blocks)", ("buildings",)),
           ("The empty plot (bare ground)", ("plot",)),
           ("The street and road", ("road",)),
           ("All three, one after the other", ("buildings", "plot", "road")))


def step_prompt(key, style, have_depth, site_no):
    _t, _s, what = STEPS[key]
    st = (" (" + style.strip() + ")") if style.strip() else ""
    out = what % st if "%s" in what else what
    out = out[0].upper() + out[1:] if out else out
    notes = (DEPTH_NOTE if have_depth else "") + (SITE_NOTE % site_no if site_no else "")
    return (out + ". " + notes + "Change nothing outside the highlighted area.").strip()


def _source(it):
    if isinstance(it, GenNode) and getattr(it, "history", None) and 0 <= getattr(it, "hi", -1) < len(it.history):
        return str(it.history[it.hi])
    return getattr(it, "path", "") or ""


def ask_setup(c):
    d = QDialog(c.window())
    d.setWindowTitle("Fill the surroundings")
    v = QVBoxLayout(d)
    lab = QLabel("SAM 3 outlines the part by name and only that part is redrawn; everything else stays identical. A depth map or site picture connected to the card is used for scale and style.")
    lab.setWordWrap(True)
    v.addWidget(lab)
    f = QFormLayout()
    cb = QComboBox()
    for t, _k in CHOICES:
        cb.addItem(t)
    st = QLineEdit()
    st.setPlaceholderText("Optional: the style of the area, e.g. single storey plastered houses with corrugated roofs, Garden Route")
    try:
        import mot_studio_render as M
        st.setText(str(M.SETTINGS.get("context_style", "")))
    except Exception:
        pass
    f.addRow("Fill in:", cb)
    f.addRow("Style of the area:", st)
    v.addLayout(f)
    bb = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    bb.accepted.connect(d.accept)
    bb.rejected.connect(d.reject)
    v.addWidget(bb)
    d.setProperty("combo", cb)
    d.setProperty("style", st)
    c._context_dlg = d
    return d, cb, st


def fill_surroundings(c, src, choice=None, style=None):
    """Makes the Redo Region card(s) for the chosen part(s) of the surroundings, wired to the picture and its depth map / site picture, and runs them when more than one."""
    path = _source(src)
    if not path or not os.path.exists(path):
        return []
    if choice is None:
        d, cb, st = ask_setup(c)
        if d.exec() != QDialog.DialogCode.Accepted:
            return []
        choice, style = cb.currentIndex(), st.text()
        try:
            import mot_studio_render as M
            M.SETTINGS["context_style"] = style
            M.save_settings()
        except Exception:
            pass
    keys = CHOICES[max(0, min(len(CHOICES) - 1, int(choice)))][1]
    depth, site = [], []
    try:
        import node_angle as A
        if getattr(src, "kind", "") == "angle":
            depth = A.depth_nodes(c, src)[-1:]
            site = A.site_nodes(c, src)[:1]
    except Exception:
        pass
    made, prev = [], src
    for i, k in enumerate(keys):
        r = c.add_tool("redo", QPointF(src.pos().x() + src.w + 200 + i * 40, src.pos().y() + i * 40))
        c.connect_nodes(prev, r)
        for n in depth + site:
            c.connect_nodes(n, r)
        r.subject.setText(STEPS[k][1])
        r.prompt.setPlainText(step_prompt(k, style or "", bool(depth), (3 + len(depth)) if site else 0))
        r.title = "Fill: " + STEPS[k][0]
        made.append(r)
        prev = r
    c.touch()
    if len(made) > 1:
        c._stopped = False
        c._chain = list(made)
        src.status.setText("Filling the surroundings in %d steps..." % len(made)) if hasattr(src, "status") else None
        QTimer.singleShot(0, c._chain_next)
    else:
        made[0].status.setText("Ready: press Redo region to redraw %s." % STEPS[keys[0]][0])
    return made


def menu_hook(c, m, it):
    if isinstance(it, NC.Node) and not getattr(it, "is_video", False):
        p = _source(it)
        if p and os.path.exists(p):
            m.addAction("Fill the surroundings (neighbours, plot, street)...", lambda n=it: fill_surroundings(c, n))


NC.MENU_HOOKS.append(menu_hook)
