"""Video Timeline: fades.

Pick a clip in the row and set how long its picture and sound fade in and out, and how long it cross-fades into the clip before it (plain clips; made clips already dissolve over the frames they share).
The values are kept on the clip, saved with the project, and applied when the row is joined (picture and sound together)."""
from PySide6.QtWidgets import QDoubleSpinBox, QHBoxLayout, QLabel, QWidget

import node_timeline as T

_orig_build = T.TimelineNode.build_panel


def _spin(tip):
    sp = QDoubleSpinBox()
    sp.setRange(0.0, 5.0)
    sp.setSingleStep(0.25)
    sp.setDecimals(2)
    sp.setSuffix(" s")
    sp.setToolTip(tip)
    sp.setFixedWidth(78)
    return sp


def _load(self):
    r = self.lst.currentRow()
    it = self.items[r] if 0 <= r < len(self.items) else None
    for sp, key in ((self.fade_in_sp, "fade_in"), (self.fade_out_sp, "fade_out"), (self.xfade_sp, "xfade")):
        sp.blockSignals(True)
        sp.setValue(float(it.get(key, 0) or 0) if it else 0.0)
        sp.setEnabled(it is not None)
        sp.blockSignals(False)


def _store(self, key, v):
    r = self.lst.currentRow()
    if 0 <= r < len(self.items):
        if v > 0:
            self.items[r][key] = float(v)
        else:
            self.items[r].pop(key, None)
        self.canvas.touch()


def build_panel(self):
    _orig_build(self)
    row = QWidget()
    hl = QHBoxLayout(row)
    hl.setContentsMargins(0, 0, 0, 0)
    hl.addWidget(QLabel("Fade:"))
    self.fade_in_sp = _spin("How long the picked clip's picture and sound fade in from black and silence at its start.")
    self.fade_out_sp = _spin("How long the picked clip's picture and sound fade out to black and silence at its end.")
    self.xfade_sp = _spin("A cross fade into the picked clip from the clip before it (picture and sound). Clips made here already dissolve over the frames they share.")
    for lab, sp, key in (("in", self.fade_in_sp, "fade_in"), ("out", self.fade_out_sp, "fade_out"), ("cross", self.xfade_sp, "xfade")):
        hl.addWidget(QLabel(lab))
        hl.addWidget(sp)
        sp.valueChanged.connect(lambda v, k=key, s=self: _store(s, k, v))
    hl.addStretch(1)
    self.vbox.insertWidget(max(0, self.vbox.indexOf(self.h3)), row)
    self.lst.currentRowChanged.connect(lambda _=0, s=self: _load(s))
    _load(self)


_orig_refresh = T.TimelineNode.refresh


def refresh(self, keep=None):
    _orig_refresh(self, keep)
    if hasattr(self, "fade_in_sp"):
        _load(self)                                  # the list signals are blocked while it is rebuilt, so load the fade values here


T.TimelineNode.refresh = refresh
T.TimelineNode.PANEL_H = T.TimelineNode.PANEL_H + 34
T.TimelineNode.build_panel = build_panel
