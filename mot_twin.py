"""Project approval history. Run python mot_twin.py --help."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

KINDS = ("view", "material", "camera", "environment")


class Twin:
    def __init__(self, workspace):
        self.path = Path(workspace).resolve().with_suffix(".twin.sqlite3")

    def _open(self):
        db = sqlite3.connect(self.path, timeout=10)
        db.execute("""CREATE TABLE IF NOT EXISTS approvals (
            revision INTEGER PRIMARY KEY, kind TEXT NOT NULL, name TEXT NOT NULL,
            payload TEXT NOT NULL, approved_utc TEXT DEFAULT CURRENT_TIMESTAMP)""")
        return db

    def approve(self, kind, name, payload, *, expected=None):
        """Pass the last seen revision (0 for new) to reject stale edits."""
        name = name.strip()
        if kind not in KINDS or not name or not isinstance(payload, dict) or not payload:
            raise ValueError("Provide a supported kind, name and nonempty JSON object")
        data = json.dumps(payload, allow_nan=False, ensure_ascii=False)
        with closing(self._open()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            current = db.execute(
                "SELECT COALESCE(MAX(revision),0) FROM approvals WHERE kind=? AND name=?",
                (kind, name)).fetchone()[0]
            if expected is not None and current != expected:
                raise ValueError(f"Approval changed. Reload revision {current}")
            return db.execute(
                "INSERT INTO approvals(kind,name,payload) VALUES(?,?,?)",
                (kind, name, data)).lastrowid

    def records(self, history=False):
        if not self.path.exists():
            return []
        sql = "SELECT revision, kind, name, payload, approved_utc FROM approvals"
        if not history:
            sql += " WHERE revision IN (SELECT MAX(revision) FROM approvals GROUP BY kind,name)"
        with closing(self._open()) as db:
            return [dict(revision=r, kind=k, name=n, payload=json.loads(p), approved_utc=t)
                    for r,k,n,p,t in db.execute(sql + " ORDER BY revision DESC")]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path, help="Unique project workspace JSON path")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("show")
    commands.add_parser("history")
    add = commands.add_parser("approve")
    add.add_argument("kind", choices=KINDS)
    add.add_argument("name")
    add.add_argument("file", type=Path, help="JSON object containing approval details")
    add.add_argument("--expected", type=int)
    args = parser.parse_args()
    twin = Twin(args.workspace)
    try:
        if args.command == "approve":
            value = json.loads(args.file.read_text(encoding="utf-8-sig"))
            print(twin.approve(args.kind, args.name, value, expected=args.expected))
        else:
            print(json.dumps(twin.records(args.command == "history"), indent=2))
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.error(str(error))


def record(workspace, source, key, details):
    try:
        if not workspace:
            raise ValueError("No active workspace")
        db = Twin(workspace)
        name = f"{source} {key}"
        if "face" in details:
            name += f" / face {details['face']}"
        db.approve("view", name, details)
    except (ValueError, TypeError, OSError, sqlite3.Error) as exc:
        return f"Saved, but approval history was unavailable. {exc}"


def describe_revision(row):
    data = row["payload"]
    heading = f"#{row['revision']}  {row['approved_utc']}  {row['name']}"
    if "master" in data:
        lines = ["Reference: " + str(data["master"])]
        lines.extend("Approved view: " + str(p) for p in data.get("approved", []))
    elif "image" in data:
        lines = ["Approved image: " + str(data["image"])]
    else:
        lines = [f"{k}: {v}" for k, v in data.items()]
    return "\n".join([heading] + lines)


def show_history(parent, workspace):
    from PySide6 import QtWidgets as W
    try:
        rows = Twin(workspace).records(history=True) if workspace else []
    except (ValueError, TypeError, OSError, sqlite3.Error) as exc:
        W.QMessageBox.warning(parent, "Approval history", str(exc))
        return
    dialog = W.QDialog(parent)
    dialog.setWindowTitle("Project approval history · UTC")
    dialog.resize(760, 440)
    text = W.QPlainTextEdit(dialog)
    text.setReadOnly(True)
    text.setPlainText("\n\n".join(map(describe_revision, rows))
                      or "No recorded approvals in this workspace.")
    W.QVBoxLayout(dialog).addWidget(text)
    dialog.exec()
