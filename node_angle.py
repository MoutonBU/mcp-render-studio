"""Match Angle card: connect a finished view (reference) and a new ArchiCAD capture from another camera position, press one button.
The plants, trees, lawn, paving, materials and light of the reference are carried onto the new angle, in the same places around the house.
Step 1 (automatic): a vision model compares both pictures and works out where every planted element sits relative to the house and where it now falls.
Step 2: the image model makes the new angle from the new capture (geometry) with the reference beside it (look and surroundings)."""
import look as _palette
import hashlib
import json
import os
import random
import re
import time
import tempfile

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QHBoxLayout, QInputDialog, QLabel, QListWidget, QListWidgetItem, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget)

import cloud_client
import cloud_llm
import node_sets
from node_canvas import COSTERS, EXTRA_ENTRIES, RUNNERS, GenNode, NodeCanvas, _Work

ANALYSE_MODEL = "vertexai/gemini-3.5-flash"
PLANNERS = (("Planner: Gemini 3.5 Flash (cheap, fast)", "vertexai/gemini-3.5-flash", "about 2 credits a call"),
            ("Planner: Gemini 3.1 Pro (more accurate)", "vertexai/gemini-3.1-pro-preview", "about 3 to 5 credits a call"),
            ("Planner: Claude Sonnet 5.5 (careful)", "anthropic/claude-sonnet-5-5", "about 4 credits a call"))
_PLAN = {"model": ANALYSE_MODEL}
PREFERRED = ("Nano Banana 3", "Gemini nano banana 3", "Nano Banana Pro", "Gemini 3.1 Flash Image", "Seedream 5.5", "Seedream 5.0 Pro", "FLUX.2 Max")

PREAMBLE = ("Picture 1 is the NEW CAMERA ANGLE: a plain, untextured model view of a scene (it may be a building, an interior, a landscape, a set or any designed environment). "
            "TREAT PICTURE 1 AS A LOCKED LAYOUT: trace it. Every structure, surface, edge, opening, object and volume in it must keep exactly the same outline, size and position in the frame, "
            "with nothing added, removed or reshaped, and the camera position and framing identical. MATERIALS: the colours and textures in picture 1 are only placeholders from the modelling software and must NOT be kept or merely recoloured. For every material in picture 1 (stone, brick, render, timber, roofing, glass, paving, metal, ground), find the same element in the finished reference and rebuild it with the reference's REAL material: the same stone or brick type, colour, coursing, block size, joint width, grain and weathering, at the same real-world scale. Look at the reference closely and copy its actual texture; do not colour-grade or tint the capture's texture, and do not invent a different pattern. If a stone wall in picture 1 is cut slate cladding in the reference, it must come out as that same slate cladding. "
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
          "(left, centre, right, foreground, background, beside which structure or opening) or that it is hidden or out of frame; (3) for EVERY material or surface visible in picture 1 (stone, brick, render, timber, roof, paving, ground, glazing, metal) say what it is in the reference and describe that reference texture precisely (type, colour, coursing and block size, joints, grain, finish) and state that picture 1's own texture is only a placeholder to be replaced; (4) say what the unseen parts of picture 1's surroundings should contain, "
          "continuing the reference's style. Be exhaustive: name every individual tree and every shrub, hedge or planting group with its count, size, fullness and density, and never summarise several groups as 'some planting' or 'various plants'. If a SITE MEMORY is supplied, also say which of its real neighbouring buildings, roads, boundaries and which stretch of terrain, mountains and skyline fall inside picture 1's frame and where, and which fall outside it. Write plain sentences, 220 to 380 words, no headings, no lists, no markdown. Output only that text.")



MEMORY_SYSTEM = ("You study a finished render of any kind of scene (a building, interior, landscape, set or designed environment) and write down its SCENE MEMORY, so the same scene can later be redrawn from any other camera angle with everything in the same place. "
                 "First fix the scene's own frame: name its main structure's sides and corners, or its fixed landmarks, from what is visible (for example 'the entrance side', 'the far end', 'front-left corner as seen in this picture', 'the side with the large sliding doors'). "
                 "Then list EVERY individual tree, plant, shrub group, hedge, flower bed, lawn or ground-cover area, path, paving, water, rock, wall, fence, vehicle, prop, piece of furniture, character and effect. For each give a number, what it is (species, kind or material), its size "
                 "relative to the main structure, its fullness and density, and its position anchored to the scene frame: which side or corner, how far from the structure in wall-widths or metres, and what it stands next to. Never group things as 'some planting': count and place them. "
                 "Then add a MATERIALS section of numbered lines: every wall finish, cladding, stone, brick, roof, paving, timber, metal and glazing, with its exact type, colour, coursing and block size, joint width, grain and finish, and where it is used. Also note the sky or backdrop, time of day, light direction and the main materials and colours. Plain numbered lines, no headings, no markdown, 200 to 500 words. Output only the memory.")


SITE_SYSTEM = ("You study the REAL LOCATION of a scene from site pictures (an aerial or satellite view, a terrain or 3D map capture, street views or photos of the surroundings) and write down its SITE MEMORY, "
               "so a render of the scene can later show the true surroundings from any camera angle. The LAST picture is the finished render of the main building or scene; the pictures before it are the site pictures. "
               "Use the finished render to find the main building in the site pictures and work out which way it faces. Write numbered lines covering: (1) how the building sits on its plot and which side faces which way (use the render's own sides, for example 'the entrance side faces the road'); "
               "(2) every neighbouring building, wall, road, driveway, boundary and large tree group visible in the site pictures, with its kind, size, distance and direction relative to the main building (for example 'a single-storey house about 25 m to the left of the entrance side, roof dark grey'); "
               "(3) the terrain and skyline: slope of the ground, hills or mountains with their direction from the building, how far away, how high they stand on the horizon and their shape and colour, and the water, fields or open land. "
               "Only state what the pictures actually show; if something is not visible say it is unknown. Plain numbered lines, no headings, no markdown, 200 to 450 words. Output only the memory.")

SITE_RULE = ("THE REAL SITE: the surroundings of this scene are known and listed in the site description below. Positions given as percentages across the frame are exact: put each hill, mountain and neighbouring building at that position. Show the real neighbouring buildings, roads, boundaries, hills and mountains exactly where it says they are, "
             "seen from the new camera angle, and do not invent buildings, hills or mountains that are not listed. What the site description says is outside the frame stays out of the frame. ")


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


PIN_SYSTEM = ("You place a finished scene onto a new camera angle. Picture 1 is a plain model view of the main structure from the NEW camera position, with no landscaping. The other picture(s) are the finished render of the same house from another angle. "
              "You are also given the SCENE MEMORY: the list of every planted item and surface of the finished scene, anchored to fixed parts of the main structure. Work out how the camera moved, then for EVERY item in the memory decide where it stands in picture 1. "
              "Use the main structure itself to anchor each position: the corner, wall, opening, driveway edge or step it is next to, and the ground plane in perspective (items further away are smaller and higher in the picture; the bottom edge of an item's box sits on the ground where it is rooted). "
              "Answer with ONLY a JSON object, no markdown, no commentary: "
              '{"camera": "one sentence on how the camera moved", "items": [{"id": 1, "name": "short name", "kind": "tree|shrub|hedge|bed|lawn|path|paving|vehicle|other", "visible": true, '
              '"box_2d": [ymin, xmin, ymax, xmax], "note": "species/material and size relative to the main structure"}], "unseen": "what the parts of picture 1 that the reference never showed should contain, continuing its style"}. '
              "box_2d uses whole numbers from 0 to 1000 across the picture (0,0 is the top-left). The box must enclose the whole item as it should appear in picture 1. If an item is out of frame or hidden behind the main structure, set visible to false and give box_2d [0,0,0,0]. "
              "Keep the same ids and order as the memory.")

SAM_PIN_SYSTEM = PIN_SYSTEM.replace("Keep the same ids and order as the memory.",
                                    "PLANTS: the trees, shrubs, hedges, planters, flower beds and lawn of the plan are EXACTLY the SAM 3 groups listed in the user text (T = tree, S = shrubs and hedges, L = lawn): one item per group, in that order, with ids 1, 2, 3 ... "
                                    "for them, name = the label and the kind (for example 'T1 tree', 'S2 shrubs', 'B1 planter', 'L1 lawn'), note = 'from T1' plus the species and real size, and box_2d = where that group stands in picture 1 (hidden if out of frame). "
                                    "Do NOT use the memory's own tree, shrub, hedge or lawn lines, and never add a plant that is not in the SAM list. After the plants you may add items for paths, paving, driveway, walls, fences and other surfaces from the memory, with the next ids.")

FIRST_SYSTEM = ("You place a finished scene onto a new camera angle, in one go. Picture 1 is a plain model view of a scene (a building, interior, landscape, set or any designed environment) from the NEW camera position, with no landscaping. The other picture(s) are the finished render of the same house from another angle. "
                "Step 1: write the SCENE MEMORY of the finished render(s). Fix the scene's own frame (name its sides and corners from what is visible), then list EVERY plant, tree, hedge, shrub group, bed, lawn, path, paving, driveway, wall, fence, vehicle and outdoor item "
                "as numbered lines: what it is, its size relative to the main structure, and its position anchored to the scene frame (which side or corner, how far from the wall, what it stands next to); add sky, time of day, light and the main materials, 150 to 400 words in all. "
                "Step 2: using that memory, work out how the camera moved and decide where every item stands in picture 1, anchored to the main structure's corners, walls and the ground in perspective (items further away are smaller and higher up; the bottom edge of an item's box sits on the ground where it is rooted). "
                "Answer with ONLY a JSON object, no markdown, no commentary: "
                '{"memory": "the numbered scene memory as one string", "camera": "one sentence on how the camera moved", "items": [{"id": 1, "name": "short name", "kind": "tree|shrub|hedge|bed|lawn|path|paving|vehicle|other", "visible": true, '
                '"box_2d": [ymin, xmin, ymax, xmax], "note": "species/material and size relative to the main structure"}], "unseen": "what the parts of picture 1 that the reference never showed should contain, continuing its style"}. '
                "box_2d uses whole numbers from 0 to 1000 across picture 1 (0,0 is the top-left) and must enclose the whole item as it should appear there. If an item is out of frame or hidden behind the main structure, set visible to false and box_2d to [0,0,0,0]. "
                "Number the items exactly as in your memory.")

KIND_COLOUR = {"tree": "#2f9e44", "shrub": "#74b816", "hedge": "#099268", "bed": "#e8590c", "lawn": "#37b24d", "path": "#868e96", "paving": "#868e96", "vehicle": "#1c7ed6", "other": "#be4bdb",
               "seat": "#1c7ed6", "table": "#f08c00", "light": "#fab005", "curtain": "#ae3ec9", "rug": "#37b24d", "cabinet": "#e03131", "decor": "#0c8599", "floor": "#868e96", "wall": "#868e96"}
GROUND = ("lawn", "path", "paving", "rug", "floor")

PIN_PREAMBLE = ("Picture 1 is the NEW CAMERA ANGLE of a scene, with a PLANTING PLAN drawn on it: numbered, coloured boxes show exactly where every planted item and surface must be. "
                "Keep picture 1's scene geometry, proportions, openings, roofs, camera position and framing exactly. The other picture(s) are the FINISHED REFERENCE render of the same place from a different camera position: "
                "copy its materials, colours, sky, time of day and lighting, and the look, species and size of every plant. "
                "For every numbered box, draw that item inside its box, filling the box, with its base on the ground at the bottom edge of the box (lawn, path and paving boxes are areas to cover with that surface). "
                "Do not move, resize, add or remove items, and do not put planting anywhere the plan has no box, except continuing the same ground and lawn style. "
                "Keep the same richness and density as the reference: do not thin out or tidy the landscaping or set dressing. "
                "MATERIALS: picture 1's textures are only placeholders. Rebuild every stone, brick, render, timber, roof and paving surface with the reference's REAL material (same type, colour, coursing, block size, joints and finish, at real scale); never just recolour or tint the capture's texture. "
                "NEVER draw the boxes, numbers, outlines or labels themselves. Keep the reference's rendering style.")


def small(png, edge=1024):
    """The picture sent to the vision steps: at most 1024 px on its long side. The model is paid by picture size, and boxes are returned as 0..1000 anyway."""
    img = QImage.fromData(png)
    if img.isNull() or max(img.width(), img.height()) <= edge:
        return png
    img = img.scaled(edge, edge, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba)


def ask(key, system, user, max_tokens, pngs, low=True):
    """One vision call, at low thinking by default (cheap); low=False asks with the model's normal thinking, which looks harder at the pictures. Asks again without the setting if the model refuses it."""
    if not low:
        return cloud_llm._ask_comfy(key, _PLAN["model"], system, user, max_tokens, 0.3, pngs, "") or ""
    try:
        return cloud_llm._ask_comfy(key, _PLAN["model"], system, user, max_tokens, 0.2, pngs, "low") or ""
    except RuntimeError as ex:
        if any(w in str(ex).lower() for w in ("effort", "reasoning", "thinking", "output_config", "rejected", "level")):
            return cloud_llm._ask_comfy(key, _PLAN["model"], system, user, max_tokens, 0.2, pngs, "") or ""
        raise


WORDS_PREAMBLE = ("Picture 1 is the NEW CAMERA ANGLE of a scene, with a PLANTING PLAN drawn on it: numbered, coloured boxes show exactly where every planted item and surface must be. "
                  "Draw THIS view and no other: the camera position, framing, structure shapes, walls, roof and openings of picture 1 are exact and must not change. "
                  "Make it a finished, photorealistic photograph of the place described below. For every numbered box, draw that item inside its box, filling the box, with its base on the ground at the bottom edge of the box "
                  "(lawn, path and paving boxes are areas to cover with that surface). Do not move, resize, add or remove items, and put no planting where the plan has no box, except continuing the same ground and lawn. "
                  "MATERIALS: picture 1's textures are only placeholders. Rebuild every stone, brick, render, timber, roof and paving surface with the reference's REAL material (same type, colour, coursing, block size, joints and finish, at real scale); never just recolour or tint the capture's texture. "
                "NEVER draw the boxes, numbers, outlines or labels themselves.")


def parse_pins(text):
    """The JSON the pinning step returns -> (camera sentence, items with boxes in 0..1, unseen text). Tolerates code fences and stray text; returns None when nothing usable."""
    if not text:
        return None
    m = re.search(r"\{.*\}", text, re.S)
    try:
        d = json.loads(m.group(0)) if m else None
    except Exception:
        return None
    if not isinstance(d, dict) or not isinstance(d.get("items"), list):
        return None
    items = []
    for i, it in enumerate(d["items"]):
        try:
            b = [float(x) / 1000.0 for x in it.get("box_2d", [])]
            vis = bool(it.get("visible", True)) and len(b) == 4 and b[2] > b[0] and b[3] > b[1]
            items.append(dict(id=int(it.get("id", i + 1)), name=str(it.get("name", "item"))[:40], kind=str(it.get("kind", "other")), visible=vis,
                              box=[min(1.0, max(0.0, x)) for x in b] if vis else None, note=str(it.get("note", ""))[:160]))
        except Exception:
            continue
    return (str(d.get("camera", ""))[:240], items, str(d.get("unseen", ""))[:400]) if items else None


def memory_of(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        v = json.loads(m.group(0)).get("memory", "") if m else ""
    except Exception:
        return ""
    return v.strip() if isinstance(v, str) else ""


def draw_pins(src_png, items):
    """The new capture with the planting plan drawn on it (translucent boxes, a number tag on each). Returns PNG bytes."""
    img = QImage.fromData(src_png).convertToFormat(QImage.Format.Format_ARGB32)
    W, H = img.width(), img.height()
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    f = QFont()
    f.setPixelSize(max(16, int(H / 38)))
    f.setBold(True)
    p.setFont(f)
    for it in items:
        if not it["visible"]:
            continue
        y0, x0, y1, x1 = it["box"]
        r = QRectF(x0 * W, y0 * H, (x1 - x0) * W, (y1 - y0) * H)
        col = QColor(KIND_COLOUR.get(it["kind"], KIND_COLOUR["other"]))
        fill = QColor(col)
        fill.setAlpha(55)
        pen = QPen(col, max(3, W // 400))
        if it["kind"] in GROUND:
            pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.setBrush(fill)
        p.drawRect(r)
        tag = "%d %s" % (it["id"], it["name"])
        tw = p.fontMetrics().horizontalAdvance(tag) + 14
        th = p.fontMetrics().height() + 4
        chip = QRectF(r.left(), max(0.0, r.top() - th) if r.top() > th else r.top(), tw, th)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(col)
        p.drawRect(chip)
        p.setPen(QColor("white"))
        p.drawText(chip, Qt.AlignmentFlag.AlignCenter, tag)
    p.end()
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    return bytes(ba)


SHEET_RULE = ("PICTURE_N IS THE PLANT SHEET: the exact plants cut out of the finished render, each with a label (T = tree, S = shrubs and hedges, B = planter or flower bed, L = lawn). Wherever the plan has a tree, shrub or hedge, draw exactly the plant from the sheet "
              "that the item's note names (or, if it names none, the sheet plant of the same kind and nearest size): the same species, leaf shape, colour, trunk, density and growth habit, scaled to its box. Never invent a different species or a generic bush. Every lawn or grass area of the plan is covered with exactly the grass shown in the L tiles: the same green, blade length, density, mowing pattern and patchiness, never a different or generic lawn. "
              "Every planter or flower bed box is drawn as exactly the bed of its B tile: the same shape, stone edging, soil and plants. The sheet is a reference only: never draw its grey background, its labels or its cut-out edges.")


def reconcile_sam(pins, inv):
    """Makes the plan carry every SAM 3 group: a group the planner left out is added as a hidden item ("not placed: add its box"), so nothing from the finished view is lost silently."""
    camera, items, unseen = pins
    labels = node_sets.inventory_labels(inv)
    have = " ".join((it["name"] + " " + it.get("note", "")) for it in items).upper()
    nid = max([it["id"] for it in items] + [0]) + 1
    kinds = node_sets.reconcile_kinds()
    for lb in labels:
        if re.search(r"\b%s\b" % lb, have):
            continue
        k, w = kinds.get(lb[0], ("other", "items"))
        w = w.split(" or ")[0].split(" and ")[0]
        w = w[:-1] if w.endswith("trees") else w
        items.append(dict(id=nid, name="%s %s" % (lb, w), kind=k, visible=False, box=None, note="from %s: the planner did not place it. Show it and draw its box if it is in this view." % lb))
        nid += 1
    return camera, items, unseen


def pin_prompt(camera, items, unseen, extra="", memory="", with_picture=False):
    legend = "; ".join("%d = %s (%s)" % (it["id"], it["name"], it["note"] or it["kind"]) for it in items if it["visible"])
    hidden = ", ".join("%d %s" % (it["id"], it["name"]) for it in items if not it["visible"])
    head = PIN_PREAMBLE + " IMPORTANT: do not copy the reference's camera angle or composition; the angle is that of picture 1 only." if with_picture else WORDS_PREAMBLE
    look = "" if with_picture or not memory else "\nTHE PLACE TO MATCH (materials, colours, sky, light and every planted item, as built in the finished version): " + memory[:2500]
    return (head + look + (" Camera: " + camera if camera else "") + (" The plan: " + legend + "." if legend else "")
            + (" Out of frame or hidden in this view, so do not draw them: " + hidden + "." if hidden else "")
            + (" Unseen surroundings: " + unseen if unseen else "") + ("\n" + USER_RULE + extra if extra else ""))


def pins_dir():
    import mot_studio_render as M
    d = os.path.join(M.DATA_DIR, "pins")
    os.makedirs(d, exist_ok=True)
    return d


def site_nodes(c, g):
    """The pictures connected to this card that are marked as Site context (aerial, terrain or street pictures of the real location)."""
    return [n for n in c.inputs_of(g) if n.out_type == "image" and getattr(n, "site", False) and not getattr(n, "depth", False) and getattr(n, "path", "") and os.path.exists(n.path)]


def depth_nodes(c, g):
    """The depth map(s) of the new angle connected to this card (made by the Site viewer from the same camera)."""
    return [n for n in c.inputs_of(g) if n.out_type == "image" and getattr(n, "depth", False) and getattr(n, "path", "") and os.path.exists(n.path)]


DEPTH_RULE = ("THE SECOND PICTURE IS THE DEPTH MAP OF PICTURE 1, made from the same 3D model and camera: white is NEAR, black is FAR, sky is black. It is not a reference and its look must never appear in the result. "
              "Use it to get the depth order exactly right: a surface that is nearer hides everything behind it. A wall, fence, gate, pillar, building or hill in front of something stays SOLID and opaque, and nothing behind it may be drawn through it, over it or around it, "
              "so never show interior rooms, windows, balconies or garden through a wall, and never invent openings, doors or gaps in a nearer surface. Objects keep the relative distances and sizes the depth map gives them. ")


USER_RULE = ("THE USER ASKS FOR THE FOLLOWING TO BE INCLUDED. Follow it exactly, it is part of the picture and overrides the reference wherever they differ (but never move or reshape anything that picture 1 fixes). If it names mountains, hills, buildings, plants or any other feature, draw exactly that, inside the outline, position and size that picture 1 gives that part of the view: ")


def add_site_depth(c, g, path, title, also=()):
    """Adds the depth map picture, connected to the Match angle card when there is one; an older depth map on that card is disconnected."""
    from PySide6.QtCore import QPointF
    if g is not None:
        for x in list(c.wires):
            if x.dst is g and getattr(x.src, "depth", False):
                c.wires.remove(x)
                c.scene().removeItem(x)
    pos = QPointF(g.pos().x() - 380, g.pos().y() + 640) if g is not None else c._view_center()
    n = c.add_image(path, pos, None, title)
    if n is None:
        return None
    n.site = True
    n.depth = True
    for t in ([g] if g is not None else []) + list(also):
        c.connect_nodes(n, t)
    c.touch()
    c.refresh_costs()
    return n


def roles(c, g):
    """(references, new_angle) among the pictures connected to this card. A picture made by a generator counts as the reference, a captured or loaded one as the new angle; "Swap" reverses them."""
    ins = [n for n in c.inputs_of(g) if n.out_type == "image" and getattr(n, "path", "") and os.path.exists(n.path) and not getattr(n, "site", False)]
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
        self.prompt.setPlaceholderText("Optional: anything the picture must include or change (for example: the Swartberg mountains in the background, keep the lawn lighter).")
        self.swap_btn = QPushButton("Swap")
        self.swap_btn.setToolTip("Swap which picture is the finished reference and which is the new angle.")
        self.swap_btn.clicked.connect(self._swap)
        self.row.insertWidget(0, self.swap_btn)
        self.site_btn = QPushButton("Site...")
        self.site_btn.setToolTip("Make a site guide from a real location: the real mountains and neighbouring buildings, worked out for this camera angle from open map data. "
                                 "You can also right-click any picture > Use as Site context to give an aerial or street picture instead.")
        self.site_btn.clicked.connect(lambda: site_dialog(self.canvas, self))
        self.row.insertWidget(1, self.site_btn)
        import angle_check
        self.check_btn = QPushButton("Check angle")
        self.check_btn.setToolTip("Local preview and repair mask from up to five connected references. No credits.")
        self.check_btn.clicked.connect(lambda: angle_check.check_card(self))
        self.row.addWidget(self.check_btn)
        import object_lock
        self.object_locks = []
        self.lock_btn = QPushButton("Object Lock")
        self.lock_btn.setToolTip("Outline an object on a calibrated reference to prioritise its visible surfaces.")
        self.lock_btn.clicked.connect(lambda: object_lock.edit(self))
        self.row.addWidget(self.lock_btn)
        self.row2 = QHBoxLayout()
        self.plan_btn = QCheckBox("Plan first")
        self.plan_btn.setChecked(True)
        self.plan_btn.setToolTip("On: it shows you the planting plan before it makes the picture, so you only spend the picture's credits when the plan looks right. Off: it goes straight on.")
        self.plan_btn.toggled.connect(lambda _=False: self.canvas.touch())
        self.row2.addWidget(self.plan_btn)
        self.pic_btn = QCheckBox("Reference picture")
        self.pic_btn.setChecked(True)
        self.pic_btn.setToolTip("On: the finished view is sent as a picture too, which matches the look most closely. Off (cheaper and faster): it is described in words and only your new capture is sent; "
                                "this follows the new angle strictly, but the look can differ more.")
        self.pic_btn.toggled.connect(lambda _=False: self.canvas.touch())
        self.row2.addWidget(self.pic_btn)
        self.boxes_btn = QCheckBox("Planting boxes")
        self.boxes_btn.setChecked(False)
        self.boxes_btn.setToolTip("Off (the method that worked best so far): your new capture and the finished view go to the image model with a written description of where every plant goes. "
                                  "On (experimental): numbered boxes showing where each plant stands are also drawn onto your capture.")
        self.boxes_btn.toggled.connect(lambda _=False: self.canvas.touch())
        self.row2.addWidget(self.boxes_btn)
        self.sam_btn = QCheckBox("SAM 3 plants")
        self.sam_btn.setChecked(False)
        self.sam_btn.setToolTip("With the planting boxes: SAM 3 (on this computer, no credits) cuts the exact outlines of the trees, shrubs and lawn in the finished view, and the assistant gets that tinted copy "
                                "(green trees, yellow shrubs and hedges, blue lawn) so the boxes start from the real size and count of each plant. Needs the SAM 3 file; takes a minute the first time.")
        self.sam_btn.toggled.connect(lambda _=False: self.canvas.touch())
        self.row2.addWidget(self.sam_btn)
        self.sam_set = QComboBox()
        for k_ in node_sets.ORDER:
            self.sam_set.addItem(node_sets.SETS[k_]["title"])
        self.sam_set.setToolTip("What the boxes and SAM 3 are about: Garden plants (trees, shrubs, planters, lawn) or Interior furniture (chairs and sofas, tables, lights, curtains, rugs, cabinets, wall art). "
                                "With Interior, the plan, the exact furniture sheet, the check and the fixes all use furniture instead of plants.")
        self.sam_set.currentIndexChanged.connect(lambda _=0: self.canvas.touch())
        self.row2.addWidget(self.sam_set)
        self.planner = QComboBox()
        for lab, _m, _c in PLANNERS:
            self.planner.addItem(lab)
        self.planner.setToolTip("The assistant that reads the pictures and plans where everything goes (not the model that draws the final picture):\n" + "\n".join("%s: %s" % (l, c) for l, _m, c in PLANNERS) +
                                "\nThe better the planner, the better the boxes; the cost is small next to the picture itself.")
        self.planner.currentIndexChanged.connect(lambda _=0: self.canvas.touch())
        self.row2.addWidget(self.planner)
        self.quick_btn = QCheckBox("Quick")
        self.quick_btn.setChecked(False)
        self.quick_btn.setToolTip("Skips the two reading steps (the finished view's memory and the written plan for this angle) and sends the pictures and rules straight to the image model: about a minute faster and fewer credits, "
                                  "with less guidance about where each plant goes. The site rules, depth map and your own text still apply.")
        self.quick_btn.toggled.connect(lambda _=False: self.canvas.touch())
        self.row2.addWidget(self.quick_btn)
        self.boxes_btn.toggled.connect(lambda _=False: self._sync_boxes())
        self._sync_boxes()

    def _sync_boxes(self):
        """The finished view is always sent in the normal method (it is where the real textures come from); the two extra tick boxes only mean something with the planting boxes."""
        on = self.boxes_btn.isChecked()
        self.plan_btn.setEnabled(on)
        self.pic_btn.setEnabled(on)
        self.sam_btn.setEnabled(on)
        self.sam_set.setEnabled(on)
        if not on:
            self.pic_btn.blockSignals(True)
            self.pic_btn.setChecked(True)
            self.pic_btn.blockSignals(False)
        self.row2.addStretch(1)
        self.extra_tip = "The planting-plan step before the picture costs a little extra (about 1 to 2 credits), not included above."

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
            ns = len(site_nodes(self.canvas, self))
            self.status.setText("Reference: %s  ·  New angle: %s" % (", ".join(r.title for r in refs), new.title) + ("  ·  Site: %d picture%s" % (ns, "" if ns == 1 else "s") if ns else ""))

    def extra_json(self):
        return dict(object_locks=self.object_locks, prompt=self.prompt.toPlainText(), model=self.model.currentText(), swapped=self.swapped, plan_first=self.plan_btn.isChecked(), ref_pic=self.pic_btn.isChecked(), boxes=self.boxes_btn.isChecked(), sam=self.sam_btn.isChecked(), sam_set=self.sam_set.currentIndex(), planner=self.planner.currentIndex(), iopts=self.image_opts(), site_params=dict(getattr(self, "site_params", {}) or {}), quick=self.quick_btn.isChecked())

    def load_extra(self, d):
        self.prompt.setPlainText(d.get("prompt", ""))
        self.object_locks = list(d.get("object_locks") or [])
        if self.object_locks:
            self.lock_btn.setText(f"Object Lock ({len(self.object_locks)})")
        self.swapped = bool(d.get("swapped", False))
        self.plan_btn.setChecked(bool(d.get("plan_first", True)))
        self.pic_btn.setChecked(bool(d.get("ref_pic", True)))
        self.boxes_btn.setChecked(bool(d.get("boxes", False)))
        self.quick_btn.setChecked(bool(d.get("quick", False)))
        self.sam_btn.setChecked(bool(d.get("sam", False)))
        self.sam_set.setCurrentIndex(max(0, min(len(node_sets.ORDER) - 1, int(d.get("sam_set", 0) or 0))))
        self.planner.setCurrentIndex(max(0, min(len(PLANNERS) - 1, int(d.get("planner", 0) or 0))))
        self.site_params = dict(d.get("site_params") or {})
        self._sync_boxes()
        self.fill_models(self.canvas.win.model_names(), d.get("model", ""))
        if d.get("iopts"):
            self.sync_image_opts(d["iopts"])

    def fill_models(self, names, keep=""):
        usable = [n for n in names if n in cloud_client.MODELS and "text only" not in n]          # several pictures go in: cloud models that take them
        pick = keep if keep in usable else next((n for p in PREFERRED for n in usable if n.startswith(p)), "")
        GenNode.fill_models(self, usable or names, pick)


def fallback_prompt(extra=""):
    return PREAMBLE + ("\n" + USER_RULE + extra if extra else "")


SITEVIEW_RULE = ("PICTURE 1 COMES FROM A 3D SITE MODEL, and it is the AUTHORITY for the layout. Its camera, framing, the position, size and angle of the main building in the frame, the ground, and every neighbouring building are exact. "
                 "The plain grey or flat-coloured blocks, boxes and walls around the main building are the REAL NEIGHBOURING BUILDINGS and boundary walls: turn each into a finished, realistic building (roof, walls, windows, doors, in the local architectural style and the same weathered finish family as the main building) at EXACTLY the place, size, height and orientation it has in picture 1. "
                 "Never delete, move, merge or leave them as grey blocks, and add none that are not there. The flat model ground becomes real ground (lawn, paving, soil, road) following picture 1's layout, and the hills drawn in the background stay where they are. "
                 "Where the finished reference shows something at a different place, size or angle than picture 1 (the house position, how much ground is visible, the gate, wall, fence, paving and neighbours), follow picture 1 and use the reference ONLY for materials, colours, planting style, sky and light. ")


LOOKBOARD_RULE = ("THE OTHER PICTURE IS A LOOK BOARD, NOT A VIEW: it is a mosaic of small patches cut from the finished reference render and shuffled, so it has no layout, no camera angle and no composition to copy. "
                  "Take from it ONLY the real materials (stone, brick, render, roofing, timber, paving, grass), the colours, the planting species and style, the sky and the light and atmosphere. Never reproduce its patches, grid lines, gaps or arrangement. "
                  "Where picture 1 shows hills or mountains in the background, draw THOSE hills with the shape, size and position they have in picture 1, not any seen in the look board. ")


def background_rule(png):
    """The skyline of a site view measured from its pixels (where the sky ends at each step across the frame), as a fixed rule the generated picture must keep."""
    try:
        im = QImage.fromData(png).convertToFormat(QImage.Format.Format_RGB32)
    except Exception:
        return ""
    W, H = im.width(), im.height()
    if W < 50 or H < 50:
        return ""
    cols = []
    for k in range(0, 101, 6):
        x = min(W - 1, int(W * k / 100.0))
        prev = im.pixelColor(x, 0)
        top = None
        for y in range(1, int(H * 0.85)):
            c = im.pixelColor(x, y)
            if abs(c.red() - prev.red()) + abs(c.green() - prev.green()) + abs(c.blue() - prev.blue()) >= 22:
                top = y
                break
            prev = c
        if top is not None:
            cols.append("%d%%: %d%%" % (k, round(100.0 * top / H)))
    if len(cols) < 6:
        return ""
    return ("BACKGROUND IS FIXED. In picture 1 the sky ends (the top of the hills, mountains and any big buildings or the roof in front) at these heights, measured from the TOP of the frame, at each percentage across the width: " + ", ".join(cols) + ". "
            "Draw the hills and mountains behind the house with exactly this skyline: the same ridge shapes, the same heights and the same positions, including every lighter, more distant range drawn behind the nearer grey hills. "
            "Never add taller or more dramatic peaks, never move a ridge, never copy mountains from the finished reference picture. You may give them real rock, vegetation and atmospheric blue haze, but their outline stays as in picture 1. ")


def look_board(paths, seed, out_dir, skip_rows=()):
    """A mosaic of shuffled patches cut from the reference picture(s): the materials, colours and planting stay, the composition cannot be copied. Returns the file path."""
    cells = []
    for p in paths[:2]:
        im = QImage(p)
        if im.isNull():
            continue
        w, h = im.width(), im.height()
        for r in range(4):
            for k in range(6):
                if skip_rows and r in skip_rows:
                    continue
                cells.append(im.copy(k * w // 6, r * h // 4, w // 6, h // 4))
    if not cells:
        return ""
    order = sorted(range(len(cells)), key=lambda i: hashlib.sha1((seed + str(i)).encode()).hexdigest())[:18]
    cw, ch, gap = 170, 128, 8
    cols = 6
    rows = (len(order) + cols - 1) // cols
    out = QImage(cols * cw + (cols + 1) * gap, rows * ch + (rows + 1) * gap, QImage.Format.Format_RGB32)
    out.fill(QColor(120, 120, 120))
    pt = QPainter(out)
    for n, i in enumerate(order):
        c = cells[i].scaled(cw, ch, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
        x, y = gap + (n % cols) * (cw + gap), gap + (n // cols) * (ch + gap)
        pt.drawImage(x, y, c, (c.width() - cw) // 2, (c.height() - ch) // 2, cw, ch)
    pt.end()
    os.makedirs(out_dir, exist_ok=True)
    fp = os.path.join(out_dir, "lookboard_%s.png" % hashlib.sha1(seed.encode()).hexdigest()[:12])
    out.save(fp, "PNG")
    return fp


def is_site_view(n):
    return os.path.basename(getattr(n, "path", "") or "").lower().startswith("site_view_")


NOTES_SYSTEM = ("You read the hand-made MARKUPS on a picture of a scene: coloured outlines, boxes, arrows, circles, lines and written labels or notes that someone drew on top of it to give instructions. "
                "Find every markup and every written label. For each one give: the label text copied exactly as written (keep its language), where in the picture it sits (left, centre, right, foreground, background, beside which structure), "
                "what it points at or outlines, and what it asks for (for example a feature to keep clear, a thing to add, change, move or remove). If a label is hard to read, give your best reading and say so. "
                "Ignore the plain scene itself and any printed scale, title or watermark. Write plain sentences, no headings, no markdown, at most 200 words. If the picture has no markups or notes at all, answer exactly NONE.")
NOTES_RULE = ("THE NEW VIEW (picture 1) CARRIES THE USER'S MARKUPS. Treat the following notes as instructions from the user: follow them, in the places they mark. "
              "Never draw the markup lines, boxes, arrows or label text themselves in the finished picture; the picture must look like a clean photograph. NOTES: ")


def has_markup(png):
    """True when the picture carries markup-coloured strokes (strong red, or a saturated yellow/blue/green label colour used on lines): a cheap test, so the notes are only read when there is something to read."""
    try:
        from PySide6.QtGui import QImage
        im = QImage.fromData(png)
        if im.isNull():
            return False
        im = im.scaled(480, 480, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation).convertToFormat(QImage.Format.Format_RGB32)
        hit = 0
        for y in range(im.height()):
            for x in range(im.width()):
                v = im.pixel(x, y)
                r, g_, b = (v >> 16) & 255, (v >> 8) & 255, v & 255
                if r > 200 and g_ < 70 and b < 70:
                    hit += 1
        return hit >= max(12, im.width() * im.height() // 4000)
    except Exception:
        return False


def read_markups(key, png):
    """The written notes on the new view (cached per picture); '' when there are none."""
    ck = "notes:" + hashlib.sha1(png).hexdigest()[:16]
    t = load_memory(ck)
    if t:
        return "" if t.strip().upper().startswith("NONE") else t.strip()
    try:
        t = (ask(key, NOTES_SYSTEM, "Read every markup and label on this picture.", 3000, [small(png, 1800)], low=False) or "").strip()
    except RuntimeError:
        return ""
    if t:
        save_memory(ck, t)
    return "" if t.upper().startswith("NONE") else t


_SAM_CACHE = {}
SAM_PLANTS = (("trees", (80, 220, 80)), ("shrubs and hedges", (240, 220, 40)), ("planter or flower bed", (255, 140, 40)), ("lawn and grass", (60, 140, 255)))
SAM_COLOURS = {"trees": "green", "shrubs and hedges": "yellow", "planter or flower bed": "orange", "lawn and grass": "blue"}


SAM_TAGS = {"trees": "T", "shrubs and hedges": "S", "planter or flower bed": "B", "lawn and grass": "L"}


def pos_words(box):
    cx = (box[0] + box[2]) / 2.0
    return "far left" if cx < 0.2 else "left" if cx < 0.4 else "centre" if cx < 0.6 else "right" if cx < 0.8 else "far right"


def sam_plants(c, ref_path, prog, folder):
    """The finished view with its plants (or, with the Interior set, its furniture) outlined exactly by SAM 3: trees green, shrubs and hedges yellow, lawn blue, every group numbered.
    Returns (png bytes, [what was found], inventory text) or (None, [], "")."""
    import node_sam
    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    S = node_sets.active()
    try:
        ck = (ref_path, os.path.getmtime(ref_path), S["key"])
    except OSError:
        ck = None
    if ck and ck in _SAM_CACHE:
        return _SAM_CACHE[ck]
    img = QImage(ref_path).convertToFormat(QImage.Format.Format_RGB32)
    if img.isNull():
        return None, [], "", None
    found, lines, labels, cuts = [], [], [], []
    orig = QImage(img)
    gt = node_sets.ground_tags(S)
    for words, rgb, tag, _kd, _cn, _gr in S["kinds"]:
        if c._stopped:
            break
        try:
            mp, share = node_sam.sam_mask(c, ref_path, words, prog, folder)
        except RuntimeError as ex:
            if "did not find" in str(ex):
                continue                                 # that kind is not in this picture
            raise
        m = QImage(mp)
        img = node_sam.tint(img, m, rgb, 0.5)
        found.append(words)
        parts = []
        for i, gd in enumerate(node_sam.groups(m), 1):
            x0, y0, x1, y1 = gd["box"]
            nm = "%s%d" % (tag, i)
            labels.append((nm, gd["cx"], gd["cy"]))
            if tag not in gt or i <= 2:                    # every tree, shrub and piece of furniture, and the two biggest lawn or rug areas
                cuts.append((nm, m, gd["box"]))
            parts.append("%s: %s, spans %d%% of the picture width and %d%% of its height, left edge at %d%%, top at %d%%, covers %.1f%% of the picture" % (nm, pos_words(gd["box"]), round((x1 - x0) * 100), round((y1 - y0) * 100), round(x0 * 100), round(y0 * 100), gd["share"] * 100))
        if parts:
            lines.append("%s (%d groups): %s" % (words.upper(), len(parts), "; ".join(parts)))
    if not found:
        return None, [], "", None
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    f = QFont("Arial")
    f.setBold(True)
    f.setPixelSize(max(14, int(img.width() / 70)))
    p.setFont(f)
    fm = p.fontMetrics()
    for nm, cx, cy in labels:
        x, y = cx * img.width(), cy * img.height()
        wd, ht = fm.horizontalAdvance(nm) + 10, fm.height() + 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(0, 0, 0, 170))
        p.drawRoundedRect(int(x - wd / 2), int(y - ht / 2), wd, ht, 4, 4)
        p.setPen(QColor(255, 255, 255))
        p.drawText(int(x - wd / 2), int(y - ht / 2), wd, ht, int(Qt.AlignmentFlag.AlignCenter), nm)
    p.end()
    from node_canvas import _png
    cuts = [x for x in cuts if x[0][:1] not in gt][:S.get("sheet_max", 10)] + [x for x in cuts if x[0][:1] in gt]
    sheet = node_sam.plant_sheet(orig, cuts)
    res = (_png(img), found, "\n".join(lines), _png(sheet) if sheet is not None else None)
    if ck:
        _SAM_CACHE[ck] = res
    return res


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
    siteview = is_site_view(new)
    if siteview:
        user += " NOTE: picture 1 is a 3D site model view. The plain blocks around the main building are real neighbouring buildings; say where each now falls in the frame and how it must be built as a real building of the local style, exactly where it stands in picture 1."
    bg_rule = background_rule(pngs[0]) if siteview else ""
    depth_pics = depth_nodes(c, g)[-1:] if siteview else []
    mkey = memory_key([r.path for r in refs])
    memory = load_memory(mkey)
    ref_pngs = pngs[1:]
    new_png = pngs[0]
    depth_png = c._png_of(depth_pics[0].path)[0] if depth_pics else None
    g.check_problems = None
    g.set_busy(True, "Comparing the two views..." if memory else "Remembering the finished view...")
    g.used = None

    boxes = g.boxes_btn.isChecked()
    _PLAN["model"] = PLANNERS[max(0, g.planner.currentIndex())][1]
    SX = node_sets.use(node_sets.ORDER[max(0, g.sam_set.currentIndex())])
    sam_on = g.sam_btn.isChecked()
    quick = g.quick_btn.isChecked() and not boxes
    sites = site_nodes(c, g)
    fact_nodes = [n for n in sites if getattr(n, "site_facts", "")]
    site_facts = fact_nodes[-1].site_facts if fact_nodes else ""            # the newest site guide: exact map facts for one camera angle
    sites = [n for n in sites if not getattr(n, "site_facts", "")]           # a guide's own picture is not read by the vision step: its facts are exact
    site_pngs = [c._png_of(n.path)[0] for n in sites[:4]]
    skey = "site:" + hashlib.sha1(b"".join(site_pngs) + (pngs[1] if len(pngs) > 1 else b"")).hexdigest()[:16] if site_pngs else ""
    site_hold = {"mem": ""}

    notes_hold = {"t": ""}
    sam_hold = {"path": "", "found": [], "err": "", "sheet": "", "depth": ""}

    target_path = new.path
    sources = [r.path for r in refs[:5]] if g.pic_btn.isChecked() and not getattr(new, "orig_path", "") else []
    projected = None
    locks = list(getattr(g,"object_locks",[]))
    lock_notes = []
    if locks and (not sources or not os.path.isfile(str(target_path)+".scene.npz")):
        c._finish(g,False,"Object Lock needs Reference picture enabled and an unmarked calibrated target.")
        return False

    def work(prog):
        nonlocal projected
        if sources and os.path.isfile(str(target_path)+".scene.npz") and (locks or not has_markup(new_png)):
            from angle_projection import angle_png
            projected = angle_png(target_path, new_png, sources, locks, lock_notes)
        mem = memory
        site_mem = ""
        if has_markup(new_png):
            prog("Reading the notes drawn on the new view...")
            notes_hold["t"] = read_markups(key, new_png)
        if site_pngs:
            site_mem = load_memory(skey)
            if not site_mem:
                prog("Reading the site pictures (neighbours, terrain, skyline)...")
                try:
                    site_mem = ask(key, SITE_SYSTEM, "The site pictures come first; the finished render of the building is the last picture.", 6000, [small(p, 1800) for p in site_pngs] + [small(pngs[1], 1800)], low=False).strip() if len(pngs) > 1 else ""
                except RuntimeError:
                    site_mem = ""
                if site_mem:
                    save_memory(skey, site_mem)
        if site_facts:
            site_mem = (site_mem + "\n" if site_mem else "") + site_facts
        site_hold["mem"] = site_mem
        user_ = user + (("\nMARKUPS DRAWN ON PICTURE 1 (instructions from the user; place and honour them, but they are not part of the scene and must not be drawn):\n" + notes_hold["t"]) if notes_hold["t"] else "") + ("\nSITE MEMORY (the real location: neighbours, roads, terrain, skyline; authoritative):\n" + site_mem if site_mem else "")
        sam_note = ""
        sam_png = None
        sam_inv = ""
        sam_sheet = None
        if boxes and sam_on and refs:
            prog("Outlining the %ss of the finished view with SAM 3..." % ("plant" if SX["key"] == "plants" else "furniture piece"))
            try:
                sam_png, got, sam_inv, sam_sheet = sam_plants(c, refs[0].path, prog, c.win.outputs_dir())
            except Exception as ex:                       # whatever went wrong, the plan goes on without SAM 3 and the reason stays on the card
                sam_png, got, sam_inv, sam_sheet = None, [], "", None
                sam_hold["err"] = "%s: %s" % (type(ex).__name__, str(ex)[:160])
                prog("SAM 3 did not run (%s). Going on without it." % sam_hold["err"][:90])
            if sam_png:
                try:
                    sp_ = os.path.join(c.win.outputs_dir(), "sam_plants_%s.png" % hashlib.sha1(sam_png).hexdigest()[:10])
                    if not os.path.exists(sp_):
                        open(sp_, "wb").write(sam_png)
                    sam_hold["path"], sam_hold["found"] = sp_, list(got)
                    if sam_sheet:
                        sh_ = os.path.join(c.win.outputs_dir(), "plant_sheet_%s.png" % hashlib.sha1(sam_sheet).hexdigest()[:10])
                        if not os.path.exists(sh_):
                            open(sh_, "wb").write(sam_sheet)
                        sam_hold["sheet"] = sh_
                except OSError:
                    pass
                prog("SAM 3 outlined: %s." % ", ".join(got))
                sam_note = ("\nThe LAST picture is the finished view with its %ss outlined exactly by SAM 3 (tinted: " % SX["item_word"] + ", ".join("%s %s" % (w_, node_sets.colour_of(w_, SX)) for w_ in got) +
                            "). Each group is numbered on it (%s). Use it for the true size, shape and count of each group; do not copy its tint. %s ITEMS: %s must be EXACTLY these groups, one item each, named with the label (for example '%s1 %s'), with the note 'from %s1' and the box where that group stands in picture 1; do not use the memory's own lines for them.\nSAM 3 INVENTORY OF THE FINISHED VIEW (exact, measured from the outlines; positions and sizes are as a share of the picture):\n" % (SX["legend"], SX["item_word"].upper(), SX["items_rule"], SX["kinds"][0][2], SX["kinds"][0][3], SX["kinds"][0][2]) + sam_inv +
                            "\nFor EVERY group listed, the plan must contain a matching item (or say it is out of frame in the new angle) with the same kind, a similar real-world size and count. Do not invent anything that is not in this list, and do not drop any.")
                user_ += sam_note
        small_pngs = [small(p, 1600) for p in pngs]          # the boxes method places things by position, so it gets bigger pictures than before (1024)
        if sam_png:
            small_pngs.append(small(sam_png, 1600))
        if boxes and depth_png:
            small_pngs.append(small(depth_png, 1600))
            user_ += ("\nPicture %d is the DEPTH MAP of picture 1 (made from the same 3D model and camera: white is near, black is far; it is not a reference). Use it to place every item: the bottom edge of an item's box sits on the ground at the depth the map shows there, "
                      "and its height and width follow that distance (an item twice as far is half the size). Nothing may stand in front of a nearer wall, fence or building that hides it: set such items to hidden." % len(small_pngs))
        if not boxes:
            small_pngs = list(pngs)       # the written method looks closely: bigger pictures and the model's normal thinking
        if not boxes and quick:
            return mem, None, "", ""                          # Quick: no reading steps, the pictures and rules go straight to the image model
        if not boxes:                                         # the written method: memory of the finished view, then a description of where everything goes in the new angle
            if not mem:
                prog("Remembering where everything stands in the finished view...")
                mem = ask(key, MEMORY_SYSTEM, "Write the scene memory of the finished view.", 6000, small_pngs[1:], low=False).strip()
            ck = "txt:" + hashlib.sha1(new_png + ((b"sam2" + sam_inv.encode("utf-8", "ignore")) if sam_png else b"") + SX["key"].encode() + mem.encode("utf-8", "ignore") + site_mem.encode("utf-8", "ignore")).hexdigest()[:16]
            text = load_memory(ck)
            if not text:
                prog("Working out where everything now falls...")
                text = ask(key, SYSTEM, user_ + ("\nSCENE MEMORY of the finished view (fixed and authoritative, the same for every angle):\n" + mem if mem else ""), 6000, small_pngs, low=False)
                if (text or "").strip():
                    save_memory(ck, text.strip())
            return mem, None, text, ck
        pk = "pin:" + hashlib.sha1(new_png + ((b"sam2" + sam_inv.encode("utf-8", "ignore")) if sam_png else b"") + SX["key"].encode() + mem.encode("utf-8", "ignore") + site_mem.encode("utf-8", "ignore")).hexdigest()[:16]
        cached = load_memory(pk) if mem else ""
        raw = cached
        if not raw:
            try:
                if mem:
                    prog("Pinpointing every plant on the new angle...")
                    raw = ask(key, node_sets.pin_system(PIN_SYSTEM, bool(sam_png), SX), user_ + "\nSCENE MEMORY (fixed and authoritative):\n" + mem, 3500, small_pngs, low=False)
                else:
                    prog("Remembering the finished view and pinpointing every plant...")      # one call, not two
                    raw = ask(key, node_sets.pin_system(FIRST_SYSTEM, False, SX), user_, 6000, small_pngs, low=False)
                    mem = memory_of(raw)
                    pk = "pin:" + hashlib.sha1(new_png + ((b"sam2" + sam_inv.encode("utf-8", "ignore")) if sam_png else b"") + SX["key"].encode() + mem.encode("utf-8", "ignore") + site_mem.encode("utf-8", "ignore")).hexdigest()[:16]
            except RuntimeError:
                raw = ""
        pins = parse_pins(raw)
        if pins and sam_png and sam_inv:
            pins = reconcile_sam(pins, sam_inv)
        if pins and boxes and depth_pics:
            try:
                import node_verify
                pins, dn = node_verify.depth_adjust(pins, depth_pics[0].path)
                sam_hold["depth"] = "; ".join(dn)
            except Exception:
                pass
        if not mem:                                           # the one-go answer carried no memory: write it on its own
            prog("Remembering where everything stands in the finished view...")
            mem = ask(key, MEMORY_SYSTEM, "Write the scene memory of the finished view.", 3500, small_pngs[1:]).strip()
            pk = "pin:" + hashlib.sha1(new_png + ((b"sam2" + sam_inv.encode("utf-8", "ignore")) if sam_png else b"") + SX["key"].encode() + mem.encode("utf-8", "ignore") + site_mem.encode("utf-8", "ignore")).hexdigest()[:16]
        if pins and not cached:
            save_memory(pk, raw)
        text = ""
        if not pins:                                         # the pins could not be read: fall back to a written description of where things go
            prog("Describing where everything goes...")
            u = user_ + ("\nSCENE MEMORY of the finished view (fixed and authoritative, the same for every angle):\n" + mem if mem else "")
            text = ask(key, SYSTEM, u, 3500, small_pngs)
        return mem, pins, text, pk

    th = _Work(work, c)
    th.progress.connect(g.status.setText)

    def fin(res, err, g=g):
        c._threads = [t for t in c._threads if t.isRunning()]
        c.add_used(g, getattr(th, "credits", None))
        if c._stopped:
            c._finish(g, False, "Stopped.")
            return
        mem, pins, text, pk = res if res and not err else ("", None, "", "")
        if sam_hold["err"]:
            g.status.setText("SAM 3 did not run: " + sam_hold["err"])
        elif sam_hold["depth"]:
            g.status.setText("Depth check: " + sam_hold["depth"] + ".")
        if sam_hold["path"] and os.path.exists(sam_hold["path"]):          # show what SAM 3 found: a picture next to the card (not wired in)
            have = [n for n in c.nodes if getattr(n, "path", "") == sam_hold["path"]]
            if not have:
                try:
                    c.add_image(sam_hold["path"], QPointF(g.pos().x(), g.pos().y() + g.h + 60))
                except Exception:
                    pass
            if sam_hold["sheet"] and os.path.exists(sam_hold["sheet"]) and not [n_ for n_ in c.nodes if getattr(n_, "path", "") == sam_hold["sheet"]]:
                try:
                    c.add_image(sam_hold["sheet"], QPointF(g.pos().x() + 420, g.pos().y() + g.h + 60))
                except Exception:
                    pass
            g.status.setText("SAM 3 outlined: %s. The pictures are below the card." % ", ".join(sam_hold["found"]) + ((" Depth check: " + sam_hold["depth"] + ".") if sam_hold["depth"] else ""))
        if mem and mem != memory:
            save_memory(mkey, mem)
        order = ordered
        board_refs = refs
        extra_eff = extra
        notes_txt = notes_hold["t"]
        if notes_txt:
            extra_eff = (extra + "\n" if extra else "") + "(Notes drawn on the new view) " + notes_txt
        if siteview and refs:                                         # the layout comes from the site view alone: the reference goes in as a shuffled look board, so it cannot be copied
            try:
                from node_media import _Pic as _P
                lb = look_board([r.path for r in refs], "|".join(r.path for r in refs), pins_dir(), skip_rows=(1,))
                if lb:
                    board_refs = [_P(lb)]
            except Exception:
                board_refs = refs
        looked = board_refs is not refs

        def start_angle(pictures, instructions, plan=None):
            if projected and g.pic_btn.isChecked():
                from node_media import _Pic
                data = draw_pins(projected, plan) if plan is not None else projected
                name = "angle_" + hashlib.sha256(data).hexdigest() + ".png"
                path = os.path.join(pins_dir(), name)
                with open(path, "wb") as output:
                    output.write(data)
                pictures = [_Pic(path)] + pictures[1:]
                instructions += ("\nPicture 1 includes reprojected finishes. Preserve the target camera and "
                                 "geometry. Complete uncovered surfaces and remove projection artifacts.")
                instructions += "".join(lock_notes)
            g.last_prompt = instructions
            g.prompt.setToolTip("Prompt used for the last picture:\n\n" + instructions)
            c._start_batch(g, w, pictures, instructions, [""], scene_target=target_path)

        if pins:
            camera, items, unseen = pins
            from node_media import _Pic
            with_pic = g.pic_btn.isChecked()

            def build_pins(its):
                """Draws the plan on the new capture and builds the picture order and the prompt for it (used for the first plan and again after your corrections)."""
                marked = draw_pins(new_png, its)
                mp_ = os.path.join(pins_dir(), "plan_%s.png" % (pk[4:] or "x"))
                with open(mp_, "wb") as f:
                    f.write(marked)
                g.plan_path = mp_
                g.plan_items = [dict(it) for it in its]
                g.plan_sheet = sam_hold["sheet"] if sam_hold["sheet"] and os.path.exists(sam_hold["sheet"]) else ""
                order_ = [_Pic(mp_)] + depth_pics + (board_refs if with_pic else [])           # the picture with the plan on it is picture 1; the finished view goes in only when asked
                sheet_ = sam_hold["sheet"] if sam_hold["sheet"] and os.path.exists(sam_hold["sheet"]) else ""
                if sheet_:
                    order_.append(_Pic(sheet_))                                                # the exact plants cut out of the finished view: last picture
                prompt_ = pin_prompt(camera, its, unseen, extra, mem, with_pic) + (("\n" + NOTES_RULE + notes_txt) if notes_txt else "")
                if site_hold["mem"]:
                    prompt_ += "\n" + SITE_RULE + "SITE DESCRIPTION: " + site_hold["mem"]
                if sheet_:
                    prompt_ += "\n" + SX["sheet_rule"].replace("PICTURE_N", "picture %d" % len(order_))
                if SX["prompt_note"]:
                    prompt_ += "\n" + SX["prompt_note"]
                if siteview:
                    prompt_ = SITEVIEW_RULE + (DEPTH_RULE if depth_pics else "") + bg_rule + (LOOKBOARD_RULE if looked else "") + prompt_
                return order_, prompt_
            order, prompt = build_pins(items)
        else:
            g.plan_path = ""
            order = [new] + depth_pics + board_refs                   # the written method always sends the finished view: it is what the real textures and planting are copied from
            prompt = (SITEVIEW_RULE + (DEPTH_RULE if depth_pics else "") + bg_rule + (LOOKBOARD_RULE if looked else "") if siteview else "") + (SITE_RULE if site_hold["mem"] else "") + PREAMBLE + ("\n" + text.strip() if text and text.strip() else "") + ("\n" + USER_RULE + extra if extra else "") + (("\n" + NOTES_RULE + notes_txt) if notes_txt else "")
            if not (text or "").strip():
                g.status.setToolTip("The placing step failed (%s); the picture was made from the reference directly." % (err or "empty reply")[:100])
        g.last_prompt = prompt
        g.prompt.setToolTip("Prompt used for the last picture:\n\n" + prompt)
        if pins and g.plan_btn.isChecked():
            def go(its):
                o2, pr2 = build_pins(its)
                g.last_prompt = pr2
                g.prompt.setToolTip("Prompt used for the last picture:\n\n" + pr2)
                start_angle(o2, pr2, its)

            def checker(its, done):
                """Asks the vision model to look at every box again; done(items, error) gets the corrected items."""
                _PLAN["model"] = PLANNERS[max(0, g.planner.currentIndex())][1]
                boxed = draw_pins(new_png, its)
                listing = json.dumps([{"id": it["id"], "name": it["name"], "kind": it["kind"], "visible": it["visible"], "note": it.get("note", "")} for it in its])
                txt = "The plan has these items (their boxes are drawn on picture 2): " + listing + ("\nSCENE MEMORY (fixed and authoritative):\n" + mem if mem else "")
                th2 = _Work(lambda prog: ask(key, PLAN_CHECK_SYSTEM, txt, 3500, [small(new_png), small(boxed)] + [small(x) for x in ref_pngs], low=False), c)

                def fin2(res, err, th2=th2):
                    c._threads = [t for t in c._threads if t.isRunning()]
                    c.add_used(g, getattr(th2, "credits", None))
                    parsed = parse_pins(res) if not err else None
                    done(parsed[1] if parsed else None, err)
                th2.done.connect(fin2)
                c._threads.append(th2)
                th2.start()
            ask_plan(c, g, new_png, camera, items, unseen, go, pk, checker)
            return
        start_angle(order, prompt, items if pins else None)
    th.done.connect(fin)
    th.finished.connect(th.deleteLater)
    c._threads.append(th)
    th.start()
    return True


def show_plan(c, g):
    p = getattr(g, "plan_path", "")
    if not p or not os.path.exists(p):
        g.status.setText("No planting plan yet: press Match angle first.")
        return None
    from PySide6.QtGui import QPixmap
    d = QDialog(c.window())
    d.setWindowTitle("Planting plan used for the last picture")
    v = QVBoxLayout(d)
    lab = QLabel()
    lab.setPixmap(QPixmap(p).scaledToWidth(900, Qt.TransformationMode.SmoothTransformation))
    v.addWidget(lab)
    v.addWidget(QLabel("Boxes show where each item was told to stand. If one is wrong, use Place everything again, or correct the scene memory."))
    d.show()
    c._plan_dlg = d
    return d


PLAN_CHECK_SYSTEM = ("You check and correct a PLANTING PLAN. Picture 1 is a plain model view of a scene from a NEW camera position. Picture 2 is the same view with a plan drawn on it: numbered, coloured boxes, one per planted item or surface. "
                     "The remaining picture(s) are the finished render of the same scene from another angle; the SCENE MEMORY says where every item stands relative to fixed parts of the main structure. "
                     "Look at every box against picture 1 and decide whether it is in the right place and the right size. A box must enclose the WHOLE item as it will appear; its bottom edge sits on the ground where the item is rooted; "
                     "items further away are smaller and higher in the picture, items nearer the camera are larger and lower; items on the same ground line share one perspective; nothing floats above the ground or sinks below it; "
                     "an item behind the main structure is hidden by it (visible false, box [0,0,0,0]); lawn, path and paving boxes cover the ground area they occupy, following the perspective of the ground. "
                     "Correct every box that is wrong and keep the right ones exactly as they are. Answer with ONLY a JSON object, no markdown: "
                     '{"items": [{"id": 1, "name": "short name", "kind": "tree|shrub|hedge|bed|lawn|path|paving|vehicle|other", "visible": true, "box_2d": [ymin, xmin, ymax, xmax], "note": "what changed or why it stays"}]} '
                     "for ALL items with the same ids and order. box_2d uses whole numbers from 0 to 1000 across the picture (0,0 is the top-left).")


def items_to_raw(camera, items, unseen):
    """The plan as the JSON the pinning step returns, so an edited plan can be saved and reused on the next run."""
    out = []
    for it in items:
        b = it["box"] if it["visible"] and it.get("box") else [0, 0, 0, 0]
        out.append({"id": it["id"], "name": it["name"], "kind": it["kind"], "visible": bool(it["visible"]), "box_2d": [int(round(x * 1000)) for x in b], "note": it.get("note", "")})
    return json.dumps({"camera": camera, "items": out, "unseen": unseen})


class PlanView(QWidget):
    """The new capture with the planting boxes on it; drag a box to move it, drag its corners to resize it, drag on empty ground to add one, Delete removes the selected one."""
    changed = Signal()
    picked = Signal(int)

    def __init__(self, png, items, parent=None):
        super().__init__(parent)
        self.img = QImage.fromData(png).convertToFormat(QImage.Format.Format_ARGB32)
        self.items = items
        self.sel = -1
        self.kind = "shrub"
        self._mode, self._a, self._orig = None, None, None
        self.setMinimumSize(520, 360)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def rect_(self):
        r = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        s = min(r.width() / max(1, self.img.width()), r.height() / max(1, self.img.height()))
        w, h = self.img.width() * s, self.img.height() * s
        return QRectF(r.center().x() - w / 2, r.center().y() - h / 2, w, h)

    def _px(self, it):
        r = self.rect_()
        y0, x0, y1, x1 = it["box"]
        return QRectF(r.left() + x0 * r.width(), r.top() + y0 * r.height(), (x1 - x0) * r.width(), (y1 - y0) * r.height())

    def _norm(self, pt):
        r = self.rect_()
        return min(1.0, max(0.0, (pt.x() - r.left()) / max(1.0, r.width()))), min(1.0, max(0.0, (pt.y() - r.top()) / max(1.0, r.height())))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor("#101010"))
        r = self.rect_()
        p.drawImage(r, self.img)
        f = QFont(p.font())
        f.setBold(True)
        f.setPixelSize(13)
        p.setFont(f)
        for i, it in enumerate(self.items):
            if not it["visible"] or not it.get("box"):
                continue
            q = self._px(it)
            col = QColor(KIND_COLOUR.get(it["kind"], KIND_COLOUR["other"]))
            fill = QColor(col)
            fill.setAlpha(70 if i == self.sel else 40)
            pen = QPen(QColor("#ffd84d") if i == self.sel else col, 3 if i == self.sel else 2)
            if it["kind"] in GROUND:
                pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.setBrush(fill)
            p.drawRect(q)
            tag = "%d %s" % (it["id"], it["name"])
            tw, th = p.fontMetrics().horizontalAdvance(tag) + 10, p.fontMetrics().height() + 2
            chip = QRectF(q.left(), q.top() - th if q.top() - th > r.top() else q.top(), tw, th)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawRect(chip)
            p.setPen(QColor("white"))
            p.drawText(chip, Qt.AlignmentFlag.AlignCenter, tag)
            if i == self.sel:
                p.setPen(QPen(QColor("#ffd84d"), 1))
                p.setBrush(QColor("#ffd84d"))
                for hx, hy in ((q.left(), q.top()), (q.right(), q.top()), (q.left(), q.bottom()), (q.right(), q.bottom())):
                    p.drawEllipse(QPointF(hx, hy), 5, 5)
        if self._mode == "new" and self._a is not None and getattr(self, "_b", None) is not None:
            p.setPen(QPen(QColor("#ffd84d"), 2, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(QRectF(self._a, self._b).normalized())

    def _hit_handle(self, pt):
        if not (0 <= self.sel < len(self.items)) or not self.items[self.sel]["visible"] or not self.items[self.sel].get("box"):
            return None
        q = self._px(self.items[self.sel])
        for name, (hx, hy) in (("tl", (q.left(), q.top())), ("tr", (q.right(), q.top())), ("bl", (q.left(), q.bottom())), ("br", (q.right(), q.bottom()))):
            if abs(pt.x() - hx) < 10 and abs(pt.y() - hy) < 10:
                return name
        return None

    def mousePressEvent(self, e):
        pt = e.position()
        self.setFocus()
        h = self._hit_handle(pt)
        if h:
            self._mode, self._a, self._orig = h, pt, list(self.items[self.sel]["box"])
            return
        best, area = -1, 1e18
        for i, it in enumerate(self.items):
            if it["visible"] and it.get("box"):
                q = self._px(it)
                if q.contains(pt) and q.width() * q.height() < area:
                    best, area = i, q.width() * q.height()
        if best >= 0:
            self.sel = best
            self._mode, self._a, self._orig = "move", pt, list(self.items[best]["box"])
            self.picked.emit(best)
        elif self.rect_().contains(pt):
            self.sel = -1
            self._mode, self._a, self._b = "new", pt, pt
            self.picked.emit(-1)
        self.update()

    def mouseMoveEvent(self, e):
        pt = e.position()
        if self._mode is None:
            h = self._hit_handle(pt)
            self.setCursor(Qt.CursorShape.SizeFDiagCursor if h in ("tl", "br") else Qt.CursorShape.SizeBDiagCursor if h else Qt.CursorShape.ArrowCursor)
            return
        r = self.rect_()
        if self._mode == "new":
            self._b = pt
            self.update()
            return
        it = self.items[self.sel]
        dx, dy = (pt.x() - self._a.x()) / max(1.0, r.width()), (pt.y() - self._a.y()) / max(1.0, r.height())
        y0, x0, y1, x1 = self._orig
        if self._mode == "move":
            w, h = x1 - x0, y1 - y0
            nx, ny = min(1.0 - w, max(0.0, x0 + dx)), min(1.0 - h, max(0.0, y0 + dy))
            it["box"] = [ny, nx, ny + h, nx + w]
        else:
            if "l" in self._mode:
                x0 = min(x1 - 0.01, max(0.0, x0 + dx))
            else:
                x1 = max(x0 + 0.01, min(1.0, x1 + dx))
            if "t" in self._mode:
                y0 = min(y1 - 0.01, max(0.0, y0 + dy))
            else:
                y1 = max(y0 + 0.01, min(1.0, y1 + dy))
            it["box"] = [y0, x0, y1, x1]
        self.changed.emit()
        self.update()

    def mouseReleaseEvent(self, e):
        if self._mode == "new" and getattr(self, "_b", None) is not None:
            a, b = self._norm(self._a), self._norm(self._b)
            x0, x1, y0, y1 = min(a[0], b[0]), max(a[0], b[0]), min(a[1], b[1]), max(a[1], b[1])
            if x1 - x0 > 0.015 and y1 - y0 > 0.015:
                nid = max([it["id"] for it in self.items] + [0]) + 1
                self.items.append(dict(id=nid, name="new item", kind=self.kind, visible=True, box=[y0, x0, y1, x1], note=""))
                self.sel = len(self.items) - 1
                self.picked.emit(self.sel)
                self.changed.emit()
        if self._mode in ("move", "tl", "tr", "bl", "br"):
            self.changed.emit()
        self._mode, self._b = None, None
        self.update()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and 0 <= self.sel < len(self.items):
            self.items[self.sel]["visible"], self.items[self.sel]["box"] = False, None
            self.changed.emit()
            self.update()
        else:
            super().keyPressEvent(e)


def ask_plan(c, g, base_png, camera, items, unseen, rebuild, pk="", checker=None):
    """Shows the planting plan and lets you correct it: drag a box to move it, drag its corners to resize, drag on empty ground to add one, Delete removes one.
    "Check with the assistant" asks the vision model to look at every box again. Nothing is spent on the picture until you press Make the picture."""
    import copy
    first = copy.deepcopy(items)
    items = copy.deepcopy(items)
    d = QDialog(c.window())
    d.setWindowTitle("Planting plan: correct it if it is wrong")
    d.resize(1180, 740)
    h = QHBoxLayout(d)
    h.setContentsMargins(14, 14, 14, 14)
    view = PlanView(base_png, items)
    h.addWidget(view, 1)
    side = QVBoxLayout()
    h.addLayout(side)
    t = QLabel("Drag a box to move it, drag its corners to resize it, drag on empty ground to add a box, press Delete to remove one. Only the cheap planning step has been paid so far.")
    t.setWordWrap(True)
    t.setMaximumWidth(290)
    side.addWidget(t)
    lst = QListWidget()
    lst.setMaximumWidth(290)
    side.addWidget(lst, 1)
    kc = QComboBox()
    kc.addItems(list(KIND_COLOUR))
    kc.setCurrentText("shrub")
    side.addWidget(kc)
    state = {"busy": False}

    def refill():
        lst.blockSignals(True)
        lst.clear()
        for i, it in enumerate(view.items):
            li = QListWidgetItem("%d  %s  (%s)%s" % (it["id"], it["name"], it["kind"], "" if it["visible"] else "   hidden"))
            li.setData(Qt.ItemDataRole.UserRole, i)
            lst.addItem(li)
            if i == view.sel:
                lst.setCurrentItem(li)
        lst.blockSignals(False)
    view.changed.connect(refill)
    view.picked.connect(lambda _i: refill())

    def on_list():
        li = lst.currentItem()
        if li is not None:
            view.sel = li.data(Qt.ItemDataRole.UserRole)
            if not view.items[view.sel]["visible"]:
                pass
            kc.blockSignals(True)
            kc.setCurrentText(view.items[view.sel]["kind"] if view.items[view.sel]["kind"] in KIND_COLOUR else "other")
            kc.blockSignals(False)
            view.update()
    lst.currentItemChanged.connect(lambda *_a: on_list())

    def on_kind(k):
        view.kind = k
        if 0 <= view.sel < len(view.items):
            view.items[view.sel]["kind"] = k
            refill()
            view.update()
    kc.currentTextChanged.connect(on_kind)
    row1 = QHBoxLayout()
    side.addLayout(row1)
    rn, sh = QPushButton("Rename..."), QPushButton("Show or hide")
    row1.addWidget(rn)
    row1.addWidget(sh)

    def rename():
        if 0 <= view.sel < len(view.items):
            tx, ok = QInputDialog.getText(d, "Rename", "Name of this item:", text=view.items[view.sel]["name"])
            if ok and tx.strip():
                view.items[view.sel]["name"] = tx.strip()[:40]
                refill()
                view.update()

    def showhide():
        if 0 <= view.sel < len(view.items):
            it = view.items[view.sel]
            it["visible"] = not it["visible"]
            it["box"] = it.get("box") or ([0.4, 0.4, 0.6, 0.6] if it["visible"] else None)
            if not it["visible"]:
                it["box"] = None
            refill()
            view.update()
    rn.clicked.connect(rename)
    sh.clicked.connect(showhide)
    stat = QLabel("")
    stat.setWordWrap(True)
    stat.setMaximumWidth(290)
    ai = QPushButton("Check the boxes with the assistant")
    ai.setToolTip("The vision model looks at every box again against the new view and the reference and corrects the ones that are wrong (a small extra cost).")
    rs = QPushButton("Back to the first plan")
    side.addWidget(ai)
    side.addWidget(rs)
    side.addWidget(stat)

    def reset():
        view.items[:] = copy.deepcopy(first)
        view.sel = -1
        refill()
        view.update()
    rs.clicked.connect(reset)

    def check():
        if state["busy"] or checker is None:
            return
        state["busy"] = True
        ai.setEnabled(False)
        stat.setText("The assistant is checking every box...")

        def done(new_items, err):
            state["busy"] = False
            ai.setEnabled(True)
            if err or not new_items:
                stat.setText("Could not check: %s" % ((err or "no usable answer")[:100]))
                return
            by = {it["id"]: it for it in new_items}
            moved = 0
            for it in view.items:
                n = by.get(it["id"])
                if n is None:
                    continue
                if n["visible"] != it["visible"] or (n["visible"] and it.get("box") and max(abs(a - b) for a, b in zip(n["box"], it["box"])) > 0.01):
                    moved += 1
                it["visible"], it["box"] = n["visible"], n["box"]
            refill()
            view.update()
            stat.setText("Checked: %d box%s changed. Look it over, then make the picture." % (moved, "" if moved == 1 else "es"))
        checker(view.items, done)
    ai.clicked.connect(check)
    r = QHBoxLayout()
    cancel, ok = QPushButton("Cancel (nothing more is spent)"), QPushButton("Make the picture")
    ok.setProperty("accent", True)
    r.addWidget(cancel)
    r.addWidget(ok)
    side.addLayout(r)
    refill()
    done_ = {"x": False}

    def yes():
        done_["x"] = True
        d.close()
        its = copy.deepcopy(view.items)
        if pk:
            try:
                save_memory(pk, items_to_raw(camera, its, unseen))         # your corrections are kept for this view
            except Exception:
                pass
        rebuild(its)

    def no():
        if not done_["x"]:
            done_["x"] = True
            d.close()
            c._finish(g, False, "Plan only: nothing was spent on the picture.")
    ok.clicked.connect(yes)
    cancel.clicked.connect(no)
    d.rejected.connect(no)
    d.show()
    c._ask_plan_dlg = d
    g._plan_ok, g._plan_no = yes, no
    return d


def forget_pins(c, g):
    refs, new = roles(c, g)
    if new is None:
        return
    mem = load_memory(memory_key([r.path for r in refs]))
    png = c._png_of(new.path)[0]
    save_memory("pin:" + hashlib.sha1(png + mem.encode("utf-8", "ignore")).hexdigest()[:16], "")
    g.status.setText("It will pinpoint everything again on the next run.")


def site_dialog(c, g):
    """Asks for a location and a camera direction, works out the real mountains and neighbouring buildings for that angle, and wires the result in as Site context."""
    from PySide6.QtWidgets import QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QLineEdit
    import site_guide as S
    sp = dict(getattr(g, "site_params", {}) or {})
    d = QDialog(c.window())
    d.setWindowTitle("Site guide from a location")
    d.resize(600, 10)
    v = QVBoxLayout(d)
    note = QLabel("Works out the real mountains and neighbouring buildings of a place for one camera angle, from open map data. Make one guide per camera angle (change the direction and press Make again). "
                  "It is added as a Site picture and used by Match angle.")
    note.setWordWrap(True)
    v.addWidget(note)
    form = QFormLayout()
    loc = QLineEdit(sp.get("loc", ""))
    loc.setPlaceholderText("Coordinates (-33.95, 22.48), a Google Maps link, or a place name")
    loc.setToolTip("The spot where the building stands. In Google Maps: right-click the spot, click the numbers at the top to copy them, and paste here.")
    form.addRow("Where the building stands", loc)
    head = QDoubleSpinBox()
    head.setRange(0, 359.9)
    head.setDecimals(0)
    head.setSuffix(" deg")
    head.setValue(float(sp.get("heading", 0)))
    head.setToolTip("The compass direction the camera looks toward: 0 = north, 90 = east, 180 = south, 270 = west. Use the north arrow of your model or a map to work it out.")
    pre = QComboBox()
    pre.addItems(["North 0", "North-east 45", "East 90", "South-east 135", "South 180", "South-west 225", "West 270", "North-west 315"])
    pre.setCurrentIndex(-1)
    pre.setPlaceholderText("Quick pick")
    pre.activated.connect(lambda i: head.setValue(i * 45.0))
    hr = QHBoxLayout()
    hr.addWidget(head)
    hr.addWidget(pre)
    form.addRow("Camera faces", hr)
    fov = QDoubleSpinBox()
    fov.setRange(20, 120)
    fov.setDecimals(0)
    fov.setSuffix(" deg")
    fov.setValue(float(sp.get("fov", 60)))
    fov.setToolTip("The horizontal angle of view of your camera. 60 is a normal perspective; lower is zoomed in, higher is wide.")
    form.addRow("Field of view", fov)
    dist = QDoubleSpinBox()
    dist.setRange(5, 400)
    dist.setDecimals(0)
    dist.setSuffix(" m")
    dist.setValue(float(sp.get("dist", 40)))
    dist.setToolTip("How far in front of the building the camera stands.")
    form.addRow("Camera distance from the building", dist)
    ratio = QComboBox()
    ratio.addItems(["16:9", "3:2", "4:3", "1:1"])
    ratio.setCurrentText(sp.get("ratio", "16:9"))
    form.addRow("Picture shape", ratio)
    mts = QCheckBox("Hills and mountains")
    mts.setChecked(bool(sp.get("mountains", True)))
    nb = QCheckBox("Neighbouring buildings")
    nb.setChecked(bool(sp.get("neighbours", True)))
    cr = QHBoxLayout()
    cr.addWidget(mts)
    cr.addWidget(nb)
    form.addRow("Include", cr)
    km = QDoubleSpinBox()
    km.setRange(5, 60)
    km.setDecimals(0)
    km.setSuffix(" km")
    km.setValue(float(sp.get("km", 30)))
    km.setToolTip("How far away to look for hills and mountains.")
    form.addRow("Look as far as", km)
    v.addLayout(form)
    status = QLabel("")
    status.setWordWrap(True)
    v.addWidget(status)
    credit = QLabel("Data: Mapzen / AWS Terrain Tiles, OpenStreetMap contributors (ODbL), place search by Nominatim (one search, cached).")
    credit.setWordWrap(True)
    v.addWidget(credit)
    r = QHBoxLayout()
    go, cl = QPushButton("Make site guide"), QPushButton("Close")
    r.addStretch(1)
    r.addWidget(cl)
    r.addWidget(go)
    v.addLayout(r)
    cl.clicked.connect(d.reject)

    def run():
        text = loc.text().strip()
        if not text:
            status.setText("Type or paste where the building stands.")
            return
        g.site_params = dict(loc=text, heading=head.value(), fov=fov.value(), dist=dist.value(), ratio=ratio.currentText(), mountains=mts.isChecked(), neighbours=nb.isChecked(), km=km.value())
        p = dict(g.site_params)
        rw, rh = (float(x) for x in p["ratio"].split(":"))
        go.setEnabled(False)

        def work(prog):
            pos = S.parse_location(p["loc"])
            if pos is None:
                prog("Looking up the place...")
                lat, lon, _name = S.geocode(p["loc"])
            else:
                lat, lon = pos
            img, facts, _info = S.make_guide(lat, lon, p["heading"], fov=p["fov"], cam_dist=p["dist"], ratio=rw / rh, terrain_km=p["km"], neighbours=p["neighbours"], mountains=p["mountains"], progress=prog)
            fp = os.path.join(S.cache_dir("guides"), "site_guide_%s.png" % hashlib.sha1((p["loc"] + str(p["heading"]) + str(os.urandom(4))).encode()).hexdigest()[:10])
            img.save(fp, "PNG")
            return fp, facts

        th = _Work(work, c)
        th.progress.connect(status.setText)

        def fin(res, err):
            c._threads = [t for t in c._threads if t.isRunning()]
            go.setEnabled(True)
            if err or not res:
                status.setText(str(err or "Could not make the site guide.")[:300])
                return
            add_site_guide(c, g, res[0], res[1], "Site guide %d deg" % round(p["heading"]))
            status.setText("Done: the site guide is added next to the card and connected to it. Change the direction and press Make again for another angle.")
        th.done.connect(fin)
        th.finished.connect(th.deleteLater)
        c._threads.append(th)
        th.start()
    go.clicked.connect(run)
    d.show()
    c._site_dlg = d
    return d


def add_site_guide(c, g, path, facts, title, also=()):
    """Adds the guide picture as a Site context picture, connected to the Match angle card when there is one; an older guide on that card is disconnected (its facts belong to another angle)."""
    from PySide6.QtCore import QPointF
    if g is not None:
        for x in list(c.wires):
            if x.dst is g and getattr(x.src, "site_facts", ""):
                c.wires.remove(x)
                c.scene().removeItem(x)
    pos = QPointF(g.pos().x() - 380, g.pos().y() + 330) if g is not None else c._view_center()
    n = c.add_image(path, pos, None, title)
    if n is None:
        return None
    n.site = True
    n.site_facts = facts
    for t in ([g] if g is not None else []) + list(also):
        c.connect_nodes(n, t)
    c.touch()
    c.refresh_costs()
    return n


CHECK_SYSTEM = ("You check a finished render against the known real site. Picture 1 is the FINISHED RENDER. Picture 2 is the SITE GUIDE: a plain grey drawing from the same camera angle showing where the real hills, mountains and neighbouring buildings are (labelled). "
                "The SITE FACTS text gives the exact positions as percentages across the frame (0% left edge, 100% right edge) and heights as angles above the horizon. "
                "Compare them and report ONLY what is wrong or missing in the render: a mountain or hill that is missing, in the wrong place (give where it is and where it should be, in % across the frame), clearly too high or too low; "
                "a neighbouring building that is missing, in the wrong place or the wrong size; buildings or hills that the site does not have. Number each problem and say how to fix it in one sentence, written as an instruction to the image model. "
                "If the render matches the site, say exactly: MATCHES. Do not comment on style, materials or anything the site facts do not cover.")


def site_check(c, node):
    """Compares a finished render with the newest site guide on the canvas and shows what is wrong, so the fix can be typed into the card's extra text."""
    guides = [n for n in c.nodes if getattr(n, "site_facts", "")] if hasattr(c, "nodes") else []
    if not guides:
        return None
    guide = guides[-1]
    key = c.win.cloud_key()
    d = QDialog(c.window())
    d.setWindowTitle("Check against the site")
    d.resize(620, 420)
    v = QVBoxLayout(d)
    box = QPlainTextEdit("Checking the picture against the site guide...")
    box.setReadOnly(True)
    v.addWidget(box, 1)
    cl = QPushButton("Close")
    cl.clicked.connect(d.reject)
    v.addWidget(cl)
    d.show()
    c._check_dlg = d

    def work(prog):
        pr = c._png_of(node.path)[0]
        pg = c._png_of(guide.path)[0]
        return ask(key, CHECK_SYSTEM, "SITE FACTS:\n" + guide.site_facts, 1500, [small(pr, 1400), small(pg, 1400)], low=False)

    th = _Work(work, c)

    def fin(res, err):
        c._threads = [t for t in c._threads if t.isRunning()]
        box.setPlainText(str(err)[:400] if err else ((res or "").strip() or "No answer."))
    th.done.connect(fin)
    th.finished.connect(th.deleteLater)
    c._threads.append(th)
    th.start()
    return d


PLANT_SYSTEM = ("You check the PLANTING and ground dressing of a new render against the finished reference. Picture 1 is the NEW RENDER. Picture 2 is the FINISHED REFERENCE (the real planting, set dressing and materials). Picture 3, if given, is the 3D layout the new render must follow. "
                "List every tree, shrub or planting group, hedge, flower bed, lawn or ground cover, path, paving, rock, water feature, fence, vehicle or prop that the reference has, that would be visible from the new angle, and that the new render is MISSING, has too few or too small of, or has at the wrong place or in the wrong form. "
                "Also list anything the new render added that the reference does not have. For each problem give: what it is, where it is in the reference (left, centre, right, foreground, background, beside which structure) and what the new render shows instead. "
                "Number the problems. Then write a final section that starts with the line FIX TEXT: followed by ONE short paragraph written as direct instructions to the image model that puts each missing item back (kind, count, size, position relative to fixed structures). "
                "If nothing is missing or wrong, say exactly: MATCHES. Do not comment on anything else.")


def plant_check(c, node):
    """Compares a finished new render with the finished view (and the layout) on the canvas, lists the plants and dressing that went missing, and can put the fix into the Match angle card's own text."""
    angs = [x for x in c.nodes if isinstance(x, AngleNode)]
    if not angs:
        return None
    sel = [x for x in angs if x.isSelected()]
    g = (sel or angs[-1:])[0]
    refs, new = roles(c, g)
    if not refs:
        return None
    key = c.win.cloud_key()
    d = QDialog(c.window())
    d.setWindowTitle("Check the planting against the finished view")
    d.resize(660, 460)
    v = QVBoxLayout(d)
    box = QPlainTextEdit("Comparing the plants and dressing...")
    box.setReadOnly(True)
    v.addWidget(box, 1)
    row = QHBoxLayout()
    put = QPushButton("Put the fix into the Match angle text")
    put.setEnabled(False)
    cl = QPushButton("Close")
    cl.clicked.connect(d.reject)
    row.addWidget(put)
    row.addWidget(cl)
    v.addLayout(row)
    d.show()
    c._check_dlg = d
    got = {"fix": ""}

    def put_fix():
        if got["fix"]:
            cur = g.prompt.toPlainText().strip()
            g.prompt.setPlainText((cur + "\n" if cur else "") + got["fix"])
            c.touch()
            put.setEnabled(False)
            put.setText("Added to the Match angle text")
    put.clicked.connect(put_fix)

    def work(prog):
        pics = [small(c._png_of(node.path)[0], 1400), small(c._png_of(refs[0].path)[0], 1400)]
        if new is not None:
            pics.append(small(c._png_of(new.path)[0], 1000))
        return ask(key, PLANT_SYSTEM, "Compare the planting and dressing now.", 2500, pics, low=False)

    th = _Work(work, c)

    def fin(res, err):
        c._threads = [t for t in c._threads if t.isRunning()]
        txt = str(err)[:400] if err else ((res or "").strip() or "No answer.")
        box.setPlainText(txt)
        if not err and "FIX TEXT:" in txt:
            got["fix"] = txt.split("FIX TEXT:", 1)[1].strip()
            put.setEnabled(bool(got["fix"]))
    th.done.connect(fin)
    th.finished.connect(th.deleteLater)
    c._threads.append(th)
    th.start()
    return d


def open_site_viewer(c):
    """Opens the Site viewer; if anything goes wrong the reason is shown in a message (and written to the run log) instead of nothing happening."""
    try:
        import site_viewer
        return site_viewer.open_viewer(c)
    except Exception:
        import traceback
        from PySide6.QtWidgets import QMessageBox
        tb = traceback.format_exc()
        try:
            print("--- SITE VIEWER FAILED: " + tb.replace("\n", " "), flush=True)
        except Exception:
            pass
        QMessageBox.warning(c.window(), "Site viewer", "The Site viewer could not open:\n\n" + tb[-900:])
        return None


def open_room_viewer(c):
    """Opens the Room viewer (walk round inside a 3D model of a room and take a shot for Match Angle); a failure is shown and written to the run log instead of nothing happening."""
    try:
        import room_viewer
        return room_viewer.open_viewer(c)
    except Exception:
        import traceback
        from PySide6.QtWidgets import QMessageBox
        tb = traceback.format_exc()
        try:
            print("--- ROOM VIEWER FAILED: " + tb.replace("\n", " "), flush=True)
        except Exception:
            pass
        QMessageBox.warning(c.window(), "Room viewer", "The Room viewer could not open:\n\n" + tb[-900:])
        return None


def open_photo_match(c):
    """Opens Photo match (a 3D model laid over a photo of the site, lined up like a perspective match)."""
    try:
        import photo_match
        return photo_match.open_dialog(c)
    except Exception:
        import traceback
        from PySide6.QtWidgets import QMessageBox
        tb = traceback.format_exc()
        try:
            print("--- PHOTO MATCH FAILED: " + tb.replace("\n", " "), flush=True)
        except Exception:
            pass
        QMessageBox.warning(c.window(), "Photo match", "Photo match could not open:\n\n" + tb[-900:])
        return None


def menu_hook(c, m, it):
    from node_canvas import ImageNode
    if isinstance(it, ImageNode) and not isinstance(it, AngleNode):
        m.addSeparator()
        if getattr(it, "path", "") and os.path.exists(it.path):
            m.addAction("Photo match: lay a 3D model over this photo of the site...", lambda: (lambda d: d and d.set_photo(it.path))(open_photo_match(c)))
        if getattr(it, "site", False):
            m.addAction("Stop using as Site context", lambda: set_site(c, it, False))
        else:
            m.addAction("Use as Site context (aerial, terrain or street picture of the real location)", lambda: set_site(c, it, True))
            if any(isinstance(n, AngleNode) for n in c.nodes):
                m.addAction("Check the planting against the finished view (what went missing)", lambda: plant_check(c, it))
            if any(getattr(n, "site_facts", "") for n in c.nodes):
                m.addAction("Check this picture against the site guide (mountains, neighbours)", lambda: site_check(c, it))
    if isinstance(it, AngleNode):
        m.addSeparator()
        m.addAction("Site guide from a location (real mountains and neighbours)...", lambda: site_dialog(c, it))
        m.addAction("Site viewer: place a 3D model on the real site...", lambda: open_site_viewer(c))
        m.addAction("Room viewer: walk round a 3D model of the room and take a shot...", lambda: open_room_viewer(c))
        m.addAction("Photo match: lay a 3D model over this photo of the site...", lambda: open_photo_match(c))
        m.addAction("Show / edit the scene memory", lambda: show_memory(c, it))
        m.addAction("Show where it placed everything (planting plan)", lambda: show_plan(c, it))
        m.addAction("Place everything again (new planting plan next run)", lambda: forget_pins(c, it))


def _cost(c, g):
    """The picture step only: your capture alone, or the capture plus the finished view(s) when "Reference picture" is on."""
    import cloud_client
    from node_media import standin_png
    refs, new = roles(c, g)
    w = c.win.workflow_by_name(g.model.currentText())
    if new is None or not w or not w.get("router"):
        return None
    _p, wd, ht = c._png_of(new.path)
    n = 1 + (len(refs) if (g.pic_btn.isChecked() or not g.boxes_btn.isChecked()) else 0)
    body = cloud_client.image_body(w["router"], "x", [standin_png(c, q) for q in ([new] + list(refs))[:min(n, 10)]], 1, cloud_client.size_for(wd, ht), g.image_opts())
    return w["router"], body, 1


def set_site(c, n, on):
    """Marks a picture as Site context: a Match Angle card reads it for the real neighbours, terrain and skyline instead of treating it as the finished view or the new angle."""
    n.site = bool(on)
    n.update()
    try:
        c.touch()
        c.refresh_costs()
    except Exception:
        pass


def install():
    from node_canvas import ImageNode
    _tj = ImageNode.to_json

    def to_json(self):
        d = _tj(self)
        if getattr(self, "site", False):
            d["site"] = True
        if getattr(self, "site_facts", ""):
            d["site_facts"] = self.site_facts
        if getattr(self, "depth", False):
            d["depth"] = True
        return d
    ImageNode.to_json = to_json
    _pb = ImageNode.paint_body

    def paint_body(self, p, ir, c):
        _pb(self, p, ir, c)
        if getattr(self, "site", False):
            from PySide6.QtCore import QRectF, Qt
            from PySide6.QtGui import QColor, QFont
            p.save()
            r = QRectF(ir.x() + 8, ir.y() + 8, 92, 22)
            p.setPen(QColor(255, 255, 255, 90))
            p.setBrush(QColor(20, 18, 14, 215))
            p.drawRoundedRect(r, 11, 11)
            f = QFont(p.font())
            f.setPixelSize(11)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(_palette.theme_qss("#e0cf94")))
            p.drawText(r, Qt.AlignmentFlag.AlignCenter, "DEPTH MAP" if getattr(self, "depth", False) else "SITE CONTEXT")
            p.restore()
    ImageNode.paint_body = paint_body
    NodeCanvas.TOOLS["angle"] = (AngleNode, "Match Angle")
    RUNNERS["angle"] = run_angle
    COSTERS["angle"] = _cost
    EXTRA_ENTRIES.append(("siteview", "Site viewer", "Place a 3D model (IFC, GLB, OBJ) on the real terrain and neighbours, then capture the view to render", ()))
    EXTRA_ENTRIES.append(("roomview", "Room viewer", "Walk round inside a 3D model of a room (IFC, GLB, OBJ), take a shot and have it painted with your finished picture's furniture and materials", ()))
    _at = NodeCanvas.add_tool

    def add_tool(self, kind, pos, nid=None, title=None):
        if kind == "siteview":
            open_site_viewer(self)
            return None
        if kind == "roomview":
            open_room_viewer(self)
            return None
        return _at(self, kind, pos, nid, title)
    NodeCanvas.add_tool = add_tool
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


PLANT_LABEL = re.compile(r"\b([TSBLCDPKRUA]\d+)\b")


def fix_plant(c, g):
    """Redo only one planted item of a Match angle result: pick it from the last plan, and the box is redrawn with exactly that plant from the plant sheet. The rest of the picture stays identical."""
    node_sets.use(node_sets.ORDER[max(0, g.sam_set.currentIndex())])
    items = [it for it in (getattr(g, "plan_items", None) or []) if it.get("visible") and it.get("box") and it.get("kind") in node_sets.kind_sam()]
    hist = g.history[g.hi] if g.history and 0 <= g.hi < len(g.history) else ""
    if not items or not hist or not os.path.exists(str(hist)):
        g.status.setText("Make a picture with the planting boxes first; then you can fix one plant of it.")
        return None
    names = ["%d  %s  (%s)" % (it["id"], it["name"], it.get("note", "")[:40] or it["kind"]) for it in items]
    name, ok = QInputDialog.getItem(c.window(), "Fix a plant", "Which item should be redrawn?", names, 0, False)
    if not ok:
        return None
    it = items[names.index(name)]
    lab = PLANT_LABEL.search(it["name"] + " " + it.get("note", ""))
    sheet = getattr(g, "plan_sheet", "")
    import node_region as R
    from PySide6.QtCore import QPointF
    y0, x0, y1, x1 = it["box"]                      # plan boxes are stored as [y0, x0, y1, x1]
    pw, ph = (x1 - x0) * 0.12, (y1 - y0) * 0.12
    reg = (max(0.0, x0 - pw), max(0.0, y0 - ph), min(1.0, x1 + pw), min(1.0, y1 + ph))
    r = c.add_tool("redo", QPointF(g.pos().x() + g.w + 200, g.pos().y()))
    c.connect_nodes(g, r)
    if sheet and os.path.exists(sheet):
        have = [n_ for n_ in c.nodes if getattr(n_, "path", "") == sheet]
        sn = have[0] if have else c.add_image(sheet, QPointF(g.pos().x(), g.pos().y() + g.h + 60))
        c.connect_nodes(sn, r)
    r.region = reg
    what = ("Redraw %s exactly as it should look: " % it["name"]) + (("use exactly the %s labelled %s on the %s (the last picture): " % (node_sets.active()["item_word"], lab.group(1), node_sets.active()["sheet_name"].lower()) + ("the same species, leaf shape, colour, trunk and density. " if node_sets.active()["key"] == "plants" else "the same design, shape, material, colour and finish. ")) if lab and sheet else "") + \
           "Scale it to fill the red rectangle with its base on the ground at the bottom edge. Change nothing else."
    r.prompt.setPlainText(what)
    r.status.setText("Ready: press Redo region to redraw %s." % it["name"])
    c.touch()
    return r


def angle_menu_hook(c, m, it):
    if isinstance(it, AngleNode) and getattr(it, "plan_items", None):
        m.addAction("Fix one planted item of this result...", lambda n=it: fix_plant(c, n))


import node_canvas as _NC2  # noqa: E402
_NC2.MENU_HOOKS.append(angle_menu_hook)


import node_verify  # noqa: E402
node_verify.install()
