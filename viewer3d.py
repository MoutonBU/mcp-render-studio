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

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QImage, QLinearGradient, QPainter, QPen, QPolygonF, QTransform

import site_guide as S

DEFAULT = (205, 205, 205)


class Mesh:
    """Vertices, triangles and one colour per triangle; optionally texture coordinates per triangle corner (uv), a texture number per triangle (tx, -1 = none) and the textures."""
    __slots__ = ("v", "f", "c", "uv", "tx", "tex", "ref")

    def __init__(self, v, f, c, uv=None, tx=None, tex=None):
        self.v, self.f, self.c, self.uv, self.tx, self.tex = v, f, c, uv, tx, tex or []
        self.ref = None                                  # the same mesh with its big triangles split (made when first drawn)

    def __iter__(self):
        return iter((self.v, self.f, self.c))

    def __getitem__(self, i):
        return (self.v, self.f, self.c)[i]

    def __len__(self):
        return 3

    def moved(self, v):
        return Mesh(v, self.f, self.c, self.uv, self.tx, self.tex)


def refined(m, max_edge=9.0):
    """The mesh with every triangle longer than max_edge split into smaller ones, so far-to-near drawing keeps big ground and wall faces in the right order."""
    if m.ref is not None:
        return m.ref
    v = list(m.v)
    fa, cols, uvs, txs = [], [], ([] if m.uv is not None else None), ([] if m.tx is not None else None)
    mid_cache = {}

    def mid(i, j):
        k = (i, j) if i < j else (j, i)
        r = mid_cache.get(k)
        if r is None:
            a, b = v[i], v[j]
            v.append(((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0, (a[2] + b[2]) / 2.0))
            r = mid_cache[k] = len(v) - 1
        return r

    def split(t, uv, col, tx, depth):
        a, b, c = t
        pa, pb, pc = v[a], v[b], v[c]
        le = max(math.dist(pa, pb), math.dist(pb, pc), math.dist(pc, pa))
        if le <= max_edge or depth >= 4:
            fa.append(t)
            cols.append(col)
            if uvs is not None:
                uvs.append(uv)
            if txs is not None:
                txs.append(tx)
            return
        ab, bc, ca = mid(a, b), mid(b, c), mid(c, a)
        if uv is not None:
            mu = lambda p, q: ((p[0] + q[0]) / 2.0, (p[1] + q[1]) / 2.0)
            uab, ubc, uca = mu(uv[0], uv[1]), mu(uv[1], uv[2]), mu(uv[2], uv[0])
            subs = (((a, ab, ca), (uv[0], uab, uca)), ((ab, b, bc), (uab, uv[1], ubc)), ((ca, bc, c), (uca, ubc, uv[2])), ((ab, bc, ca), (uab, ubc, uca)))
        else:
            subs = (((a, ab, ca), None), ((ab, b, bc), None), ((ca, bc, c), None), ((ab, bc, ca), None))
        for tt, uu in subs:
            split(tt, uu, col, tx, depth + 1)
    for k, t in enumerate(m.f):
        split(t, m.uv[k] if m.uv is not None else None, m.c[k], m.tx[k] if m.tx is not None else None, 0)
    m.ref = Mesh(v, fa, cols, uvs, txs, m.tex)
    return m.ref


def as_mesh(m):
    return m if isinstance(m, Mesh) else Mesh(*m)


# ---------------------------------------------------------------- readers

def _fan(idx, faces, cols, col):
    for i in range(1, len(idx) - 1):
        faces.append((idx[0], idx[i], idx[i + 1]))
        cols.append(col)


def _read_mtl(path):
    """{material name: (colour, texture file or None)}"""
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
                    mats[cur] = [DEFAULT, None]
                elif p[0] == "Kd" and cur and len(p) >= 4:
                    try:
                        mats[cur][0] = tuple(max(0, min(255, int(float(x) * 255))) for x in p[1:4])
                    except ValueError:
                        pass
                elif p[0] == "map_Kd" and cur and len(p) >= 2:
                    mats[cur][1] = line.split(None, 1)[1].strip().split(" -")[0].strip().strip('"').replace("\\", "/") if len(p) == 2 else p[-1].replace("\\", "/")
    except OSError:
        pass
    return {k: (v[0], v[1]) for k, v in mats.items()}


class _Textures:
    """Loads each texture picture once (shrunk to at most 1024 px) and tells its average colour."""

    def __init__(self, base):
        self.base, self.idx, self.imgs, self.avg = base, {}, [], []

    def get(self, name):
        if not name:
            return -1
        key = name.lower()
        if key in self.idx:
            return self.idx[key]
        img = None
        for cand in (os.path.join(self.base, name), os.path.join(self.base, os.path.basename(name)), os.path.join(self.base, "textures", os.path.basename(name))):
            if os.path.exists(cand):
                img = QImage(cand)
                break
        if img is None or img.isNull():
            self.idx[key] = -1
            return -1
        if max(img.width(), img.height()) > 1024:
            img = img.scaled(1024, 1024, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        img = img.convertToFormat(QImage.Format.Format_RGB32)
        one = img.scaled(1, 1, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation).pixelColor(0, 0)
        self.imgs.append(img)
        self.avg.append((one.red(), one.green(), one.blue()))
        self.idx[key] = len(self.imgs) - 1
        return self.idx[key]


def _load_obj(path):
    verts, faces, cols, uvs, txs, vts = [], [], [], [], [], []
    mats = {}
    texs = _Textures(os.path.dirname(path))
    cur, cur_tx = DEFAULT, -1
    with open(path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            if line.startswith("v "):
                p = line.split()
                verts.append((float(p[1]), float(p[2]), float(p[3])))
            elif line.startswith("vt "):
                p = line.split()
                vts.append((float(p[1]), float(p[2]) if len(p) > 2 else 0.0))
            elif line.startswith("f "):
                n, nt = len(verts), len(vts)
                idx, uv = [], []
                for t in line.split()[1:]:
                    q = t.split("/")
                    i = int(q[0])
                    idx.append(i - 1 if i > 0 else n + i)
                    if len(q) > 1 and q[1]:
                        j = int(q[1])
                        j = j - 1 if j > 0 else nt + j
                        uv.append(vts[j] if 0 <= j < nt else (0.0, 0.0))
                    else:
                        uv.append((0.0, 0.0))
                for i in range(1, len(idx) - 1):
                    faces.append((idx[0], idx[i], idx[i + 1]))
                    cols.append(cur)
                    uvs.append((uv[0], uv[i], uv[i + 1]))
                    txs.append(cur_tx)
            elif line.startswith("usemtl"):
                col, tname = mats.get(line[6:].strip(), (DEFAULT, None))
                cur_tx = texs.get(tname)
                cur = texs.avg[cur_tx] if cur_tx >= 0 else col
            elif line.startswith("mtllib"):
                mats.update(_read_mtl(os.path.join(os.path.dirname(path), line[6:].strip())))
    return verts, faces, cols, (uvs, txs, texs.imgs) if texs.imgs else None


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
    return verts, faces, cols, None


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
    return verts, faces, cols, None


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
    return verts, faces, cols, None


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
    return [(x, -z, y) for x, y, z in verts], faces, cols, None                    # glTF is y-up: make it z-up


def _ifc_cache_file(path):
    """Where the finished triangles of this IFC are kept (named by the file's path, size and date), so opening the same model again is instant."""
    import hashlib
    try:
        import mot_studio_render as M
        st = os.stat(path)
        key = hashlib.sha1(("%s|%d|%d|v5|%d" % (os.path.abspath(path), st.st_size, int(st.st_mtime), _ac_stamp())).encode("utf-8")).hexdigest()[:20]
        return os.path.join(M.DATA_DIR, "ifc_cache", key + ".npz")
    except Exception:
        return ""


LAST_IFC_NOTE = [""]
UNMATCHED = set()
_AC = {}


def _ac_file():
    try:
        import mot_studio_render as M
        return os.path.join(M.DATA_DIR, "archicad_surfaces.json")
    except Exception:
        return ""


def _ac_stamp():
    try:
        return int(os.stat(_ac_file()).st_mtime)
    except Exception:
        return 0


def _ac_surfaces():
    """ArchiCAD's own surface colours {name lower: (r, g, b)} from archicad_surfaces.json (read from the open project), so the IFC gets the colours ArchiCAD shows, not the flat fallback colour of the export."""
    st = _ac_stamp()
    if _AC.get("stamp") != st:
        d = {}
        try:
            import json
            with open(_ac_file(), encoding="utf-8") as f:
                for k, v in json.load(f).items():
                    d[k.strip().lower()] = tuple(int(x) for x in v["rgb"])
        except Exception:
            d = {}
        _AC["stamp"], _AC["map"] = st, d
    return _AC["map"]


def _ac_lookup(name):
    mp = _ac_surfaces()
    if not mp or not name:
        return None
    n = name.strip().lower()
    if n in mp:
        return mp[n]
    for sep in ("/", "|", ":"):
        for part in n.split(sep):
            if part.strip() in mp:
                return mp[part.strip()]
    return None


def _ifc_colour(m):
    try:
        d = m.diffuse
        try:
            return (int(d.r() * 255), int(d.g() * 255), int(d.b() * 255))
        except Exception:
            return (int(d[0] * 255), int(d[1] * 255), int(d[2] * 255))
    except Exception:
        return DEFAULT


def _ifc_rgba(m):
    """The material's colour as the model has it, plus how see-through it is (255 = solid). Glass is found by the style's transparency or by a name like glass / glazing."""
    r, g, b = _ifc_colour(m)
    try:
        ac = _ac_lookup(str(getattr(m, "name", "") or ""))
        if ac:
            r, g, b = ac
        else:
            UNMATCHED.add(str(getattr(m, "name", "") or ""))
    except Exception:
        pass
    a = 1.0
    try:
        t = m.transparency
        if t is not None and t == t and 0.0 < float(t) < 1.0:
            a = 1.0 - float(t)
    except Exception:
        pass
    try:
        nm = str(getattr(m, "name", "") or "").lower()
        if a > 0.6 and any(k in nm for k in ("glass", "glas", "glazing", "vidro", "verre", "vitr")):
            a = 0.3
    except Exception:
        pass
    return (r, g, b, int(max(0.12, min(1.0, a)) * 255))


def _load_ifc(path, progress=None):
    v, fa, col = _ifc_arrays(path, progress)
    return v.tolist(), fa.tolist(), [tuple(c[:3]) for c in col.tolist()], None




def load_ifc_soup(path, y_up=False, progress=None):
    """(soup, info) of an IFC straight from numpy arrays (no slow list conversion): soup = (vertices, faces, one colour per face), metres, z up."""
    import numpy as np
    LAST_IFC_NOTE[0] = ""
    v, f, c = _ifc_arrays(path, progress)
    v = v.astype(np.float32)
    if y_up:
        v = np.stack([v[:, 0], -v[:, 2], v[:, 1]], axis=1)
    size = v.max(axis=0) - v.min(axis=0)
    scale, note = 1.0, ""
    if float(size.max()) > 400:
        scale, note = 0.001, " (looked like millimetres, scaled to metres)"
    elif float(size.max()) < 0.5:
        scale, note = 1000.0, " (looked like kilometres, scaled to metres)"
    if scale != 1.0:
        v = v * np.float32(scale)
        size = size * scale
    info = "%d triangles, %.1f x %.1f m on the ground, %.1f m tall%s" % (len(f), size[0], size[1], size[2], note) + LAST_IFC_NOTE[0]
    return (v, f.astype(np.int64), c.astype(np.uint8)), info                 # c is red, green, blue, opacity per triangle (opacity 255 = solid)


def _ifc_arrays(path, progress=None):
    """An IFC model (ArchiCAD: File > Save as > IFC) read with ifcopenshell: every building element in world coordinates, metres, each triangle in its material colour. Spaces and openings are left out.
    All processor cores read the elements at once (the geometry kernel is the slow part and cannot use the graphics card), and the result is kept on disk, so the same model opens instantly the next time."""
    import numpy as np
    cf = _ifc_cache_file(path)
    try:
        if cf and os.path.isfile(cf):
            if progress:
                progress("Opening cached IFC geometry…")
            with np.load(cf,allow_pickle=False) as z:
                LAST_IFC_NOTE[0] = str(z["note"]) if "note" in z else ""
                return z["v"], z["f"], z["c"]
    except Exception:
        pass
    try:
        import ifcopenshell
        import ifcopenshell.geom as geom
    except Exception:
        raise RuntimeError("IFC files need the ifcopenshell part, which is missing in this install. In ArchiCAD use File > Save as > Wavefront (.obj) or glTF instead.")
    if progress:
        progress("Reading the IFC file...")
    f = ifcopenshell.open(path)
    st = geom.settings()
    st.set("use-world-coords", True)
    skip = ("IfcSpace", "IfcOpeningElement", "IfcAnnotation", "IfcGrid", "IfcVirtualElement")
    # Archicad exports composite parents with just a plan axis. Their children
    # carry the 3D solids and must be included independently.
    expected = [el for el in f.by_type("IfcProduct") if el.is_a() not in skip
                and el.Representation and any(r.RepresentationType!="Curve2D"
                for r in el.Representation.Representations)]
    if not expected:
        raise RuntimeError("This IFC contains no supported 3D representations.")
    if progress:
        progress(f"Converting {len(expected)} IFC elements to 3D…")
    V, F, C = [], [], []
    base = [0]

    def add(g):
        vs = np.asarray(g.verts, dtype=np.float32).reshape(-1, 3)
        fs = np.asarray(g.faces, dtype=np.int64).reshape(-1, 3)
        if not len(vs) or not len(fs):
            return
        cols = np.array([_ifc_rgba(m) for m in g.materials] or [DEFAULT + (255,)], dtype=np.uint8)
        mids = np.asarray(g.material_ids, dtype=np.int64)
        if len(mids) < len(fs):
            mids = np.concatenate([mids, np.full(len(fs) - len(mids), -1)])
        mids = mids[:len(fs)]
        cc = np.where(((mids >= 0) & (mids < len(cols)))[:, None], cols[np.clip(mids, 0, len(cols) - 1)], np.array(DEFAULT + (255,), dtype=np.uint8)[None, :])
        V.append(vs)
        F.append(fs + base[0])
        C.append(cc.astype(np.uint8))
        base[0] += len(vs)
        return True
    done_ids = set()
    errs = []
    try:
        nthreads = max(1, min(16, (os.cpu_count() or 2)))
        options = {}
        available = getattr(geom,"has_geometry_library",lambda name:False)
        if available("manifold"):
            # Prefer mesh operations for complex cuts, retaining the CAD kernel
            # for shapes that the mesh kernels cannot convert.
            options["geometry_library"] = ("hybrid-cgal-simple-manifold-opencascade"
                                           if available("cgal-simple") else "hybrid-manifold-opencascade")
        it = geom.iterator(st,f,nthreads,include=expected,**options)
        if it.initialize():
            while True:
                sh = it.get()
                try:
                    if add(sh.geometry):
                        done_ids.add(int(sh.id))
                except Exception as exc:
                    if len(errs)<6:
                        errs.append(str(exc)[:90])
                n = len(done_ids)
                if progress and (n%100==0 or n==len(expected)):
                    progress(f"IFC geometry · {n} of {len(expected)} elements")
                if not it.next():
                    break
    except Exception as exc:
        errs.append(str(exc)[:90])
    missing = [el for el in expected if el.id() not in done_ids]
    st2 = geom.settings()
    st2.set("use-world-coords", True)
    try:
        st2.set("disable-opening-subtractions", True)
    except Exception:
        pass
    n_ok = len(done_ids)
    empty = []
    k = 0
    for el in missing:
        k += 1
        if progress and (k==1 or k % 10 == 0):
            progress("Reading the IFC file... %d of %d remaining elements" % (k, len(missing)))
        got = False
        no_faces = True
        for cfg in (st, st2):
            try:
                shape = geom.create_shape(cfg, el)
                if not shape or len(shape.geometry.faces):
                    no_faces = False
                if shape and add(shape.geometry):
                    got = True
                    break
            except Exception as ex:
                no_faces = False
                if len(errs) < 6:
                    errs.append("%s: %s" % (el.is_a(), str(ex)[:90]))
        if not got and no_faces:
            empty.append(el.id())
        n_ok += 1 if got else 0
    n_all = max(len(expected), 1)
    note = ""
    if empty and n_ok+len(empty)==n_all:
        note = " %d IFC elements returned empty geometry (%s)." % (len(empty),", ".join("#"+str(i) for i in empty[:5]))
    elif n_ok < n_all:
        note = " Only %d of %d elements could be read%s." % (n_ok, len(expected), (" (" + errs[0] + ")") if errs else "")
        try:
            print("--- IFC read %d of %d elements; first problems: %s" % (n_ok, len(expected), " | ".join(errs)), flush=True)
        except Exception:
            pass
    LAST_IFC_NOTE[0] = note
    if not V:
        raise RuntimeError("That IFC file has no 3D elements in it.")
    v, fa, col = np.concatenate(V), np.concatenate(F), np.concatenate(C)
    try:
        if cf and n_ok+len(empty)==n_all:                                   # a model that could only be read in part is not kept, so reading it again (after an update) tries again
            os.makedirs(os.path.dirname(cf), exist_ok=True)
            import tempfile
            with tempfile.NamedTemporaryFile(dir=os.path.dirname(cf),delete=False) as tmp:
                temp_path = tmp.name
            try:
                with open(temp_path,"wb") as stream:
                    np.savez(stream,v=v,f=fa.astype(np.int32),c=col,note=note)
                if cf==_ifc_cache_file(path):
                    os.replace(temp_path,cf)
            finally:
                if os.path.isfile(temp_path):
                    os.unlink(temp_path)
    except Exception:
        pass
    return v, fa, col


def load_mesh(path, y_up=False, progress=None):
    """(Mesh, info text), in metres, z up, as read (not yet centred)."""
    ext = os.path.splitext(path)[1].lower()
    loaders = {".obj": _load_obj, ".stl": _load_stl, ".ply": _load_ply, ".3ds": _load_3ds, ".glb": _load_gltf, ".gltf": _load_gltf, ".ifc": _load_ifc}
    if ext not in loaders:
        raise RuntimeError("That file type is not supported. Use IFC, OBJ, 3DS, STL, PLY or glTF (GLB). For FBX, export glTF or OBJ from your program.")
    v, f, c, extra = loaders[ext](path, progress) if ext == ".ifc" else loaders[ext](path)
    keep = [i for i, t in enumerate(f) if min(t) >= 0 and max(t) < len(v)]
    if len(keep) != len(f):
        f, c = [f[i] for i in keep], [c[i] for i in keep]
        if extra:
            extra = ([extra[0][i] for i in keep], [extra[1][i] for i in keep], extra[2])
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
        size = [s_ * scale for s_ in size]
    m = Mesh(v, f, c, extra[0], extra[1], extra[2]) if extra else Mesh(v, f, c)
    info = "%d triangles%s, %.1f x %.1f m on the ground, %.1f m tall%s" % (len(f), (", %d texture(s)" % len(m.tex)) if m.tex else "", size[0], size[1], size[2], note)
    return m, info + (LAST_IFC_NOTE[0] if ext==".ifc" else "")


def load_model(path, y_up=False):
    m, info = load_mesh(path, y_up)
    return m.v, m.f, m.c, info


def center_on_footprint(mesh, origin=None):
    """Shifts a model so its footprint centre (or the given origin) is at 0,0. Returns (mesh, origin used)."""
    m = as_mesh(mesh)
    if origin is None:
        xs, ys = [p[0] for p in m.v], [p[1] for p in m.v]
        origin = ((max(xs) + min(xs)) / 2.0, (max(ys) + min(ys)) / 2.0)
    return m.moved([(x - origin[0], y - origin[1], z) for x, y, z in m.v]), origin


def min_z(mesh):
    return min(p[2] for p in mesh[0])


def max_dim(mesh):
    v = mesh[0]
    return max(max(p[i] for p in v) - min(p[i] for p in v) for i in range(3))


# ---------------------------------------------------------------- the site around it

def terrain_grid(lat, lon, half=500.0, step=12.5):
    """Terrain heights (relative to the building spot) on a grid around it: ((east list, height rows), ground elevation at the spot)."""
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
    return (es, zs), z0


def _signed_area(poly):
    return sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly))) / 2.0


def ear_clip(poly):
    """Triangles (index triples into poly) that fill a simple polygon, convex or not."""
    n = len(poly)
    if n < 3:
        return []
    idx = list(range(n)) if _signed_area(poly) > 0 else list(range(n - 1, -1, -1))
    out, guard = [], 0
    while len(idx) > 3 and guard < 4 * n * n:
        guard += 1
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = poly[i0], poly[i1], poly[i2]
            if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) <= 1e-12:
                continue
            if any(j not in (i0, i1, i2) and _in_tri(poly[j], a, b, c) for j in idx):
                continue
            out.append((i0, i1, i2))
            idx.pop(k)
            break
        else:
            break
    if len(idx) == 3:
        out.append((idx[0], idx[1], idx[2]))
    return out


def _in_tri(p, a, b, c):
    def sd(p1, p2, p3):
        return (p1[0] - p3[0]) * (p2[1] - p3[1]) - (p2[0] - p3[0]) * (p1[1] - p3[1])
    d1, d2, d3 = sd(p, a, b), sd(p, b, c), sd(p, c, a)
    return not ((d1 < -1e-9 or d2 < -1e-9 or d3 < -1e-9) and (d1 > 1e-9 or d2 > 1e-9 or d3 > 1e-9)) and not (abs(d1) < 1e-9 and abs(d2) < 1e-9)


def _halves(poly, a, b):
    """Cuts a polygon of (x, y, z) points along the line a -> b: (the part left of it, the part right of it). Heights are interpolated."""
    left, right = [], []
    n = len(poly)
    side = [(b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) for p in poly]
    for i in range(n):
        p, q = poly[i], poly[(i + 1) % n]
        sp, sq = side[i], side[(i + 1) % n]
        if sp >= 0:
            left.append(p)
        if sp <= 0:
            right.append(p)
        if (sp > 0 and sq < 0) or (sp < 0 and sq > 0):
            t = sp / (sp - sq)
            m = (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t, p[2] + (q[2] - p[2]) * t)
            left.append(m)
            right.append(m)
    return left, right


def _minus_triangle(poly, tri):
    """What is left of a polygon after a (counter-clockwise) triangle is cut out of it: a list of polygons."""
    pieces, cur = [], poly
    for i in range(3):
        a, b = tri[i], tri[(i + 1) % 3]
        inside, outside = _halves(cur, a, b)
        if len(outside) >= 3 and abs(_signed_area(outside)) > 1e-7:
            pieces.append(outside)
        cur = inside
        if len(cur) < 3:
            break
    return pieces


def _bbox(pts):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    return min(xs), max(xs), min(ys), max(ys)


def terrain_from_grid(grid, holes=()):
    """The ground as triangles. holes: polygons [(x, y)] (metres from the building spot). Each hole is cut out EXACTLY along its edges: ground triangles that cross an edge are trimmed to it."""
    es, zs = grid
    n = len(es)
    verts = [(es[i], es[j], zs[j][i]) for j in range(n) for i in range(n)]
    faces, cols = [], []
    lo_z = min(min(r) for r in zs)
    span = max(1.0, max(max(r) for r in zs) - lo_z)
    cut = []                                             # every hole as counter-clockwise triangles with its bounding box
    for h in holes:
        if len(h) < 3:
            continue
        for i0, i1, i2 in ear_clip(h):
            t = (h[i0], h[i1], h[i2])
            if (t[1][0] - t[0][0]) * (t[2][1] - t[0][1]) - (t[1][1] - t[0][1]) * (t[2][0] - t[0][0]) < 0:
                t = (t[0], t[2], t[1])
            cut.append((_bbox(t), t))

    def colour(zm):
        t = max(0.0, min(1.0, (zm - lo_z) / span))
        return (int(150 + 26 * t), int(168 - 8 * t), int(120 + 10 * t))
    for j in range(n - 1):
        for i in range(n - 1):
            a, b, c, d = j * n + i, j * n + i + 1, (j + 1) * n + i, (j + 1) * n + i + 1
            for tri in ((a, b, c), (b, d, c)):
                pts = [verts[k] for k in tri]
                bb = _bbox(pts)
                hit = [t for (x0, x1, y0, y1), t in cut if not (x1 < bb[0] or x0 > bb[1] or y1 < bb[2] or y0 > bb[3])]
                if not hit:
                    faces.append(tri)
                    cols.append(colour(sum(p[2] for p in pts) / 3.0))
                    continue
                pieces = [pts]
                for t in hit:
                    nxt = []
                    for pc in pieces:
                        nxt += _minus_triangle(pc, t)
                    pieces = nxt
                    if not pieces:
                        break
                for pc in pieces:
                    base = len(verts)
                    verts.extend(pc)
                    for k in range(1, len(pc) - 1):
                        faces.append((base, base + k, base + k + 1))
                        cols.append(colour(sum(pc[q][2] for q in (0, k, k + 1)) / 3.0))
    return Mesh(verts, faces, cols)


def terrain_mesh(lat, lon, half=500.0, step=12.5):
    grid, z0 = terrain_grid(lat, lon, half, step)
    return terrain_from_grid(grid), z0, grid


def _inside(poly, px, py):
    c = False
    j = len(poly) - 1
    for i in range(len(poly)):
        (xi, yi), (xj, yj) = poly[i], poly[j]
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi:
            c = not c
        j = i
    return c


def hull(points, margin=0.0):
    """Outline (convex hull) of the footprint of a set of points, pushed out by a margin: [(x, y)]."""
    pts = sorted(set((round(x, 2), round(y, 2)) for x, y in points))
    if len(pts) < 3:
        return []

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    h = lo[:-1] + up[:-1]
    if margin:
        cx, cy = sum(p[0] for p in h) / len(h), sum(p[1] for p in h) / len(h)
        out = []
        for x, y in h:
            d = math.hypot(x - cx, y - cy) or 1.0
            out.append((x + (x - cx) / d * margin, y + (y - cy) / d * margin))
        h = out
    return h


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


def _rgb(v, default=None):
    """A colour from an OpenStreetMap-style value (#rrggbb or a colour name), or default."""
    names = {"white": (238, 236, 230), "grey": (150, 150, 152), "gray": (150, 150, 152), "black": (60, 60, 62), "red": (150, 70, 55), "brown": (120, 85, 65), "green": (70, 105, 80), "blue": (80, 100, 140),
             "beige": (226, 212, 184), "cream": (238, 228, 205), "yellow": (222, 200, 120), "orange": (200, 120, 70), "tan": (200, 175, 140), "terracotta": (190, 105, 70)}
    if isinstance(v, (list, tuple)) and len(v) == 3:
        return tuple(int(x) for x in v)
    v = (v or "").strip().lower()
    if v.startswith("#") and len(v) in (4, 7):
        try:
            h = v[1:] if len(v) == 7 else "".join(ch * 2 for ch in v[1:])
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
        except ValueError:
            return default
    return names.get(v, default)


STYLES = {
    "za": {"label": "South African", "shape": "gable", "pitch": 28, "overhang": 0.45, "walls": [(236, 230, 214), (228, 216, 192), (240, 238, 232), (214, 200, 176)],
           "roofs": [(78, 82, 86), (58, 92, 70), (122, 66, 52), (96, 98, 102)], "glass": (62, 76, 90), "frame": (236, 234, 228), "door": (92, 66, 48), "roof_mat": "corrugated", "win_w": 1.2, "win_h": 1.35, "sill": 0.9, "spacing": 3.6,
           "notes": "plastered walls in cream and white, pitched gable roofs of dark grey, green or red-brown sheet metal with small overhangs, small rectangular windows with white frames, plain timber doors"},
    "med": {"label": "Mediterranean", "shape": "hip", "pitch": 20, "overhang": 0.5, "walls": [(238, 224, 196), (230, 205, 170), (242, 236, 222)],
            "roofs": [(188, 104, 70), (176, 96, 64)], "roof_mat": "tile", "shutters": (96, 120, 100), "glass": (60, 74, 88), "frame": (120, 86, 60), "door": (110, 74, 50), "win_w": 1.0, "win_h": 1.5, "sill": 0.9, "spacing": 3.2,
            "notes": "warm plastered walls, low-pitched terracotta tile roofs, tall narrow windows with timber frames and shutters, timber doors"},
    "north": {"label": "Northern European", "shape": "gable", "pitch": 40, "overhang": 0.35, "walls": [(176, 98, 78), (208, 196, 176), (150, 136, 124)],
              "roofs": [(70, 72, 78), (110, 62, 52)], "roof_mat": "slate", "glass": (70, 82, 96), "frame": (240, 240, 238), "door": (60, 70, 84), "win_w": 1.1, "win_h": 1.4, "sill": 0.9, "spacing": 3.0,
              "notes": "brick or rendered walls, steeply pitched slate or tile roofs, white-framed windows, painted doors"},
    "flat": {"label": "Flat-roofed modern", "shape": "flat", "pitch": 0, "overhang": 0.3, "walls": [(232, 232, 228), (196, 196, 194), (214, 206, 192)],
             "roofs": [(120, 120, 122)], "glass": (58, 72, 86), "frame": (70, 70, 72), "door": (70, 70, 72), "win_w": 1.8, "win_h": 1.5, "sill": 0.8, "spacing": 3.8,
             "notes": "plain rendered boxes with flat roofs, wide windows in dark frames"},
}


def _hull2(pts):
    pts = sorted(set(pts))
    if len(pts) < 3:
        return pts

    def cr(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0:
            up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def _obb(loc):
    """Smallest rotated rectangle around a footprint: (centre x, centre y, unit vector along the long side, half length, half width, fill ratio)."""
    h = _hull2(loc)
    best = None
    for i in range(len(h)):
        j = (i + 1) % len(h)
        dx, dy = h[j][0] - h[i][0], h[j][1] - h[i][1]
        ln = math.hypot(dx, dy)
        if ln < 1e-6:
            continue
        ux, uy = dx / ln, dy / ln
        ps = [(p[0] * ux + p[1] * uy, -p[0] * uy + p[1] * ux) for p in h]
        x0, x1, y0, y1 = min(q[0] for q in ps), max(q[0] for q in ps), min(q[1] for q in ps), max(q[1] for q in ps)
        ar = (x1 - x0) * (y1 - y0)
        if best is None or ar < best[0]:
            best = (ar, ux, uy, x0, x1, y0, y1)
    if best is None:
        return None
    ar, ux, uy, x0, x1, y0, y1 = best
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    c = (cx * ux - cy * uy, cx * uy + cy * ux)
    a, b = (x1 - x0) / 2.0, (y1 - y0) / 2.0
    if b > a:
        a, b, ux, uy = b, a, -uy, ux
    fill = abs(_signed_area(loc)) / max(1e-6, 4 * a * b)
    return c[0], c[1], ux, uy, a, b, fill


def _pick(lst, key):
    return lst[int(abs(key) * 9973) % len(lst)]


def _wall_panels(quad, p, q, ln, z0, wh, wins, door, wall, glass, doorcol, frame=None, shut=None, plinth=0.0):
    """One wall as flat panels: plain strips with window / door columns between them. With a frame colour the windows get frames, a mullion, a sill and a lintel (and shutters), the door a frame, and the wall a plinth."""
    if ln < 1e-6:
        return
    tx, ty = (q[0] - p[0]) / ln, (q[1] - p[1]) / ln
    plc = tuple(int(c * 0.72) for c in wall)
    lint = tuple(int(c * 0.84) for c in wall)

    def rect(x0, x1, za, zb, col):
        if x1 - x0 < 1e-6 or zb - za < 1e-6:
            return
        if plinth and col == wall and za < plinth < zb:
            rect(x0, x1, za, plinth, plc)
            za, col = plinth, wall
        elif plinth and col == wall and zb <= plinth:
            col = plc
        quad((p[0] + tx * x0, p[1] + ty * x0, z0 + za), (p[0] + tx * x1, p[1] + ty * x1, z0 + za), (p[0] + tx * x1, p[1] + ty * x1, z0 + zb), (p[0] + tx * x0, p[1] + ty * x0, z0 + zb), col)
    colsx = {}
    for w in wins:
        x0, x1, za, zb = w[:4]
        sw = w[4] if len(w) > 4 else 0.0
        colsx.setdefault((round(x0 - sw, 3), round(x1 + sw, 3)), []).append((za, zb, glass, "win", sw, x0, x1))
    if door:
        colsx.setdefault((round(door[0], 3), round(door[1], 3)), []).append((0.0, door[2], doorcol, "door", 0.0, door[0], door[1]))
    x = 0.0
    fw = 0.07
    for (x0, x1), items in sorted(colsx.items()):
        x0, x1 = max(x, x0), min(ln, x1)
        if x1 <= x0:
            continue
        rect(x, x0, 0.0, wh, wall)
        z = 0.0
        for za, zb, col, kind, sw, wx0, wx1 in sorted(items, key=lambda t: t[0]):
            wx0, wx1 = max(x0, wx0), min(x1, wx1)
            if frame is None:
                rect(x0, x1, z, za, wall)
                rect(x0, x1, za, zb, col)
                z = zb
                continue
            if kind == "win":
                rect(x0, x1, z, za - 0.08, wall)
                rect(x0, wx0, za - 0.08, za, wall)
                rect(wx1, x1, za - 0.08, za, wall)
                rect(wx0, wx1, za - 0.08, za, frame)                        # sill
                if sw > 0 and shut:
                    rect(x0, wx0, za, zb, shut)
                    rect(wx1, x1, za, zb, shut)
                else:
                    rect(x0, wx0, za, zb, wall)
                    rect(wx1, x1, za, zb, wall)
                rect(wx0, wx0 + fw, za, zb, frame)
                rect(wx1 - fw, wx1, za, zb, frame)
                rect(wx0 + fw, wx1 - fw, za, za + fw, frame)
                rect(wx0 + fw, wx1 - fw, zb - fw, zb, frame)
                if wx1 - wx0 > 1.1:                                         # a mullion down the middle
                    xm = (wx0 + wx1) / 2.0
                    rect(wx0 + fw, xm - 0.025, za + fw, zb - fw, col)
                    rect(xm - 0.025, xm + 0.025, za + fw, zb - fw, frame)
                    rect(xm + 0.025, wx1 - fw, za + fw, zb - fw, col)
                else:
                    rect(wx0 + fw, wx1 - fw, za + fw, zb - fw, col)
                rect(x0, x1, zb, zb + 0.12, lint)                           # lintel
                z = zb + 0.12
            else:
                rect(x0, x0 + 0.08, 0.0, zb, frame)
                rect(x1 - 0.08, x1, 0.0, zb, frame)
                rect(x0 + 0.08, x1 - 0.08, zb - 0.08, zb, frame)
                rect(x0 + 0.08, x1 - 0.08, 0.0, zb - 0.08, col)
                z = zb
        rect(x0, x1, z, wh, wall)
        x = x1
    rect(x, ln, 0.0, wh, wall)


_MAT = {}


def mat_texture(kind, rgb):
    """A small procedural material picture (plaster, brick, corrugated sheet, tiles, slate) in the given colour, made once and reused."""
    key = (kind, tuple(rgb))
    t = _MAT.get(key)
    if t is not None:
        return t
    import random as _r
    rnd = _r.Random(hash(key) & 0xffffff)
    N = 128
    r0, g0, b0 = rgb
    img = QImage(N, N, QImage.Format.Format_RGB32)
    img.fill(QColor(r0, g0, b0))
    p = QPainter(img)

    def shade(d, a=255):
        return QColor(max(0, min(255, r0 + d)), max(0, min(255, g0 + d)), max(0, min(255, b0 + d)), a)
    if kind == "corrugated":
        for x in range(0, N, 16):
            p.fillRect(x, 0, 6, N, shade(9))
            p.fillRect(x + 6, 0, 4, N, shade(-12))
            p.fillRect(x + 10, 0, 2, N, shade(-4))
        for _ in range(6):
            x = rnd.randrange(N)
            p.fillRect(x, rnd.randrange(N), 2, rnd.randrange(20, 70), QColor(110, 70, 40, 40))
    elif kind in ("tile", "slate"):
        rh = 16 if kind == "tile" else 12
        tw = 22 if kind == "tile" else 16
        for row in range(N // rh + 1):
            y = row * rh
            off = (tw // 2) if row % 2 else 0
            p.fillRect(0, y + rh - 2, N, 2, shade(-38))
            p.fillRect(0, y, N, 2, shade(14))
            for x in range(-off, N, tw):
                p.fillRect(x, y, 1, rh, shade(-30))
                p.fillRect(x + 1, y + 2, tw - 2, rh - 4, shade(rnd.randrange(-9, 9)))
    elif kind == "brick":
        p.fillRect(0, 0, N, N, QColor(196, 190, 178))
        for row in range(N // 10 + 1):
            y = row * 10
            off = 14 if row % 2 else 0
            for x in range(-off, N, 28):
                p.fillRect(x + 1, y + 1, 26, 8, shade(rnd.randrange(-14, 14)))
    else:                                                          # plaster
        for _ in range(260):
            p.fillRect(rnd.randrange(N), rnd.randrange(N), rnd.randrange(1, 4), rnd.randrange(1, 4), shade(rnd.randrange(-9, 9), 150))
        for _ in range(7):
            p.fillRect(rnd.randrange(N), 0, rnd.randrange(1, 3), rnd.randrange(30, N), shade(-10, 45))
    p.end()
    _MAT[key] = img
    return img


def building_meshes(blds, lat, lon, ground, style=None):
    """Extrudes OpenStreetMap footprints. With a style (a STYLES entry or one made from the area) they get real roofs, windows and doors; without, plain blocks."""
    verts, faces, cols = [], [], []
    tmap, texs, texi = {}, [], {}                      # triangle index -> (texture number, uv of its corners); the textures used

    def tid(kind, col):
        k = (kind, tuple(col))
        if k not in texi:
            texi[k] = len(texs)
            texs.append(mat_texture(kind, col))
        return texi[k]

    def quad(p, q, r, s_, col, tex=None, uv=None):
        o = len(verts)
        k = len(faces)
        verts.extend((p, q, r, s_))
        faces.extend(((o, o + 1, o + 2), (o, o + 2, o + 3)))
        cols.extend((col, col))
        if tex is not None:
            ti = tid(tex, col)
            tmap[k] = (ti, (uv[0], uv[1], uv[2]))
            tmap[k + 1] = (ti, (uv[0], uv[2], uv[3]))

    def tri(p, q, r, col, tex=None, uv=None):
        o = len(verts)
        k = len(faces)
        verts.extend((p, q, r))
        faces.append((o, o + 1, o + 2))
        cols.append(col)
        if tex is not None:
            tmap[k] = (tid(tex, col), tuple(uv))

    def box(cx, cy, ang, hw, hd, za, zb, col):
        """A small upright box (a chimney): hw/hd are half sizes along / across the angle."""
        ca, sa = math.cos(ang), math.sin(ang)
        c4 = [(cx + ca * a_ - sa * b_, cy + sa * a_ + ca * b_) for a_, b_ in ((-hw, -hd), (hw, -hd), (hw, hd), (-hw, hd))]
        for i in range(4):
            a, b = c4[i], c4[(i + 1) % 4]
            quad((a[0], a[1], za), (b[0], b[1], za), (b[0], b[1], zb), (a[0], a[1], zb), col)
        quad((c4[0][0], c4[0][1], zb), (c4[1][0], c4[1][1], zb), (c4[2][0], c4[2][1], zb), (c4[3][0], c4[3][1], zb), tuple(int(c * 0.8) for c in col))
    locs = []
    for b in blds:
        pl = [S.to_local(lat, lon, la, lo) for la, lo in b["poly"]]
        locs.append(math.hypot(sum(p[0] for p in pl) / len(pl), sum(p[1] for p in pl) / len(pl)))
    near_ids = set(i for i in sorted(range(len(blds)), key=lambda i: locs[i])[:40] if locs[i] <= 90.0) if style is not None else set()
    for bi, b in enumerate(blds):
        loc = [S.to_local(lat, lon, la, lo) for la, lo in b["poly"]]
        if loc[0] == loc[-1]:
            loc = loc[:-1]
        n = len(loc)
        if n < 3:
            continue
        z0 = (b.get("ground", ground) or ground) - ground + b.get("lift", 0.0)
        h = b["height"]
        if style is None:
            off = len(verts)
            verts += [(x, y, z0) for x, y in loc] + [(x, y, z0 + h) for x, y in loc]
            for i in range(n):
                j = (i + 1) % n
                faces += [(off + i, off + j, off + n + j), (off + i, off + n + j, off + n + i)]
            cols += [(190, 190, 190)] * (2 * n)
            for t in ear_clip(loc):
                faces.append((off + n + t[0], off + n + t[1], off + n + t[2]))
                cols.append((190, 190, 190))
            continue
        cx0, cy0 = sum(p[0] for p in loc) / n, sum(p[1] for p in loc) / n
        key = (cx0 * 0.137 + cy0 * 0.291) % 1.0
        wall = _rgb(b.get("wall_colour"), None) or _pick(style["walls"], key)
        roofc = _rgb(b.get("roof_colour"), None) or _pick(style["roofs"], key * 3.7)
        shape = {"gabled": "gable", "hipped": "hip", "flat": "flat", "gambrel": "gable", "half-hipped": "hip"}.get(b.get("roof_shape", ""), style["shape"])
        wmat0 = "brick" if (wall[0] - wall[2] > 45 and wall[1] < 140) else "plaster"
        ob = _obb(loc)
        area = abs(_signed_area(loc))
        pitched = shape != "flat" and ob is not None and ob[6] >= 0.8 and min(ob[4], ob[5]) >= 1.8 and area <= 900
        rise = 0.0
        if pitched:
            rise = min(4.8, ob[5] * math.tan(math.radians(style["pitch"])))
        wh = h if (not pitched or b.get("est")) else max(2.4, h - rise)          # a mapped height includes the roof; an estimated one is the walls
        sgn = 1.0 if _signed_area(loc) > 0 else -1.0
        # walls, with the windows and a door built into them (no overlapping faces, so nothing is hidden by the drawing order)
        detail = math.hypot(cx0, cy0) <= 140
        storeys = max(1, int(round(wh / 3.0)))
        door_done = False
        order = sorted(range(n), key=lambda i: -math.hypot(loc[(i + 1) % n][0] - loc[i][0], loc[(i + 1) % n][1] - loc[i][1]))
        for i in range(n):
            j = (i + 1) % n
            p, q = loc[i], loc[j]
            ln = math.hypot(q[0] - p[0], q[1] - p[1])
            wins, door = [], None
            if detail and ln >= 3.0:
                cnt = max(1, int((ln - 1.0) / style["spacing"]))
                for k in range(cnt):
                    s0 = ln * (k + 0.5) / cnt
                    for st in range(storeys):
                        zb = st * (wh / storeys) + style["sill"]
                        if st == 0 and not door_done and k == 0 and ln > 4.0 and i == order[0]:
                            door, door_done = (s0 - 0.5, s0 + 0.5, 2.1), True
                            continue
                        if zb + style["win_h"] <= wh - 0.3:
                            wins.append((s0 - style["win_w"] / 2.0, s0 + style["win_w"] / 2.0, zb, zb + style["win_h"]))
            wtx, wty = ((q[0] - p[0]) / ln, (q[1] - p[1]) / ln) if ln > 1e-6 else (1.0, 0.0)
            wmat = "brick" if (wall[0] - wall[2] > 45 and wall[1] < 140) else "plaster"

            def wquad(a, b_, c_, d_, col, _w=wall, _t=wmat, _x=wtx, _y=wty):
                if col == _w:
                    uv = [((v[0] * _x + v[1] * _y) / 2.5, v[2] / 2.5) for v in (a, b_, c_, d_)]
                    quad(a, b_, c_, d_, col, _t, uv)
                else:
                    quad(a, b_, c_, d_, col)
            if bi in near_ids:
                _wall_panels(wquad, p, q, ln, z0, wh, [w + (style.get("win_w", 1.2) * 0.45,) if style.get("shutters") else w for w in wins], door, wall, style["glass"], style["door"], frame=style["frame"], shut=style.get("shutters"), plinth=0.35)
            else:
                _wall_panels(wquad, p, q, ln, z0, wh, wins, door, wall, style["glass"], style["door"])
        # roof
        if pitched:
            cx, cy, ux, uy, a, bb, _f = ob
            ov = style["overhang"]
            la_, lb_ = a + ov, bb + ov
            vx, vy = -uy, ux
            zr = z0 + wh
            def P(s_, t_, z):
                return (cx + ux * s_ + vx * t_, cy + uy * s_ + vy * t_, z)
            c1, c2, c3, c4 = P(-la_, -lb_, zr - 0.15), P(la_, -lb_, zr - 0.15), P(la_, lb_, zr - 0.15), P(-la_, lb_, zr - 0.15)
            top = zr + rise
            rmat = style.get("roof_mat", "corrugated")
            rtex = rmat if rmat in ("corrugated", "tile", "slate") else None
            RS = 1.0 if rtex == "corrugated" else 1.3

            def roof_uv(pts, t_eave):
                return [(pt_[0] / RS, math.hypot(pt_[1] - t_eave, pt_[2] - (zr - 0.15)) / RS) for pt_ in pts]

            def PL(s_, t_, z):                                                 # roof corner: (along the ridge, across, height)
                return (s_, t_, z)
            if style["shape"] == "hip" and shape == "hip" and a > bb:
                e = min(a - 0.5, bb * 0.9)
                r1, r2 = P(-(a - e), 0, top), P(a - e, 0, top)
                quad(c1, c2, r2, r1, roofc, rtex, roof_uv([PL(-la_, -lb_, zr - 0.15), PL(la_, -lb_, zr - 0.15), PL(a - e, 0, top), PL(-(a - e), 0, top)], -lb_) if rtex else None)
                quad(c3, c4, r1, r2, roofc, rtex, roof_uv([PL(la_, lb_, zr - 0.15), PL(-la_, lb_, zr - 0.15), PL(-(a - e), 0, top), PL(a - e, 0, top)], lb_) if rtex else None)
                tri(c2, c3, r2, roofc)
                tri(c4, c1, r1, roofc)
            else:
                r1, r2 = P(-la_, 0, top), P(la_, 0, top)
                quad(c1, c2, r2, r1, roofc, rtex, roof_uv([PL(-la_, -lb_, zr - 0.15), PL(la_, -lb_, zr - 0.15), PL(la_, 0, top), PL(-la_, 0, top)], -lb_) if rtex else None)
                quad(c3, c4, r1, r2, roofc, rtex, roof_uv([PL(la_, lb_, zr - 0.15), PL(-la_, lb_, zr - 0.15), PL(-la_, 0, top), PL(la_, 0, top)], lb_) if rtex else None)
                g1, g2 = P(-a, -bb, zr), P(-a, bb, zr)
                g3, g4 = P(a, -bb, zr), P(a, bb, zr)
                gu = lambda pts: [((pt_[0] * ux + pt_[1] * uy) / 2.5 if False else (pt_[0] * vx + pt_[1] * vy) / 2.5, pt_[2] / 2.5) for pt_ in pts]
                tri(g1, g2, P(-a, 0, top), wall, "plaster", gu([g1, g2, P(-a, 0, top)]))
                tri(g4, g3, P(a, 0, top), wall, "plaster", gu([g4, g3, P(a, 0, top)]))
            if bi in near_ids:                                                  # close up: eaves boards, a ridge cap and a chimney
                fas = tuple(int(c * 0.9) for c in style["frame"])
                for ca_, cb_ in ((c1, c2), (c3, c4)):
                    quad((ca_[0], ca_[1], ca_[2]), (cb_[0], cb_[1], cb_[2]), (cb_[0], cb_[1], cb_[2] - 0.2), (ca_[0], ca_[1], ca_[2] - 0.2), fas)
                cap = tuple(int(c * 0.78) for c in roofc)
                quad(P(-la_, -0.18, top - 0.12), P(la_, -0.18, top - 0.12), P(la_, 0.0, top + 0.07), P(-la_, 0.0, top + 0.07), cap)
                quad(P(la_, 0.18, top - 0.12), P(-la_, 0.18, top - 0.12), P(-la_, 0.0, top + 0.07), P(la_, 0.0, top + 0.07), cap)
                if style["shape"] != "flat" and key < 0.55 and a > 3.0:
                    chx, chy, _z = P(a * (0.35 if key < 0.3 else -0.35), 0.0, 0.0)
                    box(chx, chy, math.atan2(uy, ux), 0.32, 0.32, top - 0.9, top + 0.95, (162, 108, 86) if wmat0 == "brick" else tuple(int(c * 0.92) for c in wall))
        else:
            ov = 0.0
            o = len(verts)
            verts.extend((x, y, z0 + wh) for x, y in loc)
            for t in ear_clip(loc):
                faces.append((o + t[0], o + t[1], o + t[2]))
                cols.append(roofc if shape != "flat" else tuple(int(c * 0.85) for c in roofc))
    if tmap:
        uvs = [tmap[k][1] if k in tmap else ((0.0, 0.0),) * 3 for k in range(len(faces))]
        txs = [tmap[k][0] if k in tmap else -1 for k in range(len(faces))]
        return Mesh(verts, faces, cols, uvs, txs, texs)
    return Mesh(verts, faces, cols)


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
    return Mesh(verts, faces, cols)


def height_func(mesh, cell=8.0):
    """A function (x, y) -> the highest surface height of a mesh at that spot (None where the mesh is not)."""
    m = as_mesh(mesh)
    v = m.v
    grid = {}
    tris = []
    for a, b, c in m.f:
        pa, pb, pc = v[a], v[b], v[c]
        if abs((pb[0] - pa[0]) * (pc[1] - pa[1]) - (pc[0] - pa[0]) * (pb[1] - pa[1])) < 1e-9:
            continue
        k = len(tris)
        tris.append((pa, pb, pc))
        x0, x1 = min(pa[0], pb[0], pc[0]), max(pa[0], pb[0], pc[0])
        y0, y1 = min(pa[1], pb[1], pc[1]), max(pa[1], pb[1], pc[1])
        for i in range(int(math.floor(x0 / cell)), int(math.floor(x1 / cell)) + 1):
            for j in range(int(math.floor(y0 / cell)), int(math.floor(y1 / cell)) + 1):
                grid.setdefault((i, j), []).append(k)

    def fn(x, y):
        best = None
        for k in grid.get((int(math.floor(x / cell)), int(math.floor(y / cell))), ()):
            pa, pb, pc = tris[k]
            d = (pb[1] - pc[1]) * (pa[0] - pc[0]) + (pc[0] - pb[0]) * (pa[1] - pc[1])
            if abs(d) < 1e-12:
                continue
            l1 = ((pb[1] - pc[1]) * (x - pc[0]) + (pc[0] - pb[0]) * (y - pc[1])) / d
            l2 = ((pc[1] - pa[1]) * (x - pc[0]) + (pa[0] - pc[0]) * (y - pc[1])) / d
            l3 = 1.0 - l1 - l2
            if l1 >= -1e-6 and l2 >= -1e-6 and l3 >= -1e-6:
                z = l1 * pa[2] + l2 * pb[2] + l3 * pc[2]
                if best is None or z > best:
                    best = z
        return best
    return fn


def transform(mesh, yaw_deg, offset, scale=1.0):
    """Places a model: scale, turn about the vertical axis, move."""
    m = as_mesh(mesh)
    a = math.radians(yaw_deg)
    co, si = math.cos(a), math.sin(a)
    ox, oy, oz = offset
    return m.moved([((x * co - y * si) * scale + ox, (x * si + y * co) * scale + oy, z * scale + oz) for x, y, z in m.v])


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


LOOKS = {"archicad": {"sky_top": (255, 255, 255), "sky_bot": (255, 255, 255), "ground": (228, 234, 238), "hill0": (214, 222, 228), "hill1": (232, 238, 242), "light": (0.62, 0.38), "terrain_mix": 0.65},
         "depth": {"sky_top": (0, 0, 0), "sky_bot": (0, 0, 0), "ground": (10, 10, 10), "hill0": (34, 34, 34), "hill1": (20, 20, 20), "light": (1.0, 0.0)},
         "natural": {"sky_top": (196, 214, 236), "sky_bot": (238, 243, 248), "ground": (150, 168, 120), "hill0": (92, 104, 108), "hill1": (176, 190, 196), "light": (0.42, 0.58)}}


def skyline_layers(lat, lon, h_cam):
    """The real ridges round the compass in distance bands, near to far."""
    return S.skyline_bands(S.Terrain(), lat, lon, h_cam)


def make_backdrop(profile, look="natural", layers=None):
    """The real hills on the horizon, as a function the renderer calls (painter, W, H, camera, focal length). With `layers` (distance bands, near to far) the ranges are painted far to near, each hazier than the one in front, so the view has depth."""
    if layers and look == "natural":
        return _layered_backdrop(layers, look)
    if not profile:
        return None
    pr = sorted((p["bearing"] % 360.0, p["ang"], p["dist"]) for p in profile)
    bs = [p[0] for p in pr]
    L = LOOKS.get(look, LOOKS["natural"])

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
            c0, c1 = L["hill0"], L["hill1"]
            p.fillRect(x, int(top), step, int(horizon - top) + 3, QColor(int(c0[0] + (c1[0] - c0[0]) * t), int(c0[1] + (c1[1] - c0[1]) * t), int(c0[2] + (c1[2] - c0[2]) * t)))
    return fn


def _layered_backdrop(layers, look):
    L = LOOKS.get(look, LOOKS["natural"])
    sets = []
    for lay in layers:
        pr = sorted((p["bearing"] % 360.0, p["ang"], p["dist"]) for p in lay)
        sets.append(([p[0] for p in pr], pr))

    def at(bs, pr, b, k):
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
        step = max(2, W // 500)
        c0, c1 = L["hill0"], L["hill1"]
        sky = L["sky_bot"]
        for li in range(len(sets) - 1, -1, -1):               # far to near
            bs, pr = sets[li]
            for x in range(0, W, step):
                b = (head + math.degrees(math.atan((x + step / 2.0 - W / 2.0) / f))) % 360.0
                ang, d = at(bs, pr, b, 1), at(bs, pr, b, 2)
                if d <= 0.0 or ang < -3.0:
                    continue
                top = horizon - f * math.tan(math.radians(ang))
                t = max(0.0, min(1.0, d / 30000.0)) ** 0.7
                col = [c0[i] + (c1[i] - c0[i]) * t for i in range(3)]
                bot = [col[i] + (sky[i] - col[i]) * (0.35 + 0.35 * t) for i in range(3)]      # the foot of each ridge fades into haze
                g = QLinearGradient(0, top, 0, horizon + 3)
                g.setColorAt(0.0, QColor(int(col[0]), int(col[1]), int(col[2])))
                g.setColorAt(1.0, QColor(int(bot[0]), int(bot[1]), int(bot[2])))
                p.fillRect(QRectF(x, int(top), step, max(1.0, horizon - top + 3)), QBrush(g))
    return fn


def _clip(poly, axis, lim):
    """Keeps the part of a polygon whose coordinate `axis` is at least `lim`. Points are tuples (right, up, forward, world height, u, v); every number is interpolated."""
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ina, inb = a[axis] >= lim, b[axis] >= lim
        if ina:
            out.append(a)
        if ina != inb:
            t = (lim - a[axis]) / (b[axis] - a[axis])
            out.append(tuple(a[k] + (b[k] - a[k]) * t for k in range(len(a))))
    return out


def _tex_transform(s, t):
    """QTransform taking the texture pixels t[0..2] to the screen points s[0..2]."""
    (x0, y0), (x1, y1), (x2, y2) = t
    det = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
    if abs(det) < 1e-9:
        return None
    def solve(a0, a1, a2):
        m11 = ((a1 - a0) * (y2 - y0) - (a2 - a0) * (y1 - y0)) / det
        m21 = ((x1 - x0) * (a2 - a0) - (x2 - x0) * (a1 - a0)) / det
        return m11, m21, a0 - m11 * x0 - m21 * y0
    a11, a21, dx = solve(s[0][0], s[1][0], s[2][0])
    a12, a22, dy = solve(s[0][1], s[1][1], s[2][1])
    return QTransform(a11, a12, a21, a22, dx, dy)


def render_background(W, H, cam, backdrop=None, look="natural"):
    """Sky, far ground and the real hills as a picture the size of the view (the GPU view draws it behind the model)."""
    L = LOOKS.get(look, LOOKS["natural"])
    img = QImage(W, H, QImage.Format.Format_RGB32)
    p = QPainter(img)
    f = (W / 2.0) / math.tan(math.radians(cam.fov / 2.0))
    horizon = H / 2.0 - f * math.tan(math.radians(cam.pitch))
    g = QLinearGradient(0, 0, 0, max(1.0, min(float(H), horizon)))
    g.setColorAt(0, QColor(*L["sky_top"]))
    g.setColorAt(1, QColor(*L["sky_bot"]))
    p.fillRect(0, 0, W, H, QBrush(g))
    if horizon < H:
        p.fillRect(0, max(0, int(horizon)), W, H - max(0, int(horizon)), QColor(*L["ground"]))
    if backdrop is not None:
        backdrop(p, W, H, cam, f)
    p.end()
    return img


def render(parts, cam, W, H, backdrop=None, lod=False, look="natural", textures=True, mode="color", edge=9.0, depth_out=None):
    """parts: list of (mesh, kind) with kind 'terrain' (the map's ground, drawn first), 'ground' (your own terrain model) or 'solid'; a solid may carry a ground clip height as a third item.
    Painter's algorithm (far to near), simple sun shading, texture-mapped triangles. mode "depth" draws a depth map instead (near is white, far is black, sky is black). Returns a QImage."""
    L = LOOKS.get(look, LOOKS["natural"])
    depth_mode = mode == "depth"
    if depth_mode:
        textures = False
        img = render_background(W, H, cam, backdrop, "depth")
    else:
        img = render_background(W, H, cam, backdrop, look)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    f = (W / 2.0) / math.tan(math.radians(cam.fov / 2.0))
    eye, r, u, fw = cam.basis()
    sun = (0.45, -0.35, 0.82)
    sl = math.sqrt(sum(s_ * s_ for s_ in sun))
    sun_c = tuple((sun[0] * a[0] + sun[1] * a[1] + sun[2] * a[2]) / sl for a in (r, u, fw))
    amb, dif = L["light"]
    tmix = L.get("terrain_mix", 0.0)
    ex, ey, ez = eye
    cx0, cy0 = W / 2.0, H / 2.0
    NEAR = 0.3
    order = [x for k in ("terrain", "ground", "solid") for x in parts if x[1] == k]
    tris = {"terrain": [], "ground": [], "solid": []}
    for part in order:
        m, kind = as_mesh(part[0]), part[1]
        if depth_mode:
            m = refined(Mesh(m.v, m.f, m.c, m.uv, m.tx, m.tex), min(3.0, edge))             # small triangles, so the flat depth of each one stays smooth
        elif kind != "terrain":
            m = refined(m, edge)
        clipz = part[2] if len(part) > 2 else None
        v, fa, col, uvs, txs = m.v, m.f, m.c, m.uv, m.tx
        if lod and kind in ("solid", "ground") and len(fa) > 40000:                          # a very heavy model while dragging: its bounding box stands in for it
            xs, ys, zs = [q[0] for q in v], [q[1] for q in v], [q[2] for q in v]
            x0, x1, y0, y1, z0, z1 = min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)
            v = [(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
            fa = [(0, 1, 3), (0, 3, 2), (4, 5, 7), (4, 7, 6), (0, 1, 5), (0, 5, 4), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 3, 7), (1, 7, 5)]
            col = [(200, 200, 200)] * len(fa)
            uvs = txs = None
        use_tex = textures and not lod and uvs is not None and m.tex
        cv = []
        for x, y, z in v:
            dx, dy, dz = x - ex, y - ey, z - ez
            cv.append((dx * r[0] + dy * r[1], dx * u[0] + dy * u[1] + dz * u[2], dx * fw[0] + dy * fw[1] + dz * fw[2], z))
        out = tris[kind if kind in tris else "solid"]
        for k, (t, c) in enumerate(zip(fa, col)):
            a, b, d = cv[t[0]], cv[t[1]], cv[t[2]]
            if clipz is not None and a[3] < clipz and b[3] < clipz and d[3] < clipz:
                continue
            tx = txs[k] if use_tex else -1
            if tx >= 0:
                uv = uvs[k]
                img_t = m.tex[tx]
                tw, th = img_t.width(), img_t.height()
                a, b, d = a + (uv[0][0] * tw, (1 - uv[0][1]) * th), b + (uv[1][0] * tw, (1 - uv[1][1]) * th), d + (uv[2][0] * tw, (1 - uv[2][1]) * th)
            else:
                a, b, d = a + (0.0, 0.0), b + (0.0, 0.0), d + (0.0, 0.0)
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
            if kind == "terrain" and tmix:
                c = (int(c[0] + (228 - c[0]) * tmix), int(c[1] + (231 - c[1]) * tmix), int(c[2] + (228 - c[2]) * tmix))
            out.append((sum(q[2] for q in poly) / len(poly), poly, c, amb + dif * lam, tx, m.tex[tx] if tx >= 0 else None))
    cache, brushes = {}, {}

    def project(q):
        return (cx0 + f * q[0] / q[2], cy0 - f * q[1] / q[2])

    def draw_tex(tri, tex, sh, depth=0):
        s_ = [project(q) for q in tri]
        if depth < 3 and max(math.hypot(s_[i][0] - s_[(i + 1) % 3][0], s_[i][1] - s_[(i + 1) % 3][1]) for i in range(3)) > 90:
            mid = [tuple((tri[i][k] + tri[(i + 1) % 3][k]) / 2.0 for k in range(6)) for i in range(3)]       # split big triangles so the flat texture mapping stays true in perspective
            for sub in ((tri[0], mid[0], mid[2]), (mid[0], tri[1], mid[1]), (mid[2], mid[1], tri[2]), (mid[0], mid[1], mid[2])):
                draw_tex(sub, tex, sh, depth + 1)
            return
        if max(q[0] for q in s_) < 0 or min(q[0] for q in s_) > W or max(q[1] for q in s_) < 0 or min(q[1] for q in s_) > H:
            return
        tr = _tex_transform(s_, [(q[4], q[5]) for q in tri])
        if tr is None:
            return
        br = brushes.get(id(tex))
        if br is None:
            br = brushes[id(tex)] = QBrush(tex)
        br.setTransform(tr)
        p.setBrush(br)
        poly = QPolygonF([QPointF(x, y) for x, y in s_])
        p.drawPolygon(poly)
        if sh < 0.985:
            p.setBrush(QColor(0, 0, 0, int((1 - sh) * 230)))
            p.drawPolygon(poly)

    if depth_mode:
        allt = tris["terrain"] + tris["ground"] + tris["solid"]
        allt.sort(key=lambda t: -t[0])
        zn = max(1.0, min((t[0] for t in allt), default=1.0))
        ds = sorted(t[0] for t in allt)
        zf = max(zn * 3.0, ds[int(len(ds) * 0.93)] if ds else 100.0)          # the far end of the grey scale is where most of the picture ends, so the greys use their full range
        if depth_out is not None:
            depth_out.update(near=zn,far=zf)
        lg = math.log(zf / zn)
        p.setPen(Qt.PenStyle.NoPen)
        for dpt, poly, _c, _sh, _tx, _tex in allt:
            g = int(255 * max(0.0, 1.0 - math.log(max(dpt, zn) / zn) / lg))
            colr = QColor(g, g, g)
            p.setBrush(colr)
            p.setPen(QPen(colr, 1))
            p.drawPolygon(QPolygonF([QPointF(*project(q)) for q in poly]))
        p.end()
        return img
    for key in ("terrain", "ground", "solid"):
        lst = tris[key]
        lst.sort(key=lambda t: -t[0])
        for _depth, poly, c, sh, tx, tex in lst:
            if tex is not None:
                p.setPen(Qt.PenStyle.NoPen)
                for i in range(1, len(poly) - 1):
                    draw_tex((poly[0], poly[i], poly[i + 1]), tex, sh)
                continue
            ck = (c, int(sh * 40))
            br = cache.get(ck)
            if br is None:
                colr = QColor(min(255, int(c[0] * sh)), min(255, int(c[1] * sh)), min(255, int(c[2] * sh)))
                br = cache[ck] = (QBrush(colr), QPen(colr, 1))
            p.setBrush(br[0])
            p.setPen(br[1])
            p.drawPolygon(QPolygonF([QPointF(*project(q)) for q in poly]))
    p.end()
    return img
