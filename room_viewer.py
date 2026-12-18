"""Room viewer: open a 3D model of a room or house (IFC, glTF/GLB, OBJ, 3DS...), walk around inside it, set the lens and take a shot.
The shot (a plain view of the model, plus its depth map) is put on the canvas and connected to a Match Angle card together with your finished picture,
so the AI repaints that exact camera with the same furniture and materials as the finished picture. The model decides where everything stands.
Uses the program's own software renderer (viewer3d), so it needs no graphics card."""
import look as _palette
import math
import os
import time

from PySide6.QtCore import QPointF, QRectF, QTimer, Qt
from PySide6.QtGui import QColor, QImage, QMatrix4x4, QOpenGLFunctions, QPainter, QPen, QSurfaceFormat, QVector3D
from PySide6.QtOpenGL import QOpenGLBuffer, QOpenGLFramebufferObject, QOpenGLFramebufferObjectFormat, QOpenGLShader, QOpenGLShaderProgram, QOpenGLVertexArrayObject
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import (QFrame, QGridLayout, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget)

import site_guide as S
import numpy as np

import lens as LN
import viewer3d as V
import zbuf as Z
from node_canvas import _Work

SIZES = {"1600 x 900 (16:9)": (1600, 900), "1920 x 1080 (16:9)": (1920, 1080), "1536 x 1024 (3:2)": (1536, 1024), "1200 x 1200 (square)": (1200, 1200), "1024 x 1536 (portrait)": (1024, 1536)}
LENSES = ("12", "14", "16", "18", "24", "28", "35", "50", "85", "135")                    # mm on a full-frame sensor (horizontal): 14 is very wide, 24 is a normal interior lens, 50 is a close-up
HELP = "Alt + drag = orbit (left), pan (middle), zoom (right).  Drag = look round.  H = whole model.  W A S D = walk (Shift = faster).  Q / E = down / up.  Mouse wheel = forward / back.  Right-drag = slide sideways and up."


def hfov(mm, film=36.0):
    """Horizontal field of view of a lens of this focal length on a film gate this wide (V-Ray's default is 36 mm)."""
    return math.degrees(2.0 * math.atan((film / 2.0) / max(4.0, mm)))


def lrender(parts, cam, lens, W, H, **kw):
    """Z.render through a V-Ray style lens: the pinhole view that holds the picture (wider when the lens shifts or bends it) is drawn, then remapped into W x H.
    A lens with no shift, distortion or vignetting is the plain render. Depth pictures are remapped without blending and without vignetting."""
    if lens is None or lens.plain():
        return Z.render(parts, cam, W, H, **kw)
    ss = kw.get("ss", 1)
    depth = kw.get("mode", "color") == "depth"
    hf, Ws, Hs, _TX, _TY = lens.source(W, H)
    c2 = V.Camera(cam.target, cam.yaw, cam.pitch, cam.dist, hf)
    img = Z.render(parts, c2, Ws, Hs, **kw)
    if img is None:
        return None
    out = LN.warp_qimage(lens, img, W, H, nearest=depth, vignette=not depth)
    if depth and getattr(Z, "LAST_SOLID", None) is not None:
        try:
            Z.LAST_SOLID = lens.warp(Z.LAST_SOLID, W, H, nearest=True, vignette=False)
        except Exception:
            Z.LAST_SOLID = None
    return out


def coplanar_rank(V, F, C):
    """For triangles that lie exactly in the same plane but have different colours (the layers of an IFC wall, a finish on a slab) a small rank, by colour, so the same one always wins:
    on the card the two fight for the pixel and the winner flips with every step of the camera, which shows as flashing. Everything else gets 0."""
    n = len(F)
    rank = np.zeros(n, np.float32)
    if n < 2:
        return rank
    try:
        P = V[F]
        nr = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        ln = np.linalg.norm(nr, axis=1)
        ok = ln > 1e-12
        nr[ok] /= ln[ok, None]
        sg = np.where(nr[:, 0] > 1e-6, 1.0, np.where(nr[:, 0] < -1e-6, -1.0, np.where(nr[:, 1] > 1e-6, 1.0, np.where(nr[:, 1] < -1e-6, -1.0, np.where(nr[:, 2] >= 0, 1.0, -1.0)))))
        nr *= sg[:, None]
        d = (nr * P[:, 0]).sum(axis=1)
        key = np.stack([np.round(nr[:, 0] * 400), np.round(nr[:, 1] * 400), np.round(nr[:, 2] * 400), np.round(d * 1000)], axis=1).astype(np.int64)
        _u, pid = np.unique(key[ok], axis=0, return_inverse=True)
        pid = pid.reshape(-1)
        Cc = np.asarray(C)
        ck = ((Cc[:, 0].astype(np.int64) << 24) | (Cc[:, 1].astype(np.int64) << 16) | (Cc[:, 2].astype(np.int64) << 8) | Cc[:, 3].astype(np.int64))[ok]
        idx = np.where(ok)[0]
        o = np.lexsort((ck, pid))
        ps, cs = pid[o], ck[o]
        first = np.ones(len(o), bool)
        first[1:] = ps[1:] != ps[:-1]
        newc = first | np.concatenate([[True], cs[1:] != cs[:-1]])
        cum = np.cumsum(newc)
        base = np.maximum.accumulate(np.where(first, cum, 0))
        rk = np.minimum(cum - base, 15).astype(np.float32)                # 0 for the first colour of a plane, 1, 2... for the others
        rank[idx[o]] = rk
    except Exception:
        return np.zeros(n, np.float32)
    return rank


def below(soup, zc):
    """The soup without the triangles that lie entirely above height zc (roof and ceilings), so the rooms can be seen from above."""
    Vt, F, C = soup
    keep = Vt[F][:, :, 2].min(axis=1) < zc
    return (Vt, F[keep], C[keep]) if not keep.all() else soup


def box_cut(soup, box):
    """The soup cut to a box (x0, x1, y0, y1, z0, z1): everything outside is gone and the triangles that cross a side are cut exactly at it, so a wall running through the house stops at the box."""
    Vt, F, C = soup
    x0, x1, y0, y1, z0, z1 = box
    lo = np.array([x0, y0, z0], dtype=np.float64)
    hi = np.array([x1, y1, z1], dtype=np.float64)
    P = Vt[F].astype(np.float64)
    mn, mx = P.min(axis=1), P.max(axis=1)
    out = ((mx < lo) | (mn > hi)).any(axis=1)
    inside = ((mn >= lo) & (mx <= hi)).all(axis=1)
    cross = ~out & ~inside
    parts_P, parts_C = [P[inside]], [C[inside]]
    T, TC = P[cross], C[cross]
    for ax in range(3):
        for bound, sgn in ((lo[ax], 1.0), (hi[ax], -1.0)):
            if not len(T):
                break
            d = sgn * (T[:, :, ax] - bound)
            ins = d >= 0
            cnt = ins.sum(axis=1)
            keep3 = cnt == 3
            new_T, new_C = [T[keep3]], [TC[keep3]]
            for c in (1, 2):
                m = cnt == c
                if not m.any():
                    continue
                A, dd, ii, cc = T[m], d[m], ins[m], TC[m]
                # rotate each triangle so the odd vertex (the only inside one, or the only outside one) is first
                odd = np.argmax(ii if c == 1 else ~ii, axis=1)
                idx = (odd[:, None] + np.arange(3)[None, :]) % 3
                r = np.arange(len(A))[:, None]
                A, dd = A[r, idx], dd[r, idx]
                t1 = (dd[:, 0] / (dd[:, 0] - dd[:, 1]))[:, None]
                t2 = (dd[:, 0] / (dd[:, 0] - dd[:, 2]))[:, None]
                p01 = A[:, 0] + (A[:, 1] - A[:, 0]) * t1
                p02 = A[:, 0] + (A[:, 2] - A[:, 0]) * t2
                if c == 1:                               # one corner inside: a smaller triangle
                    new_T.append(np.stack([A[:, 0], p01, p02], axis=1))
                    new_C.append(cc)
                else:                                    # two inside: a four-sided piece, cut into two triangles
                    new_T.append(np.stack([p01, A[:, 1], A[:, 2]], axis=1))
                    new_T.append(np.stack([p01, A[:, 2], p02], axis=1))
                    new_C.extend([cc, cc])
            T, TC = np.concatenate(new_T), np.concatenate(new_C)
    parts_P.append(T)
    parts_C.append(TC)
    P2 = np.concatenate(parts_P)
    C2 = np.concatenate(parts_C)
    if not len(P2):
        return (np.zeros((3, 3), dtype=np.float32), np.zeros((0, 3), dtype=np.int64), C2)
    V2 = P2.reshape(-1, 3).astype(np.float32)
    F2 = np.arange(len(V2), dtype=np.int64).reshape(-1, 3)
    return (V2, F2, C2)


def clay(soup):
    """The same shape with every surface one plain grey."""
    Vt, F, C = soup
    C2 = C.copy()
    C2[:, :3] = 205                                    # the grey keeps each triangle's see-through value
    return (Vt, F, C2)


def floor_under(soup, x, y, z, reach=2.0):
    """Height of the floor around the point (x, y), below z: of all the flat surfaces within `reach` metres and up to 4 m below z, the heights that hold the most flat area are the floor (a sofa or table top has little area); of those the highest one is taken, which is the top of a slab and not its underside. None if nothing flat is there."""
    Vt, F, _C = soup
    P = Vt[F].astype(np.float64)
    zs = P[:, :, 2]
    zm = zs.mean(axis=1)
    cx, cy = P[:, :, 0].mean(axis=1), P[:, :, 1].mean(axis=1)
    m = (zm <= z - 0.2) & (zm >= z - 4.0) & ((zs.max(axis=1) - zs.min(axis=1)) < 0.02) & (np.abs(cx - x) <= reach) & (np.abs(cy - y) <= reach)
    if not m.any():
        return None
    Q = P[m]
    ar = np.abs((Q[:, 1, 0] - Q[:, 0, 0]) * (Q[:, 2, 1] - Q[:, 0, 1]) - (Q[:, 2, 0] - Q[:, 0, 0]) * (Q[:, 1, 1] - Q[:, 0, 1])) / 2.0
    k = np.round(zm[m] / 0.05).astype(np.int64)
    tot = {}
    for kk, aa in zip(k.tolist(), ar.tolist()):
        tot[kk] = tot.get(kk, 0.0) + aa
    top = max(tot.values())
    return max(kk for kk, aa in tot.items() if aa >= 0.6 * top) * 0.05


def _edge_map(a, size=(320, 180)):
    import cv2
    g = cv2.cvtColor(cv2.resize(a, size, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY).astype(np.float32)
    g = cv2.GaussianBlur(g, (0, 0), 1.5)
    m = np.sqrt(cv2.Sobel(g, cv2.CV_32F, 1, 0) ** 2 + cv2.Sobel(g, cv2.CV_32F, 0, 1) ** 2)
    m = cv2.GaussianBlur(m, (0, 0), 3)
    return (m - m.mean()) / (m.std() + 1e-6)


def _qimg_bgr(im):
    im = im.convertToFormat(QImage.Format.Format_RGB888)
    w, h = im.width(), im.height()
    a = np.frombuffer(im.constBits(), np.uint8, count=im.bytesPerLine() * h).reshape(h, im.bytesPerLine())[:, :w * 3].reshape(h, w, 3)
    return np.ascontiguousarray(a[:, :, ::-1])


def close_small_holes(img, max_area=400):
    """The projection is made of moved pixels, so it has pinholes and thin cracks (grey specks). Small ones are filled from their neighbours so the picture the AI reads is clean; big grey areas (never seen) stay grey."""
    try:
        import cv2
        a = _qimg_bgr(img)
        hole = ((a[:, :, 0] == 128) & (a[:, :, 1] == 128) & (a[:, :, 2] == 128)).astype(np.uint8)
        n, lab, st, _ = cv2.connectedComponentsWithStats(hole, connectivity=8)
        small = np.zeros_like(hole)
        for i in range(1, n):
            if st[i, cv2.CC_STAT_AREA] <= max_area:
                small[lab == i] = 255
        if not small.any():
            return img
        small = cv2.dilate(small, np.ones((3, 3), np.uint8))
        out = cv2.inpaint(a, small, 3, cv2.INPAINT_TELEA)
        rgb = np.ascontiguousarray(out[:, :, ::-1])
        return QImage(rgb.data, rgb.shape[1], rgb.shape[0], 3 * rgb.shape[1], QImage.Format.Format_RGB888).copy()
    except Exception:
        return img


def _light(parts):
    """A big model drawn from its larger faces only: several times faster, and the structure is all that is compared."""
    try:
        Vt_, Ft_, Ct_ = parts
        if len(Ft_) > 40000:
            P_ = Vt_[Ft_]
            ar_ = np.linalg.norm(np.cross(P_[:, 1] - P_[:, 0], P_[:, 2] - P_[:, 0]), axis=1)
            k_ = ar_ >= np.percentile(ar_, 80)
            return (Vt_, Ft_[k_], Ct_[k_])
    except Exception:
        pass
    return parts


def solve_camera(parts, photo_path, starts, unlit, prog, seconds=110.0):
    """Finds where a photo was taken: the 3D room is drawn small from many cameras and each picture is compared with the photo by its structure (edges). The best starting cameras (the ones given and a turn
    all round at each) are refined step by step (walk, height, turn, tilt, lens) until the room lines up with the photo. Returns (state, score); state is None when nothing lines up."""
    import time as _t
    t0 = _t.time()
    try:
        ph = _qimg_bgr(QImage(photo_path))
        ph_h, ph_w = ph.shape[:2]
        parts = _light(parts)
        W = 256
        H = max(120, min(320, int(round(W * ph_h / float(ph_w)))))
        pe = _edge_map(ph, (W, H))
        cache = {}

        def score(st):
            k = tuple(round(float(v), 3) for v in st)
            if k in cache:
                return cache[k]
            e = Eye()
            e.put(tuple(float(v) for v in st))
            im = lrender(parts, e.camera(), e.lens_now(), W, H, ss=1, lit=not unlit)
            sc = -1.0 if im is None else float((_edge_map(_qimg_bgr(im), (W, H)) * pe).mean())
            cache[k] = sc
            return sc

        try:                                                       # a grid of eye positions over the whole model as well, so a photo taken from somewhere new can still be found
            Vt = parts[0] if isinstance(parts, tuple) else None
            if Vt is None:
                raise ValueError
            lo, hi = np.percentile(Vt[:, :2], 8, axis=0), np.percentile(Vt[:, :2], 92, axis=0)
            gz = starts[0][2] if starts else 1.5
            grid = [(lo[0] + (hi[0] - lo[0]) * (i + 0.5) / 3.0, lo[1] + (hi[1] - lo[1]) * (j + 0.5) / 3.0, gz, 0.0, 0.0, 24.0) for i in range(3) for j in range(3)]
        except Exception:
            grid = []
        pool = []
        for st in (list(starts[:4]) + grid):
            for dh in range(0, 360, 45):
                pool.append((st[0], st[1], st[2], (st[3] + dh) % 360.0, st[4], st[5]))
        ranked = sorted(((score(c), c) for c in pool), key=lambda t: -t[0])
        seeds = []
        for sc, c in ranked:
            if all(abs(c[0] - o[0]) + abs(c[1] - o[1]) > 0.8 or abs(((c[3] - o[3]) + 180) % 360 - 180) > 30 for o in seeds):
                seeds.append(c)
            if len(seeds) >= 5:
                break
        best_all, best_sc = None, -1.0
        for sd in seeds:
            cur, cs = tuple(sd), score(sd)
            steps = [0.7, 0.7, 0.12, 12.0, 4.0, 0.12]                      # x, y, z (m), heading, pitch (deg), lens (fraction)
            while max(steps[0], steps[3]) > 0.05 and _t.time() - t0 < seconds:
                improved = False
                for i in range(6):
                    for sg in (1, -1):
                        c = list(cur)
                        if i == 5:
                            c[5] = max(10.0, min(120.0, c[5] * (1.0 + sg * steps[5])))
                        else:
                            c[i] = c[i] + sg * steps[i]
                        if i == 4:
                            c[4] = max(-60.0, min(60.0, c[4]))
                        sc = score(c)
                        if sc > cs + 1e-4:
                            cur, cs, improved = tuple(c), sc, True
                if not improved:
                    steps = [v * 0.5 for v in steps]
            if cs > best_sc:
                best_all, best_sc = cur, cs
            if _t.time() - t0 > seconds:
                break
        for big in (0.45, 0.25):                                           # the best one again with a fresh, smaller step (gets it out of a small dip)
            if best_all is None or _t.time() - t0 > seconds:
                break
            cur, cs = best_all, best_sc
            steps = [big, big, 0.08, big * 15.0, big * 5.0, 0.08]
            while max(steps[0], steps[3]) > 0.04 and _t.time() - t0 < seconds:
                improved = False
                for i in range(6):
                    for sg in (1, -1):
                        c = list(cur)
                        if i == 5:
                            c[5] = max(10.0, min(120.0, c[5] * (1.0 + sg * steps[5])))
                        else:
                            c[i] = c[i] + sg * steps[i]
                        sc = score(c)
                        if sc > cs + 1e-4:
                            cur, cs, improved = tuple(c), sc, True
                if not improved:
                    steps = [v * 0.5 for v in steps]
            if cs > best_sc:
                best_all, best_sc = cur, cs
        if best_all is not None and best_sc >= 0.4:
            return tuple(float(v) for v in best_all), best_sc
        return None, best_sc
    except Exception:
        return None, -1.0


def fill_grey(base, extra):
    """Where the first projection is flat grey (the first photo never saw that spot) the next photo's projection is put in."""
    a = _qimg_bgr(base)
    b = _qimg_bgr(extra)
    if a.shape != b.shape:
        return base, 0.0
    hole = (a[:, :, 0] == 128) & (a[:, :, 1] == 128) & (a[:, :, 2] == 128)
    got = ~((b[:, :, 0] == 128) & (b[:, :, 1] == 128) & (b[:, :, 2] == 128))
    m = hole & got
    a[m] = b[m]
    rgb = np.ascontiguousarray(a[:, :, ::-1])
    return QImage(rgb.data, rgb.shape[1], rgb.shape[0], 3 * rgb.shape[1], QImage.Format.Format_RGB888).copy(), float(m.mean())


def check_ref_camera(parts, photo_path, lock_state, folder, unlit, prog, lock_thr=0.3):
    """Where was this photo really taken? The 3D room is drawn small from the claimed camera and from the cameras of the earlier shots, and compared with the photo by its structure (edges).
    Returns the best camera state, or None when none of them looks like the photo (then the photo is only used for its look)."""
    try:
        import json
        ph = _qimg_bgr(QImage(photo_path))
        pe = _edge_map(ph)
        cands = []
        if lock_state is not None:
            cands.append(tuple(round(float(v), 4) for v in lock_state))
        files = sorted([f for f in os.listdir(folder) if f.startswith("room_shot_") and f.endswith(".cam.json")], reverse=True)
        for f in files:
            try:
                with open(os.path.join(folder, f)) as jf:
                    st = tuple(round(float(v), 4) for v in json.load(jf)["state"])
            except Exception:
                continue
            if st not in cands:
                cands.append(st)
            if len(cands) >= 120:
                break
        parts = _light(parts)
        best, bs, ls = None, -1.0, None
        allsc = []
        for i, st in enumerate(cands):
            e = Eye()
            e.put(st)
            im = lrender(parts, e.camera(), e.lens_now(), 320, 180, ss=1, lit=not unlit)
            sc = float((_edge_map(_qimg_bgr(im)) * pe).mean())
            allsc.append((sc, st))
            if i == 0 and lock_state is not None:
                ls = sc
            if sc > bs:
                best, bs = st, sc
        check_ref_camera.last = sorted(allsc, key=lambda t: -t[0])[:5]
        if ls is not None and ls >= lock_thr:
            return tuple(lock_state), ls
        second = check_ref_camera.last[1][0] if len(check_ref_camera.last) > 1 else -1.0
        if best is not None and (bs >= 0.4 or (bs >= 0.25 and bs - second >= 0.08)):      # clearly better than every other camera
            return best, bs
        return None, bs
    except Exception:
        return tuple(lock_state) if lock_state is not None else None, 1.0


class Eye:
    """The walking camera: where the eye is, which way it looks (compass heading, degrees) and how far up or down (pitch)."""

    def __init__(self):
        self.x, self.y, self.z, self.heading, self.pitch, self.mm = 0.0, 0.0, 1.5, 0.0, 0.0, 24.0
        self.lens = LN.Lens()                                          # the V-Ray style camera: film gate, shift, distortion, vignetting, straight verticals

    def view_pitch(self):
        """How far the camera really tilts: with 'straight verticals' it stays level and the film shifts instead."""
        return 0.0 if getattr(self.lens, "straight", False) else self.pitch

    def lens_now(self):
        """The lens as it is used right now (focal length from the lens box, the tilt turned into a film shift when verticals are kept straight)."""
        l = self.lens.copy()
        l.mm = self.mm
        return l.with_pitch(self.pitch)

    def camera(self, fov=None):
        """The same view as an orbit Camera the renderer understands: a target one metre ahead of the eye."""
        vp = self.view_pitch()
        h, a = math.radians(self.heading), math.radians(vp)
        fwd = (math.sin(h) * math.cos(a), math.cos(h) * math.cos(a), math.sin(a))
        cam = V.Camera((self.x + fwd[0], self.y + fwd[1], self.z + fwd[2]), self.heading + 180.0, -vp, 1.0, fov if fov is not None else hfov(self.mm, self.lens.film))
        return cam

    def move(self, fwd=0.0, right=0.0, up=0.0):
        h = math.radians(self.heading)
        self.x += math.sin(h) * fwd + math.cos(h) * right
        self.y += math.cos(h) * fwd - math.sin(h) * right
        self.z += up

    def state(self):
        return (self.x, self.y, self.z, self.heading, self.pitch, self.mm)

    def put(self, st):
        self.x, self.y, self.z, self.heading, self.pitch, self.mm = st


class _Nav:
    """Mouse and keys for the room view (shared by the graphics-card view and the plain one).
    Houdini style: hold Alt, then left drag = orbit, middle drag = pan, right drag = dolly (zoom). Without Alt: drag = look round, right/middle drag = slide.
    Wheel = forward / back, WASD = walk, H = whole model, Q / E = down / up."""

    def _nav_init(self):
        self.keys = set()
        self.last = None
        self.btn = None
        self.mode = None
        self.dist = 5.0
        self.ctr = None
        self.setMinimumSize(640, 380)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(False)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.tick = QTimer(self)
        self.tick.timeout.connect(self._walk)
        self.tick.start(16)
        self.t0 = time.time()

    def frame_rect(self):
        W, H = self.o.shot_size()
        s = min(self.width() / float(W), self.height() / float(H))
        w, h = W * s, H * s
        return QRectF((self.width() - w) / 2.0, (self.height() - h) / 2.0, w, h)

    def _draw_box(self, p, r):
        """The section box as yellow edges (also the parts that are cut away, so you can see where it is from the overview)."""
        o = self.o
        if o.mesh is None or not o.box_cb.isChecked():
            return
        b = o.box()
        if not b:
            return
        e = o.eye
        h, a = math.radians(e.heading), math.radians(e.view_pitch())
        fw = (math.sin(h) * math.cos(a), math.cos(h) * math.cos(a), math.sin(a))
        rt = (math.cos(h), -math.sin(h), 0.0)
        up = (-math.sin(h) * math.sin(a), -math.cos(h) * math.sin(a), math.cos(a))
        ln_ = e.lens_now()
        H_W = r.height() / max(1.0, r.width())
        hw_ = r.width() / 2.0
        cx, cy = r.center().x(), r.center().y()

        def scr(q):                                                   # camera-space point to the picture, through the lens (shift and distortion included)
            u_, v_ = ln_.project(q[0] / q[2], q[1] / q[2], H_W)
            return QPointF(cx + u_ * hw_, cy - v_ * hw_)

        def cam(q):
            d = (q[0] - e.x, q[1] - e.y, q[2] - e.z)
            return (sum(d[i] * rt[i] for i in range(3)), sum(d[i] * up[i] for i in range(3)), sum(d[i] * fw[i] for i in range(3)))
        pts = [(x, y, z) for x in (b[0], b[1]) for y in (b[2], b[3]) for z in (b[4], b[5])]
        cs = [cam(q) for q in pts]
        edges = [(0, 1), (2, 3), (4, 5), (6, 7), (0, 2), (1, 3), (4, 6), (5, 7), (0, 4), (1, 5), (2, 6), (3, 7)]
        p.save()
        p.setClipRect(r)
        p.setPen(QPen(QColor(255, 210, 60, 230), 2))
        for i, j in edges:
            A, B = cs[i], cs[j]
            if A[2] < 0.05 and B[2] < 0.05:
                continue
            if A[2] < 0.05:
                t = (0.05 - A[2]) / (B[2] - A[2])
                A = tuple(A[k] + (B[k] - A[k]) * t for k in range(3))
            elif B[2] < 0.05:
                t = (0.05 - B[2]) / (A[2] - B[2])
                B = tuple(B[k] + (A[k] - B[k]) * t for k in range(3))
            p.drawLine(scr(A), scr(B))
        p.restore()

    def _overlay(self, p, r):
        o = self.o
        if getattr(o, "ov_on", False) and getattr(o, "ov_img", None) is not None:      # the reference photo over the 3D view, to line the camera up with it
            p.save()
            p.setOpacity(o.ov_op.value() / 100.0)
            p.drawImage(r, o.ov_img)
            p.restore()
        self._draw_box(p, r)
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        p.drawRect(r)
        cx, cy = r.center().x(), r.center().y()
        p.drawLine(QPointF(cx - 8, cy), QPointF(cx + 8, cy))
        p.drawLine(QPointF(cx, cy - 8), QPointF(cx, cy + 8))

    def _pivot_dist(self):
        """How far in front of the eye the orbit turns: the distance to the middle of the model (kept between 1 and 200 m)."""
        e = self.o.eye
        if self.ctr is not None:
            d = math.sqrt((self.ctr[0] - e.x) ** 2 + (self.ctr[1] - e.y) ** 2 + (self.ctr[2] - e.z) ** 2)
            return max(1.0, min(200.0, d))
        return self.dist

    def mousePressEvent(self, e):
        self.setFocus()
        self.last = e.position()
        self.btn = e.button()
        alt = bool(e.modifiers() & Qt.KeyboardModifier.AltModifier)
        if alt:
            self.mode = {Qt.MouseButton.LeftButton: "orbit", Qt.MouseButton.MiddleButton: "pan", Qt.MouseButton.RightButton: "dolly"}.get(e.button())
            self.dist = self._pivot_dist()
        else:
            self.mode = "look" if e.button() == Qt.MouseButton.LeftButton else "slide"
        self.setCursor(Qt.CursorShape.SizeAllCursor if alt else Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self.last is None or self.o.mesh is None or self.mode is None:
            return
        dx, dy = e.position().x() - self.last.x(), e.position().y() - self.last.y()
        self.last = e.position()
        eye = self.o.eye
        if self.mode == "look":
            eye.heading = (eye.heading + dx * 0.22 * (eye.mm / 24.0 if eye.mm > 24 else 1.0)) % 360.0
            eye.pitch = max(-85.0, min(85.0, eye.pitch - dy * 0.2))
        elif self.mode == "slide":
            eye.move(right=dx * 0.01, up=-dy * 0.01)
        elif self.mode == "orbit":
            h, a = math.radians(eye.heading), math.radians(eye.pitch)
            fw = (math.sin(h) * math.cos(a), math.cos(h) * math.cos(a), math.sin(a))
            px, py, pz = eye.x + fw[0] * self.dist, eye.y + fw[1] * self.dist, eye.z + fw[2] * self.dist      # the point that stays still
            eye.heading = (eye.heading + dx * 0.4) % 360.0
            eye.pitch = max(-85.0, min(85.0, eye.pitch - dy * 0.4))
            h, a = math.radians(eye.heading), math.radians(eye.pitch)
            fw = (math.sin(h) * math.cos(a), math.cos(h) * math.cos(a), math.sin(a))
            eye.x, eye.y, eye.z = px - fw[0] * self.dist, py - fw[1] * self.dist, pz - fw[2] * self.dist
        elif self.mode == "pan":
            k = self.dist * 0.0016
            eye.move(right=-dx * k, up=dy * k)
        elif self.mode == "dolly":
            step = (dx - dy) * self.dist * 0.004
            step = min(step, self.dist - 0.2)
            eye.move(fwd=step)
            self.dist = max(0.2, self.dist - step)
        self.o.changed()

    def mouseReleaseEvent(self, e):
        self.last = None
        self.mode = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)

    def wheelEvent(self, e):
        if self.o.mesh is not None:
            d = self._pivot_dist()
            self.o.eye.move(fwd=(e.angleDelta().y() / 120.0) * max(0.4, d * 0.1))
            self.o.changed()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_H and not e.isAutoRepeat() and self.o.mesh is not None:
            self.o.overview()
        if not e.isAutoRepeat():
            self.keys.add(e.key())
        e.accept()

    def keyReleaseEvent(self, e):
        if not e.isAutoRepeat():
            self.keys.discard(e.key())
        e.accept()

    def focusOutEvent(self, e):
        self.keys.clear()
        super().focusOutEvent(e)

    def _walk(self):
        now = time.time()
        dt = min(0.1, now - self.t0)
        self.t0 = now
        if not self.keys or self.o.mesh is None:
            return
        k = self.keys
        sp = 2.0 * dt * (4.0 if Qt.Key.Key_Shift in k else 1.0)
        f = (Qt.Key.Key_W in k) - (Qt.Key.Key_S in k)
        r = (Qt.Key.Key_D in k) - (Qt.Key.Key_A in k)
        u = (Qt.Key.Key_E in k) - (Qt.Key.Key_Q in k)
        t = (Qt.Key.Key_Right in k) - (Qt.Key.Key_Left in k)
        if f or r or u or t:
            self.o.eye.move(fwd=f * sp, right=r * sp, up=u * sp)
            self.o.eye.heading = (self.o.eye.heading + t * 60.0 * dt) % 360.0
            self.o.changed()




class RoomView(_Nav, QWidget):
    """The picture of the room (drawn by the processor); takes the mouse and keys."""
    gl = False

    def __init__(self, owner):
        super().__init__()
        self.o = owner
        self.img = None
        self._nav_init()

    def set_image(self, im):
        self.img = im
        self.update()

    def set_soup(self, soup):
        pass

    def paintEvent(self, e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(24, 26, 30))
        r = self.frame_rect()
        if self.img is not None:
            p.drawImage(r, self.img)
        else:
            p.setPen(QColor("#9aa3ad"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Open a 3D model of the room or house to start.")
        self._overlay(p, r)
        p.end()


_VS = """#version 330 core
layout(location=0) in vec3 pos;
layout(location=1) in vec4 col;
layout(location=2) in float rk;
uniform mat4 mvp;
out vec3 wp;
out vec4 vc;
out float vz;
void main(){
    wp = pos; vc = col; gl_Position = mvp * vec4(pos, 1.0); vz = gl_Position.w;
    gl_Position.z -= rk * 4.0e-6 * gl_Position.w;          // surfaces that lie exactly on top of each other (IFC layers) always rank the same way instead of flickering as the camera moves
}
"""
_FS = """#version 330 core
in vec3 wp;
in vec4 vc;
in float vz;
uniform vec3 sun;
uniform float lit;
out vec4 o;
void main(){
    vec3 n = normalize(cross(dFdx(wp), dFdy(wp)));
    float lam = abs(dot(n, sun));
    float sh = mix(1.0, 0.78 + 0.22 * lam, lit);          // gentle: the model's own colours stay as they are, the sun only separates the faces
    o = vec4(clamp(vc.rgb * sh, 0.0, 1.0), vc.a);
}
"""
_FS_Z = """#version 330 core
in float vz;
out vec4 o;
void main(){ o = vec4(vz, 0.0, 0.0, 1.0); }
"""
_VS_POST = """#version 330 core
out vec2 uv;
void main(){
    vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2);
    uv = p; gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0);
}
"""
_FS_POST = """#version 330 core
in vec2 uv;
uniform sampler2D colTex;
uniform sampler2D zTex;
uniform vec2 px;
uniform float fpx;
uniform float rad;
uniform float strength;
uniform vec4 lensA;      // tx0, TX, TY, hw (picture height / width)
uniform vec4 lensB;      // shift x, shift y, distortion, vignetting
out vec4 o;
float ign(vec2 p){ return fract(52.9829189 * fract(dot(p, vec2(0.06711056, 0.00583715)))); }
void main(){
    // the V-Ray style lens: from the finished picture back to the pinhole view that was drawn (shift, distortion), and the corner light fall-off
    float a = (uv.x * 2.0 - 1.0) + 2.0 * lensB.x;
    float b = ((uv.y * 2.0 - 1.0) * lensA.w) + 2.0 * lensB.y;
    float sk = 1.0 / (1.0 - lensB.z * (a * a + b * b));
    float tx = lensA.x * a * sk, ty = lensA.x * b * sk;
    vec2 suv = clamp(vec2(tx / lensA.y * 0.5 + 0.5, ty / lensA.z * 0.5 + 0.5), vec2(0.0), vec2(1.0));
    float vg = mix(1.0, 1.0 / pow(1.0 + tx * tx + ty * ty, 2.0), lensB.w);
    vec4 c = texture(colTex, suv);
    c.rgb *= vg;
    float z0 = texture(zTex, suv).r;
    if (z0 <= 0.0 || strength <= 0.0) { o = vec4(c.rgb, 1.0); return; }
    float rpx = clamp(rad * fpx / z0, 3.0, 70.0);
    float ang = ign(gl_FragCoord.xy) * 6.2831853;
    float occ = 0.0;
    const int N = 32;
    for (int i = 0; i < N; i++) {
        float t = (float(i) + 0.5) / float(N);
        float a = ang + float(i) * 2.399963;
        vec2 d = vec2(cos(a), sin(a)) * rpx * sqrt(t);
        float zs = texture(zTex, suv + d * px).r;
        if (zs <= 0.0) continue;
        float dz = z0 - zs;                                 // positive: the neighbour is nearer to the camera, so it can block light
        float bias = 0.06 + 0.01 * z0;
        if (dz > bias && dz < rad * 1.6) occ += (1.0 - dz / (rad * 1.6)) * (1.0 - t * 0.35);     // only close neighbours count (creases and corners): a far wall behind a near edge casts no dark halo that shimmers as you move
    }
    float ao = clamp(1.0 - strength * occ / float(N) * 0.9, 0.6, 1.0);
    o = vec4(c.rgb * ao, 1.0);
}
"""


class _Batch:
    """One set of triangles on the card: positions and colours (red, green, blue, opacity)."""
    def __init__(self, parent):
        self.vao = QOpenGLVertexArrayObject(parent)
        self.vao.create()
        self.vbo = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
        self.vbo.create()
        self.cbo = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
        self.cbo.create()
        self.rbo = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
        self.rbo.create()
        self.count = 0

    def fill(self, prog, pos, col, rank=None):
        self.count = 0
        if not len(pos):
            return
        self.vao.bind()
        self.vbo.bind()
        self.vbo.allocate(pos.tobytes(), pos.nbytes)
        prog.enableAttributeArray(0)
        prog.setAttributeBuffer(0, 0x1406, 0, 3, 12)                                          # GL_FLOAT
        self.cbo.bind()
        self.cbo.allocate(col.tobytes(), col.nbytes)
        prog.enableAttributeArray(1)
        prog.setAttributeBuffer(1, 0x1401, 0, 4, 4)                                           # GL_UNSIGNED_BYTE (Qt normalises it to 0..1)
        self.cbo.release()
        rk = np.zeros(len(pos), np.float32) if rank is None else np.ascontiguousarray(rank, dtype=np.float32)
        self.rbo.bind()
        self.rbo.allocate(rk.tobytes(), rk.nbytes)
        prog.enableAttributeArray(2)
        prog.setAttributeBuffer(2, 0x1406, 0, 1, 4)                                           # the tie-break rank of the triangle (0 for most)
        self.rbo.release()
        self.vao.release()
        self.count = int(len(pos))


class GLRoomView(_Nav, QOpenGLWidget):
    """The same view drawn on the graphics card: the model's own colours, glass see-through, smoothed edges and ambient occlusion (soft shadow in corners and where things meet),
    so a big IFC moves smoothly and corners read clearly. If the card or driver cannot do it, the owner falls back to the processor-drawn view."""
    gl = True

    def __init__(self, owner):
        fmt = QSurfaceFormat()
        fmt.setVersion(3, 3)
        fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        fmt.setDepthBufferSize(24)
        fmt.setSwapInterval(1)
        super().__init__()
        self.setFormat(fmt)
        self.o = owner
        self.img = None
        self.failed = False
        self.prog = self.pz = self.pp = None
        self.solid = self.glass = self.empty = None
        self.fbo_ms = self.fbo_c = self.fbo_z = None
        self._fsize = None
        self.count = 0
        self._soup = None
        self._pending = None
        self._nav_init()

    def set_image(self, im):
        self.img = im
        self.update()

    # ---- the mesh goes to the card once; moving the camera only changes one matrix
    def set_soup(self, soup):
        if soup is self._soup:
            return
        self._soup = soup
        self._pending = soup
        try:
            V_ = np.asarray(soup[0])
            if len(V_):
                lo, hi = V_.min(axis=0), V_.max(axis=0)
                self.ctr = tuple(float(x) for x in (lo + hi) / 2.0)
                self.far = float(np.linalg.norm(hi - lo)) * 2.5 + 50.0
        except Exception:
            self.ctr = None
        self.update()

    def _program(self, vs, fs):
        p = QOpenGLShaderProgram(self)
        ok = p.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, vs) and p.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, fs) and p.link()
        if not ok:
            raise RuntimeError(p.log())
        return p

    def initializeGL(self):
        try:
            self.f = QOpenGLFunctions(self.context())
            self.f.initializeOpenGLFunctions()
            self.prog = self._program(_VS, _FS)
            self.pz = self._program(_VS, _FS_Z)
            self.pp = self._program(_VS_POST, _FS_POST)
            self.solid, self.glass = _Batch(self), _Batch(self)
            self.empty = QOpenGLVertexArrayObject(self)
            self.empty.create()
        except Exception as ex:
            self._fail(str(ex))

    def _fail(self, why):
        self.failed = True
        self.why = why
        QTimer.singleShot(0, self.o.gl_failed)

    def _upload(self):
        soup, self._pending = self._pending, None
        V_, F_, C_ = np.asarray(soup[0]), np.asarray(soup[1]), np.asarray(soup[2])
        self.solid.count = self.glass.count = 0
        if not len(F_):
            return
        C_ = np.clip(C_, 0, 255).astype(np.uint8)
        if C_.ndim == 2 and C_.shape[1] == 3:
            C_ = np.concatenate([C_, np.full((len(C_), 1), 255, np.uint8)], axis=1)
        see = C_[:, 3] < 250
        V64 = np.asarray(V_, dtype=np.float64)
        self.origin = tuple(float(x) for x in (V64.min(axis=0) + V64.max(axis=0)) / 2.0)        # positions go to the card relative to the middle of the model: float32 keeps its fine detail near the camera even when the IFC sits far from the origin
        rank = coplanar_rank(V64, F_, C_)
        for batch, m in ((self.solid, ~see), (self.glass, see)):
            if not m.any():
                batch.count = 0
                continue
            pos = np.ascontiguousarray((V64[F_[m]] - np.array(self.origin)).reshape(-1, 3), dtype=np.float32)            # three corners per triangle
            col = np.ascontiguousarray(np.repeat(C_[m], 3, axis=0))
            batch.fill(self.prog, pos, col, np.repeat(rank[m], 3))
        self.count = self.solid.count + self.glass.count

    def _matrix(self, TX, TY):
        """TX, TY: half width and height of the pinhole view that is drawn, as tangents (the lens decides: wider when it shifts or bends the picture)."""
        e = self.o.eye
        h, a = math.radians(e.heading), math.radians(e.view_pitch())
        fw = (math.sin(h) * math.cos(a), math.cos(h) * math.cos(a), math.sin(a))
        rt = (math.cos(h), -math.sin(h), 0.0)
        up = (-math.sin(h) * math.sin(a), -math.cos(h) * math.sin(a), math.cos(a))
        near, far = 0.1, getattr(self, "far", 3000.0)
        fx = 1.0 / TX
        fy = 1.0 / TY
        ox, oy, oz = getattr(self, "origin", (0.0, 0.0, 0.0))
        eye = (e.x - ox, e.y - oy, e.z - oz)
        d = lambda v: -(v[0] * eye[0] + v[1] * eye[1] + v[2] * eye[2])
        A, B = (far + near) / (near - far), 2.0 * far * near / (near - far)
        rows = [[fx * rt[0], fx * rt[1], fx * rt[2], fx * d(rt)],
                [fy * up[0], fy * up[1], fy * up[2], fy * d(up)],
                [-A * fw[0], -A * fw[1], -A * fw[2], -A * d(fw) + B],
                [fw[0], fw[1], fw[2], d(fw)]]
        return QMatrix4x4(*[float(x) for r in rows for x in r])

    def _fbos(self, w, h):
        if self._fsize == (w, h) and self.fbo_c is not None:
            return
        fm = QOpenGLFramebufferObjectFormat()
        fm.setAttachment(QOpenGLFramebufferObject.Attachment.Depth)
        fm.setSamples(4)
        self.fbo_ms = QOpenGLFramebufferObject(w, h, fm)                                       # the picture, smoothed (4x)
        fc = QOpenGLFramebufferObjectFormat()
        self.fbo_c = QOpenGLFramebufferObject(w, h, fc)                                        # the smoothed picture, ready to read
        fz = QOpenGLFramebufferObjectFormat()
        fz.setAttachment(QOpenGLFramebufferObject.Attachment.Depth)
        fz.setInternalTextureFormat(0x8814)                                                    # GL_RGBA32F: the distance of every pixel
        self.fbo_z = QOpenGLFramebufferObject(w, h, fz)
        self._fsize = (w, h)

    def _draw_batch(self, b):
        if b is not None and b.count:
            b.vao.bind()
            self.f.glDrawArrays(0x4, 0, b.count)
            b.vao.release()

    def paintGL(self):
        dpr = self.devicePixelRatioF()
        r = self.frame_rect()
        f = getattr(self, "f", None)
        if not self.failed and self.prog is not None:
            try:
                if self._pending is not None:
                    self._upload()
                dfbo = self.defaultFramebufferObject()
                f.glBindFramebuffer(0x8D40, dfbo)
                f.glViewport(0, 0, int(self.width() * dpr), int(self.height() * dpr))
                f.glClearColor(24 / 255.0, 26 / 255.0, 30 / 255.0, 1.0)
                f.glClear(0x4000 | 0x100)                                                          # colour | depth
                if self.count and r.width() > 8 and r.height() > 8:
                    w, h = int(r.width() * dpr), int(r.height() * dpr)
                    ln_ = self.o.eye.lens_now()
                    _hf, ws, hs, TX, TY = ln_.source(w, h)                                         # the pinhole view that holds the picture: as big as the picture, wider when the lens shifts or bends it
                    self._fbos(ws, hs)
                    mvp = self._matrix(TX, TY)
                    sun = QVector3D(*[float(x_) for x_ in Z.SUN])
                    # 1. the scene: solid surfaces, then glass blended over them
                    self.fbo_ms.bind()
                    f.glViewport(0, 0, ws, hs)
                    f.glClearColor(Z.SKY[0] / 255.0, Z.SKY[1] / 255.0, Z.SKY[2] / 255.0, 1.0)
                    f.glClear(0x4000 | 0x100)
                    f.glEnable(0xB71)                                                              # depth test
                    f.glDepthFunc(0x201)
                    P_ = self.prog
                    P_.bind()
                    P_.setUniformValue(P_.uniformLocation("mvp"), mvp)
                    f.glUniform3f(P_.uniformLocation("sun"), float(Z.SUN[0]), float(Z.SUN[1]), float(Z.SUN[2]))
                    f.glUniform1f(P_.uniformLocation("lit"), 0.0 if self.o.unlit else 1.0)
                    self._draw_batch(self.solid)
                    if self.glass.count:
                        f.glEnable(0xBE2)                                                          # blend
                        f.glBlendFunc(0x302, 0x303)                                                # source alpha, one minus source alpha
                        f.glDepthMask(0)
                        self._draw_batch(self.glass)
                        f.glDepthMask(1)
                        f.glDisable(0xBE2)
                    P_.release()
                    f.glDisable(0xB71)
                    self.fbo_ms.release()
                    QOpenGLFramebufferObject.blitFramebuffer(self.fbo_c, self.fbo_ms)
                    # 2. the distance of every solid pixel (for the ambient occlusion)
                    ao = float(getattr(self.o, "ao_strength", 1.0))
                    if ao > 0:
                        self.fbo_z.bind()
                        f.glViewport(0, 0, ws, hs)
                        f.glClearColor(0.0, 0.0, 0.0, 0.0)
                        f.glClear(0x4000 | 0x100)
                        f.glEnable(0xB71)
                        f.glDepthFunc(0x201)
                        Z_ = self.pz
                        Z_.bind()
                        Z_.setUniformValue(Z_.uniformLocation("mvp"), mvp)
                        self._draw_batch(self.solid)
                        Z_.release()
                        f.glDisable(0xB71)
                        self.fbo_z.release()
                    # 3. onto the widget: the picture, darkened a little in corners and creases
                    f.glBindFramebuffer(0x8D40, dfbo)
                    f.glViewport(int(r.x() * dpr), int((self.height() - r.bottom()) * dpr), w, h)
                    Q_ = self.pp
                    Q_.bind()
                    f.glActiveTexture(0x84C0)
                    f.glBindTexture(0xDE1, self.fbo_c.texture())
                    f.glActiveTexture(0x84C1)
                    f.glBindTexture(0xDE1, self.fbo_z.texture())
                    f.glTexParameteri(0xDE1, 0x2801, 0x2600)                                       # nearest: exact distances, no blending between pixels
                    f.glTexParameteri(0xDE1, 0x2800, 0x2600)
                    f.glActiveTexture(0x84C0)
                    f.glUniform1i(Q_.uniformLocation("colTex"), 0)
                    f.glUniform1i(Q_.uniformLocation("zTex"), 1)
                    f.glUniform2f(Q_.uniformLocation("px"), 1.0 / ws, 1.0 / hs)
                    f.glUniform1f(Q_.uniformLocation("fpx"), (ws / 2.0) / TX)
                    f.glUniform4f(Q_.uniformLocation("lensA"), float(ln_.tx0()), float(TX), float(TY), float(h) / float(w))
                    f.glUniform4f(Q_.uniformLocation("lensB"), float(ln_.shx), float(ln_.shy), float(ln_._kk(float(h) / float(w))), float(ln_.vig))
                    f.glUniform1f(Q_.uniformLocation("rad"), 0.6)
                    f.glUniform1f(Q_.uniformLocation("strength"), ao)
                    self.empty.bind()
                    f.glDrawArrays(0x4, 0, 3)
                    self.empty.release()
                    Q_.release()
            except Exception as ex:
                self._fail(str(ex))
        p = QPainter(self)
        if self.failed or self.prog is None:
            p.fillRect(self.rect(), QColor(24, 26, 30))
            if self.img is not None:
                p.drawImage(r, self.img)
        elif not self.count:
            p.setPen(QColor("#9aa3ad"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Open a 3D model of the room or house to start.")
        self._overlay(p, r)
        p.end()


class _Sink:
    """Swallows the old row layouts: the widgets are kept as attributes and placed by RoomViewer._arrange."""
    def addWidget(self, *a, **k): pass
    def addStretch(self, *a, **k): pass
    def addLayout(self, *a, **k): pass


def _chev(open_, color="#9b968a", size=12, scale=3):
    """A small crisp chevron (down when open, right when closed)."""
    from PySide6.QtGui import QPixmap, QPainter, QPen, QColor
    from PySide6.QtCore import QPointF
    pm = QPixmap(size * scale, size * scale)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(color))
    pen.setWidthF(1.6 * scale)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    k = scale
    if open_:
        p.drawPolyline([QPointF(3 * k, 4.5 * k), QPointF(6 * k, 7.5 * k), QPointF(9 * k, 4.5 * k)])
    else:
        p.drawPolyline([QPointF(4.5 * k, 3 * k), QPointF(7.5 * k, 6 * k), QPointF(4.5 * k, 9 * k)])
    p.end()
    pm.setDevicePixelRatio(float(scale))
    return pm


class _Section(QFrame):
    """A card with an icon, a title and a chevron; click the header to fold it."""
    def __init__(self, title, icon="cube", open_=True):
        super().__init__()
        import look
        self.setObjectName("rvsec")
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.head = QFrame()
        self.head.setObjectName("rvhead")
        self.head.setCursor(Qt.CursorShape.PointingHandCursor)
        h = QHBoxLayout(self.head)
        h.setContentsMargins(12, 9, 12, 9)
        h.setSpacing(9)
        self.ic = QLabel()
        self.ic.setPixmap(look.icon_pixmap(icon, "#d9c27a", 18))
        self.ic.setFixedSize(20, 20)
        self.tt = QLabel(title)
        self.tt.setObjectName("rvtitle")
        self.ch = QLabel()
        self.ch.setFixedSize(14, 14)
        h.addWidget(self.ic)
        h.addWidget(self.tt, 1)
        h.addWidget(self.ch)
        self.body = QFrame()
        self.body.setObjectName("rvbody")
        self.grid = QGridLayout(self.body)
        self.grid.setContentsMargins(12, 4, 12, 12)
        self.grid.setHorizontalSpacing(8)
        self.grid.setVerticalSpacing(8)
        self._open = open_
        self._sync()
        self.head.mousePressEvent = lambda e: self.set_open(not self._open)
        v.addWidget(self.head)
        v.addWidget(self.body)

    def set_open(self, on):
        self._open = bool(on)
        self._sync()

    def _sync(self):
        self.body.setVisible(self._open)
        self.ch.setPixmap(_chev(self._open))


RV_QSS = """
QFrame#rvsec{background:#161512;border:1px solid #2a2721;border-radius:10px;}
QFrame#rvhead{background:transparent;border:none;}
QFrame#rvhead:hover QLabel#rvtitle{color:#ffffff;}
QLabel#rvtitle{color:#e6dcb2;font-size:13px;font-weight:700;background:transparent;}
QFrame#rvbody{background:transparent;border:none;}
QFrame#rvbody QLabel{color:#9b968a;background:transparent;}
QFrame#rvbody QLabel#rvfov{color:#d9c27a;font-weight:600;}
QFrame#rvbody QPushButton{background:#201e19;border:1px solid #302c24;border-radius:7px;padding:5px 10px;min-height:20px;color:#eceef0;}
QFrame#rvbody QPushButton:hover{background:#2b2618;border:1px solid #b39a55;color:#fff6dc;}
QFrame#rvbody QPushButton#rvprimary{background:#b39a55;border:1px solid #b39a55;color:#1a1608;font-weight:700;border-radius:8px;padding:8px 12px;min-height:22px;}
QFrame#rvbody QPushButton#rvprimary:hover{background:#e0cf94;border:1px solid #e0cf94;color:#1a1608;}
QPushButton#rvshot{background:#d9c27a;border:none;color:#1b1608;font-weight:800;font-size:15px;border-radius:10px;padding:12px 18px;min-height:26px;}
QPushButton#rvshot:hover{background:#ecd994;}
QPushButton#rvshot:pressed{background:#b39a55;}
"""


class RoomViewer(QDialog):
    def __init__(self, canvas):
        super().__init__(canvas.window())
        self.c = canvas
        self.setWindowTitle("Room viewer")
        self.setModal(False)
        self.resize(1040, 700)
        self.mesh = None
        self.shown = None
        self.name = ""
        self.eye = Eye()
        self.marks = []
        self._busy = False
        self._dirty = False
        self.unlit = False
        self._cut_key = None
        self._parts_cache = None
        lay = QVBoxLayout(self)
        top = _Sink()
        self.open_btn = QPushButton("Open 3D model (IFC, GLB, OBJ, 3DS...)")
        self.open_btn.setToolTip("ArchiCAD: File > Save as > IFC, or Wavefront OBJ, or use the glTF add-on. IFC and glTF are read with their units; OBJ in millimetres is detected and scaled.")
        self.open_btn.clicked.connect(self.open_model)
        self.block_btn = QPushButton("Block-out from picture...")
        self.block_btn.setToolTip("No 3D model? The assistant reads your finished picture and builds a simple room from it (walls, windows, boxes for the furniture). You can correct the sizes and positions before walking in it.")
        self.block_btn.clicked.connect(self.blockout)
        self.img_btn = QPushButton("Picture to 3D relief...")
        self.img_btn.setToolTip("Turns your finished picture into a 3D relief (a depth model runs on this computer) that you can look round and step about in a little. Good for small camera moves, not for the far side of the room.")
        self.img_btn.clicked.connect(self.picture_to_3d)
        self.gen_btn = QPushButton("Picture to 3D object (TRELLIS)...")
        self.gen_btn.setToolTip("Sends your picture through a 3D generator in the local engine (TRELLIS.2 or Hunyuan3D) and opens the textured 3D object it makes. Best for one piece of furniture or decor, not a whole room.")
        self.gen_btn.clicked.connect(self.picture_to_object)
        self.up_box = QComboBox()
        self.up_box.addItems(["Z is up (ArchiCAD, IFC)", "Y is up (some OBJ exports)"])
        self.up_box.setToolTip("Which way is up in the file. ArchiCAD and IFC use Z. glTF is always read correctly.")
        self.name_lab = QLabel("")
        self.name_lab.setStyleSheet("color:#9aa3ad;")
        top.addWidget(self.open_btn)
        top.addWidget(self.block_btn)
        top.addWidget(self.img_btn)
        top.addWidget(self.gen_btn)
        top.addWidget(self.up_box)
        top.addWidget(self.name_lab, 1)
        pass
        self.view = self._make_view()
        pass
        r1 = _Sink()
        r1.addWidget(QLabel("Lens"))
        self.lens = QComboBox()
        self.lens.setEditable(True)
        self.lens.addItems(LENSES)
        self.lens.setCurrentText("24")
        self.lens.setToolTip("Focal length in mm (full frame). 12-14 = ultra-wide, stretched edges and exaggerated depth; 16-18 = very wide; 24 = normal interior; 28-35 = natural; 50 = normal, no distortion; 85-135 = telephoto, flattened depth and shallow focus for close-ups of a lamp or armchair. The picture model is told which lens you used and draws that look.")
        self.lens.currentTextChanged.connect(self._lens_changed)
        r1.addWidget(self.lens)
        r1.addWidget(QLabel("mm"))
        r1.addWidget(QLabel("  Eye height"))
        self.eh = QDoubleSpinBox()
        self.eh.setRange(0.2, 3.5)
        self.eh.setSingleStep(0.1)
        self.eh.setValue(1.5)
        self.eh.setSuffix(" m")
        self.eh.setToolTip("How high the camera is above the floor when you press 'Stand on the floor'. 1.5 m is standing, 0.8 m sitting, 0.4 m low angle.")
        r1.addWidget(self.eh)
        self.floor_btn = QPushButton("Stand on the floor")
        self.floor_btn.setToolTip("Puts the camera at this eye height above the floor under it (use after walking up or down a level).")
        self.floor_btn.clicked.connect(self.stand)
        r1.addWidget(self.floor_btn)
        self.over_btn = QPushButton("Overview")
        self.over_btn.setToolTip("Lifts the camera high above the model looking down at it, so you can see where you are and walk from there. Tick 'Hide roof and ceilings' to see into the rooms.")
        self.over_btn.clicked.connect(self.overview)
        r1.addWidget(self.over_btn)
        self.gpu_cb = QCheckBox("Graphics card")
        self.gpu_cb.setToolTip("Draws the live view on the graphics card, so big models (IFC) move smoothly. Untick if the view stays black or looks wrong: it then uses the processor.")
        self.gpu_cb.setChecked(bool(getattr(self.view, "gl", False)))
        self.gpu_cb.toggled.connect(self._set_gpu)
        r1.addWidget(self.gpu_cb)
        r1.addStretch(1)
        pass
        rc = _Sink()                                                       # the camera, the way V-Ray's Physical Camera has it
        rc.addWidget(QLabel("Camera"))

        def cspin(label, lo, hi, val, step, dec, tip, suf=""):
            rc.addWidget(QLabel(label))
            b = QDoubleSpinBox()
            b.setRange(lo, hi)
            b.setSingleStep(step)
            b.setDecimals(dec)
            b.setValue(val)
            if suf:
                b.setSuffix(suf)
            b.setToolTip(tip)
            b.valueChanged.connect(self._lens_ui)
            rc.addWidget(b)
            return b
        self.film = cspin("Film", 8, 120, 36.0, 1.0, 1, "Film gate: the width of the sensor or film, in mm. 36 = full frame (V-Ray's default); 23.5 = APS-C; 24 x 36 negative = 36. With the focal length it sets the field of view: the same lens sees a narrower view on a smaller film.", " mm")
        self.shx = cspin("Shift H", -1.0, 1.0, 0.0, 0.02, 2, "Horizontal lens shift, as a fraction of the film width (V-Ray: horizontal shift). Slides the picture sideways without turning the camera, so walls stay parallel.")
        self.shy = cspin("Shift V", -1.0, 1.0, 0.0, 0.02, 2, "Vertical lens shift, as a fraction of the film width (V-Ray: vertical shift). Raises or lowers the frame without tilting the camera: stand level, shift up to take in the top of a building and every vertical stays vertical (architectural two-point perspective).")
        self.dist_sp = cspin("Distortion", -1.0, 1.0, 0.0, 0.02, 2, "Lens distortion (V-Ray: distortion). Positive = barrel (straight lines bow outward, as on cheap wide lenses and fisheye-ish looks), negative = pincushion. 0 = a perfect rectilinear lens. Wide lenses already stretch things near the edges by perspective alone, with no distortion set.")
        self.vig = cspin("Vignetting", 0.0, 1.0, 0.0, 0.05, 2, "Light falls off towards the corners (V-Ray: vignetting; the real cos^4 law at 1.0). Stronger on wide lenses.")
        self.straight_cb = QCheckBox("Straight verticals")
        self.straight_cb.setToolTip("The camera stays level when you look up or down and the film shifts instead (V-Ray: vertical shift / guess vertical tilt). Walls keep parallel edges like an architectural photograph.")
        self.straight_cb.toggled.connect(self._lens_ui)
        rc.addWidget(self.straight_cb)
        self.cam_reset = QPushButton("Reset camera")
        self.cam_reset.setToolTip("Film 36 mm, no shift, no distortion, no vignetting, tilting camera.")
        self.cam_reset.clicked.connect(self._cam_reset)
        rc.addWidget(self.cam_reset)
        self.fov_lbl = QLabel("")
        self.fov_lbl.setStyleSheet("color:#c9b36a;")
        rc.addWidget(self.fov_lbl)
        rc.addStretch(1)
        pass
        r2 = _Sink()
        self.cut_cb = QCheckBox("Hide roof and ceilings above")
        self.cut_cb.setToolTip("Leaves out every surface that lies completely above this height, so from the overview you look into the rooms. Untick before taking an eye-level shot inside a room.")
        self.cut_cb.toggled.connect(self.changed)
        self.cut = QDoubleSpinBox()
        self.cut.setRange(-50, 500)
        self.cut.setDecimals(1)
        self.cut.setSuffix(" m")
        self.cut.setValue(2.6)
        self.cut.valueChanged.connect(self.changed)
        self.clay_cb = QCheckBox("All grey (ignore model colours)")
        self.clay_cb.setToolTip("Draws every surface plain grey. The finished picture then decides all colours and materials. Leave it off if the model's colours help show what is what.")
        self.clay_cb.toggled.connect(self.changed)
        r2.addWidget(self.cut_cb)
        r2.addWidget(self.cut)
        r2.addWidget(self.clay_cb)
        r2.addWidget(QLabel("  Picture size"))
        self.size_box = QComboBox()
        self.size_box.addItems(list(SIZES))
        self.size_box.currentTextChanged.connect(self.changed)
        r2.addWidget(self.size_box)
        r2.addStretch(1)
        pass
        r2b = _Sink()
        self.box_cb = QCheckBox("Cut to a box")
        self.box_cb.setToolTip("Hides everything outside a box, so with a whole house loaded you only see (and draw) the room you want: faster and easier to move and aim. The box outline is drawn in yellow. Walls that run through the box are cut exactly at it.")
        self.box_cb.toggled.connect(self._box_toggled)
        r2b.addWidget(self.box_cb)
        self.bx = []
        for nm in ("x from", "x to", "y from", "y to", "up from", "up to"):
            r2b.addWidget(QLabel(nm))
            sp = QDoubleSpinBox()
            sp.setRange(-5000, 5000)
            sp.setDecimals(2)
            sp.setSingleStep(0.25)
            sp.setSuffix(" m")
            sp.valueChanged.connect(self.changed)
            self.bx.append(sp)
            r2b.addWidget(sp)
        self.box_size = QDoubleSpinBox()
        self.box_size.setRange(1.0, 200.0)
        self.box_size.setValue(5.0)
        self.box_size.setSuffix(" m wide")
        self.box_size.setToolTip("Width and depth of the box that 'Box round me' makes.")
        self.box_me = QPushButton("Box round me")
        self.box_me.setToolTip("Makes the box this wide, centred on where the camera stands, from the floor under it up to the ceiling height (3 m). Stand in the middle of the room first, then adjust the six numbers.")
        self.box_me.clicked.connect(self.box_round_me)
        r2b.addWidget(self.box_size)
        r2b.addWidget(self.box_me)
        r2b.addStretch(1)
        pass
        r3 = _Sink()
        r3.addWidget(QLabel("Saved views"))
        self.marks_box = QComboBox()
        pass
        self.marks_box.activated.connect(self.go_mark)
        r3.addWidget(self.marks_box)
        self.mark_btn = QPushButton("Save this view")
        self.mark_btn.clicked.connect(self.save_mark)
        r3.addWidget(self.mark_btn)
        r3.addWidget(QLabel("   Reference picture"))
        self.ref_box = QComboBox()
        pass
        self.ref_box.setToolTip("Your finished render of this room: it is connected to the Match Angle card as the reference, so the shot is painted with its furniture, materials and light.")
        r3.addWidget(self.ref_box)
        self.goref_btn = QPushButton("Go to the photo's camera")
        self.goref_btn.setToolTip("Puts the Room viewer exactly where the reference photo was taken. Take a shot from there and the projection is clean; then walk a little at a time to your new angle.")
        self.goref_btn.clicked.connect(self.go_ref_camera)
        r3.addWidget(self.goref_btn)
        r3.addWidget(QLabel("  Send to"))
        self.to_box = QComboBox()
        pass
        r3.addWidget(self.to_box)
        self.depth_cb = QCheckBox("Depth map")
        self.depth_cb.setChecked(True)
        self.depth_cb.setToolTip("Also makes a depth map of the same camera (near white, far black) so the AI keeps walls and furniture in front of what is behind. Takes a little longer.")
        r3.addWidget(self.depth_cb)
        self.fuse_cb = QCheckBox("Fused room")
        self.fuse_cb.setChecked(False)
        self.fuse_cb.setToolTip("A separate mode for Take shot with the first frame locked (off = everything works as before). The model's walls, floor and ceiling fill the places the photo never saw (the floor behind the bed, the wall behind a lamp), "
                                "and the depth map takes the model's exact depth for walls, floor and ceiling where it agrees with the photo's own depth, and the photo's depth for furniture the model lacks. Straight edges, no holes.")
        r3.addWidget(self.fuse_cb)
        self.dz_fixed = QCheckBox("Fixed Z-depth")
        self.dz_fixed.setToolTip("Z-depth range of the depth map, like V-Ray's Z-depth min / max: white = the near distance, black = the far distance, in between follows distance. Off = chosen automatically from what the camera sees (the values show what it chose).")
        r3.addWidget(self.dz_fixed)
        self.dz_near = QDoubleSpinBox()
        self.dz_far = QDoubleSpinBox()
        for q_, v_, lab_ in ((self.dz_near, 0.5, "near"), (self.dz_far, 12.0, "far")):
            q_.setRange(0.05, 500.0)
            q_.setDecimals(2)
            q_.setSingleStep(0.5)
            q_.setSuffix(" m")
            q_.setValue(v_)
            q_.setToolTip("The %s end of the Z-depth range. Used when 'Fixed Z-depth' is ticked." % lab_)
            r3.addWidget(q_)
            q_.valueChanged.connect(self._dz_changed)
        self.dz_fixed.toggled.connect(self._dz_changed)
        r3.addStretch(1)
        pass
        r5 = _Sink()
        self.ov_cb = QCheckBox("Match reference photo")
        self.ov_cb.setToolTip("Shows the finished reference picture faintly over the 3D view. Walk the camera (and set the lens) until the walls, windows and ceiling line up with the photo, then press Lock camera. After that every new shot also gets the reference projected onto the 3D room, so the bed, painting, mirror and plant land exactly where they really stand.")
        self.ov_cb.toggled.connect(self.ov_toggled)
        r5.addWidget(self.ov_cb)
        r5.addWidget(QLabel("  See-through"))
        from PySide6.QtWidgets import QSlider
        self.ov_op = QSlider(Qt.Orientation.Horizontal)
        self.ov_op.setRange(5, 95)
        self.ov_op.setValue(50)
        self.ov_op.setFixedWidth(140)
        self.ov_op.valueChanged.connect(lambda _=0: self.view.update())
        r5.addWidget(self.ov_op)
        self.lock_btn = QPushButton("Lock camera to the photo")
        self.lock_btn.setToolTip("Remember this camera as the place the reference photo was taken from.")
        self.lock_btn.clicked.connect(self.lock_ref)
        r5.addWidget(self.lock_btn)
        self.lock_clr = QPushButton("Clear")
        self.lock_clr.clicked.connect(self.unlock_ref)
        r5.addWidget(self.lock_clr)
        self.lock_lbl = QLabel("")
        self.lock_lbl.setStyleSheet(_palette.theme_qss("color:#d9c27a;"))
        r5.addWidget(self.lock_lbl)
        r5.addStretch(1)
        pass
        r4 = _Sink()
        self.shot_btn = QPushButton("Take shot")
        self.shot_btn.setStyleSheet("font-weight:700;padding:6px 18px;")
        self.shot_btn.clicked.connect(self.take_shot)
        self.help = QLabel(HELP)
        self.help.setStyleSheet("color:#9aa3ad;")
        r4.addWidget(self.shot_btn)
        r4.addWidget(self.help, 1)
        pass
        self.status = QLabel("")
        self.status.setWordWrap(True)
        pass
        self._arrange(lay)
        self.refresh_targets()

    def _arrange(self, lay):
        """Picture on the left; the controls grouped in folding sections on the right; Take shot always in reach."""
        from PySide6.QtWidgets import QScrollArea, QFrame, QSizePolicy
        self.resize(1400, 820)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(8)
        main = QHBoxLayout()
        main.setSpacing(12)
        left = QVBoxLayout()
        left.addWidget(self.view, 1)
        self.help.setWordWrap(True)
        self.help.setStyleSheet("color:#8c95a0;")
        left.addWidget(self.help)
        self.status.setWordWrap(True)
        left.addWidget(self.status)
        main.addLayout(left, 1)
        panel = QWidget()
        pv = QVBoxLayout(panel)
        pv.setContentsMargins(0, 0, 6, 0)
        pv.setSpacing(10)

        def L(t, tip=""):
            q = QLabel(t)
            q.setStyleSheet("color:#aeb6bf;")
            if tip:
                q.setToolTip(tip)
            return q

        def fit(w, mn=70):
            w.setMinimumWidth(mn)
            w.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
            if isinstance(w, QComboBox):
                w.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
                w.setMinimumContentsLength(8)
            return w
        # 1 model
        sm = _Section("Model", "cube", True)
        g = sm.grid
        self.open_btn.setObjectName("rvprimary")
        g.addWidget(self.open_btn, 0, 0, 1, 2)
        g.addWidget(L("Up axis"), 1, 0)
        g.addWidget(fit(self.up_box), 1, 1)
        self.name_lab.setWordWrap(True)
        g.addWidget(self.name_lab, 2, 0, 1, 2)
        self.studio_btn = QPushButton("MOT Forge (3D)...")
        self.studio_btn.setToolTip("Opens MOT Forge, the 3D workspace: 3ds Max style shapes and views with a Houdini style node network.")
        self.studio_btn.clicked.connect(lambda: __import__("forge_window").open_forge(self))
        g.addWidget(self.studio_btn, 3, 0, 1, 2)
        pv.addWidget(sm)
        sb = _Section("No 3D model? Make one from a picture", "image", False)
        for i, bt in enumerate((self.block_btn, self.img_btn, self.gen_btn)):
            sb.grid.addWidget(bt, i, 0)
        pv.addWidget(sb)
        # 2 walk
        sw = _Section("Walk and lens", "compass", True)
        g = sw.grid
        g.addWidget(L("Lens"), 0, 0)
        g.addWidget(fit(self.lens), 0, 1)
        g.addWidget(L("mm"), 0, 2)
        g.addWidget(L("Eye height"), 1, 0)
        g.addWidget(fit(self.eh), 1, 1, 1, 2)
        g.addWidget(self.floor_btn, 2, 0, 1, 2)
        g.addWidget(self.over_btn, 2, 2)
        g.addWidget(self.gpu_cb, 3, 0, 1, 3)
        pv.addWidget(sw)
        # 3 camera
        sc = _Section("Camera  (V-Ray style)", "viewfinder", True)
        g = sc.grid
        g.addWidget(L("Film"), 0, 0)
        g.addWidget(fit(self.film, 88), 0, 1)
        g.addWidget(L("Distortion"), 0, 2)
        g.addWidget(fit(self.dist_sp), 0, 3)
        g.addWidget(L("Shift H"), 1, 0)
        g.addWidget(fit(self.shx), 1, 1)
        g.addWidget(L("Shift V"), 1, 2)
        g.addWidget(fit(self.shy), 1, 3)
        g.addWidget(L("Vignetting"), 2, 0)
        g.addWidget(fit(self.vig), 2, 1)
        g.addWidget(self.straight_cb, 2, 2, 1, 2)
        g.addWidget(self.fov_lbl, 3, 0, 1, 3)
        g.addWidget(self.cam_reset, 3, 3)
        pv.addWidget(sc)
        # 4 what to show
        ss = _Section("What to show", "layers", True)
        g = ss.grid
        g.addWidget(self.cut_cb, 0, 0, 1, 3)
        g.addWidget(fit(self.cut, 92), 0, 3)
        g.addWidget(self.clay_cb, 1, 0, 1, 4)
        g.addWidget(L("Picture size"), 2, 0)
        g.addWidget(fit(self.size_box), 2, 1, 1, 3)
        g.addWidget(self.box_cb, 3, 0, 1, 4)
        for i, nm in enumerate(("x", "y", "up")):
            g.addWidget(L(nm + " from"), 4 + i, 0)
            g.addWidget(fit(self.bx[2 * i], 60), 4 + i, 1)
            g.addWidget(L("to"), 4 + i, 2)
            g.addWidget(fit(self.bx[2 * i + 1], 60), 4 + i, 3)
        g.addWidget(fit(self.box_size), 7, 0, 1, 2)
        g.addWidget(self.box_me, 7, 2, 1, 2)
        pv.addWidget(ss)
        # 5 match the reference
        sr = _Section("Match the reference photo", "pin", False)
        g = sr.grid
        g.addWidget(self.ov_cb, 0, 0, 1, 3)
        g.addWidget(L("See-through"), 1, 0)
        self.ov_op.setFixedWidth(16777215)
        g.addWidget(self.ov_op, 1, 1, 1, 2)
        g.addWidget(self.lock_btn, 2, 0, 1, 2)
        g.addWidget(self.lock_clr, 2, 2)
        g.addWidget(self.lock_lbl, 3, 0, 1, 3)
        pv.addWidget(sr)
        # 6 views and output
        so = _Section("Views and output", "export", True)
        g = so.grid
        g.addWidget(L("Saved views"), 0, 0)
        g.addWidget(fit(self.marks_box), 0, 1)
        g.addWidget(self.mark_btn, 0, 2)
        g.addWidget(L("Reference"), 1, 0)
        g.addWidget(fit(self.ref_box), 1, 1, 1, 2)
        g.addWidget(L("Send to"), 2, 0)
        g.addWidget(fit(self.to_box), 2, 1, 1, 2)
        g.addWidget(self.depth_cb, 3, 0, 1, 2)
        g.addWidget(self.fuse_cb, 3, 2)
        g.addWidget(self.dz_fixed, 4, 0)
        g.addWidget(fit(self.dz_near, 60), 4, 1)
        g.addWidget(fit(self.dz_far, 60), 4, 2)
        pv.addWidget(so)
        pv.addStretch(1)
        for w in panel.findChildren(QDoubleSpinBox):
            w.setMinimumWidth(60)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setFrameShape(QFrame.Shape.NoFrame)
        sa.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        sa.setWidget(panel)
        side = QVBoxLayout()
        side.setSpacing(8)
        side.addWidget(sa, 1)
        self.shot_btn.setObjectName("rvshot")
        self.shot_btn.setStyleSheet("")
        self.shot_btn.setMinimumHeight(48)
        side.addWidget(self.shot_btn)
        wrap = QWidget()
        wrap.setLayout(side)
        wrap.setFixedWidth(410)
        main.addWidget(wrap)
        lay.addLayout(main, 1)
        from PySide6.QtCore import QSize
        import look
        for bt, nm, dark in ((self.open_btn, "import", True), (self.studio_btn, "cube", False), (self.block_btn, "room", False), (self.img_btn, "image", False), (self.gen_btn, "cube", False),
                             (self.floor_btn, "floor", False), (self.over_btn, "eye", False), (self.cam_reset, "refresh", False),
                             (self.box_me, "cube", False), (self.mark_btn, "save", False), (self.lock_btn, "pin", False),
                             (self.lock_clr, "close", False), (self.shot_btn, "viewfinder", True)):
            bt.setIcon(look.make_icon(nm, "#1a1608" if dark else "#d9c27a", 18 if bt is self.shot_btn else 16))
            bt.setIconSize(QSize(20, 20) if bt is self.shot_btn else QSize(16, 16))
        self.fov_lbl.setObjectName("rvfov")
        self.fov_lbl.setStyleSheet("")
        self.lock_lbl.setStyleSheet(_palette.theme_qss("color:#d9c27a;"))
        _q = look.light_qss(RV_QSS) if look.light() else RV_QSS
        panel.setStyleSheet(_q)
        wrap.setStyleSheet(_q)
        self._sections = (sm, sb, sw, sc, ss, sr, so)

    # ---- the canvas side
    def refresh_targets(self):
        """Fills 'Reference picture' and 'Send to' from what is on the canvas now."""
        import node_angle as A
        import node_roomangle as RA
        from node_canvas import ImageNode
        keep_ref, keep_to = self.ref_box.currentData(), self.to_box.currentData()
        self.ref_box.clear()
        self.ref_box.addItem("(none: I connect it myself)", None)
        for n in self.c.nodes:
            if n.out_type == "image" and not isinstance(n, (A.AngleNode, RA.RoomAngleNode)) and getattr(n, "path", "") and os.path.exists(n.path) and not getattr(n, "site", False) and not getattr(n, "room_shot", False) and not getattr(n, "room_proj", False):
                self.ref_box.addItem(str(n.title)[:40], n)
        self.to_box.clear()
        angs = [n for n in self.c.nodes if isinstance(n, (RA.RoomAngleNode, A.AngleNode))]
        for n in angs:
            self.to_box.addItem(str(n.title)[:34], n)
        self.to_box.addItem("A new Match Angle (Room) card", "new")
        sel = [n for n in angs if n.isSelected()]
        pick = sel[0] if sel else (angs[-1] if angs else "new")
        for i in range(self.to_box.count()):
            if self.to_box.itemData(i) is pick or (keep_to is not None and self.to_box.itemData(i) is keep_to and not sel):
                self.to_box.setCurrentIndex(i)
                break
        for i in range(self.ref_box.count()):
            if keep_ref is not None and self.ref_box.itemData(i) is keep_ref:
                self.ref_box.setCurrentIndex(i)
        if self.ref_box.currentIndex() <= 0:
            for n in self.c.nodes:
                if getattr(n, "isSelected", None) and n.isSelected() and n.out_type == "image" and not isinstance(n, A.AngleNode) and getattr(n, "path", ""):
                    j = self.ref_box.findData(n)
                    if j > 0:
                        self.ref_box.setCurrentIndex(j)

    def showEvent(self, e):
        self.refresh_targets()
        super().showEvent(e)

    # ---- model
    def open_model(self):
        fp, _ = QFileDialog.getOpenFileName(self, "Open the 3D model of the room", os.path.expanduser("~"), "3D models (*.ifc *.glb *.gltf *.obj *.3ds *.stl *.ply *.usd *.usda *.usdc *.usdz *.blend);;All files (*.*)")
        if not fp:
            return
        self.status.setText("Reading the model (an IFC of a whole house can take a minute)...")
        self.open_btn.setEnabled(False)
        yup = self.up_box.currentIndex() == 1
        def read(prog):
            path_ = fp
            if os.path.splitext(fp)[1].lower() in (".usd", ".usda", ".usdc", ".usdz", ".blend"):
                import fusion_bridge
                import look
                prog("Reading it with the 3D engine (this can take a moment)...")
                path_ = fusion_bridge.convert_to_glb(fp, look.SETTINGS)             # the 3D engine turns it into a GLB, which the viewer reads with colours
            if os.path.splitext(path_)[1].lower() in (".glb", ".gltf"):
                try:
                    import gen3d
                    soup, info = gen3d.load_colored(path_)
                    return soup, info, True
                except Exception:
                    pass                                                  # trimesh could not read it: the program's own reader
            if os.path.splitext(fp)[1].lower() == ".ifc":
                soup, info = V.load_ifc_soup(fp, yup, prog)
                return soup, info, False
            m, info = V.load_mesh(fp, yup)
            return m, info, False
        th = _Work(read, self.c)
        th.progress.connect(self.status.setText)

        def fin(res, err):
            self.c._threads = [t for t in self.c._threads if t.isRunning()]
            self.open_btn.setEnabled(True)
            if err or not res:
                self.status.setText(str(err or "Could not read that model.")[:500])
                return
            mesh, info, tex = res
            self.set_model(mesh, os.path.basename(fp), info, unlit=tex)
        th.done.connect(fin)
        th.finished.connect(th.deleteLater)
        self.c._threads.append(th)
        th.start()

    def blockout(self):
        """Window: read the layout of the room from the reference picture (or paste / edit it), then build the boxes."""
        import blockout as B
        from PySide6.QtWidgets import QPlainTextEdit
        ref = self.ref_box.currentData()
        path = getattr(ref, "path", "") if ref is not None else ""
        if not path:
            fp, _ = QFileDialog.getOpenFileName(self, "The finished picture of the room", os.path.expanduser("~"), "Pictures (*.png *.jpg *.jpeg *.webp);;All files (*.*)")
            path = fp
        dlg = QDialog(self)
        dlg.setWindowTitle("Block-out room")
        dlg.resize(760, 640)
        v = QVBoxLayout(dlg)
        v.addWidget(QLabel("The room as a layout (metres; south-west corner = 0,0; x east, y north; facing = compass direction the front points). Edit anything that is wrong, then build."))
        ed = QPlainTextEdit(getattr(self, "_layout_text", ""))
        ed.setStyleSheet("font-family:Consolas,monospace;")
        v.addWidget(ed, 1)
        st = QLabel("")
        st.setWordWrap(True)
        v.addWidget(st)
        row = QHBoxLayout()
        read = QPushButton("Read the room from the picture")
        read.setEnabled(bool(path))
        build = QPushButton("Build the room")
        build.setStyleSheet("font-weight:700;")
        row.addWidget(read)
        row.addStretch(1)
        row.addWidget(build)
        v.addLayout(row)

        def do_read():
            import ai_ui
            import local_ai
            k = ai_ui.llm_key()
            if not local_ai.llm_ready(k) and not ai_ui.ensure_llm(self.c.window(), self.c.win):
                st.setText("No writing assistant is set up (Models > Voice and assistant). A cloud one (Claude, ChatGPT, Gemini) reads rooms best.")
                return
            read.setEnabled(False)
            st.setText("Reading the room from the picture...")
            th = _Work(lambda prog: B.read_picture(k, path, prog), self.c)
            th.progress.connect(st.setText)

            def fin(res, err):
                self.c._threads = [t for t in self.c._threads if t.isRunning()]
                read.setEnabled(True)
                if not str(k).startswith("cloud:"):
                    try:
                        local_ai.Llm.stop()
                    except Exception:
                        pass
                if err or not res:
                    st.setText("Could not read the room: %s" % str(err or "empty reply")[:300])
                    return
                import json
                ed.setPlainText(json.dumps(res[0], indent=1))
                st.setText("Read. Check the sizes and positions, then Build the room.")
            th.done.connect(fin)
            th.finished.connect(th.deleteLater)
            self.c._threads.append(th)
            th.start()

        def do_build():
            try:
                lay = B.parse(ed.toPlainText())
                soup, eye = B.build(lay)
            except Exception as ex:
                st.setText("Cannot build that: %s" % str(ex)[:300])
                return
            self._layout_text = ed.toPlainText()
            dlg.accept()
            self.set_model(soup, "Block-out", B.info(lay))
            if eye is not None:
                self.eye.x, self.eye.y, self.eye.z, self.eye.heading, self.eye.mm = eye
                self.eye.pitch = 0.0
                self.lens.blockSignals(True)
                self.lens.setCurrentText("%g" % self.eye.mm)
                self.lens.blockSignals(False)
                self.changed()
        read.clicked.connect(do_read)
        build.clicked.connect(do_build)
        dlg.exec()

    def picture_to_object(self):
        """Window: the picture, the generator workflow and the size, then the engine makes the 3D object."""
        import gen3d as G
        ref = self.ref_box.currentData()
        path = getattr(ref, "path", "") if ref is not None else ""
        if not path:
            fp, _ = QFileDialog.getOpenFileName(self, "The picture to turn into a 3D object", os.path.expanduser("~"), "Pictures (*.png *.jpg *.jpeg *.webp);;All files (*.*)")
            path = fp
        if not path:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Picture to 3D object")
        dlg.resize(620, 360)
        v = QVBoxLayout(dlg)
        v.addWidget(QLabel("Picture: %s" % os.path.basename(path)))
        wl = QLabel("")
        wl.setWordWrap(True)
        v.addWidget(wl)

        def show_wf():
            p = G.saved_workflow()
            wl.setText("Generator: " + (p if p else "TRELLIS.2 (built into ComfyUI, runs offline on this computer's graphics card)"))
        show_wf()
        pick = QPushButton("Use a different generator workflow instead (optional, ComfyUI Save API Format)...")
        v.addWidget(pick)
        how = QLabel("TRELLIS.2 makes a textured 3D object with PBR materials from one picture, best for a single piece of furniture or decor. A run takes a few minutes on the RTX 4090 and needs the engine's TRELLIS.2 model files (about 9 GB, downloaded once into the engine's models folder).")
        how.setWordWrap(True)
        how.setStyleSheet("color:#9aa3ad;")
        v.addWidget(how)
        row = QHBoxLayout()
        row.addWidget(QLabel("Largest size of the object"))
        sz = QDoubleSpinBox()
        sz.setRange(0.1, 6.0)
        sz.setDecimals(2)
        sz.setValue(1.6)
        sz.setSuffix(" m")
        sz.setToolTip("A generated object has no real size: it is scaled so its largest side is this long (a chair 0.9, an armchair 0.9, a bed 2.0, a sofa 2.2).")
        row.addWidget(sz)
        row.addStretch(1)
        v.addLayout(row)
        whole_cb = QCheckBox("Whole room: do not cut out the foreground (builds everything in the picture)")
        whole_cb.setToolTip("Normally the generator removes the background and builds only the main piece (the bed set). With this ticked the whole picture is built: walls, vanity wall, painting and bed in one model. A room is a hard job for an object generator, so expect softer detail than for one piece of furniture. Set 'Largest size' to the room's real length (4 to 6 m).")
        v.addWidget(whole_cb)
        st = QLabel("")
        st.setWordWrap(True)
        v.addWidget(st)
        go = QPushButton("Make the 3D object")
        go.setStyleSheet("font-weight:700;")
        v.addWidget(go)

        def choose():
            fp, _ = QFileDialog.getOpenFileName(dlg, "ComfyUI workflow (API format)", os.path.expanduser("~"), "Workflow (*.json);;All files (*.*)")
            if fp:
                st.setText(G.remember(fp) or "Workflow saved.")
                show_wf()

        def do():
            if not G.saved_workflow():
                try:
                    import mot_studio_render as M
                    miss = G.builtin_missing(M.comfy_target()[1])
                except Exception:
                    miss = []
                if miss:
                    st.setText("Not found in the engine's models folder: %s (fine if they are in one of your own model folders). Trying anyway; if the engine says a file is missing, download them from huggingface.co/Comfy-Org/TRELLIS.2 (dino_v3 from Comfy-Org/Pixal3D, birefnet from Comfy-Org/BiRefNet)." % ", ".join(miss))
            go.setEnabled(False)
            th = _Work(lambda prog: G.run(path, prog, whole=whole_cb.isChecked()), self.c)
            th.progress.connect(st.setText)

            def fin(res, err):
                self.c._threads = [t for t in self.c._threads if t.isRunning()]
                go.setEnabled(True)
                if err or not res:
                    st.setText("Could not make it: %s" % str(err or "no result")[:700])
                    return
                try:
                    soup, info = G.load_colored(res, fit=sz.value())
                except Exception as ex:
                    st.setText("The file was made but could not be read: %s" % str(ex)[:300])
                    return
                dlg.accept()
                self.set_model(soup, os.path.basename(res), info, unlit=True)
                self.eye.x, self.eye.y, self.eye.z, self.eye.heading, self.eye.pitch = 0.0, -max(1.5, sz.value() * 1.8), max(0.6, sz.value() * 0.5), 0.0, 0.0
                self.changed()
                self.status.setText("3D object: %s. Walk round it, then take shots. To place it in a room, use it as a reference view for Match Angle." % info)
            th.done.connect(fin)
            th.finished.connect(th.deleteLater)
            self.c._threads.append(th)
            th.start()
        pick.clicked.connect(choose)
        go.clicked.connect(do)
        dlg.exec()

    def picture_to_3d(self):
        """Window: the picture, the lens and the room's depth, then the depth model builds the relief."""
        import img3d as I
        ref = self.ref_box.currentData()
        path = getattr(ref, "path", "") if ref is not None else ""
        if not path:
            fp, _ = QFileDialog.getOpenFileName(self, "The finished picture of the room", os.path.expanduser("~"), "Pictures (*.png *.jpg *.jpeg *.webp);;All files (*.*)")
            path = fp
        if not path:
            return
        dlg = QDialog(self)
        dlg.setWindowTitle("Picture to 3D")
        v = QVBoxLayout(dlg)
        v.addWidget(QLabel("Picture: %s" % os.path.basename(path)))
        v.addWidget(QLabel("One picture does not know metres, so tell it roughly how deep the room is. The nearest and farthest points are spread over these distances."))

        def spin(label, lo, hi, val, suf, tip):
            row = QHBoxLayout()
            row.addWidget(QLabel(label))
            s_ = QDoubleSpinBox()
            s_.setRange(lo, hi)
            s_.setDecimals(1)
            s_.setValue(val)
            s_.setSuffix(suf)
            s_.setToolTip(tip)
            row.addWidget(s_)
            row.addStretch(1)
            v.addLayout(row)
            return s_
        mm = spin("Lens of the picture", 12, 85, 24, " mm", "The focal length the picture was made with (24 normal interior, 18 wide, 35 narrow). Wrong values bend the walls.")
        far = spin("Distance to the far wall", 1.5, 30, 5.5, " m", "How far the farthest wall or window is from the camera.")
        near = spin("Distance to the nearest thing", 0.3, 10, 1.5, " m", "How far the nearest object at the bottom of the picture is.")
        eh = spin("Camera height", 0.3, 3.0, 1.4, " m", "How high the camera was above the floor.")
        row = QHBoxLayout()
        row.addWidget(QLabel("Detail"))
        det = QComboBox()
        det.addItems(["Normal (256 points across)", "High (384, slower to walk in)", "Light (160, quick)"])
        row.addWidget(det)
        row.addStretch(1)
        v.addLayout(row)
        st = QLabel("The first time it fetches the depth model (about 100 MB)." if not I.have_model() else "")
        st.setWordWrap(True)
        v.addWidget(st)
        go = QPushButton("Make the 3D relief")
        go.setStyleSheet("font-weight:700;")
        v.addWidget(go)

        def do():
            cells = (256, 384, 160)[det.currentIndex()]
            go.setEnabled(False)
            args = (path, mm.value(), far.value(), near.value(), eh.value(), cells)
            th = _Work(lambda prog: I.make(*args, progress=prog), self.c)
            th.progress.connect(st.setText)

            def fin(res, err):
                self.c._threads = [t for t in self.c._threads if t.isRunning()]
                go.setEnabled(True)
                if err or not res:
                    st.setText("Could not make it: %s" % str(err or "no result")[:400])
                    return
                soup, eye, info = res
                dlg.accept()
                self.set_model(soup, os.path.basename(path), info, unlit=True)
                self.eye.x, self.eye.y, self.eye.z, self.eye.heading, self.eye.mm = eye
                self.eye.pitch = 0.0
                self.lens.blockSignals(True)
                self.lens.setCurrentText("%g" % self.eye.mm)
                self.lens.blockSignals(False)
                self.status.setText("3D relief from the picture: you start where the picture was taken. Small moves work (turn, step forward, sideways, lower or higher); further away the parts the picture never saw are empty. " + info)
                self.changed()
            th.done.connect(fin)
            th.finished.connect(th.deleteLater)
            self.c._threads.append(th)
            th.start()
        go.clicked.connect(do)
        dlg.exec()

    # ---- section box
    def box(self):
        v = [round(b.value(), 2) for b in self.bx]
        if v[1] <= v[0] or v[3] <= v[2] or v[5] <= v[4]:
            return None
        return tuple(v)

    def box_round_me(self):
        if self.mesh is None:
            return
        e = self.eye
        h = self.box_size.value() / 2.0
        fl = floor_under(self.mesh, e.x, e.y, e.z)
        if fl is None:
            fl = e.z - self.eh.value()
        for b, v in zip(self.bx, (e.x - h, e.x + h, e.y - h, e.y + h, fl - 0.1, fl + 3.0)):
            b.blockSignals(True)
            b.setValue(round(v, 2))
            b.blockSignals(False)
        self.box_cb.setChecked(True)
        self.changed()

    def _box_toggled(self, on):
        if on and self.box() is None and self.mesh is not None:
            self.box_round_me()
            return
        self.changed()

    def set_model(self, mesh, name, info="", unlit=False):
        self.unlit = unlit
        m = mesh if isinstance(mesh, tuple) else Z.soup_from_mesh(mesh)
        self.mesh = m
        self.name = name
        self._cut_key = None
        self.box_cb.blockSignals(True)
        self.box_cb.setChecked(False)
        self.box_cb.blockSignals(False)
        used = m[0][np.unique(m[1])]
        mn, mx = used.min(axis=0), used.max(axis=0)
        self.bbox = (float(mn[0]), float(mx[0]), float(mn[1]), float(mx[1]), float(mn[2]), float(mx[2]))
        self.cut.setValue(round(self.bbox[4] + 2.6, 1))
        self.eye = Eye()
        self.eye.mm = float(self.lens.currentText() or 24)
        self.eye.x, self.eye.y = (self.bbox[0] + self.bbox[1]) / 2.0, (self.bbox[2] + self.bbox[3]) / 2.0
        self.eye.z = self.bbox[4] + self.eh.value()
        self.marks = []
        self.marks_box.clear()
        self.name_lab.setText("%s: %s" % (name, info))
        self.status.setText("Walk to where the camera should stand, aim, then press Take shot. There is no collision: you can pass through walls, so use Overview to find your way.")
        self.stand()
        self.view.setFocus()

    def shot_size(self):
        return SIZES[self.size_box.currentText()]

    # ---- matching the camera to the reference photo
    ov_on = False
    ov_img = None
    ref_lock = None

    def _ref_path(self):
        n = self.ref_box.currentData()
        p = getattr(n, "path", "") if n is not None else ""
        if not (p and os.path.exists(p)):                      # nothing picked in this list: the reference set on the Match Angle card itself (its own reference box) is used
            import node_roomangle as RA
            sc = getattr(self, "_card_now", None)
            if sc is None:
                sc = self.to_box.currentData()
            cands = [sc] if sc in self.c.nodes else []
            for x in cands:
                q = getattr(x, "ref_path", "")
                if q and os.path.exists(q):
                    return q
            return ""
        return p

    def _camera_for(self, parts, path, folder, prog, cam_now):
        """The camera a reference photo was taken from, without the user doing anything: a picture the program made itself keeps its own camera; a photo found earlier is remembered; otherwise the camera is searched for."""
        import json
        d = None
        try:
            with open(self._lock_file(path)) as jf:
                d = json.load(jf)
        except Exception:
            d = None
        if d and d.get("src") in ("result", "solved") and self._lock_trusted(d, path):
            return tuple(d["state"]), 1.0, d.get("src")
        if d and d.get("src") == "aligned":
            st, sc = check_ref_camera(parts, path, d["state"], folder, self.unlit, prog, 0.2)
            if st is not None and tuple(round(float(v), 4) for v in st) == tuple(round(float(v), 4) for v in d["state"]):
                return tuple(d["state"]), sc, "aligned"
        prog("Looking for the camera of the photo %s among your earlier shots..." % os.path.basename(path)[:28])
        st, sc = check_ref_camera(parts, path, None, folder, self.unlit, prog, 0.3)
        if st is not None:
            try:
                with open(self._lock_file(path), "w") as jf:
                    json.dump({"state": list(st), "src": "solved", "score": sc}, jf)
            except Exception:
                pass
            return tuple(st), sc, "solved"
        starts = [tuple(cam_now)]
        try:
            for f in sorted([f for f in os.listdir(folder) if f.startswith("room_shot_") and f.endswith(".cam.json")], reverse=True)[:30]:
                with open(os.path.join(folder, f)) as jf:
                    st = tuple(float(v) for v in json.load(jf)["state"])
                if st not in starts:
                    starts.append(st)
                if len(starts) >= 6:
                    break
        except Exception:
            pass
        prog("Finding where the photo %s was taken (about a minute the first time)..." % os.path.basename(path)[:28])
        st, sc = solve_camera(parts, path, starts, self.unlit, prog, 75.0)
        if st is None or sc < 0.5:
            return None, sc, ""
        try:
            with open(self._lock_file(path), "w") as jf:
                json.dump({"state": list(st), "src": "solved", "score": sc}, jf)
        except Exception:
            pass
        return st, sc, "solved"

    def _lock_trusted(self, d, path):
        """Is the camera written for this picture really where it was taken? Yes for a picture the program made itself, and for one the user lined up under the overlay. A photo from outside that was only 'locked' at whatever camera was current is NOT trusted: moving it to a new camera would then change nothing."""
        try:
            if d.get("src") in ("result", "aligned", "solved"):
                return True
            if "src" not in d:
                return "mot studio render" in os.path.normpath(path).lower().replace("_", " ")      # older files: only the program's own pictures
        except Exception:
            pass
        return False

    def go_ref_camera(self, *_):
        p = self._ref_path()
        if not p:
            self.status.setText("No reference photo: set it on the Match Angle card (or in the Reference picture list).")
            return
        try:
            import json
            with open(self._lock_file(p)) as jf:
                d = json.load(jf)
            self.eye.put(tuple(d["state"]))
            self.changed()
            self.status.setText("The viewer is now where the reference photo was taken. Take a shot here, or walk a little at a time to your new angle.")
        except Exception:
            self.status.setText("The camera of this photo is not known yet: press New angle once and it is found.")

    def _lock_file(self, path):
        import node_angle as A
        return os.path.join(S.cache_dir("captures"), "refcam_%s.json" % A.memory_key([path]))

    def ov_toggled(self, on):
        if on:
            p = self._ref_path()
            if not p:
                self.status.setText("Pick the Reference picture first (the finished render), then tick this.")
                self.ov_cb.blockSignals(True)
                self.ov_cb.setChecked(False)
                self.ov_cb.blockSignals(False)
                return
            self.ov_img = QImage(p)
            want = self.ov_img.width() / float(max(1, self.ov_img.height()))
            best = min(SIZES, key=lambda k: abs(SIZES[k][0] / float(SIZES[k][1]) - want))
            self.size_box.setCurrentText(best)                                # the frame takes the photo's shape, so the two can line up
            try:
                import json
                with open(self._lock_file(p)) as f:
                    d = json.load(f)
                if not self._lock_trusted(d, p):
                    raise ValueError("untrusted")
                self.ref_lock = dict(state=tuple(d["state"]), path=p)
                self.eye.put(self.ref_lock["state"])
                self.changed()
            except Exception:
                pass
            self.status.setText("Line the 3D room up with the photo: walk and turn the camera, set the lens. Then press Lock camera to the photo.")
        self.ov_on = bool(on)
        self.view.update()
        self._lock_text()

    def lock_ref(self):
        p = self._ref_path()
        if not p:
            self.status.setText("Pick the Reference picture first.")
            return
        import json
        if not self.ov_on:
            self.status.setText("First tick the photo overlay and line the 3D room up with the photo (walk, turn, lens). Locking without that tells the program the photo was taken from here, and then the new angle comes out the same as the photo.")
            return
        self.ref_lock = dict(state=tuple(self.eye.state()), path=p)
        try:
            with open(self._lock_file(p), "w") as f:
                json.dump({"state": list(self.eye.state()), "src": "aligned"}, f)
        except Exception:
            pass
        self._lock_text()
        self.status.setText("Locked. Every shot now also carries the reference projected onto the room.")

    def unlock_ref(self):
        p = self._ref_path()
        self.ref_lock = None
        try:
            if p and os.path.exists(self._lock_file(p)):
                os.remove(self._lock_file(p))
        except Exception:
            pass
        self._lock_text()

    def _lock_text(self):
        self.lock_lbl.setText("Camera locked to the photo: shots include the projection" if self.ref_lock else "")

    def _lens_changed(self, t):
        try:
            self.eye.mm = max(8.0, min(200.0, float(t)))
        except Exception:
            return
        self._fov_label()
        self.changed()

    def _lens_ui(self, *_):
        """The camera row: film, shift, distortion, vignetting, straight verticals."""
        L = self.eye.lens
        L.film, L.shx, L.shy, L.k, L.vig, L.straight = self.film.value(), self.shx.value(), self.shy.value(), self.dist_sp.value(), self.vig.value(), self.straight_cb.isChecked()
        self._fov_label()
        self.changed()

    def _fov_label(self):
        try:
            W, H = self.shot_size()
            L = self.eye.lens_now()
            self.fov_lbl.setText("  Field of view %.0f\u00b0 x %.0f\u00b0" % (L.hfov(), L.vfov(W, H)))
        except Exception:
            pass

    def _cam_reset(self):
        for b in (self.film, self.shx, self.shy, self.dist_sp, self.vig, self.straight_cb):
            b.blockSignals(True)
        self.film.setValue(36.0)
        self.shx.setValue(0.0)
        self.shy.setValue(0.0)
        self.dist_sp.setValue(0.0)
        self.vig.setValue(0.0)
        self.straight_cb.setChecked(False)
        for b in (self.film, self.shx, self.shy, self.dist_sp, self.vig, self.straight_cb):
            b.blockSignals(False)
        self._lens_ui()

    def stand(self):
        if self.mesh is None:
            return
        e = self.eye
        fl = floor_under(self.mesh, e.x, e.y, e.z)
        if fl is None:
            fl = self.bbox[4]
        e.z = fl + self.eh.value()
        self.changed()

    def overview(self):
        if self.mesh is None:
            return
        b = self.bbox
        cx, cy = (b[0] + b[1]) / 2.0, (b[2] + b[3]) / 2.0
        span = max(b[1] - b[0], b[3] - b[2], 4.0)
        e = self.eye
        e.heading, e.pitch = 0.0, -55.0
        e.mm = 18.0
        self.lens.blockSignals(True)
        self.lens.setCurrentText("18")
        self.lens.blockSignals(False)
        d = span * 1.1
        e.x, e.y, e.z = cx, cy - d * math.cos(math.radians(55.0)), (b[4] + b[5]) / 2.0 + d * math.sin(math.radians(55.0))
        self.changed()

    # ---- saved views
    def save_mark(self):
        if self.mesh is None:
            return
        self.marks.append(self.eye.state())
        self.marks_box.addItem("View %d" % len(self.marks))
        self.marks_box.setCurrentIndex(len(self.marks) - 1)

    def go_mark(self, i):
        if 0 <= i < len(self.marks):
            self.eye.put(self.marks[i])
            self.lens.blockSignals(True)
            self.lens.setCurrentText(("%g" % self.eye.mm))
            self.lens.blockSignals(False)
            self.changed()

    # ---- drawing
    def _parts(self):
        """The mesh to draw: grey or in colour, with or without roof and ceilings."""
        clay_on, cut_on, cz = self.clay_cb.isChecked(), self.cut_cb.isChecked(), round(self.cut.value(), 1)
        box = self.box() if self.box_cb.isChecked() else None
        key = (clay_on, cut_on, cz if cut_on else None, box)
        if key != self._cut_key or self._parts_cache is None:
            m = self.mesh
            if box:
                m = box_cut(m, box)
            if cut_on:
                m = below(m, cz)
            if clay_on:
                m = clay(m)
            self._parts_cache = m
            self._cut_key = key
        return self._parts_cache

    def _make_view(self):
        """The graphics-card view when this computer can run it (switch off with settings gpu_room = false), else the processor view."""
        try:
            import mot_studio_render as M
            from PySide6.QtGui import QGuiApplication
            if M.SETTINGS.get("gpu_room", True) and QGuiApplication.platformName() not in ("offscreen", "minimal"):
                return GLRoomView(self)
        except Exception:
            pass
        return RoomView(self)

    def _set_gpu(self, on):
        try:
            import mot_studio_render as M
            M.SETTINGS["gpu_room"] = bool(on)
            M.save_settings()
        except Exception:
            pass
        if bool(on) == bool(getattr(self.view, "gl", False)):
            return
        old = self.view
        self.view = GLRoomView(self) if on else RoomView(self)
        self.layout().replaceWidget(old, self.view)
        old.hide()
        old.deleteLater()
        self.view.setFocus()
        self.changed()

    def gl_failed(self):
        """The card or driver would not draw: swap in the processor view and carry on."""
        if not getattr(self.view, "gl", False):
            return
        old = self.view
        new = RoomView(self)
        self.layout().replaceWidget(old, new)
        old.hide()
        old.deleteLater()
        self.view = new
        try:
            self.gpu_cb.blockSignals(True)
            self.gpu_cb.setChecked(False)
            self.gpu_cb.blockSignals(False)
            self.status.setText("Graphics card drawing was not available (%s), using the processor view instead." % str(getattr(old, "why", ""))[:160])
        except Exception:
            pass
        self.changed()

    def changed(self, *_):
        if self.mesh is None:
            return
        if getattr(self.view, "gl", False) and not self.view.failed:
            self.view.set_soup(self._parts())
            self.view.update()
            self.live_schedule()
            return
        self.live_schedule()
        self._dirty = True
        if not self._busy:
            self._draw()

    # ---- the live shot on the canvas: the Room shot card follows this camera
    def depth_rng(self):
        """(near, far) in metres when the Z-depth range is fixed, else None (automatic)."""
        if self.dz_fixed.isChecked():
            return (float(self.dz_near.value()), max(float(self.dz_near.value()) * 1.05, float(self.dz_far.value())))
        return None

    def _dz_changed(self, *_):
        try:
            self.dz_near.setEnabled(True)
            self.dz_far.setEnabled(True)
            self.live_schedule()
        except Exception:
            pass

    def _show_auto_range(self):
        """When the range is automatic, the boxes show what was chosen for the last depth map."""
        if not self.dz_fixed.isChecked() and Z.LAST_RANGE:
            for q_, v_ in ((self.dz_near, Z.LAST_RANGE[0]), (self.dz_far, Z.LAST_RANGE[1])):
                q_.blockSignals(True)
                q_.setValue(round(float(v_), 2))
                q_.blockSignals(False)

    def live_node(self, card=None):
        """The live Room shot card on the canvas for this viewer's target card (or the given card)."""
        import node_angle as A
        to = card if card is not None else self.to_box.currentData()
        cards = [to] if (to is not None and to in self.c.nodes) else [n for n in self.c.nodes if hasattr(n, "kind") and n.kind == "roomangle"]
        for g in cards:
            for n in self.c.inputs_of(g):
                if getattr(n, "room_live", False):
                    return n, g
        return None, None

    def live_schedule(self):
        if self.mesh is None or not getattr(self, "live_on", True):
            return
        n, g = self.live_node()
        if n is None:
            return
        n.live_dirty = True                                                # the card's picture is no longer the full size shot of this camera
        t = getattr(self, "_live_t", None)
        if t is None:
            t = self._live_t = QTimer(self)
            t.setSingleShot(True)
            t.timeout.connect(self._live_render)
        t.start(250)

    def _live_render(self):
        if getattr(self, "_live_busy", False) or getattr(self, "_shot_busy", False):
            self._live_t.start(150)
            return
        n, g = self.live_node()
        if n is None or self.mesh is None:
            return
        self._live_busy = True
        W, H = self.shot_size()
        pw = 480
        ph = int(round(pw * H / float(W)))
        cam = self.eye.camera()
        lens = self.eye.lens_now()
        parts = self._parts()
        state = list(self.eye.state())
        dnode = None
        try:                                                               # the depth map card of the same Match Angle card follows the camera too
            dn = [x.src for x in self.c.wires if x.dst is g and getattr(x.src, "depth", False)]
            dnode = dn[0] if dn else None
        except Exception:
            dnode = None
        want_d = dnode is not None and self.depth_cb.isChecked()
        rng_ = self.depth_rng()

        def work_live(prog):
            col = lrender(parts, cam, lens, pw, ph, lit=not self.unlit)
            dep = lrender(parts, cam, lens, pw, ph, mode="depth", rng=rng_) if want_d else None
            return col, dep
        th = _Work(work_live, self.c)

        def fin(res, err):
            self._live_busy = False
            self.c._threads = [t for t in self.c._threads if t.isRunning()]
            try:
                if res is not None and not err and n in self.c.nodes:
                    from PySide6.QtGui import QPixmap
                    n.pix = QPixmap.fromImage(res[0])
                    n.live_state = state
                    n.update()
                    if res[1] is not None and dnode is not None and dnode in self.c.nodes:
                        dnode.pix = QPixmap.fromImage(res[1])
                        dnode.update()
            except Exception:
                pass
            if getattr(self, "_live_again", False):
                self._live_again = False
                self.live_schedule()
        th.done.connect(fin)
        th.finished.connect(th.deleteLater)
        self.c._threads.append(th)
        th.start()

    def _draw(self):
        self._dirty = False
        self._busy = True
        W, H = self.shot_size()
        pw = 560
        ph = int(round(pw * H / float(W)))
        cam = self.eye.camera()
        lens = self.eye.lens_now()
        parts = self._parts()

        def work(prog):
            return lrender(parts, cam, lens, pw, ph, lit=not self.unlit)
        th = _Work(work, self.c)

        def fin(res, err):
            self.c._threads = [t for t in self.c._threads if t.isRunning()]
            self._busy = False
            if res is not None and not err:
                self.view.set_image(res)
            elif err:
                self.status.setText("Could not draw the view: %s" % str(err)[:300])
            if self._dirty:
                self._draw()
        th.done.connect(fin)
        th.finished.connect(th.deleteLater)
        self.c._threads.append(th)
        th.start()

    # ---- the shot
    def take_shot(self, sync_card=None, then=None):
        if not sync_card:                                          # the button's clicked(bool) signal passes False here: that is "no card", the normal Take shot
            sync_card = None
        self._card_now = sync_card
        if self.mesh is None:
            self.status.setText("Open a 3D model first.")
            return
        import node_angle as A
        c = self.c
        W, H = self.shot_size()
        cam = self.eye.camera()
        lens = self.eye.lens_now()
        parts = self._parts()
        want_depth = self.depth_cb.isChecked()
        import hashlib
        vertices = self.mesh[0]
        fingerprint = hashlib.sha256(vertices[::max(1,len(vertices)//512)].tobytes()).hexdigest()
        scene_id = "room:" + str(self.name) + ":" + fingerprint
        want_fuse = self.fuse_cb.isChecked()
        rng_shot = self.depth_rng()
        lock = dict(self.ref_lock) if (self.ref_lock and self.ref_lock.get("path") == self._ref_path()) else None
        if lock is None and self._ref_path():                     # a first frame made from an earlier shot: its camera is known, no need to line it up by hand
            try:
                import json
                with open(self._lock_file(self._ref_path())) as jf:
                    _d = json.load(jf)
                if self._lock_trusted(_d, self._ref_path()):
                    lock = dict(state=tuple(_d["state"]), path=self._ref_path(), src=_d.get("src"))
                else:
                    lock = None
            except Exception:
                lock = None
        cam_state = list(self.eye.state())
        extras = []                                                # more photos of the room connected to the card: each fills what the first one never saw
        if sync_card is not None:
            try:
                import node_roomangle as _RA
                _prim = os.path.abspath(self._ref_path() or "")
                extras = [r.path for r in _RA.room_roles(c, sync_card)[0] if getattr(r, "path", "") and os.path.abspath(r.path) != _prim][:3]
            except Exception:
                extras = []
        self._unknown_ref = bool(self._ref_path() and lock is None)       # a photo from outside whose camera is not known: it is used for the look only, not moved
        try:                                                      # is the camera exactly where the reference picture was taken? Then the "new" angle is the old one
            self._same_ref = bool(lock and len(lock["state"]) == len(cam_state) and all(abs(float(a) - float(b)) < 1e-3 for a, b in zip(lock["state"], cam_state)))
        except Exception:
            self._same_ref = False
        n = len([x for x in os.listdir(S.cache_dir("captures")) if x.startswith("room_shot_") and x.endswith(".png")]) + 1
        folder = S.cache_dir("captures")
        self._shot_busy = True
        if sync_card is None:
            self.shot_btn.setEnabled(False)
            self.status.setText("Drawing the shot at %d x %d (a big model takes a while)..." % (W, H))

        def work(prog):
            nonlocal lock
            img = lrender(parts, cam, lens, W, H, ss=2 if W <= 1600 else 1, lit=not self.unlit)
            fp = os.path.join(folder, "room_shot_%03d.png" % n)
            img.save(fp, "PNG")
            try:
                import json
                with open(fp[:-4] + ".cam.json", "w") as jf:             # where this shot was taken from: the picture made from it is then known to the next shot
                    json.dump({"state": cam_state, "lens": lens.to_dict()}, jf)
            except Exception:
                pass
            dp = None
            rng_used = rng_shot
            if want_depth:
                prog("Making the depth map...")
                dw = min(W, 1280)
                dh = int(round(dw * H / float(W)))
                depth_data = {}
                di = lrender(parts, cam, lens, dw, dh, mode="depth", rng=rng_shot, depth_out=depth_data)
                if lens.plain() and "z" in depth_data:
                    try:
                        import scene_lock
                        scene_lock.capture(fp,cam,depth_data["z"],scene_id)
                    except OSError:
                        prog("Could not save Scene Lock camera data.")
                rng_used = Z.LAST_RANGE
                if dw != W:
                    di = di.scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
                dp = os.path.join(folder, "room_depth_%03d.png" % n)
                di.save(dp, "PNG")
                try:                                              # the depth without the glass mixed in: the depth of field reads that one (and its own glass pass)
                    sp_ = dp[:-4] + "_solid.png"
                    if Z.LAST_SOLID is not None:
                        sd = Z.LAST_SOLID
                        si = QImage(np.ascontiguousarray(sd).data, sd.shape[1], sd.shape[0], 3 * sd.shape[1], QImage.Format.Format_RGB888).copy()
                        if dw != W:
                            si = si.scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
                        si.save(sp_, "PNG")
                    elif os.path.exists(sp_):
                        os.remove(sp_)
                except Exception:
                    pass
                if Z.LAST_RANGE:                                  # the glass pass: depth and presence of the see-through surfaces (windows, glass), so the depth of field can treat glass like V-Ray's refraction alpha
                    try:
                        gi = lrender(parts, cam, lens, dw, dh, mode="depth", glass=True)
                        gp = os.path.join(folder, "room_glass_%03d.png" % n)
                        if gi is not None:
                            if dw != W:
                                gi = gi.scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
                            gi.save(gp, "PNG")
                            import json as _j
                            with open(gp[:-4] + ".json", "w") as jf:
                                _j.dump({"near": float(Z.LAST_GLASS_RANGE[0]), "far": float(Z.LAST_GLASS_RANGE[1])}, jf)
                        elif os.path.exists(gp):
                            os.remove(gp)
                    except Exception:
                        pass
                if Z.LAST_RANGE:                                  # near and far distance of the grey scale, so a focus point can be turned into metres
                    try:
                        import json
                        with open(dp[:-4] + ".json", "w") as jf:
                            json.dump({"near": float(Z.LAST_RANGE[0]), "far": float(Z.LAST_RANGE[1])}, jf)
                    except Exception:
                        pass
            pp = None
            lock_ = lock
            _rp = self._ref_path()
            if _rp:                                                                    # where was the reference photo taken? found by itself (a wrong camera gives a "new" angle that is the photo itself)
                _st, _sc, _how = self._camera_for(parts, _rp, folder, prog, cam_state)
                if _st is None:
                    prog("The reference photo could not be placed in the room, so it is used for its look only.")
                    lock_ = None
                else:
                    if _how == "solved":
                        prog("Found where the reference photo was taken (match %d%%)." % round(100 * _sc))
                    lock_ = dict(state=tuple(_st), path=_rp, src=_how or "aligned")
            try:
                self._unknown_ref = bool(_rp and not lock_)
                self._same_ref = bool(lock_ and len(lock_["state"]) == len(cam_state) and all(abs(float(a) - float(b)) < 1e-3 for a, b in zip(lock_["state"], cam_state)))
            except Exception:
                pass
            if lock_:
                lock = lock_
                try:
                    prog("Projecting the reference onto the room...")
                    e2 = Eye()
                    e2.put(lock["state"])
                    pw = min(W, 1280)
                    ph = int(round(pw * H / float(W)))
                    _lp = lock["path"]
                    for _ in range(3):                            # the sharp picture, not the copy with depth of field / lens effects baked in
                        for suf in ("_fx.png", "_dof.png"):
                            if _lp.endswith(suf) and os.path.exists(_lp[:-len(suf)] + ".png"):
                                _lp = _lp[:-len(suf)] + ".png"
                    _pc, _pw, _ph = cam, pw, ph                    # with a shifted or bent lens the new view is drawn as the wider pinhole view, then remapped like the shot itself
                    if not lens.plain():
                        _hf, _pw, _ph, _tx, _ty = lens.source(pw, ph)
                        _pc = V.Camera(cam.target, cam.yaw, cam.pitch, cam.dist, _hf)
                        if want_fuse:
                            prog("The fused room is skipped while the lens is shifted or bent.")
                    try:                                          # first: the picture's own depth moves the finished picture to the new camera (furniture stays where it is)
                        _mo = {}
                        _fz = {"rng": rng_used} if (want_fuse and lens.plain() and not extras) else None
                        pi, share = Z.project_warp(parts, _pc, e2.camera(), _lp, _pw, _ph, map_out=_mo if lens.plain() else None, fuse=_fz)
                        for _xp in extras:                                        # the other photos: find each one's camera, move it to the new camera, put it in where the first left grey
                            try:
                                _xs, _xsc, _xh = self._camera_for(parts, _xp, folder, prog, cam_state)
                                if _xs is None:
                                    prog("The extra photo %s could not be placed in the room: used for its look only." % os.path.basename(_xp)[:30])
                                    continue
                                _e3 = Eye()
                                _e3.put(_xs)
                                _pxp = _xp
                                for _ in range(3):
                                    for suf in ("_fx.png", "_dof.png"):
                                        if _pxp.endswith(suf) and os.path.exists(_pxp[:-len(suf)] + ".png"):
                                            _pxp = _pxp[:-len(suf)] + ".png"
                                _p2, _sh2 = Z.project_warp(parts, _pc, _e3.camera(), _pxp, _pw, _ph)
                                pi, _add = fill_grey(pi, _p2)
                                share = min(1.0, share + _add)
                                prog("The extra photo filled %d%% more of the view." % round(100 * _add))
                            except Exception as _ex:
                                prog("The extra photo could not be used (%s)." % str(_ex)[:60])
                        if _fz is not None:
                            if _fz.get("error"):
                                prog("Fused room could not be made (%s). The normal projection is used." % _fz["error"])
                            elif _fz.get("depth") is not None:
                                prog("Fused room: %d%% of the view filled from the model's walls and floor." % round(100 * _fz.get("filled", 0)))
                                if want_depth and dp:
                                    _dm = _fz["depth"]
                                    _di = QImage(np.ascontiguousarray(np.repeat(_dm[:, :, None], 3, axis=2)).data, _dm.shape[1], _dm.shape[0], 3 * _dm.shape[1], QImage.Format.Format_RGB888).copy()
                                    if _di.width() != W:
                                        _di = _di.scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
                                    _di.save(dp, "PNG")
                                    if os.path.exists(dp[:-4] + "_solid.png"):
                                        _di.save(dp[:-4] + "_solid.png", "PNG")
                        pi = close_small_holes(pi)
                        try:
                            import numpy as _np
                            _np.savez_compressed(os.path.join(folder, "room_map_%03d.npz" % n), ref=_lp, **_mo)
                        except Exception:
                            pass
                        prog("Moved the reference to the new camera (%d%% of the view comes straight from it)..." % round(100 * share))
                    except Exception:
                        pi = Z.project(parts, _pc, e2.camera(), QImage(_lp), _pw, _ph)   # fallback: through the model's own depth
                    if not lens.plain():
                        pi = LN.warp_qimage(lens, pi, pw, ph, nearest=False, vignette=False)
                    if pw != W:
                        pi = pi.scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
                    pp = os.path.join(folder, "room_proj_%03d.png" % n)
                    pi.save(pp, "PNG")
                except Exception as ex:
                    prog("Projection failed (%s). Going on without it." % str(ex)[:80])
            return fp, dp, pp
        if sync_card is not None:                                          # Run was pressed on the card: draw the full size shot from the live camera and put it in the live card (in the background, so the program stays alive)
            th = _Work(work, c)
            th.progress.connect(lambda t: sync_card.status.setText(t))

            def fin_live(res, err):
                self._shot_busy = False
                c._threads = [t for t in c._threads if t.isRunning()]
                ok = bool(res) and not err and bool(self._update_live(res, n, sync_card))
                if then is not None:
                    then(ok, str(err or ""))
            th.done.connect(fin_live)
            th.finished.connect(th.deleteLater)
            c._threads.append(th)
            th.start()
            return True
        th = _Work(work, c)
        th.progress.connect(self.status.setText)

        def fin(res, err):
            self._shot_busy = False
            self._show_auto_range()
            c._threads = [t for t in c._threads if t.isRunning()]
            self.shot_btn.setEnabled(True)
            if err or not res:
                self.status.setText("The shot failed: %s" % str(err or "no result")[:300])
                return
            try:
                self._place(res[0], res[1], n, res[2] if len(res) > 2 else None)
            except Exception as ex:                                        # an error in a slot is otherwise invisible: say it, and keep the traceback
                import traceback
                tb = traceback.format_exc()
                try:
                    with open(os.path.join(S.cache_dir("captures"), "place_error.log"), "a") as ef:
                        ef.write(time.strftime("%H:%M:%S ") + tb + "\n")
                except Exception:
                    pass
                self.status.setText("The shot was made but could not be put on the canvas: %s: %s" % (type(ex).__name__, str(ex)[:200]))
        th.done.connect(fin)
        th.finished.connect(th.deleteLater)
        c._threads.append(th)
        th.start()

    def _update_live(self, res, n, card):
        """The live card (and its depth map) take the new full size shot: nothing new is added to the canvas."""
        import node_angle as A
        fp, dp = res[0], res[1]
        node, _g = self.live_node(card)
        if node is None:
            return False
        node.set_picture(fp)
        node.title = "Room shot %d" % n
        node.live_dirty = False
        if dp:
            old = [x.src for x in self.c.wires if x.dst is card and getattr(x.src, "depth", False)]
            if old:
                old[0].set_picture(dp)
                old[0].title = "Room depth %d" % n
            else:
                A.add_site_depth(self.c, card, dp, "Room depth %d" % n)
        pp = res[2] if len(res) > 2 else None
        old_p = [x for x in self.c.wires if x.dst is card and getattr(x.src, "room_proj", False)]
        if pp:                                                    # the reference projected onto THIS shot: the old projection (an earlier shot) must never stay connected
            if old_p:
                old_p[0].src.set_picture(pp)
                old_p[0].src.title = "Room projection %d" % n
            else:
                base = card.pos()
                pn = self.c.add_image(pp, QPointF(base.x() - 380, base.y() + 560), None, "Room projection %d" % n)
                if pn is not None:
                    pn.room_proj = True
                    self.c.connect_nodes(pn, card)
        else:
            for x in old_p:
                self.c.wires.remove(x)
                self.c.scene().removeItem(x)
        self.c.touch()
        return True

    def _place(self, fp, dp, n, pp=None):
        """Puts the shot (and depth map) on the canvas and wires: reference + shot (+ depth) into the Match Angle (Room) card."""
        import node_angle as A
        c = self.c
        to = self.to_box.currentData()
        ref = self.ref_box.currentData()
        if to == "new" or to is None or to not in c.nodes:
            to = c.add_tool("roomangle", c._view_center() + QPointF(520, 0), None, "Match Angle (Room)")
        if to is None:
            self.status.setText("The canvas could not make the Match Angle card.")
            return
        base = to.pos()
        node = c.add_image(fp, QPointF(base.x() - 380, base.y()), None, "Room shot %d" % n)
        if node is None:
            self.status.setText("The canvas could not take the picture.")
            return
        if getattr(to,"kind","")=="roomangle":
            import scene_lock_ui
            scene_lock_ui.clear_camera(c,to)
        if ref is not None and ref in c.nodes:
            c.connect_nodes(ref, to)                          # the reference first: the card reads the first picture as the finished one, the last as the new angle
        node.room_shot = True
        node.room_live = True                                  # this card follows the viewer's camera live; Run takes a fresh full size shot from it
        c.connect_nodes(node, to)
        if dp:
            A.add_site_depth(c, to, dp, "Room depth %d" % n)
        if pp:
            for x in list(c.wires):                                 # an older projection on this card is replaced
                if x.dst is to and getattr(x.src, "room_proj", False):
                    c.wires.remove(x)
                    c.scene().removeItem(x)
            pn = c.add_image(pp, QPointF(base.x() - 380, base.y() + 560), None, "Room projection %d" % n)
            if pn is not None:
                pn.room_proj = True
                c.connect_nodes(pn, to)
        c.touch()
        c.refresh_costs()
        self.refresh_targets()
        tail = "" if ref is not None else " Connect your finished picture to the card as the reference."
        self.status.setText("Shot %d is on the canvas and connected to %s%s.%s Press Run on the card." % (n, to.title, " with its depth map" if dp else "", tail))


def open_viewer(c):
    d = getattr(c, "_room_viewer", None)
    if d is None or not d.isVisible():
        d = RoomViewer(c)
        c._room_viewer = d
    d.show()
    d.raise_()
    return d
