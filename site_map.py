"""Site map: a top-down plan of a place (ground shading, contour lines, roads, buildings, water) where you mark the exact spot and draw the stand's boundary.

The stand (erf) boundary is not in open map data, so you draw it here, from the title deed or survey dimensions: the lengths of its sides and its area are shown while you draw.
Pure Python + Qt (no numpy). Positions are metres east / north of the map's centre.
"""
import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

import site_guide as S

NICE = (0.25, 0.5, 1, 2, 5, 10, 20, 50)


def build_map(lat, lon, half=350.0, step=7.0, progress=None):
    """Terrain heights on a grid around (lat, lon) plus the roads, buildings and water there."""
    say = progress or (lambda s: None)
    say("Reading the ground...")
    terr = S.Terrain()
    n = int(2 * half / step) + 1
    es = [-half + i * (2 * half / (n - 1)) for i in range(n)]
    pts, keys = {}, set()
    for j, nn in enumerate(es):
        for i, ee in enumerate(es):
            b, d = S.bearing_dist(ee, nn)
            la, lo = S.dest(lat, lon, b, d) if d > 0 else (lat, lon)
            pts[(i, j)] = (la, lo)
            x, y = S.tile_of(la, lo, 14)
            keys.add((14, int(x) % 16384, int(y)))
    terr.prefetch(keys)
    z0 = terr.elev(lat, lon, 14)
    if z0 is None:
        raise RuntimeError("Could not read terrain data for this place. Check the coordinates and your internet connection.")
    zs = [[z0] * n for _ in range(n)]
    for (i, j), (la, lo) in pts.items():
        e = terr.elev(la, lo, 14)
        if e is not None:
            zs[j][i] = e
    vec, warn = {"roads": [], "buildings": [], "water": []}, ""
    try:
        say("Reading roads and buildings from OpenStreetMap...")
        vec = S.fetch_map_vectors(lat, lon, int(half * 1.45))
    except Exception as ex:
        warn = str(ex)
    erven = []
    try:
        say("Reading the official stand boundaries (Surveyor General)...")
        for e in S.fetch_erven(lat, lon, int(half * 1.3)):
            erven.append({"pts": [S.to_local(lat, lon, la, lo) for la, lo in e["ring"]], "erf": e.get("erf"), "portion": e.get("portion"), "area": e.get("area"), "key": e.get("key")})
    except Exception as ex:
        warn = (warn + " " if warn else "") + "Official stand boundaries could not be read here (%s)." % str(ex)[:80]
    return dict(lat=lat, lon=lon, half=half, es=es, zs=zs, z0=z0, vec=vec, erven=erven, warn=warn)


def point_in(poly, x, y):
    c = False
    j = len(poly) - 1
    for i in range(len(poly)):
        (xi, yi), (xj, yj) = poly[i], poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi:
            c = not c
        j = i
    return c


def poly_area(pts):
    a = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        a += x0 * y1 - x1 * y0
    return abs(a) / 2.0


def centroid(pts):
    a = cx = cy = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        w = x0 * y1 - x1 * y0
        a += w
        cx += (x0 + x1) * w
        cy += (y0 + y1) * w
    if abs(a) < 1e-9:
        return (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))
    return cx / (3 * a), cy / (3 * a)


def seg_dist(p, a, b):
    ax, ay, bx, by = a[0], a[1], b[0], b[1]
    dx, dy = bx - ax, by - ay
    ln = dx * dx + dy * dy
    t = 0.0 if ln == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / ln))
    return math.hypot(p[0] - (ax + t * dx), p[1] - (ay + t * dy))


def nearest_road_edge(stand, roads):
    """Index of the stand edge closest to a road (a good guess for the street side), or None."""
    best, bi = 1e9, None
    for i in range(len(stand)):
        a, b = stand[i], stand[(i + 1) % len(stand)]
        mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
        for r in roads:
            pts = r["pts"]
            for k in range(len(pts) - 1):
                d = seg_dist(mid, pts[k], pts[k + 1])
                if d < best:
                    best, bi = d, i
    return bi


def contours(es, zs, level):
    """Line segments of one contour height from the height grid (marching squares): [((e0, n0), (e1, n1))]."""
    n = len(es)
    segs = []

    def cut(p, q, zp, zq):
        t = (level - zp) / (zq - zp)
        return (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
    for j in range(n - 1):
        for i in range(n - 1):
            p = ((es[i], es[j]), (es[i + 1], es[j]), (es[i + 1], es[j + 1]), (es[i], es[j + 1]))
            z = (zs[j][i], zs[j][i + 1], zs[j + 1][i + 1], zs[j + 1][i])
            hits = []
            for k in range(4):
                a, b = k, (k + 1) % 4
                if (z[a] < level) != (z[b] < level):
                    hits.append(cut(p[a], p[b], z[a], z[b]))
            if len(hits) == 2:
                segs.append((hits[0], hits[1]))
            elif len(hits) == 4:
                segs.append((hits[0], hits[1]))
                segs.append((hits[2], hits[3]))
    return segs


class MapView(QWidget):
    """Pan with the mouse (or the Move tool), wheel to zoom. Tools: spot (click to mark where the building stands), stand (click the corners, double-click to finish), front (click a side)."""

    def __init__(self, on_change=None):
        super().__init__()
        self.setMinimumSize(560, 360)
        self.setMouseTracking(True)
        self.data = None
        self.on_change = on_change or (lambda: None)
        self.mode = "move"
        self.center = (0.0, 0.0)
        self.scale = 1.0
        self.stand = []                         # [(e, n)] corners, in metres from the map centre
        self.closed = False
        self.spot = None
        self.front = None                       # index of the side that faces the street
        self.drag = None
        self.vdrag = None
        self.cursor_m = None
        self.official = None
        self._base = None
        self._key = None
        self._contours = None

    # ---- data and view
    def set_data(self, data):
        self.data = data
        self.center = (0.0, 0.0)
        self._contours = None
        self._base = None
        self.fit()
        self.update()

    def fit(self):
        if self.data:
            self.scale = min(self.width(), self.height()) / min(2 * self.data["half"] * 0.8, 320.0)
        self.update()

    def to_screen(self, p):
        return QPointF(self.width() / 2.0 + (p[0] - self.center[0]) * self.scale, self.height() / 2.0 - (p[1] - self.center[1]) * self.scale)

    def to_world(self, sp):
        return ((sp.x() - self.width() / 2.0) / self.scale + self.center[0], -(sp.y() - self.height() / 2.0) / self.scale + self.center[1])

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.data and self._base is None:
            self.fit()

    # ---- base picture: ground shading
    def _shade_image(self):
        d = self.data
        es, zs = d["es"], d["zs"]
        n = len(es)
        step = es[1] - es[0]
        zmin = min(min(r) for r in zs)
        zmax = max(max(r) for r in zs)
        span = max(1.0, zmax - zmin)
        img = QImage(n, n, QImage.Format.Format_RGB32)
        for j in range(n):
            for i in range(n):
                zw, ze = zs[j][max(0, i - 1)], zs[j][min(n - 1, i + 1)]
                zs_, zn = zs[max(0, j - 1)][i], zs[min(n - 1, j + 1)][i]
                dzdx, dzdy = (ze - zw) / (2 * step), (zn - zs_) / (2 * step)
                shade = max(0.45, min(1.25, 0.9 + 2.2 * (-dzdx * 0.6 + dzdy * 0.8)))                     # light from the north-west
                t = (zs[j][i] - zmin) / span
                r, g, b = 168 + 36 * t, 190 - 6 * t, 150 - 8 * t
                img.setPixel(i, n - 1 - j, QColor(int(min(255, r * shade)), int(min(255, g * shade)), int(min(255, b * shade))).rgb())
        return img, zmin, zmax

    def paintEvent(self, ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.fillRect(self.rect(), QColor(30, 30, 30))
        d = self.data
        if not d:
            p.setPen(QColor(200, 200, 200))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Type where the stand is (coordinates, a Google Maps link or a place name)\nand press \"Show the map\".")
            return
        if self._base is None:
            self._base = self._shade_image()
        img, zmin, zmax = self._base
        h = d["half"]
        a, b = self.to_screen((-h - (d["es"][1] - d["es"][0]) / 2, h + (d["es"][1] - d["es"][0]) / 2)), self.to_screen((h + (d["es"][1] - d["es"][0]) / 2, -h - (d["es"][1] - d["es"][0]) / 2))
        p.drawImage(QRectF(a, b), img)
        # contour lines
        if self._contours is None:
            span = max(0.5, zmax - zmin)
            iv = next((x for x in NICE if span / x <= 18), NICE[-1])
            lv = math.floor(zmin / iv) * iv + iv
            cs = []
            while lv < zmax:
                cs.append((lv, contours(d["es"], d["zs"], lv)))
                lv += iv
            self._contours = (iv, cs)
        iv, cs = self._contours
        for lv, segs in cs:
            major = abs((lv / iv) % 5) < 1e-6 or abs((lv / iv) % 5 - 5) < 1e-6
            p.setPen(QPen(QColor(120, 85, 50, 200 if major else 120), 1.3 if major else 0.7))
            for s0, s1 in segs:
                p.drawLine(self.to_screen(s0), self.to_screen(s1))
        vec = d["vec"]
        for w in vec["water"]:
            p.setPen(QPen(QColor(70, 130, 200), 2))
            p.setBrush(QColor(150, 190, 235, 150) if w["closed"] else Qt.BrushStyle.NoBrush)
            if w["closed"]:
                p.drawPolygon(QPolygonF([self.to_screen(q) for q in w["pts"]]))
            else:
                p.drawPolyline(QPolygonF([self.to_screen(q) for q in w["pts"]]))
        for r in vec["roads"]:
            wide = r["cls"] in ("primary", "secondary", "tertiary", "trunk", "residential", "unclassified")
            pen = QPen(QColor(245, 245, 240), max(2.0, (7 if wide else 3.5) * self.scale), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            edge = QPen(QColor(120, 120, 110), max(3.0, (7 if wide else 3.5) * self.scale + 2.0), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            poly = QPolygonF([self.to_screen(q) for q in r["pts"]])
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(edge)
            p.drawPolyline(poly)
            p.setPen(pen)
            p.drawPolyline(poly)
        for bd in vec["buildings"]:
            p.setPen(QPen(QColor(90, 90, 90), 1))
            p.setBrush(QColor(205, 195, 185))
            p.drawPolygon(QPolygonF([self.to_screen(q) for q in bd["pts"]]))
        ef = QFont()
        ef.setPixelSize(11)
        ef.setBold(True)
        for ev_ in d.get("erven") or []:
            poly = QPolygonF([self.to_screen(q) for q in ev_["pts"]])
            hot = self.mode == "erf" and self.cursor_m is not None and point_in(ev_["pts"], self.cursor_m[0], self.cursor_m[1])
            pen = QPen(QColor(150, 60, 200, 230 if hot else 190), 2.4 if hot else 1.3, Qt.PenStyle.SolidLine if hot else Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.setBrush(QColor(170, 90, 220, 55) if hot else Qt.BrushStyle.NoBrush)
            p.drawPolygon(poly)
            if self.scale > 1.6 and ev_.get("erf") and not (self.closed and self.official is ev_):
                p.setFont(ef)
                c = self.to_screen(centroid(ev_["pts"]))
                p.setPen(QColor(110, 30, 160))
                p.drawText(QPointF(c.x() - 14, c.y() + 4), "Erf %s" % ev_["erf"])
        small = QFont()
        small.setPixelSize(11)
        p.setFont(small)
        shown = set()
        for r in vec["roads"]:
            nm = r["name"]
            if nm and nm not in shown and len(r["pts"]) >= 2:
                shown.add(nm)
                mid = r["pts"][len(r["pts"]) // 2]
                sp = self.to_screen(mid)
                if 0 <= sp.x() <= self.width() and 0 <= sp.y() <= self.height():
                    p.setPen(QColor(40, 40, 40))
                    p.drawText(QPointF(sp.x() + 6, sp.y() - 6), nm)
        self._paint_stand(p)
        # scale bar and north
        p.setPen(QColor(20, 20, 20))
        m = next((x for x in (5, 10, 20, 50, 100, 200) if x * self.scale >= 60), 200)
        x0, y0 = 16, self.height() - 22
        p.setPen(QPen(QColor(20, 20, 20), 3))
        p.drawLine(x0, y0, x0 + m * self.scale, y0)
        p.setPen(QColor(20, 20, 20))
        p.drawText(QPointF(x0, y0 - 6), "%d m   (contours every %s m)" % (m, ("%g" % iv)))
        p.drawText(QPointF(self.width() - 26, 22), "N ↑")
        p.drawText(QPointF(self.width() - 420, self.height() - 8), "Ground: Mapzen / AWS Terrain Tiles.  Roads and buildings: © OpenStreetMap contributors (ODbL)")
        p.end()

    def _paint_stand(self, p):
        st = self.stand
        font = QFont()
        font.setPixelSize(12)
        font.setBold(True)
        p.setFont(font)
        if st:
            pts = [self.to_screen(q) for q in st]
            if self.closed and len(st) >= 3:
                p.setPen(QPen(QColor(220, 60, 40), 2.5))
                p.setBrush(QColor(255, 120, 80, 60))
                p.drawPolygon(QPolygonF(pts))
                if self.front is not None and self.front < len(st):
                    a, b = pts[self.front], pts[(self.front + 1) % len(pts)]
                    p.setPen(QPen(QColor(30, 120, 220), 5))
                    p.drawLine(a, b)
            else:
                p.setPen(QPen(QColor(220, 60, 40), 2.5))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawPolyline(QPolygonF(pts + ([self.to_screen(self.cursor_m)] if self.cursor_m and self.mode == "stand" else [])))
            for i, q in enumerate(pts):
                p.setPen(QPen(QColor(255, 255, 255), 2))
                p.setBrush(QColor(220, 60, 40))
                p.drawEllipse(q, 5, 5)
            n = len(st)
            for i in range(n if self.closed else n - 1):
                a, b = st[i], st[(i + 1) % n]
                ln = math.hypot(b[0] - a[0], b[1] - a[1])
                mid = self.to_screen(((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0))
                p.setPen(QColor(150, 20, 10))
                p.drawText(QPointF(mid.x() + 5, mid.y() - 5), "%.2f m" % ln)
            if self.closed and n >= 3:
                c = self.to_screen(centroid(st))
                p.setPen(QColor(150, 20, 10))
                p.drawText(QPointF(c.x() - 40, c.y()), "%s m²" % format(round(poly_area(st)), ","))
        if self.spot is not None:
            sp = self.to_screen(self.spot)
            p.setPen(QPen(QColor(30, 100, 220), 2.5))
            p.drawLine(QPointF(sp.x() - 12, sp.y()), QPointF(sp.x() + 12, sp.y()))
            p.drawLine(QPointF(sp.x(), sp.y() - 12), QPointF(sp.x(), sp.y() + 12))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(sp, 8, 8)

    # ---- mouse
    def mousePressEvent(self, e):
        if not self.data:
            return
        w = self.to_world(e.position())
        right = e.button() in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton)
        if self.mode == "stand" and e.button() == Qt.MouseButton.RightButton and not self.closed:
            if self.stand:
                self.stand.pop()
                self._changed()
            return
        if self.closed:                                                      # grab a corner to adjust it
            for i, q in enumerate(self.stand):
                s = self.to_screen(q)
                if math.hypot(s.x() - e.position().x(), s.y() - e.position().y()) < 9 and not right:
                    self.vdrag = i
                    return
        if not right and self.mode == "stand" and not self.closed:
            if len(self.stand) >= 3:
                s0 = self.to_screen(self.stand[0])
                if math.hypot(s0.x() - e.position().x(), s0.y() - e.position().y()) < 10:        # clicking the first corner again closes the shape
                    self.closed = True
                    self._after_close()
                    return
            self.stand.append(w)
            self._changed()
            return
        if not right and self.mode == "erf":
            hit = self.erf_at(w)
            if hit is not None:
                self.use_erf(hit)
            return
        if not right and self.mode == "spot":
            self.spot = w
            self._changed()
            return
        if not right and self.mode == "front" and self.closed:
            n = len(self.stand)
            best = min(range(n), key=lambda i: seg_dist(w, self.stand[i], self.stand[(i + 1) % n]))
            self.front = best
            self._changed()
            return
        self.drag = (e.position(), self.center)

    def mouseDoubleClickEvent(self, e):
        if self.mode == "stand" and not self.closed and len(self.stand) >= 3:
            if self.stand and len(self.stand) >= 2 and self.stand[-1] == self.stand[-2]:
                self.stand.pop()
            self.closed = True
            self._after_close()

    def _after_close(self):
        if self.data and self.front is None:
            self.front = nearest_road_edge(self.stand, self.data["vec"]["roads"])
        self.mode = "move"
        self._changed()

    def mouseMoveEvent(self, e):
        w = self.to_world(e.position())
        self.cursor_m = w
        if self.vdrag is not None:
            self.stand[self.vdrag] = w
            self._changed()
            return
        if self.drag:
            p0, c0 = self.drag
            self.center = (c0[0] - (e.position().x() - p0.x()) / self.scale, c0[1] + (e.position().y() - p0.y()) / self.scale)
        self.update()

    def mouseReleaseEvent(self, e):
        self.drag = None
        self.vdrag = None

    def wheelEvent(self, e):
        dy = e.angleDelta().y() or e.pixelDelta().y()
        if not dy:
            return
        before = self.to_world(e.position())
        self.scale = max(0.2, min(40.0, self.scale * (1.15 if dy > 0 else 1 / 1.15)))
        after = self.to_world(e.position())
        self.center = (self.center[0] + before[0] - after[0], self.center[1] + before[1] - after[1])
        self.update()

    def erf_at(self, w):
        for ev_ in (self.data or {}).get("erven") or []:
            if point_in(ev_["pts"], w[0], w[1]):
                return ev_
        return None

    def use_erf(self, ev_):
        """Take an official erf as the stand: its exact surveyed corners."""
        self.stand = [tuple(q) for q in ev_["pts"]]
        self.closed = True
        self.front = nearest_road_edge(self.stand, self.data["vec"]["roads"])
        self.official = ev_
        self._changed()

    def _changed(self):
        self.update()
        self.on_change()

    def clear_stand(self):
        self.stand, self.closed, self.front, self.spot, self.official = [], False, None, None, None
        self._changed()

    def target(self):
        """The spot the building goes on: the middle of the stand, or the marked spot."""
        if self.closed and len(self.stand) >= 3:
            return centroid(self.stand)
        return self.spot

    def front_rotation(self):
        """Turn (degrees, as the viewer's 'Turn' field) that lines the model's sides up with the stand and its street side toward the front edge; None without a front edge."""
        if not (self.closed and self.front is not None and len(self.stand) >= 3):
            return None
        n = len(self.stand)
        a, b = self.stand[self.front], self.stand[(self.front + 1) % n]
        ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))                    # direction of the front edge, counter-clockwise from east
        c = centroid(self.stand)
        mid = ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
        toward = (mid[0] - c[0], mid[1] - c[1])
        yaw = ang                                                                     # the model's +X runs along the edge
        fx, fy = math.sin(math.radians(yaw)), -math.cos(math.radians(yaw))            # the model's -Y side (its front) after turning
        if fx * toward[0] + fy * toward[1] < 0:
            yaw += 180.0
        rot = -yaw
        return (rot + 180.0) % 360.0 - 180.0
