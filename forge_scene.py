"""MOT Forge scene data: shapes, lights, modifiers and procedural nodes, as plain Python. The hidden Blender engine only evaluates it."""
import hashlib
import json
import math
import os
import sys

import numpy as np
from PySide6.QtGui import QColor


def _load_params():
    """mot_fusion/params.py without importing the Blender package next to it"""
    import importlib.util
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (here, getattr(sys, "_MEIPASS", here)):
        p = os.path.join(base, "mot_fusion", "params.py")
        if os.path.isfile(p):
            sp = importlib.util.spec_from_file_location("mot_forge_params", p)
            m = importlib.util.module_from_spec(sp)
            sp.loader.exec_module(m)
            return m
    raise RuntimeError("mot_fusion/params.py is missing")


PR = _load_params()


# ---------------------------------------------------------------- shapes (unit size, size is applied later)
def _box():
    v = np.array([[x, y, z] for z in (0, 1) for y in (-.5, .5) for x in (-.5, .5)], float)
    return v, [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]


def _plane():
    return np.array([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], float), [(0, 1, 2, 3)]


def _sphere(nu=18, nv=12):
    v = [(0, 0, -.5)]
    for j in range(1, nv):
        a = math.pi * j / nv
        for i in range(nu):
            b = 2 * math.pi * i / nu
            v.append((.5 * math.sin(a) * math.cos(b), .5 * math.sin(a) * math.sin(b), -.5 * math.cos(a)))
    v.append((0, 0, .5))
    f = [(0, 1 + (i + 1) % nu, 1 + i) for i in range(nu)]
    for j in range(nv - 2):
        for i in range(nu):
            a, b = 1 + j * nu + i, 1 + j * nu + (i + 1) % nu
            f.append((a, b, b + nu, a + nu))
    last = len(v) - 1
    f += [(last, last - nu + i, last - nu + (i + 1) % nu) for i in range(nu)]
    return np.array(v, float), f


def _cyl(top=.5, n=24):
    v = []
    for z, r in ((0, .5), (1, top)):
        for i in range(n):
            b = 2 * math.pi * i / n
            v.append((r * math.cos(b), r * math.sin(b), z))
    v += [(0, 0, 0), (0, 0, 1)]
    f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    f += [(2 * n, (i + 1) % n, i) for i in range(n)]
    if top > 0.001:
        f += [(2 * n + 1, n + i, n + (i + 1) % n) for i in range(n)]
    return np.array(v, float), f


def _torus(nu=24, nv=12, R=.35, r=.15):
    v = [((R + r * math.cos(2 * math.pi * j / nv)) * math.cos(2 * math.pi * i / nu), (R + r * math.cos(2 * math.pi * j / nv)) * math.sin(2 * math.pi * i / nu),
          r * math.sin(2 * math.pi * j / nv)) for i in range(nu) for j in range(nv)]
    f = [(i * nv + j, ((i + 1) % nu) * nv + j, ((i + 1) % nu) * nv + (j + 1) % nv, i * nv + (j + 1) % nv) for i in range(nu) for j in range(nv)]
    return np.array(v, float), f


PRIMS = {"Box": _box, "Sphere": _sphere, "Cylinder": lambda: _cyl(.5), "Cone": lambda: _cyl(0.0), "Torus": _torus, "Plane": _plane}
LIGHT_KINDS = ("Sun", "Light", "Spot", "Camera")
COLORS = ["#8aa0b8", "#b8a98a", "#9bb88a", "#b88a9b", "#8ab8b0", "#b8b08a"]
_CACHE = {}


def _tri_edges(f):
    T, E = [], set()
    for fi in f:
        for k in range(1, len(fi) - 1):
            T.append((fi[0], fi[k], fi[k + 1]))
        for k in range(len(fi)):
            a, b = fi[k], fi[(k + 1) % len(fi)]
            E.add((min(a, b), max(a, b)))
    return np.array(T, np.int32).reshape(-1, 3), np.array(sorted(E), np.int32).reshape(-1, 2)


def prim(kind):
    if kind not in _CACHE:
        v, f = PRIMS[kind]()
        T, E = _tri_edges(f)
        _CACHE[kind] = (np.asarray(v, float), [tuple(int(i) for i in x) for x in f], T, E)
    return _CACHE[kind]


PRESETS = {"Matte": {"rough": 0.6, "metal": 0.0, "glass": 0.0, "glow": 0.0}, "Glossy": {"rough": 0.12, "metal": 0.0, "glass": 0.0, "glow": 0.0},
           "Metal": {"rough": 0.25, "metal": 1.0, "glass": 0.0, "glow": 0.0}, "Glass": {"rough": 0.03, "metal": 0.0, "glass": 1.0, "glow": 0.0},
           "Glow": {"rough": 0.5, "metal": 0.0, "glass": 0.0, "glow": 6.0}}


def default_mat(kind):
    m = dict(PRESETS["Matte"], preset="Matte", tex="", tex_scale=1.0)
    if kind == "USD":
        m["preset"] = "Own"                      # an imported model keeps its own surfaces until you pick one
    return m


class Obj:
    def __init__(self, kind, name):
        self.kind, self.name = kind, name
        self.pos = np.zeros(3)
        self.rot = 0.0
        self.size = np.array([2.0, 2.0, 2.0])
        self.color = QColor(COLORS[sum(map(ord, name)) % len(COLORS)])
        self.visible = True                 # the display / render flag (eye): shown in the views and in the render
        self.disp = None                    # which node of the chain carries the display flag: None = the last one, -1 = the shape itself, else the index in mods
        self.bypass = False                 # bypass flag of the shape node: the whole chain is skipped
        self.locked = False                 # freeze flag of the shape node: position and size cannot be changed
        self.template = 0                   # 0 = off, 1 = template (ghost, cannot be picked), 2 = selectable template; a template is not rendered
        self.mods = []                      # {"type": "max"|"node", "name", "on", "params"}
        self.params = PR.defaults(PR.LIGHTS[kind]) if kind in LIGHT_KINDS else {}
        self.src, self.mtime = "", 0.0       # USD file
        self.mat = default_mat(kind)
        self.up = "Y"                        # imported OBJ / PLY / STL: which axis the file calls up
        self.polys = None                    # for each triangle of geo, the polygon it belongs to
        self.geo, self.geo_sig = None, None  # what the engine made of this shape: (V, T, E) in the shape's own space

    @property
    def is_light(self):
        return self.kind in LIGHT_KINDS

    @property
    def is_mesh(self):
        return self.kind in PRIMS or self.kind == "USD"

    def disp_index(self):
        """index (in mods) of the node that is displayed and rendered; -1 is the shape itself"""
        n = len(self.mods)
        return n - 1 if self.disp is None or self.disp >= n else self.disp

    def active_mods(self):
        """the nodes that really make the shape: none when bypassed, and nothing after the display node"""
        return [] if self.bypass else self.mods[: self.disp_index() + 1]

    def needs_engine(self):
        return self.kind == "USD" or any(m.get("on", True) for m in self.active_mods())

    def rendered(self):
        return self.visible and self.template == 0

    def spec(self):
        d = {"name": self.name, "size": [float(x) for x in self.size], "mods": [dict(m) for m in self.active_mods()]}
        if self.kind == "USD":
            d["usd"] = True
            d["src"] = self.src
            d["up"] = self.up
        else:
            v, f, _t, _e = prim(self.kind)
            d["base"] = {"v": v.tolist(), "f": [list(x) for x in f]}
        return d

    def refs(self):
        out = []
        for m in self.active_mods():
            if m.get("on", True):
                for v in m.get("params", {}).values():
                    if isinstance(v, str) and v:
                        out.append(v)
        return out

    def base_geo(self):
        if self.kind not in PRIMS:
            return np.zeros((0, 3)), np.zeros((0, 3), np.int32), np.zeros((0, 2), np.int32)
        v, _f, T, E = prim(self.kind)
        return v * self.size, T, E

    def geom(self):
        if self.needs_engine() and self.geo is not None:
            return self.geo
        return self.base_geo()

    def world(self, V):
        c, s = math.cos(math.radians(self.rot)), math.sin(math.radians(self.rot))
        R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        return np.asarray(V, float) @ R.T + self.pos


class Scene:
    def __init__(self):
        self.objs, self.sel, self.count = [], None, {}

    def by_name(self, n):
        return next((o for o in self.objs if o.name == n), None)

    def add(self, kind):
        self.count[kind] = self.count.get(kind, 0) + 1
        o = Obj(kind, "%s_%02d" % (kind, self.count[kind]))
        if kind == "Plane":
            o.size = np.array([8.0, 8.0, 1.0])
        elif kind == "Sphere":
            o.pos[2] = 1.0
        elif kind == "Sun":
            o.pos[:] = (0, 0, 8)
        elif kind == "Light":
            o.pos[:] = (3, -3, 5)
        elif kind == "Spot":
            o.pos[:] = (-3, -3, 6)
        elif kind == "Camera":
            o.pos[:] = (10, -10, 7)
        self.objs.append(o)
        self.sel = o
        return o

    def remove(self, o):
        if o in self.objs:
            self.objs.remove(o)
        if self.sel is o:
            self.sel = self.objs[-1] if self.objs else None

    def closure(self, names):
        out, todo = [], list(names)
        while todo:
            n = todo.pop()
            o = self.by_name(n)
            if o is None or o in out or not o.is_mesh:
                continue
            out.append(o)
            todo += o.refs()
        return out

    def sig(self, o):
        specs = [x.spec() for x in self.closure([o.name])]
        return hashlib.md5(json.dumps(specs, sort_keys=True, default=str).encode()).hexdigest() + str(o.mtime)

    def dirty(self):
        return [o for o in self.objs if o.is_mesh and o.needs_engine() and (o.kind != "USD" or o.src) and o.geo_sig != self.sig(o)]

    # ---- saving
    def to_dict(self):
        return {"version": 1, "objects": [{"kind": o.kind, "name": o.name, "pos": list(map(float, o.pos)), "rot": float(o.rot), "size": list(map(float, o.size)), "color": o.color.name(),
                                           "visible": o.visible, "mods": o.mods, "params": o.params, "src": o.src,
                                           "mat": o.mat, "up": o.up, "disp": o.disp, "bypass": o.bypass, "locked": o.locked, "template": o.template} for o in self.objs]}

    def load_dict(self, d):
        self.objs, self.sel, self.count = [], None, {}
        for r in d.get("objects", []):
            if r["kind"] not in PRIMS and r["kind"] not in LIGHT_KINDS and r["kind"] != "USD":
                continue
            o = Obj(r["kind"], r["name"])
            o.pos, o.rot, o.size = np.array(r["pos"], float), float(r["rot"]), np.array(r["size"], float)
            o.color, o.visible, o.mods, o.params, o.src = QColor(r["color"]), r.get("visible", True), r.get("mods", []), r.get("params", o.params), r.get("src", "")
            o.mat = dict(o.mat, **r.get("mat", {}))
            o.up = r.get("up", "Y")
            o.disp, o.bypass, o.locked, o.template = r.get("disp"), r.get("bypass", False), r.get("locked", False), r.get("template", 0)
            if o.src and os.path.exists(o.src):
                o.mtime = os.path.getmtime(o.src)
            self.objs.append(o)
            self.count[o.kind] = self.count.get(o.kind, 0) + 1
        self.sel = self.objs[-1] if self.objs else None


def mtlx_names(path):
    """the materials in a MaterialX document, without the 3D engine"""
    import xml.etree.ElementTree as ET
    root = ET.parse(path).getroot()
    if root.tag != "materialx":
        raise ValueError("not a MaterialX file")
    r = [e.get("name") for e in root.iter("surfacematerial")]
    return r or [e.get("name") for e in root if e.get("type") == "surfaceshader" and e.tag not in ("nodedef", "nodegraph", "output")]
