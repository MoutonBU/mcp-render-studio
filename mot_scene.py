"""Versioned linked scene snapshots. Original media stays in place."""
from contextlib import closing
import json
from pathlib import Path
from mot_twin import Twin, KINDS
from production_core import read_workspace, write_file


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False).encode("utf-8")


def save_scene(store, dest):
    data = read_workspace(Path(store).read_bytes())
    doc = dict(format="MOT Scene", version=1, workspace=data,
               approvals=Twin(store).records(history=True))
    write_file(dest, encode(doc))


def restore(projects, source):
    source = Path(source)
    doc = json.loads(source.read_bytes())
    if not isinstance(doc,dict) or doc.get("format")!="MOT Scene" or doc.get("version")!=1:
        raise ValueError("Unsupported MOT Scene file.")
    data = read_workspace(encode(doc["workspace"]))
    data.update(queue_active=None,queue_paused=True,pending_cards=[])
    ids = set()
    for card in data["nodes"]:
        if not isinstance(card["id"],(str,int)) or card["id"] in ids:
            raise ValueError("Invalid or duplicate card ID.")
        ids.add(card["id"])
    rows = []
    for item in doc["approvals"]:
        if item["kind"] not in KINDS or not isinstance(item["payload"],dict):
            raise ValueError("Invalid approval.")
        rows.append((item["revision"],item["kind"],item["name"],
                     encode(item["payload"]).decode(),item["approved_utc"]))
    from uuid import uuid4
    pid = projects.add("scene-" + uuid4().hex[:16])
    projects.edit(pid, source.stem)
    dest = Path(projects.workspace(pid))
    twin = Twin(dest)
    created = []
    try:
        # Removed projects leave their files behind. Never reuse those files.
        for path in (dest,twin.path):
            path.touch(exist_ok=False)
            created.append(path)
        with closing(twin._open()) as db, db:
            db.executemany("INSERT INTO approvals(revision,kind,name,payload,approved_utc) VALUES(?,?,?,?,?)", rows)
        write_file(dest,encode(data))
        return pid
    except Exception:
        projects.remove(pid)
        for path in created:
            path.unlink(missing_ok=True)
        raise


def action(canvas, opening):
    from PySide6.QtWidgets import QFileDialog
    win = canvas.win
    if getattr(win,"nodes",None) is not canvas:
        win.toast("Use the main workspace for linked scenes.")
        return
    if any(getattr(n,"busy",False) for n in canvas.nodes):
        win.toast("Finish the running job first.")
        return
    if opening:
        path,_ = QFileDialog.getOpenFileName(win,"Open trusted scene as new project","","MOT Scene (*.motscene)")
    else:
        path,_ = QFileDialog.getSaveFileName(win,"Save linked scene · media stays in place",
                                             "Scene.motscene","MOT Scene (*.motscene)")
    if not path or not canvas.save():
        return
    try:
        if opening:
            pid = restore(win.projects,path)
            win.switch_project(pid)
            win.toast("Opened as a new project. Media links use the original locations.")
        else:
            if not path.lower().endswith(".motscene"):
                path += ".motscene"
            save_scene(canvas.store,path)
            win.toast("Scene saved. Keep linked media and camera files in place.")
    except Exception as exc:
        win.toast(f"Scene operation failed — {exc}")
