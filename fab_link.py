"""The live link between MOT Flora and the Megascans library on Fab.

In the Epic Games Launcher, Fab can send any asset it has downloaded to a "Custom (socket port)". This file is the other end: it waits on
this computer only (127.0.0.1), reads which files the asset consists of, sorts them into colour, opacity, normal and so on, and hands them to
MOT Flora. Quixel Bridge talks the same way on a port of its own. A zip or a folder of an asset can be opened by hand, or picked up from the
Downloads folder when that is switched on. Nothing is downloaded or sent anywhere by this file, and Fab's files stay where Fab put them."""
import base64
import json
import os
import re
import shutil
import socket
import threading
import time
import zipfile

PORTS, SPARE = (31337, 24981), 31338                     # Fab in the Epic Games Launcher, Quixel Bridge; the spare one is for when Blender has the first
IMAGE = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tga", ".tif", ".tiff", ".exr")
MESH = (".fbx", ".glb", ".obj")
LIMIT = 64 << 20                                         # no message about an asset is anywhere near this long

# the last word of a file name says what is on the picture. dp/disp before bump, so that the real height wins
WORDS = {"albedo": "albedo basecolor base_color diffuse color colour col b d bc diff bo b-o bco",
         "opacity": "opacity alpha mask o a cutout transparency",
         "normal": "normal nrm nor n normalgl normaldx normal_gl normal_dx norm",
         "gloss": "roughness rough gloss glossiness r g rgh smoothness",
         "ao": "ao occlusion ambientocclusion ambient_occlusion",
         "height": "displacement disp height dp h bump",
         "trans": "translucency transmission subsurface sss scattering t trl",
         "metal": "metalness metallic metal m",
         "spec": "specular spec s f0",
         "-": "cavity fuzz thickness brush preview thumb thumbnail thumbs popup retina id curvature position gradient",
         "+": "orm arm ort ord ordp orb aor orth mra rma"}
SLOT = {w: s for s, l in WORDS.items() for w in l.split()}
PACK = {"orm": ("ao", "gloss", "metal"), "arm": ("ao", "gloss", "metal"), "orb": ("ao", "gloss", ""), "aor": ("ao", "gloss", ""),
        "ort": ("ao", "gloss", "trans"), "orth": ("ao", "gloss", "trans"), "ord": ("ao", "gloss", "height"), "ordp": ("ao", "gloss", "height"),
        "mra": ("metal", "gloss", "ao"), "rma": ("gloss", "metal", "ao")}
SIZE = re.compile(r"^\d+k$|^(lod|var|variation|udim)?_?\d+$|^(high|low|raw|tier|tex|texture|map|back|front|gl|dx)$")


def slot_of(name, hint=""):
    """(what is on the picture, how its channels are packed)"""
    stem = os.path.splitext(os.path.basename(name))[0].lower()
    words = [w for w in re.split(r"[ _.]+", stem) if w]
    for two in ("base_color", "ambient_occlusion"):
        if stem.endswith(two) or re.search(two + r"_?\d*k?$", stem):
            return SLOT[two], ""
    if any(w in ("preview", "popup", "thumb", "thumbnail", "thumbs", "retina") for w in words):
        return "-", ""
    while len(words) > 1 and SIZE.match(words[-1]):
        words.pop()
    last = words[-1] if words else ""
    # a single letter only counts after something else: "a.png" is a picture, "T_leaf_a.png" an alpha
    if last in SLOT and (len(last) > 1 or len(words) > 1):
        s = SLOT[last]
        return ("albedo", last) if s == "+" else (s, "")
    m = re.search(r"(albedo|basecolor|diffuse|opacity|normal|roughness|gloss|displacement|translucency|cavity|specular|metalness|fuzz)$", last)
    if m:
        return SLOT[m.group(1)], ""
    h = re.sub(r"[^a-z]", "", str(hint).lower())
    return (SLOT[h], "") if h in SLOT and SLOT[h] not in "+-" and len(h) > 2 else ("", "")


def local(p):
    """A file or folder on a drive of this computer. A network path is never touched: opening one would send the user's login name there."""
    return isinstance(p, str) and 3 < len(p) < 1000 and "\0" not in p and not p.startswith(("\\\\", "//")) and os.path.isabs(p)


def paths_in(o, hint="", out=None):
    """Every path in a message, with the word that stands next to it. Fab and Quixel Bridge name their fields differently, so all are read."""
    out = [] if out is None else out
    if isinstance(o, dict):
        near = next((o[k] for k in ("type", "slot", "map", "channel") if isinstance(o.get(k), str)), "")
        for k, v in o.items():
            paths_in(v, near if k in ("path", "file", "uri", "filePath", "file_path") and near else k, out)
    elif isinstance(o, list):
        for v in o:
            paths_in(v, hint, out)
    elif local(o):
        out.append((os.path.normpath(o), hint))
    return out


def word_in(o, keys, deep=4):
    """The first text under one of these names, the outermost first."""
    row = [o]
    for _ in range(deep):
        nxt = []
        for e in row:
            if isinstance(e, dict):
                for k in keys:
                    if isinstance(e.get(k), (str, int)) and not isinstance(e.get(k), bool) and str(e[k]).strip():
                        return str(e[k]).strip()
                nxt += [v for k, v in e.items() if k.lower() not in ("materials", "meshes", "textures", "maps", "components", "meshlist", "lodlist")]
            elif isinstance(e, list):
                nxt += e[:20]
        row = nxt
    return ""


def files_under(folder, deep=4, most=1500):
    out, base = [], folder.rstrip("\\/").count(os.sep)
    for root, dirs, names in os.walk(folder):
        dirs[:] = [d for d in sorted(dirs) if not d.startswith(".")] if root.count(os.sep) - base < deep else []
        out += [os.path.join(root, n) for n in sorted(names)]
        if len(out) > most:
            break
    return out


def sort_out(files, name="", kind=""):
    """Which picture is what, and which meshes to use. files: [(path, hint)]. Returns the asset, or None when there is nothing in it for a plant."""
    pics, meshes = {}, []
    for p, hint in files:
        low, ext = p.lower(), os.path.splitext(p)[1].lower()
        far = re.search(r"billboard|imposter|impostor", low)
        if ext in MESH and not far:
            m = re.search(r"lod_?(\d+)", os.path.basename(low))
            if not re.search(r"_high\b|_high\.|highpoly|_source", low):
                meshes.append((int(m.group(1)) if m else 0, p))
        elif ext in IMAGE and not far:
            s, pack = slot_of(p, hint)
            if s == "-" or not s:
                continue
            back = bool(re.search(r"[_\-/\\](back|backside|under)[_\-/\\.]", low))
            if back:
                if s != "albedo":
                    continue
                s = "back"
            k = re.search(r"(\d+)k(?![a-z])", os.path.basename(low))
            m = re.search(r"lod_?(\d+)", os.path.basename(low))
            # the biggest picture up to 8K, and the one that belongs to the best level of detail; a true height before a bump
            rank = (ext != ".exr", -(int(m.group(1)) if m else 0), int(k.group(1)) if k else 0, 0 if "bump" in low else 1, ext != ".jpg", os.path.getsize(p))
            key = "+" + pack if pack else s
            if key not in pics or rank > pics[key][0]:
                pics[key] = (rank, p, pack)
    best = {}                                             # of every part of a plant only its finest mesh
    for lod, p in meshes:
        part = re.sub(r"_?lod_?\d+", "", os.path.basename(p).lower())
        if part not in best or lod < best[part][0]:
            best[part] = (lod, p)
    maps = []
    for key, (_, p, pack) in pics.items():
        slot = "" if pack else key
        base = os.path.basename(p).lower()
        maps.append({"path": p, "name": os.path.basename(p), "slot": slot, "pack": list(PACK[pack]) if pack else [],
                     "rough": not re.search(r"gloss|smooth|_g\.", base), "dx": bool(re.search(r"directx|normal_?dx", base)), "gl": bool(re.search(r"opengl|normal_?gl", base))})
    order = ["albedo", "opacity", "normal", "gloss", "", "trans", "ao", "height"]
    maps.sort(key=lambda m: order.index(m["slot"]) if m["slot"] in order else 9)
    if not maps and not best:
        return None
    cut = "opacity" in pics or any(re.search(r"b-o\.", m["name"].lower()) for m in maps)
    mesh = [p for _, p in sorted(best.values(), key=lambda e: e[1])][:12]
    say = (kind + " " + name).lower()
    what = "plant" if mesh and cut else "model" if mesh else "leaves" if cut else "bark" if re.search(r"bark|trunk|tree|wood|log", say) else "surface"
    return {"name": name or "Megascans", "what": what, "kind": kind, "maps": maps, "meshes": mesh}


def nice(name):
    name = re.sub(r"_(tier_?\d|raw|high|mid|low|fbx|gltf|glb|\d+k|ue\w*|ms)(?=_|$)", "", name, flags=re.I)
    return re.sub(r"[_\s]+", " ", name).strip()[:60]


def read_message(o):
    """The assets in a message of Fab or Quixel Bridge."""
    found = []
    for e in (o if isinstance(o, list) else [o]):
        if not isinstance(e, dict):
            continue
        l, files, folders = paths_in(e), {}, []
        for p, hint in l:
            if os.path.isfile(p):
                files.setdefault(p, hint)
            elif os.path.isdir(p) and not re.search(r"(target|project|library|engine|export)", str(hint).lower()):
                folders.append(p)
        if not any(p.lower().endswith(IMAGE) for p in files):      # only the model or only the folder was named: the pictures lie next to it
            for p in {os.path.dirname(f) for f in files}:
                up = os.path.dirname(p)
                folders += [p] + [d for d in (os.path.join(up, n) for n in ("Textures", "textures", "Atlas")) if os.path.isdir(d)][:1]
            for d in folders[:6]:
                if len(os.path.normpath(d).split(os.sep)) > 2:      # never a whole drive or a folder at the top of one
                    for p in files_under(d):
                        files.setdefault(p, "")
        zips = [p for p in files if p.lower().endswith(".zip")]
        kind = word_in(e, ("type", "category", "listing_type", "asset_type", "semanticTags"))
        name = word_in(e, ("title", "listing_title", "displayName")) or word_in(e, ("name", "asset_name")) or (nice(os.path.basename(os.path.dirname(next(iter(files))))) if files else "")
        a = sort_out(list(files.items()), nice(name), kind)
        if a:
            found.append(a)
        elif zips:
            found.append({"zip": zips[0], "name": nice(name)})
    return found


def looks_like(path):
    """Whether a zip from the Downloads folder is a set of maps, without unpacking it."""
    try:
        with zipfile.ZipFile(path) as z:
            s = {slot_of(n)[0] for n in z.namelist() if n.lower().endswith(IMAGE)}
        return "albedo" in s and len(s - {"", "-"}) > 2
    except (OSError, zipfile.BadZipFile, ValueError):
        return False


def unpack(path, folder):
    """Takes the pictures and meshes out of a zip, into a folder of its own. Names in a zip are never trusted as paths."""
    stem = "".join(c for c in os.path.splitext(os.path.basename(path))[0] if c.isalnum() or c in "._- ").strip(". ")[:60] or "asset"
    out, n = os.path.join(folder, stem), 1
    with zipfile.ZipFile(path) as z:
        want = [i for i in z.infolist() if not i.is_dir() and i.filename.lower().endswith(IMAGE + MESH)]
        if not want:
            raise ValueError("There are no pictures or models in %s." % os.path.basename(path))
        if sum(i.file_size for i in want) > 12 << 30:
            raise ValueError("%s is larger than 12 GB when unpacked." % os.path.basename(path))
        while os.path.isdir(out):
            n += 1
            out = os.path.join(folder, "%s_%d" % (stem, n))
        for i in want:
            parts = [q for q in re.split(r"[\\/]+", i.filename) if q not in ("", ".", "..")]
            parts = ["".join(c for c in q if c not in '<>:"|?*' and ord(c) > 31).strip(". ") or "x" for q in parts]
            to = os.path.join(out, *parts[-3:])
            os.makedirs(os.path.dirname(to), exist_ok=True)
            with z.open(i) as a, open(to, "wb") as b:
                shutil.copyfileobj(a, b, 1 << 20)
    return out


def thumb(path):
    """A small picture for the list"""
    try:
        from PySide6.QtCore import QBuffer, QByteArray, QSize, Qt
        from PySide6.QtGui import QColor, QImage, QImageReader, QPainter
        r = QImageReader(path)
        r.setAllocationLimit(1024)
        s = r.size()
        if s.isValid():
            r.setScaledSize(s.scaled(QSize(144, 144), Qt.AspectRatioMode.KeepAspectRatio))
        i = r.read()
        if i.isNull():
            return ""
        flat = QImage(i.size(), QImage.Format.Format_RGB32)
        flat.fill(QColor("#23272b"))
        p = QPainter(flat)
        p.drawImage(0, 0, i)
        p.end()
        a = QByteArray()
        b = QBuffer(a)
        b.open(QBuffer.OpenModeFlag.WriteOnly)
        flat.save(b, "JPG", 82)
        return "data:image/jpeg;base64," + base64.b64encode(bytes(a)).decode()
    except Exception:
        return ""


class Link:
    """hear(asset) and say(text) are called from threads of this class, never from the window's own."""

    def __init__(self, folder, hear, say, version="1", ports=PORTS, spare=SPARE, downloads=None):
        self.folder, self.hear, self.say, self.version = folder, hear, say, version
        self.want, self.spare, self.ports, self.socks = ports, spare, {}, []
        self.downloads = downloads or os.path.join(os.path.expanduser("~"), "Downloads")
        self.watching, self.seen, self.back = False, set(), {}

    # ---- waiting for Fab
    def start(self):
        if self.socks:
            return self.ports
        for i, port in enumerate(self.want):
            for p in ((port, self.spare) if not i and self.spare else (port,)):
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):        # on Windows a second program could otherwise sit down on the same port
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                else:
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                try:
                    s.bind(("127.0.0.1", p))
                    s.listen(8)
                except OSError:
                    s.close()
                    continue
                self.ports["bridge" if i else "fab"] = s.getsockname()[1]
                self.socks.append(s)
                threading.Thread(target=self._wait, args=(s,), daemon=True).start()
                break
        return self.ports

    def stop(self):
        self.watching = False
        l, self.socks, self.ports = self.socks, [], {}
        for s in l:
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            s.close()

    def _wait(self, s):
        while s in self.socks:
            try:
                c, _ = s.accept()
            except OSError:
                return
            threading.Thread(target=self._read, args=(c,), daemon=True).start()

    def _read(self, c):
        got = b""
        with c:
            c.settimeout(1.0)
            quiet = 0
            while len(got) < LIMIT:
                try:
                    b = c.recv(65536)
                except socket.timeout:
                    quiet += 1
                    if quiet > 20 or got and self._json(got) is not None:
                        break
                    continue
                except OSError:
                    break
                if not b:
                    break
                quiet, got = 0, got + b
                word = got.strip(b"\0\r\n ")
                if word.lower() == b"ping":                       # Fab asks whether anybody is there before it sends
                    try:
                        c.sendall(self.version.encode())
                    except OSError:
                        break
                    got = b""
                elif word[:3].lower() == b"bye" or got[:5] in (b"POST ", b"GET /", b"OPTIO", b"PUT /", b"HEAD "):
                    return                                        # the launcher closes, or a web page tries its luck
                elif got.rstrip(b"\0\r\n ")[-1:] in (b"}", b"]") and self._json(got) is not None:
                    break
        o = self._json(got) if got else None
        if o is None:
            if got:
                self.say("Fab sent something that could not be read.")
            return
        self.message(o)

    @staticmethod
    def _json(b):
        try:
            o = json.loads(b.strip(b"\0\r\n ").decode("utf-8-sig"))
            return o if isinstance(o, (dict, list)) else None
        except (ValueError, UnicodeDecodeError):
            return None

    def message(self, o):
        try:
            l = read_message(o)
        except Exception as e:
            self.say("The asset could not be read. %s" % e)
            l = []
        port = word_in(o if isinstance(o, dict) else {"a": o}, ("listening_port",), 6)
        port = int(port) if port.isdigit() and 1023 < int(port) < 65536 else 0
        if not l:
            self.say("Fab sent an asset, but there are no pictures or models in it that can be used. Pick another format for it in Fab, such as FBX or glTF.")
            self.reply(port, "critical", "No usable files")
        for a in l:
            if "zip" in a:
                self.open(a["zip"], a["name"])
            else:
                self.give(a, "Fab", port)

    def reply(self, port, status, text):
        """tells the launcher how it went; it does not matter when it has stopped listening"""
        if port:
            try:
                with socket.create_connection(("127.0.0.1", port), 2) as s:
                    s.sendall(json.dumps({"status": status, "message": text}).encode() + b"\0")
            except OSError:
                pass

    def _shown(self, p):
        """TGA, TIFF and EXR as PNG, which the page can read"""
        if not p.lower().endswith((".tga", ".tif", ".tiff", ".exr")):
            return p
        import hashlib
        out = os.path.join(self.folder, "png", hashlib.sha1((p + str(os.path.getmtime(p))).encode()).hexdigest()[:12] + "_" + os.path.splitext(os.path.basename(p))[0] + ".png")
        if not os.path.isfile(out):
            os.makedirs(os.path.dirname(out), exist_ok=True)
            if p.lower().endswith(".exr"):
                return out if self._exr(p, out) else ""
            from PySide6.QtGui import QImageReader
            r = QImageReader(p)
            r.setAllocationLimit(2048)
            i = r.read()
            if i.isNull() or not i.save(out):
                return ""
        return out

    @staticmethod
    def _exr(p, out):
        """The heights of a scan come as EXR. Only their shape matters here, so they are spread over the greys of a PNG."""
        try:
            import numpy as np
            import OpenEXR
            from PySide6.QtGui import QImage
            c = OpenEXR.File(p).channels()
            a = np.asarray(next((c[k] for k in ("RGB", "RGBA", "Y", "R") if k in c), next(iter(c.values()))).pixels, dtype=np.float32)
            a = np.nan_to_num(a[..., 0] if a.ndim > 2 else a)
            lo, hi = np.percentile(a, (.1, 99.9))
            a = np.ascontiguousarray((np.clip((a - lo) / max(hi - lo, 1e-9), 0, 1) * 255).astype(np.uint8))
            return QImage(a.data, a.shape[1], a.shape[0], a.shape[1], QImage.Format.Format_Grayscale8).save(out)
        except Exception:
            return False

    def give(self, a, source, port=0):
        for m in a["maps"]:
            m["path"] = self._shown(m["path"])
        a["maps"] = [m for m in a["maps"] if m["path"]]
        pic = next((m["path"] for m in a["maps"] if m["slot"] == "albedo"), next((m["path"] for m in a["maps"]), ""))
        a.update(source=source, thumb=thumb(pic) if pic else "", id="%x" % (time.time_ns() // 1000))
        self.hear(a)
        self.reply(port, "success", "%s is in MOT Flora" % a["name"])

    # ---- a zip or a folder
    def open(self, path, name=""):
        """in a thread: unpacking a large one takes a while"""
        def run():
            try:
                f = path
                if os.path.isfile(path):
                    self.say("Unpacking %s" % os.path.basename(path))
                    f = unpack(path, self.folder)
                a = sort_out([(p, "") for p in files_under(f)], name or nice(os.path.splitext(os.path.basename(path.rstrip("\\/")))[0]))
                if a is None:
                    raise ValueError("There are no leaf or bark pictures in %s." % os.path.basename(path))
                self.give(a, "file")
            except (OSError, ValueError, zipfile.BadZipFile, RuntimeError) as e:
                self.say("%s" % e if isinstance(e, ValueError) else "%s could not be opened. %s" % (os.path.basename(path), e))
        t = threading.Thread(target=run, daemon=True)
        t.start()
        return t

    def _zips(self):
        out = {}
        try:
            for e in os.scandir(self.downloads):
                if e.name.lower().endswith(".zip") and e.is_file():
                    st = e.stat()
                    out[e.path] = (st.st_size, st.st_mtime_ns)
        except OSError:
            pass
        return out

    def watch(self, on, every=3.0):
        """New zips in the Downloads folder. What lies there already is left alone."""
        if on and not self.watching:
            self.watching, self.seen = True, set(self._zips())
            threading.Thread(target=self._look, args=(every,), daemon=True).start()
        self.watching = bool(on)

    def _look(self, every):
        last = {}
        while self.watching:
            now = self._zips()
            for p, s in now.items():
                if p not in self.seen and s[0] and last.get(p) == s:           # it has stopped growing
                    self.seen.add(p)
                    if looks_like(p):
                        self.open(p)
            last = now
            time.sleep(every)
