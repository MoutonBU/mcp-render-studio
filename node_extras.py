"""Quality-of-life extras for the node canvas: backups with restore, saved chains, batch runs, before/after compare,
a quality check, a client sheet, a credit limit and project total, and the engine health light with a self-check.
Everything here hangs on NodeCanvas (a "More" button on the left bar and entries in the right-click menu)."""
import glob
import json
import os
import shutil
import sys
import time

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QInputDialog, QLabel, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QHBoxLayout, QToolButton)

import cloud_client
import node_canvas as NC
from node_canvas import GenNode, ImageNode, Node, NodeCanvas, _Work

BACKUP_EVERY = 60            # seconds between rolling copies of the workspace
BACKUP_KEEP = 12
DEFAULT_LIMIT = 10.0         # credits: a single run above this asks first


def _dir(c, name):
    d = os.path.join(os.path.dirname(c.store), name)
    os.makedirs(d, exist_ok=True)
    return d


def _say(c, text, ms=0):
    try:
        c.win.statusBar().showMessage(text, ms)
    except Exception:
        pass


def _settings():
    import mot_studio_render as M
    return M


# ---------------------------------------------------------------- backups
def backups(c):
    return sorted(glob.glob(os.path.join(_dir(c, "backups"), "workspace_*.json")), reverse=True)


def make_backup(c, force=False):
    """A dated copy of the saved workspace, at most one a minute, the newest few kept."""
    if not force and time.time() - getattr(c, "_last_backup", 0) < BACKUP_EVERY:
        return None
    if not os.path.exists(c.store) or not c.nodes:
        return None
    c._last_backup = time.time()
    dst = os.path.join(_dir(c, "backups"), "workspace_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
    try:
        shutil.copyfile(c.store, dst)
        for old in backups(c)[BACKUP_KEEP:]:
            os.remove(old)
        return dst
    except OSError:
        return None


def restore_backup(c, path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        QMessageBox.warning(c, "Restore", "That copy could not be read.")
        return
    make_backup(c, True)                                   # what is on the board now stays recoverable
    c._restore(data)


# ---------------------------------------------------------------- saved chains
_DROP = ("history", "hi", "used", "took")


def chains(c):
    return sorted(glob.glob(os.path.join(_dir(c, "chains"), "*.json")))


def save_chain(c, name=None):
    sel = [n for n in c.scene().selectedItems() if isinstance(n, Node)]
    if not sel:
        c.win.toast("Select the cards you want to keep first (drag a box around them).")
        return None
    if not name:
        name, ok = QInputDialog.getText(c, "Save chain", "Name for this chain:")
        if not ok or not name.strip():
            return None
    ids = {n.nid for n in sel}
    nodes = [{k: v for k, v in dict(n.to_json(), kind=n.kind, **({"sz": [n.w, n.h]} if n.user_size else {})).items() if k not in _DROP} for n in sel]
    wires = [[w.src.nid, w.dst.nid] for w in c.wires if w.src.nid in ids and w.dst.nid in ids]
    safe = "".join(ch for ch in name.strip() if ch.isalnum() or ch in " ._-") or "chain"
    path = os.path.join(_dir(c, "chains"), safe + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"name": name.strip(), "nodes": nodes, "wires": wires}, f)
    return path


def load_chain(c, path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    nodes = data.get("nodes", [])
    if not nodes:
        return []
    cx = sum(d.get("x", 0) for d in nodes) / len(nodes)
    cy = sum(d.get("y", 0) for d in nodes) / len(nodes)
    mid = c._view_center()
    by, made = {}, []
    c._loading = True
    try:
        for d in nodes:
            d = dict(d)
            n = c._make(d, QPointF(mid.x() + d.get("x", 0) - cx, mid.y() + d.get("y", 0) - cy), None)
            if n:
                by[d["id"]] = n
                made.append(n)
    finally:
        c._loading = False
    for a, b in data.get("wires", []):
        if a in by and b in by:
            c.connect_nodes(by[a], by[b])
    c.scene().clearSelection()
    for n in made:
        n.setSelected(True)
    c.touch()
    return made


# ---------------------------------------------------------------- batch run
def batch_run(c, source=None, files=None):
    """Runs everything after one picture card once for every picture in a list. Results pile up on the cards' own result strips."""
    src = source
    if src is None:
        sel = [n for n in c.scene().selectedItems() if isinstance(n, ImageNode)]
        if len(sel) != 1:
            c.win.toast("Select the one picture card the chain starts from, then choose Batch run again.")
            return False
        src = sel[0]
    if files is None:
        files, _ = QFileDialog.getOpenFileNames(c, "Pictures to run through this chain", os.path.expanduser("~"), "Pictures (*.png *.jpg *.jpeg *.webp *.bmp)")
    files = [f for f in (files or []) if os.path.exists(f)]
    if not files:
        return False
    tot, unk = c.workflow_cost()
    c._batch = dict(src=src, files=list(files), n=len(files), orig=src.path)
    c._batch_t = QTimer(c)
    c._batch_t.timeout.connect(lambda: _batch_tick(c))
    c._batch_t.start(600)
    c._batch["state"] = "next"
    return True


def _batch_tick(c):
    b = getattr(c, "_batch", None)
    if not b:
        c._batch_t.stop()
        return
    if any(getattr(n, "busy", False) for n in c.nodes) or c._chain:
        return
    if b["state"] == "ran" and (c._stopped or any(getattr(n, "status", None) is not None and "missing" in n.status.text().lower() for n in c._downstream(b["src"]))):
        b["files"] = []
    if not b["files"]:
        c._batch_t.stop()
        c._batch = None
        _say(c, "Batch finished.", 6000)
        return
    f = b["files"].pop(0)
    b["src"].set_picture(f)
    b["src"].title = os.path.splitext(os.path.basename(f))[0]
    b["src"].update()
    b["state"] = "ran"
    _run_after(c, b["src"])


def _run_after(c, src):
    c._stopped = False
    c._chain = c._order([d for d in c._downstream(src) if isinstance(d, GenNode)])
    c._chain_next()


# ---------------------------------------------------------------- compare slider
class CompareDialog(QDialog):
    """Before / after slider. Drag the divider (or use the arrow keys); wheel zooms, right-drag pans, double-click resets.
    Buttons: swap sides, flip between the two pictures, horizontal or vertical divider, save the comparison as a picture."""

    def __init__(self, a, b, la="Before", lb="After", parent=None):
        super().__init__(parent)
        self.setWindowTitle("Compare: drag the divider")
        self.a, self.b, self.la, self.lb, self.t = QPixmap(a), QPixmap(b), la, lb, 0.5
        self.vertical, self.flip, self.zoom, self.pan, self._drag = False, None, 1.0, QPointF(0, 0), None
        self.resize(1100, 760)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 10, 16, 12)
        v.addStretch(1)
        row = QHBoxLayout()
        v.addLayout(row)
        for txt, tip, fn in (("Swap sides", "S", self.swap), ("Show one picture at a time  (F)", "F", self.flip_toggle), ("Divider: left-right / up-down", "V", self.toggle_dir),
                             ("Reset zoom", "Double-click", self.reset_view), ("Save comparison picture...", "", self.save_pic)):
            b_ = QPushButton(txt)
            b_.setToolTip(tip)
            b_.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b_.clicked.connect(lambda _=False, f=fn: f())
            row.addWidget(b_)
        row.addStretch(1)
        x = QPushButton("Close")
        x.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        x.clicked.connect(self.close)
        row.addWidget(x)

    # ---- state
    def swap(self):
        self.a, self.b, self.la, self.lb = self.b, self.a, self.lb, self.la
        self.update()

    def flip_toggle(self):
        """Normal slider -> only the first picture -> only the second -> slider again."""
        self.flip = 0 if self.flip is None else (1 if self.flip == 0 else None)
        self.update()

    def toggle_dir(self):
        self.vertical = not self.vertical
        self.update()

    def reset_view(self):
        self.zoom, self.pan = 1.0, QPointF(0, 0)
        self.update()

    # ---- geometry
    def _area(self):
        return QRectF(self.rect().adjusted(16, 16, -16, -64))

    def _fit(self):
        r = self._area()
        s = min(r.width() / max(1, self.b.width()), r.height() / max(1, self.b.height()))
        w, h = self.b.width() * s * self.zoom, self.b.height() * s * self.zoom
        return QRectF(r.center().x() - w / 2 + self.pan.x(), r.center().y() - h / 2 + self.pan.y(), w, h)

    def _divider(self, r):
        return (r.left() + r.width() * self.t) if not self.vertical else (r.top() + r.height() * self.t)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.fillRect(self.rect(), QColor("#16171a"))
        area = self._area()
        r = self._fit()
        p.setClipRect(area)
        p.drawPixmap(r, self.b, QRectF(self.b.rect()))
        d = self._divider(r)
        if self.flip is not None:
            if self.flip == 0:
                p.drawPixmap(r, self.a, QRectF(self.a.rect()))
        else:
            p.save()
            p.setClipRect(QRectF(r.left(), r.top(), d - r.left(), r.height()) if not self.vertical else QRectF(r.left(), r.top(), r.width(), d - r.top()), Qt.ClipOperation.IntersectClip)
            p.drawPixmap(r, self.a, QRectF(self.a.rect()))
            p.restore()
            p.setPen(QPen(QColor("#e0cf94"), 2))
            if not self.vertical:
                p.drawLine(int(d), int(max(r.top(), area.top())), int(d), int(min(r.bottom(), area.bottom())))
                cy = max(area.top(), min(area.bottom(), r.center().y()))
                p.setBrush(QColor("#e0cf94"))
                p.drawEllipse(QPointF(d, cy), 9, 9)
            else:
                p.drawLine(int(max(r.left(), area.left())), int(d), int(min(r.right(), area.right())), int(d))
                cx = max(area.left(), min(area.right(), r.center().x()))
                p.setBrush(QColor("#e0cf94"))
                p.drawEllipse(QPointF(cx, d), 9, 9)
        f = QFont(p.font())
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#ffffff"))
        la, lb = (self.la, self.lb) if self.flip is None else ((self.la, "") if self.flip == 0 else ("", self.lb))
        if la:
            p.drawText(int(max(r.left(), area.left())) + 8, int(max(r.top(), area.top())) + 20, la)
        if lb and not self.vertical:
            p.drawText(int(min(r.right(), area.right())) - 8 - p.fontMetrics().horizontalAdvance(lb), int(max(r.top(), area.top())) + 20, lb)
        elif lb:
            p.drawText(int(max(r.left(), area.left())) + 8, int(min(r.bottom(), area.bottom())) - 10, lb)
        p.setClipping(False)
        p.setPen(QColor("#8a8f98"))
        p.drawText(int(area.left()), int(area.bottom()) + 22, "Drag the divider (or arrow keys) \u00b7 wheel zooms \u00b7 right-drag pans \u00b7 S swap \u00b7 F flip \u00b7 V direction")

    # ---- input
    def _set(self, pt):
        r = self._fit()
        x = (pt.x() - r.left()) / max(1.0, r.width()) if not self.vertical else (pt.y() - r.top()) / max(1.0, r.height())
        self.t = min(1.0, max(0.0, x))
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._set(e.position())
        elif e.button() in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton):
            self._drag = e.position()

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.MouseButton.LeftButton:
            self._set(e.position())
        elif self._drag is not None:
            self.pan += e.position() - self._drag
            self._drag = e.position()
            self.update()

    def mouseReleaseEvent(self, e):
        self._drag = None

    def mouseDoubleClickEvent(self, e):
        self.reset_view()

    def wheelEvent(self, e):
        dy = e.angleDelta().y() or e.pixelDelta().y()
        if not dy:
            return
        old = self.zoom
        self.zoom = min(8.0, max(1.0, self.zoom * (1.0015 ** dy)))
        c = self._area().center()
        k = self.zoom / old
        m = e.position() - c
        self.pan = QPointF((self.pan.x() - m.x()) * k + m.x(), (self.pan.y() - m.y()) * k + m.y()) if self.zoom > 1.0 else QPointF(0, 0)
        self.update()

    def keyPressEvent(self, e):
        k = e.key()
        if k in (Qt.Key.Key_Left, Qt.Key.Key_Up):
            self.t = max(0.0, self.t - 0.02)
        elif k in (Qt.Key.Key_Right, Qt.Key.Key_Down):
            self.t = min(1.0, self.t + 0.02)
        elif k == Qt.Key.Key_Home:
            self.t = 0.5
        elif k == Qt.Key.Key_S:
            self.swap()
        elif k == Qt.Key.Key_F:
            self.flip_toggle()
        elif k == Qt.Key.Key_V:
            self.toggle_dir()
        else:
            super().keyPressEvent(e)
            return
        self.update()

    # ---- save
    def save_pic(self):
        """The comparison at the full size of the second picture, with the divider and the labels, as a PNG or JPG."""
        path, _ = QFileDialog.getSaveFileName(self, "Save comparison", os.path.join(os.path.expanduser("~"), "comparison.png"), "Picture (*.png *.jpg)")
        if not path:
            return
        W, H = self.b.width(), self.b.height()
        img = QImage(W, H, QImage.Format.Format_RGB32)
        p = QPainter(img)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        r = QRectF(0, 0, W, H)
        p.drawPixmap(r, self.b, QRectF(self.b.rect()))
        d = W * self.t if not self.vertical else H * self.t
        p.save()
        p.setClipRect(QRectF(0, 0, d, H) if not self.vertical else QRectF(0, 0, W, d))
        p.drawPixmap(r, self.a, QRectF(self.a.rect()))
        p.restore()
        lw = max(3, W // 500)
        p.setPen(QPen(QColor("#ffffff"), lw))
        p.drawLine(int(d), 0, int(d), H) if not self.vertical else p.drawLine(0, int(d), W, int(d))
        f = QFont("Segoe UI")
        f.setBold(True)
        f.setPixelSize(max(18, W // 60))
        p.setFont(f)
        pad = max(14, W // 120)
        for txt, right in ((self.la, False), (self.lb, True)):
            tw = p.fontMetrics().horizontalAdvance(txt) + 24
            x0 = (W - tw - pad) if right else pad
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 150))
            p.drawRoundedRect(QRectF(x0, pad, tw, p.fontMetrics().height() + 12), 8, 8)
            p.setPen(QColor("#ffffff"))
            p.drawText(QRectF(x0, pad, tw, p.fontMetrics().height() + 12), Qt.AlignmentFlag.AlignCenter, txt)
        p.end()
        img.save(path)


def compare_pair(c, n):
    """The two pictures to compare for a card: its input picture and its own result, or two selected picture cards."""
    sel = [x for x in c.scene().selectedItems() if isinstance(x, Node) and x.path and not x.is_video and os.path.exists(x.path)]
    if len(sel) >= 2:
        return sel[0], sel[1]
    if getattr(n, "kind", "") == "angle" and n.path and os.path.exists(n.path) and not n.is_video:       # Match angle: before = the new angle that was captured (the second picture), not the finished reference
        try:
            import node_angle
            _refs, new = node_angle.roles(c, n)
            if new is not None:
                return new, n
        except Exception:
            pass
    ins = [x for x in c.inputs_of(n) if x.out_type == "image" and x.path and os.path.exists(x.path)]
    if ins and n.path and os.path.exists(n.path) and not n.is_video:
        return ins[0], n
    return None


def open_compare(c, n):
    pair = compare_pair(c, n)
    if not pair:
        c.win.toast("Select two pictures, or a result that has a picture connected into it.")
        return None
    d = CompareDialog(pair[0].path, pair[1].path, pair[0].title, pair[1].title, c)
    d.show()
    c._compare = d
    return d


# ---------------------------------------------------------------- quality check
CHECK_SYSTEM = ("You check AI-made architectural renders against the source picture for an architecture studio. You are shown the SOURCE (first picture) and the RESULT (second picture). "
                "List only real problems, most serious first, each on one line: changed building shape, roofline, openings or proportions; warped, missing or invented windows, doors or railings; "
                "bent lines; odd or melted materials; plants, cars or people that look wrong; text or logos that changed. Say where in the picture. End with one line: "
                "'Verdict: good to send', 'Verdict: fix first' or 'Verdict: redo'. If there are no real problems say so in one line. Plain words, no markdown.")


def quality_check(c, n):
    pair = compare_pair(c, n)
    if not pair:
        c.win.toast("This needs a result and the picture that went into it.")
        return None
    key = c.win.cloud_key()
    if not key:
        c.win.toast("Add your Comfy key first (Settings).")
        return None
    import cloud_llm
    a, b = c._png_of(pair[0].path)[0], c._png_of(pair[1].path)[0]
    _say(c, "Checking the result...")
    th = _Work(lambda prog: cloud_llm._ask_comfy(key, "anthropic/claude-sonnet-5-5", CHECK_SYSTEM, "Compare the RESULT with the SOURCE.", 1500, 0.2, [a, b], "low"), c)

    def fin(res, err, th=th):
        c._threads = [t for t in c._threads if t.isRunning()]
        if th.credits:
            c.add_used(n, th.credits)
        show_text(c, "Quality check", ("Could not check: " + err) if err else res)
    th.done.connect(fin)
    c._threads.append(th)
    th.start()
    return th


def show_text(c, title, text):
    d = QDialog(c)
    d.setWindowTitle(title)
    d.resize(560, 360)
    v = QVBoxLayout(d)
    e = QPlainTextEdit(text)
    e.setReadOnly(True)
    v.addWidget(e)
    b = QPushButton("Close")
    b.clicked.connect(d.accept)
    v.addWidget(b)
    d.show()
    c._info = d
    return d


# ---------------------------------------------------------------- client sheet
def render_sheet(before, after, title="", caption="", w=2000, logo=None, watermark=""):
    """A before / after page as a QImage."""
    a, b = QImage(before), QImage(after)
    pad, head, foot = 60, 140 if title else 60, 150 if caption else 60
    col = (w - pad * 3) // 2
    h_pic = max(int(col * a.height() / max(1, a.width())), int(col * b.height() / max(1, b.width())))
    H = head + h_pic + foot
    img = QImage(w, H, QImage.Format.Format_RGB32)
    img.fill(QColor("#ffffff"))
    p = QPainter(img)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    f = QFont("Segoe UI")
    f.setPixelSize(54)
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor("#1d1d1f"))
    if title:
        p.drawText(QRectF(pad, 30, w - 2 * pad, 90), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, title)
    for i, (im, lab) in enumerate(((a, "BEFORE"), (b, "AFTER"))):
        x = pad + i * (col + pad)
        hh = int(col * im.height() / max(1, im.width()))
        p.drawImage(QRectF(x, head + (h_pic - hh) / 2, col, hh), im)
        f2 = QFont("Segoe UI")
        f2.setPixelSize(26)
        f2.setBold(True)
        p.setFont(f2)
        p.setPen(QColor("#8a6d1f"))
        p.drawText(QRectF(x, head - 38, col, 32), Qt.AlignmentFlag.AlignLeft, lab)
    if caption:
        f3 = QFont("Segoe UI")
        f3.setPixelSize(30)
        p.setFont(f3)
        p.setPen(QColor("#333333"))
        p.drawText(QRectF(pad, head + h_pic + 20, w - 2 * pad, foot - 30), Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignLeft, caption)
    if logo and os.path.exists(logo):                         # the studio logo, top right
        lg = QImage(logo)
        if not lg.isNull():
            hh = 90 if title else 70
            lg = lg.scaledToHeight(hh, Qt.TransformationMode.SmoothTransformation)
            p.drawImage(QPointF(w - pad - lg.width(), 25), lg)
    if watermark:                                             # a soft diagonal word over the pictures
        p.save()
        wf = QFont("Segoe UI")
        wf.setPixelSize(max(40, w // 30))
        wf.setBold(True)
        p.setFont(wf)
        p.setPen(QColor(0, 0, 0, 46))
        p.setClipRect(QRectF(0, head, w, h_pic))
        p.translate(w / 2, head + h_pic / 2)
        p.rotate(-24)
        step = p.fontMetrics().horizontalAdvance(watermark) + 220
        for k in range(-5, 6):
            for off in (-2, -1, 0, 1, 2):
                p.drawText(QPointF(off * step - step / 2 + (k % 2) * step / 2, k * (w // 14)), watermark)
        p.restore()
    p.end()
    return img


def save_sheet(img, path):
    if path.lower().endswith(".pdf"):
        from PySide6.QtGui import QPageSize, QPdfWriter
        from PySide6.QtCore import QSizeF
        wr = QPdfWriter(path)
        wr.setPageSize(QPageSize(QSizeF(img.width() / 4.0, img.height() / 4.0), QPageSize.Unit.Millimeter))
        wr.setResolution(100)
        pp = QPainter(wr)
        pp.drawImage(pp.viewport(), img)
        pp.end()
        return os.path.exists(path)
    return img.save(path)


def logo_path():
    for base in (getattr(sys, "_MEIPASS", ""), os.path.dirname(os.path.abspath(__file__))):
        p = os.path.join(base, "mot_logo.png")
        if base and os.path.exists(p):
            return p
    return ""


def client_sheet(c, n, path=None, title=None, caption=None, watermark=None):
    pair = compare_pair(c, n)
    if not pair:
        c.win.toast("This needs a result and the picture that went into it.")
        return None
    if title is None:
        title, ok = QInputDialog.getText(c, "Client sheet", "Title (project and view):", text=getattr(n, "title", ""))
        if not ok:
            return None
    if caption is None:
        caption, ok = QInputDialog.getText(c, "Client sheet", "Caption (optional):")
        if not ok:
            return None
    if watermark is None:
        watermark, ok = QInputDialog.getItem(c, "Client sheet", "Watermark over the pictures:", ["None", "DRAFT", "FOR APPROVAL", "NOT FOR CONSTRUCTION", "Custom..."], 0, False)
        if not ok:
            return None
        if watermark == "Custom...":
            watermark, ok = QInputDialog.getText(c, "Client sheet", "Watermark text:")
            if not ok:
                return None
        watermark = "" if watermark == "None" else watermark
    if path is None:
        path, _ = QFileDialog.getSaveFileName(c, "Save client sheet", os.path.join(c.win.outputs_dir(), "client_sheet.pdf"), "PDF (*.pdf);;Picture (*.png *.jpg)")
        if not path:
            return None
    img = render_sheet(pair[0].path, pair[1].path, title, caption, logo=logo_path(), watermark=watermark)
    return path if save_sheet(img, path) else None


# ---------------------------------------------------------------- client pack: several views in one PDF
PAGE_W, PAGE_H = 2480, 1754          # A4 landscape


def _font(px, bold=False):
    f = QFont("Segoe UI")
    f.setPixelSize(px)
    f.setBold(bold)
    return f


def render_pack(items, title="", client="", logo=None, per_page=2, cover=True, watermark="", date=""):
    """The pages of a client pack as QImages: an optional cover, then the views (1, 2 or 4 to a page) with their captions."""
    pages = []
    W, H = PAGE_W, PAGE_H
    lg = QImage(logo) if logo and os.path.exists(logo) else QImage()
    if cover:
        img = QImage(W, H, QImage.Format.Format_RGB32)
        img.fill(QColor("#ffffff"))
        p = QPainter(img)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform | QPainter.RenderHint.TextAntialiasing)
        p.fillRect(0, 0, 36, H, QColor("#b39a55"))
        y = 360
        if not lg.isNull():
            l2 = lg.scaledToHeight(240, Qt.TransformationMode.SmoothTransformation)
            p.drawImage(QPointF(200, y), l2)
            y += l2.height() + 120
        p.setPen(QColor("#1d1d1f"))
        p.setFont(_font(120, True))
        p.drawText(QRectF(200, y, W - 400, 170), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, title or "Visualisations")
        y += 190
        if client:
            p.setPen(QColor("#555555"))
            p.setFont(_font(64))
            p.drawText(QRectF(200, y, W - 400, 100), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, client)
            y += 110
        p.setPen(QColor("#8a6d1f"))
        p.setFont(_font(44, True))
        p.drawText(QRectF(200, y + 30, W - 400, 70), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "Prepared by MOT Studio  \u00b7  %s" % (date or time.strftime("%d %B %Y")))
        p.end()
        pages.append(img)
    per_page = per_page if per_page in (1, 2, 4) else 2
    chunks = [items[i:i + per_page] for i in range(0, len(items), per_page)] or [[]]
    total = len(chunks) + (1 if cover else 0)
    for ci, chunk in enumerate(chunks):
        img = QImage(W, H, QImage.Format.Format_RGB32)
        img.fill(QColor("#ffffff"))
        p = QPainter(img)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform | QPainter.RenderHint.TextAntialiasing)
        pad, head, foot = 80, 130, 90
        p.setPen(QColor("#1d1d1f"))
        p.setFont(_font(46, True))
        p.drawText(QRectF(pad, 34, W * 0.6, 70), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, title)
        if not lg.isNull():
            l2 = lg.scaledToHeight(84, Qt.TransformationMode.SmoothTransformation)
            p.drawImage(QPointF(W - pad - l2.width(), 28), l2)
        p.setPen(QPen(QColor("#b39a55"), 3))
        p.drawLine(pad, head - 8, W - pad, head - 8)
        cols = 1 if len(chunk) <= 1 or per_page == 1 else 2
        rows = 1 if len(chunk) <= 2 else 2
        gap = 50
        cap_h = 70
        cw = (W - 2 * pad - gap * (cols - 1)) / cols
        ch = (H - head - foot - 20 - gap * (rows - 1)) / rows
        for k, (path, cap) in enumerate(chunk):
            im = QImage(path)
            if im.isNull():
                continue
            cx = pad + (k % cols) * (cw + gap)
            cy = head + 20 + (k // cols) * (ch + gap)
            ah = ch - cap_h
            s = min(cw / im.width(), ah / im.height())
            iw, ih = im.width() * s, im.height() * s
            rx, ry = cx + (cw - iw) / 2, cy + (ch - (ih + cap_h)) / 2          # the picture and its caption sit together, centred in the cell
            p.drawImage(QRectF(rx, ry, iw, ih), im)
            if watermark:
                p.save()
                p.setClipRect(QRectF(rx, ry, iw, ih))
                p.setFont(_font(max(36, int(iw / 14)), True))
                p.setPen(QColor(0, 0, 0, 46))
                p.translate(rx + iw / 2, ry + ih / 2)
                p.rotate(-24)
                p.drawText(QRectF(-iw, -60, iw * 2, 120), Qt.AlignmentFlag.AlignCenter, watermark)
                p.restore()
            p.setPen(QColor("#333333"))
            p.setFont(_font(34))
            p.drawText(QRectF(rx, ry + ih + 8, max(iw, 400), cap_h - 8), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, cap)
        p.setPen(QColor("#8a8f98"))
        p.setFont(_font(28))
        p.drawText(QRectF(pad, H - foot + 20, W - 2 * pad, 50), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "%d / %d" % (ci + 1 + (1 if cover else 0), total))
        p.end()
        pages.append(img)
    return pages


def save_pack_pdf(pages, path):
    from PySide6.QtGui import QPageLayout, QPageSize, QPdfWriter
    wr = QPdfWriter(path)
    wr.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    wr.setPageOrientation(QPageLayout.Orientation.Landscape)
    wr.setResolution(300)
    pp = QPainter(wr)
    for i, img in enumerate(pages):
        if i:
            wr.newPage()
        pp.drawImage(pp.viewport(), img)
    pp.end()
    return os.path.exists(path)


def client_pack(c, path=None):
    """Asks which views go in, the project name, client, layout and watermark, then writes one PDF."""
    from PySide6.QtWidgets import QCheckBox, QComboBox, QLineEdit, QListWidget, QListWidgetItem
    cand = [x for x in c.nodes if x.path and not x.is_video and os.path.exists(x.path)]
    if not cand:
        c.win.toast("There are no pictures on the workspace yet.")
        return None
    sel = [x for x in cand if x.isSelected()]
    pre = sel or [x for x in cand if isinstance(x, GenNode)] or cand
    cand.sort(key=lambda x: (round(x.pos().y() / 400.0), x.pos().x()))
    pj = getattr(c.win, "projects", None)
    d = QDialog(c)
    d.setWindowTitle("Client pack (PDF)")
    d.resize(560, 640)
    v = QVBoxLayout(d)
    v.setContentsMargins(20, 18, 20, 18)
    v.setSpacing(10)
    v.addWidget(QLabel("Tick the views to include. Double-click a name to change its caption."))
    lst = QListWidget()
    for x in cand:
        it = QListWidgetItem(x.title)
        it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable | Qt.ItemFlag.ItemIsEditable)
        it.setCheckState(Qt.CheckState.Checked if x in pre else Qt.CheckState.Unchecked)
        it.setData(Qt.ItemDataRole.UserRole, x.path)
        lst.addItem(it)
    v.addWidget(lst, 1)
    title = QLineEdit(pj.name() if pj is not None else "")
    client = QLineEdit(pj.client() if pj is not None else "")
    lay = QComboBox()
    lay.addItems(["2 views to a page", "1 view to a page (large)", "4 views to a page"])
    wm = QComboBox()
    wm.addItems(["No watermark", "DRAFT", "FOR APPROVAL", "NOT FOR CONSTRUCTION"])
    cov = QCheckBox("Cover page with the MOT Studio logo")
    cov.setChecked(True)
    for lab, w in (("Project name", title), ("Client", client), ("Layout", lay), ("Watermark", wm)):
        r = QHBoxLayout()
        l = QLabel(lab)
        l.setMinimumWidth(100)
        r.addWidget(l)
        r.addWidget(w, 1)
        v.addLayout(r)
    v.addWidget(cov)
    row = QHBoxLayout()
    row.addStretch(1)
    cancel, go = QPushButton("Cancel"), QPushButton("Make the PDF...")
    go.setProperty("accent", True)
    cancel.clicked.connect(d.reject)
    go.clicked.connect(d.accept)
    row.addWidget(cancel)
    row.addWidget(go)
    v.addLayout(row)
    if d.exec() != QDialog.DialogCode.Accepted:
        return None
    items = [(lst.item(i).data(Qt.ItemDataRole.UserRole), lst.item(i).text()) for i in range(lst.count()) if lst.item(i).checkState() == Qt.CheckState.Checked]
    if not items:
        c.win.toast("Tick at least one view.")
        return None
    if path is None:
        path, _ = QFileDialog.getSaveFileName(c, "Save client pack", os.path.join(c.win.outputs_dir(), "%s.pdf" % (title.text().strip() or "client_pack")), "PDF (*.pdf)")
        if not path:
            return None
    pages = render_pack(items, title.text().strip(), client.text().strip(), logo_path(), {0: 2, 1: 1, 2: 4}[lay.currentIndex()], cov.isChecked(),
                        "" if wm.currentIndex() == 0 else wm.currentText())
    ok = save_pack_pdf(pages, path)
    c.win.toast(("Saved: " + os.path.basename(path)) if ok else "The PDF could not be saved.")
    return path if ok else None


# ---------------------------------------------------------------- credit limit and project total
def limit(c):
    M = _settings()
    return float(M.SETTINGS.get("confirm_over", DEFAULT_LIMIT))


def tally_file(c):
    pj = getattr(c.win, "projects", None)
    return pj.tally_path() if hasattr(pj, "tally_path") else os.path.join(os.path.dirname(c.store), "credit_tally.json")


def tally(c):
    try:
        with open(tally_file(c), encoding="utf-8") as f:
            return float(json.load(f).get("total", 0.0))
    except Exception:
        return 0.0


def add_tally(c, credits):
    new = tally(c) + credits                              # read before the file is opened for writing
    try:
        with open(tally_file(c), "w", encoding="utf-8") as f:
            json.dump({"total": new}, f)
    except OSError:
        pass


def tally_text(c):
    pj = getattr(c.win, "projects", None)
    return "Credits used this session: %s  |  %s: %s" % (c.money(c._used_total), pj.name() if hasattr(pj, "name") else "this project", c.money(tally(c)))


# ---------------------------------------------------------------- health light and self-check
def self_check(c, key=None):
    """[(name, ok, detail)] for everything a render depends on."""
    out = []
    key = c.win.cloud_key() if key is None else key
    out.append(("Comfy key saved", bool(key), "" if key else "Add it in Settings."))
    if key:
        try:
            b = cloud_client.balance(key)
            out.append(("Comfy cloud reachable", True, "%s credits left" % c.money(b["credits"]).split(" ")[0]))
        except Exception as ex:
            out.append(("Comfy cloud reachable", False, str(ex)))
    try:
        import video_enhance
        p = video_enhance.ve_cli_path()
        out.append(("Neural enhancer (Visual Enhancer)", True, p or "Not installed yet: it downloads itself the first time you use the card."))
    except Exception as ex:
        out.append(("Neural enhancer (Visual Enhancer)", False, str(ex)))
    try:
        free = shutil.disk_usage(c.win.outputs_dir()).free / 1e9
        out.append(("Disk space for results", free > 2, "%.1f GB free" % free))
    except Exception as ex:
        out.append(("Disk space for results", False, str(ex)))
    out.append(("Workspace saved", os.path.exists(c.store), c.store))
    return out


def health_color(rows):
    if not rows or not rows[0][1]:
        return "#c9a227"
    return "#4caf50" if all(r[1] for r in rows) else "#d9534f"


def run_self_check(c):
    th = _Work(lambda prog: self_check(c, c.win.cloud_key()), c)

    def fin(res, err, th=th):
        c._threads = [t for t in c._threads if t.isRunning()]
        if err or res is None:
            res = [("Self-check", False, err or "failed")]
        c._health_rows = res
        _paint_light(c)
        show_text(c, "Self-check", "\n".join(("OK    " if ok else "FIX   ") + name + (" - " + d if d else "") for name, ok, d in res))
    th.done.connect(fin)
    c._threads.append(th)
    th.start()
    return th


def _paint_light(c):
    col = health_color(getattr(c, "_health_rows", None) or [("key", bool(c.win.cloud_key()), "")])
    c.health.setStyleSheet("background:%s;border-radius:6px;" % col)
    rows = getattr(c, "_health_rows", None)
    c.health.setToolTip("Click for a self-check.\n" + ("\n".join(("OK  " if ok else "FIX ") + n for n, ok, d in rows) if rows else "Not checked yet."))
    c.health.move(16, c.height() - 28)
    c.health.raise_()


# ---------------------------------------------------------------- wiring into the canvas
def _more_menu(c):
    m = QMenu(c)
    sub = m.addMenu("Restore an earlier copy")
    bk = backups(c)
    if not bk:
        sub.addAction("(none yet)").setEnabled(False)
    for p in bk[:12]:
        stamp = os.path.basename(p)[len("workspace_"):-5]
        label = "%s-%s-%s  %s:%s:%s" % (stamp[0:4], stamp[4:6], stamp[6:8], stamp[9:11], stamp[11:13], stamp[13:15])
        sub.addAction(label, lambda p=p: restore_backup(c, p))
    m.addSeparator()
    m.addAction("Save selected cards as a chain...", lambda: save_chain(c))
    ch = m.addMenu("Load a saved chain")
    cl = chains(c)
    if not cl:
        ch.addAction("(none saved yet)").setEnabled(False)
    for p in cl:
        ch.addAction(os.path.splitext(os.path.basename(p))[0], lambda p=p: load_chain(c, p))
    m.addAction("Batch run: many pictures through the chain...", lambda: batch_run(c))
    m.addSeparator()
    m.addAction("Credit limit before a run asks... (now %s)" % c.money(limit(c)) if limit(c) else "Credit limit before a run asks... (off)", lambda: set_limit(c))
    m.addAction("Reset this project's credit total", lambda: (json.dump({"total": 0.0}, open(tally_file(c), "w")), c.credit_lab.setText(tally_text(c)), c.credit_lab.adjustSize()))
    m.addSeparator()
    m.addSeparator()
    m.addAction("Free the graphics card now (stop the local engine)", lambda: free_gpu_now(c))
    m.addAction("Graphics card: free after %d min idle, stop the engine after %d min..." % (_idle_mins()), lambda: set_idle(c))
    m.addAction("Self-check (key, cloud, enhancer, disk)", lambda: run_self_check(c))
    return m


def _idle_mins():
    M = _settings()
    return int(M.SETTINGS.get("engine_free_min", 1)), int(M.SETTINGS.get("engine_stop_min", 3))


def set_idle(c):
    M = _settings()
    a, b = _idle_mins()
    a, ok = QInputDialog.getInt(c, "Graphics card", "Give the graphics card memory back after this many idle minutes (0 = never; the default is 1):", a, 0, 600)
    if not ok:
        return
    b, ok = QInputDialog.getInt(c, "Graphics card", "Stop the local engine after this many idle minutes (0 = never; the default is 3). It starts again by itself when a local run needs it:", max(b, a) if a else b, 0, 1440)
    if ok:
        M.SETTINGS["engine_free_min"], M.SETTINGS["engine_stop_min"] = a, b
        M.save_settings()


def free_gpu_now(c):
    M = _settings()
    th = _Work(lambda prog: M.free_gpu(stop=True), c)

    def fin(res, err, th=th):
        c._threads = [t for t in c._threads if t.isRunning()]
        QMessageBox.information(c, "Graphics card", err or res)
    th.done.connect(fin)
    c._threads.append(th)
    th.start()
    return th


def set_limit(c):
    v, ok = QInputDialog.getDouble(c, "Credit limit", "A single run costing more than this asks first (credits, 0 = never ask):", limit(c), 0, 100000, 1)
    if ok:
        M = _settings()
        M.SETTINGS["confirm_over"] = float(v)
        M.save_settings()


def install():
    NodeCanvas._more_menu = _more_menu
    # --- save: rolling backups
    _save = NodeCanvas.save

    def save(self):
        _save(self)
        make_backup(self)
    NodeCanvas.save = save
    # --- run: confirm expensive runs
    _run = NodeCanvas.run_node

    def run_node(self, n, chained=False):
        cr = getattr(n, "_cr", None)
        lim = limit(self)
        if (not chained and isinstance(n, GenNode) and not n.busy and cr and lim and cr > lim and not getattr(self, "_batch", None)
                and QMessageBox.question(self, "Run", "This run is estimated at %s.\n\nRun it?" % self.money(cr)) != QMessageBox.StandardButton.Yes):
            return False
        return _run(self, n, chained)
    NodeCanvas.run_node = run_node
    # --- credits: project total next to the session total
    _used = NodeCanvas.add_used

    def add_used(self, n, credits):
        _used(self, n, credits)
        if credits:
            add_tally(self, credits)
        self.credit_lab.setText(tally_text(self))
        self.credit_lab.adjustSize()
        self.credit_lab.move(self.width() - self.credit_lab.width() - 16, 12)
    NodeCanvas.add_used = add_used
    # --- right-click entries
    NC.MENU_HOOKS.append(menu_hook)
    # --- left bar button, health light, first check
    _build = NodeCanvas._build_bar

    def _build_bar(self):
        _build(self)
        b = QToolButton()
        b.setToolTip("More: restore an earlier copy, saved chains, batch run, credit limit, self-check")
        b.setFixedSize(38, 38)
        b.setText("…")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(lambda _=False: self._more_menu().exec(b.mapToGlobal(b.rect().bottomRight())))
        self.bar.layout().addWidget(b)
        self._more_btn = b
        self.health = QLabel(self)
        self.health.setFixedSize(12, 12)
        self.health.setCursor(Qt.CursorShape.PointingHandCursor)
        self.health.mousePressEvent = lambda e: run_self_check(self)
        _paint_light(self)
        QTimer.singleShot(4000, lambda: _quiet_check(self))
        self._health_t = QTimer(self)
        self._health_t.timeout.connect(lambda: _quiet_check(self))
        self._health_t.start(600000)
    NodeCanvas._build_bar = _build_bar
    _rs = NodeCanvas.resizeEvent

    def resizeEvent(self, e):
        _rs(self, e)
        if getattr(self, "health", None) is not None:
            self.health.move(16, self.height() - 28)
    NodeCanvas.resizeEvent = resizeEvent


def _quiet_check(c):
    """The light without the report: runs the checks in the background and only changes the colour."""
    if getattr(c, "_hc_busy", False):
        return
    c._hc_busy = True
    th = _Work(lambda prog: self_check(c, c.win.cloud_key()), c)

    def fin(res, err):
        c._hc_busy = False
        c._threads = [t for t in c._threads if t.isRunning()]
        c._health_rows = res or [("Self-check", False, err)]
        _paint_light(c)
    th.done.connect(fin)
    c._threads.append(th)
    th.start()


def menu_hook(c, m, it):
    if not isinstance(it, Node):
        return
    if compare_pair(c, it):
        m.addSeparator()
        m.addAction("Compare before / after (slider)", lambda n=it: open_compare(c, n))
        if isinstance(it, GenNode):
            m.addAction("Quality check this result (AI)", lambda n=it: quality_check(c, n))
            m.addAction("Client sheet (before / after page)...", lambda n=it: client_sheet(c, n))
    if getattr(it, "path", "") and not getattr(it, "is_video", False):
        m.addAction("Client pack: several views in one PDF...", lambda: client_pack(c))
    if isinstance(it, ImageNode) and c._downstream(it):
        m.addAction("Batch run: many pictures through what follows...", lambda n=it: batch_run(c, n))
    if len([x for x in c.scene().selectedItems() if isinstance(x, Node)]) >= 1:
        m.addAction("Save selected as a chain...", lambda: save_chain(c))


install()
