"""A small z-buffer renderer in numpy for the Room viewer: every pixel shows the surface that is really nearest, so walls, ceilings and furniture in a room are always in the right order
(the Site viewer's far-to-near painter is fine outdoors but tears at the corners of thick walls indoors).
A soup is (V, F, C): vertices (n,3) float, triangles (m,3) int, one colour (m,3) uint8 per triangle. x = east, y = north, z = up, metres.
"""
import math

import numpy as np
from PySide6.QtGui import QImage

SUN = np.array([0.45, -0.35, 0.82])
SUN = SUN / np.linalg.norm(SUN)
NEAR = 0.05
SKY = (232, 234, 238)


def soup_from_mesh(mesh):
    """(V, F, C) from a viewer3d Mesh (python lists)."""
    return (np.asarray(mesh.v, dtype=np.float32).reshape(-1, 3), np.asarray(mesh.f, dtype=np.int32).reshape(-1, 3), np.asarray(mesh.c, dtype=np.uint8).reshape(-1, 3)[:, :3])


def basis(cam):
    """eye, right, up, forward of a viewer3d.Camera as numpy vectors."""
    e, r, u, f = cam.basis()
    return np.array(e, dtype=np.float64), np.array(r, dtype=np.float64), np.array(u, dtype=np.float64), np.array(f, dtype=np.float64)


def _clip_near(tri):
    """A triangle (3 camera-space points) cut at the near plane: 0, 3 or 4 points, as a list of triangles."""
    out = []
    for i in range(3):
        a, b = tri[i], tri[(i + 1) % 3]
        if a[2] >= NEAR:
            out.append(a)
        if (a[2] >= NEAR) != (b[2] >= NEAR):
            t = (NEAR - a[2]) / (b[2] - a[2])
            out.append(a + (b - a) * t)
    if len(out) < 3:
        return []
    return [np.array([out[0], out[i], out[i + 1]]) for i in range(1, len(out) - 1)]


LAST_RANGE = None
LAST_GLASS_RANGE = None
LAST_Z = None
LAST_SOLID = None


def render(soup, cam, W, H, mode="color", ss=1, chunk=3000000, lit=True, glass=False, rng=None, depth_out=None):
    """The picture as a QImage. mode "color": flat-shaded surfaces in their colours on a pale sky, with glass laid over what is behind it. mode "depth": near is white, far is black, sky black;
    glass shows as its own grey value, mixed in by how see-through it is (like V-Ray's refraction/opacity in the Z-depth). ss = supersampling (2 = smoother edges, 4x the work)."""
    global LAST_SOLID
    Vt, F, C = soup
    GF = GC = None
    if C.ndim == 2 and C.shape[1] == 4:                                   # see-through triangles (alpha < 128) are kept apart: drawn as glass over the solid picture
        solid = C[:, 3] >= 128
        gl = ~solid & (C[:, 3] > 0)
        if gl.any():
            GF, GC = F[gl], C[gl]
        if glass:
            if GF is None:
                return None
        F, C = F[solid], C[solid][:, :3]
    elif glass:
        return None
    w, h = int(W * ss), int(H * ss)
    eye, r, u, fw = basis(cam)
    f = (w / 2.0) / math.tan(math.radians(cam.fov / 2.0))
    d = Vt.astype(np.float64) - eye
    cv = np.stack([d @ r, d @ u, d @ fw], axis=1)                       # camera space: x right, y up, z forward

    def draw(F, C, zbuf, tid, zlo=None):
        """Draws the triangles F (colours C, 3 or 4 columns) into zbuf/tid, nearest wins; returns the per-piece colours."""
        P = cv[F]                                                           # (m,3,3)
        # flat shading from the face normal (both sides lit the same: a wall seen from either side)
        wp = Vt[F].astype(np.float64)
        nrm = np.cross(wp[:, 1] - wp[:, 0], wp[:, 2] - wp[:, 0])
        nl = np.linalg.norm(nrm, axis=1)
        ok = nl > 1e-12
        lam = np.zeros(len(F))
        lam[ok] = np.abs(nrm[ok] @ SUN) / nl[ok]
        shade = (0.45 + 0.55 * lam) if lit else np.ones(len(F))                 # lit=False: the colours as they are (a picture turned into 3D)
        col = np.clip(C[:, :3].astype(np.float64) * shade[:, None], 0, 255)
        if C.shape[1] == 4:
            col = np.concatenate([col, C[:, 3:4].astype(np.float64)], axis=1)
        # triangles that cross the near plane are cut; those behind it are dropped
        zmin = P[:, :, 2].min(axis=1)
        keep = ok & (P[:, :, 2].max(axis=1) >= NEAR)
        straddle = keep & (zmin < NEAR)
        tris, cols = [P[keep & ~straddle]], [col[keep & ~straddle]]
        ids = np.nonzero(straddle)[0]
        if len(ids):
            extra, ecol = [], []
            for i in ids:
                for t in _clip_near(P[i]):
                    extra.append(t)
                    ecol.append(col[i])
            if extra:
                tris.append(np.array(extra))
                cols.append(np.array(ecol))
        T = np.concatenate(tris) if len(tris) > 1 else tris[0]
        TC = np.concatenate(cols) if len(cols) > 1 else cols[0]
        if len(T):
            zz = T[:, :, 2]
            sx = w / 2.0 + f * T[:, :, 0] / zz
            sy = h / 2.0 - f * T[:, :, 1] / zz
            x0 = np.floor(sx.min(axis=1)).astype(np.int64)
            x1 = np.ceil(sx.max(axis=1)).astype(np.int64)
            y0 = np.floor(sy.min(axis=1)).astype(np.int64)
            y1 = np.ceil(sy.max(axis=1)).astype(np.int64)
            vis = (x1 >= 0) & (x0 < w) & (y1 >= 0) & (y0 < h)
            area = (sx[:, 1] - sx[:, 0]) * (sy[:, 2] - sy[:, 0]) - (sx[:, 2] - sx[:, 0]) * (sy[:, 1] - sy[:, 0])
            vis &= np.abs(area) > 1e-9
            idx = np.nonzero(vis)[0]
            x0c, y0c = np.clip(x0, 0, w - 1), np.clip(y0, 0, h - 1)
            x1c, y1c = np.clip(x1, 0, w - 1), np.clip(y1, 0, h - 1)
            STRIP = 64                                                      # a big triangle is drawn in strips of 64 rows, so one step never needs much memory
            ns = np.maximum(1, np.ceil((y1c[idx] - y0c[idx] + 1) / float(STRIP)).astype(np.int64))
            starts = np.cumsum(ns) - ns
            wt = np.repeat(idx, ns)
            sn = np.arange(len(wt)) - np.repeat(starts, ns)
            wy0 = y0c[wt] + sn * STRIP
            wy1 = np.minimum(y1c[wt], wy0 + STRIP - 1)
            wx0, wx1 = x0c[wt], x1c[wt]
            bw, bh = wx1 - wx0 + 1, wy1 - wy0 + 1
            cls_w = 2 ** np.ceil(np.log2(np.maximum(bw, 1))).astype(np.int64)
            cls_h = 2 ** np.ceil(np.log2(np.maximum(bh, 1))).astype(np.int64)
            key = cls_w * 100000 + cls_h
            for k in np.unique(key):
                sel = np.nonzero(key == k)[0]
                cw, ch = int(k // 100000), int(k % 100000)
                per = max(1, chunk // (cw * ch))
                for a in range(0, len(sel), per):
                    q = sel[a:a + per]
                    _raster(wt[q], wx0[q], wy0[q], wx1[q], wy1[q], sx, sy, zz, cw, ch, w, h, zbuf, tid, zlo)
        return TC

    zbuf = np.full(w * h, np.inf, dtype=np.float32)
    tid = np.full(w * h, -1, dtype=np.int64)
    TC = draw(F, C, zbuf, tid)
    if depth_out is not None and depth_out.get("private"):
        depth_out["z"] = zbuf.reshape(h,w).copy()
    zg = tg = TCg = None
    if GF is not None and (mode == "depth" or glass or True):
        zg = zbuf.copy()                                                 # glass only counts where it is nearer than the solid surface in that pixel
        tg = np.full(w * h, -1, dtype=np.int64)
        TCg = draw(GF, GC, zg, tg)
        layers = [(zg, tg, TCg)]                                         # nearest glass first; behind it more panes (a balustrade seen through a window): up to 4 layers
        if not glass:
            for _k in range(3):
                zp, tp, _t = layers[-1]
                zlo = np.where(tp >= 0, zp, np.inf).astype(np.float32)
                z2_ = zbuf.copy()
                t2_ = np.full(w * h, -1, dtype=np.int64)
                TC2 = draw(GF, GC, z2_, t2_, zlo)
                if not (t2_ >= 0).any():
                    break
                layers.append((z2_, t2_, TC2))
    if mode == "depth" and glass:
        z2 = zg.reshape(h, w)
        pres = (tg >= 0).reshape(h, w)
        if not pres.any():
            return None
        zn = float(z2[pres].min()) * 0.95                                 # the glass has its own near and far (it can be nearer than anything solid)
        zf = max(zn * 1.3, float(z2[pres].max()) * 1.05)
        global LAST_GLASS_RANGE
        LAST_GLASS_RANGE = (zn, zf)
        g = 255.0 * np.clip(1.0 - np.log(np.maximum(z2, zn) / zn) / math.log(zf / zn), 0.0, 1.0)
        gr = np.where(pres, g, 0.0).astype(np.uint8)
        al = np.where(pres, 255, 0).astype(np.uint8)
        rgba = np.stack([gr, gr, gr, al], axis=2)
        img = QImage(np.ascontiguousarray(rgba).data, w, h, 4 * w, QImage.Format.Format_RGBA8888).copy()
        if ss != 1:
            from PySide6.QtCore import Qt
            img = img.scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
        return img
    if mode == "depth":
        global LAST_Z
        local_z = zbuf.reshape(h, w).copy()
        LAST_Z = (local_z, w, h)
        if depth_out is not None:
            depth_out["z"] = local_z
        vis_z = zbuf[np.isfinite(zbuf)]
        out = np.zeros((h, w), dtype=np.uint8)
        if len(vis_z):
            zn = max(0.3, float(vis_z.min()))
            if zg is not None and (tg >= 0).any():
                zn = max(0.3, min(zn, min(float(zl[tl >= 0].min()) for zl, tl, _c in layers if (tl >= 0).any())))               # glass nearer than every solid surface still gets a grey of its own
            zf = max(zn * 3.0, float(np.percentile(vis_z, 93)))
            if rng:                                                       # a fixed Z-depth range: white = near distance, black = far distance (in metres)
                zn = max(0.05, float(rng[0]))
                zf = max(zn * 1.05, float(rng[1]))
            lg = math.log(zf / zn)
            global LAST_RANGE
            LAST_RANGE = (zn, zf)
            z2 = zbuf.reshape(h, w)
            g = 255.0 * np.clip(1.0 - np.log(np.maximum(z2, zn) / zn) / lg, 0.0, 1.0)
            out = np.where(np.isfinite(z2), g, 0.0).astype(np.uint8)
        rgb = np.repeat(out[:, :, None], 3, axis=2)
        LAST_SOLID = rgb.copy() if zg is not None else None               # the depth without the glass, for the depth of field (which has its own glass pass)
        if zg is not None and len(vis_z):
            flat = rgb.reshape(-1, 3).astype(np.float32)
            for zl, tl, TCl in reversed(layers):                          # far glass first, the nearest last
                pres = (tl >= 0)
                if not pres.any():
                    continue
                al = np.clip(TCl[tl[pres], 3] / 255.0, 0.3, 0.9)
                gg = 255.0 * np.clip(1.0 - np.log(np.maximum(zl[pres], zn) / zn) / lg, 0.0, 1.0)
                flat[pres] = flat[pres] * (1 - al[:, None]) + gg[:, None] * al[:, None]    # glass = its own grey, mixed in by its opacity; what is behind it still shows through
            rgb = flat.reshape(h, w, 3).astype(np.uint8)
    else:
        rgb = np.empty((h * w, 3), dtype=np.uint8)
        rgb[:] = SKY
        hit = tid >= 0
        rgb[hit] = TC[tid[hit]].astype(np.uint8)
        if zg is not None:                                                # glass laid over whatever is behind it, tinted by its colour and opacity (far panes first)
            for zl, tl, TCl in reversed(layers):
                pres = tl >= 0
                if not pres.any():
                    continue
                al = np.clip(TCl[tl[pres], 3] / 255.0, 0.25, 0.85)[:, None]
                rgb[pres] = (rgb[pres].astype(np.float32) * (1 - al) + TCl[tl[pres], :3] * al).astype(np.uint8)
        rgb = rgb.reshape(h, w, 3)
    img = QImage(np.ascontiguousarray(rgb).data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
    if ss != 1:
        from PySide6.QtCore import Qt
        img = img.scaled(W, H, Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    return img


def _raster(s, bx0, by0, bx1, by1, sx, sy, zz, cw, ch, w, h, zbuf, tid, zlo=None):
    """Draws the pieces (triangle s[i] inside the pixel box bx0..bx1 x by0..by1, which fits cw x ch) into the buffers; the nearest surface wins."""
    gx = bx0[:, None, None] + np.arange(cw)[None, None, :]
    gy = by0[:, None, None] + np.arange(ch)[None, :, None]
    inside_box = (gx <= bx1[:, None, None]) & (gy <= by1[:, None, None])
    px, py = gx + 0.5, gy + 0.5
    ax, ay, bx, by, cx, cy = (sx[s, 0][:, None, None], sy[s, 0][:, None, None], sx[s, 1][:, None, None], sy[s, 1][:, None, None], sx[s, 2][:, None, None], sy[s, 2][:, None, None])
    den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
    den = np.where(np.abs(den) < 1e-12, 1e-12, den)
    l0 = ((by - cy) * (px - cx) + (cx - bx) * (py - cy)) / den
    l1 = ((cy - ay) * (px - cx) + (ax - cx) * (py - cy)) / den
    l2 = 1.0 - l0 - l1
    eps = -1e-6
    inside = inside_box & (l0 >= eps) & (l1 >= eps) & (l2 >= eps)
    iz0, iz1, iz2 = 1.0 / zz[s, 0][:, None, None], 1.0 / zz[s, 1][:, None, None], 1.0 / zz[s, 2][:, None, None]
    z = 1.0 / np.maximum(l0 * iz0 + l1 * iz1 + l2 * iz2, 1e-9)
    ti = np.broadcast_to(s[:, None, None], inside.shape)
    flat = (gy * w + gx)
    m = inside & (gx >= 0) & (gx < w) & (gy >= 0) & (gy < h)
    fi, fz, ft = flat[m], z[m].astype(np.float32), ti[m]
    if not len(fi):
        return
    near = fz < zbuf[fi]
    if zlo is not None:                                    # glass layers: only what lies behind the layer already drawn
        near &= fz > zlo[fi] * 1.0008 + 0.003
    fi, fz, ft = fi[near], fz[near], ft[near]
    if not len(fi):
        return
    order = np.argsort(-fz, kind="stable")                 # farthest first, so the last write to a pixel is the nearest
    fi, fz, ft = fi[order], fz[order], ft[order]
    zbuf[fi] = fz
    tid[fi] = ft


def _rgb(img):
    im = img.convertToFormat(QImage.Format.Format_RGB888)
    w, h = im.width(), im.height()
    a = np.frombuffer(im.constBits(), dtype=np.uint8).reshape(h, im.bytesPerLine())[:, :w * 3]
    return a.reshape(h, w, 3).copy()                                       # a copy: the QImage that owns these bytes is freed when this function returns (reading them afterwards crashed the program)


def project(soup, cam_new, cam_ref, ref_img, W, H, edge=1400):
    """The finished reference picture projected onto the 3D model: for every pixel of the NEW view, the colour the reference photo has at that spot of the room.
    cam_ref is the camera that matches the reference photo. Where the reference could not see (behind something, outside its frame) the pixel stays flat grey.
    Furniture that the model only has as rough boxes is stretched a little, but it lands where it really stands. Returns a QImage of W x H."""
    from PySide6.QtCore import Qt
    render(soup, cam_new, W, H, mode="depth")
    zn, w, h = LAST_Z
    ref = ref_img
    if max(ref.width(), ref.height()) > edge:
        ref = ref.scaled(edge, edge, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    RW, RH = ref.width(), ref.height()
    render(soup, cam_ref, RW, RH, mode="depth")
    zr = LAST_Z[0]
    rgb = _rgb(ref)
    eye, r, u, fw = basis(cam_new)
    f = (w / 2.0) / math.tan(math.radians(cam_new.fov / 2.0))
    ys, xs = np.nonzero(np.isfinite(zn))
    zz = zn[ys, xs].astype(np.float64)
    xc = (xs + 0.5 - w / 2.0) / f * zz
    yc = -(ys + 0.5 - h / 2.0) / f * zz
    Pw = eye + xc[:, None] * r + yc[:, None] * u + zz[:, None] * fw
    e2, r2, u2, f2v = basis(cam_ref)
    f2 = (RW / 2.0) / math.tan(math.radians(cam_ref.fov / 2.0))
    d = Pw - e2
    cx, cy, cz = d @ r2, d @ u2, d @ f2v
    good = cz > 0.05
    cz_s = np.where(good, cz, 1.0)
    px = RW / 2.0 + f2 * cx / cz_s
    py = RH / 2.0 - f2 * cy / cz_s
    ix, iy = np.floor(px).astype(np.int64), np.floor(py).astype(np.int64)
    good &= (ix >= 0) & (ix < RW) & (iy >= 0) & (iy < RH)
    ixc, iyc = np.clip(ix, 0, RW - 1), np.clip(iy, 0, RH - 1)
    seen = zr[iyc, ixc]
    good &= np.isfinite(seen) & (np.abs(seen - cz) < (0.06 + 0.025 * cz))        # the reference camera really saw this spot (nothing nearer in the way)
    out = np.full((h, w, 3), 128, dtype=np.uint8)
    out[ys[good], xs[good]] = rgb[iyc[good], ixc[good]]
    img = QImage(np.ascontiguousarray(out).data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()
    return img


def project_warp(soup, cam_new, cam_ref, ref_path, W, H, edge=1280, map_out=None, fuse=None):
    """First frame -> last frame: the finished reference picture moved to the NEW camera using the depth of the picture itself (real chairs, plants and sofas, not the CAD boxes).
    The picture's depth is the local depth model's, fitted to the Room model's depth where both see the same surface (so metres are right). Every pixel is lifted into the room, seen from the new
    camera and drawn with the nearest one winning. What the first frame could not see stays flat grey (the model fills it in). Returns (QImage W x H, share of pixels that came from the picture)."""
    from PySide6.QtCore import Qt
    import cv2
    import img3d
    ref = QImage(ref_path)
    if max(ref.width(), ref.height()) > edge:
        ref = ref.scaled(edge, edge, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
    RW, RH = ref.width(), ref.height()
    tmp = ref_path
    disp, _ = img3d.disparity(tmp)
    disp = cv2.resize(disp, (RW, RH), interpolation=cv2.INTER_AREA)
    render(soup, cam_ref, RW, RH, mode="depth")
    zr = LAST_Z[0]
    fin = np.isfinite(zr)
    if fin.sum() < 500:
        raise RuntimeError("the model does not show in the reference view")
    # fit 1/z = a * disparity + b on the surfaces the model and the picture both show (robust: two passes, outliers such as furniture the model lacks are thrown out)
    yy, xx = np.nonzero(fin)
    sel = np.random.RandomState(1).choice(len(yy), min(40000, len(yy)), replace=False)
    yy, xx = yy[sel], xx[sel]
    dd, iz = disp[yy, xx].astype(np.float64), 1.0 / zr[yy, xx].astype(np.float64)
    ok = np.ones(len(dd), bool)
    for _ in range(3):
        A = np.stack([dd[ok], np.ones(ok.sum())], axis=1)
        a, b = np.linalg.lstsq(A, iz[ok], rcond=None)[0]
        res = np.abs(a * dd + b - iz)
        ok = res < max(1e-3, np.percentile(res[ok], 70) * 2.0)
    corr = float(np.corrcoef(dd[ok], iz[ok])[0, 1]) if ok.sum() > 50 else 0.0
    if corr < 0.5 or a <= 0:
        raise RuntimeError("the picture's depth does not agree with the model")
    inv = np.maximum(a * disp.astype(np.float64) + b, 1.0 / 400.0)
    z = (1.0 / inv).astype(np.float32)
    z = np.where(fin & (np.abs(z - zr) < 0.12 * zr), z, z)                      # (the picture's own depth is kept: it is the one that knows the real furniture)
    rgb = _rgb(ref)
    # rays of the reference camera
    e1, r1, u1, f1v = basis(cam_ref)
    f1 = (RW / 2.0) / math.tan(math.radians(cam_ref.fov / 2.0))
    gy, gx = np.mgrid[0:RH, 0:RW].astype(np.float64)
    xc = (gx + 0.5 - RW / 2.0) / f1 * z
    yc = -(gy + 0.5 - RH / 2.0) / f1 * z
    Pw = e1 + xc[..., None] * r1 + yc[..., None] * u1 + z[..., None].astype(np.float64) * f1v
    # pixels on a steep depth edge are smeared by the depth model: they would fly across the new view as streaks, so they are not moved
    lg = np.log(z)
    ed = np.maximum(np.abs(cv2.Sobel(lg, cv2.CV_32F, 1, 0, ksize=3)), np.abs(cv2.Sobel(lg, cv2.CV_32F, 0, 1, ksize=3)))
    keep = (ed < 0.35).ravel()
    e2, r2, u2, f2v = basis(cam_new)
    f2 = (W / 2.0) / math.tan(math.radians(cam_new.fov / 2.0))
    d = Pw.reshape(-1, 3) - e2
    cx, cy, cz = d @ r2, d @ u2, d @ f2v
    keep &= cz > 0.05
    cz_s = np.where(keep, cz, 1.0)
    px = W / 2.0 + f2 * cx / cz_s
    py = H / 2.0 - f2 * cy / cz_s
    if map_out is not None:                                                  # where every reference pixel lands (Auto-mark carries the objects of the reference through it)
        map_out.update(px=px.astype(np.float32), py=py.astype(np.float32), cz=cz.astype(np.float32), keep=keep.copy(), RW=RW, RH=RH, W=W, H=H)
    cols = rgb.reshape(-1, 3)
    out = np.full((H * W, 3), 128, np.uint8)
    zb = np.full(H * W, np.inf, np.float32)
    foot = int(max(1, math.ceil(W / float(RW) * 1.3)))                      # a reference pixel covers several pixels when the new picture is bigger
    order = np.argsort(-cz)                                                  # far first: the nearest is written last
    order = order[keep[order]]
    got = np.zeros(H * W, bool)
    for oy in range(foot):
        for ox in range(foot):
            ix = np.floor(px[order] - (foot - 1) / 2.0 + ox).astype(np.int64)
            iy = np.floor(py[order] - (foot - 1) / 2.0 + oy).astype(np.int64)
            m = (ix >= 0) & (ix < W) & (iy >= 0) & (iy < H)
            idx = (iy * W + ix)[m]
            src = order[m]
            zc = cz[src].astype(np.float32)
            nearer = zc < zb[idx] + 1e-4
            # the order is far->near, so a plain write keeps the nearest of this batch; across batches compare depths
            idx, src, zc = idx[nearer], src[nearer], zc[nearer]
            o2 = np.argsort(-zc, kind="stable")
            idx, src, zc = idx[o2], src[o2], zc[o2]
            zb[idx] = zc
            out[idx] = cols[src]
            got[idx] = True
    # tiny gaps inside the picture (a pixel too far apart to touch its neighbour) are closed from the pixels round them
    gm = (~got).reshape(H, W).astype(np.uint8)
    img = out.reshape(H, W, 3)
    if gm.any():
        k = cv2.morphologyEx(gm, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))          # gaps larger than a speck stay (they are real unseen areas)
        speck = (gm > 0) & (k == 0)
        if speck.any():
            fixed = cv2.inpaint(np.ascontiguousarray(img), speck.astype(np.uint8) * 255, 2, cv2.INPAINT_TELEA)
            img = np.where(speck[:, :, None], fixed, img)
            got = got.reshape(H, W) | speck
    share = float(np.mean(got))
    if fuse is not None:                                                     # FUSED ROOM mode: the IFC shell fills what the photo never saw, and gives the depth of the architecture
        try:
            render(soup, cam_new, W, H, mode="depth")
            zi = LAST_Z[0].astype(np.float32)
            img, dmap, filled = fuse_room(np.ascontiguousarray(img), got.reshape(H, W), zb.reshape(H, W), zi, fuse.get("rng"))
            fuse["depth"] = dmap
            fuse["filled"] = filled
        except Exception as ex:
            fuse["error"] = str(ex)[:120]
    return QImage(np.ascontiguousarray(img).data, W, H, 3 * W, QImage.Format.Format_RGB888).copy(), share


def fuse_room(img, got, zb, zi, rng=None, tol=(0.06, 0.04)):
    """FUSED ROOM. img: the moved reference (H, W, 3 uint8), got: where it has pixels, zb: its depth in the new camera (metres, inf where none), zi: the IFC model's depth in the same camera (inf where the model shows nothing).
    1. the places the photo never saw (holes) that the IFC model has a surface for (floor, wall, ceiling behind furniture) are filled by carrying the colour of the nearest photo pixel across, softened, so the wall and floor simply continue;
       what the model has nothing for (sky, outside) stays grey.
    2. the depth map: the model's exact depth where it agrees with the photo's own depth (walls, floor, ceiling: straight edges, no stretching) and where the photo has nothing; the photo's depth where they disagree (furniture the model lacks).
    Returns (picture, depth as uint8 grey in the same scale as the Room depth map (near white, far black; rng = (near, far) metres or None = chosen from the picture), share of the picture that was filled)."""
    import cv2
    H, W = got.shape
    fin_i = np.isfinite(zi)
    fin_b = got & np.isfinite(zb)
    agree = fin_b & fin_i & (np.abs(zb - zi) < tol[0] + tol[1] * np.where(fin_i, zi, 0))
    holes = (~got) & fin_i
    out = img.copy()
    filled = 0.0
    if holes.any() and got.any():
        src = (~got).astype(np.uint8)                                        # zeros = pixels with colour
        _d, lab = cv2.distanceTransformWithLabels(src, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL)
        ys, xs = np.nonzero(got)
        near_idx = np.clip(lab - 1, 0, len(ys) - 1)
        carried = img[ys[near_idx], xs[near_idx]]                            # (H, W, 3): the nearest photo colour everywhere
        soft = cv2.GaussianBlur(carried, (0, 0), max(6.0, W / 70.0))
        out[holes] = soft[holes]
        filled = float(holes.mean())
    # the depth map
    z = np.where(fin_i, zi, np.inf)
    use_b = fin_b & ~agree
    z = np.where(use_b, zb, z)
    z = np.where(~fin_i & fin_b, zb, z)                                      # the photo sees something the model does not have at all
    fin = np.isfinite(z)
    dmap = np.zeros((H, W), np.uint8)
    if fin.any():
        vz = z[fin]
        if rng:
            zn, zf = max(0.05, float(rng[0])), max(float(rng[0]) * 1.05, float(rng[1]))
        else:
            zn = max(0.3, float(vz.min()))
            zf = max(zn * 3.0, float(np.percentile(vz, 93)))
        g = 255.0 * np.clip(1.0 - np.log(np.maximum(np.where(fin, z, zn), zn) / zn) / math.log(zf / zn), 0.0, 1.0)
        dmap = np.where(fin, g, 0.0).astype(np.uint8)
    return out, dmap, filled
