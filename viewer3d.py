"""Site viewer prototype: a 3D model (IFC, glTF/GLB, OBJ, STL, PLY) placed on the real terrain and neighbouring buildings of a location, with an orbit camera and a capture.

Pure numpy + Qt (no GPU needed), so it runs and tests anywhere. Everything is in metres: x = east, y = north, z = up, origin = the spot where the building stands.
Models are loaded with trimesh (and ifcopenshell for IFC). FBX / 3ds Max / Houdini scenes should be exported as glTF (.glb) or OBJ first.
"""
import math
import os

import numpy as np
from PySide6.QtGui import QImage

import site_guide as S


# ---------------------------------------------------------------- loading a model

def load_model(path, unit_scale=None):
    """(vertices Nx3 float32 metres, faces Mx3 int32, face colours Mx3 uint8 or None, info text). z is up."""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".ifc":
        v, f, col = _load_ifc(path)
    else:
        import trimesh
        sc = trimesh.load(path, force="scene")
        if hasattr(sc, "dump"):
            parts = [g for g in sc.dump() if hasattr(g, "faces") and len(g.faces)]
        else:
            parts = [sc]
        if not parts:
            raise RuntimeError("That file has no 3D surfaces in it.")
        vs, fs, cs, off = [], [], [], 0
        for g in parts:
            vs.append(np.asarray(g.vertices, dtype=np.float64))
            fs.append(np.asarray(g.faces, dtype=np.int64) + off)
            off += len(g.vertices)
            c = None
            try:
                fc = g.visual.face_colors
                if fc is not None and len(fc) == len(g.faces):
                    c = np.asarray(fc)[:, :3].astype(np.uint8)
            except Exception:
                c = None
            cs.append(c if c is not None else np.full((len(g.faces), 3), 200, np.uint8))
        v, f, col = np.vstack(vs), np.vstack(fs), np.vstack(cs)
        if ext in (".glb", ".gltf"):
            v = v[:, [0, 2, 1]] * np.array([1, -1, 1])            # glTF is y-up
    size = v.max(axis=0) - v.min(axis=0)
    scale = unit_scale
    note = ""
    if scale is None:
        big = float(size.max())
        if big > 400:                                              # a house is never 400 m wide: it is in millimetres
            scale, note = 0.001, " (looked like millimetres, scaled to metres)"
        elif big < 0.5:
            scale, note = 1000.0, " (looked like kilometres, scaled to metres)"
        else:
            scale = 1.0
    v = v * scale
    size = v.max(axis=0) - v.min(axis=0)
    info = "%d triangles, %.1f x %.1f m on the ground, %.1f m tall%s" % (len(f), size[0], size[1], size[2], note)
    return v.astype(np.float32), f.astype(np.int32), col, info


def _load_ifc(path):
    import ifcopenshell
    import ifcopenshell.geom
    ifc = ifcopenshell.open(path)
    st = ifcopenshell.geom.settings()
    st.set("use-world-coords", True)
    vs, fs, cs, off = [], [], [], 0
    for el in ifc.by_type("IfcProduct"):
        if el.is_a("IfcOpeningElement") or el.is_a("IfcSpace") or not getattr(el, "Representation", None):
            continue
        try:
            sh = ifcopenshell.geom.create_shape(st, el)
        except Exception:
            continue
        g = sh.geometry
        verts = np.array(g.verts, dtype=np.float64).reshape(-1, 3)
        faces = np.array(g.faces, dtype=np.int64).reshape(-1, 3)
        if not len(faces):
            continue
        mats, mids = list(g.materials), list(g.material_ids)
        cols = np.full((len(faces), 3), 205, np.uint8)
        for i, mid in enumerate(mids):
            if 0 <= mid < len(mats):
                d = getattr(mats[mid], "diffuse", None) or getattr(mats[mid], "base_color", None)
                try:
                    cols[i] = [int(max(0, min(1, d.r())) * 255), int(max(0, min(1, d.g())) * 255), int(max(0, min(1, d.b())) * 255)]
                except Exception:
                    pass
        vs.append(verts)
        fs.append(faces + off)
        cs.append(cols)
        off += len(verts)
    if not vs:
        raise RuntimeError("Could not read any geometry from that IFC file.")
    return np.vstack(vs), np.vstack(fs), np.vstack(cs)


# ---------------------------------------------------------------- the site around it

def terrain_mesh(lat, lon, half=500.0, step=12.5, z_ref=None):
    """A grid of terrain around the building spot. Returns (vertices, faces, colours, ground elevation at the spot)."""
    terr = S.Terrain()
    n = int(2 * half / step) + 1
    es = np.linspace(-half, half, n)
    pts, keys = {}, set()
    for j, nn in enumerate(es):
        for i, ee in enumerate(es):
            b, d = S.bearing_dist(ee, nn)
            la, lo = S.dest(lat, lon, b, d) if d > 0 else (lat, lon)
            pts[(i, j)] = (la, lo)
            x, y = S.tile_of(la, lo, 13)
            keys.add((13, int(x) % 8192, int(y)))
    terr.prefetch(keys)
    z0 = terr.elev(lat, lon, 13) or 0.0
    zs = np.zeros((n, n))
    for (i, j), (la, lo) in pts.items():
        e = terr.elev(la, lo, 13)
        zs[j, i] = (e if e is not None else z0) - z0
    X, Y = np.meshgrid(es, es)
    v = np.stack([X.ravel(), Y.ravel(), zs.ravel()], 1).astype(np.float32)
    idx = np.arange(n * n).reshape(n, n)
    a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel()
    f = np.vstack([np.stack([a, b, c], 1), np.stack([b, d, c], 1)]).astype(np.int32)
    zc = v[f][:, :, 2].mean(axis=1)
    t = np.clip((zc - zc.min()) / max(1.0, zc.max() - zc.min()), 0, 1)[:, None]
    col = (np.array([150, 168, 120]) * (1 - t) + np.array([176, 160, 130]) * t).astype(np.uint8)
    return v, f, col, z0


def building_meshes(blds, lat, lon, ground):
    """Extrudes OpenStreetMap footprints into simple blocks. Returns (vertices, faces, colours)."""
    vs, fs, off = [], [], 0
    for b in blds:
        loc = [S.to_local(lat, lon, la, lo) for la, lo in b["poly"]]
        if loc[0] == loc[-1]:
            loc = loc[:-1]
        if len(loc) < 3:
            continue
        z0 = (b.get("ground", ground) or ground) - ground
        h = b["height"]
        n = len(loc)
        bot = [(x, y, z0) for x, y in loc]
        top = [(x, y, z0 + h) for x, y in loc]
        vs.extend(bot + top)
        for i in range(n):
            j = (i + 1) % n
            fs.append((off + i, off + j, off + n + j))
            fs.append((off + i, off + n + j, off + n + i))
        for i in range(1, n - 1):                                  # roof, fan triangulation (fine for the mostly convex footprints)
            fs.append((off + n, off + n + i, off + n + i + 1))
        off += 2 * n
    if not vs:
        return np.zeros((0, 3), np.float32), np.zeros((0, 3), np.int32), np.zeros((0, 3), np.uint8)
    f = np.array(fs, dtype=np.int32)
    return np.array(vs, dtype=np.float32), f, np.full((len(f), 3), 190, np.uint8)


# ---------------------------------------------------------------- the camera and the renderer

class Camera:
    def __init__(self, target=(0.0, 0.0, 3.0), yaw=210.0, pitch=12.0, dist=45.0, fov=60.0):
        self.target, self.yaw, self.pitch, self.dist, self.fov = np.array(target, float), yaw, pitch, dist, fov

    def eye(self):
        y, p = math.radians(self.yaw), math.radians(self.pitch)
        d = np.array([math.sin(y) * math.cos(p), math.cos(y) * math.cos(p), math.sin(p)])       # yaw = compass bearing the eye lies at, seen from the target
        return self.target + d * self.dist

    def heading(self):
        e = self.eye()
        return (math.degrees(math.atan2(self.target[0] - e[0], self.target[1] - e[1])) + 360.0) % 360.0

    def basis(self):
        eye = self.eye()
        fwd = self.target - eye
        fwd /= np.linalg.norm(fwd)
        right = np.cross(fwd, [0, 0, 1.0])
        right /= np.linalg.norm(right)
        up = np.cross(right, fwd)
        return eye, right, up, fwd

    def orbit(self, dyaw, dpitch):
        self.yaw = (self.yaw + dyaw) % 360.0
        self.pitch = max(-5.0, min(85.0, self.pitch + dpitch))

    def zoom(self, k):
        self.dist = max(3.0, min(3000.0, self.dist * k))

    def pan(self, dx, dy):
        _e, r, u, _f = self.basis()
        self.target = self.target + r * dx + u * dy


def transform(v, yaw_deg, offset):
    """Places a model: rotate it about the vertical axis (so its front faces the right way) and move it."""
    a = math.radians(yaw_deg)
    c, s = math.cos(a), math.sin(a)
    out = v.astype(np.float64).copy()
    x, y = out[:, 0].copy(), out[:, 1].copy()
    out[:, 0] = x * c - y * s + offset[0]
    out[:, 1] = x * s + y * c + offset[1]
    out[:, 2] += offset[2]
    return out


def render(parts, cam, W, H, backdrop=None):
    """parts: list of (vertices, faces, colours). Software z-buffer render with simple sun shading. Returns a QImage."""
    eye, right, up, fwd = cam.basis()
    f = (W / 2.0) / math.tan(math.radians(cam.fov / 2.0))
    img = np.zeros((H, W, 3), np.float32)
    if backdrop is not None:
        img[:] = backdrop(W, H, cam)
    else:
        g = np.linspace(0, 1, H)[:, None, None]
        img[:] = np.array([200, 218, 238]) * (1 - g) + np.array([236, 242, 248]) * g
    zbuf = np.full((H, W), np.inf, np.float32)
    sun = np.array([0.45, -0.35, 0.82])
    sun /= np.linalg.norm(sun)
    for v, fa, col in parts:
        if not len(fa):
            continue
        rel = np.asarray(v, np.float64) - eye
        cx, cy, cz = rel @ right, rel @ up, rel @ fwd
        tri = np.asarray(fa)
        tz = cz[tri]
        keep = (tz > 0.3).all(axis=1)
        if not keep.any():
            continue
        tri, tcol = tri[keep], np.asarray(col)[keep]
        P = np.stack([W / 2.0 + f * cx / np.maximum(cz, 0.3), H / 2.0 - f * cy / np.maximum(cz, 0.3)], 1)
        A, B, C = P[tri[:, 0]], P[tri[:, 1]], P[tri[:, 2]]
        w = np.stack([cz[tri[:, 0]], cz[tri[:, 1]], cz[tri[:, 2]]], 1)
        p0, p1, p2 = np.asarray(v, np.float64)[tri[:, 0]], np.asarray(v, np.float64)[tri[:, 1]], np.asarray(v, np.float64)[tri[:, 2]]
        nrm = np.cross(p1 - p0, p2 - p0)
        ln = np.linalg.norm(nrm, axis=1)
        nrm = nrm / np.maximum(ln, 1e-9)[:, None]
        lam = np.abs(nrm @ sun)
        shade = (0.42 + 0.58 * lam)[:, None]
        rgb = tcol.astype(np.float32) * shade
        minx = np.floor(np.minimum(np.minimum(A[:, 0], B[:, 0]), C[:, 0])).astype(int)
        maxx = np.ceil(np.maximum(np.maximum(A[:, 0], B[:, 0]), C[:, 0])).astype(int)
        miny = np.floor(np.minimum(np.minimum(A[:, 1], B[:, 1]), C[:, 1])).astype(int)
        maxy = np.ceil(np.maximum(np.maximum(A[:, 1], B[:, 1]), C[:, 1])).astype(int)
        ok = (maxx >= 0) & (minx < W) & (maxy >= 0) & (miny < H) & (ln > 1e-9)
        order = np.argsort(-w.mean(axis=1))                          # far first: fewer overwrites when z-test passes late
        for k in order[ok[order]]:
            x0, x1, y0, y1 = max(minx[k], 0), min(maxx[k], W - 1), max(miny[k], 0), min(maxy[k], H - 1)
            if x1 < x0 or y1 < y0:
                continue
            xs = np.arange(x0, x1 + 1) + 0.5
            ys = np.arange(y0, y1 + 1)[:, None] + 0.5
            ax, ay, bx, by, qx, qy = A[k, 0], A[k, 1], B[k, 0], B[k, 1], C[k, 0], C[k, 1]
            den = (by - qy) * (ax - qx) + (qx - bx) * (ay - qy)
            if abs(den) < 1e-9:
                continue
            l1 = ((by - qy) * (xs - qx) + (qx - bx) * (ys - qy)) / den
            l2 = ((qy - ay) * (xs - qx) + (ax - qx) * (ys - qy)) / den
            l3 = 1 - l1 - l2
            inside = (l1 >= -1e-6) & (l2 >= -1e-6) & (l3 >= -1e-6)
            if not inside.any():
                continue
            iz = l1 / w[k, 0] + l2 / w[k, 1] + l3 / w[k, 2]            # perspective-correct depth: 1/z is linear on screen
            z = np.where(inside, 1.0 / np.maximum(iz, 1e-9), np.inf)
            zb = zbuf[y0:y1 + 1, x0:x1 + 1]
            m = z < zb
            if m.any():
                zb[m] = z[m]
                img[y0:y1 + 1, x0:x1 + 1][m] = rgb[k]
    arr = np.clip(img, 0, 255).astype(np.uint8)
    q = QImage(arr.data, W, H, W * 3, QImage.Format.Format_RGB888)
    return q.copy()


def skyline_360(lat, lon, h_cam, km=30.0, step=1.0, progress=None):
    """The skyline all the way round (one value per degree of compass), worked out once: [(bearing, elevation angle, distance)]."""
    terr = S.Terrain()
    prof = S.skyline(terr, lat, lon, h_cam, 180.0, 358.0, km * 1000.0, step)
    return prof


def make_backdrop(profile, ground_col=(150, 168, 120)):
    """Sky, the real hills on the horizon and flat ground below, as a function the renderer calls."""
    if not profile:
        return None
    b = np.array([p["bearing"] % 360.0 for p in profile])
    o = np.argsort(b)
    b, ang, dist = b[o], np.array([p["ang"] for p in profile])[o], np.array([p["dist"] for p in profile])[o]

    def fn(W, H, cam):
        f = (W / 2.0) / math.tan(math.radians(cam.fov / 2.0))
        xs = np.arange(W)
        bear = (cam.heading() + np.degrees(np.arctan((xs + 0.5 - W / 2.0) / f))) % 360.0
        a_ = np.interp(bear, b, ang, period=360.0)
        d_ = np.interp(bear, b, dist, period=360.0)
        horizon = H / 2.0 - f * math.tan(math.radians(cam.pitch))      # the camera looks down by cam.pitch, so the horizon rides up the frame
        ytop = horizon - f * np.tan(np.radians(a_))
        ys = np.arange(H)[:, None]
        g = np.linspace(0, 1, H)[:, None, None]
        out = np.array([196, 214, 236]) * (1 - g) + np.array([238, 243, 248]) * g
        out = np.broadcast_to(out, (H, W, 3)).copy()
        t = np.clip(d_ / 25000.0, 0, 1)[None, :, None]
        hill = np.array([92, 104, 108]) * (1 - t) + np.array([176, 190, 196]) * t
        hill = np.broadcast_to(hill, (H, W, 3))
        m = (ys >= ytop[None, :]) & (ys <= horizon + 2)
        out[np.broadcast_to(m, (H, W))] = hill[np.broadcast_to(m, (H, W))]
        below = np.broadcast_to(ys > horizon + 2, (H, W))
        out[below] = np.array(ground_col, float)
        return out
    return fn
