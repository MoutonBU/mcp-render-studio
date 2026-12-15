"""The timeline editor: several video and audio tracks, clips you can move, trim, split and fade, and one render of everything.

It follows the obvpm Timeline's way of working. Video tracks are layered (V1 at the bottom, higher tracks over it), audio tracks are mixed, and every track has switches:
  Ref   the track is a reference (a clip other tracks are made from; it is not part of the finished video)
  Mask  the track holds mask clips (white = the part to redo; used by "Edit part" on the Video Timeline card; not in the finished video)
  Mute  its sound is left out
A clip fades in and out (picture and sound), and a clip on a higher track fades over the one below it, which makes a cross fade between tracks.

The model is a plain dict kept on the card:
  {"tracks": [{"id": "V1", "kind": "video", "ref": False, "mask": False, "mute": False}, ...],
   "clips":  [{"id": 1, "track": "V1", "path": ..., "name": ..., "start": 0.0, "in": 0.0, "dur": 3.0, "src": 5.0, "fade_in": 0.0, "fade_out": 0.0, "vol": 1.0}, ...],
   "fps": 24, "size": [1280, 720]}
All times are seconds on the timeline. `compose` renders the model with the video tool (ffmpeg), no extra packages.
"""
import copy
import os
import look
import subprocess
import tempfile

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QDialog, QDoubleSpinBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget)

HEAD_W = 130
RULER_H = 26
ROW_H = {"video": 50, "audio": 38}
EDGE = 6
MIN_DUR = 0.2


# ------------------------------------------------------------------ the model
def new_model(size=(1280, 720), fps=24):
    return {"tracks": [dict(id="V1", kind="video", ref=False, mask=False, mute=False), dict(id="V2", kind="video", ref=False, mask=False, mute=False), dict(id="A1", kind="audio", ref=False, mask=False, mute=False)],
            "clips": [], "fps": fps, "size": list(size), "next": 1}


def from_row(items, masks=(), size=(1280, 720)):
    """A model from the Video Timeline card: the row's clips one after the other on V1, reference clips on V2 (a Ref track), mask clips on V3 (a Mask track)."""
    import node_vedit
    m = new_model(size)
    add_track(m, "video")
    ends = {"V1": 0.0, "V2": 0.0, "V3": 0.0}
    plan = [(it["path"], "V2" if it.get("ref") else "V1", it) for it in items] + [(p, "V3", {}) for p in masks]
    for path, tid, it in plan:
        if not path or not os.path.exists(path):
            continue
        secs = float(node_vedit._clip_info(path)[0] or 0)
        if secs <= 0:
            continue
        ov = 22 / 24.0                                                  # frames a made clip shares with its neighbours
        join = tid == "V1" and ends[tid] > 0 and (it.get("gen") and (it.get("head") or it.get("tail")))
        start = ends[tid] - (ov if join and it.get("head") else 0.0)
        c = add_clip(m, tid, path, secs, start=start, fade_in=it.get("fade_in", 0) or (ov if join and it.get("head") else 0), fade_out=it.get("fade_out", 0))
        if join:
            c["seam"] = True                                             # a seamless join, shown green
        ends[tid] = start + secs - (ov if (tid == "V1" and it.get("gen") and it.get("tail") and not it.get("loop")) else 0.0)
    track(m, "V2")["ref"] = any(c["track"] == "V2" for c in m["clips"])
    track(m, "V3")["mask"] = any(c["track"] == "V3" for c in m["clips"])
    return m


def track(m, tid):
    return next((t for t in m["tracks"] if t["id"] == tid), None)


def add_track(m, kind):
    n = sum(1 for t in m["tracks"] if t["kind"] == kind) + 1
    tid = ("V" if kind == "video" else "A") + str(n)
    m["tracks"].append(dict(id=tid, kind=kind, ref=False, mask=False, mute=False))
    m["tracks"].sort(key=lambda t: (0 if t["kind"] == "video" else 1, int(t["id"][1:]) * (-1 if t["kind"] == "video" else 1)))
    return tid


def add_clip(m, tid, path, secs, start=0.0, **kw):
    c = dict(id=m.get("next", 1), track=tid, path=path, name=os.path.basename(path), start=float(start), **{"in": 0.0}, dur=float(secs), src=float(secs), fade_in=0.0, fade_out=0.0, vol=1.0)
    c.update({k: float(v or 0) for k, v in kw.items()})
    m["next"] = c["id"] + 1
    m["clips"].append(c)
    return c


def _off(m, c):
    """True for a clip that is not part of the finished video: on a Ref (reference) or Mask (matte) track."""
    t = track(m, c["track"]) or {}
    return bool(t.get("ref") or t.get("mask"))


def clip_end(c):
    return c["start"] + c["dur"]


def length(m, include_ref=False):
    ends = [clip_end(c) for c in m["clips"] if include_ref or not _off(m, c)]
    return max(ends) if ends else 0.0


def split_clip(m, c, t):
    """Cuts a clip in two at timeline time t. Returns the new second clip, or None when t is not inside it."""
    if not (c["start"] + MIN_DUR < t < clip_end(c) - MIN_DUR):
        return None
    d = t - c["start"]
    b = copy.deepcopy(c)
    b["id"] = m.get("next", 1)
    m["next"] = b["id"] + 1
    b["start"], b["in"], b["dur"] = t, c["in"] + d, c["dur"] - d
    b["fade_in"] = 0.0
    c["dur"] = d
    c["fade_out"] = 0.0
    m["clips"].append(b)
    return b


def remove_clip(m, c):
    m["clips"] = [x for x in m["clips"] if x["id"] != c["id"]]


def clips_on(m, tid):
    return sorted((c for c in m["clips"] if c["track"] == tid), key=lambda c: c["start"])


# ------------------------------------------------------------------ render
def _has_audio(path):
    try:
        import node_media
        return bool(node_media.has_audio(path))
    except Exception:
        return False


def compose_command(m, out, fast=False):
    """The ffmpeg arguments that render the model. Reference tracks are left out; muted tracks have no sound. Returns (args, total seconds).
    fast: high-quality playback copy up to 1920 pixels on the longer edge."""
    W, H = (int(v) // 2 * 2 for v in m.get("size", (1280, 720)))
    if fast and max(W,H)>1920:
        scale = 1920/max(W,H)
        W,H = (max(2,round(v*scale/2)*2) for v in (W,H))
    fps = int(m.get("fps", 24))
    total = length(m)
    if total <= 0:
        raise RuntimeError("There is nothing on the video tracks to render.")
    vids = [c for c in m["clips"] if (track(m, c["track"]) or {}).get("kind") == "video" and not _off(m, c)]
    order = {t["id"]: i for i, t in enumerate(sorted((t for t in m["tracks"] if t["kind"] == "video"), key=lambda t: int(t["id"][1:])))}
    vids.sort(key=lambda c: (order.get(c["track"], 0), c["start"]))
    auds = []
    for c in m["clips"]:
        tr = track(m, c["track"]) or {}
        if tr.get("mute") or _off(m, c):
            continue
        if tr.get("kind") == "audio" or (tr.get("kind") == "video" and _has_audio(c["path"])):
            if tr.get("kind") == "audio" and not _has_audio(c["path"]):
                continue
            auds.append(c)
    inputs, f, idx = [], ["color=c=black:s=%dx%d:r=%d:d=%.3f[b0]" % (W, H, fps, total)], {}
    for c in vids + [x for x in auds if x not in vids]:
        if c["id"] not in idx:
            idx[c["id"]] = len(inputs) // 2
            inputs += ["-i", c["path"]]
    cur = "b0"
    for k, c in enumerate(vids):
        i = idx[c["id"]]
        fx = ""
        if c.get("fade_in", 0) > 0:
            fx += ",fade=t=in:st=0:d=%.3f:alpha=1" % c["fade_in"]
        if c.get("fade_out", 0) > 0:
            fx += ",fade=t=out:st=%.3f:d=%.3f:alpha=1" % (max(0.0, c["dur"] - c["fade_out"]), c["fade_out"])
        f.append("[%d:v]trim=start=%.3f:duration=%.3f,setpts=PTS-STARTPTS,fps=%d,scale=%d:%d:force_original_aspect_ratio=decrease,pad=%d:%d:(ow-iw)/2:(oh-ih)/2,format=yuva420p%s,setpts=PTS+%.3f/TB[v%d]"
                 % (i, c["in"], c["dur"], fps, W, H, W, H, fx, c["start"], k))
        f.append("[%s][v%d]overlay=eof_action=pass:format=auto[b%d]" % (cur, k, k + 1))
        cur = "b%d" % (k + 1)
    f.append("[%s]format=yuv420p[vout]" % cur)
    amap = []
    for k, c in enumerate(auds):
        i = idx[c["id"]]
        fx = ""
        if c.get("fade_in", 0) > 0:
            fx += ",afade=t=in:st=0:d=%.3f" % c["fade_in"]
        if c.get("fade_out", 0) > 0:
            fx += ",afade=t=out:st=%.3f:d=%.3f" % (max(0.0, c["dur"] - c["fade_out"]), c["fade_out"])
        ms = int(round(c["start"] * 1000))
        f.append("[%d:a]atrim=start=%.3f:duration=%.3f,asetpts=PTS-STARTPTS,aresample=44100,aformat=sample_fmts=fltp:channel_layouts=stereo%s,volume=%.3f,adelay=%d|%d[a%d]"
                 % (i, c["in"], c["dur"], fx, float(c.get("vol", 1.0)), ms, ms, k))
        amap.append("[a%d]" % k)
    args = inputs + ["-filter_complex", ";".join(f + (["%samix=inputs=%d:normalize=0:duration=longest[aout]" % ("".join(amap), len(amap))] if amap else [])), "-map", "[vout]"]
    if amap:
        args += ["-map", "[aout]", "-c:a", "aac"]
    args += ["-t", "%.3f" % total, "-c:v", "libx264"] + (["-preset", "veryfast", "-crf", "17"] if fast else ["-crf", "16"]) + ["-pix_fmt", "yuv420p", out]
    return args, total


def compose(m, out, fast=False):
    """Renders the model to a video file (picture layered by track, sound mixed). Returns the number of seconds written."""
    import node_media
    args, total = compose_command(m, out, fast)
    node_media.run_ffmpeg(args, 3600)
    return total


def frame_at(m, t, out_png, width=480):
    """One picture of what the finished video shows at time t (the clip on the highest visible video track at that time). Returns True when it made one."""
    import node_media
    best = None
    order = {tr["id"]: i for i, tr in enumerate(sorted((x for x in m["tracks"] if x["kind"] == "video"), key=lambda x: int(x["id"][1:])))}
    for c in m["clips"]:
        tr = track(m, c["track"]) or {}
        if tr.get("kind") == "video" and not _off(m, c) and c["start"] <= t < clip_end(c) and (best is None or order.get(c["track"], 0) > order.get(best["track"], 0)):
            best = c
    if best is None:
        return False
    try:
        node_media.run_ffmpeg(["-ss", "%.3f" % (best["in"] + t - best["start"]), "-i", best["path"], "-frames:v", "1", "-vf", "scale=min(iw\\,%d):-2:flags=lanczos" % width, out_png], 60)
        return os.path.exists(out_png)
    except Exception:
        return False


# ------------------------------------------------------------------ the widget
QSS = ("QDialog{background:#121110;} QLabel{color:#c7cbd1;font-size:12px;} "
       "QPushButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:6px;padding:5px 10px;} QPushButton:hover{background:#2a261c;border-color:#b39a55;} "
       "QDoubleSpinBox{background:#1b1a17;color:#eceef0;border:1px solid #3a352b;border-radius:4px;padding:2px 4px;} "
       "QScrollArea{background:#121110;border:1px solid #3a352b;border-radius:6px;} QScrollBar:horizontal{background:#121110;height:12px;} QScrollBar::handle:horizontal{background:#3a352b;border-radius:5px;}")


class TimelineView(QWidget):
    def __init__(self, model, on_change=None):
        super().__init__()
        self.m = model
        self.pps = 60.0                 # pixels per second
        self.t = 0.0                    # playhead
        self.sels = set()               # every picked clip id (Ctrl or Shift + click adds, drag on empty space picks the clips inside the box)
        self._sel = None                # the main picked clip id
        self.drag = None
        self.band = None                # the picking box while it is dragged
        self.on_zoom = lambda: None
        self.on_change = on_change or (lambda: None)
        self.on_select = lambda c: None
        self.on_playhead = lambda t: None
        self.on_action = None                                   # set by the card: (action number, clip) for Extend / Prepend / Bridge / Loop from the right-click menu
        self._play = QTimer(self)
        self._play.timeout.connect(self._tick)
        self.setMouseTracking(True)
        self.setMinimumHeight(RULER_H + 40)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._fit()

    @property
    def sel(self):
        return self._sel

    @sel.setter
    def sel(self, v):
        self._sel = v
        self.sels = {v} if v is not None else set()

    def picked(self):
        return [c for c in self.m["clips"] if c["id"] in self.sels]

    # --- geometry
    def rows(self):
        out, y = [], RULER_H
        for tr in self.m["tracks"]:
            if (getattr(self, "compact_tracks", False) and tr["id"] not in ("V1", "A1")
                    and not any(c["track"] == tr["id"] for c in self.m["clips"])):
                continue
            h = ROW_H[tr["kind"]]
            out.append((tr, y, h))
            y += h + 2
        return out, y

    def _fit(self):
        _r, h = self.rows()
        self.setFixedHeight(h + 8)
        self.setFixedWidth(int(HEAD_W + max(length(self.m, True) + 6.0, 12.0) * self.pps))

    def x_of(self, t):
        return HEAD_W + t * self.pps

    def t_of(self, x):
        return max(0.0, (x - HEAD_W) / self.pps)

    def clip_rect(self, c):
        for tr, y, h in self.rows()[0]:
            if tr["id"] == c["track"]:
                return QRectF(self.x_of(c["start"]), y + 3, c["dur"] * self.pps, h - 6)
        return QRectF()

    def clip_at(self, p):
        for c in reversed(self.m["clips"]):
            if self.clip_rect(c).contains(p):
                return c
        return None

    def get(self, cid):
        return next((c for c in self.m["clips"] if c["id"] == cid), None)

    def set_pps(self, v):
        self.pps = max(2.0, min(400.0, float(v)))
        self._fit()
        self.update()
        self.on_zoom()

    def zoom(self, k):
        self.set_pps(self.pps * k)

    def fit_pps(self, width):
        """Pixels per second that show the whole timeline in `width` pixels."""
        return max(2.0, min(400.0, (width - HEAD_W - 24) / max(length(self.m, True) + 2.0, 6.0)))

    def snapshot(self):
        """Remembers the timeline so Ctrl+Z can go back (up to 40 steps)."""
        self.undo = getattr(self, "undo", [])
        self.undo.append(copy.deepcopy({k: self.m[k] for k in ("tracks", "clips", "next")}))
        del self.undo[:-40]

    def undo_last(self):
        if getattr(self, "undo", None):
            self.m.update(self.undo.pop())
            self.sel = None
            self.on_select(None)
            self.changed()
            return True
        return False

    def changed(self):
        self._fit()
        self.update()
        self.on_change()

    # --- painting
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), look.tc("#121110"))
        rows, bottom = self.rows()
        p.setPen(look.tc("#9aa0a8"))
        f = QFont()
        f.setPixelSize(10)
        p.setFont(f)
        step = next((k for k in (1, 2, 5, 10, 15, 30, 60, 120, 300, 600) if k * self.pps >= 46), 600)
        for s in range(0, int(self.width() / self.pps) + 2, step):
            x = self.x_of(s)
            p.drawLine(int(x), RULER_H - 8, int(x), RULER_H)
            p.drawText(int(x) + 3, RULER_H - 11, ("%ds" % s) if s < 60 or step < 60 else "%dm" % (s // 60) if s % 60 == 0 else "%dm%02d" % (s // 60, s % 60))
        for tr, y, h in rows:
            p.fillRect(QRectF(0, y, self.width(), h), look.tc("#1b1a17"))
            p.fillRect(QRectF(0, y, HEAD_W - 4, h), look.tc("#24211c"))
            p.setPen(look.tc("#eceef0"))
            p.drawText(QRectF(8, y + 2, 40, 16), Qt.AlignmentFlag.AlignLeft, tr["id"])
            for i, (key, lab) in enumerate((("ref", "Ref"), ("mask", "Mask"), ("mute", "Mute"))):
                r = self.switch_rect(y, i)
                on = bool(tr.get(key))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor({"ref": "#3f8a80", "mask": "#a8507a", "mute": "#8f7a3e"}[key]) if on else look.tc("#3a352b"))
                p.drawRoundedRect(r, 3, 3)
                p.setPen(look.tc("#ffffff" if on else "#9a9ea6"))
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, lab)
        for c in self.m["clips"]:
            r = self.clip_rect(c)
            if r.isNull():
                continue
            tr = track(self.m, c["track"]) or {}
            base = {"video": "#4a6a8a", "audio": "#5a8a4a"}.get(tr.get("kind"), "#555")
            if tr.get("ref"):
                base = "#3f8a80"
            if tr.get("mask"):
                base = "#a8507a"
            p.setBrush(look.tc(base))
            on = c["id"] in self.sels
            p.setPen(QPen(look.tc("#e8d28a" if c["id"] == self.sel else "#cdb675"), 2) if on else QPen(look.tc("#0d0d0c"), 1))
            p.drawRoundedRect(r, 3, 3)
            if on:
                p.fillRect(r.adjusted(1, 1, -1, -1), look.tc("#b39a55", 45))
            pm = getattr(self,"thumbs",{}).get((c["path"],round(c["in"],3)))
            if pm and r.width()>30 and r.height()>26:
                p.save()
                p.setClipRect(r.adjusted(2,20,-2,-2))
                h = int(r.height()-22)
                w = max(1, int(h*pm.width()/pm.height()))
                left = int(r.left())+2
                for x in range(left, int(r.right()), w):
                    if x+w >= _e.rect().left() and x <= _e.rect().right():
                        p.drawPixmap(x,int(r.top())+20,w,h,pm)
                p.restore()
            if r.width() > 26:
                p.save()
                p.setClipRect(r)
                p.setPen(look.tc("#ffffff"))
                p.drawText(r.adjusted(5, 2, -4, -2), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, "%s  %.1fs" % (c.get("name", ""), c["dur"]))
                p.restore()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 110))
            if c.get("fade_in", 0) > 0:
                w = min(r.width(), c["fade_in"] * self.pps)
                p.drawPolygon([QPointF(r.left(), r.top()), QPointF(r.left() + w, r.top()), QPointF(r.left(), r.bottom())])
            if c.get("fade_out", 0) > 0:
                w = min(r.width(), c["fade_out"] * self.pps)
                p.drawPolygon([QPointF(r.right(), r.top()), QPointF(r.right() - w, r.top()), QPointF(r.right(), r.bottom())])
        if not self.m["clips"]:
            p.setPen(look.tc("#6c7078"))
            p.drawText(QRectF(HEAD_W + 10, RULER_H, 520, 40), Qt.AlignmentFlag.AlignVCenter, "Drop video or audio files here, or press Add clip...")
        for c in self.m["clips"]:
            if c.get("seam"):
                r = self.clip_rect(c)
                if not r.isNull():
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(look.tc("#4fae6b"))
                    p.drawRect(QRectF(r.left() - 2, r.top(), 4, r.height()))
        x = self.x_of(self.t)
        p.setPen(QPen(look.tc("#b39a55"), 2))
        p.drawLine(int(x), 0, int(x), self.height())
        if self.band is not None:
            p.setPen(QPen(look.tc("#e8d28a"), 1, Qt.PenStyle.DashLine))
            p.setBrush(QColor(232, 210, 138, 40))
            p.drawRect(self.band)
        p.end()

    def switch_rect(self, y, i):
        return QRectF(8 + i * 38, y + 22, 34, 16)

    # --- the mouse
    def mousePressEvent(self, e):
        pt = e.position()
        if e.button() == Qt.MouseButton.RightButton:
            return self.context_menu(pt, e.globalPosition().toPoint())
        if pt.y() < RULER_H or pt.x() < HEAD_W and self.clip_at(pt) is None and not self._switch_hit(pt):
            if pt.x() >= HEAD_W:
                self.set_playhead(self.t_of(pt.x()))
                self.drag = ("head",)
            return
        if self._switch_hit(pt):
            return
        c = self.clip_at(pt)
        add = bool(e.modifiers() & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier))
        if c is None:
            base = set(self.sels) if add else set()
            if not add:
                self.sel = None
                self.on_select(None)
            self.set_playhead(self.t_of(pt.x()))
            self.drag = ("band", pt.x(), pt.y(), base)
            self.update()
            return
        if add:                                                  # Ctrl or Shift + click: pick or unpick this clip as well
            if c["id"] in self.sels:
                self.sels.discard(c["id"])
                if self._sel == c["id"]:
                    self._sel = next(iter(self.sels), None)
            else:
                self.sels.add(c["id"])
                self._sel = c["id"]
            self.on_select(self.get(self._sel) if self._sel is not None else None)
            self.update()
            return
        r = self.clip_rect(c)
        mode = "left" if pt.x() - r.left() < EDGE else "right" if r.right() - pt.x() < EDGE else "move"
        if c["id"] in self.sels and len(self.sels) > 1 and mode == "move":
            self._sel = c["id"]                                  # several are picked: drag them all together
        else:
            self.sel = c["id"]
        self.on_select(c)
        self.update()
        self.snapshot()
        self.drag = (mode, c["id"], pt.x(), pt.y(), dict(c), {k["id"]: k["start"] for k in self.picked()} if mode == "move" else {})

    def _switch_hit(self, pt):
        for tr, y, _h in self.rows()[0]:
            for i, key in enumerate(("ref", "mask", "mute")):
                if self.switch_rect(y, i).contains(pt):
                    self.snapshot()
                    tr[key] = not tr.get(key)
                    if key == "ref" and tr[key]:
                        tr["mask"] = False
                    if key == "mask" and tr[key]:
                        tr["ref"] = False
                    self.changed()
                    return True
        return False

    def mouseMoveEvent(self, e):
        pt = e.position()
        if not self.drag:
            self.tip_at(pt, e.globalPosition().toPoint())
            c = self.clip_at(pt)
            if c:
                r = self.clip_rect(c)
                self.setCursor(Qt.CursorShape.SizeHorCursor if (pt.x() - r.left() < EDGE or r.right() - pt.x() < EDGE) else Qt.CursorShape.OpenHandCursor)
            else:
                self.setCursor(Qt.CursorShape.ArrowCursor)
            return
        if self.drag[0] == "head":
            self.set_playhead(self.t_of(pt.x()))
            return
        if self.drag[0] == "band":
            _m, x0, y0, base = self.drag
            self.band = QRectF(QPointF(x0, y0), pt).normalized()
            hit = {k["id"] for k in self.m["clips"] if self.clip_rect(k).intersects(self.band)}
            self.sels = set(base) | hit
            if self._sel not in self.sels:
                self._sel = next(iter(self.sels), None)
            self.update()
            return
        mode, cid, x0, y0, orig, starts = self.drag
        c = self.get(cid)
        if c is None:
            return
        dt = (pt.x() - x0) / self.pps
        if mode == "move":
            c["start"] = max(0.0, self._snap(c, orig["start"] + dt))
            if abs(c["start"] - orig["start"]) > 0.04:
                c["seam"] = False                      # moving a clip breaks its seamless join (it becomes a plain cut)
            if len(starts) > 1:                        # the other picked clips keep their distance
                d = max(c["start"] - orig["start"], -min(starts.values()))
                c["start"] = orig["start"] + d
                for k in self.picked():
                    if k["id"] != cid and k["id"] in starts:
                        k["start"] = starts[k["id"]] + d
                        k["seam"] = False
            else:
                for tr, y, h in self.rows()[0]:
                    if y <= pt.y() < y + h and (track(self.m, c["track"]) or {}).get("kind") == tr["kind"]:
                        c["track"] = tr["id"]
        elif mode == "left":
            d = max(-orig["in"], min(orig["dur"] - MIN_DUR, dt))
            d = max(d, -orig["start"])
            c["start"], c["in"], c["dur"] = orig["start"] + d, orig["in"] + d, orig["dur"] - d
        else:
            c["dur"] = max(MIN_DUR, min(orig["src"] - orig["in"], orig["dur"] + dt))
        self.changed()

    def _snap(self, c, t):
        best = None
        for o in self.m["clips"]:
            if o["id"] == c["id"]:
                continue
            for edge in (o["start"], clip_end(o)):
                for cand in (edge, edge - c["dur"]):
                    if abs(cand - t) * self.pps < 8 and (best is None or abs(cand - t) < abs(best - t)):
                        best = cand
        if abs(t) * self.pps < 8:
            best = 0.0
        return t if best is None else best

    def mouseReleaseEvent(self, _e):
        was = self.drag
        self.drag = None
        if was and was[0] == "band":
            self.band = None
            self.on_select(self.get(self._sel) if self._sel is not None else None)
            self.update()
            return
        if was and was[0] != "head":
            getattr(self, "on_release", lambda: None)()

    def set_playhead_quiet(self, t):
        """Moves the playhead without telling the card (used while the card's own player is running)."""
        self.t = max(0.0, t)
        self.update()

    def toggle_play(self):
        """Space: plays the picture from the playhead (a frame about four times a second) and pauses again."""
        if getattr(self, "play_handler", None) is not None:
            return self.play_handler()
        if self._play.isActive():
            self._play.stop()
        elif self.t < length(self.m, False):
            self._play.start(250)
        return self._play.isActive()

    def _tick(self):
        if self.t + 0.25 >= length(self.m, False):
            self._play.stop()
        self.set_playhead(self.t + 0.25)

    def wheelEvent(self, e):
        dx = e.angleDelta().x()
        if dx or (e.modifiers() & Qt.KeyboardModifier.ShiftModifier):                  # a sideways wheel (or Shift + wheel) moves the playhead
            d = dx or e.angleDelta().y()
            self.set_playhead(max(0.0, self.t + (d / 120.0) * 0.5))
            e.accept()
            return
        if e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.zoom(1.15 if e.angleDelta().y() > 0 else 1 / 1.15)
            e.accept()
        else:
            e.ignore()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Z and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.undo_last()
        elif e.key() == Qt.Key.Key_D and e.modifiers() & Qt.KeyboardModifier.ControlModifier and self.sel is not None:
            self.duplicate_selected()
        elif e.key() == Qt.Key.Key_Space:
            self.toggle_play()
        elif e.key() == Qt.Key.Key_A and e.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self.select_all()
        elif e.key() == Qt.Key.Key_Escape:
            self.sel = None
            self.on_select(None)
            self.update()
        elif e.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace) and self.sels:
            self.delete_selected()
        elif e.key() == Qt.Key.Key_S and self.sel is not None:
            self.split_selected()
        elif e.key() in (Qt.Key.Key_Left, Qt.Key.Key_Right):
            self.set_playhead(max(0.0, self.t + (1 if e.key() == Qt.Key.Key_Right else -1) / float(self.m.get("fps", 24))))
        else:
            super().keyPressEvent(e)

    def select_all(self):
        self.sels = {c["id"] for c in self.m["clips"]}
        self._sel = next(iter(self.sels), None)
        self.on_select(self.get(self._sel) if self._sel is not None else None)
        self.update()

    def delete_selected(self):
        ids = list(self.sels)
        if not ids:
            return 0
        self.snapshot()
        self.m["clips"] = [x for x in self.m["clips"] if x["id"] not in ids]
        self.sel = None
        self.changed()
        getattr(self, "on_release", lambda: None)()
        return len(ids)

    def duplicate_selected(self):
        c = self.get(self.sel) if self.sel is not None else None
        if c is None:
            return
        self.snapshot()
        b = copy.deepcopy(c)
        b["id"] = self.m.get("next", 1)
        self.m["next"] = b["id"] + 1
        b["start"] = clip_end(c)
        self.m["clips"].append(b)
        self.sel = b["id"]
        self.on_select(b)
        self.changed()

    def context_menu(self, pt, gpos):
        from PySide6.QtWidgets import QMenu
        c = self.clip_at(pt)
        if c is None:
            return
        if c["id"] in self.sels and len(self.sels) > 1:
            mn = QMenu(self)
            a_del = mn.addAction("Delete the %d picked clips" % len(self.sels))
            a_all = mn.addAction("Pick all clips")
            pick = mn.exec(gpos)
            if pick is a_del:
                self.delete_selected()
            elif pick is a_all:
                self.select_all()
            return
        self.sel = c["id"]
        self.on_select(c)
        self.update()
        mn = QMenu(self)
        acts = {}
        if self.on_action and (track(self.m, c["track"]) or {}).get("kind") == "video":
            for label, n in (("Extend after this clip", 0), ("Prepend before this clip", 4), ("Bridge to the next clip", 1), ("Loop back to the first clip", 2)):
                acts[mn.addAction(label)] = n
            mn.addSeparator()
        a_split, a_dup, a_fade, a_del = (mn.addAction(t) for t in ("Split at the playhead", "Duplicate", "Remove the fades", "Delete"))
        pick = mn.exec(gpos)
        if pick in acts:
            self.on_action(acts[pick], c)
            return
        if pick is a_split:
            self.split_selected()
        elif pick is a_dup:
            self.duplicate_selected()
        elif pick is a_fade:
            self.snapshot()
            c["fade_in"] = c["fade_out"] = 0.0
            self.changed()
        elif pick is a_del:
            self.snapshot()
            remove_clip(self.m, c)
            self.sel = None
            self.changed()

    def tip_at(self, pt, gpos):
        from PySide6.QtWidgets import QToolTip
        for tr, y, _h in self.rows()[0]:
            for i, (key, text) in enumerate((("ref", "Ref: a reference track. Its clips guide new footage (Extend, Bridge, Generate) and are not in the finished video."),
                                             ("mask", "Mask: a mask track. White = the part Edit part redoes. Not in the finished video."),
                                             ("mute", "Mute: leave this track's sound out."))):
                if self.switch_rect(y, i).contains(pt):
                    QToolTip.showText(gpos, text, self)
                    return
        QToolTip.hideText()

    def set_playhead(self, t):
        self.t = max(0.0, t)
        self.update()
        self.on_playhead(self.t)

    def split_selected(self):
        c = self.get(self.sel) if self.sel is not None else None
        if c is None:
            return None
        self.snapshot()
        b = split_clip(self.m, c, self.t)
        if b is None:
            self.undo.pop()
        if b is not None:
            self.changed()
        return b


class TimelineDialog(QDialog):
    """The editor window: the tracks, a preview of the frame under the playhead, the fade boxes of the selected clip, and Render."""
    def __init__(self, parent, model, on_render=None):
        super().__init__(parent)
        self.setWindowTitle("Timeline")
        self.setStyleSheet(QSS)
        self.setAcceptDrops(True)
        self.resize(1180, 640)
        self.m = model
        self.on_render = on_render
        self.rendered = None
        v = QVBoxLayout(self)
        top = QHBoxLayout()
        self.prev = QLabel("")
        self.prev.setFixedSize(480, 270)
        self.prev.setStyleSheet(look.theme_qss("background:#0a0a09;color:#6c7078;border:1px solid #3a352b;border-radius:6px;"))
        self.prev.setAlignment(Qt.AlignmentFlag.AlignCenter)
        top.addWidget(self.prev)
        side = QVBoxLayout()
        self.info = QLabel("")
        self.info.setWordWrap(True)
        side.addWidget(self.info)
        self.fade_in, self.fade_out, self.vol = (QDoubleSpinBox() for _ in range(3))
        for sp, lab, hi, st in ((self.fade_in, "Fade in", 10.0, 0.25), (self.fade_out, "Fade out", 10.0, 0.25), (self.vol, "Volume", 2.0, 0.1)):
            sp.setRange(0.0, hi)
            sp.setSingleStep(st)
            sp.setDecimals(2)
            row = QHBoxLayout()
            row.addWidget(QLabel(lab))
            row.addWidget(sp)
            side.addLayout(row)
        self.fade_in.valueChanged.connect(lambda x: self._set("fade_in", x))
        self.fade_out.valueChanged.connect(lambda x: self._set("fade_out", x))
        self.vol.valueChanged.connect(lambda x: self._set("vol", x))
        side.addStretch(1)
        top.addLayout(side, 1)
        v.addLayout(top)
        bar = QHBoxLayout()
        self.view = TimelineView(model, self._changed)
        self.view.on_select = self._selected
        self.view.on_playhead = self._head
        for text, fn in (("+ Video track", lambda: self._add_track("video")), ("+ Audio track", lambda: self._add_track("audio")), ("Add clip...", self.add_clip_dialog),
                         ("Split at playhead (S)", lambda: self.view.split_selected()), ("Undo (Ctrl+Z)", lambda: self.view.undo_last()), ("Delete (Del)", lambda: self.view.keyPressEvent(_Key(Qt.Key.Key_Delete))), ("Zoom -", lambda: self.view.zoom(1 / 1.3)), ("Zoom +", lambda: self.view.zoom(1.3))):
            b = QPushButton(text)
            b.clicked.connect(fn)
            bar.addWidget(b)
        bar.addStretch(1)
        v.addLayout(bar)
        sc = QScrollArea()
        sc.setWidget(self.view)
        sc.setWidgetResizable(False)
        v.addWidget(sc, 1)
        end = QHBoxLayout()
        self.status = QLabel("")
        end.addWidget(self.status, 1)
        self.help = QLabel("Click the ruler to move the playhead. Drag a clip to move it, drag its edges to trim. Right-click a clip for more. Ctrl+wheel zooms.")
        self.help.setStyleSheet("color:#6c7078;font-size:11px;")
        v.addWidget(self.help)
        cancel, save, render = QPushButton("Cancel"), QPushButton("Save"), QPushButton("Render the video")
        render.setStyleSheet(look.theme_qss("QPushButton{background:#b39a55;color:#121110;border:none;font-weight:600;} QPushButton:hover{background:#cdb675;}"))
        render.setStyleSheet(look.theme_qss("QPushButton{background:#b39a55;color:#121110;border:none;font-weight:600;} QPushButton:hover{background:#cdb675;}"))
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self.accept)
        render.clicked.connect(self.render_now)
        for b in (cancel, save, render):
            end.addWidget(b)
        v.addLayout(end)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._show_frame)
        self._changed()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if u.isLocalFile():
                self.view.snapshot()
                self.add_path(u.toLocalFile())

    def _add_track(self, kind):
        add_track(self.m, kind)
        self.view.changed()

    def add_clip_dialog(self):
        import node_vedit
        paths, _ = QFileDialog.getOpenFileNames(self, "Add clips", "", "Video and audio (*.mp4 *.mov *.mkv *.webm *.mp3 *.wav *.m4a)")
        for pth in paths:
            self.view.snapshot()
            self.add_path(pth)

    def add_path(self, pth, tid=None):
        import node_vedit
        secs = float(node_vedit._clip_info(pth)[0] or 0)
        if secs <= 0:
            self.status.setText("Could not read %s." % os.path.basename(pth))
            return None
        kind = "audio" if pth.lower().endswith((".mp3", ".wav", ".m4a", ".aac", ".flac")) else "video"
        tid = tid or next((t["id"] for t in self.m["tracks"] if t["kind"] == kind and not t.get("ref") and not t.get("mask")), None) or add_track(self.m, kind)
        start = max([clip_end(c) for c in clips_on(self.m, tid)] + [0.0])
        c = add_clip(self.m, tid, pth, secs, start=start)
        self.view.changed()
        self.view.set_playhead(start)
        return c

    def _set(self, key, val):
        c = self.view.get(self.view.sel) if self.view.sel is not None else None
        if c is not None:
            c[key] = float(val)
            self.view.update()

    def _selected(self, c):
        for sp, key in ((self.fade_in, "fade_in"), (self.fade_out, "fade_out"), (self.vol, "vol")):
            sp.blockSignals(True)
            sp.setValue(float(c.get(key, 1.0 if key == "vol" else 0.0)) if c else 0.0)
            sp.blockSignals(False)
        self.info.setText("%s\nstarts %.2fs, plays %.2fs of %.2fs" % (c["name"], c["start"], c["dur"], c["src"]) if c else "Click a clip. Drag it to move it, drag its edges to trim, press S to split at the playhead.")

    def _changed(self):
        self.status.setText("%.1f s on the video tracks" % length(self.m))
        self._selected(self.view.get(self.view.sel) if self.view.sel is not None else None)

    def _head(self, t):
        self._timer.start(120)

    def _show_frame(self):
        out = os.path.join(tempfile.gettempdir(), "rs_tl_preview.png")
        if os.path.exists(out):
            try:
                os.remove(out)
            except OSError:
                pass
        if frame_at(self.m, self.view.t, out):
            self.prev.setPixmap(QPixmap(out).scaled(self.prev.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            self.prev.setText("nothing at %.1fs" % self.view.t)

    def render_now(self):
        try:
            out = self.on_render(self.m) if self.on_render else None
        except Exception as ex:
            self.status.setText("Could not render: %s" % str(ex)[:200])
            return
        self.rendered = out
        self.accept()


class _Key:
    def __init__(self, k):
        self._k = k

    def key(self):
        return self._k
