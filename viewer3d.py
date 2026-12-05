"""Site viewer engine: a 3D model (OBJ, 3DS, STL, PLY, glTF/GLB) placed on the real terrain and neighbouring buildings of a location, with an orbit camera.

Pure Python + Qt (no numpy, no graphics card), because the installed program does not carry numpy. Everything is in metres: x = east, y = north, z = up,
origin = the spot where the building stands. A mesh is (vertices [(x, y, z)], faces [(a, b, c)], colours [(r, g, b)] one per face).
ArchiCAD: in the 3D window use File > Save as > Wavefront (.obj) (or 3D Studio .3ds). 3ds Max / Houdini: export glTF (.glb) or OBJ.
"""
import bisect
import json
import math
import os
import struct

from PySide6.QtCore import QPointF
from PySide6.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter, QPen, QPolygonF

import site_guide as S

DEFAULT = (205, 205, 205)


# ---------------------------------------------------------------- readers

def _fan(idx, faces, cols, col):
    for i in range(1, len(idx) - 1):
        faces.append((idx[0], idx[i], idx[i + 1]))
        cols.append(col)


def _read_mtl(path):
    mats = {}
    try:
        with open(path, encoding="utf-8", errors="ignore") as f:
            cur = None
            for line in f:
                p = line.split()
                if not p:
                    continue
                if p[0] == "newmtl" and len(p) > 1:
                    cur = " ".join(p[1:])
                elif p[0] == "Kd" and cur and len(p) >= 4:
                    try:
                        mats[cur] = tuple(max(0, min(255, int(float(x) * 255))) for x in p[1:4])
                    except ValueError:
                        pass
    except OSError:
        pass
    return mats


def _load_obj(path):
    verts, faces, cols, mats, cur = [], [], [], {}, DEFAULT
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            if line.startswith("v "):
                p = line.split()
                verts.append((float(p[1]), float(p[2]), float(p[3])))
            elif line.startswith("f "):
                n = len(verts)
                idx = []
                for t in line.split()[1:]:
                    i = int(t.split("/")[0])
                    idx.append(i - 1 if i > 0 else n + i)
                if len(idx) >= 3:
                    _fan(idx, faces, cols, cur)
            elif line.startswith("usemtl"):
                cur = mats.get(line[6:].strip(), DEFAULT)
            elif line.startswith("mtllib"):
                mats.update(_read_mtl(os.path.join(os.path.dirname(path), line[6:].strip())))
    return verts, faces, cols


def _load_stl(path):
    data = open(path, "rb").read()
    verts, faces, cols = [], [], []
    if len(data) >= 84 and 84 + 50 * struct.unpack("<I", data[80:84])[0] == len(data):
        n = struct.unpack("<I", data[80:84])[0]
        for i in range(n):
            o = 84 + 50 * i + 12
            v = struct.unpack("<9f", data[o:o + 36])
            b = len(verts)
            verts += [v[0:3], v[3:6], v[6:9]]
            faces.append((b, b + 1, b + 2))
            cols.append(DEFAULT)
    else:
        cur = []
        for line in data.decode("utf-8", "ignore").splitlines():
            p = line.split()
            if p and p[0] == "vertex":
                cur.append((float(p[1]), float(p[2]), float(p[3])))
                if len(cur) == 3:
                    b = len(verts)
                    verts += cur
                    faces.append((b, b + 1, b + 2))
                    cols.append(DEFAULT)
                    cur = []
    return verts, faces, cols


_PLY = {"char": "b", "uchar": "B", "short": "h", "ushort": "H", "int": "i", "uint": "I", "float": "f", "double": "d",
        "int8": "b", "uint8": "B", "int16": "h", "uint16": "H", "int32": "i", "uint32": "I", "float32": "f", "float64": "d"}


def _load_ply(path):
    data = open(path, "rb").read()
    end = data.index(b"end_header") + len(b"end_header")
    nl = data.index(b"\n", end)
    head = data[:end].decode("ascii", "ignore").splitlines()
    body = data[nl + 1:]
    fmt, elems = "ascii", []
    for line in head:
        p = line.split()
        if not p:
            continue
        if p[0] == "format":
            fmt = p[1]
        elif p[0] == "element":
            elems.append([p[1], int(p[2]), []])
        elif p[0] == "property" and elems:
            elems[-1][2].append(p[1:])
    verts, faces, cols = [], [], []
    if fmt == "ascii":
        toks = body.decode("ascii", "ignore").split()
        pos = 0
        for name, cnt, props in elems:
            for _ in range(cnt):
                if name == "vertex":
                    vals = toks[pos:pos + len(props)]
                    pos += len(props)
                    names = [q[-1] for q in props]
                    verts.append((float(vals[names.index("x")]), float(vals[names.index("y")]), float(vals[names.index("z")])))
                elif name == "face":
                    n = int(toks[pos])
                    idx = [int(x) for x in toks[pos + 1:pos + 1 + n]]
                    pos += 1 + n + (len(props) - 1)
                    _fan(idx, faces, cols, DEFAULT)
                else:
                    pos += len(props)
    else:
        en = "<" if "little" in fmt else ">"
        pos = 0
        for name, cnt, props in elems:
            for _ in range(cnt):
                vals = {}
                for q in props:
                    if q[0] == "list":
                        c = struct.unpack_from(en + _PLY[q[1]], body, pos)[0]
                        pos += struct.calcsize(_PLY[q[1]])
                        lst = struct.unpack_from(en + str(c) + _PLY[q[2]], body, pos)
                        pos += struct.calcsize(_PLY[q[2]]) * c
                        vals[q[-1]] = lst
                    else:
                        c = _PLY[q[0]]
                        vals[q[-1]] = struct.unpack_from(en + c, body, pos)[0]
                        pos += struct.calcsize(c)
                if name == "vertex":
                    verts.append((float(vals["x"]), float(vals["y"]), float(vals["z"])))
                elif name == "face":
                    _fan(list(vals.get("vertex_indices") or vals.get("vertex_index") or ()), faces, cols, DEFAULT)
    return verts, faces, cols


def _load_3ds(path):
    data = open(path, "rb").read()
    verts, faces, cols, mats = [], [], [], {}

    def chunks(a, b):
        while a + 6 <= b:
            cid, ln = struct.unpack_from("<HI", data, a)
            if ln < 6:
                return
            yield cid, a + 6, min(a + ln, b)
            a += ln

    def color(a, b):
        for cid, s, _e in chunks(a, b):
            if cid == 0x0011:
                return tuple(data[s:s + 3])
            if cid == 0x0010:
                return tuple(max(0, min(255, int(x * 255))) for x in struct.unpack_from("<3f", data, s))
        return None

    def walk(a, b):
        for cid, s, e in chunks(a, b):
            if cid in (0x4D4D, 0x3D3D, 0x4000):
                if cid == 0x4000:
                    s = data.index(b"\x00", s) + 1                    # the object's name
                walk(s, e)
            elif cid == 0xAFFF:                                       # a material
                name, col = "", None
                for c2, s2, e2 in chunks(s, e):
                    if c2 == 0xA000:
                        name = data[s2:data.index(b"\x00", s2)].decode("latin-1")
                    elif c2 == 0xA020:
                        col = color(s2, e2)
                if name and col:
                    mats[name] = col
            elif cid == 0x4100:                                       # a mesh
                local_v, local_f, face_cols = [], [], []
                for c2, s2, e2 in chunks(s, e):
                    if c2 == 0x4110:
                        n = struct.unpack_from("<H", data, s2)[0]
                        local_v = [struct.unpack_from("<3f", data, s2 + 2 + 12 * i) for i in range(n)]
                    elif c2 == 0x4120:
                        n = struct.unpack_from("<H", data, s2)[0]
                        local_f = [struct.unpack_from("<3H", data, s2 + 2 + 8 * i) for i in range(n)]
                        face_cols = [DEFAULT] * n
                        for c3, s3, _e3 in chunks(s2 + 2 + 8 * n, e2):
                            if c3 == 0x4130:                          # the faces that use one material
                                z = data.index(b"\x00", s3)
                                col = mats.get(data[s3:z].decode("latin-1"), DEFAULT)
                                m = struct.unpack_from("<H", data, z + 1)[0]
                                for k in range(m):
                                    fi = struct.unpack_from("<H", data, z + 3 + 2 * k)[0]
                                    if fi < n:
                                        face_cols[fi] = col
                base = len(verts)
                verts.extend(local_v)
                for (i, j, k), col in zip(local_f, face_cols):
                    faces.append((base + i, base + j, base + k))
                    cols.append(col)
    walk(0, len(data))
    return verts, faces, cols


def _mat_mul(a, b):
    return [sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4)) for r in range(4) for c in range(4)]


def _trs(t, r, s):
    x, y, z, w = r
    xx, yy, zz, xy, xz, yz, wx, wy, wz = x * x, y * y, z * z, x * y, x * z, y * z, w * x, w * y, w * z
    return [s[0] * (1 - 2 * (yy + zz)), s[0] * 2 * (xy + wz), s[0] * 2 * (xz - wy), 0,
            s[1] * 2 * (xy - wz), s[1] * (1 - 2 * (xx + zz)), s[1] * 2 * (yz + wx), 0,
            s[2] * 2 * (xz + wy), s[2] * 2 * (yz - wx), s[2] * (1 - 2 * (xx + yy)), 0,
            t[0], t[1], t[2], 1]


def _load_gltf(path):
    raw = open(path, "rb").read()
    base = os.path.dirname(path)
    bins = []
    if raw[:4] == b"glTF":
        ln = struct.unpack_from("<I", raw, 8)[0]
        pos, js = 12, None
        while pos < min(ln, len(raw)):
            cl, ct = struct.unpack_from("<II", raw, pos)
            chunk = raw[pos + 8:pos + 8 + cl]
            if ct == 0x4E4F534A:
                js = json.loads(chunk.decode("utf-8"))
            elif ct == 0x004E4942:
                bins.append(chunk)
            pos += 8 + cl + (-cl % 4)
    else:
        js = json.loads(raw.decode("utf-8"))
    buffers = []
    for b in js.get("buffers", []):
        uri = b.get("uri")
        if uri is None:
            buffers.append(bins[0] if bins else b"")
        elif uri.startswith("data:"):
            import base64
            buffers.append(base64.b64decode(uri.split(",", 1)[1]))
        else:
            import urllib.parse
            buffers.append(open(os.path.join(base, urllib.parse.unquote(uri)), "rb").read())
    sizes = {5120: ("b", 1), 5121: ("B", 1), 5122: ("h", 2), 5123: ("H", 2), 5125: ("I", 4), 5126: ("f", 4)}
    ncomp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}

    def accessor(i):
        a = js["accessors"][i]
        bv = js["bufferViews"][a["bufferView"]]
        fmt, sz = sizes[a["componentType"]]
        n, nc = a["count"], ncomp[a["type"]]
        stride = bv.get("byteStride") or sz * nc
        o = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
        buf = buffers[bv["buffer"]]
        return [struct.unpack_from("<" + fmt * nc, buf, o + k * stride) for k in range(n)]

    verts, faces, cols = [], [], []

    def mat_color(m):
        try:
            c = js["materials"][m]["pbrMetallicRoughness"]["baseColorFactor"]
            return tuple(int(max(0.0, min(1.0, x)) ** (1 / 2.2) * 255) for x in c[:3])
        except Exception:
            return DEFAULT

    def visit(ni, parent):
        node = js["nodes"][ni]
        m = list(node["matrix"]) if "matrix" in node else _trs(node.get("translation", (0, 0, 0)), node.get("rotation", (0, 0, 0, 1)), node.get("scale", (1, 1, 1)))
        w = _mat_mul(m, parent)
        if "mesh" in node:
            for prim in js["meshes"][node["mesh"]].get("primitives", []):
                if prim.get("mode", 4) != 4 or "POSITION" not in prim.get("attributes", {}):
                    continue
                pos = accessor(prim["attributes"]["POSITION"])
                b = len(verts)
                for x, y, z in pos:
                    verts.append((x * w[0] + y * w[4] + z * w[8] + w[12], x * w[1] + y * w[5] + z * w[9] + w[13], x * w[2] + y * w[6] + z * w[10] + w[14]))
                idx = [t[0] for t in accessor(prim["indices"])] if "indices" in prim else list(range(len(pos)))
                col = mat_color(prim["material"]) if "material" in prim else DEFAULT
                for k in range(0, len(idx) - 2, 3):
                    faces.append((b + idx[k], b + idx[k + 1], b + idx[k + 2]))
                    cols.append(col)
        for ch in node.get("children", []):
            visit(ch, w)

    ident = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]
    scenes = js.get("scenes") or []
    roots = scenes[js.get("scene", 0)].get("nodes", []) if scenes else []
    if not roots:
        children = {c for n in js.get("nodes", []) for c in n.get("children", [])}
        roots = [i for i in range(len(js.get("nodes", []))) if i not in children]
    for r in roots:
        visit(r, ident)
    return [(x, -z, y) for x, y, z in verts], faces, cols                    # glTF is y-up: make it z-up


def load_model(path, y_up=False):
    """(vertices, faces, colours, info text), in metres, z up, as read (not yet centred)."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".ifc":
        raise RuntimeError("IFC files cannot be read here. In ArchiCAD open the 3D window and use File > Save as > Wavefront (.obj) (or 3D Studio .3ds), then open that file.")
    loaders = {".obj": _load_obj, ".stl": _load_stl, ".ply": _load_ply, ".3ds": _load_3ds, ".glb": _load_gltf, ".gltf": _load_gltf}
    if ext not in loaders:
        raise RuntimeError("That file type is not supported. Use OBJ, 3DS, STL, PLY or glTF (GLB). For FBX, export glTF or OBJ from your program.")
    v, f, c = loaders[ext](path)
    keep = [i for i, t in enumerate(f) if min(t) >= 0 and max(t) < len(v)]
    f, c = [f[i] for i in keep], [c[i] for i in keep]
    if not v or not f:
        raise RuntimeError("That file has no 3D surfaces in it.")
    if y_up and ext not in (".glb", ".gltf"):
        v = [(x, -z, y) for x, y, z in v]
    size = [max(p[i] for p in v) - min(p[i] for p in v) for i in range(3)]
    scale, note = 1.0, ""
    big = max(size)
    if big > 400:                                                   # a house is never 400 m wide: it is in millimetres
        scale, note = 0.001, " (looked like millimetres, scaled to metres)"
    elif big < 0.5:
        scale, note = 1000.0, " (looked like kilometres, scaled to metres)"
    if scale != 1.0:
        v = [(x * scale, y * scale, z * scale) for x, y, z in v]
        size = [s * scale for s in size]
    info = "%d triangles, %.1f x %.1f m on the ground, %.1f m tall%s" % (len(f), size[0], size[1], size[2], note)
    return v, f, c, info


def center_on_footprint(mesh):
    v, f, c = mesh
    xs, ys = [p[0] for p in v], [p[1] for p in v]
    cx, cy = (max(xs) + min(xs)) / 2.0, (max(ys) + min(ys)) / 2.0
    return [(x - cx, y - cy, z) for x, y, z in v], f, c


def min_z(mesh):
    return min(p[2] for p in mesh[0])


def max_dim(mesh):
    v = mesh[0]
    return max(max(p[i] for p in v) - min(p[i] for p in v) for i in range(3))


# ---------------------------------------------------------------- the site around it

def terrain_mesh(lat, lon, half=500.0, step=12.5):
    """A grid of terrain around the building spot: (mesh, ground elevation at the spot, grid for height lookups)."""
    terr = S.Terrain()
    n = int(2 * half / step) + 1
    es = [-half + i * (2 * half / (n - 1)) for i in range(n)]
    pts, keys = {}, set()
    for j, nn in enumerate(es):
        for i, ee in enumerate(es):
            b, d = S.bearing_dist(ee, nn)
            la, lo = S.dest(lat, lon, b, d) if d > 0 else (lat, lon)
            pts[(i, j)] = (la, lo)
            x, y = S.tile_of(la, lo, 13)
            keys.add((13, int(x) % 8192, int(y)))
    terr.prefetch(keys)
    z0 = terr.elev(lat, lon, 13)
    if z0 is None:
        raise RuntimeError("Could not read terrain data for this place. Check the coordinates and your internet connection.")
    zs = [[0.0] * n for _ in range(n)]
    for (i, j), (la, lo) in pts.items():
        e = terr.elev(la, lo, 13)
        zs[j][i] = (e if e is not None else z0) - z0
    verts = [(es[i], es[j], zs[j][i]) for j in range(n) for i in range(n)]
    faces, cols = [], []
    lo_z = min(min(r) for r in zs)
    span = max(1.0, max(max(r) for r in zs) - lo_z)
    for j in range(n - 1):
        for i in range(n - 1):
            a, b, c, d = j * n + i, j * n + i + 1, (j + 1) * n + i, (j + 1) * n + i + 1
            for tri in ((a, b, c), (b, d, c)):
                t = max(0.0, min(1.0, (sum(verts[k][2] for k in tri) / 3.0 - lo_z) / span))
                faces.append(tri)
                cols.append((int(150 + 26 * t), int(168 - 8 * t), int(120 + 10 * t)))
    return (verts, faces, cols), z0, (es, zs)


def ground_at(grid, x, y):
    """Terrain height (relative to the building spot) at east x, north y."""
    es, zs = grid
    n = len(es)
    if n < 2:
        return 0.0
    step = es[1] - es[0]
    gx, gy = (x - es[0]) / step, (y - es[0]) / step
    i, j = max(0, min(n - 2, int(math.floor(gx)))), max(0, min(n - 2, int(math.floor(gy))))
    fx, fy = max(0.0, min(1.0, gx - i)), max(0.0, min(1.0, gy - j))
    return (zs[j][i] * (1 - fx) + zs[j][i + 1] * fx) * (1 - fy) + (zs[j + 1][i] * (1 - fx) + zs[j + 1][i + 1] * fx) * fy


def building_meshes(blds, lat, lon, ground):
    """Extrudes OpenStreetMap footprints into simple blocks."""
    verts, faces, cols = [], [], []
    for b in blds:
        loc = [S.to_local(lat, lon, la, lo) for la, lo in b["poly"]]
        if loc[0] == loc[-1]:
            loc = loc[:-1]
        n = len(loc)
        if n < 3:
            continue
        z0 = (b.get("ground", ground) or ground) - ground
        h = b["height"]
        off = len(verts)
        verts += [(x, y, z0) for x, y in loc] + [(x, y, z0 + h) for x, y in loc]
        for i in range(n):
            j = (i + 1) % n
            faces += [(off + i, off + j, off + n + j), (off + i, off + n + j, off + n + i)]
        for i in range(1, n - 1):
            faces.append((off + n, off + n + i, off + n + i + 1))
        cols += [(190, 190, 190)] * (2 * n + n - 2)
    return verts, faces, cols


def outline_mesh(poly, grid, width=0.3, lift=0.08, step=2.0):
    """A thin red ribbon along the stand's boundary, lying on the terrain."""
    verts, faces, cols = [], [], []
    n = len(poly)
    for i in range(n):
        (x0, y0), (x1, y1) = poly[i], poly[(i + 1) % n]
        ln = math.hypot(x1 - x0, y1 - y0)
        if ln < 0.01:
            continue
        k = max(1, int(ln / step))
        nx, ny = -(y1 - y0) / ln * width / 2.0, (x1 - x0) / ln * width / 2.0
        prev = None
        for j in range(k + 1):
            t = j / float(k)
            x, y = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            z = ground_at(grid, x, y) + lift
            a, b = len(verts), len(verts) + 1
            verts += [(x - nx, y - ny, z), (x + nx, y + ny, z)]
            if prev is not None:
                faces += [(prev, prev + 1, b), (prev, b, a)]
                cols += [(225, 50, 35)] * 2
            prev = a
    return verts, faces, cols


def transform(mesh, yaw_deg, offset, scale=1.0):
    """Places a model: scale, turn about the vertical axis, move."""
    v, f, c = mesh
    a = math.radians(yaw_deg)
    co, si = math.cos(a), math.sin(a)
    ox, oy, oz = offset
    return [((x * co - y * si) * scale + ox, (x * si + y * co) * scale + oy, z * scale + oz) for x, y, z in v], f, c


# ---------------------------------------------------------------- camera and renderer

class Camera:
    def __init__(self, target=(0.0, 0.0, 3.0), yaw=210.0, pitch=12.0, dist=45.0, fov=60.0):
        self.target, self.yaw, self.pitch, self.dist, self.fov = tuple(target), yaw, pitch, dist, fov

    def eye(self):
        y, p = math.radians(self.yaw), math.radians(self.pitch)
        t = self.target
        return (t[0] + math.sin(y) * math.cos(p) * self.dist, t[1] + math.cos(y) * math.cos(p) * self.dist, t[2] + math.sin(p) * self.dist)

    def heading(self):
        e, t = self.eye(), self.target
        return (math.degrees(math.atan2(t[0] - e[0], t[1] - e[1])) + 360.0) % 360.0

    def basis(self):
        e, t = self.eye(), self.target
        fx, fy, fz = t[0] - e[0], t[1] - e[1], t[2] - e[2]
        ln = math.sqrt(fx * fx + fy * fy + fz * fz) or 1.0
        fx, fy, fz = fx / ln, fy / ln, fz / ln
        rx, ry = fy, -fx                                            # forward x (0,0,1)
        rl = math.hypot(rx, ry) or 1.0
        rx, ry = rx / rl, ry / rl
        up = (ry * fz, -rx * fz, rx * fy - ry * fx)                 # right x forward
        return e, (rx, ry, 0.0), up, (fx, fy, fz)

    def orbit(self, dyaw, dpitch):
        self.yaw = (self.yaw + dyaw) % 360.0
        self.pitch = max(-5.0, min(85.0, self.pitch + dpitch))

    def zoom(self, k):
        self.dist = max(3.0, min(3000.0, self.dist * k))

    def pan(self, dx, dy):
        _e, r, u, _f = self.basis()
        t = self.target
        self.target = (t[0] + r[0] * dx + u[0] * dy, t[1] + r[1] * dx + u[1] * dy, t[2] + r[2] * dx + u[2] * dy)


def skyline_360(lat, lon, h_cam, km=30.0, step=1.0):
    """The skyline all the way round (one value per degree of compass)."""
    return S.skyline(S.Terrain(), lat, lon, h_cam, 180.0, 358.0, km * 1000.0, step)


def make_backdrop(profile):
    """The real hills on the horizon, as a function the renderer calls (painter, W, H, camera, focal length)."""
    if not profile:
        return None
    pr = sorted((p["bearing"] % 360.0, p["ang"], p["dist"]) for p in profile)
    bs = [p[0] for p in pr]

    def interp(b, k):
        i = bisect.bisect_left(bs, b)
        lo, hi = pr[(i - 1) % len(pr)], pr[i % len(pr)]
        b0, b1 = lo[0], hi[0]
        if b1 <= b0:
            b1 += 360.0
        bb = b if b >= b0 else b + 360.0
        t = (bb - b0) / (b1 - b0) if b1 != b0 else 0.0
        return lo[k] * (1 - t) + hi[k] * t

    def fn(p, W, H, cam, f):
        horizon = H / 2.0 - f * math.tan(math.radians(cam.pitch))
        head = cam.heading()
        step = max(2, W // 400)
        for x in range(0, W, step):
            b = (head + math.degrees(math.atan((x + step / 2.0 - W / 2.0) / f))) % 360.0
            ang, d = interp(b, 1), interp(b, 2)
            top = horizon - f * math.tan(math.radians(ang))
            t = max(0.0, min(1.0, d / 25000.0))
            p.fillRect(x, int(top), step, int(horizon - top) + 3, QColor(int(92 + 84 * t), int(104 + 86 * t), int(108 + 88 * t)))
    return fn


def _clip(poly, axis, lim):
    """Keeps the part of a polygon whose coordinate `axis` is at least `lim` (points are (right, up, forward, world height))."""
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ina, inb = a[axis] >= lim, b[axis] >= lim
        if ina:
            out.append(a)
        if ina != inb:
            t = (lim - a[axis]) / (b[axis] - a[axis])
            out.append(tuple(a[k] + (b[k] - a[k]) * t for k in range(4)))
    return out


def render(parts, cam, W, H, backdrop=None, lod=False):
    """parts: list of (mesh, kind) with kind 'terrain' (drawn first) or 'solid'; a solid may carry a ground clip height as a third item (the part of it below is cut off).
    Painter's algorithm (far to near) with simple sun shading. Returns a QImage."""
    img = QImage(W, H, QImage.Format.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    f = (W / 2.0) / math.tan(math.radians(cam.fov / 2.0))
    horizon = H / 2.0 - f * math.tan(math.radians(cam.pitch))
    g = QLinearGradient(0, 0, 0, max(1.0, min(float(H), horizon)))
    g.setColorAt(0, QColor(196, 214, 236))
    g.setColorAt(1, QColor(238, 243, 248))
    p.fillRect(0, 0, W, H, QBrush(g))
    if horizon < H:
        p.fillRect(0, max(0, int(horizon)), W, H - max(0, int(horizon)), QColor(150, 168, 120))
    if backdrop is not None:
        backdrop(p, W, H, cam, f)
    eye, r, u, fw = cam.basis()
    sun = (0.45, -0.35, 0.82)
    sl = math.sqrt(sum(s * s for s in sun))
    sun_c = tuple((sun[0] * a[0] + sun[1] * a[1] + sun[2] * a[2]) / sl for a in (r, u, fw))
    ex, ey, ez = eye
    cx0, cy0 = W / 2.0, H / 2.0
    NEAR = 0.3
    order = [x for x in parts if x[1] == "terrain"] + [x for x in parts if x[1] != "terrain"]
    tris = {"terrain": [], "solid": []}
    for part in order:
        (v, fa, col), kind = part[0], part[1]
        clipz = part[2] if len(part) > 2 else None
        if kind != "terrain" and lod and len(fa) > 40000:                       # a very heavy model while dragging: its bounding box stands in for it
            xs, ys, zs = [q[0] for q in v], [q[1] for q in v], [q[2] for q in v]
            x0, x1, y0, y1, z0, z1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
            v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
            fa = [(0, 1, 3), (0, 3, 2), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 3, 7), (1, 7, 5)]
            col = [(200, 200, 200)] * len(fa)
        cv = []
        for x, y, z in v:
            dx, dy, dz = x - ex, y - ey, z - ez
            cv.append((dx * r[0] + dy * r[1], dx * u[0] + dy * u[1] + dz * u[2], dx * fw[0] + dy * fw[1] + dz * fw[2], z))
        out = tris["terrain" if kind == "terrain" else "solid"]
        for t, c in zip(fa, col):
            a, b, d = cv[t[0]], cv[t[1]], cv[t[2]]
            if clipz is not None and a[3] < clipz and b[3] < clipz and d[3] < clipz:
                continue
            poly = [a, b, d]
            if clipz is not None and (a[3] < clipz or b[3] < clipz or d[3] < clipz):
                poly = _clip(poly, 3, clipz)
                if len(poly) < 3:
                    continue
            if min(q[2] for q in poly) < NEAR:
                poly = _clip(poly, 2, NEAR)
                if len(poly) < 3:
                    continue
            nx = (b[1] - a[1]) * (d[2] - a[2]) - (b[2] - a[2]) * (d[1] - a[1])
            ny = (b[2] - a[2]) * (d[0] - a[0]) - (b[0] - a[0]) * (d[2] - a[2])
            nz = (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0])
            nl = math.sqrt(nx * nx + ny * ny + nz * nz)
            if nl < 1e-9:
                continue
            lam = abs(nx * sun_c[0] + ny * sun_c[1] + nz * sun_c[2]) / nl
            out.append((sum(q[2] for q in poly) / len(poly), poly, c, 0.42 + 0.58 * lam))
    cache = {}
    for key in ("terrain", "solid"):
        lst = tris[key]
        lst.sort(key=lambda t: -t[0])
        for _depth, poly, c, sh in lst:
            ck = (c, int(sh * 40))
            br = cache.get(ck)
            if br is None:
                colr = QColor(int(c[0] * sh), int(c[1] * sh), int(c[2] * sh))
                br = cache[ck] = (QBrush(colr), QPen(colr, 1))
            p.setBrush(br[0])
            p.setPen(br[1])
            p.drawPolygon(QPolygonF([QPointF(cx0 + f * q[0] / q[2], cy0 - f * q[1] / q[2]) for q in poly]))
    p.end()
    return img
