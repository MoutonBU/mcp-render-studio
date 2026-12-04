"""Match Angle card: connect a finished view (reference) and a new ArchiCAD capture from another camera position, press one button.
The plants, trees, lawn, paving, materials and light of the reference are carried onto the new angle, in the same places around the house.
Step 1 (automatic): a vision model compares both pictures and works out where every planted element sits relative to the house and where it now falls.
Step 2: the image model makes the new angle from the new capture (geometry) with the reference beside it (look and surroundings)."""
import hashlib
import json
import os

from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

import cloud_client
import cloud_llm
from node_canvas import COSTERS, EXTRA_ENTRIES, RUNNERS, GenNode, NodeCanvas, _Work

ANALYSE_MODEL = "vertexai/gemini-3.5-flash"
PREFERRED = ("Nano Banana Pro", "Gemini 3.1 Flash Image", "Seedream 5.5", "Seedream 5.0 Pro", "FLUX.2 Max")

PREAMBLE = ("Picture 1 is the NEW CAMERA ANGLE: a plain model view of a building. Keep its building geometry, proportions, openings, roof, camera position and framing exactly as they are. "
            "The other picture(s) are the FINISHED REFERENCE render of the same building from a different camera position. Make picture 1 look like a finished photograph of that same place: "
            "same materials, colours, sky, time of day and lighting, and the same surroundings. Every tree, bush, hedge, flower bed, lawn area, path, paving, driveway, fence, parked car and "
            "outdoor furniture in the reference must stand in the SAME PLACE around the building, now seen from the new angle: the same species, the same size relative to the house and the "
            "same distance from it. Do not move, add, remove or swap them. Parts of the surroundings that the reference never showed continue in the same style and species. "
            "Do not copy the reference's camera angle or composition. Photorealistic.")

SYSTEM = ("You compare two or more pictures of the same building. Picture 1 is a plain model view from a NEW camera position. The remaining picture(s) are a finished, rendered reference "
          "from another position. Work out how the camera moved (which side of the building picture 1 shows compared to the reference, and whether it is left or right of the reference view). "
          "Then write the part of an image-generation prompt that places the reference's surroundings correctly in picture 1. Do this: (1) list every plant, tree, hedge, lawn, planting bed, path, "
          "paving, driveway, wall, fence, vehicle and outdoor item in the reference, giving its species or material, its size relative to the house and its position relative to FIXED parts of the "
          "building (for example 'two tall palms at the corner nearest the entrance, a low hedge along the left side of the driveway'); (2) for each, say where it now appears in picture 1 "
          "(left, centre, right, foreground, background, beside which wall or opening) or that it is hidden or out of frame; (3) say what the unseen parts of picture 1's surroundings should contain, "
          "continuing the reference's style. Write plain sentences, 150 to 260 words, no headings, no lists, no markdown. Output only that text.")


MEMORY_SYSTEM = ("You study a finished architectural render and write down its SCENE MEMORY, so the same scene can later be redrawn from any other camera angle with everything in the same place. "
                 "First fix the house's own frame: name its sides and corners from what is visible (for example 'the entrance side', 'the garage end', 'front-left corner as seen in this picture', 'the side with the large sliding doors'). "
                 "Then list EVERY plant, tree, hedge, shrub group, flower bed, lawn area, path, paving, driveway, wall, fence, vehicle, pool and outdoor item. For each give a number, what it is (species or material), its size "
                 "relative to the house (for example 'about two thirds of the eaves height'), and its position anchored to the house frame: which side or corner, how far from the wall in wall-widths or metres, and what it stands next to. "
                 "Also note the sky, time of day, light direction and main materials and colours of the building. Plain numbered lines, no headings, no markdown, 150 to 400 words. Output only the memory.")


def _memory_file():
    import mot_studio_render as M
    return os.path.join(M.DATA_DIR, "scene_memory.json")


def memory_key(paths):
    h = hashlib.sha1()
    for p in paths:
        try:
            with open(p, "rb") as f:
                h.update(f.read())
        except OSError:
            h.update(p.encode())
    return h.hexdigest()[:16]


def _mem_all():
    try:
        with open(_memory_file(), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def load_memory(key):
    return _mem_all().get(key, "")


def save_memory(key, text):
    d = _mem_all()
    if text:
        d[key] = text
    else:
        d.pop(key, None)
    try:
        with open(_memory_file(), "w", encoding="utf-8") as f:
            json.dump(d, f)
    except OSError:
        pass


def show_memory(c, g):
    """Shows the remembered scene for this card's reference view; it can be corrected by hand and is used for every new angle."""
    refs, _new = roles(c, g)
    if not refs:
        return None
    key = memory_key([r.path for r in refs])
    d = QDialog(c.window())
    d.setWindowTitle("Scene memory")
    d.resize(620, 520)
    v = QVBoxLayout(d)
    v.addWidget(QLabel("What the program remembers about the finished view: every new angle is built from this list. Correct anything that is wrong, then Save."))
    v.itemAt(0).widget().setWordWrap(True)
    box = QPlainTextEdit(load_memory(key) or "Nothing remembered yet. It is written the first time you press Match angle.")
    v.addWidget(box, 1)
    r = QHBoxLayout()
    sv, fg, cl = QPushButton("Save"), QPushButton("Forget it (rewrite next time)"), QPushButton("Close")
    sv.clicked.connect(lambda: (save_memory(key, box.toPlainText().strip()), d.accept()))
    fg.clicked.connect(lambda: (save_memory(key, ""), d.accept()))
    cl.clicked.connect(d.reject)
    r.addStretch(1)
    for b in (fg, cl, sv):
        r.addWidget(b)
    v.addLayout(r)
    d.show()
    c._memory_dlg = d
    return d


def roles(c, g):
    """(references, new_angle) among the pictures connected to this card. A picture made by a generator counts as the reference, a captured or loaded one as the new angle; "Swap" reverses them."""
    ins = [n for n in c.inputs_of(g) if n.out_type == "image" and getattr(n, "path", "") and os.path.exists(n.path)]
    if len(ins) < 2:
        return ins, None
    ins.sort(key=lambda n: 0 if isinstance(n, GenNode) else 1)          # stable: generated first, otherwise the order they were connected
    refs, new = ins[:-1], ins[-1]
    if getattr(g, "swapped", False):
        refs, new = [new] + refs[1:], refs[0]
    return refs, new


class AngleNode(GenNode):
    kind = "angle"
    in_types = ("image",)
    single_input = False
    swapped = False

    def build_panel(self):
        self.prompt.setPlaceholderText("Optional: anything to add (for example: keep the lawn lighter).")
        self.swap_btn = QPushButton("Swap")
        self.swap_btn.setToolTip("Swap which picture is the finished reference and which is the new angle.")
        self.swap_btn.clicked.connect(self._swap)
        self.row.insertWidget(0, self.swap_btn)

    def empty_text(self):
        return "Connect the finished view and the new angle,\nthen press Match angle"

    def run_label(self):
        return "Match angle"

    def _swap(self):
        self.swapped = not self.swapped
        self.update_roles()
        self.canvas.touch()

    def update_roles(self):
        if self.busy:
            return
        refs, new = roles(self.canvas, self)
        cur = self.status.text()
        if cur and not (cur.startswith(("Reference:", "Connect")) or cur == "Ready."):
            return
        if new is None:
            self.status.setText("Connect the finished view and the new angle.")
        else:
            self.status.setText("Reference: %s  ·  New angle: %s" % (", ".join(r.title for r in refs), new.title))

    def extra_json(self):
        return dict(prompt=self.prompt.toPlainText(), model=self.model.currentText(), swapped=self.swapped)

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        self.swapped = bool(d.get("swapped", False))
        self.fill_models(self.canvas.win.model_names(), d.get("model", ""))

    def fill_models(self, names, keep=""):
        usable = [n for n in names if n in cloud_client.MODELS and "text only" not in n]          # several pictures go in: cloud models that take them
        pick = keep if keep in usable else next((n for p in PREFERRED for n in usable if n.startswith(p)), "")
        GenNode.fill_models(self, usable or names, pick)


def fallback_prompt(extra=""):
    return PREAMBLE + (" " + extra if extra else "")


def run_angle(c, g):
    w = c.win.workflow_by_name(g.model.currentText())
    if not w or not w.get("router"):
        g.status.setText("Pick a cloud model that takes several pictures (Nano Banana Pro is the default).")
        return False
    refs, new = roles(c, g)
    if new is None:
        g.status.setText("Connect two pictures: the finished view and the new angle.")
        return False
    key = c.win.cloud_key()
    if not key:
        g.status.setText("Add your Comfy API key under Cloud account first.")
        return False
    extra = g.prompt.toPlainText().strip()
    ordered = [new] + refs
    pngs = [c._png_of(n.path)[0] for n in ordered[:6]]
    user = "Picture 1 is the new camera angle. " + ("Picture 2 is" if len(refs) == 1 else "Pictures 2 to %d are" % (len(refs) + 1)) + " the finished reference render." + (" Note: " + extra if extra else "")
    mkey = memory_key([r.path for r in refs])
    memory = load_memory(mkey)
    ref_pngs = pngs[1:]
    g.set_busy(True, "Comparing the two views..." if memory else "Remembering the finished view...")
    g.used = None

    def work(prog):
        mem = memory
        if not mem:
            prog("Remembering where everything stands in the finished view...")
            mem = (cloud_llm._ask_comfy(key, ANALYSE_MODEL, MEMORY_SYSTEM, "Write the scene memory of the finished view.", 6000, 0.2, ref_pngs, "") or "").strip()
        prog("Working out where everything now falls...")
        u = user + ("\nSCENE MEMORY of the finished view (fixed and authoritative, the same for every angle):\n" + mem if mem else "")
        return mem, cloud_llm._ask_comfy(key, ANALYSE_MODEL, SYSTEM, u, 6000, 0.3, pngs, "")
    th = _Work(work, c)
    th.progress.connect(g.status.setText)

    def fin(res, err, g=g):
        c._threads = [t for t in c._threads if t.isRunning()]
        c.add_used(g, getattr(th, "credits", None))
        if c._stopped:
            c._finish(g, False, "Stopped.")
            return
        mem, text = (res if res and not err else ("", ""))
        text = (text or "").strip()
        if mem and mem != memory:
            save_memory(mkey, mem)
        prompt = PREAMBLE + ("\n" + text if text else "") + ("\n" + extra if extra else "")
        g.last_prompt = prompt
        g.prompt.setToolTip("Prompt used for the last picture:\n\n" + prompt)
        if not text:
            g.status.setToolTip("The comparison step failed (%s); the picture was made from the reference directly." % (err or "empty reply")[:100])
        c._start_batch(g, w, ordered, prompt, [""])
    th.done.connect(fin)
    th.finished.connect(th.deleteLater)
    c._threads.append(th)
    th.start()
    return True


def menu_hook(c, m, it):
    if isinstance(it, AngleNode):
        m.addSeparator()
        m.addAction("Show / edit the scene memory", lambda: show_memory(c, it))


def _cost(c, g):
    from node_media import _img_cost
    refs, new = roles(c, g)
    return _img_cost(c, g, runs=1) if new is not None else None


def install():
    NodeCanvas.TOOLS["angle"] = (AngleNode, "Match Angle")
    RUNNERS["angle"] = run_angle
    COSTERS["angle"] = _cost
    EXTRA_ENTRIES.append(("angle", "Match angle", "Puts the plants, trees and surroundings of a finished view onto a new camera angle", ("image",)))
    _rc = NodeCanvas.refresh_costs

    def refresh_costs(self):
        _rc(self)
        for n in self.nodes:
            if isinstance(n, AngleNode):
                n.update_roles()
    NodeCanvas.refresh_costs = refresh_costs
    import node_canvas
    node_canvas.MENU_HOOKS.append(menu_hook)


install()
