"""Match Angle (Room): the interior version of Match Angle. Made for rooms: no plants, planting boxes, SAM 3 or site guide.
Three pictures go to the image model in a fixed order, and the card says which is which:
  picture 1 = the NEW SHOT (the plain model view from the new camera: the layout is locked to it)
  picture 2 = its DEPTH MAP (from the Room viewer; white is near, black is far)
  picture 3 = the finished REFERENCE render (furniture, materials, fabrics, folds, light and the view outside)
The reference can be chosen inside the card ("Reference...") or connected as a picture. An optional first step reads the reference and writes down every
piece of furniture and its details (linen folds, cushions, curtain drape) so they stay the same in the new view."""
import os

from PySide6.QtWidgets import QCheckBox, QFileDialog, QHBoxLayout, QPushButton

import cloud_client
import node_angle as A
from node_canvas import COSTERS, EXTRA_ENTRIES, RUNNERS, GenNode, NodeCanvas, _Work

ROOM_MEMORY_SYSTEM = ("You study ONE finished interior render and write an exact inventory of the room, so the same room can be painted from another camera position with every detail unchanged. "
                      "First name the room's own frame from what is visible (for example 'window wall', 'bed wall', 'door wall', 'left of the bed'). Then list EVERY piece of furniture, fitting and decor, one per line: "
                      "what it is, its position in the room anchored to that frame (which wall, which corner, beside what, how far in metres), its size, shape, colour, material and fabric, and its fine detail: "
                      "how the linen is folded and layered, cushions (count, size, colour, arrangement), throws, curtain type and how it hangs, rug pattern, lamp and shade type, objects on tables and shelves, "
                      "pictures on walls. Then describe the floor, walls, ceiling, window and door frames, the view outside, and the light: its direction, colour and time of day. "
                      "Be exhaustive and factual. Do not invent anything that is not visible.")

ROOM_RULE = ("Make ONE photorealistic interior photograph.\n"
             "PICTURE 1 is the NEW SHOT: a plain 3D view of the room from the new camera position. It is a LOCKED LAYOUT: keep its camera position, lens, framing, perspective, walls, windows, ceiling, floor, stairs and every opening exactly. "
             "Nothing may be moved, added to the architecture or reshaped.\n"
             "%(depth)s"
             "PICTURE %(ref)s is the FINISHED REFERENCE render of the same room (the approved look). Copy from it everything that stands in or fills the room: all materials, finishes and colours, the furniture design, "
             "fabrics, cushions, bed linen and its folds, curtains and how they hang, rugs, lamps, decor and objects, the view outside the windows, and the lighting direction, colour and time of day. "
             "Every piece of furniture in the reference must appear in the new view where it physically stands in the room, from this new direction, with the same design, size and details. "
             "Pieces that fall outside this frame are left out; if something is only partly in frame, show the part that is. Soft details (folds of linen, cushion arrangement, curtain drape) keep their exact look, "
             "only turned to the new viewing direction. Do not add extra furniture that is not in the reference or in the inventory. Do not copy the composition of the reference, only what stands in the room.\n"
             "Where the new view shows a part of the room the reference never showed (the far side, behind furniture, another wall, the corridor beyond a door), complete it with what would sensibly be there: "
             "the same materials, colours, style and light as the rest of the room, plain and consistent, nothing dramatic or new in character.\n"
             "No people, no text, no watermark. Photorealistic architectural photography.")

DEPTH_PART = ("PICTURE 2 is the DEPTH MAP of picture 1, made from the same 3D model and camera: white is NEAR, black is FAR. It is not a reference and its grey look must never appear. "
              "Use it to get the depth order, scale and overlap exactly right: a nearer surface or object hides what is behind it, objects get smaller with distance, "
              "and every piece of furniture sits on the floor at the distance the depth map gives.\n")


def depth_pic(c, g):
    d = A.depth_nodes(c, g)
    return d[-1] if d else None


def room_roles(c, g):
    """(reference pictures, new shot). The card's own reference wins; a Room viewer shot is always the new shot; otherwise the older rule (generated picture first = reference)."""
    ins = [n for n in c.inputs_of(g) if n.out_type == "image" and getattr(n, "path", "") and os.path.exists(n.path) and not getattr(n, "site", False) and not getattr(n, "depth", False)]
    own = getattr(g, "ref_path", "")
    own = own if own and os.path.exists(own) else ""
    shots = [n for n in ins if getattr(n, "room_shot", False)]
    from node_media import _Pic
    if own:
        new = shots[-1] if shots else (ins[-1] if ins else None)
        refs = [_Pic(own)]
    elif shots:
        new = shots[-1]
        refs = [n for n in ins if n is not new and not getattr(n, "room_shot", False)]
    else:
        refs, new = A.roles(c, g)
        if new is None:
            return refs, None
    if getattr(g, "swapped", False) and new is not None and refs:
        refs, new = [new], refs[0]
    return refs, new


class RoomAngleNode(GenNode):
    kind = "roomangle"
    in_types = ("image",)
    single_input = False
    swapped = False
    ref_path = ""

    def build_panel(self):
        self.prompt.setPlaceholderText("Optional: anything to change or keep (for example: turn the lamps on, keep the curtains closed).")
        self.ref_btn = QPushButton("Reference...")
        self.ref_btn.setToolTip("Pick the finished render of the room that is the reference (look, furniture, materials, folds). Or connect it as a picture instead. Press again to clear it.")
        self.ref_btn.clicked.connect(self._pick_ref)
        self.row.insertWidget(0, self.ref_btn)
        self.swap_btn = QPushButton("Swap")
        self.swap_btn.setToolTip("Swap which picture is the reference and which is the new shot.")
        self.swap_btn.clicked.connect(self._swap)
        self.row.insertWidget(1, self.swap_btn)
        self.view_btn = QPushButton("Room viewer...")
        self.view_btn.setToolTip("Open the Room viewer: walk round the 3D model, take the new shot and its depth map; they arrive on this card ready to run.")
        self.view_btn.clicked.connect(lambda: A.open_room_viewer(self.canvas))
        self.row.insertWidget(2, self.view_btn)
        self.chain_btn = QPushButton("Use result as reference")
        self.chain_btn.setToolTip("For a first and last frame: after this card has made a picture, press this, then move the camera in the Room viewer and run again. The next picture copies the details (folds, cushions, curtains) from this result, so both frames match exactly and the video model has nothing to drift or smear.")
        self.chain_btn.clicked.connect(self._chain)
        self.row.insertWidget(3, self.chain_btn)
        self.row2 = QHBoxLayout()
        self.read_btn = QCheckBox("Read the reference first")
        self.read_btn.setChecked(True)
        self.read_btn.setToolTip("On: the assistant first writes down every piece of furniture in the reference with its fine detail (linen folds, cushions, curtains), so it stays the same in the new view. It costs about 1 to 2 credits the first time; the same reference is remembered after that. Off: the pictures go straight to the image model.")
        self.read_btn.toggled.connect(lambda _=False: self.canvas.touch())
        self.row2.addWidget(self.read_btn)
        self.row2.addStretch(1)

    def empty_text(self):
        return "Reference + new shot + depth map,\nthen press New angle"

    def run_label(self):
        return "New angle"

    def _chain(self):
        p = getattr(self, "path", "")
        if not p or not os.path.exists(p):
            self.status.setText("Make a picture first, then press this to use it as the reference for the next shot.")
            return
        self.ref_path = p
        self.ref_btn.setText("Reference: " + os.path.basename(p)[:18])
        self.swapped = False
        self.status.setText("Reference is now this card's result. Move the camera in the Room viewer, then press New angle.")
        self.canvas.touch()
        self.canvas.refresh_costs()

    def _pick_ref(self):
        if self.ref_path:
            self.ref_path = ""
        else:
            f, _ = QFileDialog.getOpenFileName(self.canvas.window(), "The finished render of the room", "", "Pictures (*.png *.jpg *.jpeg *.webp)")
            if not f:
                return
            self.ref_path = f
        self.ref_btn.setText("Reference: " + os.path.basename(self.ref_path)[:18] if self.ref_path else "Reference...")
        self.update_roles()
        self.canvas.touch()
        self.canvas.refresh_costs()

    def _swap(self):
        self.swapped = not self.swapped
        self.update_roles()
        self.canvas.touch()

    def update_roles(self):
        if self.busy:
            return
        cur = self.status.text()
        if cur and not (cur.startswith(("1 ", "Connect", "New shot")) or cur == "Ready."):
            return
        refs, new = room_roles(self.canvas, self)
        d = depth_pic(self.canvas, self)
        if new is None or not refs:
            self.status.setText("Connect the new shot (and pick or connect the reference).")
        else:
            self.status.setText("1 New shot: %s  ·  2 Depth: %s  ·  3 Reference: %s" % (new.title if hasattr(new, "title") else "picture", d.title if d else "none", os.path.basename(refs[0].path) if len(refs) == 1 else "%d pictures" % len(refs)))

    def extra_json(self):
        return dict(prompt=self.prompt.toPlainText(), model=self.model.currentText(), swapped=self.swapped, ref_path=self.ref_path, read_first=self.read_btn.isChecked(), iopts=self.image_opts())

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        self.swapped = bool(d.get("swapped", False))
        self.ref_path = d.get("ref_path", "") or ""
        if self.ref_path:
            self.ref_btn.setText("Reference: " + os.path.basename(self.ref_path)[:18])
        self.read_btn.setChecked(bool(d.get("read_first", True)))
        self.fill_models(self.canvas.win.model_names(), d.get("model", ""))
        if d.get("iopts"):
            self.sync_image_opts(d["iopts"])

    def fill_models(self, names, keep=""):
        usable = [n for n in names if n in cloud_client.MODELS and "text only" not in n]
        pick = keep if keep in usable else next((n for p in A.PREFERRED for n in usable if n.startswith(p)), "")
        GenNode.fill_models(self, usable or names, pick)


def run_roomangle(c, g):
    w = c.win.workflow_by_name(g.model.currentText())
    if not w or not w.get("router"):
        g.status.setText("Pick a cloud model that takes several pictures (Nano Banana Pro is the default).")
        return False
    refs, new = room_roles(c, g)
    if new is None or not refs:
        g.status.setText("Connect the new shot, and pick or connect the finished reference render.")
        return False
    key = c.win.cloud_key()
    if not key:
        g.status.setText("Add your Comfy or OpenRouter key under Cloud account first.")
        return False
    dep = depth_pic(c, g)
    extra = g.prompt.toPlainText().strip()
    read_first = g.read_btn.isChecked()
    ref_png = c._png_of(refs[0].path)[0]
    mkey = "room:" + A.memory_key([r.path for r in refs])
    memory = A.load_memory(mkey)
    g.set_busy(True, "Reading the reference..." if (read_first and not memory) else "Preparing...")
    g.used = None

    def work(prog):
        mem = memory
        if read_first and not mem:
            prog("Writing down every piece of furniture and its details...")
            try:
                mem = A.ask(key, ROOM_MEMORY_SYSTEM, "Write the room inventory of this finished render.", 5000, [A.small(c._png_of(r.path)[0], 1600) for r in refs[:3]], low=False).strip()
            except RuntimeError:
                mem = ""
            if mem:
                A.save_memory(mkey, mem)
        return mem

    th = _Work(work, c)
    th.progress.connect(g.status.setText)

    def fin(res, err, g=g):
        c._threads = [t for t in c._threads if t.isRunning()]
        c.add_used(g, getattr(th, "credits", None))
        if c._stopped:
            c._finish(g, False, "Stopped.")
            return
        mem = res if (res and not err) else ""
        order = [new] + ([dep] if dep else []) + list(refs[:5])
        ref_no = (3 if dep else 2) if len(refs) == 1 else ("%d to %d" % ((3 if dep else 2), len(order)))
        prompt = ROOM_RULE % {"depth": DEPTH_PART if dep else "", "ref": ref_no}
        if mem:
            prompt += "\nINVENTORY OF THE REFERENCE ROOM (fixed and authoritative; reproduce each item, in the new view, with these exact details):\n" + mem
        if extra:
            prompt += "\n" + A.USER_RULE + extra
        g.last_prompt = prompt
        g.prompt.setToolTip("Prompt used for the last picture:\n\n" + prompt)
        c._start_batch(g, w, order, prompt, [""])
    th.done.connect(fin)
    th.finished.connect(th.deleteLater)
    c._threads.append(th)
    th.start()
    return True


def _cost(c, g):
    from node_media import standin_png
    refs, new = room_roles(c, g)
    w = c.win.workflow_by_name(g.model.currentText())
    if new is None or not refs or not w or not w.get("router"):
        return None
    dep = depth_pic(c, g)
    _p, wd, ht = c._png_of(new.path)
    pics = [new] + ([dep] if dep else []) + list(refs[:5])
    body = cloud_client.image_body(w["router"], "x", [standin_png(c, q) for q in pics[:10]], 1, cloud_client.size_for(wd, ht), g.image_opts())
    return w["router"], body, 1


def install():
    NodeCanvas.TOOLS["roomangle"] = (RoomAngleNode, "Match Angle (Room)")
    RUNNERS["roomangle"] = run_roomangle
    COSTERS["roomangle"] = _cost
    EXTRA_ENTRIES.append(("roomangle", "Match angle (room)", "Interior version: the new shot, its depth map and your finished reference render give the same furniture, folds and materials from a new camera angle", ("image",)))
    _rc = NodeCanvas.refresh_costs

    def refresh_costs(self):
        _rc(self)
        for n in self.nodes:
            if isinstance(n, RoomAngleNode):
                n.update_roles()
    NodeCanvas.refresh_costs = refresh_costs


install()
