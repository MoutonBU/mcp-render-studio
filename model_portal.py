"""Model portal: search Hugging Face for open image and video models you can run offline, see their files, and download one
straight into the ComfyUI models folder. Only the public Hugging Face web API is used (no key needed for open models)."""
import json
import os
import urllib.parse
import urllib.request

from PySide6.QtCore import Qt, QThread, Signal, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMessageBox, QProgressDialog, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

HF = "https://huggingface.co"
UA = {"User-Agent": "MCP-Render-Studio"}

KINDS = [("Image models", "text-to-image"), ("Image edit / image to image", "image-to-image"), ("Video models (text to video)", "text-to-video"),
         ("Video models (image to video)", "image-to-video")]
SORTS = [("Most downloaded", "downloads"), ("Trending now", "trendingScore"), ("Most liked", "likes"), ("Newest", "createdAt")]
CHIPS = ["Wan", "HunyuanVideo", "LTX-Video", "MiniMax", "Hailuo", "CogVideoX", "Mochi", "FLUX", "Qwen-Image", "HiDream", "Z-Image", "SDXL", "Stable Diffusion 3.5", "Kandinsky"]
WEIGHT_EXT = (".safetensors", ".gguf", ".ckpt", ".pth", ".bin", ".pt")
DESTS = ["diffusion_models", "checkpoints", "unet", "loras", "vae", "text_encoders", "clip_vision", "controlnet", "upscale_models"]


def _get(url, timeout=25):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


class _Job(QThread):
    done = Signal(object, str)

    def __init__(self, fn, parent=None):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            self.done.emit(self.fn(), "")
        except Exception as ex:
            self.done.emit(None, str(ex))


class _Download(QThread):
    progress = Signal(int, int)
    finished_ok = Signal(str, str)                       # path, error

    def __init__(self, url, dest, parent=None):
        super().__init__(parent)
        self.url, self.dest, self.stop = url, dest, False

    def run(self):
        part = self.dest + ".part"
        try:
            os.makedirs(os.path.dirname(self.dest), exist_ok=True)
            req = urllib.request.Request(self.url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                got = 0
                while not self.stop:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
                    got += len(b)
                    self.progress.emit(got, total)
            if self.stop:
                os.remove(part)
                self.finished_ok.emit("", "Cancelled")
                return
            os.replace(part, self.dest)
            self.finished_ok.emit(self.dest, "")
        except Exception as ex:
            try:
                os.remove(part)
            except OSError:
                pass
            msg = str(ex)
            if "401" in msg or "403" in msg:
                msg = "This model is gated: open its page, accept the licence while signed in to Hugging Face, then download the file from there."
            self.finished_ok.emit("", msg)


def human(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return ("%.1f %s" % (n, u)) if u != "B" else "%d B" % n
        n /= 1024.0
    return ""


def short(n):
    n = int(n or 0)
    return ("%.1fM" % (n / 1e6)) if n >= 1e6 else (("%.1fk" % (n / 1e3)) if n >= 1e3 else str(n))


def suggest_dest(repo, fname, kind):
    f, r = fname.lower(), repo.lower()
    if "vae" in f:
        return "vae"
    if "lora" in f:
        return "loras"
    if any(k in f for k in ("t5", "umt5", "clip_l", "clip_g", "text_encoder", "qwen_2", "qwen2", "gemma", "llava")):
        return "text_encoders"
    if f.endswith(".gguf"):
        return "unet"
    if any(k in r for k in ("stable-diffusion", "sdxl", "sd3", "sd-3", "sd_xl", "juggernaut", "realvis")):
        return "checkpoints"
    return "diffusion_models"


class FilesDialog(QDialog):
    """The files of one model: pick one (and where it goes in ComfyUI), then download."""

    def __init__(self, win, repo, kind, parent=None):
        super().__init__(parent or win)
        self.win, self.repo, self.kind = win, repo, kind
        self.setWindowTitle(repo)
        self.resize(720, 520)
        v = QVBoxLayout(self)
        self.info = QLabel("Reading the file list...")
        self.info.setWordWrap(True)
        self.info.setTextFormat(Qt.TextFormat.RichText)
        v.addWidget(self.info)
        self.lst = QListWidget()
        self.lst.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        v.addWidget(self.lst, 1)
        row = QHBoxLayout()
        row.addWidget(QLabel("Put it in ComfyUI models /"))
        self.dest = QComboBox()
        self.dest.addItems(DESTS)
        row.addWidget(self.dest)
        row.addStretch(1)
        self.page_btn = QPushButton("Open page")
        self.page_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("%s/%s" % (HF, repo))))
        self.dl_btn = QPushButton("Download selected file")
        self.dl_btn.setEnabled(False)
        self.dl_btn.clicked.connect(self.download)
        row.addWidget(self.page_btn)
        row.addWidget(self.dl_btn)
        v.addLayout(row)
        self.lst.currentRowChanged.connect(self._pick)
        self.files = []
        self._job = _Job(lambda: _get("%s/api/models/%s?blobs=true" % (HF, urllib.parse.quote(repo, safe="/"))), self)
        self._job.done.connect(self._got)
        self._job.start()

    def _got(self, d, err):
        if not d:
            self.info.setText("Could not read this model: %s" % err)
            return
        vram = getattr(self.win, "gpu_gb", 0) or 0
        files = [s for s in d.get("siblings", []) if s["rfilename"].lower().endswith(WEIGHT_EXT) and (s.get("size") or 0) > 20 * 1024 * 1024]
        files.sort(key=lambda s: -(s.get("size") or 0))
        self.files = files
        lic = ""
        for t in d.get("tags", []):
            if t.startswith("license:"):
                lic = t[8:]
        self.info.setText("<b>%s</b>  ·  %s downloads  ·  licence: %s%s<br><span style='color:#8a9099'>Pick the file you want. A file that is bigger than your graphics card memory%s may still run in ComfyUI but slowly. Gated models need you to accept the licence on their page first.</span>"
                          % (self.repo, short(d.get("downloads")), lic or "see page", "  ·  gated" if d.get("gated") else "", " (%.0f GB)" % vram if vram else ""))
        for s in files:
            sz = s.get("size") or 0
            tag = ""
            if vram:
                tag = "   fits your card" if sz / 1073741824.0 <= vram * 0.9 else "   bigger than your card"
            it = QListWidgetItem("%s    %s%s" % (s["rfilename"], human(sz), tag))
            self.lst.addItem(it)
        if not files:
            self.info.setText(self.info.text() + "<br><b>No single weight file is listed here.</b> Use Open page to see how it is distributed.")
        elif self.lst.count():
            self.lst.setCurrentRow(0)

    def _pick(self, i):
        self.dl_btn.setEnabled(i >= 0)
        if 0 <= i < len(self.files):
            self.dest.setCurrentText(suggest_dest(self.repo, self.files[i]["rfilename"], self.kind))

    def download(self):
        i = self.lst.currentRow()
        if i < 0:
            return
        base = (self.win.comfy_models_dir() if hasattr(self.win, "comfy_models_dir") else "")
        if not base:
            QMessageBox.information(self, "Download", "Set the ComfyUI folder first (Models page, ComfyUI section), then try again.")
            return
        f = self.files[i]
        name = os.path.basename(f["rfilename"])
        dest = os.path.join(base, self.dest.currentText(), name)
        if os.path.exists(dest):
            QMessageBox.information(self, "Download", "That file is already there:\n%s" % dest)
            return
        url = "%s/%s/resolve/main/%s?download=true" % (HF, urllib.parse.quote(self.repo, safe="/"), urllib.parse.quote(f["rfilename"]))
        dlg = QProgressDialog("Downloading %s ..." % name, "Cancel", 0, 100, self)
        dlg.setWindowTitle("Download")
        dlg.setMinimumDuration(0)
        dlg.setAutoClose(False)
        dlg.setAutoReset(False)
        th = _Download(url, dest, self)
        th.progress.connect(lambda got, tot: (dlg.setMaximum(100), dlg.setValue(int(got * 100 / tot) if tot else 0),
                                              dlg.setLabelText("Downloading %s  %s of %s" % (name, human(got), human(tot)))))
        dlg.canceled.connect(lambda: setattr(th, "stop", True))

        def fin(path, err):
            dlg.close()
            if path:
                QMessageBox.information(self, "Download", "Done. Saved to:\n%s\n\nRestart ComfyUI (or press R in it) so it sees the new file. Then import a workflow that uses it (Import ComfyUI workflow...)." % path)
            elif err != "Cancelled":
                QMessageBox.warning(self, "Download", err)
        th.finished_ok.connect(fin)
        self._dl = th
        th.start()
        dlg.exec()


class PortalWidget(QWidget):
    def __init__(self, win):
        super().__init__()
        self.win = win
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        note = QLabel("Find open models that run <b>offline on your own graphics card</b>: search Hugging Face, see the files and their sizes, and download one straight into your ComfyUI models folder. "
                      "Pick a quick topic below or type a name.")
        note.setWordWrap(True)
        note.setTextFormat(Qt.TextFormat.RichText)
        v.addWidget(note)
        row = QHBoxLayout()
        self.q = QLineEdit()
        self.q.setPlaceholderText("Search, e.g. wan, hunyuan, ltx, minimax, flux, qwen-image")
        self.q.returnPressed.connect(self.search)
        self.kind = QComboBox()
        for lab, _t in KINDS:
            self.kind.addItem(lab)
        self.kind.setCurrentIndex(2)
        self.sort = QComboBox()
        for lab, _t in SORTS:
            self.sort.addItem(lab)
        self.go = QPushButton("Search")
        self.go.clicked.connect(self.search)
        row.addWidget(self.q, 1)
        row.addWidget(self.kind)
        row.addWidget(self.sort)
        row.addWidget(self.go)
        v.addLayout(row)
        chips = QHBoxLayout()
        chips.setSpacing(6)
        for c in CHIPS:
            b = QPushButton(c)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet("QPushButton{padding:3px 10px;border-radius:11px;font-size:12px;}")
            b.clicked.connect(lambda _=False, t=c: (self.q.setText(t), self.search()))
            chips.addWidget(b)
        chips.addStretch(1)
        v.addLayout(chips)
        self.tbl = QTableWidget(0, 5)
        self.tbl.setHorizontalHeaderLabels(["Model", "Type", "Downloads", "Likes", "Updated"])
        h = self.tbl.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for i in (1, 2, 3, 4):
            h.setSectionResizeMode(i, QHeaderView.ResizeMode.ResizeToContents)
        self.tbl.verticalHeader().hide()
        self.tbl.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.tbl.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.tbl.setMinimumHeight(260)
        self.tbl.itemDoubleClicked.connect(lambda _i: self.files())
        v.addWidget(self.tbl)
        b2 = QHBoxLayout()
        self.msg = QLabel("")
        self.msg.setStyleSheet("color:#8a9099;")
        self.page_b = QPushButton("Open page")
        self.page_b.clicked.connect(self.open_page)
        self.files_b = QPushButton("Files and download...")
        self.files_b.clicked.connect(self.files)
        b2.addWidget(self.msg, 1)
        b2.addWidget(self.page_b)
        b2.addWidget(self.files_b)
        v.addLayout(b2)
        self.rows = []

    def search(self):
        self.go.setEnabled(False)
        self.msg.setText("Searching Hugging Face...")
        q = self.q.text().strip()
        filt = KINDS[self.kind.currentIndex()][1]
        srt = SORTS[self.sort.currentIndex()][1]
        url = "%s/api/models?filter=%s&sort=%s&direction=-1&limit=40&full=false" % (HF, filt, srt)
        if q:
            url += "&search=" + urllib.parse.quote(q)
        self._job = _Job(lambda: _get(url), self)
        self._job.done.connect(self._got)
        self._job.start()

    def _got(self, d, err):
        self.go.setEnabled(True)
        if d is None:
            self.msg.setText("Could not reach Hugging Face: %s" % err)
            return
        self.rows = d
        self.tbl.setRowCount(len(d))
        for r, m in enumerate(d):
            vals = (m.get("id", ""), m.get("pipeline_tag", ""), short(m.get("downloads")), short(m.get("likes")), (m.get("createdAt") or "")[:10])
            for c, val in enumerate(vals):
                it = QTableWidgetItem(val)
                if c >= 2:
                    it.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.tbl.setItem(r, c, it)
        self.msg.setText("%d models. Double-click one to see its files." % len(d) if d else "Nothing found. Try another word.")

    def _cur(self):
        r = self.tbl.currentRow()
        return self.rows[r] if 0 <= r < len(self.rows) else None

    def open_page(self):
        m = self._cur()
        if m:
            QDesktopServices.openUrl(QUrl("%s/%s" % (HF, m["id"])))

    def files(self):
        m = self._cur()
        if m:
            FilesDialog(self.win, m["id"], KINDS[self.kind.currentIndex()][1], self.win).exec()
