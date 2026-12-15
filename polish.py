"""Shared polish for every card: a quiet progress bar under the status line, plain-language messages instead of technical errors, gentle fades,
helpful empty cards (hint + example button) and a small "finished" notification for long runs."""
import re
import look
import time

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, Qt, QTimer, QVariantAnimation
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QApplication, QLabel

GOLD = "#b39a55"

# ------------------------------------------------------------------ plain messages
_PLAIN = [
    (r"out of memory|CUDA error|OOM\b|cudaMalloc|Allocation on device|not enough memory",
     "The graphics card ran out of memory. Close other programs that use it, or pick a smaller size or a lighter model, then try again."),
    (r"WinError 10061|actively refused|Connection refused|Max retries exceeded|Failed to establish|NewConnectionError|RemoteDisconnected|Connection aborted|Connection reset",
     "The engine did not answer. Press Stop and try again: it restarts itself. If it keeps happening, close and open the program."),
    (r"getaddrinfo|Name or service not known|Temporary failure in name resolution|No address associated|SSLError|CERTIFICATE_VERIFY",
     "Could not reach the internet. Check your connection and try again."),
    (r"timed out|Timeout|TimeoutError|ReadTimeout",
     "That took too long and was stopped. Try again, or try a smaller size or a shorter clip."),
    (r"\b401\b|Unauthorized|invalid api key|Invalid API key|unauthenticated",
     "Your Comfy account key was not accepted. Check it under Cloud account."),
    (r"\b402\b|insufficient (credits|funds|balance)|not enough credits|out of credits|Payment Required",
     "Your Comfy account is out of credits. Add credits, then try again."),
    (r"\b429\b|rate limit|Too Many Requests|too many requests",
     "The service is busy right now. Wait a minute and try again."),
    (r"\b50[0234]\b|Internal Server Error|Bad Gateway|Service Unavailable|Gateway Time-?out",
     "The service had a problem on its side. Try again in a moment."),
    (r"No space left|Errno 28|not enough space on the disk",
     "The disk is full. Free some space and try again."),
    (r"PermissionError|Errno 13|Access is denied|WinError 5\b",
     "The program was not allowed to use a file or folder. Close any program that is using it, or choose another folder."),
    (r"FileNotFoundError|Errno 2\b|No such file or directory|cannot find the (file|path)",
     "A file was not found. It may have been moved or deleted: connect it again."),
    (r"ffmpeg.*(not found|missing)|No such file.*ffmpeg",
     "The video tool (ffmpeg) is missing from this install. Reinstall the program."),
    (r"Invalid data found|moov atom not found|could not find codec parameters|Invalid argument",
     "That video or picture file could not be read. Try another file."),
    (r"Visual Enhancer gave no result|VE_CLI",
     "The neural enhancer could not do that job. It needs an NVIDIA RTX card with an up-to-date driver. Right-click here to copy what it said, or try another mode."),
    (r"Visual Enhancer is not on this computer",
     "The neural enhancer is not installed yet. Press Enhance again and say yes to the one-time download."),
    (r"Could not reach the Comfy cloud|Balance not available",
     "The Comfy cloud did not answer. Check your internet and your Comfy key under Cloud account, then try again."),
    (r"NoneType|has no attribute|object is not|unexpected keyword|positional argument|list index out of range|KeyError|not subscriptable",
     "The program hit an unexpected problem inside this step. Try again; if it repeats, right-click here, choose Send a report and the details go with it."),
]
REPORT_HOOK = None          # set by the program: a function that opens "Send a report" (right-click on an error)
_TECH = re.compile(r"Traceback|Exception|Errno|WinError|HTTPError|HTTPSConnectionPool|urllib3|requests\.|ComfyError|KeyError|ValueError|TypeError|AttributeError|"
                   r"IndexError|RuntimeError|OSError|\bHTTP \d{3}\b|status[ _]code|JSONDecodeError|subprocess|returned non-zero|\{.*\}", re.I)


def plain(text):
    """(text to show, original or ''). Only messages that look technical are rewritten; sentences written for people are left alone."""
    t = str(text or "")
    if not t or not (_TECH.search(t) or t.lower().startswith("error")):
        return t, ""
    for rx, msg in _PLAIN:
        if re.search(rx, t, re.I):
            return msg, t
    if t.lower().startswith("error") or _TECH.search(t):
        core = re.sub(r"^\s*error:?\s*", "", t, flags=re.I).strip()
        core = re.split(r"[\n\r]", core)[0]
        if len(core) > 110 or _TECH.search(core):
            return "Something went wrong and the step could not finish. Try again. If it keeps happening, right-click here: Copy details, or Send a report.", t
        return "Something went wrong: " + core, t
    return t, ""


# ------------------------------------------------------------------ status line with a quiet progress bar
class StatusLine(QLabel):
    """A normal label (setText, setToolTip, ... work as before) with a thin progress line on top. 'step 4 of 20' and '45%' in the text drive the line;
    while a card works without a number, a soft light sweeps along instead. Technical errors are turned into plain sentences (the original is in the tooltip)."""

    def __init__(self, text=""):
        super().__init__("")
        self._frac, self._shown, self._active, self._orig, self._tip = None, 0.0, False, "", ""
        self._fade, self._sweep = 0.0, 0.0
        self._timer = QTimer(self)
        self._timer.setInterval(40)
        self._timer.timeout.connect(self._tick)
        self.setContentsMargins(0, 3, 0, 0)
        if text:
            self.setText(text)

    # text -> bar
    _STEP = re.compile(r"\bstep\s+(\d+)\s+of\s+(\d+)", re.I)
    _PCT = re.compile(r"(?<![\d.])(\d{1,3})\s?%")

    def setText(self, t):
        t = "" if t is None else str(t)
        shown, orig = plain(t)
        m = self._STEP.search(shown)
        frac = None
        if m and int(m.group(2)) > 0:
            frac = min(1.0, int(m.group(1)) / float(m.group(2)))
            shown = re.sub(r" {3,}", "  ", re.sub(r"\s*step\s+\d+\s+of\s+\d+\s*", "  ", shown, flags=re.I)).strip()    # the bar says it; the words stay short
        else:
            m = self._PCT.search(shown)
            if m and self._active:
                frac = min(1.0, int(m.group(1)) / 100.0)
        self._frac = frac if self._active else None
        self._orig = orig
        if self._active and shown.strip():
            self._note_stage(shown)
        super().setText(shown)
        super().setToolTip(self._compose_tip())
        if self._active or self._fade > 0:
            self._start()

    # the named stages of a run, with how long each took (a stage is a new kind of message; counters and seconds do not make a new one)
    stage_cb = None

    def _note_stage(self, shown):
        key = re.sub(r"[\d:.,%]+|\bsteps?\b|\bof\b|\bso far\b|\bs\b|\.\.\.", " ", shown.lower())
        key = " ".join(key.split())[:40]
        st = self.__dict__.setdefault("_stages", [])
        if st and st[-1][2] == key:
            return
        now = time.time()
        if st:
            st[-1][1] = now
        st.append([shown.strip()[:70], None, key, now])
        if self.stage_cb:
            try:
                self.stage_cb(shown.strip()[:70], len(st))
            except Exception:
                pass

    def stage_history(self):
        """[(name, seconds)] of the run so far; the last one is still running."""
        out = []
        now = time.time()
        for nm, end, _k, t0 in self.__dict__.get("_stages", []):
            out.append((nm, (end or now) - t0))
        return out

    def setToolTip(self, t):
        self._tip = str(t or "")
        super().setToolTip(self._compose_tip())

    def contextMenuEvent(self, e):
        from PySide6.QtWidgets import QMenu
        m = QMenu(self)
        full = self._orig or self.text()
        m.addAction("Copy details", lambda: QApplication.clipboard().setText(full))
        if self._orig and REPORT_HOOK:
            m.addAction("Send a report...", lambda: REPORT_HOOK(full))
        m.exec(e.globalPos())

    def _compose_tip(self):
        if self._orig:
            return (self._tip + "\n\n" if self._tip and self._tip != self._orig else "") + "Details: " + self._orig[:800]
        return self._tip

    def set_active(self, on):
        """True while the card works (shows the bar); False when it is done (the bar finishes and fades out)."""
        on = bool(on)
        if on == self._active:
            return
        self._active = on
        if on:
            self._stages = []
        if on:
            self._frac, self._shown = None, 0.0
        else:
            self._frac = 1.0 if self._frac is not None else None
        self._start()

    def _start(self):
        if not self._timer.isActive():
            self._timer.start()

    def _tick(self):
        if self._active:
            self._fade = min(1.0, self._fade + 0.12)
            if self._frac is not None:
                self._shown += (self._frac - self._shown) * 0.2
            else:
                self._sweep = (self._sweep + 0.02) % 1.0
        else:
            if self._frac is not None:
                self._shown += (1.0 - self._shown) * 0.35
            self._fade = max(0.0, self._fade - 0.08)
            if self._fade <= 0:
                self._timer.stop()
        self.update()

    def paintEvent(self, e):
        super().paintEvent(e)
        if self._fade <= 0:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = float(self.width()), 2.0
        p.setOpacity(self._fade)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(128, 128, 128, 55))
        p.drawRoundedRect(QRectF(0, 0, w, h), 1, 1)
        p.setBrush(look.tc(GOLD))
        if self._frac is not None or not self._active:
            p.drawRoundedRect(QRectF(0, 0, max(2.0, w * min(1.0, self._shown)), h), 1, 1)
        else:
            seg = w * 0.28
            x = -seg + (w + seg) * self._sweep
            p.setClipRect(QRectF(0, 0, w, h))
            p.drawRoundedRect(QRectF(x, 0, seg, h), 1, 1)
        p.end()


# ------------------------------------------------------------------ gentle motion
def fade_in(item, ms=240):
    """A card or result that arrives fades in instead of popping."""
    try:
        a = QVariantAnimation(item.scene() if hasattr(item, "scene") and item.scene() else None)
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.setDuration(ms)
        a.setEasingCurve(QEasingCurve.Type.OutCubic)
        a.valueChanged.connect(lambda v, it=item: it.setOpacity(float(v)))
        a.finished.connect(lambda it=item: it.setOpacity(1.0))
        item.setOpacity(0.0)
        item._fade_anim = a
        a.start()
    except Exception:
        try:
            item.setOpacity(1.0)
        except Exception:
            pass


def reveal(node, ms=320):
    """The picture of a card fades in over the card colour when a new result is shown."""
    try:
        a = QVariantAnimation()
        a.setStartValue(0.0)
        a.setEndValue(1.0)
        a.setDuration(ms)
        a.setEasingCurve(QEasingCurve.Type.OutCubic)

        def step(v, n=node):
            n._rev = float(v)
            n.update()
        a.valueChanged.connect(step)
        a.finished.connect(lambda n=node: (setattr(n, "_rev", 1.0), n.update()))
        node._rev = 0.0
        node._rev_anim = a
        a.start()
    except Exception:
        node._rev = 1.0


# ------------------------------------------------------------------ empty cards
SAMPLES = {
    "gen": "A modern two-storey house with a timber deck and a green lawn, late afternoon sun, clear sky, photographed from the street",
    "video": "The camera slowly pushes in toward the front of the house while the leaves of the trees move gently in the wind",
}


def paint_empty(p, ir, c, node):
    """What a card shows before it has a result: a dotted outline, a small picture, a short hint and (when there is an example) a button for it."""
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    col = QColor(c["sub"])
    edge = QColor(col)
    edge.setAlpha(70)
    inner = ir.adjusted(14, 14, -14, -14)
    pen = QPen(edge, 1, Qt.PenStyle.DashLine)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(inner, 10, 10)
    cx, cy = inner.center().x(), inner.center().y()
    sample = node.sample_text() if hasattr(node, "sample_text") else ""
    lift = 22 if sample else 8
    ic = QColor(col)
    ic.setAlpha(150)
    p.setPen(QPen(ic, 1.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    iy = cy - lift - 30
    if getattr(node, "is_video", False):
        p.drawRoundedRect(QRectF(cx - 18, iy - 12, 36, 24), 5, 5)
        tri = QPainterPath()
        tri.moveTo(cx - 4, iy - 6)
        tri.lineTo(cx - 4, iy + 6)
        tri.lineTo(cx + 7, iy)
        tri.closeSubpath()
        p.drawPath(tri)
    else:
        p.drawRoundedRect(QRectF(cx - 18, iy - 13, 36, 26), 5, 5)
        m = QPainterPath()
        m.moveTo(cx - 15, iy + 9)
        m.lineTo(cx - 6, iy - 2)
        m.lineTo(cx, iy + 4)
        m.lineTo(cx + 6, iy - 3)
        m.lineTo(cx + 15, iy + 9)
        p.drawPath(m)
        p.drawEllipse(QPointF(cx + 8, iy - 6), 2.4, 2.4)
    f = p.font()
    f.setPixelSize(12)
    f.setBold(False)
    p.setFont(f)
    p.setPen(col)
    tr = QRectF(inner.x() + 12, iy + 22, inner.width() - 24, 44)
    p.drawText(tr, int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop | Qt.TextFlag.TextWordWrap), node.empty_text())
    node._sample_rect = None
    if sample:
        label = "Try an example"
        f2 = p.font()
        f2.setBold(True)
        p.setFont(f2)
        bw = p.fontMetrics().horizontalAdvance(label) + 28
        br = QRectF(cx - bw / 2, tr.bottom() + 6, bw, 26)
        hov = bool(getattr(node, "_sample_hover", False))
        p.setPen(QPen(look.tc(GOLD), 1))
        p.setBrush(QColor(179, 154, 85, 60 if hov else 28))
        p.drawRoundedRect(br, 13, 13)
        p.setPen(look.tc(GOLD))
        p.drawText(br, Qt.AlignmentFlag.AlignCenter, label)
        node._sample_rect = br
    p.restore()


# ------------------------------------------------------------------ finished notification
_TRAY = [None]


def notify_done(window, title, text, took_s):
    """A soft sound and a small pop-up when a long run finishes (only when it took a while, and not when the program is in front)."""
    try:
        if took_s < 45:
            return
        app = QApplication.instance()
        if app is None or app.applicationState() == Qt.ApplicationState.ApplicationActive and window is not None and window.isActiveWindow():
            return
        app.beep()
        from PySide6.QtWidgets import QSystemTrayIcon
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return
        if _TRAY[0] is None:
            t = QSystemTrayIcon(window.windowIcon() if window is not None else app.windowIcon(), app)
            t.show()
            _TRAY[0] = t
        _TRAY[0].showMessage(title, text, QSystemTrayIcon.MessageIcon.Information, 6000)
    except Exception:
        pass


def heading(text):
    """A small grey section heading for a card (CLIP, MODEL OPTIONS ...)."""
    lb = QLabel(text.upper())
    lb.setObjectName("cardHead")
    lb.setFixedHeight(11)
    lb.setStyleSheet("color:#80868f;font-size:9px;font-weight:600;letter-spacing:1.4px;padding:0;margin:0;")
    return lb


# ------------------------------------------------------------------ tidy file names
_RESERVED = set()
_LABELS = {"video": "Video", "trim": "Trim", "split_a": "Split A", "split_b": "Split B", "combined": "Combined", "upscaled": "Upscaled",
           "timeline": "Timeline", "calm": "Calm", "finished": "Finished"}


def clean_label(label, default="Result"):
    s = re.sub(r"[^\w .\-]", " ", str(label or ""), flags=re.UNICODE).replace("_", " ")
    s = re.sub(r"\s+", " ", s).strip(" .-")[:40].strip(" .-")
    return s or default


def tidy_path(folder, label, ext):
    """'<what> <date> v03.png': what made it, the day, and a version number that counts up for that day (instead of a long number of digits)."""
    import os
    label = clean_label(_LABELS.get(str(label), label))
    day = time.strftime("%Y-%m-%d")
    head = "%s %s v" % (label, day)
    best = 0
    try:
        for f in os.listdir(folder):
            if f.startswith(head):
                m = re.match(r"(\d+)", f[len(head):])
                if m:
                    best = max(best, int(m.group(1)))
    except OSError:
        pass
    n = best + 1
    while True:
        p = os.path.join(folder, "%s%02d%s" % (head, n, ext))
        if p not in _RESERVED and not os.path.exists(p):
            _RESERVED.add(p)
            if len(_RESERVED) > 400:
                _RESERVED.clear()
            return p
        n += 1
