"""A V-Ray style physical camera for the viewers: film gate, focal length, lens shift, lens distortion and vignetting.

V-Ray's Physical Camera works like a real camera: the field of view comes from the focal length and the film width (36 mm), a wide lens such as 12 mm stretches
everything near the edges (that is perspective, not a flaw), the film can be shifted against the lens (vertical / horizontal shift: keep the verticals parallel
without tilting the camera), a lens can add barrel or pincushion distortion, and the corners can fall off in light (vignetting, cos^4 law).

The viewers render a plain pinhole picture. This module turns the lens into two things:
  source(W, H)  the pinhole view to render (a little wider when the lens bends or shifts the picture, so the corners are filled), and
  warp(...)     the remap from that view into the finished picture (distortion, shift, vignetting).
With no shift, no distortion and no vignetting nothing changes: the source is exactly the old picture and the warp is skipped."""
import math

import numpy as np

CAP_W = 2.5                  # the source is never more than this many times wider than the picture
MAX_HFOV = 150.0             # a pinhole view cannot go much wider than this


class Lens:
    def __init__(self, mm=24.0, film=36.0, shx=0.0, shy=0.0, k=0.0, vig=0.0, straight=False):
        self.mm, self.film, self.shx, self.shy, self.k, self.vig, self.straight = float(mm), float(film), float(shx), float(shy), float(k), float(vig), bool(straight)
        self._cache = {}

    # ---- plumbing
    def copy(self):
        return Lens(self.mm, self.film, self.shx, self.shy, self.k, self.vig, self.straight)

    def to_dict(self):
        return dict(mm=self.mm, film=self.film, shx=self.shx, shy=self.shy, k=self.k, vig=self.vig, straight=self.straight)

    @staticmethod
    def from_dict(d):
        d = d or {}
        return Lens(d.get("mm", 24.0), d.get("film", 36.0), d.get("shx", 0.0), d.get("shy", 0.0), d.get("k", 0.0), d.get("vig", 0.0), d.get("straight", False))

    def key(self):
        return (round(self.mm, 4), round(self.film, 4), round(self.shx, 5), round(self.shy, 5), round(self.k, 5), round(self.vig, 4))

    def with_pitch(self, pitch_deg):
        """The lens as it is used with 'straight verticals': the camera stays level and the film shifts up or down instead of tilting."""
        if not self.straight:
            return self
        c = self.copy()
        c.straight = False
        c.shy = self.shy + math.tan(math.radians(max(-80.0, min(80.0, pitch_deg)))) / (2.0 * self.tx0())
        return c

    # ---- geometry
    def tx0(self):
        """Half width of the picture on the plane one unit in front of the lens (tangent of half the horizontal field of view)."""
        return (self.film / 2.0) / max(4.0, self.mm)

    def hfov(self):
        return math.degrees(2.0 * math.atan(self.tx0()))

    def vfov(self, W, H):
        return math.degrees(2.0 * math.atan(self.tx0() * H / float(W)))

    def geom_plain(self):
        return abs(self.shx) < 1e-6 and abs(self.shy) < 1e-6 and abs(self.k) < 1e-6

    def plain(self):
        return self.geom_plain() and self.vig < 1e-6

    def _kk(self, H_W):
        """The distortion strength that is safe for this picture shape (the division model must not reach its pole inside the frame)."""
        rmax2 = (1.0 + 2.0 * abs(self.shx)) ** 2 + (H_W + 2.0 * abs(self.shy)) ** 2
        return min(self.k, 0.85 / rmax2) if self.k > 0 else self.k

    def tangents(self, u, v, H_W):
        """From picture coordinates (u across -1..1, v up -H/W..H/W) to the ray's tangents (x right, y up) of the pinhole view that holds it."""
        a, b = u + 2.0 * self.shx, v + 2.0 * self.shy
        kk = self._kk(H_W)
        s = 1.0 / (1.0 - kk * (a * a + b * b))
        t = self.tx0()
        return t * a * s, t * b * s

    def project(self, tx, ty, H_W):
        """The other way: a ray's tangents (x/z, y/z) to picture coordinates (u, v); (u across -1..1, v up -H/W..H/W)."""
        t = self.tx0()
        au, bu = tx / t, ty / t
        kk = self._kk(H_W)
        ru = math.hypot(au, bu)
        if abs(kk) < 1e-9 or ru < 1e-9:
            sc = 1.0
        else:
            disc = 1.0 + 4.0 * kk * ru * ru
            sc = ((-1.0 + math.sqrt(disc)) / (2.0 * kk * ru) / ru) if disc > 0 else 1.0
        return au * sc - 2.0 * self.shx, bu * sc - 2.0 * self.shy

    def source(self, W, H):
        """What to render: (hfov degrees, source width, source height, TX, TY) - TX, TY the half width and height of the source view as tangents."""
        H_W = H / float(W)
        t = self.tx0()
        if self.geom_plain():
            TX, TY = t, t * H_W
        else:
            g = np.linspace(-1.0, 1.0, 41)
            uu, vv = np.meshgrid(g, g * H_W)
            tx, ty = self.tangents(uu, vv, H_W)
            TX, TY = float(np.abs(tx).max()), float(np.abs(ty).max())
        TX = min(TX, math.tan(math.radians(MAX_HFOV / 2.0)))
        Ws, Hs = W * TX / t, W * TY / t
        if Ws > CAP_W * W:
            f = CAP_W * W / Ws
            Ws, Hs = Ws * f, Hs * f
        return math.degrees(2.0 * math.atan(TX)), max(2, int(round(Ws))), max(2, int(round(Hs))), TX, TY

    # ---- the remap
    def _maps(self, W, H):
        key = (W, H) + self.key()
        m = self._cache.get(key)
        if m is not None:
            return m
        H_W = H / float(W)
        _hf, Ws, Hs, TX, TY = self.source(W, H)
        u = ((np.arange(W, dtype=np.float32) + 0.5) - W / 2.0) / (W / 2.0)
        v = (H / 2.0 - (np.arange(H, dtype=np.float32) + 0.5)) / (W / 2.0)
        uu, vv = np.meshgrid(u, v)
        tx, ty = self.tangents(uu, vv, H_W)
        mx = ((tx / TX + 1.0) * 0.5 * Ws - 0.5).astype(np.float32)
        my = ((1.0 - ty / TY) * 0.5 * Hs - 0.5).astype(np.float32)
        t2 = (tx * tx + ty * ty).astype(np.float32)
        cos4 = 1.0 / ((1.0 + t2) ** 2)
        vg = ((1.0 - self.vig) + self.vig * cos4).astype(np.float32)
        if len(self._cache) > 6:
            self._cache.clear()
        m = self._cache[key] = (mx, my, vg, Ws, Hs)
        return m

    def warp(self, arr, W, H, nearest=False, vignette=True):
        """arr: the rendered source view (any size from source()); returns the picture (H, W) with shift, distortion and vignetting. A plain lens only vignettes (or returns arr)."""
        import cv2
        if self.geom_plain():
            out = arr
            if arr.shape[1] != W or arr.shape[0] != H:
                out = cv2.resize(arr, (W, H), interpolation=cv2.INTER_LINEAR)
            vg = self._maps(W, H)[2] if (vignette and self.vig > 1e-6) else None
        else:
            mx, my, vg, _Ws, _Hs = self._maps(W, H)
            if not (vignette and self.vig > 1e-6):
                vg = None
            if arr.shape[1] != _Ws or arr.shape[0] != _Hs:               # the source came out another size: the maps are stretched to it
                mx = mx * (arr.shape[1] / float(_Ws))
                my = my * (arr.shape[0] / float(_Hs))
            out = cv2.remap(arr, mx, my, cv2.INTER_NEAREST if nearest else cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        if vg is not None:
            o = out.astype(np.float32) * (vg[:, :, None] if out.ndim == 3 else vg)
            out = np.clip(o, 0, 255).astype(np.uint8) if out.dtype == np.uint8 else o.astype(out.dtype)
        return out


# ---- QImage <-> numpy
def q2np(img):
    from PySide6.QtGui import QImage
    im = img.convertToFormat(QImage.Format.Format_RGB888)
    w, h, bpl = im.width(), im.height(), im.bytesPerLine()
    a = np.frombuffer(im.constBits(), dtype=np.uint8, count=bpl * h).reshape(h, bpl)[:, :w * 3].reshape(h, w, 3)
    return np.ascontiguousarray(a)


def np2q(a):
    from PySide6.QtGui import QImage
    a = np.ascontiguousarray(a)
    return QImage(a.data, a.shape[1], a.shape[0], 3 * a.shape[1], QImage.Format.Format_RGB888).copy()


def warp_qimage(lens, img, W, H, nearest=False, vignette=True):
    return np2q(lens.warp(q2np(img), W, H, nearest=nearest, vignette=vignette))
