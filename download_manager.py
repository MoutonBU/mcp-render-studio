"""The download window: every file with its own line (what it is, where it goes, size, state), overall progress, speed, time left,
32 / 64 / 128 connections, and Pause / Resume / Cancel. A paused or stopped download carries on where it stopped, also after a restart."""
import os
import subprocess
import sys
import time

from PySide6.QtCore import QThread, Qt, QTimer, Signal
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QHeaderView, QLabel, QProgressBar, QPushButton, QTableWidget, QTableWidgetItem,
                               QVBoxLayout)

import local_ai

WHAT = {"diffusion_models": "Video model", "checkpoints": "Model", "text_encoders": "Text encoder", "vae": "VAE", "clip_vision": "Vision encoder",
        "loras": "LoRA", "latent_upscale_models": "Upscaler", "unet": "Video model"}


def human(b):
    return "%.2f GB" % (b / 1e9) if b >= 1e9 else "%.0f MB" % (b / 1e6)


def open_folder(path):
    try:
        if sys.platform == "win32":
            os.startfile(path)
        else:
            subprocess.Popen(["xdg-open", path])
    except Exception:
        pass


class _Worker(QThread):
    state = Signal(int, str)          # row, text
    finished_all = Signal(str)        # "" ok, "paused", "cancelled", or an error

    def __init__(self, items, parent=None):
        super().__init__(parent)
        self.items = items
        self.mode = ""                # "", "pause", "cancel"

    def run(self):
        for i, it in enumerate(self.items):
            if it["have"] or it.get("done"):
                continue
            self.current = i
            self.state.emit(i, "Downloading")
            try:
                local_ai.download(it["url"], it["path"], None, lambda: bool(self.mode), it["name"])
                it["done"] = True
                self.state.emit(i, "Done")
            except local_ai.Cancelled:
                self.state.emit(i, "Paused" if self.mode == "pause" else "Stopped")
                self.finished_all.emit("paused" if self.mode == "pause" else "cancelled")
                return
            except Exception as ex:
                self.state.emit(i, "Failed")
                self.finished_all.emit(str(ex) or ex.__class__.__name__)
                return
        self.finished_all.emit("")


class DownloadDialog(QDialog):
    def __init__(self, parent, title, items, dest):
        super().__init__(parent)
        import mot_studio_render as M
        self.M = M
        self.items, self.dest, self.result_text = items, dest, ""
        self.setWindowTitle(title)
        self.resize(900, 520)
        self.setStyleSheet("QDialog{background:#0d0d0c;} QLabel{color:#eceef0;} QTableWidget{background:#151412;color:#eceef0;border:1px solid #3a352b;border-radius:8px;gridline-color:#2a2721;}"
                           "QHeaderView::section{background:#1e1c18;color:#cdb675;border:none;padding:5px;} QPushButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;"
                           "border-radius:8px;padding:6px 14px;} QPushButton:hover{border-color:#b39a55;} QPushButton:disabled{color:#666;}"
                           "QComboBox{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:4px 8px;}"
                           "QProgressBar{background:#1e1c18;border:1px solid #3a352b;border-radius:6px;color:#eceef0;text-align:center;height:18px;} QProgressBar::chunk{background:#b39a55;border-radius:5px;}")
        v = QVBoxLayout(self)
        self.head = QLabel(title)
        self.head.setStyleSheet("font-size:15px;font-weight:700;color:#e0cf94;")
        v.addWidget(self.head)
        where = QHBoxLayout()
        self.where = QLabel("Saving to:  " + dest)
        self.where.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.where.setStyleSheet("color:#9aa0a8;")
        ob = QPushButton("Open folder")
        ob.clicked.connect(lambda: open_folder(dest))
        where.addWidget(self.where, 1)
        where.addWidget(ob)
        v.addLayout(where)
        self.table = QTableWidget(len(items), 5)
        self.table.setHorizontalHeaderLabels(["File", "What", "Size", "Progress", "State"])
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c, w in ((1, 120), (2, 90), (3, 170), (4, 110)):
            hh.setSectionResizeMode(c, QHeaderView.ResizeMode.Fixed)
            self.table.setColumnWidth(c, w)
        self.bars = []
        for r, it in enumerate(items):
            nm = QTableWidgetItem(it["name"])
            nm.setToolTip("%s\nfrom %s\nto %s" % (it["name"], it.get("source", ""), it["path"]))
            self.table.setItem(r, 0, nm)
            self.table.setItem(r, 1, QTableWidgetItem(WHAT.get(it["folder"], it["folder"])))
            self.table.setItem(r, 2, QTableWidgetItem("%.2f GB" % it["gb"]))
            bar = QProgressBar()
            bar.setRange(0, 1000)
            bar.setValue(1000 if it["have"] else self._part(it))
            self.table.setCellWidget(r, 3, bar)
            self.bars.append(bar)
            self.table.setItem(r, 4, QTableWidgetItem("Already here" if it["have"] else ("Part done" if self._part(it) else "Waiting")))
        v.addWidget(self.table, 1)
        self.total = QProgressBar()
        self.total.setRange(0, 1000)
        v.addWidget(self.total)
        self.info = QLabel("")
        self.info.setStyleSheet("color:#cdb675;")
        v.addWidget(self.info)
        bt = QHBoxLayout()
        bt.addWidget(QLabel("Connections"))
        self.conns = QComboBox()
        self.conns.addItems(["32", "64", "128"])
        self.conns.setCurrentText(str(M.SETTINGS.get("dl_connections", 64)))
        self.conns.setToolTip("More connections can be faster on a fast line. Takes effect from the next file (or press Pause and Resume).")
        self.conns.currentTextChanged.connect(self._set_conns)
        bt.addWidget(self.conns)
        bt.addStretch(1)
        self.pause_b = QPushButton("Pause")
        self.pause_b.clicked.connect(self.pause)
        self.resume_b = QPushButton("Resume")
        self.resume_b.clicked.connect(self.start)
        self.cancel_b = QPushButton("Cancel")
        self.cancel_b.clicked.connect(self.cancel)
        self.done_b = QPushButton("Close")
        self.done_b.setStyleSheet("background:#b39a55;color:#1a1608;border-color:#b39a55;font-weight:700;")
        self.done_b.clicked.connect(self.accept)
        self.done_b.setVisible(False)
        for b in (self.pause_b, self.resume_b, self.cancel_b, self.done_b):
            bt.addWidget(b)
        v.addLayout(bt)
        self._set_conns(self.conns.currentText())
        self.worker = None
        self.t0, self.b0 = time.time(), self._bytes_done()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(300)
        QTimer.singleShot(50, self.start)

    def _part(self, it):
        """How far a file got before (0..1000) from its partly downloaded pieces."""
        try:
            import json
            st = json.load(open(it["path"] + ".part.json"))
            return int(1000 * len(st.get("done", [])) * local_ai.CHUNK / max(1, st["size"]))
        except Exception:
            return 0

    def _set_conns(self, t):
        local_ai.set_connections(int(t))
        self.M.SETTINGS["dl_connections"] = int(t)
        self.M.save_settings()

    def _bytes_done(self):
        """Bytes of the files finished in this window (files that were already here do not count)."""
        return sum(it["gb"] * 1e9 for it in self.items if not it["have"] and it.get("done"))

    def start(self):
        if self.worker and self.worker.isRunning():
            return
        local_ai.STATS.clear()
        self.worker = _Worker(self.items, self)
        self.worker.state.connect(self.row_state)
        self.worker.finished_all.connect(self.ended)
        self.t0, self.b0 = time.time(), self._bytes_done() + self._current_bytes()
        self.worker.start()
        self.pause_b.setEnabled(True)
        self.resume_b.setEnabled(False)
        self.cancel_b.setText("Cancel")

    def _current_bytes(self):
        return float(local_ai.STATS.get("done", 0)) if self.worker and self.worker.isRunning() else 0.0

    def pause(self):
        if self.worker and self.worker.isRunning():
            self.worker.mode = "pause"
            self.pause_b.setEnabled(False)
            self.info.setText("Pausing...")

    def cancel(self):
        if self.worker and self.worker.isRunning():
            self.worker.mode = "cancel"
            self.info.setText("Stopping... (what is downloaded is kept; next time it carries on)")
        else:
            self.reject()

    def row_state(self, r, text):
        self.table.item(r, 4).setText(text)
        if text == "Done":
            self.bars[r].setValue(1000)

    def ended(self, why):
        self.pause_b.setEnabled(False)
        if why == "":
            self.result_text = ""
            self.info.setText("All files are here.")
            self.total.setValue(1000)
            self.resume_b.setVisible(False)
            self.pause_b.setVisible(False)
            self.cancel_b.setVisible(False)
            self.done_b.setVisible(True)
            QTimer.singleShot(600, self.accept)
        elif why == "paused":
            self.info.setText("Paused. Press Resume to carry on (or close: it carries on next time from the same point).")
            self.resume_b.setEnabled(True)
            self.cancel_b.setText("Close")
        elif why == "cancelled":
            self.result_text = "Cancelled. What was downloaded is kept; press the button again to carry on."
            self.reject()
        else:
            self.result_text = why
            self.info.setText("Stopped: %s  - press Resume to try again." % why)
            self.resume_b.setEnabled(True)
            self.cancel_b.setText("Close")

    def tick(self):
        if not self.worker:
            return
        total = sum(it["gb"] for it in self.items if not it["have"]) * 1e9 or 1.0
        st = local_ai.STATS
        cur = 0.0
        running = self.worker.isRunning()
        if running and hasattr(self.worker, "current") and st.get("size"):
            i = self.worker.current
            cur = float(st.get("done", 0))
            self.bars[i].setValue(int(1000 * cur / st["size"]))
            self.bars[i].setFormat("%s of %s" % (human(cur), human(st["size"])))
        done = self._bytes_done() + cur
        self.total.setValue(int(1000 * done / total))
        self.total.setFormat("%s of %s  (%d%%)" % (human(done), human(total), int(100 * done / total)))
        if running:
            rate = float(st.get("rate", 0))
            left = (total - done) / rate if rate > 1 else 0
            eta = ("%d h %02d min" % (left // 3600, (left % 3600) // 60)) if left >= 3600 else ("%d min %02d s" % (left // 60, left % 60)) if left else "..."
            name = self.items[self.worker.current]["name"] if hasattr(self.worker, "current") else ""
            self.info.setText("Downloading %s   %.1f MB/s   %d connections   about %s left" % (name, rate / 1e6, st.get("conns", 0), eta))

    def closeEvent(self, e):
        if self.worker and self.worker.isRunning():
            self.worker.mode = "pause"
            self.worker.wait(15000)
        super().closeEvent(e)


def run(parent, title, items, dest):
    """Shows the window and downloads. Returns '' when every file is here, else a message."""
    if all(it["have"] for it in items):
        return ""
    d = DownloadDialog(parent, title, items, dest)
    d.exec()
    if all(it["have"] or it.get("done") for it in items):
        return ""
    return d.result_text or "Paused. Press the button again to carry on where it stopped."
