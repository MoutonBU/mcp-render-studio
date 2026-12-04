"""Match Angle card: connect a finished view (reference) and a new ArchiCAD capture from another camera position, press one button.
The plants, trees, lawn, paving, materials and light of the reference are carried onto the new angle, in the same places around the house.
Step 1 (automatic): a vision model compares both pictures and works out where every planted element sits relative to the house and where it now falls.
Step 2: the image model makes the new angle from the new capture (geometry) with the reference beside it (look and surroundings)."""
import os

from PySide6.QtWidgets import QPushButton

import cloud_client
import cloud_llm
from node_canvas import COSTERS, EXTRA_ENTRIES, RUNNERS, GenNode, NodeCanvas, _Work

ANALYSE_MODEL = "vertexai/gemini-3.5-flash"
PREFERRED = ("Nano Banana Pro", "Gemini 3.1 Flash Image", "Seedream 5.5", "Seedream 5.0 Pro", "FLUX.2 Max")

PREAMBLE = ("Picture 1 is the NEW CAMERA ANGLE: a plain, untextured model view of a scene (it may be a building, an interior, a landscape, a set or any designed environment). "
            "TREAT PICTURE 1 AS A LOCKED LAYOUT: trace it. Every structure, surface, edge, opening, object and volume in it must keep exactly the same outline, size and position in the frame, "
            "with nothing added, removed or reshaped, and the camera position and framing identical. Only replace the flat model surfaces with the real materials of the finished reference. "
            "The other picture(s) are the FINISHED REFERENCE render of the same scene from a different camera position. Make picture 1 look like a finished image of that same place: "
            "same materials, colours, sky or backdrop, time of day, lighting, atmosphere and style, and the same surroundings. Everything that surrounds or dresses the main subject in the reference "
            "(plants, trees, ground, paving, water, rocks, props, furniture, vehicles, characters, effects and set dressing) must stand in the SAME PLACE relative to the fixed structures, now seen "
            "from the new angle: the same kind, the same size relative to the main subject and the same distance from it. Do not move, add, remove or swap them. "
            "KEEP THE SAME RICHNESS AND DENSITY: the new image must be as fully planted and dressed as the reference. Do not simplify, thin out or tidy the landscaping or set dressing. Every tree, shrub cluster, hedge, flower bed, grass and ground cover that would be visible from the new angle must be present, with the same count, size, fullness and spacing as in the reference; keep the tall trees at the edges and the dense planting along the paving, walls and boundaries. "
            "Parts of the surroundings that the reference never showed continue in the same style, equally dense. Do not copy the reference's camera angle or composition. Keep the reference's rendering style "
            "(photorealistic if it is photorealistic).")

SYSTEM = ("You compare two or more pictures of the same scene (a building, interior, landscape, set or any designed environment). Picture 1 is a plain model view from a NEW camera position. The remaining picture(s) are a finished, rendered reference "
          "from another position. Work out how the camera moved (which side of the scene picture 1 shows compared to the reference, and whether it is left or right of the reference view). "
          "Then write the part of an image-generation prompt that places the reference's surroundings correctly in picture 1. Do this: (1) list every element that dresses the scene in the reference "
          "(plants, trees, ground cover, paving, water, rocks, walls, fences, vehicles, furniture, props, characters, effects, sky or backdrop), giving its kind or material, its size relative to the main subject and its position relative to FIXED parts of the "
          "scene (for example 'two tall palms at the corner nearest the entrance, a low hedge along the left side of the driveway'); (2) for each, say where it now appears in picture 1 "
          "(left, centre, right, foreground, background, beside which structure or opening) or that it is hidden or out of frame; (3) say what the unseen parts of picture 1's surroundings should contain, "
          "continuing the reference's style. Be exhaustive: name every individual tree and every shrub, hedge or planting group with its count, size, fullness and density, and never summarise several groups as 'some planting' or 'various plants'. Write plain sentences, 220 to 380 words, no headings, no lists, no markdown. Output only that text.")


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
    g.set_busy(True, "Comparing the two views...")
    g.used = None

    def call(k, prog):
        prog("Working out where everything goes...")
        return cloud_llm._ask_comfy(k, ANALYSE_MODEL, SYSTEM, user, 6000, 0.3, pngs, "")
    th = _Work(lambda prog: call(key, prog), c)
    th.progress.connect(g.status.setText)

    def fin(res, err, g=g):
        c._threads = [t for t in c._threads if t.isRunning()]
        c.add_used(g, getattr(th, "credits", None))
        if c._stopped:
            c._finish(g, False, "Stopped.")
            return
        text = (res or "").strip() if not err else ""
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


install()
