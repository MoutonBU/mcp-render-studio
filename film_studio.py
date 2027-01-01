"""Project storyboard and Comfy video queue. No credentials in project data."""
import json
import math
import os
import time
import uuid
from pathlib import Path

import cloud_client as cloud
import cloud_models
from PySide6 import QtWidgets as W
from PySide6.QtCore import QThread, Signal, QUrl, Qt
from PySide6.QtGui import QDesktopServices, QIcon, QImageReader, QPixmap

CAMERAS = {
    "Original": "",
    "Dolly in": "Travel slowly forward on a straight track. Keep the focal length fixed and reveal natural foreground parallax.",
    "Dolly out": "Pull straight back, gradually revealing the surroundings. Keep the subject centred.",
    "Orbit left": "Arc left by 15 degrees around the subject at constant radius and eye height.",
    "Orbit right": "Arc right by 15 degrees around the subject at constant radius and eye height.",
    "Crane reveal": "Rise smoothly above the foreground, tilting gently down to reveal the scene.",
    "Drone approach": "Glide forward and descend gradually toward the facade, keeping the horizon level.",
    "Walkthrough": "Glide at walking speed, 1.6 m above the floor. Follow open circulation space without passing through walls.",
    "Tripod": "Keep the camera perfectly still. Allow only subtle environmental movement.",
}


def optimise(prompt, camera, model, seconds):
    base = prompt.split("\n\nCamera direction:")[0].strip()
    if base.startswith("Camera direction: One continuous"):
        base = ""
    if camera == "Original":
        return base
    motion = CAMERAS[camera]
    if "kling" in model.lower():
        motion += " Ease in, maintain even speed, then settle into a stable final frame."
    elif "wan" in model.lower():
        motion += " Maintain continuous subject motion and consistent depth throughout."
    else:
        motion += " Keep the horizon stable and avoid cuts."
    return (base + "\n\nCamera direction: One continuous %d-second shot. " % seconds + motion).strip()


def save(path, data):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf8") as f:
        json.dump(data, f, indent=2)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def quote(key, mid, body):
    _, d, _ = cloud._call(key, cloud.BASE + mid + "/estimate", "POST", body)
    if d.get("source") == "free":
        return 0.
    if d.get("source") == "estimated":
        value = float(d["max_amount"]) * cloud.CREDITS_PER_USD
    elif d.get("source") == "exact":
        value = float(d["credits"]) if d.get("credits") is not None else float(d["amount"]) * cloud.CREDITS_PER_USD
    else:
        raise ValueError("Comfy has no reliable quote for this shot. Choose another model.")
    if not math.isfinite(value) or value < 0:
        raise ValueError("Invalid quote.")
    return math.ceil(value * 100) / 100


def spent(rows):
    return sum(r["actual"] if r.get("actual") is not None else r.get("reserved", 0) for r in rows)


def reserve(rows, row, price, limit):
    if limit <= 0 or spent(rows) + price > limit + 1e-6:
        raise ValueError("Queue paused at the credit limit. Review the budget.")
    row.update(reserved=price, state="Submitting")


def assemble(paths, output, compare=False, music="", vertical=False):
    from node_media import run_ffmpeg
    args, filters = [], []
    size = "960:540" if compare else ("1080:1920" if vertical else "1920:1080")
    for i, path in enumerate(paths):
        args += ["-i", path]
        filters.append("[%d:v]scale=%s:force_original_aspect_ratio=decrease,pad=%s:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=24,format=yuv420p,setpts=PTS-STARTPTS[v%d]" % (i, size, size, i))
    join = "hstack=inputs=2:shortest=1" if compare else "concat=n=%d:v=1:a=0" % len(paths)
    filters.append("".join("[v%d]" % i for i in range(len(paths))) + join + "[film]")
    if music:
        args += ["-stream_loop", "-1", "-i", music]
    args += ["-filter_complex", ";".join(filters), "-map", "[film]", "-c:v", "libx264", "-crf", "18"]
    if music:
        args += ["-map", "%d:a:0" % len(paths), "-c:a", "aac", "-shortest"]
    run_ffmpeg(args + ["-movflags", "+faststart", output])


def architecture(geometry, materials, light):
    parts = []
    if geometry:
        parts.append("Preserve the reference building footprint, roof edges, openings, floor heights and structural proportions. Keep vertical lines straight. Do not invent walls, windows or doors.")
    if materials.strip():
        parts.append("Keep these finishes and their texture scale consistent across views: " + materials.strip())
    if light.strip():
        parts.append("Maintain this lighting and weather throughout: " + light.strip())
    return "\n".join(parts)


def storyboard(key, brief, count, seconds, pictures):
    import local_ai
    system = ("You direct architectural films. Return only a JSON array of exactly %d objects, each with prompt (specific visual action, no camera instructions), "
              "camera (one of %s), and picture (1-based reference index or 0 for none). Plan a coherent opening, progression and closing. "
              "Each shot lasts %d seconds. Use the supplied references in order where possible." % (count, ", ".join(CAMERAS), seconds))
    user = brief + "\nReference filenames: " + json.dumps([Path(p).name for p in pictures])
    raw = local_ai.Llm.chat(key, system, user, max_tokens=3500, temperature=.45)
    return parse_plan(raw, count, pictures)


def parse_plan(raw, count, pictures):
    plan = json.loads(raw[raw.index("["):raw.rindex("]")+1])
    if len(plan) != count:
        raise ValueError("The assistant returned a different shot count. Try again.")
    result = []
    for shot in plan:
        index = int(shot.get("picture", 0))
        if not 0 <= index <= len(pictures) or not shot["prompt"].strip() or shot["camera"] not in CAMERAS:
            raise ValueError("Invalid storyboard. Try again or add the shots manually.")
        result.append((shot["prompt"].strip(), shot["camera"], pictures[index-1] if index else ""))
    return result


class Worker(QThread):
    message = Signal(str)

    def __init__(self, fn):
        super().__init__()
        self.fn, self.error, self.result = fn, "", None

    def run(self):
        try:
            self.result = self.fn(self.message.emit)
        except Exception as ex:
            self.error = str(ex) or type(ex).__name__


def submit(key, row, body, persist):
    # Persist the uncertain state before the POST. Never resubmit an ambiguous job.
    persist()
    _, reply, _ = cloud._call(key, cloud.BASE + row["mid"] + "/requests", "POST", body)
    rid = reply.get("request_id")
    if not rid:
        raise ValueError("No request ID. Check Comfy before creating another take.")
    row.update(state="Rendering", rid=rid)
    from urllib.parse import urljoin
    response = urljoin(cloud.BASE, reply.get("response_url") or "")
    if response.startswith(cloud.BASE) and response != cloud.BASE:
        row["response"] = response
    persist()


def recover(key, row, persist, progress, paused):
    from urllib.parse import quote as escape
    url = cloud.BASE + row["mid"] + "/requests/" + escape(str(row["rid"]), safe="")
    if row.get("response", "").startswith(cloud.BASE):
        url = row["response"]
    failures = 0
    while not paused():
        try:
            cloud.pop_credits()
            code, data, headers = cloud._call(key, url)
            failures = 0
        except cloud.CloudError as ex:
            failures += 1
            if failures > 3 or getattr(ex, "code", 500) in (400, 401, 403, 404):
                raise
            progress("Reconnecting to the existing job…")
            time.sleep(2 * failures)
            continue
        if str(data.get("status", "")).lower() in ("failed", "error", "cancelled", "canceled", "expired"):
            row["state"] = "Failed"
            persist()
            raise ValueError("Comfy stopped this job. Review it before duplicating.")
        if code == 200:
            cost = cloud.pop_credits()
            if cost is not None:
                row["actual"] = cost
                persist()
            if row["mid"] == cloud.KLING_PREVIEW:
                video, oid = cloud.kling_output(data)
                if oid and row["res"] == "480p":
                    row["draft"] = dict(id=oid, created=row["started"], duration=row["seconds"])
            else:
                video, _ = cloud.video_from(data)
            path = Path(row["output"])
            tmp = path.with_suffix(".part")
            tmp.write_bytes(video)
            os.replace(tmp, path)
            row["state"] = "Done"
            persist()
            return
        progress("Rendering %s • Pause stops polling, not cloud billing" % row["name"])
        for _ in range(min(60, max(8, int(float(headers.get("Retry-After", 5))*4)))):
            if paused():
                return
            time.sleep(.25)


class Studio(W.QDialog):
    def __init__(self, canvas, card=None, panel=None):
        super().__init__(canvas)
        self.canvas, self.card, self.panel = canvas, card, panel
        self.setWindowTitle("MOT  /  Film Studio")
        self.resize(1160, 770)
        import look
        self.setStyleSheet(look.theme_qss("""
            QDialog { background:#15191f; }
            QWidget { color:#e5eaf1; font: 13px 'Segoe UI'; }
            QLineEdit, QPlainTextEdit, QComboBox, QAbstractSpinBox, QTableWidget, QListView {
                background:#101419; border:1px solid #39424e; border-radius:5px; padding:5px;
                selection-background-color:#275a68; selection-color:white; }
            QPushButton { background:#28303a; padding:6px 10px; border:1px solid #414d59; border-radius:5px; }
            QPushButton:hover { background:#354350; }
            QPushButton:disabled { color:#8795a2; }
            QPushButton#primary { background:#80ddc7; color:#102924; font-weight:600; }
            QHeaderView::section { background:#232b34; color:#bccad8; border:none; padding:7px; }
            QTableWidget { gridline-color:#2b3540; }
            QLabel#section { font-weight:600; color:#88dec9; }
        """))
        self.path = Path(str(canvas.store) + ".film.json")
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.data = json.loads(self.path.read_text(encoding="utf8")) if self.path.exists() else {}
        self.rows = self.data.setdefault("shots", [])
        self.worker = None
        self.paused = False
        self.root = W.QVBoxLayout(self)
        self.controls = W.QWidget()
        box = W.QVBoxLayout(self.controls)
        self.root.addWidget(self.controls)
        def line():
            layout = W.QHBoxLayout()
            box.addLayout(layout)
            return layout

        def button(layout, title, fn):
            b = W.QPushButton(title)
            b.clicked.connect(lambda: self.guard(fn))
            layout.addWidget(b)
            return b

        def section(title):
            label = W.QLabel(title)
            label.setObjectName("section")
            box.addWidget(label)
        section("01    Film brief")
        self.brief = W.QPlainTextEdit(self.data.get("brief", ""))
        self.brief.setPlaceholderText("Film brief • e.g. Coastal villa at sunset, approach from the dunes, finish on the terrace")
        self.brief.setMaximumHeight(65)
        box.addWidget(self.brief)
        top = line()
        self.n = W.QSpinBox()
        self.n.setRange(1, 16)
        self.n.setValue(6)
        self.n.setSuffix(" shots")
        top.addWidget(self.n)
        button(top, "Plan with AI", self.plan)
        button(top, "Add images", self.images)
        self.picture = W.QComboBox()
        self.picture.setMaximumWidth(260)
        self.picture.setSizeAdjustPolicy(W.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.picture.addItem("No start image", "")
        top.addWidget(self.picture, 1)
        pics = list(self.data.get("pictures", []))
        if card:
            pics += [p.path for p in canvas._gather(card)[2] if p.path]
        if panel:
            pics += [p.path for p in panel.nodes["image"] if p.path]
        self.add_pics(pics)
        if self.picture.count() > 1:
            self.picture.setCurrentIndex(1)
        self.camera = W.QComboBox()
        self.camera.addItems(list(CAMERAS))
        if not card:
            self.camera.setCurrentText(self.data.get("camera", "Original"))
        self.camera.setToolTip("Select a movement for the shot editor. AI planning chooses its own movements.")
        top.addWidget(self.camera)
        button(top, "Optimise prompt", self.optimise)
        section("02    Shot editor   /   Geometry, materials and light apply to all pending shots")
        self.prompt = W.QPlainTextEdit(card.prompt.toPlainText() if card else self.data.get("prompt", ""))
        self.prompt.setPlaceholderText("Shot description • optimise to preview the camera instructions before adding a shot")
        self.prompt.setMaximumHeight(85)
        box.addWidget(self.prompt)
        arch = line()
        self.geometry = W.QCheckBox("Preserve geometry")
        self.geometry.setChecked(self.data.get("geometry", False))
        self.materials = W.QLineEdit(self.data.get("materials", ""))
        self.materials.setPlaceholderText("Shared materials • oak soffits, charcoal window frames")
        self.light = W.QLineEdit(self.data.get("light", ""))
        self.light.setPlaceholderText("Shared lighting • warm sun from left")
        for w in (self.geometry, self.materials, self.light):
            arch.addWidget(w)
        models = line()
        import brands
        self.model = brands.ModelCombo()
        self.res, self.dur, self.ratio = [W.QComboBox() for _ in range(3)]
        self.model.setMaximumWidth(300)
        self.model.setSizeAdjustPolicy(W.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.model.setMinimumWidth(200)
        brands.group_combo(self.model, [name for name, s in cloud.VIDEO_MODELS.items()
                                        if s.get("fam") != "or" and s.get("ress") and s.get("durs") and not s.get("id","").startswith("openrouter/")], [])
        brands.mark_combo(self.model)
        if not self.model.count():
            raise ValueError("Refresh the Comfy video model list before opening Film Studio.")
        self.model.setCurrentText(card.model.currentText() if card else cloud_models.current_name(self.data.get("model", ""), cloud.VIDEO_MODELS))
        self.model.currentTextChanged.connect(self.options)
        self.options()
        if card and self.model.currentText() == card.model.currentText():
            self.dur.setCurrentText(card.dur.currentText().split(" ")[0])
            self.res.setCurrentText(card.res.currentText())
            self.ratio.setCurrentText(card.ratio.currentText())
        else:
            self.res.setCurrentText(self.data.get("res", ""))
            self.dur.setCurrentText(self.data.get("dur", "5"))
            self.ratio.setCurrentText(self.data.get("ratio", "16:9"))
        self.dur.setToolTip("Duration in seconds")
        for w in (self.model, self.res, self.dur, self.ratio):
            models.addWidget(w)
        button(models, "Add shot", self.add)
        button(models, "Add alternate", self.alternate)
        if card:
            button(models, "Apply to card", self.apply_card)
        section("03    Storyboard   /   Comfy render queue")
        self.table = W.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["Take", "Model", "Format", "Start image", "Prompt", "Credits", "Status"])
        self.table.setSelectionBehavior(W.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(W.QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setEditTriggers(W.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(4, W.QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(55)
        from PySide6.QtCore import QSize
        self.table.setIconSize(QSize(72, 44))
        self.thumbs = {}
        self.table.cellDoubleClicked.connect(lambda i, j: self.guard(lambda: self.edit(i)))
        box.addWidget(self.table, 1)
        actions = line()
        for title, fn in [("Edit", lambda: self.edit(self.one())), ("↑", lambda: self.move(-1)), ("↓", lambda: self.move(1)),
                          ("Remove", self.remove), ("Play", self.play), ("Compare two", lambda: self.export(True)),
                          ("Export film", lambda: self.export(False)), ("Send to card" if card else "Send to timeline", self.send)]:
            button(actions, title, fn)
        bottom = line()
        self.limit = W.QDoubleSpinBox()
        self.limit.setRange(0, 10000000)
        self.limit.setValue(self.data.get("limit", 0))
        self.limit.setPrefix("Budget  ")
        self.limit.setSuffix(" cr")
        bottom.addWidget(self.limit)
        self.total = W.QLabel()
        bottom.addWidget(self.total, 1)
        button(bottom, "Quote pending", lambda: self.start(False))
        button(bottom, "Run / resume queue", lambda: self.start(True)).setObjectName("primary")
        foot = W.QHBoxLayout()
        self.status = W.QLabel("Comfy only • Review the shot list before rendering. Select rows to export in table order.")
        self.status.setWordWrap(True)
        foot.addWidget(self.status, 1)
        self.pause = W.QPushButton("Pause")
        self.pause.clicked.connect(self.stop)
        self.pause.setEnabled(False)
        foot.addWidget(self.pause)
        self.root.addLayout(foot)
        for b in self.findChildren(W.QPushButton):
            b.setAutoDefault(False)
        if any(r["state"] == "Rendering" for r in self.rows):
            self.status.setText("Unfinished cloud job found. Run / resume queue reconnects using its original request ID.")
        self.refresh()

    def guard(self, fn):
        try:
            fn()
        except Exception as ex:
            self.status.setText(str(ex))

    def options(self):
        s = cloud.VIDEO_MODELS.get(self.model.currentText(), {})
        for w, values in [(self.res, s.get("ress")), (self.dur, s.get("durs")), (self.ratio, s.get("ratios") or ["16:9"])]:
            old = w.currentText()
            w.clear()
            w.addItems([str(v) for v in values or []])
            w.setCurrentText(old or ("16:9" if w is self.ratio else "5"))

    def add_pics(self, paths):
        for p in paths:
            if self.picture.findData(str(p)) < 0:
                self.picture.addItem(Path(p).name, str(p))

    def images(self):
        paths = W.QFileDialog.getOpenFileNames(self, "Start images", "", "Images (*.png *.jpg *.jpeg *.webp)")[0]
        self.add_pics(paths)
        if paths:
            self.picture.setCurrentIndex(self.picture.findData(paths[0]))

    def style(self):
        return architecture(self.geometry.isChecked(), self.materials.text(), self.light.text())

    def optimise(self):
        self.prompt.setPlainText(optimise(self.prompt.toPlainText(), self.camera.currentText(), self.model.currentText(), int(self.dur.currentText())))

    def apply_card(self):
        self.optimise()
        self.card.prompt.setPlainText((self.prompt.toPlainText() + "\n" + self.style()).strip())
        self.canvas.touch()
        self.status.setText("Prompt applied to the video card. Its connected inputs and model are unchanged.")

    def snapshot(self):
        self.data.update(brief=self.brief.toPlainText(), prompt=self.prompt.toPlainText(), model=self.model.currentText(),
                         res=self.res.currentText(), dur=self.dur.currentText(), ratio=self.ratio.currentText(), camera=self.camera.currentText(),
                         pictures=[self.picture.itemData(i) for i in range(1, self.picture.count())],
                         geometry=self.geometry.isChecked(), materials=self.materials.text(), light=self.light.text(), limit=self.limit.value())
        save(self.path, self.data)

    def refresh(self):
        self.table.setRowCount(len(self.rows))
        for i, r in enumerate(self.rows):
            cost = r.get("actual")
            estimate = r.get("reserved", r.get("quote"))
            fields = [str(i+1), r["name"], "%s • %ss • %s" % (r["res"], r["seconds"], r["ratio"]),
                      Path(r["picture"]).name or "—", r["prompt"], "%.2f" % cost if cost is not None else
                      ("~%.2f" % estimate if estimate is not None else "—"), r["state"]]
            for j, value in enumerate(fields):
                item = W.QTableWidgetItem(value)
                item.setToolTip(value)
                if j == 3 and r["picture"]:
                    path = r["picture"]
                    if path not in self.thumbs:
                        reader = QImageReader(path)
                        reader.setScaledSize(reader.size().scaled(144, 88, Qt.AspectRatioMode.KeepAspectRatio))
                        self.thumbs[path] = QIcon(QPixmap.fromImage(reader.read()))
                    item.setIcon(self.thumbs[path])
                    item.setToolTip(path)
                self.table.setItem(i, j, item)
        self.table.setColumnWidth(0, 48)
        self.table.setColumnWidth(1, 175)
        self.table.setColumnWidth(2, 160)
        self.table.setColumnWidth(3, 155)
        self.total.setText("Used / reserved %.2f cr   •   %d s total" % (spent(self.rows)+self.data.get("past", 0), sum(r["seconds"] for r in self.rows)))
        self.snapshot()

    def selected(self):
        return sorted(i.row() for i in self.table.selectionModel().selectedRows())

    def one(self):
        ids = self.selected()
        if len(ids) != 1:
            raise ValueError("Select one shot.")
        return ids[0]

    def shot(self, prompt, picture):
        name = self.model.currentText()
        s = cloud.VIDEO_MODELS[name]
        if not prompt.strip():
            raise ValueError("Enter a shot description.")
        if picture and s.get("text_only"):
            raise ValueError("This model only accepts text.")
        if not picture and s.get("needs_image"):
            raise ValueError("Choose a start image.")
        return dict(name=name, mid=s["id"], res=self.res.currentText(), seconds=int(self.dur.currentText()),
                    ratio=self.ratio.currentText(), prompt=prompt, picture=picture, state="Pending")

    def add(self):
        self.optimise()
        self.rows.append(self.shot(self.prompt.toPlainText(), self.picture.currentData()))
        self.refresh()

    def alternate(self):
        i = self.one()
        r = self.rows[i]
        self.rows.insert(i+1, self.shot(r["prompt"], r["picture"]))
        self.refresh()

    def edit(self, i):
        r = self.rows[i]
        if r["state"] != "Pending":
            raise ValueError("Use Add alternate to create an editable take.")
        text, ok = W.QInputDialog.getMultiLineText(self, "Edit shot", "Prompt", r["prompt"])
        if ok and text.strip():
            r["prompt"] = text.strip()
            r.pop("quote", None)
            self.refresh()

    def move(self, delta):
        i = self.one()
        if 0 <= i+delta < len(self.rows):
            self.rows.insert(i+delta, self.rows.pop(i))
            self.refresh()
            self.table.selectRow(i+delta)

    def remove(self):
        i = self.one()
        r = self.rows[i]
        if r["state"] == "Rendering":
            raise ValueError("Resume this job to retrieve its result first.")
        if r["state"] != "Pending":
            if not self.ask("Remove this record? Files remain on disk. This does not cancel any cloud job."):
                return
            self.data["past"] = self.data.get("past", 0) + spent([r])
        self.rows.pop(i)
        self.refresh()

    def ask(self, msg):
        return W.QMessageBox.question(self, "Film Studio", msg, W.QMessageBox.StandardButton.Yes | W.QMessageBox.StandardButton.No,
                                      W.QMessageBox.StandardButton.No) == W.QMessageBox.StandardButton.Yes


    def launch(self, fn, done, can_pause=False):
        self.snapshot()
        self.controls.setEnabled(False)
        self.paused = False
        self.pause.setEnabled(can_pause)
        self.status.setText("Working…")
        self.worker = Worker(fn)
        self.worker.message.connect(self.status.setText)
        def finish():
            w, self.worker = self.worker, None
            self.controls.setEnabled(True)
            self.pause.setEnabled(False)
            self.status.setText(w.error or ("Paused. Resume to reconnect." if self.paused else "Done."))
            if not w.error:
                self.guard(lambda: done(w.result))
            self.guard(self.refresh)
            w.deleteLater()
        self.worker.finished.connect(finish)
        self.worker.start()

    def stop(self):
        self.paused = True
        self.status.setText("Pausing… submitted jobs continue in Comfy.")

    def reject(self):
        if self.worker:
            self.stop()
            return
        try:
            self.snapshot()
        except Exception as ex:
            self.status.setText(str(ex))
            return
        super().reject()

    def plan(self):
        import ai_ui
        import local_ai
        key = ai_ui.llm_key()
        if not local_ai.llm_ready(key):
            raise ValueError("Set up your writing assistant first, or add shots manually.")
        brief = self.brief.toPlainText().strip()
        if not brief:
            raise ValueError("Write a film brief first.")
        self.snapshot()
        pictures = self.data["pictures"]
        count, seconds = self.n.value(), int(self.dur.currentText())
        if str(key).startswith("cloud:") and not self.ask("Send the brief and reference filenames to the configured cloud writer? Writing charges are separate from the render budget."):
            return
        def done(plan):
            shots = [self.shot(optimise(p, cam, self.model.currentText(), seconds), pic) for p, cam, pic in plan]
            self.rows.extend(shots)
            self.status.setText("Storyboard added. Double-click a prompt to edit it before quoting.")
        self.launch(lambda progress: storyboard(key, brief, count, seconds, pictures), done)

    def start(self, render):
        import openrouter
        key = self.canvas.win.cloud_key()
        if not key or openrouter.is_sentinel(key):
            raise ValueError("Add a Comfy key in Cloud account.")
        if any(r["state"] == "Submitting" for r in self.rows):
            raise ValueError("Submission interrupted. Check Comfy for a charge before removing the uncertain record. No automatic retry.")
        pending = [r for r in self.rows if r["state"] == "Pending"]
        active = [r for r in self.rows if r["state"] == "Rendering"]
        if not pending and not (render and active):
            raise ValueError("No pending shots.")
        style = self.style()
        limit = self.limit.value() - self.data.get("past", 0)
        folder = Path(self.canvas.win.outputs_dir())
        folder.mkdir(parents=True, exist_ok=True)
        if render and active:
            # Recovery must be possible even if pending rows lack fresh quotes.
            pending = []
            if not self.ask("Reconnect to existing jobs only? Pending shots will wait for a separate run."):
                return
        if render and pending:
            if any(r.get("quote") is None or r.get("style") != style for r in pending):
                raise ValueError("Quote pending shots with the current shared settings first.")
            cost = sum(r["quote"] for r in pending)
            if not active and cost + spent(self.rows) > limit + 1e-6:
                raise ValueError("Estimated queue total exceeds the budget. Raise the budget or remove takes.")
            if not self.ask("Submit %d new shots to Comfy for approximately %.2f credits? Actual charges may vary. The budget checks estimates before submission. Source images and prompts are sent to Comfy." % (len(pending), cost)):
                return

        def work(progress):
            def persist():
                save(self.path, self.data)
            if render:
                for r in active:
                    path = Path(r["output"])
                    if path.resolve().parent != folder.resolve() or not path.name.startswith("MOT-") or path.suffix != ".mp4":
                        raise ValueError("Restore the original project output directory to resume.")
                    recover(key, r, persist, progress, lambda: self.paused)
            for i, r in enumerate(pending):
                if self.paused:
                    break
                progress("Checking shot %d of %d • %s" % (i+1, len(pending), r["name"]))
                if cloud.VIDEO_MODELS.get(r["name"], {}).get("id") != r["mid"]:
                    raise ValueError("Model no longer available: " + r["name"])
                image = None
                if r["picture"]:
                    from PySide6.QtGui import QImage
                    from PySide6.QtCore import QBuffer, QIODevice
                    im = QImage(r["picture"])
                    if im.isNull():
                        raise ValueError("Missing or unreadable start image: " + r["picture"])
                    if max(im.width(), im.height()) > 2048:
                        im = im.scaled(2048, 2048, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                    buf = QBuffer()
                    buf.open(QIODevice.OpenModeFlag.WriteOnly)
                    if not im.save(buf, "PNG"):
                        raise ValueError("Cannot encode start image.")
                    image = bytes(buf.data())
                mid, body = cloud.video_body(r["name"], (r["prompt"]+"\n"+style).strip(), first=image,
                                             dur=r["seconds"], res=r["res"], ratio=r["ratio"])
                if "example.com/" in json.dumps(body):
                    raise ValueError("This model requires hosted media. Use the standard video card.")
                price = quote(key, mid, body)
                if not render:
                    r.update(quote=price, style=style)
                    persist()
                    continue
                if price > r["quote"] + .001:
                    r.pop("quote", None)
                    raise ValueError("Price increased. Quote again before continuing.")
                if self.paused:
                    break
                reserve(self.rows, r, price, limit)
                r.update(mid=mid, started=time.time(), output=str(folder / ("MOT-" + uuid.uuid4().hex + ".mp4")))
                submit(key, r, body, persist)
                recover(key, r, persist, progress, lambda: self.paused)
            return sum(r.get("quote", 0) for r in pending)
        def done(total):
            if not render and not self.paused:
                self.status.setText("Pending estimate %.2f credits. Set the total queue budget before running." % total)
        if not render and not self.ask("Send the pending prompts and start images to Comfy for pricing? This does not submit a render."):
            return
        self.launch(work, done, True)

    def completed(self):
        rows = [self.rows[i] for i in self.selected()]
        if not rows or any(r["state"] != "Done" or not os.path.isfile(r["output"]) for r in rows):
            raise ValueError("Select completed shots with files on disk.")
        return rows

    def play(self):
        QDesktopServices.openUrl(QUrl.fromLocalFile(self.completed()[0]["output"]))

    def send(self):
        import node_media
        for r in self.completed():
            p = r["output"]
            if self.card:
                node_media.make_poster(p)
                if r.get("draft"):
                    self.card.kling_drafts[p] = r["draft"]
                self.card.add_result(p)
            elif self.panel:
                if len(self.panel.nodes["video"]) >= 3:
                    raise ValueError("Timeline inputs full. Remove a video first.")
                self.panel.add_path("video", p)
        self.canvas.touch()
        self.status.setText("Added to the video card." if self.card else "Added to timeline inputs.")

    def export(self, compare):
        paths = [r["output"] for r in self.completed()]
        if compare and len(paths) != 2:
            raise ValueError("Select two completed takes with Ctrl-click.")
        music, vertical = "", False
        if not compare:
            choice, ok = W.QInputDialog.getItem(self, "Film format", "Original sound is muted. Choose an optional soundtrack next.",
                                                ["Landscape 1920 × 1080", "Vertical 1080 × 1920"], 0, False)
            if not ok:
                return
            vertical = choice.startswith("Vertical")
            music = W.QFileDialog.getOpenFileName(self, "Optional soundtrack • Cancel for silent film", "", "Music (*.mp3 *.wav *.m4a *.flac)")[0]
        path = str(Path(self.canvas.win.outputs_dir()) / (("Compare-" if compare else "Film-") + uuid.uuid4().hex[:12] + ".mp4"))
        def done(_):
            self.status.setText("Saved " + path)
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        self.launch(lambda progress: assemble(paths, path, compare, music, vertical), done)


def show(canvas, card=None, panel=None):
    try:
        studio = Studio(canvas, card, panel)
        studio.exec()
        studio.deleteLater()
    except Exception as ex:
        W.QMessageBox.warning(canvas, "Film Studio", str(ex))
