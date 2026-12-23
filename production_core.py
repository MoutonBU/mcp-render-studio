"""Local workspace checks and operator-controlled rendering. Never starts work on load."""
import json
import os
from pathlib import Path
import subprocess
import urllib.request
from PySide6 import QtWidgets as W
from PySide6.QtCore import QIODevice, QSaveFile, Qt, QTimer
from PySide6.QtGui import QImageReader


def issues(canvas, card):
    errors = []
    if any(dst == card.nid for _, dst in getattr(canvas, "_lost_wires", [])):
        errors.append("Disconnected input. Open Production to relink it.")
    for src in canvas.inputs_of(card):
        if src.out_type not in ("image", "video", "audio"):
            continue
        if not card.port_enabled(src.out_type):
            errors.append(f"{src.title} is incompatible with the current model.")
        if src.path and not os.path.isfile(src.path):
            errors.append(f"Missing file · {src.path}")
        elif not src.path and not hasattr(src, "history"):
            errors.append(f"Empty input · {src.title}")
    if getattr(card,"kind","")=="video" and hasattr(card,"caps"):
        kinds = [n.out_type for n in canvas.inputs_of(card)]
        limits = card.caps
        if not card.is_local():
            mode = card.use.currentIndex()
            if not card.use.isEnabled():
                limits = (0,0,0)
            elif mode != 2:
                limits = (1 + int(mode==1),0,0)
            else:
                limits = (min(limits[0],10), *limits[1:])
        for key,limit in zip(("image","video","audio"),limits):
            if kinds.count(key)>limit:
                errors.append(f"{key.title()} inputs · {kinds.count(key)} connected, {limit} supported. Change model or input mode.")
    return errors


def write_file(path, payload):
    out = QSaveFile(str(path))
    if not out.open(QIODevice.WriteOnly) or out.write(payload) != len(payload) or not out.commit():
        raise OSError(out.errorString())


def read_workspace(raw):
    data = json.loads(raw)
    if not isinstance(data, dict) or not isinstance(data.get("nodes"), list):
        raise ValueError("Invalid workspace")
    if not all(isinstance(n, dict) and "id" in n for n in data["nodes"]):
        raise ValueError("Invalid card")
    if not all(isinstance(w, list) and len(w) == 2 for w in data.get("wires", [])):
        raise ValueError("Invalid connection")
    return data


def save_workspace(path, payload):
    path = Path(path)
    if path.exists():
        old = path.read_bytes()
        if old == payload:
            return
        try:
            read_workspace(old)
        except (ValueError, TypeError):
            raise OSError("Invalid workspace on disk. Recover it before saving.")
        write_file(str(path)+".previous", old)
    write_file(path, payload)


def set_aside(path):
    """Rename a file whose CONTENT is damaged, so it is kept and no longer blocks saving. An unreadable (locked) file is left alone."""
    try:
        read_workspace(path.read_bytes())
    except (ValueError, TypeError):
        import uuid
        dest = Path(str(path)+".damaged-"+uuid.uuid4().hex[:8])
        try:
            path.rename(dest)
            return [dest.name]
        except OSError:
            pass
    except OSError:
        pass
    return []


def load_workspace(canvas):
    path = Path(canvas.store)
    try:
        return read_workspace(path.read_bytes())
    except (ValueError, TypeError, OSError):
        backup = Path(str(path)+".previous")
        if not path.exists() and not backup.exists():
            return None
        try:
            raw = backup.read_bytes()
            data = read_workspace(raw)
            if path.exists():
                import uuid
                write_file(str(path)+".damaged-"+uuid.uuid4().hex, path.read_bytes())
            write_file(path, raw)
        except (ValueError, TypeError, OSError):
            kept = set_aside(path) + set_aside(backup)
            canvas.win.toast("Workspace could not be read. " + (
                "The damaged files were kept as " + ", ".join(kept) + " and you can save again."
                if kept else "Check the saved backups."))
            return None
        canvas.win.toast("Recovered the previous workspace. Review the cards before rendering.")
        return data


def diagnostics(url, node_types):
    lines = []
    try:
        result = subprocess.run(["nvidia-smi", "--query-gpu=index,name,memory.used,memory.total,utilization.gpu,temperature.gpu",
                                 "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5,
                                check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        for row in result.stdout.splitlines():
            i, name, used, total, load, temp = [v.strip() for v in row.split(",")]
            lines.append(f"GPU {i} · {name} · {used}/{total} MiB · {load}% · {temp} °C")
    except (OSError, ValueError, subprocess.SubprocessError):
        lines.append("NVIDIA telemetry unavailable")
    try:
        def get(endpoint):
            with urllib.request.urlopen(url.rstrip("/")+"/"+endpoint, timeout=5) as response:
                return json.load(response)
        stats = get("system_stats")
        lines.append(f"ComfyUI connected · {len(stats.get('devices', []))} devices")
        if node_types:
            available = get("object_info")
            missing = sorted(node_types.difference(available))
            lines.append("Missing node types · "+", ".join(missing) if missing else "All checked node types registered")
        else:
            lines.append("No local workflow node types to check.")
    except Exception as exc:
        lines.append("ComfyUI check unavailable · "+type(exc).__name__)
    return "\n".join(lines)


def relink(c, record, path):
    if not os.path.isfile(path):
        return False
    from PySide6.QtCore import QPointF
    old = record["path"]
    if Path(path).suffix.lower() != Path(old).suffix.lower():
        return False
    if record.get("kind") not in ("vfile","afile") and not QImageReader(path).canRead():
        return False
    existing = next((item for item in c.nodes if item.nid == record["id"]), None)
    if existing is not None:
        if hasattr(existing, "set_media"):
            existing.set_media(path)
        elif not existing.set_picture(path):
            return False
        if existing.path != path:
            return False
        c.touch()
        return True
    data = dict(record, path=path)
    if data.get("orig_path") == old:
        data["orig_path"] = path
    original = list(c._unloaded)
    n = c._make(data, QPointF(data.get("x",0),data.get("y",0)),data["id"])
    if not n:
        c._unloaded = original
        return False
    c._unloaded.remove(record)
    nodes = {item.nid:item for item in c.nodes}
    keep, slots = [], []
    for (a,b),slot in zip(c._lost_wires,c._lost_slots):
        if n.nid in (a,b) and a in nodes and b in nodes:
            dst = nodes[b]
            incoming = [w for w in c.wires if w.dst is dst]
            occupied = any(dst.single_input or (w.src.out_type == nodes[a].out_type and w.slot == slot) for w in incoming)
            if not occupied and c.connect_nodes(nodes[a],dst,slot):
                continue
        keep.append([a,b])
        slots.append(slot)
    c._lost_wires, c._lost_slots = keep, slots
    c.touch()
    return True


def show(c):
    from node_canvas import GenNode, _Work
    import mot_studio_render as M
    d = W.QDialog(c)
    d.setWindowTitle("Production · Current workspace")
    d.resize(650, 530)
    box = W.QVBoxLayout(d)
    tabs = W.QTabWidget()
    box.addWidget(tabs)

    def page(title):
        widget = W.QWidget()
        tabs.addTab(widget, title)
        return W.QVBoxLayout(widget)

    queue = page("Render queue")
    queue.addWidget(W.QLabel("Queued cards use their current settings. Run one at a time. Reopening never starts a job."))
    rows = W.QListWidget()
    queue.addWidget(rows)
    bar = W.QHBoxLayout()
    queue.addLayout(bar)
    report = W.QPlainTextEdit()
    report.setReadOnly(True)
    report.setMaximumHeight(120)
    queue.addWidget(report)
    files = page("Project recovery")
    files.addWidget(W.QLabel("Choose a missing source, then locate its replacement in the same format."))
    missing = W.QListWidget()
    files.addWidget(missing)
    system = page("GPU and ComfyUI")
    stats = W.QPlainTextEdit()
    stats.setReadOnly(True)
    stats.setPlaceholderText("Check GPU usage and installed ComfyUI node types for local workflows on the canvas.")
    system.addWidget(stats)

    def cards():
        return {n.nid:n for n in c.nodes if isinstance(n, GenNode)}

    def records():
        return list(getattr(c, "_unloaded", [])) + [
            dict(id=n.nid, path=n.path, kind=n.kind) for n in c.nodes
            if not isinstance(n,GenNode) and n.out_type in ("image","video","audio") and n.path]

    def refresh(index=0):
        nodes = cards()
        c.pending_cards = [i for i in c.pending_cards if i in nodes]
        rows.clear()
        for i in c.pending_cards:
            n = nodes[i]
            rows.addItem(f"{n.title}    {getattr(n,'cost_text','')}")
        if rows.count():
            rows.setCurrentRow(max(0,min(index, rows.count()-1)))
        missing.clear()
        for record in records():
            if record.get("path") and not os.path.isfile(record["path"]):
                item = W.QListWidgetItem(str(record["path"]), missing)
                item.setData(Qt.UserRole, record["id"])

    def change(action):
        q = c.pending_cards
        i = rows.currentRow()
        if action == "Add selected":
            selected = [n for n in cards().values() if n.isSelected() and not n.busy and n.nid not in q]
            if not selected:
                report.setPlainText("Select one or more idle generator cards on the canvas before opening Production.")
                return
            q.extend(n.nid for n in c._order(selected))
        elif i < 0:
            return
        elif action == "Remove":
            q.pop(i)
        else:
            j = i + (-1 if action == "Up" else 1)
            if not 0 <= j < len(q):
                return
            q[i], q[j] = q[j], q[i]
            i = j
        refresh(i)
        c._save_t.start(700)

    def check():
        errors = [f"{n.title} · {error}" for n in cards().values() for error in issues(c,n)]
        report.setPlainText("\n".join(errors) or "No missing or incompatible connected files detected.")

    pause = W.QPushButton()
    queue.addWidget(pause)
    def label():
        pause.setText("Resume queue · manual start" if c.queue_paused else "Pause after current card")
    def toggle():
        c.queue_paused = not c.queue_paused
        label()
        c.touch()
    pause.clicked.connect(toggle)
    label()

    def run():
        if c.queue_paused:
            report.setPlainText("Queue paused. Check provider history before resuming.")
            return
        if not c.pending_cards:
            return
        if any(n.busy for n in cards().values()) or c._chain:
            report.setPlainText("Wait for the active workflow to finish.")
            return
        n = cards()[c.pending_cards[0]]
        errors = issues(c,n)
        if errors:
            report.setPlainText("\n".join(errors))
            return
        cost = getattr(n,"cost_text","") or "Cost unknown"
        if W.QMessageBox.question(d,"Run next card",f"Run {n.title}?\n{cost}\nCloud jobs may use credits.",
                                  W.QMessageBox.Yes|W.QMessageBox.No,W.QMessageBox.No) != W.QMessageBox.Yes:
            return
        c._stopped = False
        c.queue_active = n.nid
        if not c.save():
            c.queue_active = None
            report.setPlainText("Could not save a recovery checkpoint. Job not started.")
            return
        if c.run_node(n):
            d.accept()
        else:
            c.queue_active = None
            c.touch()
            report.setPlainText("Card did not start. Check the card settings and status.")

    def locate():
        item = missing.currentItem()
        if not item:
            return
        record = next(r for r in records() if r["id"]==item.data(Qt.UserRole))
        path = W.QFileDialog.getOpenFileName(d,"Locate missing file", "", "Matching format (*"+Path(record["path"]).suffix+")")[0]
        if path:
            if not relink(c,record,path):
                W.QMessageBox.warning(d,"Relink","Cannot load that file. Choose a readable file in the same format.")
            refresh()
            check()

    for label in ("Add selected","Up","Down","Remove"):
        btn = W.QPushButton(label)
        btn.clicked.connect(lambda checked=False,key=label:change(key))
        bar.addWidget(btn)
    def forget():
        if not getattr(c, "_lost_wires", []):
            report.setPlainText("There are no broken connections.")
            return
        if W.QMessageBox.question(d,"Broken connections",f"Remove {len(c._lost_wires)} saved connection(s) that could not be restored?\nCards and files are not touched.",
                                  W.QMessageBox.Yes|W.QMessageBox.No,W.QMessageBox.No) == W.QMessageBox.Yes:
            c._forget_lost(lambda a,b: True)
            c._save_t.start(700)
            check()

    for label,layout,fn in (("Check inputs",bar,check),("Run next",bar,run),("Locate file…",files,locate),("Remove broken connections",files,forget)):
        btn = W.QPushButton(label)
        btn.clicked.connect(fn)
        layout.addWidget(btn)
    probe = W.QPushButton("Refresh diagnostics")
    system.addWidget(probe)
    def scan():
        types = set()
        for n in cards().values():
            if not hasattr(n,"model") or not hasattr(n.model,"currentText"):
                continue
            wf = (c.win.workflow_by_name(n.model.currentText()) or {}).get("wf")
            if isinstance(wf,dict):
                types.update(x["class_type"] for x in wf.values() if isinstance(x,dict) and x.get("class_type"))
        url = M.comfy_target()[0]
        probe.setEnabled(False)
        stats.setPlainText("Checking…")
        worker = _Work(lambda progress:diagnostics(url, types),c)
        worker.done.connect(lambda result,error:stats.setPlainText(error or result))
        worker.done.connect(lambda *_:probe.setEnabled(True) if d.isVisible() else d.deleteLater())
        worker.finished.connect(worker.deleteLater)
        worker.start()
    probe.clicked.connect(scan)
    monitor = W.QCheckBox("Refresh while this tab is open (every 15 seconds)")
    system.addWidget(monitor)
    timer = QTimer(d)
    timer.setInterval(15000)
    timer.timeout.connect(lambda: scan() if tabs.currentIndex()==2 and probe.isEnabled() and d.isVisible() else None)
    monitor.toggled.connect(lambda on: timer.start() if on else timer.stop())
    refresh()
    check()
    d.exec()
    timer.stop()
    if probe.isEnabled():
        d.deleteLater()
