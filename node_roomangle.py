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
             "%(proj)s"
             "PICTURE %(ref)s is the FINISHED REFERENCE render of the same room (the approved look). Copy from it everything that stands in or fills the room: all materials, finishes and colours, the furniture design, "
             "fabrics, cushions, bed linen and its folds, curtains and how they hang, rugs, lamps, decor and objects, the view outside the windows, and the lighting direction, colour and time of day. "
             "A piece of furniture appears in the new view ONLY if it physically stands inside what picture 1 shows; then it keeps its design, size and details. "
             "Anything that stands behind the camera or outside the frame is left out entirely, even if it is a main feature of the reference (a fireplace, desk, chairs or bed that the new camera cannot see must not be drawn). "
             "If something is only partly in frame, show only that part. Soft details (folds of linen, cushion arrangement, curtain drape) keep their exact look, "
             "only turned to the new viewing direction. Do not add extra furniture that is not in the reference or in the inventory. Do not copy the composition of the reference, only what stands in the room.\n"
             "If picture 1 carries red labels or notes (for example 'lamp', 'bed', 'end table'), each names the object that stands exactly there: draw that object from the reference, in its design, at that spot, and do not draw the labels. "
             "Where the new view shows a part of the room the reference never showed (the far side, behind furniture, another wall, the corridor beyond a door), complete it with what would sensibly be there: "
             "the same materials, colours, style and light as the rest of the room, plain and consistent, nothing dramatic or new in character.\n"
             "The whole set of views of this room must read as ONE room photographed by one photographer on one day: the same light direction, colour temperature, exposure and finish in every view, "
             "and every object keeps the identical design in every view, whether the shot is wide, a close-up of one object, or turned round to the opposite side.\n"
             "No people, no text, no watermark. Photorealistic architectural photography.")

PLAN_SYSTEM = ("You plan ONE new camera view of a room that already has a finished reference render. You get: the NEW SHOT (a plain 3D view from the new camera position, possibly with red labels), optionally its depth map, "
               "the finished reference render(s), and the written inventory of the reference room. First work out where the new camera stands and which way it looks, relative to the room frame of the reference "
               "(for example 'standing at the foot of the bed, looking at the wardrobe wall, the window wall on the right'). Then write four short lists. "
               "IN FRAME: every furniture piece and fitting that really stands inside this view, and where. Only things the 3D shot's geometry or labels support, or that the inventory places in that part of the room. "
               "LEFT OUT: furniture and decor from the reference that stands behind the camera or outside this frame, and so must NOT appear (be specific: for example 'fireplace, desk and armchairs are behind the camera'). "
               "UNSEEN SURFACES: the parts of the walls, floor, ceiling and view outside that this view shows but the reference does not, and how to finish them from the room's own materials and style (plain, no new furniture). "
               "CLOSE-UP / OPPOSITE SIDE: for a close-up, name the object and the exact material, weave, grain, stitching, folds and finish it must show at this size, taken from the reference; for a view of the opposite side, say which walls and pieces come from the inventory or the earlier views and which are completed in the room's own style. "
               "VIEW OUTSIDE: what shows through the windows in this direction. Be brief, concrete and factual.")

DEPTH_PART = ("PICTURE 2 is the DEPTH MAP of picture 1, made from the same 3D model and camera: white is NEAR, black is FAR. It is not a reference and its grey look must never appear. "
              "Use it to get the depth order, scale and overlap exactly right: a nearer surface or object hides what is behind it, objects get smaller with distance, "
              "and every piece of furniture sits on the floor at the distance the depth map gives.\n")


PROJ_PART = ("PICTURE %(n)d is the FINISHED REFERENCE PROJECTED onto the 3D room, seen from the new camera: it shows exactly WHERE everything the reference photo saw lands in the new view (the bed and its linen, painting, mirror, vanity, plant, curtains, lamps), "
             "with their true colours and patterns. Where the 3D model only has rough boxes the projection is stretched or smeared, and flat grey means the reference never saw that spot. "
             "Use it as the strong guide for position, size and appearance: every object in it must appear in the new photograph at that place, redrawn as a real, correctly shaped object, never stretched, and the grey gaps completed in the room's own style. "
             "Its smeared look must never appear in the result.\n")


def proj_pic(c, g):
    d = [n for n in c.inputs_of(g) if n.out_type == "image" and getattr(n, "room_proj", False) and getattr(n, "path", "") and os.path.exists(n.path)]
    return d[-1] if d else None


def rule_text(dep, proj, nref):
    pn = 2 + (1 if dep else 0)
    first = pn + (1 if proj else 0)
    ref_no = first if nref <= 1 else "%d to %d" % (first, first + nref - 1)
    return ROOM_RULE % {"depth": DEPTH_PART if dep else "", "proj": (PROJ_PART % {"n": pn}) if proj else "", "ref": ref_no}


def depth_pic(c, g):
    d = A.depth_nodes(c, g)
    return d[-1] if d else None


def room_roles(c, g):
    """(reference pictures, new shot). The card's own reference wins; a Room viewer shot is always the new shot; otherwise the older rule (generated picture first = reference)."""
    ins = [n for n in c.inputs_of(g) if n.out_type == "image" and getattr(n, "path", "") and os.path.exists(n.path) and not getattr(n, "site", False) and not getattr(n, "depth", False) and not getattr(n, "room_proj", False)]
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


import node_dof  # noqa: E402


class RoomAngleNode(GenNode):
    kind = "roomangle"

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.run_btn.setText(self.run_label())
        self.run_btn.setToolTip("New angle: the preset. Writes the full room prompt into the box (you can read and edit it) and makes the shot from the new shot, its depth map and the finished reference.")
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
        import node_dof
        node_dof.attach(self)
        self.edit_cb = QCheckBox("Edit")
        self.edit_cb.setToolTip("Edit this image further: with this ticked, double-click the result to open the markup editor (select objects with SAM 3, pins, boxes, circles, drawing). Say what to change on each, and a Mark & Edit card is made next to this one, ready to apply.")
        self.row.insertWidget(3, self.edit_cb)
        self.chain_btn = QPushButton("Use result as reference")
        self.chain_btn.setToolTip("For a first and last frame: after this card has made a picture, press this, then move the camera in the Room viewer and run again. The next picture copies the details (folds, cushions, curtains) from this result, so both frames match exactly and the video model has nothing to drift or smear.")
        self.chain_btn.clicked.connect(self._chain)
        self.row.insertWidget(4, self.chain_btn)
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

    def auto_prompt(self):
        refs, new = room_roles(self.canvas, self)
        return rule_text(depth_pic(self.canvas, self), proj_pic(self.canvas, self), len(refs[:5]))

    def new_angle(self):
        """Preset: the full room prompt goes into the box (readable, editable) and the shot is made."""
        t = self.auto_prompt()
        self._auto = t
        self.prompt.setPlainText(t)
        self.canvas.run_node(self)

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
        return dict(prompt=self.prompt.toPlainText(), auto=getattr(self, "_auto", ""), model=self.model.currentText(), swapped=self.swapped, ref_path=self.ref_path, read_first=self.read_btn.isChecked(), iopts=self.image_opts())

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        if d.get("auto"):
            self._auto = d["auto"]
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
    proj = proj_pic(c, g)
    box = g.prompt.toPlainText().strip() if g.kind == "roomangle" else ""
    if g.kind == "roomangle" and not box:                              # the preset text is written into the box, so it can be read and edited
        box = g.auto_prompt()
        g._auto = box
        g.prompt.setPlainText(box)
    custom = ""
    extra = box
    if box.startswith(ROOM_RULE[:50]):                                  # the preset text is in the box
        if box == getattr(g, "_auto", None):
            extra = ""                                                  # untouched: rebuilt fresh for the pictures that are connected now
        else:
            custom, extra = box, ""                                     # the person edited it: their wording is used as it stands
    rb = getattr(g, "read_btn", None)
    read_first = rb.isChecked() if rb is not None else True
    ref_png = c._png_of(refs[0].path)[0]
    mkey = "room:" + A.memory_key([r.path for r in refs])
    memory = A.load_memory(mkey)
    # the room's library of earlier approved views: they carry the details that were invented for the other sides, so the whole room stays one place
    vkey = mkey + ":views"
    views = [p for p in (A.load_memory(vkey) or "").splitlines() if p and os.path.exists(p)]
    prev = getattr(g, "_lib_key", None) == mkey and getattr(g, "path", "")
    if prev and os.path.exists(prev) and prev not in views:
        views.append(prev)
        A.save_memory(vkey, "\n".join(views[-8:]))
    g._lib_key = mkey
    newp = getattr(new, "path", "")
    views = [p for p in views if p != newp and p not in [r.path for r in refs]][-2:]
    from node_media import _Pic
    refs = list(refs) + [_Pic(p) for p in views]
    nview = len(views)
    shot_png = c._png_of(new.path)[0]
    dep_png = c._png_of(dep.path)[0] if dep else None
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
        plan = ""
        if read_first:
            pk = "roomplan:" + A.memory_key([new.path, mkey]) + str(len(shot_png))
            plan = A.load_memory(pk)
            if not plan:
                prog("Planning what the new view shows and what stays out of it...")
                try:
                    pics = [A.small(shot_png, 1200)] + ([A.small(dep_png, 800)] if dep_png else []) + [A.small(c._png_of(r.path)[0], 1200) for r in refs[:3]]
                    plan = A.ask(key, PLAN_SYSTEM, "Pictures in order: the new shot" + (", its depth map" if dep_png else "") + ", then the reference render(s).\nROOM INVENTORY:\n" + (mem or "(none)"), 2000, pics, low=False).strip()
                except RuntimeError:
                    plan = ""
                if plan:
                    A.save_memory(pk, plan)
        return (mem, plan)

    th = _Work(work, c)
    th.progress.connect(g.status.setText)

    def fin(res, err, g=g):
        c._threads = [t for t in c._threads if t.isRunning()]
        c.add_used(g, getattr(th, "credits", None))
        if c._stopped:
            c._finish(g, False, "Stopped.")
            return
        mem, plan = res if (res and not err) else ("", "")
        order = [new] + ([dep] if dep else []) + ([proj] if proj else []) + list(refs[:5])
        prompt = custom or rule_text(dep, proj, len(order) - 1 - (1 if dep else 0) - (1 if proj else 0))
        if mem:
            prompt += "\nINVENTORY OF THE REFERENCE ROOM (fixed and authoritative; reproduce each item, in the new view, with these exact details):\n" + mem
        dofs = node_dof.sentence(getattr(g, "dof", None))
        if dofs:
            prompt += "\n" + dofs
        if plan:
            prompt += "\nSHOT PLAN FOR THIS VIEW (authoritative; follow it exactly):\n" + plan
        if nview:
            prompt += "\nThe last %d reference picture(s) are earlier approved views of OTHER parts of this same room. Where the new view overlaps them, copy their finishes and details so the whole room stays one consistent place." % nview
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
    proj = proj_pic(c, g)
    pics = [new] + ([dep] if dep else []) + ([proj] if proj else []) + list(refs[:5])
    body = cloud_client.image_body(w["router"], "x", [standin_png(c, q) for q in pics[:10]], 1, cloud_client.size_for(wd, ht), g.image_opts())
    return w["router"], body, 1


def install():
    NodeCanvas.TOOLS["roomangle"] = (RoomAngleNode, "Match Angle (Room)")
    RUNNERS["roomangle"] = run_roomangle
    COSTERS["roomangle"] = _cost
    EXTRA_ENTRIES.append(("roomangle", "Match angle (room)", "Interior version: the new shot, its depth map and your finished reference render give the same furniture, folds and materials from a new camera angle", ("image",)))
    _rg = NodeCanvas._run_gen

    def _run_gen(self, g):
        """An Image Generator with a Room viewer shot connected and nothing typed: Generate does the room method (reference, shot plan, depth, earlier views), not a bare two-picture call."""
        try:
            if g.kind == "gen" and not g.prompt.toPlainText().strip() and any(getattr(n, "room_shot", False) for n in self.inputs_of(g)):
                return run_roomangle(self, g)
        except Exception:
            pass
        return _rg(self, g)
    NodeCanvas._run_gen = _run_gen
    _rc = NodeCanvas.refresh_costs

    def refresh_costs(self):
        _rc(self)
        for n in self.nodes:
            if isinstance(n, RoomAngleNode):
                n.update_roles()
    NodeCanvas.refresh_costs = refresh_costs


node_dof.patch(RoomAngleNode)
install()
