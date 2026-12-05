"""Site guide: the real terrain skyline and the neighbouring buildings of a location, worked out for one camera angle.

Give it a location (coordinates, a map link or a place name), the compass direction the camera faces and a field of view, and it
  - reads open terrain tiles (AWS Terrain Tiles, Terrarium PNG) and works out the skyline: every hill and mountain, its bearing, distance, height and
    where it falls across the picture;
  - reads the neighbouring buildings from OpenStreetMap (Overpass) with their footprints and heights (estimated where the map has none);
  - draws a plain guide picture from the camera (sky, mountains, neighbours as grey blocks) and writes the same facts as exact text.
The facts are percentages across the frame, so a render of the new angle can put every mountain and neighbour where it really is.

Data: terrain from Mapzen / AWS Terrain Tiles (SRTM, USGS, Copernicus and other open sources); buildings (c) OpenStreetMap contributors (ODbL);
place names from Nominatim (one request per search, identified by a User-Agent, results cached).
"""
import bisect
import hashlib
import json
import math
import os
import re
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPolygonF

UA = "MOTStudioRender/1.0 (archviz tool; github.com/MoutonBU/mcp-render-studio)"
R_EARTH = 6371008.8
TERRAIN_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png"
OVERPASS = ("https://overpass-api.de/api/interpreter", "https://overpass.kumi.systems/api/interpreter", "https://overpass.private.coffee/api/interpreter")
NOMINATIM = "https://nominatim.openstreetmap.org/search"
ATTRIBUTION = "Terrain: Mapzen / AWS Terrain Tiles (SRTM, USGS, Copernicus and others). Buildings: (c) OpenStreetMap contributors (ODbL)."
FETCH = None                       # tests replace this: function(url, data=None) -> bytes


def http_get(url, data=None, timeout=30):
    if FETCH is not None:
        return FETCH(url, data)
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def cache_dir(*parts):
    try:
        import mot_studio_render as M
        base = os.path.join(M.DATA_DIR, "site_cache")
    except Exception:
        base = os.path.join(os.path.expanduser("~"), ".mot_site_cache")
    p = os.path.join(base, *parts)
    os.makedirs(p, exist_ok=True)
    return p


# ---------------------------------------------------------------- geography

def dest(lat, lon, bearing_deg, d):
    """The point d metres from (lat, lon) along a compass bearing."""
    br = math.radians(bearing_deg)
    p1, l1 = math.radians(lat), math.radians(lon)
    dr = d / R_EARTH
    p2 = math.asin(math.sin(p1) * math.cos(dr) + math.cos(p1) * math.sin(dr) * math.cos(br))
    l2 = l1 + math.atan2(math.sin(br) * math.sin(dr) * math.cos(p1), math.cos(dr) - math.sin(p1) * math.sin(p2))
    return math.degrees(p2), (math.degrees(l2) + 540.0) % 360.0 - 180.0


def to_local(lat0, lon0, lat, lon):
    """(east, north) metres of a point relative to (lat0, lon0)."""
    return (math.radians(lon - lon0) * R_EARTH * math.cos(math.radians(lat0)), math.radians(lat - lat0) * R_EARTH)


def bearing_dist(e, n):
    return (math.degrees(math.atan2(e, n)) + 360.0) % 360.0, math.hypot(e, n)


def compass(b):
    names = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
    return names[int(((b % 360) + 22.5) // 45) % 8]


def parse_location(text):
    """(lat, lon) from coordinates, a map link or degrees with N/S/E/W; None when the text is a place name."""
    t = (text or "").strip()
    if not t:
        return None
    m = re.search(r"@(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)", t) or re.search(r"!3d(-?\d+(?:\.\d+)?)!4d(-?\d+(?:\.\d+)?)", t) or re.search(r"[?&](?:q|ll)=(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)", t)
    if m:
        lat, lon = float(m.group(1)), float(m.group(2))
    else:
        m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*°?\s*([NSns])[\s,;]+(\d+(?:\.\d+)?)\s*°?\s*([EWew])\s*", t)
        if m:
            lat = float(m.group(1)) * (-1 if m.group(2).upper() == "S" else 1)
            lon = float(m.group(3)) * (-1 if m.group(4).upper() == "W" else 1)
        else:
            m = re.fullmatch(r"\s*(-?\d+(?:\.\d+)?)\s*[,;\s]\s*(-?\d+(?:\.\d+)?)\s*", t)
            if not m:
                return None
            lat, lon = float(m.group(1)), float(m.group(2))
    if abs(lat) > 85 or abs(lon) > 180:
        return None
    return lat, lon


def geocode(q):
    """(lat, lon, name) for a place name (Nominatim: one request, identified, cached)."""
    key = hashlib.sha1(q.strip().lower().encode()).hexdigest()[:16]
    fp = os.path.join(cache_dir("geocode"), key + ".json")
    if os.path.exists(fp):
        try:
            with open(fp, encoding="utf-8") as f:
                d = json.load(f)
            return d["lat"], d["lon"], d.get("name", q)
        except Exception:
            pass
    raw = http_get(NOMINATIM + "?" + urllib.parse.urlencode({"q": q, "format": "json", "limit": 1}))
    res = json.loads(raw.decode("utf-8", "ignore"))
    if not res:
        raise RuntimeError("Could not find that place. Paste coordinates instead (for example -33.95, 22.48).")
    d = {"lat": float(res[0]["lat"]), "lon": float(res[0]["lon"]), "name": res[0].get("display_name", q)}
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(d, f)
    return d["lat"], d["lon"], d["name"]


def region_info(lat, lon):
    """{'text': address line, 'country': two-letter code} for a spot (Nominatim reverse lookup, identified and cached). Empty strings when it cannot be read."""
    key = hashlib.sha1(("rev|%.3f,%.3f" % (lat, lon)).encode()).hexdigest()[:16]
    fp = os.path.join(cache_dir("geocode"), key + ".json")
    if os.path.exists(fp):
        try:
            with open(fp, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    try:
        raw = http_get(NOMINATIM.replace("/search", "/reverse") + "?" + urllib.parse.urlencode({"lat": "%.6f" % lat, "lon": "%.6f" % lon, "format": "json", "zoom": 14, "addressdetails": 1}))
        d = json.loads(raw.decode("utf-8", "ignore"))
        out = {"text": d.get("display_name", ""), "country": (d.get("address", {}) or {}).get("country_code", "").upper()}
    except Exception:
        return {"text": "", "country": ""}
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(out, f)
    return out


def area_stats(blds):
    """A few plain facts about the mapped buildings around a spot, for describing the local architecture."""
    if not blds:
        return ""
    kinds, roofs = {}, {}
    for b in blds:
        kinds[b.get("kind", "yes")] = kinds.get(b.get("kind", "yes"), 0) + 1
        if b.get("roof_shape"):
            roofs[b["roof_shape"]] = roofs.get(b["roof_shape"], 0) + 1
    lv = [b["levels"] for b in blds if b.get("levels")]
    s = "%d mapped buildings nearby; types: %s." % (len(blds), ", ".join("%s %d" % kv for kv in sorted(kinds.items(), key=lambda kv: -kv[1])[:5]))
    if roofs:
        s += " Mapped roof shapes: %s." % ", ".join("%s %d" % kv for kv in roofs.items())
    if lv:
        s += " Typical storeys: %.1f." % (sum(lv) / len(lv))
    return s


# ---------------------------------------------------------------- terrain

def tile_of(lat, lon, z):
    n = 2 ** z
    x = (lon + 180.0) / 360.0 * n
    s = math.sin(math.radians(lat))
    y = (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * n
    return x, y


class Terrain:
    """Elevation (metres) anywhere, from Terrarium tiles fetched once and cached on disk."""

    def __init__(self):
        self.imgs = {}
        self.dir = cache_dir("terrain")

    def _load(self, z, x, y):
        k = (z, x, y)
        if k in self.imgs:
            return self.imgs[k]
        fp = os.path.join(self.dir, "%d_%d_%d.png" % k)
        img = None
        try:
            if os.path.exists(fp):
                img = QImage(fp)
            else:
                raw = http_get(TERRAIN_URL.format(z=z, x=x, y=y))
                img = QImage.fromData(raw)
                if not img.isNull():
                    with open(fp, "wb") as f:
                        f.write(raw)
        except Exception:
            img = None
        if img is not None and img.isNull():
            img = None
        self.imgs[k] = img
        return img

    def prefetch(self, keys):
        todo = [k for k in keys if k not in self.imgs]
        if todo:
            with ThreadPoolExecutor(max_workers=8) as ex:
                list(ex.map(lambda k: self._load(*k), todo))

    def _px(self, z, gx, gy):
        n = 2 ** z
        tx, ty = (gx // 256) % n, gy // 256
        if ty < 0 or ty >= n:
            return None
        img = self._load(z, tx, ty)
        if img is None:
            return None
        c = img.pixel(gx % 256, gy % 256)
        return ((c >> 16) & 255) * 256 + ((c >> 8) & 255) + (c & 255) / 256.0 - 32768.0

    def elev(self, lat, lon, z):
        x, y = tile_of(lat, lon, z)
        gx, gy = x * 256 - 0.5, y * 256 - 0.5
        x0, y0 = int(math.floor(gx)), int(math.floor(gy))
        fx, fy = gx - x0, gy - y0
        v = [self._px(z, x0, y0), self._px(z, x0 + 1, y0), self._px(z, x0, y0 + 1), self._px(z, x0 + 1, y0 + 1)]
        ok = [a for a in v if a is not None]
        if not ok:
            return None
        v = [a if a is not None else sum(ok) / len(ok) for a in v]
        return (v[0] * (1 - fx) + v[1] * fx) * (1 - fy) + (v[2] * (1 - fx) + v[3] * fx) * fy


def zoom_for(d):
    return 13 if d < 3000 else 11


def skyline(terr, lat, lon, h_cam, heading, fov, max_m=30000.0, step=0.5):
    """For each bearing across the frame (plus a margin): the elevation angle of the skyline, its distance and the height of the point that makes it."""
    half = fov / 2.0 + 3.0
    n = int(2 * half / step) + 1
    bearings = [heading - half + i * step for i in range(n)]
    dists, d = [], 60.0
    while d < max_m:
        dists.append(d)
        d *= 1.045
    pts = {}
    keys = set()
    for b in bearings:
        for d in dists:
            la, lo = dest(lat, lon, b, d)
            z = zoom_for(d)
            pts[(b, d)] = (la, lo, z)
            x, y = tile_of(la, lo, z)
            keys.add((z, int(x) % (2 ** z), int(y)))
    terr.prefetch(keys)
    out = []
    for b in bearings:
        best = (-90.0, 0.0, 0.0)
        for d in dists:
            la, lo, z = pts[(b, d)]
            e = terr.elev(la, lo, z)
            if e is None:
                continue
            ang = math.degrees(math.atan2(e - h_cam - d * d / (2 * R_EARTH) * 0.87, d))
            if ang > best[0]:
                best = (ang, d, e)
        out.append({"bearing": b, "ang": best[0], "dist": best[1], "elev": best[2]})
    return out


def skyline_bands(terr, lat, lon, h_cam, edges=(60.0, 2500.0, 6000.0, 12000.0, 22000.0, 45000.0), step=0.5):
    """The skyline all the way round, one outline per distance band (near ridges to far ranges): [[{bearing, ang, dist}, ...], ...]. Painted far to near they give the view its depth."""
    n = int(360.0 / step)
    bearings = [i * step for i in range(n)]
    dists, d = [], edges[0]
    while d < edges[-1]:
        dists.append(d)
        d *= 1.045
    keys, pts = set(), {}
    for b in bearings:
        for d in dists:
            la, lo = dest(lat, lon, b, d)
            z = zoom_for(d)
            pts[(b, d)] = (la, lo, z)
            x, y = tile_of(la, lo, z)
            keys.add((z, int(x) % (2 ** z), int(y)))
    terr.prefetch(keys)
    out = [[] for _ in range(len(edges) - 1)]
    for b in bearings:
        best = [(-90.0, 0.0)] * (len(edges) - 1)
        for d in dists:
            la, lo, z = pts[(b, d)]
            e = terr.elev(la, lo, z)
            if e is None:
                continue
            k = max(0, min(len(edges) - 2, bisect.bisect_right(edges, d) - 1))
            ang = math.degrees(math.atan2(e - h_cam - d * d / (2 * R_EARTH) * 0.87, d))
            if ang > best[k][0]:
                best[k] = (ang, d)
        for k in range(len(edges) - 1):
            out[k].append({"bearing": b, "ang": best[k][0], "dist": best[k][1]})
    return out


def find_peaks(prof, heading, fov, limit=5):
    """The distinct summits and ridges in the frame: local highs of the skyline, at least 4 degrees apart."""
    inside = [p for p in prof if abs(p["bearing"] - heading) <= fov / 2.0]
    cands = []
    for i, p in enumerate(inside):
        lo, hi = max(0, i - 6), min(len(inside), i + 7)
        w = inside[lo:hi]
        if p["ang"] >= max(q["ang"] for q in w) and p["ang"] - min(q["ang"] for q in w) >= 0.2 and p["dist"] > 400:
            cands.append(p)
    cands.sort(key=lambda p: -p["ang"])
    keep = []
    for p in cands:
        if all(abs(p["bearing"] - k["bearing"]) >= 4.0 for k in keep):
            keep.append(p)
        if len(keep) >= limit:
            break
    return sorted(keep, key=lambda p: p["bearing"])


# ---------------------------------------------------------------- buildings

def _num(s):
    m = re.search(r"-?\d+(?:[.,]\d+)?", str(s or ""))
    return float(m.group(0).replace(",", ".")) if m else None


def overpass(q):
    """Runs one Overpass query on up to three servers (twice); returns the elements."""
    err = None
    for attempt in range(2):
        for url in OVERPASS:
            try:
                raw = http_get(url, data=urllib.parse.urlencode({"data": q}).encode(), timeout=40)
                return json.loads(raw.decode("utf-8", "ignore")).get("elements", [])
            except Exception as e:
                err = e
        time.sleep(2)
    raise RuntimeError("The OpenStreetMap service did not give a usable answer (%s). It is often busy: try again in a minute." % (str(err)[:80] or "no answer"))


def fetch_map_vectors(lat, lon, radius):
    """Roads, buildings and water around a spot, in metres east/north of (lat, lon). Cached."""
    key = hashlib.sha1(("map%.5f,%.5f,%d" % (lat, lon, radius)).encode()).hexdigest()[:16]
    fp = os.path.join(cache_dir("maps"), key + ".json")
    if os.path.exists(fp):
        try:
            with open(fp, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    q = ('[out:json][timeout:30];(way["highway"](around:%d,%.6f,%.6f);way["building"](around:%d,%.6f,%.6f);way["natural"="water"](around:%d,%.6f,%.6f);way["waterway"](around:%d,%.6f,%.6f););out tags geom;'
         % (radius, lat, lon, radius, lat, lon, radius, lat, lon, radius, lat, lon))
    out = {"roads": [], "buildings": [], "water": []}
    for el in overpass(q):
        geom = el.get("geometry") or []
        if len(geom) < 2:
            continue
        t = el.get("tags", {})
        pts = [to_local(lat, lon, g["lat"], g["lon"]) for g in geom]
        if "building" in t and len(pts) >= 3:
            out["buildings"].append({"pts": pts, "name": t.get("name", "")})
        elif "highway" in t:
            out["roads"].append({"pts": pts, "name": t.get("name", ""), "cls": t["highway"]})
        elif t.get("natural") == "water" or "waterway" in t:
            out["water"].append({"pts": pts, "closed": t.get("natural") == "water"})
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(out, f)
    return out


ERF_URL = "https://gis.westerncape.gov.za/server2/rest/services/SpatialDataWarehouse/SG_PlanningCadastre/MapServer/12/query"


def _erf_number(key):
    """The erf number out of the Surveyor General's parcel key (for example W045C054000300000675000000 is erf 675, portion 0)."""
    k = (key or "").strip()
    try:
        return int(k[12:20]), int(k[20:26] or 0)
    except Exception:
        return None, 0


def fetch_erven(lat, lon, radius=450):
    """The registered erven (stand boundaries from the Surveyor General, the data CapeFarmMapper shows) around a spot: [{ring: [(lat, lon)], erf, portion, area, key}]. Western Cape only. Cached."""
    key = hashlib.sha1(("erf2|%.5f,%.5f,%d" % (lat, lon, radius)).encode()).hexdigest()[:16]
    fp = os.path.join(cache_dir("erven"), key + ".json")
    if os.path.exists(fp):
        try:
            with open(fp, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    dlat = math.degrees(radius / R_EARTH)
    dlon = dlat / max(0.2, math.cos(math.radians(lat)))
    q = urllib.parse.urlencode({"geometry": "%.6f,%.6f,%.6f,%.6f" % (lon - dlon, lat - dlat, lon + dlon, lat + dlat), "geometryType": "esriGeometryEnvelope", "inSR": 4326, "spatialRel": "esriSpatialRelIntersects",
                                "outFields": "PRCL_KEY,PRCL_TYPE,GEOM_AREA", "returnGeometry": "true", "outSR": 4326, "resultRecordCount": 1000, "f": "json"})
    raw = http_get(ERF_URL + "?" + q, timeout=40)
    js = json.loads(raw.decode("utf-8", "ignore"))
    if js.get("error"):
        raise RuntimeError("The cadastre service said: %s" % str(js["error"].get("message", ""))[:100])
    out = []
    for ft in js.get("features", []):
        rings = (ft.get("geometry") or {}).get("rings") or []
        if not rings or len(rings[0]) < 4:
            continue
        a = ft.get("attributes", {})
        erf, portion = _erf_number(a.get("PRCL_KEY"))
        ring = [(pt[1], pt[0]) for pt in rings[0]]
        if ring[0] == ring[-1]:
            ring = ring[:-1]
        out.append({"ring": ring, "erf": erf, "portion": portion, "area": a.get("GEOM_AREA"), "key": a.get("PRCL_KEY"), "type": a.get("PRCL_TYPE")})
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(out, f)
    return out


def fetch_buildings(lat, lon, radius=300):
    key = hashlib.sha1(("v2|%.5f,%.5f,%d" % (lat, lon, radius)).encode()).hexdigest()[:16]
    fp = os.path.join(cache_dir("buildings"), key + ".json")
    if os.path.exists(fp):
        try:
            with open(fp, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    q = '[out:json][timeout:25];(way["building"](around:%d,%.6f,%.6f););out tags geom;' % (radius, lat, lon)
    els, err = None, None
    for attempt in range(2):
        for url in OVERPASS:
            try:
                raw = http_get(url, data=urllib.parse.urlencode({"data": q}).encode(), timeout=40)
                els = json.loads(raw.decode("utf-8", "ignore")).get("elements", [])
                break
            except Exception as e:
                err = e
        if els is not None:
            break
        time.sleep(2)
    if els is None:
        raise RuntimeError("The OpenStreetMap building service did not give a usable answer (%s). It is often busy: try again in a minute." % (str(err)[:80] or "no answer"))
    out = []
    for el in els:
        geom = el.get("geometry") or []
        if len(geom) < 3:
            continue
        t = el.get("tags", {})
        h = _num(t.get("height") or t.get("building:height"))
        est = False
        if h is None:
            lv = _num(t.get("building:levels"))
            if lv:
                h, est = lv * 3.0 + 1.0, True
            else:
                h, est = 5.5, True
        out.append({"poly": [(g["lat"], g["lon"]) for g in geom], "height": max(2.0, min(h, 150.0)), "est": est, "name": t.get("name", ""), "kind": t.get("building", "yes"),
                    "roof_shape": t.get("roof:shape", ""), "roof_colour": t.get("roof:colour", ""), "wall_colour": t.get("building:colour", ""), "levels": _num(t.get("building:levels")) or 0})
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(out, f)
    return out


def _inside(poly, px, py):
    c = False
    j = len(poly) - 1
    for i in range(len(poly)):
        (xi, yi), (xj, yj) = poly[i], poly[j]
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi + 1e-12) + xi:
            c = not c
        j = i
    return c


def prepare_buildings(blds, site_lat, site_lon, cam_lat, cam_lon, terr, exclude=None):
    """Footprints in metres around the camera; the building on the site itself (the one being designed) is left out."""
    res = []
    stand = [to_local(site_lat, site_lon, la, lo) for la, lo in exclude] if exclude and len(exclude) >= 3 else None      # the stand being built on: what is mapped on it is left out
    for b in blds:
        loc = [to_local(cam_lat, cam_lon, la, lo) for la, lo in b["poly"]]
        sloc = [to_local(site_lat, site_lon, la, lo) for la, lo in b["poly"]]
        cx, cy = sum(p[0] for p in sloc) / len(sloc), sum(p[1] for p in sloc) / len(sloc)
        if stand is not None:
            if _inside(stand, cx, cy) or any(_inside(stand, x, y) for x, y in sloc):
                continue
        elif _inside(sloc, 0.0, 0.0) or math.hypot(cx, cy) < 12.0:
            continue
        clat, clon = sum(la for la, _ in b["poly"]) / len(b["poly"]), sum(lo for _, lo in b["poly"]) / len(b["poly"])
        e = terr.elev(clat, clon, 13)
        res.append(dict(b, loc=loc, ground=e if e is not None else 0.0))
    return res


# ---------------------------------------------------------------- the view

def _cam(e, n, heading):
    h = math.radians(heading)
    return e * math.cos(h) - n * math.sin(h), e * math.sin(h) + n * math.cos(h)      # (right, forward)


def _clip(poly, near=0.5):
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        ina, inb = a[2] >= near, b[2] >= near
        if ina:
            out.append(a)
        if ina != inb:
            t = (near - a[2]) / (b[2] - a[2])
            out.append(tuple(a[k] + (b[k] - a[k]) * t for k in range(3)))
    return out


def pct(bearing, heading, fov):
    d = (bearing - heading + 540.0) % 360.0 - 180.0
    return 50.0 + math.tan(math.radians(d)) / math.tan(math.radians(fov / 2.0)) * 50.0


def _site_pct(lat, lon, cam_lat, cam_lon, heading, fov):
    e, n = to_local(cam_lat, cam_lon, lat, lon)
    return pct(bearing_dist(e, n)[0], heading, fov)


def facts_text(info):
    c = info
    L = ["SITE FACTS from open map data, exact for this camera angle. The camera stands about %d m from the building site, facing %d degrees (%s), horizontal field of view %d degrees. "
         "Positions across the frame are percentages from the left edge (0%%) to the right edge (100%%); heights above the horizon are angles in degrees." % (c["cam_dist"], round(c["heading"]), compass(c["heading"]), round(c["fov"]))]
    if abs(c.get("pitch", 0.0)) >= 2.0:
        L.append("The camera is tilted %s %d degrees, so the horizon sits %s the middle of the frame." % ("up" if c["pitch"] > 0 else "down", round(abs(c["pitch"])), "below" if c["pitch"] > 0 else "above"))
    prof = c["profile"]
    if prof:
        def mean(lo, hi):
            v = [p["ang"] for p in prof if lo <= pct(p["bearing"], c["heading"], c["fov"]) <= hi]
            return sum(v) / len(v) if v else 0.0
        L.append("SKYLINE: left third rises %.1f degrees above the horizon, middle third %.1f, right third %.1f. Anything lower than that is open sky." % (mean(0, 33.3), mean(33.3, 66.7), mean(66.7, 100)))
    if c["peaks"]:
        L.append("HILLS AND MOUNTAINS IN FRAME:")
        for i, p in enumerate(c["peaks"], 1):
            L.append("%d. %s summit at %d m elevation, %.1f km away, %d%% across the frame, rising %.1f degrees above the horizon." % (i, "distant" if p["dist"] > 5000 else "nearby", round(p["elev"]), p["dist"] / 1000.0, round(pct(p["bearing"], c["heading"], c["fov"])), p["ang"]))
    else:
        L.append("HILLS AND MOUNTAINS: none stand out above the horizon in this direction; the land is level or gently rolling.")
    vis = c["visible"]
    if c.get("bld_err"):
        L.append("NEIGHBOURING BUILDINGS: could not be read from the map this time, so they are unknown; do not invent specific neighbours.")
    elif vis:
        L.append("NEIGHBOURING BUILDINGS (OpenStreetMap; heights are estimated where the map has none):")
        for i, b in enumerate(vis[:14], 1):
            L.append("%d. building about %.0f m tall%s, %.0f m wide, %.0f m from the camera, covering %d%% to %d%% across the frame." % (i, b["height"], " (estimated)" if b["est"] else "", b["width"], b["dist"], b["x0"], b["x1"]))
        if len(vis) > 14:
            L.append("and %d more buildings further away." % (len(vis) - 14))
    else:
        L.append("NEIGHBOURING BUILDINGS: none mapped in this view (the area may be open land, or not yet mapped).")
    if c["outside"]:
        L.append("%d other mapped building%s lie outside this frame and must not appear." % (c["outside"], "" if c["outside"] == 1 else "s"))
    L.append("THE BUILDING SITE itself is at about %d%% across the frame, %d m ahead." % (round(c["site_pct"]), round(c["cam_dist"])))
    return "\n".join(L)


def make_guide(lat, lon, heading, fov=60.0, cam_dist=40.0, eye=1.6, ratio=16 / 9.0, width=1600, terrain_km=30.0, neighbours=True, mountains=True, radius=300, progress=None, cam=None, pitch=0.0, cam_z=None, exclude=None):
    """Works out the site for one camera angle. Returns (QImage, facts text, info dict)."""
    say = progress or (lambda s: None)
    if cam:                                                      # the camera is somewhere specific (from the 3D viewer): (latitude, longitude)
        cam_lat, cam_lon = cam
        ce, cn = to_local(lat, lon, cam_lat, cam_lon)
        cam_dist = max(1.0, math.hypot(ce, cn))
    else:
        cam_lat, cam_lon = dest(lat, lon, heading + 180.0, cam_dist)
    terr = Terrain()
    say("Reading the terrain around the site...")
    e0 = terr.elev(cam_lat, cam_lon, 13)
    if e0 is None:
        raise RuntimeError("Could not read terrain data for this place. Check the coordinates and your internet connection.")
    h_cam = e0 + eye
    if cam_z is not None:                                        # height of the camera above the ground at the building spot
        h_cam = (terr.elev(lat, lon, 13) or e0) + cam_z
    prof = []
    if mountains:
        say("Working out the skyline (hills and mountains)...")
        prof = skyline(terr, cam_lat, cam_lon, h_cam, heading, fov, terrain_km * 1000.0)
    peaks = find_peaks(prof, heading, fov) if prof else []
    blds = []
    bld_err = ""
    if neighbours:
        say("Reading the neighbouring buildings from OpenStreetMap...")
        try:
            blds = prepare_buildings(fetch_buildings(lat, lon, radius), lat, lon, cam_lat, cam_lon, terr, exclude)
        except Exception as ex:
            if not mountains:
                raise
            bld_err = str(ex)
            say("Neighbouring buildings could not be read; continuing with the mountains only.")
    H = int(width / ratio)
    W = width
    f = (W / 2.0) / math.tan(math.radians(fov / 2.0))
    visible, outside = [], 0
    for b in blds:
        cam = [_cam(e, n, heading) for e, n in b["loc"]]
        zs = [c[1] for c in cam]
        if max(zs) < 1.0:
            outside += 1
            continue
        xs = [W / 2.0 + f * c[0] / max(c[1], 1.0) for c in cam if c[1] > 1.0]
        x0, x1 = min(xs), max(xs)
        if x1 < 0 or x0 > W:
            outside += 1
            continue
        dist = min(math.hypot(*c) for c in cam)
        width_m = max(math.hypot(b["loc"][i][0] - b["loc"][j][0], b["loc"][i][1] - b["loc"][j][1]) for i in range(len(cam)) for j in range(i + 1, len(cam)))
        visible.append(dict(b, dist=dist, width=width_m, x0=max(0, round(x0 / W * 100)), x1=min(100, round(x1 / W * 100))))
    visible.sort(key=lambda b: b["dist"])
    info = dict(heading=heading, fov=fov, cam_dist=cam_dist, profile=[p for p in prof if abs(p["bearing"] - heading) <= fov / 2.0], peaks=peaks, visible=visible, outside=outside, site_pct=_site_pct(lat, lon, cam_lat, cam_lon, heading, fov), bld_err=bld_err, pitch=pitch)
    text = facts_text(info)
    say("Drawing the site guide...")
    img = QImage(W, H, QImage.Format.Format_RGB32)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.fillRect(0, 0, W, H, QColor(246, 249, 252))
    hy = H / 2.0 + f * math.tan(math.radians(pitch))
    p.fillRect(QRectF(0, hy, W, H - hy), QColor(176, 188, 166))
    if prof:
        def skyline_y(x):
            b = heading + math.degrees(math.atan((x - W / 2.0) / f))
            a = min(prof, key=lambda q: abs(q["bearing"] - b))
            return hy - f * math.tan(math.radians(a["ang"])), a["dist"]
        for x in range(0, W, 2):
            y, d = skyline_y(x)
            t = max(0.0, min(1.0, d / 25000.0))
            col = QColor(int(96 + 84 * t), int(108 + 82 * t), int(112 + 84 * t))
            p.fillRect(QRectF(x, y, 2, hy + 2 - y), col)
    walls = []
    for b in visible:
        cam = [_cam(e, n, heading) for e, n in b["loc"]]
        gz = h_cam - b["ground"]
        for i in range(len(cam)):
            a, c = cam[i], cam[(i + 1) % len(cam)]
            quad = [(a[0], gz, a[1]), (c[0], gz, c[1]), (c[0], gz - b["height"], c[1]), (a[0], gz - b["height"], a[1])]
            walls.append((-(a[1] + c[1]) / 2.0, quad, i))
        walls.append((-min(c[1] for c in cam) - 0.5, [(c[0], gz - b["height"], c[1]) for c in cam], -1))
    walls.sort(key=lambda w: w[0])
    for _d, quad, i in walls:
        cl = _clip(quad)
        if len(cl) < 3:
            continue
        pts = [QPointF(W / 2.0 + f * x / z, hy + f * y / z) for x, y, z in cl]
        shade = 200 if i < 0 else (168 + (i % 3) * 14)
        p.setPen(QPen(QColor(120, 120, 120), 1))
        p.setBrush(QColor(shade, shade, shade))
        p.drawPolygon(QPolygonF(pts))
    font = QFont()
    font.setPixelSize(max(13, W // 100))
    font.setBold(True)
    p.setFont(font)
    for k, pk in enumerate(peaks, 1):
        x = pct(pk["bearing"], heading, fov) / 100.0 * W
        y = hy - f * math.tan(math.radians(pk["ang"]))
        p.setPen(QColor(40, 40, 40))
        p.setBrush(QColor(255, 255, 255, 230))
        label = "%d  %d m  %.1f km" % (k, round(pk["elev"]), pk["dist"] / 1000.0)
        r = QRectF(x - 6 * len(label), y - 34, 12 * len(label) + 12, 22)
        p.drawRoundedRect(r, 6, 6)
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, label)
    for k, b in enumerate(visible[:14], 1):
        cam = [_cam(e, n, heading) for e, n in b["loc"]]
        cz = sum(c[1] for c in cam) / len(cam)
        if cz < 1:
            continue
        cx = W / 2.0 + f * sum(c[0] for c in cam) / len(cam) / cz
        ty = hy + f * (h_cam - b["ground"] - b["height"]) / cz
        p.setPen(QColor(30, 30, 30))
        p.setBrush(QColor(255, 244, 200, 235))
        label = "N%d  %s%.0f m  %.0f m away" % (k, "~" if b["est"] else "", b["height"], b["dist"])
        r = QRectF(cx - 6 * len(label), ty - 28, 12 * len(label) + 12, 22)
        p.drawRoundedRect(r, 6, 6)
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, label)
    p.setPen(QColor(70, 70, 70))
    small = QFont()
    small.setPixelSize(max(11, W // 130))
    p.setFont(small)
    p.drawText(QRectF(10, H - 26, W - 20, 20), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "Facing %d deg (%s), %d deg field of view.  %s" % (round(heading), compass(heading), round(fov), ATTRIBUTION))
    p.end()
    return img, text + "\n(" + ATTRIBUTION + ")", info
