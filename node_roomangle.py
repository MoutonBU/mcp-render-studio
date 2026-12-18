"""Match Angle (Room): the interior version of Match Angle. Made for rooms: no plants, planting boxes, SAM 3 or site guide.
Three pictures go to the image model in a fixed order, and the card says which is which:
  picture 1 = the NEW SHOT (the plain model view from the new camera: the layout is locked to it)
  picture 2 = its DEPTH MAP (from the Room viewer; white is near, black is far)
  picture 3 = the finished REFERENCE render (furniture, materials, fabrics, folds, light and the view outside)
The reference can be chosen inside the card ("Reference...") or connected as a picture. An optional first step reads the reference and writes down every
piece of furniture and its details (linen folds, cushions, curtain drape) so they stay the same in the new view."""
import math
import os
import time

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QCursor, QImage
from PySide6.QtWidgets import QToolTip, QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QPushButton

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
             "CROPPING IS INTENDED: whatever runs off the edge of picture 1 (the bed, the end table, a wall, the floor) must run off the edge of the result in exactly the same way, cut by the frame at the same place. "
             "Never shrink, move, re-frame or zoom out to fit a whole piece of furniture into the picture, and never show more of an object than picture 1 shows. The reference and the object sheet show objects whole only so that you can see their design; the result shows just the part that picture 1 shows, at picture 1's size.\n"
             "%(depth)s"
             "%(proj)s"
             "%(sheet)s"
             "The plain grey and beige blocks in picture 1 are only untextured placeholders for the furniture (a bed is a box, a lamp a cylinder): never copy their colour, material or plain shape, draw the real designed object from the reference instead.\n"
             "EVERY colour in picture 1 is a placeholder, not only grey and beige: dark grey cupboards, brown floors or wall panels, teal or blue-green surfaces. Take the colour, material and finish of every cupboard, wall, floor, worktop, splashback and ceiling from the reference photo (and the projection), never from picture 1. "
             "A pale blue-green transparent-looking surface in picture 1 is GLASS (a glass wall or glass room), never a painted wall: draw clear glass and show what is behind or inside it as in the reference (for example a wine room with racks of bottles). "
             "WHAT PICTURE 1 SHOWS BEHIND A GLASS DOOR OR WINDOW IS REAL ARCHITECTURE: roof beams and a roof or ceiling, steps, a floor slab, columns, walls (for example a COVERED PATIO). Draw it as a real built space, with the same layout, beams, steps and proportions, finished like the reference (floor, ceiling, furniture, plants), seen through the clear glass. Never replace it with a plain garden, sky or blank white glow.\n"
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
               "(for example 'standing at the foot of the bed, looking at the wardrobe wall, the window wall on the right'). Then write five short lists. "
               "IN FRAME: every furniture piece and fitting that really stands inside this view, and where. Only things the 3D shot's geometry or labels support, or that the inventory places in that part of the room. "
               "CUT BY THE FRAME: every piece that picture 1 shows only in part (it runs off an edge), and which part is cut off (for example 'the bed: only its head end and left side are in frame, the foot is out of frame'); these must stay cut in the result, never shrunk to fit. "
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
             "Fixtures and rooms the projection shows (a sink and tap on a counter, a glass wine room with its racks, a stair, a door) must come out in the result at that place and size: never leave one out and never replace such a wall or corner with an invented one. Grey gaps are completed from the other reference pictures and picture 1's own geometry, in the same materials. "
             "Its smeared look must never appear in the result. If the reference is the FIRST FRAME of a video, this is the same moment seen from a camera that moved: every fold of the bed linen, cushion, curtain, plant leaf, lamp and decoration must stay exactly as in the projection, never redrawn differently, never moved, never added or removed.\n")


SHEET_PART = ("PICTURE %(n)d is an OBJECT SHEET: close crops of the exact objects of the finished reference, each captioned with its name. "
              "The plain grey and beige blocks in picture 1 are only untextured placeholders for the furniture, so never copy their colour, material or plain shape. "
              "Wherever picture 1 shows a label or a block with one of these names, draw THAT object from the sheet: the identical design, shape, headboard, mattress, linen and folds, fabric, colour and finish, "
              "scaled and turned to the new viewpoint. The bed in picture 1 is a CAD (ArchiCAD/IFC) stand-in: keep only its position, footprint and orientation, REPLACE it completely with the real bed from the sheet (its true headboard shape and height, frame, legs or base, mattress thickness, bedding, pillows, throw, folds), never the CAD bed's shape. The sheet shows each object whole: in the result draw only the part that picture 1 shows, cut off by the frame exactly as picture 1 cuts it, and never shrink or move an object to fit it in. The sheet's own layout and captions must never appear in the result.\n")

BOX_SYSTEM_LABELLED = ("You find named objects in an interior picture. For each name given, return the tight bounding box of that one object (the biggest or most complete one) as [x0, y0, x1, y1] in thousandths of the picture width and height "
                        "(0 to 1000, origin top left). For a bed, include the headboard, mattress, linen and pillows. If an object is not visible, leave it out. Answer with ONLY a JSON object, name to box, no other text.")

BOX_SYSTEM = ("You find the objects of an interior (or any space: bedroom, living room, kitchen, bathroom, office, basement, garage, workshop, shop, hall, balcony) in a finished render. "
              "List the distinct significant objects a person would notice: furniture (bed, sofa, chairs, tables, desks, wardrobes, shelves), appliances and fixtures (fridge, oven, sink, basin, bath, toilet, stove, workbench), lamps, rugs, curtains, plants, paintings, mirrors, TVs, vehicles, tools, storage, decor. "
              "Skip walls, floor, ceiling, windows and doors. Biggest and most important first, at most 10, one entry per object (the most complete one). "
              "The names you are given MUST be included if they are visible. For each give a tight bounding box [x0, y0, x1, y1] in thousandths of the picture width and height (0 to 1000, origin top left). "
              "A bed's box includes headboard, mattress, linen and pillows. Answer with ONLY a JSON array like [{\"name\": \"bed\", \"box\": [100, 400, 600, 900]}], no other text.")

SKIP = {"wall", "walls", "floor", "ceiling", "window", "windows", "door", "doors", "roof", "sky", "stairs", "stair"}


def label_names(node):
    """The distinct object names written on the new shot's labels ('Bed (lower left)' -> 'bed'), in order, without architecture words."""
    out, seen = [], set()
    for t in (getattr(node, "mark_legend", None) or []):
        nm = str(t).split(" (")[0].strip().lower()
        key = nm.replace(" ", "")
        if not nm or nm in SKIP or key in seen:
            continue
        seen.add(key)
        out.append(nm)
    return out


def object_sheet(c, key, ref_path, names, prog, out=False, inventory=None):
    """Crops of the objects of the finished reference (the labelled ones first, then every other significant piece: any kind of room), laid out on one captioned sheet. Returns (file path or '', the names on it)."""
    import hashlib
    import json
    import time
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    only = bool(names)                                                    # you labelled objects: the sheet holds just those (and the bed), as before. No labels at all: every significant object
    ck = ("objs4:" if only else "objs3:") + ("ext:" if out else "") + A.memory_key([ref_path]) + hashlib.sha1("|".join(names).encode()).hexdigest()[:8]
    if inventory:
        ck = "object_memory:" + ck
        inventory = sorted(inventory,key=lambda o:(not o.get("manual"),o["status"]!="projected",o["status"]=="hidden"))
        raw = json.dumps([{"name":o["name"],"box":[round(v*1000) for v in o["box"]]} for o in inventory])
    else:
        raw = A.load_memory(ck)
    if not raw:
        prog("Finding the furniture, fittings and objects in the reference...")
        def _go(lo):
            if only:
                return A.ask(key, EXT_BOX_SYSTEM_LABELLED if out else BOX_SYSTEM_LABELLED, "Names: " + ", ".join(names), 900, [c._png_of(ref_path)[0]], low=lo).strip()
            else:
                return A.ask(key, EXT_BOX_SYSTEM if out else BOX_SYSTEM, "Names that must be included if visible: (none)", 1800, [A.small(c._png_of(ref_path)[0], 1600)], low=lo).strip()
        try:
            try:
                raw = _go(False)
            except RuntimeError as ex0:
                prog("Object finder, first try failed (%s); trying the lighter way..." % str(ex0)[:120])
                raw = _go(True)
        except RuntimeError as ex:
            raw = ""
            try:
                prog("The object finder said: %s" % str(ex)[:220])      # the reason, so a failing sheet is no longer silent
            except Exception:
                pass
    items = []
    try:
        if only:
            raise ValueError("dict first")
        a, b = raw.index("["), raw.rindex("]") + 1
        data = json.loads(raw[a:b])
        for d in data:
            items.append((str(d.get("name", "")).strip(), d.get("box")))
    except Exception:
        try:
            a, b = raw.index("{"), raw.rindex("}") + 1
            items = [(str(k), v) for k, v in json.loads(raw[a:b]).items()]
        except Exception:
            items = []
    ref = QImage(ref_path)
    if ref.isNull():
        return "", []
    W, H = ref.width(), ref.height()
    crops, seen = [], set()
    active = ref_path
    for index,(nm,bx) in enumerate(items):
        if inventory:
            origin = inventory[index].get("origin",ref_path)
            if origin!=active:
                active = origin
                ref = QImage(active)
                W,H = ref.width(),ref.height()
            if len(crops)>=10:
                break
        try:
            x0, y0, x1, y1 = [float(v) for v in bx[:4]]
        except Exception:
            continue
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        x0, x1, y0, y1 = x0 / 1000.0, x1 / 1000.0, y0 / 1000.0, y1 / 1000.0
        mw, mh = (x1 - x0) * 0.08, (y1 - y0) * 0.08
        r = QRectF(max(0, (x0 - mw) * W), max(0, (y0 - mh) * H), 0, 0)
        r.setRight(min(W, (x1 + mw) * W))
        r.setBottom(min(H, (y1 + mh) * H))
        k = nm.lower().replace(" ", "")
        if not nm or k in seen or r.width() < 40 or r.height() < 40:
            continue
        seen.add(k)
        crops.append((nm, ref.copy(r.toRect())))
    crops = crops[:10]
    if not crops:
        return "", []
    if not inventory:
        A.save_memory(ck, raw)
    cell = 700
    cols = 1 if len(crops) == 1 else (2 if len(crops) <= 4 else 3)
    rows = (len(crops) + cols - 1) // cols
    sheet = QImage(cols * cell, rows * (cell + 60), QImage.Format.Format_RGB32)
    sheet.fill(QColor("#1c1c1c"))
    p = QPainter(sheet)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    f = QFont("DejaVu Sans")
    f.setPixelSize(32)
    f.setBold(True)
    p.setFont(f)
    for i, (nm, im) in enumerate(crops):
        x, y = (i % cols) * cell, (i // cols) * (cell + 60)
        p.setPen(QColor("#ffffff"))
        p.drawText(QRectF(x + 12, y + 8, cell - 24, 46), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, nm.upper())
        sc = im.scaled(cell - 20, cell - 20, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        p.drawImage(x + 10 + (cell - 20 - sc.width()) // 2, y + 56 + (cell - 20 - sc.height()) // 2, sc)
    p.end()
    out = os.path.join(c.win.outputs_dir(), "objects_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    sheet.save(out, "PNG")
    return out, [nm for nm, _ in crops]


VERIFY_SYSTEM = ("You check a generated interior render against the approved reference render of the same space. Picture 1 is the NEW render, picture 2 is the REFERENCE, picture 3 (if present) is a sheet of crops of the reference's objects. "
                 "The new render shows the room from another camera, so only compare things that are visible in BOTH. "
                 "List every object that is in the new render's view and also in the reference but is wrong in the new render: missing, a different design or shape (for example a different bed, headboard, chair or lamp), wrong colour, material or pattern, linen folds or cushions that differ, or the wrong position relative to the room. "
                 "Ignore anything that only exists in one of them because of the camera angle, and ignore tiny differences. "
                 "Picture 4 (if present) is the 3D LAYOUT shot the new render must match exactly: same camera position, field of view, framing, and the same place and size for each wall corner, floor edge, opening and piece of furniture. "
                 "Also judge that: if the new render's camera is further back, wider, closer, higher, turned or cropped differently from picture 4, or objects stand in other places, list it under layout. "
                 "Answer with ONLY JSON: {\"ok\": true} if nothing important is wrong, otherwise {\"ok\": false, \"layout\": [\"how the framing differs from picture 4, concretely (for example: camera too far back, the bed foot should fill the lower right)\"], \"issues\": [\"short, concrete fix for each object, naming it and what it must look like, from the reference\"]} with at most 6 of each.")

FIX_RULE = ("Picture 1 is a generated render of a room. Picture 2 is the approved REFERENCE render of the same room. Picture 3 is a sheet of crops of the reference's real objects.\n"
            "Edit picture 1: keep its camera, framing, perspective, walls, windows, lighting, and everything that is already right EXACTLY as it is. Change ONLY these objects so each one is identical to the real object in the reference / sheet (same design, shape, proportions, colour, material, pattern, folds and details, turned to this camera):\n%s\n"
            "Do not move anything else. The sheet's layout and captions must never appear in the result.")


FIX_LAYOUT_RULE = ("Picture 1 is a 3D LAYOUT shot: the exact camera position, field of view, framing and object placement wanted. Picture 2 is a photograph of the same room whose camera is WRONG: %s\n"
                   "Picture 3 is the approved reference render and picture 4 (if present) is a sheet of the reference's real objects.\n"
                   "Make ONE photorealistic interior photograph by repainting picture 1 like tracing paper: every wall corner, floor line, ceiling edge, opening and the outline, position and size of every object must sit at exactly the same place in the frame as in picture 1, same camera, same lens, same framing. "
                   "Take the appearance from pictures 2-4: the materials, colours, furniture designs, bed linen and folds, lamps, plant, mirror, painting, light and time of day. Never copy picture 2's framing or composition.%s")


TWO_RULE = ("Picture 1 is a render of a room. Picture 2 is a sheet of crops of the real objects of this room, each captioned with its name.\n"
            "Edit picture 1: keep its camera position, distance, angle, framing, field of view, walls, windows, floor, light and every position and size EXACTLY as they are; do not zoom, move, rotate, crop or re-draw anything. "
            "Change ONLY these objects so that each one is identical to the real object on the sheet (the same design, shape, proportions, material, colour, pattern, folds and details), at the same place and size it has in picture 1: %s.\n"
            "The sheet's layout and captions must never appear in the result.")


def second_step(c, g, value):
    """Step 2 of 2: the first picture has the right camera angle; this edit swaps in the real objects and changes nothing else."""
    two = getattr(g, "_two", None)
    g._two = None
    if not two or not (isinstance(value, str) and os.path.exists(value)) or value.endswith("_dof.png") or not (two.get("sheet") and os.path.exists(two["sheet"])):
        return
    from PySide6.QtCore import QTimer
    from node_media import _Pic
    tries = {"n": 0}

    def go():
        if g.busy and tries["n"] < 120:
            tries["n"] += 1
            QTimer.singleShot(700, go)
            return
        if c._stopped:
            return
        names = ", ".join(two.get("names") or []) or "the furniture and fittings that appear on the sheet"
        g.status.setText("Step 2 of 2: swapping in the real objects...")
        g._two_done = True
        if not c._start_batch(g, two["w"], [_Pic(value), _Pic(two["sheet"])], (ext(TWO_RULE) if two.get("out") else TWO_RULE) % names, [""]):
            g._two_done = False
    QTimer.singleShot(1200, go)


def verify_and_fix(c, g, value):
    """After a picture is made: compare it with the reference; if objects are wrong, one correcting pass redraws just those. Runs once per picture, in the background."""
    ctx = getattr(g, "_fix_ctx", None)
    fb = getattr(g, "fix_cb", None)
    state = getattr(g,"scene_lock",{})
    audit = state.get("enabled") and state.get("memory") and state.get("audit")
    correct = fb is not None and fb.isChecked()
    layout_hint = ""
    if ctx and state.get("memory") and state.get("enabled") and state.get("objects"):
        import scene_memory
        layout_hint = scene_memory.guidance(state["objects"])
    if not ctx or getattr(g, "_fixing", False) or not (audit or correct):      # the check costs extra credits, so it only runs when ticked on a Match Angle (Room) card
        g._fixing = False
        return
    if not (isinstance(value, str) and os.path.exists(value)) or value.endswith("_dof.png"):
        return
    from PySide6.QtCore import QTimer
    tries = {"n": 0}

    def go():
        if g.busy and tries["n"] < 120:
            tries["n"] += 1
            QTimer.singleShot(700, go)
            return
        if c._stopped or g.busy or getattr(g,"_fix_ctx",None) is not ctx or getattr(g, "_fixing", False):
            return
        g.set_busy(True, "Checking the picture against the reference...")
        key = ctx["key"]

        def work(prog):
            pics = [A.small(c._png_of(value)[0], 1400), A.small(c._png_of(ctx["ref"])[0], 1400)]
            pics.append(A.small(c._png_of(ctx["sheet"])[0], 1400) if ctx.get("sheet") and os.path.exists(ctx["sheet"]) else A.small(c._png_of(ctx["ref"])[0], 400))
            if ctx.get("shot") and os.path.exists(ctx["shot"]):
                pics.append(A.small(c._png_of(ctx["shot"])[0], 1400))
            return A.ask(key, ext(VERIFY_SYSTEM) if ctx.get("out") else VERIFY_SYSTEM, "Objects to check include: " + (", ".join(ctx.get("names") or []) or ("all main plants, structures and fittings" if ctx.get("out") else "all main furniture and fittings")) + ". Check duplicates, missing objects, shifted positions, altered materials, light, window sizes and perspective. Respect occlusions and treat estimated positions as approximate.\n"+layout_hint, 1200, pics, low=False)
        th = _Work(work, c)

        def done(res, err):
            c._threads = [t for t in c._threads if t.isRunning()]
            import json
            c.add_used(g,getattr(th,"credits",None))
            issues, layout = [], []
            try:
                raw = res or ""
                d = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
                if not isinstance(d.get("ok"),bool):
                    raise ValueError()
                if not d["ok"]:
                    issues = [str(x) for x in (d.get("issues") or []) if str(x).strip()][:6]
                    layout = [str(x) for x in (d.get("layout") or []) if str(x).strip()][:6]
                    if not (issues or layout):
                        raise ValueError()
            except Exception:
                err = err or "Incomplete accuracy report"
            if audit and not c._stopped:
                report = str(err) if err else " · ".join(layout+issues) or "No major issues detected."
                state["audit_report"] = report
                c.touch()
                if not correct:
                    g.set_busy(False,"Scene check · "+report[:180])
                    return
            if err or not (issues or layout) or c._stopped:
                g.set_busy(False, "Checked against the reference: nothing important to fix." if not err else "Check skipped.")
                return
            g.set_busy(False, "")
            from node_media import _Pic
            g._fixing = True
            if layout and ctx.get("shot") and os.path.exists(ctx["shot"]):          # the angle is wrong: repaint the 3D shot again, taking only the look from the picture and the reference
                order = [_Pic(ctx["shot"]), _Pic(value), _Pic(ctx["ref"])] + ([_Pic(ctx["sheet"])] if ctx.get("sheet") and os.path.exists(ctx["sheet"]) else [])
                prompt = (ext(FIX_LAYOUT_RULE) if ctx.get("out") else FIX_LAYOUT_RULE) % ("; ".join(layout), ("\nAlso fix: " + "; ".join(issues)) if issues else "")
            else:
                order = [_Pic(value), _Pic(ctx["ref"])] + ([_Pic(ctx["sheet"])] if ctx.get("sheet") and os.path.exists(ctx["sheet"]) else [])
                prompt = (ext(FIX_RULE) if ctx.get("out") else FIX_RULE) % "\n".join("- " + x for x in issues)
            if layout_hint:
                prompt += "\n"+layout_hint
            if not c._start_batch(g, ctx["w"], order, prompt, [""]):
                g._fixing = False
        th.done.connect(done)
        th.finished.connect(th.deleteLater)
        c._threads.append(th)
        th.start()
    QTimer.singleShot(1200, go)


def proj_pic(c, g):
    d = [n for n in c.inputs_of(g) if n.out_type == "image" and getattr(n, "room_proj", False) and getattr(n, "path", "") and os.path.exists(n.path)]
    return d[-1] if d else None


LOCK_LOOK = ("There is NO reference photograph in this request, on purpose, so that nothing can pull the framing away from picture 1. The look of the room comes only from the object sheet, the room inventory and the notes below: "
             "all materials, finishes, colours, furniture designs, fabrics, bed linen and its folds, curtains, rugs, lamps, decor, the view outside the windows, and the lighting direction, colour and time of day. "
             "Anything that stands outside what picture 1 shows is left out; if something is only partly in frame, show only that part.\n")


STRICT_RULE = ("Edit picture 1 into a photorealistic photograph. Keep the composition of picture 1 EXACTLY: the same camera position, the same distance to every object, the same angle, framing and field of view. "
               "Every wall, window, edge and piece of furniture stays at the same position and the same size in the frame. Do not zoom out, step back, move, rotate, crop or add anything.\n"
               "Only change the surfaces: the plain grey and beige blocks are CAD stand-ins; keep only their position, footprint and size, and replace each with the real object%(sheet)s. "
               "Red labels in picture 1 name the object that stands exactly there; draw that object there and never draw the labels. "
               "Give the walls, floor, ceiling and the view outside the windows the materials, colours and light described below. Anything picture 1 does not show is not drawn. No people, no text. Photorealistic architectural photography.\n")


STRICT_PROJ = ("Picture 2 is the finished reference projected onto the room, seen from this same camera: every object in it (vanity table, mirror, chair, plant, lamps, bed linen) stands exactly where picture 2 shows it and MUST appear in the result at that place, "
               "with its design and colours from picture 2 and picture 3, redrawn sharp and correctly shaped. Flat grey in picture 2 means the reference never saw that spot: complete it in the room's own style. Never remove, move or add an object. Picture 2's smeared look must not appear.\n")


def is_strict(g):
    """Seedream follows a short edit instruction far better than a long brief: for it the request is kept short and sends only the new shot and the object sheet."""
    try:
        return "seedream" in g.model.currentText().lower()
    except Exception:
        return False


# ------------------------------------------------------------------ Exterior mode: the same method for the outside of a building and its site
EXT_MEMORY_SYSTEM = ("You study ONE finished exterior render (a building and its surroundings) and write an exact inventory of the site, so the same place can be painted from another camera position with every detail unchanged. "
                     "First name the site's own frame from what is visible: the sides of the building (for example 'street side', 'garden side', 'pool side', 'left of the entrance') and the compass or sun side if the shadows show it. "
                     "Then list EVERYTHING that stands in the picture, one per line, anchored to that frame (which side, how far from the building in metres, beside what): "
                     "BUILDING: every wall material and finish (brick or stone type, bond, colour, joint; render and its texture; cladding, board width and direction; timber, steel, concrete), roof (sheet profile, tile, slate, colour, pitch, fascia, gutters, downpipes, chimneys, flues), "
                     "windows and doors (frame colour and material, glass tint, how much it reflects, curtains or blinds seen behind), balconies, balustrades, pergolas, steps, lights and fittings. "
                     "PLANTS: every tree, shrub, hedge, grass, groundcover and potted plant: kind (species if you can tell), height and spread, shape, leaf colour and texture, where it stands, how many, and how they are grouped. "
                     "GROUND: lawn, paving (material, colour, pattern, joint width, edging), gravel, decking, soil, kerbs, driveways, paths, steps, drains. "
                     "BOUNDARIES AND STRUCTURES: walls, fences, gates, retaining walls, carports, sheds, pools and water, outdoor furniture, braai or fire, vehicles, bins, signs, lamps. "
                     "BEYOND THE SITE: neighbouring buildings, roads, trees, hills, mountains, sea, horizon height, sky and clouds. "
                     "LIGHT: sun direction and height, colour temperature, how hard the shadows are, the time of day and the weather. "
                     "Be exhaustive and factual. Do not invent anything that is not visible.")

EXT_RULE = ("Make ONE photorealistic exterior architectural photograph.\n"
            "PICTURE 1 is the NEW SHOT: a plain 3D view of the building and site from the new camera position. It is a LOCKED LAYOUT: keep its camera position, lens, framing, perspective, building volumes, roof lines, windows, doors, ground levels, walls and every opening exactly. "
            "Nothing may be moved, added to the architecture or reshaped.\n"
            "CROPPING IS INTENDED: whatever runs off the edge of picture 1 (a wing of the house, a tree, a wall, the paving) must run off the edge of the result in exactly the same way. "
            "Never shrink, move, re-frame or zoom out to fit more of the building into the picture, and never show more of any object than picture 1 shows. The reference and the object sheet show things whole only so that you can see their design; the result shows just the part that picture 1 shows, at picture 1's size.\n"
            "%(depth)s"
            "%(proj)s"
            "%(sheet)s"
            "The plain flat colours and untextured surfaces in picture 1 (flat green ground, grey blocks, white volumes) are only placeholders from the modelling software: never copy their colour or plain look. Draw the real material, plant, surface or object from the reference in its place.\n"
            "PICTURE %(ref)s is the FINISHED REFERENCE render of the same site (the approved look). Copy from it everything that belongs to the place: every wall, roof, window, door and fitting material at its true scale (brick size, board width, tile or sheet profile, joint width, grain and weathering), "
            "every plant with its kind, height, spread, colour and leaf texture, the lawn, paving and gravel with their pattern and edging, boundary walls and fences, outdoor furniture, vehicles, the neighbours, hills, sea and horizon, the sky, and the lighting: sun direction, shadow length and hardness, colour temperature, time of day and weather. "
            "A plant, object or structure appears in the new view ONLY if it physically stands inside what picture 1 shows; then it keeps its design, size and details and its place relative to the building. "
            "Anything that stands behind the camera or outside the frame is left out entirely, even if it is a main feature of the reference (a tree, pool, car or wall the new camera cannot see must not be drawn). "
            "If something is only partly in frame, show only that part. Plants keep their exact kind, height, density and grouping, only turned to the new viewing direction, and the same planting continues across the whole site. "
            "Do not add extra furniture, plants, cars or objects that are not in the reference or in the inventory. Do not copy the composition of the reference, only what stands on the site.\n"
            "GLASS: windows and glass doors are real glass. Show the sky and surroundings reflected in them as the light and the camera angle would give, with the interior seen faintly through them at its true depth (curtains, furniture, room light), never as a flat painted panel. "
            "A balustrade, pool fence or shopfront of glass is see-through, with what lies behind it drawn at its own distance.\n"
            "LIGHT AND SHADOW: every shadow falls in the same direction and at the same length as in the reference, on the ground, walls and plants; the sky, the light colour and the exposure match, and the whole set of views of this site must read as ONE place photographed by one photographer on one day.\n"
            "SCALE AND GROUND: every object stands on the ground at the distance picture 1 gives it, with believable contact shadows. Surface texture gets finer and hazier with distance, as in a real photograph, and the far view (hills, sea, sky) softens with atmospheric haze.\n"
            "If picture 1 carries red labels or notes (for example 'tree', 'car', 'gate'), each names the object that stands exactly there: draw that object from the reference, in its design, at that spot, and do not draw the labels. "
            "Where the new view shows a part of the site the reference never showed (another side of the house, the far garden, the street), complete it with what would sensibly be there: "
            "the same materials, planting style, paving, colours and light as the rest of the site, plain and consistent, nothing dramatic or new in character.\n"
            "No people, no text, no watermark. Photorealistic architectural photography.")

EXT_PLAN_SYSTEM = ("You plan ONE new camera view of a building and its site that already has a finished reference render. You get: the NEW SHOT (a plain 3D view from the new camera position, possibly with red labels), optionally its depth map, "
                   "the finished reference render(s), and the written inventory of the reference site. First work out where the new camera stands and which way it looks, relative to the site frame of the reference "
                   "(for example 'standing in the garden, 20 m from the house, looking at the garden side, the street on the left'). Then write six short lists. "
                   "IN FRAME: every part of the building, plant group, paving area, boundary and object that really stands inside this view, and where. Only things the 3D shot's geometry or labels support, or that the inventory places in that part of the site. "
                   "CUT BY THE FRAME: every item that picture 1 shows only in part (it runs off an edge), and which part is cut off; these must stay cut in the result, never shrunk to fit. "
                   "LEFT OUT: things from the reference that stand behind the camera or outside this frame, and so must NOT appear (be specific: for example 'the pool, the lemon tree and the car are behind the camera'). "
                   "UNSEEN SURFACES: the parts of the building, ground, boundary and surroundings that this view shows but the reference does not, and how to finish them from the site's own materials, planting and style (plain, nothing new in character). "
                   "SKY, LIGHT AND SHADOWS: where the sun is relative to this camera, which way every shadow falls in this view, what the sky and the far view (hills, sea, neighbours) look like in this direction, and what reflects in the glass. "
                   "CLOSE-UP / OTHER SIDE: for a close-up, name the object and the exact material, grain, joint, plant leaf and finish it must show at this size, taken from the reference; for a view of another side, say which parts come from the inventory or the earlier views and which are completed in the site's own style. "
                   "Be brief, concrete and factual.")

EXT_DEPTH_PART = ("PICTURE 2 is the DEPTH MAP of picture 1, made from the same 3D model and camera: white is NEAR, black is FAR, the sky is black. It is not a reference and its grey look must never appear. "
                  "Use it to get the depth order, scale and overlap exactly right: a nearer surface, wall, hedge or tree hides what is behind it and stays solid, objects get smaller and hazier with distance, "
                  "and every plant, car and piece of furniture stands on the ground at the distance the depth map gives. Never show anything through a solid wall or fence, and never invent gaps in a nearer surface.\n")

EXT_PROJ_PART = ("PICTURE %(n)d is the FINISHED REFERENCE PROJECTED onto the 3D site, seen from the new camera: it shows exactly WHERE everything the reference photo saw lands in the new view (the walls, roof, windows, plants, paving, fences, vehicles), "
                 "with their true colours and patterns. Where the 3D model only has rough volumes the projection is stretched or smeared, and flat grey means the reference never saw that spot. "
                 "Use it as the strong guide for position, size and appearance: every object in it must appear in the new photograph at that place, redrawn as a real, correctly shaped object, never stretched, and the grey gaps completed in the site's own style. "
                 "Its smeared look must never appear in the result.\n")

EXT_SHEET_PART = ("PICTURE %(n)d is an OBJECT SHEET: close crops of the exact objects of the finished reference (plants, trees, paving, cladding, outdoor furniture, vehicles, fittings), each captioned with its name. "
                  "The plain flat colours and blocks in picture 1 are only untextured placeholders, so never copy their colour, material or plain shape. "
                  "Wherever picture 1 shows a label or a placeholder with one of these names, draw THAT object from the sheet: the identical design, shape, species, material, colour and finish, scaled and turned to the new viewpoint. "
                  "The sheet shows each object whole: in the result draw only the part that picture 1 shows, cut off by the frame exactly as picture 1 cuts it, and never shrink or move an object to fit it in. The sheet's own layout and captions must never appear in the result.\n")

EXT_BOX_SYSTEM = ("You find the objects of an exterior scene (a building and its site) in a finished render. "
                  "List the distinct significant things a person would notice: trees, shrub groups, hedges, lawn areas, planted beds, paving, decking, gravel, boundary walls and fences, gates, pergolas, carports, outdoor furniture, braai, pool, vehicles, lamps, signs, and the main wall, roof and glazing finishes of the building. "
                  "Biggest and most important first, at most 12, one entry per item (the most complete one). The names you are given MUST be included if they are visible. "
                  "For each give a tight bounding box [x0, y0, x1, y1] in thousandths of the picture width and height (0 to 1000, origin top left). "
                  "Answer with ONLY a JSON array like [{\"name\": \"tree\", \"box\": [100, 100, 500, 800]}], no other text.")

EXT_BOX_SYSTEM_LABELLED = ("You find named objects in an exterior picture. For each name given, return the tight bounding box of that one object (the biggest or most complete one) as [x0, y0, x1, y1] in thousandths of the picture width and height "
                           "(0 to 1000, origin top left). If an object is not visible, leave it out. Answer with ONLY a JSON object, name to box, no other text.")

EXT_STRICT_RULE = ("Edit picture 1 into a photorealistic exterior photograph. Keep the composition of picture 1 EXACTLY: the same camera position, the same distance to every object, the same angle, framing and field of view. "
                   "Every wall, roof line, window, edge, plant position and ground level stays at the same position and the same size in the frame. Do not zoom out, step back, move, rotate, crop or add anything.\n"
                   "Only change the surfaces: the plain flat colours and blocks are stand-ins; keep only their position, footprint and size, and replace each with the real material, plant or object%(sheet)s. "
                   "Red labels in picture 1 name the object that stands exactly there; draw that object there and never draw the labels. "
                   "Windows and glass doors are real glass with the sky reflected and the interior faintly seen through. Shadows fall in the same direction as the reference, the light colour and sky match it. "
                   "Give the walls, roof, ground and surroundings the materials, colours and light described below. Anything picture 1 does not show is not drawn. No people, no text. Photorealistic architectural photography.\n")

EXT_STRICT_PROJ = ("Picture 2 is the finished reference projected onto the site, seen from this same camera: every object in it (plants, walls, paving, vehicles, furniture) stands exactly where picture 2 shows it and MUST appear in the result at that place, "
                   "with its design and colours from picture 2 and picture 3, redrawn sharp and correctly shaped. Flat grey in picture 2 means the reference never saw that spot: complete it in the site's own style. Never remove, move or add an object. Picture 2's smeared look must not appear.\n")

EXT_LOCK_LOOK = ("There is NO reference photograph in this request, on purpose, so that nothing can pull the framing away from picture 1. The look of the site comes only from the object sheet, the site inventory and the notes below: "
                 "all wall, roof and glazing materials, plants and their kinds, paving, boundaries, outdoor furniture, vehicles, the surroundings, the sky, and the sun direction, shadows, colour and time of day. "
                 "Anything that stands outside what picture 1 shows is left out; if something is only partly in frame, show only that part.\n")


def ext(t):
    """Wording of the room checks and fixes turned to an exterior scene."""
    return t.replace("interior", "exterior").replace("a room", "a building and its site").replace("the room's", "the site's").replace("the same room", "the same site").replace("room", "site").replace("furniture", "objects and plants")


def rule_text(dep, proj, nref, sheet=False, lock=False, out=False):
    t = _rule_text(dep, proj, nref, sheet, out)
    if lock:
        a = t.find("is the FINISHED REFERENCE render")
        a = t.rfind("PICTURE ", 0, a)
        b = t.find("Do not add extra furniture")
        if a > 0 and b > a:
            t = t[:a] + (EXT_LOCK_LOOK if out else LOCK_LOOK) + t[b:]
    return t


def _rule_text(dep, proj, nref, sheet=False, out=False):
    pn = 2 + (1 if dep else 0)
    sn = pn + (1 if proj else 0)
    first = sn + (1 if sheet else 0)
    ref_no = first if nref <= 1 else "%d to %d" % (first, first + nref - 1)
    rule, dpart, ppart, spart = (EXT_RULE, EXT_DEPTH_PART, EXT_PROJ_PART, EXT_SHEET_PART) if out else (ROOM_RULE, DEPTH_PART, PROJ_PART, SHEET_PART)
    return rule % {"depth": dpart if dep else "", "proj": (ppart % {"n": pn}) if proj else "",
                   "sheet": (spart % {"n": sn}) if sheet else "", "ref": ref_no}


class _Hover(QObject):
    def __init__(self, w, fn):
        super().__init__(w)
        self.fn = fn
        w.installEventFilter(self)

    def eventFilter(self, o, e):
        if e.type() == QEvent.Type.Enter:
            self.fn()
        return False


def ref_notes(marks):
    """What the user marked on the reference photo (an object picked with SAM 3, a box or a pin, with a sentence): each becomes a line with where it is in the reference."""
    try:
        import node_mark
        lines = []
        def _w(cx, cy):
            return ("left" if cx < 0.34 else "right" if cx > 0.66 else "middle") + (" top" if cy < 0.33 else " bottom" if cy > 0.66 else "")

        for m in marks or []:
            if m.get("auto"):
                continue
            t = (m.get("text") or "").strip()
            bb = node_mark.mark_bbox(m)
            lab = (m.get("label") or "").strip()
            lab = (" (" + lab + ")") if lab and lab != "selected object" else ""
            if m.get("move") and bb:                                   # moved / scaled / turned / flipped object: where from, where to
                g = node_mark.dest_geom(m)
                fx, fy = (bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0
                tx, ty = g[0] / node_mark._ar(m), g[1]
                bits = []
                if abs(tx - fx) > 0.03 or abs(ty - fy) > 0.03:
                    bits.append("move it from the %s of the reference to the %s of the reference (%d%% of the picture width %s, %d%% of its height %s)" % (_w(fx, fy), _w(tx, ty), round(abs(tx - fx) * 100), "to the right" if tx > fx else "to the left", round(abs(ty - fy) * 100), "down" if ty > fy else "up"))
                sc = float(m.get("scale") or 1.0)
                if abs(sc - 1.0) > 0.04:
                    bits.append("make it %d%% of its size (%s)" % (round(sc * 100), "smaller" if sc < 1 else "bigger"))
                if abs(float(m.get("rot") or 0.0)) > 3:
                    bits.append("turn it %d degrees %s on its own spot" % (round(abs(m["rot"])), "clockwise" if m["rot"] > 0 else "anticlockwise"))
                if m.get("flip"):
                    bits.append("mirror it left to right (flip it horizontally)")
                if bits or t:
                    lines.append("- The object at the %s of the reference%s: %s%s. Keep the same object, design and material; where it stood, show what is naturally behind it; in the new view put it in the matching new place, with the right perspective, contact shadow and reflections." % (_w(fx, fy), lab, "; ".join(bits) or "change it", ("; also: " + t) if t else ""))
                continue
            if not t:
                continue
            where = _w((bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0) if bb else ""
            lines.append("- %s%s: %s" % ("At the %s of the reference" % where if where else "In the reference", lab, t))
        if not lines:
            return ""
        return ("\nNOTES ON THE REFERENCE PHOTO (marked by the user; authoritative; the reference itself is clean, with no marks on it). Carry each one into the new view wherever that object or area is visible from this camera, with the same material, design and details:\n" + "\n".join(lines))
    except Exception:
        return ""


def view_notes(marks):
    """What the user marked on the NEW room shot: each text mark becomes a line saying where in the new picture it is and what must be drawn there. These are authoritative over the reference photo."""
    try:
        import node_mark
        lines = []
        for m in marks or []:
            t = (m.get("text") or "").strip()
            if not t:
                continue
            bb = node_mark.mark_bbox(m)
            lab = (m.get("label") or "").strip()
            lab = (" (" + lab + ")") if lab and lab != "selected object" else ""
            if bb:
                cx, cy = (bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0
                where = ("left" if cx < 0.34 else "right" if cx > 0.66 else "middle") + (" top" if cy < 0.33 else " bottom" if cy > 0.66 else "")
                lines.append("- In the NEW picture, at the %s, from %d%% to %d%% across and %d%% to %d%% down%s: %s" % (where, round(bb[0] * 100), round(bb[2] * 100), round(bb[1] * 100), round(bb[3] * 100), lab, t))
            else:
                lines.append("- In the NEW picture%s: %s" % (lab, t))
        if not lines:
            return ""
        return ("\nFURNITURE AND DETAILS THE USER ADDS TO THE NEW VIEW (these OVERRIDE every rule above that says nothing may be added or that only what picture 1 shows may appear; picture 1 is an empty room, so these are NOT in it and you MUST draw each one, fully visible, large and clearly recognisable, standing on the floor or against the wall at exactly the marked place, with its real design, colours and fabrics from the reference photo and the object sheet; a marked box is where the object's whole visible body goes, it must not stay empty floor; never draw the marks themselves):\n" + "\n".join(lines) + "\n")
    except Exception:
        return ""


def glass_text(shot_path):
    """Where the glass panes are in the new shot (from the glass pass the Room viewer draws with every shot). In the shot, glass is only a pale blue-green tint; the model took that tint for fog or a coloured wall and left the glass out."""
    try:
        import re
        import cv2
        import numpy as np
        m = re.search(r"room_shot_(\d+)", os.path.basename(shot_path))
        if not m:
            return ""
        gp = os.path.join(os.path.dirname(shot_path), "room_glass_%s.png" % m.group(1))
        if not os.path.exists(gp):
            return ""
        raw = cv2.imread(gp, cv2.IMREAD_UNCHANGED)                     # the glass pass has an alpha channel: opaque = glass
        if raw is None:
            return ""
        if raw.ndim == 3 and raw.shape[2] == 4:
            g = raw[:, :, :3].mean(axis=2).astype(np.uint8)
            mask = (raw[:, :, 3] > 128).astype(np.uint8)
        else:
            g = raw if raw.ndim == 2 else raw.mean(axis=2).astype(np.uint8)
            mask = (g < 250).astype(np.uint8)
        h, w = g.shape
        n, lab, st, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        panes = []
        for i in range(1, n):
            x, y, bw, bh, a = [int(v) for v in st[i]]
            if a < 0.004 * w * h or bw < 0.03 * w:
                continue
            near = float(g[lab == i].mean())                           # lighter = nearer
            cx, cy = (x + bw / 2.0) / w, (y + bh / 2.0) / h
            where = ("left" if cx < 0.34 else "right" if cx > 0.66 else "middle") + (" top" if cy < 0.33 else " bottom" if cy > 0.66 else "")
            panes.append((near, where, round(100.0 * bw / w), round(100.0 * bh / h), a))
        if not panes:
            return ""
        panes.sort(key=lambda t: -t[0])
        lines = []
        for near, where, pw, ph, a in panes[:5]:
            lines.append("a pane at the %s of the frame (about %d%% of its width, %d%% of its height)%s" % (where.strip(), pw, ph, ", very near the camera" if near > 215 else ""))
        return ("\nGLASS IN THIS VIEW (from the glass pass; authoritative): " + "; ".join(lines) + ". In picture 1 glass is drawn only as a pale blue-green tint: that tint is a MARKER, not a colour, fog or haze, and not a wall. "
                "Draw each of these as REAL clear glass (a partition, a wine-room wall, a window or a door): nearly colourless, with a faint reflection, a thin frame or edge as in the reference, and everything the reference shows behind it (racks, bottles, shelves, furniture) seen through it, sharp and in place. "
                "Never leave a glass pane out, never turn it into an opaque wall, and never draw it as blue mist. Behind each glass door or window, draw the space that picture 1 shows there (beams, steps, floor, walls): if it is a roofed outdoor area, draw that covered patio, not just a garden.")
    except Exception:
        return ""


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
        refs = [_Pic(own)] + [n for n in ins if n is not new and not getattr(n, "room_shot", False) and os.path.abspath(n.path) != os.path.abspath(own)]     # more photos of the room (the lounge, another corner) are references too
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
    ref_marks = ()
    view_marks = ()
    ref_path = ""
    outdoor = False

    def _mode_changed(self, i=0):
        """Interior / Exterior: the texts, the inventory, the plan and the object sheet follow. The preset text in the box is rewritten for the new mode (a text you edited is kept)."""
        self.outdoor = bool(self.mode_cb.currentIndex() == 1)
        box = self.prompt.toPlainText().strip()
        if not box or box == getattr(self, "_auto", None) or box.startswith(("Make ONE photorealistic interior photograph", "Make ONE photorealistic exterior architectural photograph", "Edit picture 1 into a photorealistic")):
            self.prompt.setPlainText("")
            self._auto = ""
        self.view_btn.setText("Site viewer..." if self.outdoor else "Room viewer...")
        self.view_btn.setToolTip("Open the Site viewer: walk round the site, take the new shot and its depth map; they arrive ready to wire into this card." if self.outdoor else "Open the Room viewer: walk round the 3D model, take the new shot and its depth map; they arrive on this card ready to run.")
        self.read_btn.setToolTip(("On: the assistant first writes down every plant, wall, roof and glazing material, paving and boundary of the reference site, with its position and detail, so it stays the same in the new view. " if self.outdoor else "") + self.read_btn.toolTip())
        try:
            self.canvas.touch()
            self.update_roles()
        except Exception:
            pass

    def build_panel(self):
        self.prompt.setPlaceholderText("Optional: anything to change or keep (for example: turn the lamps on, keep the curtains closed).")
        self.mode_cb = QComboBox()
        self.mode_cb.addItems(["Interior", "Exterior"])
        self.mode_cb.setToolTip("Interior: a room (furniture, fabrics, light through windows). Exterior: a building and its site (walls, roof, plants, paving, boundaries, neighbours, sky, sun and shadows, reflections in glass). The prompts, the written inventory, the shot plan and the object sheet all change with it; the Exterior 'viewer' button opens the Site viewer.")
        self.mode_cb.currentIndexChanged.connect(self._mode_changed)
        self.row.insertWidget(0, self.mode_cb)
        self.ref_btn = QPushButton("Reference...")
        self.ref_btn.setToolTip("Pick the finished render of the room that is the reference (look, furniture, materials, folds). Or connect it as a picture instead. Press again to clear it.")
        self.ref_btn.clicked.connect(self._pick_ref)
        self.row.insertWidget(1, self.ref_btn)
        self.swap_btn = QPushButton("Swap")
        self.swap_btn.setToolTip("Swap which picture is the reference and which is the new shot.")
        self.swap_btn.clicked.connect(self._swap)
        self.row.insertWidget(2, self.swap_btn)
        self.view_btn = QPushButton("Room viewer...")
        self.view_btn.setToolTip("Open the Room viewer: walk round the 3D model, take the new shot and its depth map; they arrive on this card ready to run.")
        import scene_lock_ui as cameras
        self.arrow_btn = QPushButton("↗ Draw direction")
        self.arrow_btn.setToolTip("Drag on the approved render to create a new camera and matching depth map.")
        self.arrow_btn.clicked.connect(lambda: cameras.draw_angle(self))
        self.cad_btn = QPushButton("Import CAD view…")
        self.cad_btn.setToolTip("Choose a CAD screenshot and estimate its depth locally.")
        self.cad_btn.clicked.connect(lambda: cameras.import_cad(self))
        self.grow_row.insertWidget(1,self.arrow_btn)
        self.grow_row.insertWidget(2,self.cad_btn)
        import scene_v2_ui
        self.memory_btn = QPushButton("Scene Memory V2")
        self.memory_btn.setToolTip("Add approved views, preview and adjust positions, or check results.")
        self.memory_btn.clicked.connect(lambda:scene_v2_ui.editor(self))
        self.grow_row.insertWidget(3,self.memory_btn)
        self.view_btn.clicked.connect(lambda: cameras.viewer(self))
        self.row.insertWidget(3, self.view_btn)
        self.markref_btn = QPushButton("Mark reference")
        self.markref_btn.setToolTip("Mark up the reference photo: click an object (SAM 3), a box or a pin and say what it is or what must stay (for example: this is the glass wine room, keep the racks). New angle reads every mark. Hover to see the reference with its marks.")
        self.markref_btn.clicked.connect(self._mark_ref)
        self._hover = _Hover(self.markref_btn, self._show_ref_tip)
        self.row.insertWidget(4, self.markref_btn)
        self.markview_btn = QPushButton("Mark new view")
        self.markview_btn.setToolTip("Mark up the NEW room shot (the grey 3D view): draw a box or pin where something must be, for example the wine room with its racks, and say what it is. The AI is told exactly where in the new picture it goes.")
        self.markview_btn.clicked.connect(self._mark_view)
        self.row.insertWidget(5, self.markview_btn)
        import node_dof
        node_dof.attach(self)
        self.edit_cb = QCheckBox("Edit")
        self.edit_cb.setToolTip("Edit this image further: with this ticked, double-click the result to open the markup editor (select objects with SAM 3, pins, boxes, circles, drawing). Say what to change on each, and a Mark & Edit card is made next to this one, ready to apply.")
        self.row.insertWidget(4, self.edit_cb)
        self.chain_btn = QPushButton("Use result as reference")
        self.chain_btn.setToolTip("For a first and last frame: after this card has made a picture, press this, then move the camera in the Room viewer and run again. The next picture copies the details (folds, cushions, curtains) from this result, so both frames match exactly and the video model has nothing to drift or smear.")
        self.chain_btn.clicked.connect(self._chain)
        self.row.insertWidget(5, self.chain_btn)
        self.row2 = QHBoxLayout()
        self.read_btn = QCheckBox("Read the reference first")
        self.read_btn.setChecked(True)
        self.read_btn.setToolTip("On: the assistant first writes down every piece of furniture in the reference with its fine detail (linen folds, cushions, curtains), so it stays the same in the new view. It costs about 1 to 2 credits the first time; the same reference is remembered after that. Off: the pictures go straight to the image model.")
        self.read_btn.toggled.connect(lambda _=False: self.canvas.touch())
        self.row2.addWidget(self.read_btn)
        self.lock_cb = QCheckBox("Lock camera")
        self.lock_cb.setChecked(False)
        self.lock_cb.setToolTip("Off (normal): the finished reference photo is sent with the shot, its depth map and the object sheet. On: the finished reference photo is NOT sent to the image model (its wide framing is what pulls the new shot back). The new shot keeps its exact camera; the look comes from the object sheet and the written room inventory. Off: the whole reference photo is sent as well.")
        self.lock_cb.toggled.connect(lambda _=False: self.canvas.touch())
        self.row2.addWidget(self.lock_cb)
        self.sheet_cb = QCheckBox("Object sheet")
        self.sheet_cb.setChecked(True)
        self.sheet_cb.setToolTip("On: close-ups of your real furniture (cut from the reference) are sent with the shot so the bed, lamps and so on are drawn exactly. Off: no sheet is made or sent (one assistant request fewer, and the camera angle is held more firmly, but the furniture is copied less exactly).")
        self.sheet_cb.toggled.connect(lambda _=False: self.canvas.touch())
        self.row2.addWidget(self.sheet_cb)
        self.two_cb = QCheckBox("Two steps")
        self.two_cb.setChecked(False)
        self.two_cb.setToolTip("On (uses 2 requests, off by default): step 1 makes the picture from the new shot, only to get the camera angle right. Step 2 edits that picture and swaps in the real furniture from the object sheet, keeping the framing exactly as step 1 made it. Off: one request does both, and the object sheet can pull the camera back.")
        self.two_cb.toggled.connect(lambda _=False: self.canvas.touch())
        self.row2.addWidget(self.two_cb)
        self.fix_cb = QCheckBox("Check and fix")
        self.fix_cb.setChecked(False)
        self.fix_cb.setToolTip("On: after the picture is made, the assistant compares it with the reference. If a piece of furniture or a fitting is missing, a different design, or the wrong colour or folds, one extra correcting pass redraws just those, using the object sheet. It costs a second picture only when something is wrong. Off: you get the first picture as it is.")
        self.fix_cb.toggled.connect(lambda _=False: self.canvas.touch())
        self.row2.addWidget(self.fix_cb)
        self.row2.addStretch(1)

    def empty_text(self):
        return ("Reference + new shot + depth map\n(exterior), then press New angle" if self.outdoor else "Reference + new shot + depth map,\nthen press New angle")

    def run_label(self):
        return "New angle"

    def auto_prompt(self):
        refs, new = room_roles(self.canvas, self)
        return rule_text(depth_pic(self.canvas, self), proj_pic(self.canvas, self), len(refs[:5]), out=bool(getattr(self, "outdoor", False)))

    def new_angle(self):
        """Preset: the full room prompt goes into the box (readable, editable) and the shot is made."""
        t = self.auto_prompt()
        self._auto = t
        self.prompt.setPlainText(t)
        self.canvas.run_node(self)

    def _show_ref_tip(self):
        """Hover over Mark reference: a small preview of the reference photo with its marks."""
        try:
            pth = self._ref_preview()
            if pth:
                QToolTip.showText(QCursor.pos(), '<img src="%s" width="420"><br>Click to mark it up. %d mark%s.' % (pth.replace("\\", "/"), len(self.ref_marks), "" if len(self.ref_marks) == 1 else "s"), self.markref_btn)
        except Exception:
            pass

    def _ref_source(self):
        """(clean reference picture path, the connected picture card it comes from or None)."""
        refs, _ = room_roles(self.canvas, self)
        if not refs:
            return "", None
        r = refs[0]
        node = r if hasattr(r, "pic_marks") or hasattr(r, "orig_path") else None
        return (getattr(r, "orig_path", "") or r.path), node

    def _ref_preview(self):
        src, _ = self._ref_source()
        if not src or not os.path.exists(src):
            return ""
        import node_mark
        im = QImage(src)
        if im.isNull():
            return ""
        im = node_mark.marked_image(im, self.ref_marks, 900) if self.ref_marks else im.scaledToWidth(900)
        out = os.path.join(self.canvas.win.outputs_dir(), "_refmarks_preview.png")
        im.save(out, "PNG")
        return out

    def _mark_ref(self):
        import node_mark
        src, node = self._ref_source()
        if not src or not os.path.exists(src):
            self.status.setText("Pick or connect the reference photo first.")
            return
        start = list(self.ref_marks or (getattr(node, "pic_marks", None) or []))
        d = node_mark.MarkDialog(self.canvas.window(), QImage(src), start, canvas=self.canvas, img_path=src)
        if not d.exec():
            return
        self.ref_marks = [m for m in d.marks]
        self.markref_btn.setText("Mark reference (%d)" % len(self.ref_marks) if self.ref_marks else "Mark reference")
        self.status.setText("%d mark%s on the reference. New angle will read them." % (len(self.ref_marks), "" if len(self.ref_marks) == 1 else "s") if self.ref_marks else "Reference marks cleared.")
        self.canvas.touch()
        self.update()

    def _mark_view(self):
        import node_mark
        _, new = room_roles(self.canvas, self)
        src = getattr(new, "path", "") if new is not None else ""
        if not src or not os.path.exists(src):
            self.status.setText("Take a Room shot first: the new view must be connected to this card.")
            return
        d = node_mark.MarkDialog(self.canvas.window(), QImage(src), list(self.view_marks or []), canvas=self.canvas, img_path=src)
        if not d.exec():
            return
        self.view_marks = [m for m in d.marks]
        self.markview_btn.setText("Mark new view (%d)" % len(self.view_marks) if self.view_marks else "Mark new view")
        self.status.setText("%d mark%s on the new view. New angle will tell the AI where each goes." % (len(self.view_marks), "" if len(self.view_marks) == 1 else "s") if self.view_marks else "New-view marks cleared.")
        self.canvas.touch()
        self.update()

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
        return dict(outdoor=self.outdoor, prompt=self.prompt.toPlainText(), auto=getattr(self, "_auto", ""), model=self.model.currentText(), swapped=self.swapped, ref_marks=list(getattr(self, "ref_marks", []) or []), view_marks=list(getattr(self, "view_marks", []) or []), ref_path=self.ref_path, read_first=self.read_btn.isChecked(), fix=self.fix_cb.isChecked(), lock2=self.lock_cb.isChecked(), two2=self.two_cb.isChecked(), sheet2=self.sheet_cb.isChecked(), iopts=self.image_opts())

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        self.mode_cb.blockSignals(True)
        self.outdoor = bool(d.get("outdoor", False))
        self.mode_cb.setCurrentIndex(1 if self.outdoor else 0)
        self.mode_cb.blockSignals(False)
        self.view_btn.setText("Site viewer..." if self.outdoor else "Room viewer...")
        if d.get("auto"):
            self._auto = d["auto"]
        self.swapped = bool(d.get("swapped", False))
        self.ref_marks = list(d.get("ref_marks") or [])
        self.view_marks = list(d.get("view_marks") or [])
        try:
            self.markview_btn.setText("Mark new view (%d)" % len(self.view_marks) if self.view_marks else "Mark new view")
        except Exception:
            pass
        try:
            self.markref_btn.setText("Mark reference (%d)" % len(self.ref_marks) if self.ref_marks else "Mark reference")
        except Exception:
            pass
        self.ref_path = d.get("ref_path", "") or ""
        if self.ref_path:
            self.ref_btn.setText("Reference: " + os.path.basename(self.ref_path)[:18])
        self.read_btn.setChecked(bool(d.get("read_first", True)))
        self.fix_cb.setChecked(bool(d.get("fix", False)))
        self.lock_cb.setChecked(bool(d.get("lock2", False)))
        self.two_cb.setChecked(bool(d.get("two2", False)))
        self.sheet_cb.setChecked(bool(d.get("sheet2", True)))
        self.fill_models(self.canvas.win.model_names(), d.get("model", ""))
        if d.get("iopts"):
            self.sync_image_opts(d["iopts"])

    def fill_models(self, names, keep=""):
        usable = [n for n in names if n in cloud_client.MODELS and "text only" not in n]
        pick = keep if keep in usable else next((n for p in A.PREFERRED for n in usable if n.startswith(p)), "")
        GenNode.fill_models(self, usable or names, pick)


def live_sync(c, g):
    """The card's shot follows the Room viewer live: when Run is pressed the full size shot and depth map are drawn from the viewer's camera right now. False = stop (the live shot is out of date and the viewer is not open)."""
    live = [n for n in c.inputs_of(g) if getattr(n, "room_live", False)]
    if not live:
        return True
    d = getattr(c, "_room_viewer", None)
    try:
        ok_view = d is not None and getattr(d, "mesh", None) is not None
    except Exception:
        ok_view = False
    if not ok_view:
        if getattr(live[0], "live_dirty", False):
            g.status.setText("The live shot has changed but the Room viewer is not open. Double click the live shot to open it, then press Run again.")
            return False
        if time.time() - getattr(g, "_closed_ok", 0) > 90:
            g._closed_ok = time.time()
            g.status.setText("The Room viewer is closed, so this would use the LAST shot again (the same angle as before). To get a new angle: open the Room viewer (double click the live shot), move the camera, keep it open and press New angle. (Press New angle again within 90 s to re-use the last shot anyway.)")
            return False
        return True
    to = d.to_box.currentData()
    if to is not None and to in c.nodes and to is not g:
        return True                                                   # the viewer is aimed at another card
    if getattr(g, "_live_fresh", False):                              # the shot was just drawn in the background: carry on with the run
        g._live_fresh = False
        return True
    if getattr(g, "_live_busy", False):
        return False
    g.status.setText("Taking the live shot from the Room viewer's camera (the program stays usable while it draws)...")

    def after(ok, err):
        g._live_busy = False
        if not ok:
            g.status.setText("The live shot could not be taken: %s" % (err or "no picture")[:160])
            return
        if getattr(d, "_same_ref", False) and time.time() - getattr(g, "_same_ok", 0) > 90:
            g._same_ok = time.time()
            g.status.setText("The Room viewer's camera is exactly where the reference was taken, so this shot is the SAME angle as the reference. Move or turn the camera in the Room viewer, then press New angle. (Press New angle again within 90 s to make this same angle anyway.)")
            return
        g._live_fresh = True
        c.run_node(g)                                                 # now the run itself starts, with the fresh shot and depth map
        if getattr(d, "_unknown_ref", False):
            try:
                g.status.setText("This photo's camera is not known (it did not come from the program), so it is used for the look only and the new angle comes from the 3D shot.")
            except Exception:
                pass
    try:
        g._live_busy = True
        d.take_shot(sync_card=g, then=after)
    except Exception as ex:
        g._live_busy = False
        g.status.setText("The live shot could not be taken: %s" % str(ex)[:120])
    return False


def run_roomangle(c, g):
    if getattr(g,"_detail_busy",False) or getattr(g,"_site_pending",None):
        g.status.setText("Preparing the new camera and depth map…")
        return False
    if not live_sync(c, g):
        return False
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
    import re as _re
    _num = lambda p, pre: (lambda m: int(m.group(1)) if m else None)(_re.search(pre + r"_(\d+)", os.path.basename(getattr(p, "path", "") or "")))
    _sn = _num(new, "room_shot")
    stale = []
    if proj is not None and _sn is not None and _num(proj, "room_proj") not in (None, _sn):    # the projection belongs to an earlier shot: it shows the OLD angle and the model would copy that
        stale.append("projection")
        proj = None
    if dep is not None and _sn is not None and _num(dep, "room_depth") not in (None, _sn):
        stale.append("depth map")
        dep = None
    if stale:
        g.status.setText("The %s on this card belongs to an older shot and is left out. Press Run again after the Room viewer has taken the new shot." % " and ".join(stale))
    out = bool(getattr(g, "outdoor", False))
    box = g.prompt.toPlainText().strip() if g.kind == "roomangle" else ""
    if g.kind == "roomangle" and not box:                              # the preset text is written into the box, so it can be read and edited
        box = g.auto_prompt()
        g._auto = box
        g.prompt.setPlainText(box)
    custom = ""
    extra = box
    if box.startswith(("Make ONE photorealistic interior photograph", "Make ONE photorealistic exterior architectural photograph", "Edit picture 1 into a photorealistic")):                                  # the preset text is in the box
        if box == getattr(g, "_auto", None) or box.startswith("Edit picture 1 into a photorealistic") or "REPAINTING picture 1" in box[:160]:
            extra = ""                                                  # untouched (or the short Seedream preset left from an older version): rebuilt fresh for the pictures that are connected now
        else:
            custom, extra = box, ""                                     # the person edited it: their wording is used as it stands
    rb = getattr(g, "read_btn", None)
    read_first = rb.isChecked() if rb is not None else True
    ref_png = c._png_of(refs[0].path)[0]
    mkey = ("site:" if out else "room:") + A.memory_key([r.path for r in refs])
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
    views = []                                                         # earlier results are NOT fed back automatically: a wide result became a reference for the next one and pulled every new shot wider. Use "Use result as reference" for first / last frames.
    from node_media import _Pic
    refs = list(refs) + [_Pic(p) for p in views]
    nview = len(views)
    shot_png = c._png_of(new.path)[0]
    dep_png = c._png_of(dep.path)[0] if dep else None
    import scene_memory as SM
    state = getattr(g,"scene_lock",{})
    use_memory = state.get("enabled") and state.get("memory")
    import scene_lock
    if state.get("arrow_view") and state["arrow_view"]==scene_lock.identity(newp):
        expected = os.path.join(os.path.dirname(newp),"depth.png")
        if not dep or os.path.abspath(dep.path)!=os.path.abspath(expected):
            c._finish(g,False,"Reconnect the matching arrow depth or draw the direction again.")
            return False
        note = state.get("arrow_notes","")
        extra += "\nPicture 1 is the new camera projection. Keep its framing. Rebuild grey gaps and torn edges using the original scene and matching depth. "+note
    sheet_on = not hasattr(g,"sheet_cb") or g.sheet_cb.isChecked()
    master = refs[0].path
    g.set_busy(True, "Reading the reference..." if (read_first and not memory) else "Preparing...")
    g.used = None

    def work(prog):
        objects = SM.prepare(c,key,master,newp,out,prog,state) if use_memory else []
        layout = SM.guidance(objects)
        mem = memory
        if read_first and not mem:
            prog("Writing down every piece of furniture and its details...")
            try:
                mem = A.ask(key, EXT_MEMORY_SYSTEM if out else ROOM_MEMORY_SYSTEM, "Write the %s inventory of this finished render." % ("site" if out else "room"), 5000, [A.small(c._png_of(r.path)[0], 1600) for r in refs[:3]], low=False).strip()
            except RuntimeError:
                mem = ""
            if mem:
                A.save_memory(mkey, mem)
        plan = ""
        if read_first:
            pk = "roomplan:" + A.memory_key([new.path, mkey]) + str(len(shot_png))
            if objects:
                import hashlib
                pk += ":"+hashlib.sha256(layout.encode()).hexdigest()[:16]
            plan = A.load_memory(pk)
            if not plan:
                prog("Planning what the new view shows and what stays out of it...")
                try:
                    pics = [A.small(shot_png, 1200)] + ([A.small(dep_png, 800)] if dep_png else []) + [A.small(c._png_of(r.path)[0], 1200) for r in refs[:3]]
                    plan = A.ask(key, EXT_PLAN_SYSTEM if out else PLAN_SYSTEM, "Pictures in order: the new shot" + (", its depth map" if dep_png else "") + ", then the reference render(s).\n" + ("SITE" if out else "ROOM") + " INVENTORY:\n" + (mem or "(none)") + ("\n"+layout if layout else ""), 2000, pics, low=False).strip()
                except RuntimeError:
                    plan = ""
                if plan:
                    A.save_memory(pk, plan)
        sheet, sheet_names = "", []
        try:
            if not sheet_on:
                raise RuntimeError("sheet off")
            nm_ = [] if (proj or out) else label_names(new) + [x for x in ("bed",) if x not in label_names(new)]      # with a projection every object of the reference counts (vanity, chair, plant), not only the labelled ones
            sheet, sheet_names = object_sheet(c, key, master, [] if objects else nm_, prog, out, objects)
        except Exception:
            sheet, sheet_names = "", []
        g._sheet_names = sheet_names
        prog(("Object sheet: " + ", ".join(sheet_names[:8])) if sheet_names else ("Going on without an object sheet." if (getattr(g, "sheet_cb", None) is not None and not g.sheet_cb.isChecked()) else "No object sheet could be made from the reference; going on without it."))
        return (mem, plan, sheet, objects)

    th = _Work(work, c)
    th.progress.connect(g.status.setText)

    def fin(res, err, g=g):
        c._threads = [t for t in c._threads if t.isRunning()]
        c.add_used(g, getattr(th, "credits", None))
        if c._stopped:
            c._finish(g, False, "Stopped.")
            return
        if use_memory and (err or not res or new.path!=newp or refs[0].path!=master):
            c._finish(g,False,"Scene Memory · "+(err or "Inputs changed. Run again."))
            return
        mem, plan, sheet, objects = res if (res and not err) else ("", "", "", [])
        SM.remember(c,g,objects,master,newp)
        from types import SimpleNamespace
        lk = getattr(g, "lock_cb", None)
        lock = bool((lk.isChecked() if lk is not None else False) and (sheet or mem))        # no look to describe = the reference must go along
        order = [new] + ([dep] if dep else []) + ([proj] if proj else []) + ([SimpleNamespace(path=sheet)] if sheet else []) + ([] if lock else list(refs[:5]))
        nview_ = 0 if lock else nview
        tw = getattr(g, "two_cb", None)
        two = bool(tw is not None and tw.isChecked() and sheet and not custom and not lock)
        sheet_all = sheet
        if two:
            sheet = ""                                                 # step 1 does not get the object sheet: it only has to get the camera angle right
            order = [new] + ([dep] if dep else []) + ([proj] if proj else []) + list(refs[:5])
        strict = bool(not custom and lock and is_strict(g) and sheet)
        if strict:
            if proj:
                order = [new, proj, SimpleNamespace(path=sheet)]
                nview_ = 0
                prompt = (EXT_STRICT_RULE if out else STRICT_RULE) % {"sheet": " shown on picture 3, the object sheet whose captions name each object (design, shape, material, colour and details exactly as shown)"}
                prompt = prompt.replace("Anything picture 1 does not show is not drawn.", "Anything outside the frame of picture 1 is not drawn.").replace("Red labels in picture 1 name", "Red labels in picture 1 (if any) name")
                prompt += EXT_STRICT_PROJ if out else STRICT_PROJ
            else:
                order = [new, SimpleNamespace(path=sheet)]
                nview_ = 0
                prompt = (EXT_STRICT_RULE if out else STRICT_RULE) % {"sheet": " shown on picture 2, the object sheet whose captions name each object (design, shape, material, colour and details exactly as shown)"}
            if mem:
                prompt += ("SITE DESCRIPTION (materials, plants, ground, surroundings, light):\n" if out else "ROOM DESCRIPTION (materials, colours, light, view outside):\n") + mem[:1800] + "\n"
            if g._sheet_names:
                prompt += "Objects on the sheet: " + ", ".join(g._sheet_names) + ".\n"
            dofs = node_dof.sentence(getattr(g, "dof", None), post=True)
            if dofs:
                prompt += dofs + "\n"
            if extra:
                prompt += A.USER_RULE + extra + "\n"
            if g.kind == "roomangle":
                g._auto = (EXT_STRICT_RULE if out else STRICT_RULE) % {"sheet": " shown on picture 2"}
                g.prompt.setPlainText(g._auto)
            g.last_prompt = prompt
            g.prompt.setToolTip("Prompt used for the last picture:\n\n" + prompt)
            g._fix_ctx = dict(out=out, ref=refs[0].path, sheet=sheet, shot=new.path, w=w, key=key, names=list(getattr(g, "_sheet_names", []) or []))
            g._fixing = False
            c._start_batch(g, w, order, prompt, [""])
            return
        prompt = custom or rule_text(dep, proj, len(order) - 1 - (1 if dep else 0) - (1 if proj else 0) - (1 if sheet else 0), bool(sheet), lock, out)
        if mem:
            prompt += ("\nINVENTORY OF THE REFERENCE SITE (fixed and authoritative; reproduce each item, in the new view, with these exact details):\n" if out else "\nINVENTORY OF THE REFERENCE ROOM (fixed and authoritative; reproduce each item, in the new view, with these exact details):\n") + mem
        # no lens-look text any more: the Room shot already has its perspective, and a description of a "wide lens" made the model redraw the framing
        dofs = node_dof.sentence(getattr(g, "dof", None), post=True)
        if dofs:
            prompt += "\n" + dofs
        if not custom:
            prompt += glass_text(new.path)
        prompt += ref_notes(getattr(g, "ref_marks", ()))
        prompt += view_notes(getattr(g, "view_marks", ()))
        if plan:
            prompt += ("\nSHOT PLAN FOR THIS VIEW (defer to projected points):\n" if objects else "\nSHOT PLAN FOR THIS VIEW (authoritative; follow it exactly):\n") + plan
        if nview_:
            prompt += "\nThe last %d reference picture(s) are earlier approved views of OTHER parts of this same room. Where the new view overlaps them, copy their finishes and details so the whole room stays one consistent place." % nview_
        if extra:
            prompt += "\n" + A.USER_RULE + extra
        if custom and sheet:
            prompt += "\n" + SHEET_PART % {"n": 2 + (1 if dep else 0) + (1 if proj else 0)}
        if not custom and g.kind == "roomangle":
            g._auto = prompt.split("\nINVENTORY OF THE REFERENCE SITE")[0].split("\nINVENTORY OF THE REFERENCE ROOM")[0].split("\nDEPTH OF FIELD")[0].split("\nSHOT PLAN")[0]
            g.prompt.setPlainText(g._auto)
        g.last_prompt = prompt
        g.prompt.setToolTip("Prompt used for the last picture:\n\n" + prompt)
        g._fix_ctx = dict(out=out, ref=refs[0].path, sheet=sheet_all, shot=new.path, w=w, key=key, names=list(getattr(g, "_sheet_names", []) or []))
        g._fixing = False
        g._two = dict(out=out, sheet=sheet_all, w=w, names=list(getattr(g, "_sheet_names", []) or [])) if two else None
        if two:
            g.status.setText("Step 1 of 2: getting the camera angle...")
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
    lk = getattr(g, "lock_cb", None)
    pics = [new] + ([dep] if dep else []) + ([proj] if proj else []) + ([] if (lk is not None and lk.isChecked()) else list(refs[:5]))
    body = cloud_client.image_body(w["router"], "x", [standin_png(c, q) for q in pics[:10]], 1, cloud_client.size_for(wd, ht), g.image_opts())
    return w["router"], body, 1


def install():
    NodeCanvas.TOOLS["roomangle"] = (RoomAngleNode, "Match Angle (Room)")
    RUNNERS["roomangle"] = run_roomangle
    COSTERS["roomangle"] = _cost
    EXTRA_ENTRIES.append(("roomangle", "Match angle (room / exterior)", "Interior or Exterior (switch on the card): the new shot, its depth map and your finished reference render give the same furniture, plants, materials and light from a new camera angle", ("image",)))
    _rg = NodeCanvas._run_gen

    def _run_gen(self, g):
        """An Image Generator with a Room viewer shot connected and nothing typed: Generate does the room method (reference, shot plan, depth, earlier views), not a bare two-picture call."""
        try:
            if g.kind == "gen" and not g.prompt.toPlainText().strip() and any(getattr(n, "room_shot", False) for n in self.inputs_of(g)):
                return run_roomangle(self, g)
        except Exception:
            pass
        if g.kind == "gen":
            g._fix_ctx = None                                   # an ordinary generation is never checked against a room shot
        return _rg(self, g)
    NodeCanvas._run_gen = _run_gen
    from node_canvas import GenNode
    _ar = GenNode.add_result

    def add_result(self, value):
        """A picture made from a Room viewer shot remembers that shot's camera, so using it as the reference (first frame) and moving the camera gives the next frame its projection with nothing to line up by hand."""
        _ar(self, value)
        try:
            if self.kind in ("roomangle", "gen") and getattr(self, "_two", None):
                second_step(self.canvas, self, value)
                return
        except Exception:
            pass
        try:
            if self.kind in ("roomangle", "gen") and (self.kind == "roomangle" or getattr(self, "_fix_ctx", None)):
                if getattr(self, "_fixing", False):
                    self._fixing = False                       # this was the correcting pass: done
                else:
                    verify_and_fix(self.canvas, self, value)
        except Exception:
            pass
        try:
            import json
            if self.kind in ("roomangle", "gen") and isinstance(value, str) and os.path.exists(value) and value.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                for n in self.canvas.inputs_of(self):
                    cp = (getattr(n, "path", "") or "")[:-4] + ".cam.json"
                    if getattr(n, "room_shot", False) and os.path.exists(cp):
                        with open(cp) as f:
                            st = json.load(f)["state"]
                        import room_viewer as RV
                        with open(os.path.join(RV.S.cache_dir("captures"), "refcam_%s.json" % A.memory_key([value])), "w") as f:
                            json.dump({"state": st, "src": "result"}, f)
                        break
        except Exception:
            pass
    GenNode.add_result = add_result
    _rc = NodeCanvas.refresh_costs

    def refresh_costs(self):
        _rc(self)
        for n in self.nodes:
            if isinstance(n, RoomAngleNode):
                n.update_roles()
    NodeCanvas.refresh_costs = refresh_costs


node_dof.patch(RoomAngleNode)
install()


# ---------------------------------------------------------------- Auto-mark objects on a Room shot
def _shot_no(n):
    import re
    for src in (getattr(n, "orig_path", ""), getattr(n, "path", "")):
        m = re.search(r"room_shot_(\d+)", os.path.basename(src or ""))
        if m:
            return os.path.dirname(src), m.group(1)
    return "", ""


BOX_SYSTEM_YX = ("You find the distinct significant objects of an interior (any space) in a finished render: furniture, lamps, rugs, curtains, plants, paintings, mirrors, appliances, decor. "
                 "Skip walls, floor, ceiling, windows and doors. Biggest first, at most 12, one entry per object; if there are two of the same kind (two lamps) give both, named 'lamp' and 'lamp 2'. "
                 "For each give box_2d = [ymin, xmin, ymax, xmax] as whole numbers from 0 to 1000 across the picture (0,0 is the top-left), tight around the whole visible object. "
                 "A bed's box includes headboard, mattress, linen and pillows. Answer with ONLY a JSON array like [{\"name\": \"bed\", \"box_2d\": [400, 0, 1000, 745]}], no other text.")


def parse_yx_boxes(raw):
    """[(name, [x0, y0, x1, y1] in 0..1)] from the model's box_2d = [ymin, xmin, ymax, xmax] answer; the same name twice gets a number."""
    import json
    a, b = raw.index("["), raw.rindex("]") + 1
    out, count = [], {}
    for d in json.loads(raw[a:b]):
        nm = str(d.get("name", "")).strip()
        bx = d.get("box_2d") or d.get("box")
        if not nm or nm.lower() in SKIP or not isinstance(bx, (list, tuple)) or len(bx) != 4:
            continue
        y0, x0, y1, x1 = [min(1000.0, max(0.0, float(v))) / 1000.0 for v in bx]
        if x1 <= x0 or y1 <= y0:
            continue
        k = nm.lower()
        count[k] = count.get(k, 0) + 1
        out.append((nm if count[k] == 1 else "%s %d" % (nm, count[k]), [x0, y0, x1, y1]))
    return out


def carry_objects(map_path, boxes, prog=lambda t: None):
    """The objects of the FINISHED REFERENCE, carried through the same camera move that made the projection.
    boxes: [(name, [x0, y0, x1, y1] in 0..1 of the reference)]. Each box is cut out with the selection model (SAM) on the reference; every pixel of that cut-out is moved to the new camera by the map saved with the shot,
    nearest surface wins (so an object behind the bed is hidden as it really is). Returns [(name, x, y)] in 0..1 of the new shot: a point inside the visible part of each object."""
    import cv2
    import numpy as np
    from PySide6.QtCore import Qt
    z = np.load(map_path, allow_pickle=False)
    RW, RH, W, H = int(z["RW"]), int(z["RH"]), int(z["W"]), int(z["H"])
    px, py, cz, keep = z["px"], z["py"], z["cz"], z["keep"].astype(bool)
    ref = QImage(str(z["ref"]))
    if ref.isNull():
        raise RuntimeError("the reference picture of this shot is not on the disk any more")
    ref = ref.scaled(RW, RH, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    prep = None
    try:
        import fastsam
        if not fastsam.have_models():
            fastsam.ensure_models(prog)
        prog("Cutting the objects out of the reference...")
        prep = fastsam.Prepared(ref)
    except Exception:
        prep = None                                                       # without the selection model the boxes themselves are used
    masks = []
    for name, bx in boxes:
        x0, y0, x1, y1 = [min(1.0, max(0.0, float(v))) for v in bx]
        if x1 - x0 < 0.004 or y1 - y0 < 0.004:
            continue
        rect = np.zeros((RH, RW), bool)
        rect[int(y0 * RH):max(int(y0 * RH) + 1, int(y1 * RH)), int(x0 * RW):max(int(x0 * RW) + 1, int(x1 * RW))] = True
        m = rect
        if prep is not None:
            try:
                cands, _best = prep.masks([((x0 + x1) / 2.0, (y0 + y1) / 2.0)])
                big = max(cands, key=lambda c_: float((cv2.resize(c_.astype(np.uint8), (RW, RH), interpolation=cv2.INTER_NEAREST).astype(bool) & rect).sum()) / max(1.0, float((cv2.resize(c_.astype(np.uint8), (RW, RH), interpolation=cv2.INTER_NEAREST).astype(bool) | rect).sum())))
                mm = cv2.resize(big.astype(np.uint8), (RW, RH), interpolation=cv2.INTER_NEAREST).astype(bool)
                grown = np.zeros_like(rect)
                gx, gy = (x1 - x0) * 0.12, (y1 - y0) * 0.12
                grown[int(max(0, y0 - gy) * RH):int(min(1, y1 + gy) * RH) + 1, int(max(0, x0 - gx) * RW):int(min(1, x1 + gx) * RW) + 1] = True
                mm &= grown
                if mm.sum() > 0.25 * rect.sum():                          # a cut-out much smaller than the box is a bad cut: keep the box
                    m = mm
            except Exception:
                m = rect
        masks.append((name, m))
    if not masks:
        return []
    ids = np.zeros(RH * RW, np.uint8)
    for i, (name, m) in sorted(enumerate(masks), key=lambda t: -int(t[1][1].sum())):          # big first, small last: a small object wins where they overlap
        ids[m.ravel()] = i + 1
    valid = keep & (px > -4) & (px < W + 4) & (py > -4) & (py < H + 4)
    src_all = np.nonzero(valid)[0]
    zb = np.full(H * W, np.inf, np.float32)
    lab = np.zeros(H * W, np.uint8)
    foot = int(max(1, math.ceil(W / float(RW) * 1.3)))
    for oy in range(foot):
        for ox in range(foot):
            ix = np.floor(px[src_all] - (foot - 1) / 2.0 + ox).astype(np.int64)
            iy = np.floor(py[src_all] - (foot - 1) / 2.0 + oy).astype(np.int64)
            ok = (ix >= 0) & (ix < W) & (iy >= 0) & (iy < H)
            idx, src = (iy * W + ix)[ok], src_all[ok]
            zc = cz[src]
            o = np.argsort(-zc, kind="stable")
            idx, src, zc = idx[o], src[o], zc[o]
            near = zc < zb[idx] + 1e-4
            idx, src, zc = idx[near], src[near], zc[near]
            zb[idx] = zc
            lab[idx] = ids[src]
    lab = lab.reshape(H, W)
    out = []
    for i, (name, m) in enumerate(masks):
        d = (lab == i + 1).astype(np.uint8)
        if d.sum() < 0.0004 * W * H:                                       # not visible in the new view
            continue
        d = cv2.morphologyEx(d, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
        dt = cv2.distanceTransform(np.pad(d, 1), cv2.DIST_L2, 5)[1:-1, 1:-1]   # the picture edge counts as an edge, so an object cut off by the frame gets its pin inside the frame
        yy, xx = np.unravel_index(int(np.argmax(dt)), dt.shape)           # the point deepest inside the visible part: the pin sits on the object, not on its edge
        out.append((name, (xx + 0.5) / W, (yy + 0.5) / H))
    return out


def auto_mark(c, n):
    """Puts a named pin on the Room shot for every object of the finished reference that shows in the new view (vanity, mirror, plant, chair, lamp, painting...), exactly where it lands.
    The objects are found once on the reference (one small vision request, remembered), cut out with SAM and moved through the same camera move as the projection. Your own marks stay; an earlier auto-mark is replaced."""
    import json
    import threading
    from PySide6.QtCore import QObject, Signal
    import node_mark
    folder, no = _shot_no(n)
    mp = os.path.join(folder, "room_map_%s.npz" % no) if no else ""
    if not mp or not os.path.exists(mp):
        c.win.toast("This shot has no object map. Press Take shot again in the Room viewer (with the first frame locked), then Auto-mark the new shot.")
        return
    key = c.win.cloud_key()
    c.win.toast("Reading the objects of the reference...")

    class Done(QObject):
        got = Signal(object, str)
    done = Done()
    c._auto_done = done                                                   # keep alive until it fires

    def finish(res, err):
        if err or not res:
            c.win.toast("Auto-mark: " + (err[:180] if err else "no object of the reference shows in this view."))
            return
        new = [dict(kind="pin", x=x, y=y, text=nm[:1].upper() + nm[1:], ref="", auto=True) for nm, x, y in res]
        mine = [m for m in (getattr(n, "pic_marks", None) or []) if not m.get("auto")]
        marks = mine + new
        src = getattr(n, "orig_path", "") or n.path
        import time
        out = os.path.join(c.win.outputs_dir(), "%s_marked_%d.png" % (os.path.splitext(os.path.basename(src))[0][:40], int(time.time())))
        node_mark.marked_image(QImage(src), marks).save(out, "PNG")
        n.orig_path = src
        n.pic_marks = marks
        n.mark_legend = node_mark.mark_legend_lines(marks)
        n.set_picture(out)
        n.update()
        c.touch()
        c.win.toast("%d object%s marked. Move or delete any pin with the Draw / SAM 3 window." % (len(new), "" if len(new) == 1 else "s"))

    done.got.connect(lambda r, e: finish(r, e))

    def work():
        try:
            import numpy as np
            ref_path = str(np.load(mp, allow_pickle=False)["ref"])
            ck = "automark3:" + A.memory_key([ref_path])
            raw = A.load_memory(ck)
            if not raw:
                raw = A.ask(key, BOX_SYSTEM_YX, "List the objects.", 2200, [A.small(c._png_of(ref_path)[0], 1600)], low=False).strip()
            boxes = parse_yx_boxes(raw)
            if not boxes:
                raise RuntimeError("the picture model gave no usable boxes. Press Auto-mark again.")
            if not A.load_memory(ck):
                A.save_memory(ck, raw)
            done.got.emit(carry_objects(mp, boxes), "")
        except Exception as ex:
            done.got.emit(None, str(ex))
    threading.Thread(target=work, daemon=True).start()
