"""Block-out room: a simple 3D room (walls with windows and doors, floor, ceiling and boxes for the furniture) built from ONE finished picture of the room.
A vision assistant reads the picture and writes the layout as plain JSON (room size, openings, objects with position, size and facing); the program builds the boxes from it.
The layout is shown as text, so wrong sizes or positions are fixed by hand, and the Room viewer then walks round it like any model.
Coordinates: metres, the room's south-west corner is 0,0 (x east, y north, z up). Walls are N (y = depth), S (y = 0), E (x = width), W (x = 0)."""
import json
import math
import re

import numpy as np

SYSTEM = ("You are surveying ONE photograph of a room to build a simple 3D block-out of it, so a camera can later be placed anywhere inside. Reply with ONLY one JSON object, no words around it, in this form:\n"
          '{"room":{"w":5.2,"d":4.6,"h":2.7},'
          '"openings":[{"wall":"N","kind":"window","at":2.0,"w":1.8,"z0":0.9,"h":1.4},{"wall":"E","kind":"door","at":1.0,"w":0.9,"z0":0,"h":2.1}],'
          '"objects":[{"name":"bed","kind":"bed","x":2.6,"y":1.9,"w":1.8,"d":2.1,"h":0.55,"z0":0,"facing":180},'
          '{"name":"left side table","kind":"table","x":1.4,"y":3.9,"w":0.5,"d":0.5,"h":0.55,"z0":0,"facing":180}],'
          '"camera":{"x":2.6,"y":0.4,"z":1.5,"heading":0,"mm":24}}\n'
          "Rules: metres. The room's south-west corner is 0,0; x runs east, y north. Choose the axes so the room is as wide (x) as it is seen from the camera if you cannot tell. "
          "Walls are N, E, S, W. An opening: wall, kind (window, door or opening), at = where its centre is along that wall (the x position for N and S walls, the y position for E and W walls), w = width, z0 = height of its bottom edge, h = its height. "
          "An object: x and y = the centre of its footprint, w = width and d = depth as seen when its front faces facing, h = height, z0 = height of its underside (0 on the floor), facing = the compass direction its FRONT points (0 north, 90 east, 180 south, 270 west; a bed's front is its foot end, a sofa's or chair's front is where you sit facing; a table or cabinet's front is the side you stand at). "
          "kind is one of: bed, sofa, armchair, chair, table, desk, cabinet, wardrobe, shelf, fireplace, rug, curtain, lamp, plant, tv, mirror, bath, basin, toilet, counter, other. "
          "List every piece of furniture and large object you can see (up to 24), with sizes true to life and positions that agree with each other and with the walls (nothing inside a wall, nothing overlapping unless it stands on something: a lamp on a table has z0 equal to the table's height). "
          "camera = where the photo was taken from inside the room: x, y, z (eye height), heading (compass direction it looks) and mm (focal length, full frame; 24 for a normal room photo, 18 for a wide one). Estimate sizes from familiar things: a door is 2.1 m high, a bed 1.6 to 2.0 m wide, a ceiling 2.4 to 3.0 m.")

COLOURS = {"bed": (222, 214, 200), "sofa": (150, 160, 175), "armchair": (170, 150, 130), "chair": (160, 130, 100), "table": (150, 115, 80), "desk": (150, 115, 80), "cabinet": (130, 100, 75),
           "wardrobe": (120, 95, 70), "shelf": (140, 110, 80), "fireplace": (95, 95, 100), "rug": (190, 165, 150), "curtain": (205, 195, 180), "lamp": (240, 220, 140), "plant": (90, 140, 80),
           "tv": (40, 40, 45), "mirror": (170, 190, 205), "bath": (235, 235, 238), "basin": (235, 235, 238), "toilet": (235, 235, 238), "counter": (120, 120, 125), "other": (170, 170, 170)}
WALL = (236, 234, 230)
FLOOR = (176, 150, 120)
CEIL = (248, 248, 248)
BACKED = ("bed", "sofa", "armchair", "chair")                     # kinds that get a back / headboard on the side away from the front


def parse(text):
    """The layout dict from the assistant's reply (it may wrap the JSON in words or a code fence)."""
    t = str(text or "")
    a, b = t.find("{"), t.rfind("}")
    if a < 0 or b <= a:
        raise ValueError("no layout in the reply")
    t = re.sub(r",\s*([}\]])", r"\1", t[a:b + 1])                    # trailing commas
    d = json.loads(t)
    if not isinstance(d.get("room"), dict):
        raise ValueError("the layout has no room size")
    return d


def _num(d, k, default):
    try:
        return float(d.get(k, default))
    except Exception:
        return float(default)


def _box(parts, x0, y0, z0, x1, y1, z1, col, rot=None):
    """Adds a box (12 triangles). rot = (cx, cy, compass degrees): the box is turned clockwise about that vertical axis."""
    pts = np.array([(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)], dtype=np.float64)
    if rot is not None and rot[2] % 360.0:
        cx, cy, a = rot[0], rot[1], math.radians(rot[2])
        dx, dy = pts[:, 0] - cx, pts[:, 1] - cy
        pts[:, 0] = cx + dx * math.cos(a) + dy * math.sin(a)
        pts[:, 1] = cy - dx * math.sin(a) + dy * math.cos(a)
    tri = [(0, 1, 3), (0, 3, 2), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 3, 7), (1, 7, 5)]
    parts.append((pts, tri, col))


def _wall(parts, wall, W, D, H, T, ops):
    """One wall as boxes round its openings. T = thickness (outside the room, so the inside size is exact)."""
    horiz = wall in ("N", "S")
    L = W if horiz else D

    def put(a0, a1, z0, z1):
        if a1 - a0 < 1e-3 or z1 - z0 < 1e-3:
            return
        if wall == "S":
            _box(parts, a0, -T, z0, a1, 0, z1, WALL)
        elif wall == "N":
            _box(parts, a0, D, z0, a1, D + T, z1, WALL)
        elif wall == "W":
            _box(parts, -T, a0, z0, 0, a1, z1, WALL)
        else:
            _box(parts, W, a0, z0, W + T, a1, z1, WALL)
    cuts = []
    for o in ops:
        w_, h_ = max(0.2, _num(o, "w", 1.0)), max(0.2, _num(o, "h", 1.2))
        at = _num(o, "at", L / 2.0)
        z0 = 0.0 if str(o.get("kind", "")).lower() in ("door", "opening") else max(0.0, _num(o, "z0", 0.9))
        a0, a1 = max(0.0, at - w_ / 2.0), min(L, at + w_ / 2.0)
        cuts.append((a0, a1, z0, min(H, z0 + h_)))
    cuts.sort()
    pos = 0.0
    for a0, a1, z0, z1 in cuts:
        a0 = max(a0, pos)
        if a1 <= a0:
            continue
        put(pos, a0, 0, H)
        put(a0, a1, 0, z0)
        put(a0, a1, z1, H)
        pos = a1
    put(pos, L, 0, H)


def build(layout):
    """(soup, eye) from a layout: soup = (V, F, C) for the Room viewer, eye = (x, y, z, heading, mm) of the photo's camera or None."""
    r = layout["room"]
    W, D, H = max(1.5, _num(r, "w", 4.0)), max(1.5, _num(r, "d", 4.0)), max(2.0, _num(r, "h", 2.7))
    T = 0.2
    parts = []
    _box(parts, -T, -T, -0.1, W + T, D + T, 0.0, FLOOR)
    _box(parts, -T, -T, H, W + T, D + T, H + 0.1, CEIL)
    ops = [o for o in (layout.get("openings") or []) if isinstance(o, dict)]
    for wall in ("N", "E", "S", "W"):
        _wall(parts, wall, W, D, H, T, [o for o in ops if str(o.get("wall", "")).upper()[:1] == wall])
    for o in (layout.get("objects") or []):
        if not isinstance(o, dict):
            continue
        kind = str(o.get("kind", "other")).lower()
        col = COLORS_OF(kind)
        cx, cy = _num(o, "x", W / 2.0), _num(o, "y", D / 2.0)
        w_, d_, h_ = max(0.03, _num(o, "w", 0.6)), max(0.03, _num(o, "d", 0.6)), max(0.02, _num(o, "h", 0.5))
        z0 = max(0.0, _num(o, "z0", 0.0))
        fa = _num(o, "facing", 0.0)
        rot = (cx, cy, fa)
        if kind in BACKED and h_ > 0.5:
            seat = min(h_, 0.5 if kind != "bed" else h_ * 0.7)
            _box(parts, cx - w_ / 2, cy - d_ / 2, z0, cx + w_ / 2, cy + d_ / 2, z0 + seat, col, rot)
            bk = min(0.25 * d_, 0.2) if kind != "bed" else 0.08
            _box(parts, cx - w_ / 2, cy - d_ / 2, z0, cx + w_ / 2, cy - d_ / 2 + bk, z0 + h_, tuple(int(c * 0.85) for c in col), rot)         # the back, on the side away from the front
        else:
            _box(parts, cx - w_ / 2, cy - d_ / 2, z0, cx + w_ / 2, cy + d_ / 2, z0 + h_, col, rot)
    Vs, Fs, Cs, base = [], [], [], 0
    for pts, tri, col in parts:
        Vs.append(pts)
        Fs.append(np.array(tri, dtype=np.int32) + base)
        Cs.append(np.tile(np.array(col, dtype=np.uint8), (len(tri), 1)))
        base += len(pts)
    soup = (np.concatenate(Vs).astype(np.float32), np.concatenate(Fs), np.concatenate(Cs))
    cam = layout.get("camera")
    eye = None
    if isinstance(cam, dict):
        eye = (_num(cam, "x", W / 2.0), _num(cam, "y", 0.5), _num(cam, "z", 1.5), _num(cam, "heading", 0.0), _num(cam, "mm", 24.0))
    return soup, eye


def COLORS_OF(kind):
    return COLOURS.get(kind, COLOURS["other"])


def info(layout):
    r = layout["room"]
    return "block-out %.1f x %.1f m, %.1f m high, %d openings, %d objects" % (_num(r, "w", 0), _num(r, "d", 0), _num(r, "h", 0), len(layout.get("openings") or []), len(layout.get("objects") or []))


def read_picture(key, path, progress=None):
    """One vision call: the layout JSON of the room in this picture."""
    import broll
    import local_ai
    jp = broll._jpeg(path)
    reply = local_ai.clean_reply(local_ai.Llm.chat(key, SYSTEM, "Write the layout JSON of this room.", max_tokens=2500, temperature=0.2, progress=progress, images=[jp] if jp else None))
    return parse(reply), reply
