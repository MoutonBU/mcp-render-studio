"""Project approval history. Run python mot_twin.py --help."""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

KINDS = ("view", "material", "camera", "environment", "continuity")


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

def finishes(workspace):
    if not workspace:
        return "", 0
    db = Twin(workspace)
    if not db.path.exists():
        return "", 0
    try:
        with closing(db._open()) as conn:
            row = conn.execute(
                "SELECT payload, revision FROM approvals WHERE kind='material' "
                "AND name='Project finishes' ORDER BY revision DESC LIMIT 1"
            ).fetchone()
        return (json.loads(row[0])["text"], row[1]) if row else ("", 0)
    except (sqlite3.Error, KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Cannot read project finishes. {exc}") from exc


def finish_prompt(workspace):
    text, _ = finishes(workspace)
    if not text:
        return ""
    return ("\nApproved project finishes for visible surfaces only. "
            "Preserve geometry, framing and lighting. Do not add objects.\n" + text + "\n")


def edit_finishes(parent, workspace):
    from PySide6 import QtWidgets as W
    try:
        if not workspace:
            raise ValueError("Open a project first.")
        original, revision = finishes(workspace)
        draft = original
        while True:
            value, ok = W.QInputDialog.getMultiLineText(
                parent, "Project finishes",
                "Shared by Scene Lock and 360 renders in this project.\n"
                "Included in render prompts, including cloud requests.\n"
                "Example: Roof — charcoal standing seam. Clear to disable.\n"
                "Saving applies immediately, even if you cancel Scene Memory.", draft)
            if not ok or value.strip() == original:
                return
            if len(value.strip()) <= 800:
                Twin(workspace).approve("material", "Project finishes",
                                        {"text": value.strip()}, expected=revision)
                return
            W.QMessageBox.warning(parent, "Project finishes", "Use 800 characters or fewer.")
            draft = value
    except (OSError, sqlite3.Error, ValueError) as exc:
        W.QMessageBox.warning(parent, "Project finishes", str(exc))


def surface_colour(image, x, y):
    """Median RGB in a clipped 9x9 patch of the original image."""
    from statistics import median
    pixels = [image.pixelColor(i, j)
              for j in range(max(0, y-4), min(image.height(), y+5))
              for i in range(max(0, x-4), min(image.width(), x+5))]
    samples = [p.getRgb()[:3] for p in pixels if p.alpha() >= 128]
    return tuple(round(median(c)) for c in zip(*samples)) if samples else None


def finish_matches(master, rows, images):
    """Rank possible sample pairs. Coordinates refer to the original camera crop."""
    matches = []
    for row in rows:
        if row.get("status") == "hidden" or row.get("origin") != str(master):
            continue
        try:
            points = [tuple(map(float, row[key])) for key in ("uv", "target")]
            if not all(len(pt) == 2 and all(0 <= v < 1 for v in pt) for pt in points):
                continue
        except (TypeError, KeyError, ValueError):
            continue
        colours = [surface_colour(img, int(u*img.width()), int(v*img.height()))
                   for img, (u, v) in zip(images, points)]
        if None in colours:
            continue
        delta = max(abs(a-b) for a, b in zip(*colours))
        suffix = " (estimated)" if row.get("estimated") else ""
        matches.append((delta, str(row.get("name") or "Surface") + suffix, points))
    return sorted(matches, key=lambda match: match[0], reverse=True)


def compare_finishes(parent, master, rows=()):
    from PySide6 import QtWidgets as W, QtGui as G, QtCore as C
    path, _ = W.QFileDialog.getOpenFileName(
        parent, "Choose a render to compare", "", "Images (*.png *.jpg *.jpeg *.webp)")
    if not path:
        return
    dialog = W.QDialog(parent)
    dialog.setWindowTitle("Compare finishes · local")
    layout = W.QVBoxLayout(dialog)
    layout.addWidget(W.QLabel("Click the same surface in both images. Match lighting and avoid edges or reflections."))
    pair = W.QHBoxLayout()
    layout.addLayout(pair)
    result = W.QLabel("Samples use the median colour of a 9 × 9 pixel area.")
    layout.addWidget(result)
    samples = [None, None]
    panels = []

    class Panel(W.QWidget):
        def __init__(self, image, index):
            super().__init__()
            self.image, self.index = image, index
            self.point = None
            self.setMinimumSize(220, 180)
            self.setCursor(C.Qt.CursorShape.CrossCursor)

        def frame(self):
            size = self.image.size().scaled(self.size(), C.Qt.AspectRatioMode.KeepAspectRatio)
            rect = C.QRect(C.QPoint(), size)
            rect.moveCenter(self.rect().center())
            return rect

        def paintEvent(self, event):
            painter = G.QPainter(self)
            frame = self.frame()
            painter.drawImage(frame, self.image)
            if self.point is not None:
                u, v = self.point
                center = C.QPointF(frame.x()+u*frame.width(), frame.y()+v*frame.height())
                for colour, width in (("black", 4), ("white", 2)):
                    painter.setPen(G.QPen(G.QColor(colour), width))
                    painter.drawEllipse(center, 7, 7)
            painter.end()

        def mousePressEvent(self, event):
            r, pos = self.frame(), event.position()
            if not C.QRectF(r).contains(pos) or r.isEmpty():
                return
            u, v = (pos.x()-r.x())/r.width(), (pos.y()-r.y())/r.height()
            self.sample(u, v)

        def sample(self, u, v):
            self.point = u, v
            samples[self.index] = surface_colour(self.image, int(u*self.image.width()), int(v*self.image.height()))
            self.update()
            if None in samples:
                result.setText("Choose an opaque surface in each image.")
                return
            a, b = samples
            delta = max(abs(i-j) for i, j in zip(a, b))
            result.setText(f"Reference {G.QColor(*a).name()}    Render {G.QColor(*b).name()}    "
                           f"Largest RGB channel difference {delta}/255 · Lighting can affect this value.")

    for index, filename in enumerate((master, path)):
        reader = G.QImageReader(str(filename))
        reader.setAutoTransform(True)
        image = reader.read()
        if image.isNull():
            W.QMessageBox.warning(parent, "Compare finishes", reader.errorString())
            return
        column = W.QVBoxLayout()
        pair.addLayout(column, 1)
        column.addWidget(W.QLabel(("Approved reference", "Render")[index]))
        panels.append(Panel(image, index))
        column.addWidget(panels[-1], 1)
    matches = finish_matches(master, rows, [panel.image for panel in panels])
    if matches:
        choices = W.QComboBox()
        for delta, name, _ in matches:
            choices.addItem(f"{name} · original difference {delta}/255")

        def select(index):
            for panel, point in zip(panels, matches[index][2]):
                panel.sample(*point)

        choices.activated.connect(select)
        layout.insertWidget(0, choices)
        layout.insertWidget(1, W.QLabel("Suggested markers assume the render matches the target camera and crop. Click either image to refine."))
        select(0)
    else:
        layout.insertWidget(0, W.QLabel("No matching reference markers available. Select samples manually."))
    dialog.resize(960, 550)
    dialog.exec()


CUES = ("Character and wardrobe", "Props and products", "VFX and motion",
        "Lighting and environment", "Style and camera")


def continuity(workspace):
    if not workspace:
        return {}, 0
    db = Twin(workspace)
    if not db.path.exists():
        return {}, 0
    try:
        with closing(db._open()) as conn:
            row = conn.execute(
                "SELECT payload, revision FROM approvals WHERE kind='continuity' "
                "AND name='Project continuity' ORDER BY revision DESC LIMIT 1"
            ).fetchone()
        if not row:
            return {}, 0
        data = json.loads(row[0])
        if not isinstance(data, dict) or not isinstance(data.get("enabled"), bool):
            raise ValueError("Invalid continuity record")
        return data, row[1]
    except (sqlite3.Error, ValueError) as exc:
        raise ValueError(f"Cannot read project continuity. {exc}") from exc


def continuity_prompt(workspace):
    data, _ = continuity(workspace)
    if not data.get("enabled"):
        return ""
    cues = [f"{key}: {data[key]}" for key in CUES if data.get(key)]
    if not cues:
        return ""
    return "Maintain continuity where relevant. Do not introduce new subjects.\n" + "\n".join(cues)


def edit_continuity(parent, workspace):
    from PySide6 import QtWidgets as W
    try:
        if not workspace:
            raise ValueError("Open a project first.")
        data, revision = continuity(workspace)
        dialog = W.QDialog(parent)
        dialog.setWindowTitle("Project continuity")
        layout = W.QFormLayout(dialog)
        enabled = W.QCheckBox("Include in this project's image batch prompts")
        enabled.setChecked(data.get("enabled", False))
        layout.addRow(enabled)
        layout.addRow(W.QLabel("Enabled notes also go to cloud models. Untick to pause without losing notes."))
        fields = {}
        for key, example in zip(CUES, ("Pilot in a worn orange flight suit", "White helmet with blue stripe",
                                       "Smoke drifts left, sparks fade quickly", "Cold rim light from behind",
                                       "35 mm lens, fine film grain")):
            field = W.QLineEdit()
            field.setMaxLength(180)
            field.setPlaceholderText(example)
            field.setText(data.get(key, ""))
            fields[key] = field
            layout.addRow(key, field)
        buttons = W.QDialogButtonBox(W.QDialogButtonBox.Save | W.QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addRow(buttons)
        if dialog.exec():
            values = {k: f.text().strip() for k, f in fields.items() if f.text().strip()}
            values["enabled"] = enabled.isChecked()
            if values != data:
                Twin(workspace).approve("continuity", "Project continuity", values, expected=revision)
    except (ValueError, OSError, sqlite3.Error) as exc:
        W.QMessageBox.warning(parent, "Project continuity", str(exc))


def shot_delta(reference, render):
    """Maximum visible channel change including alpha, in 8-bit display space."""
    import numpy as np
    if reference.shape != render.shape or reference.ndim != 3 or reference.shape[-1] != 4:
        raise ValueError("Use two matching RGBA frames.")
    def visible(frame):
        data = frame.astype(np.uint16)
        data[:, :, :3] = (data[:, :, :3] * data[:, :, 3:] + 127) // 255
        return data.astype(np.int16)
    return np.abs(visible(reference) - visible(render)).max(axis=2).astype(np.uint8)


def inspect_shot(parent):
    import numpy as np
    from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
    dialog = W.QDialog(parent)
    dialog.setWindowTitle("Shot comparison · local")
    layout = W.QVBoxLayout(dialog)
    images, names = [], []
    for role in ("reference", "render"):
        path, _ = W.QFileDialog.getOpenFileName(
            parent, "Choose " + role, "", "Stills (*.png *.jpg *.jpeg *.webp *.bmp)")
        if not path:
            return
        reader = G.QImageReader(path)
        reader.setAutoTransform(True)
        image = reader.read()
        if image.isNull():
            W.QMessageBox.warning(parent, "Shot comparison", reader.errorString())
            return
        size = image.size()
        if images:
            if abs((size.width()/size.height()) / aspect - 1) > .005:
                W.QMessageBox.warning(parent, "Shot comparison", "Match the camera crop and aspect ratio first.")
                return
        else:
            aspect = size.width()/size.height()
            target = size.scaled(1280, 1280, C.Qt.KeepAspectRatio) if max(size.width(),size.height()) > 1280 else size
        image = image.scaled(target, C.Qt.IgnoreAspectRatio, C.Qt.SmoothTransformation)
        image = image.convertToFormat(G.QImage.Format_RGBA8888)
        images.append(np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.width(), 4).copy())
        names.append(Path(path).name)
    delta = shot_delta(*images)
    h, w = delta.shape
    caption = W.QLabel()
    caption.setTextFormat(C.Qt.PlainText)
    caption.setText("Reference  " + names[0] + "    /    Render  " + names[1])
    caption.setWordWrap(True)
    layout.addWidget(caption)
    mode = W.QComboBox()
    mode.addItems(["Difference overlay", "Reference", "Render"])
    layout.addWidget(mode)
    preview = W.QLabel()
    preview.setAlignment(C.Qt.AlignCenter)
    layout.addWidget(preview)
    slider = W.QSlider(C.Qt.Horizontal)
    slider.setRange(0, 255)
    slider.setValue(24)
    layout.addWidget(slider)
    summary = W.QLabel()
    layout.addWidget(summary)
    layout.addWidget(W.QLabel("Yellow to red indicates increasing change. Motion, exposure and crop shifts count too."))

    def refresh():
        limit = slider.value()
        mask = delta > limit
        index = mode.currentIndex()
        if index:
            frame = images[index-1]
        else:
            frame = images[1].copy()
            frame[:, :, :3] //= 2
            frame[mask] = [255, 0, 0, 255]
            frame[:, :, 1][mask] = 255 - delta[mask]
        view = G.QImage(frame.data, w, h, w*4, G.QImage.Format_RGBA8888)
        preview.setPixmap(G.QPixmap.fromImage(view).scaled(800, 420, C.Qt.KeepAspectRatio, C.Qt.SmoothTransformation))
        summary.setText(f"{w} × {h} preview · {mask.mean():.2%} of pixels exceed {limit}/255 in any channel")

    slider.valueChanged.connect(refresh)
    mode.currentIndexChanged.connect(refresh)
    refresh()
    dialog.exec()
