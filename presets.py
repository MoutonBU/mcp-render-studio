"""Presets for the Depth of field and Lens FX dialogs: a few built-in looks plus your own, saved by name in the program's data folder.
A preset holds the look only (lens, aperture shape, bloom, glare...). It never holds the focus spot or a picture path that belongs to one card."""
import json
import os

from PySide6.QtWidgets import QComboBox, QHBoxLayout, QInputDialog, QLabel, QMessageBox, QPushButton, QWidget

BUILTIN = {
    "dof": {
        "Interior, gentle": dict(lens="f4", blades=7, round=0.5, rot=0.0, hl=0.6, edge=0.1, aniso=0.0, cat=0.0, glass=0.35, frost=0.0),
        "Interior, shallow": dict(lens="f28", blades=7, round=0.4, rot=0.0, hl=0.8, edge=0.15, aniso=0.0, cat=0.15, glass=0.35, frost=0.0),
        "Portrait, wide open": dict(lens="f14", blades=9, round=0.9, rot=0.0, hl=1.0, edge=0.2, aniso=0.0, cat=0.35, glass=0.35, frost=0.0),
        "Cat's eye, vintage": dict(lens="f12", blades=0, round=1.0, rot=0.0, hl=1.0, edge=0.35, aniso=0.0, cat=0.85, glass=0.35, frost=0.0),
        "Cinema anamorphic": dict(lens="f2", blades=0, round=1.0, rot=0.0, hl=1.2, edge=0.0, aniso=0.6, cat=0.4, glass=0.35, frost=0.0),
        "Macro / detail": dict(lens="macro", blades=7, round=0.5, rot=0.0, hl=0.8, edge=0.1, aniso=0.0, cat=0.0, glass=0.35, frost=0.0),
    },
    "lensfx": {
        "Soft bloom": dict(weight=0.35, intensity=1.0, threshold=0.78, size=14.0, bloom=0.9, flare=0.0, streak=0.5),
        "Window glare": dict(weight=0.45, intensity=1.2, threshold=0.82, size=16.0, bloom=0.5, sides=6, streak=0.3, flare=0.1, disp=0.25),
        "Starburst": dict(weight=0.6, intensity=1.5, threshold=0.88, size=22.0, bloom=0.2, sides=8, streak=0.1, flare=0.0, disp=0.35),
        "Lens flare": dict(weight=0.5, intensity=1.3, threshold=0.85, size=14.0, bloom=0.4, sides=7, flare=0.6, disp=0.3),
        "Dusty vintage": dict(weight=0.5, intensity=1.1, threshold=0.78, size=14.0, bloom=0.6, sides=6, streak=0.4, flare=0.2, scratch=0.4, dust=0.5, disp=0.4),
    },
}


def _file(kind):
    import mot_studio_render as M
    return os.path.join(M.DATA_DIR, "presets_%s.json" % kind)


def load_user(kind):
    try:
        with open(_file(kind), "r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _save_user(kind, d):
    try:
        os.makedirs(os.path.dirname(_file(kind)), exist_ok=True)
        with open(_file(kind), "w", encoding="utf-8") as f:
            json.dump(d, f, indent=1)
        return True
    except Exception:
        return False


class PresetBar(QWidget):
    """A row: Preset [list]  Save as...  Delete. get() returns the dialog's current look as a dict, put(d) sets the dialog to a look."""

    def __init__(self, kind, get, put, parent=None):
        super().__init__(parent)
        self.kind, self.get, self.put = kind, get, put
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.addWidget(QLabel("Preset:"))
        self.box = QComboBox()
        self.box.setMinimumWidth(200)
        self.box.setToolTip("Built-in looks and the ones you saved. Choosing one sets every control of this dialog; you can still change them after.")
        h.addWidget(self.box)
        self.sv = QPushButton("Save as...")
        self.sv.setToolTip("Save the settings as they are now under a name.")
        self.dl = QPushButton("Delete")
        self.dl.setToolTip("Delete the chosen preset of your own (the built-in ones stay).")
        h.addWidget(self.sv)
        h.addWidget(self.dl)
        h.addStretch(1)
        self.fill()
        self.box.activated.connect(self._pick)
        self.sv.clicked.connect(self._save)
        self.dl.clicked.connect(self._del)

    def fill(self, select=""):
        self.box.blockSignals(True)
        self.box.clear()
        self.box.addItem("Choose a preset...", None)
        for n in BUILTIN[self.kind]:
            self.box.addItem(n, ("b", n))
        for n in load_user(self.kind):
            self.box.addItem("★ " + n, ("u", n))
        if select:
            i = self.box.findText("★ " + select)
            self.box.setCurrentIndex(max(0, i))
        self.box.blockSignals(False)

    def _pick(self, _i):
        d = self.box.currentData()
        if not d:
            return
        src = BUILTIN[self.kind] if d[0] == "b" else load_user(self.kind)
        if d[1] in src:
            self.put(dict(src[d[1]]))

    def _save(self, *_a):
        name, ok = QInputDialog.getText(self, "Save preset", "Name for this preset:")
        name = (name or "").strip()
        if not ok or not name:
            return
        u = load_user(self.kind)
        if name in u and QMessageBox.question(self, "Save preset", "A preset called '%s' exists. Replace it?" % name) != QMessageBox.StandardButton.Yes:
            return
        u[name] = self.get()
        if not _save_user(self.kind, u):
            QMessageBox.warning(self, "Save preset", "The preset could not be saved.")
            return
        self.fill(name)

    def _del(self, *_a):
        d = self.box.currentData()
        if not d or d[0] != "u":
            QMessageBox.information(self, "Delete preset", "Choose one of your own presets (marked with a star) to delete.")
            return
        u = load_user(self.kind)
        u.pop(d[1], None)
        _save_user(self.kind, u)
        self.fill()
