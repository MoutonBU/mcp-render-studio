"""The Upscale options panel of the Video Timeline: size, detail, upscaler, hold people still, face close-ups, which reference pictures are used, and Try 2 seconds first."""
import look as _palette
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QSlider, QSpinBox, QVBoxLayout

import node_media

STYLE = ("QDialog{background:#121110;} QLabel{color:#eceef0;} QCheckBox{color:#eceef0;} QListWidget{background:#0c0b0a;color:#eceef0;border:1px solid #3a352b;}"
         "QPushButton{background:#1c1a16;color:#eceef0;border:1px solid #3a352b;padding:6px 14px;} QPushButton#go{background:#b39a55;color:#121110;font-weight:700;}"
         "QComboBox,QDoubleSpinBox{background:#0c0b0a;color:#eceef0;border:1px solid #3a352b;padding:3px;}")


def _row(label, w, tip=""):
    r = QHBoxLayout()
    t = QLabel(label)
    t.setMinimumWidth(150)
    r.addWidget(t)
    r.addWidget(w, 1)
    if tip:
        w.setToolTip(tip)
    return r


def show(g):
    d = QDialog(g.canvas.window())
    d.setWindowTitle("Upscale options")
    d.setStyleSheet(_palette.theme_qss(STYLE))
    d.setMinimumWidth(520)
    v = QVBoxLayout(d)
    v.addWidget(QLabel(_palette.theme_qss("<b style='color:#b39a55;font-size:15px;'>Upscale clip</b><br><span style='color:#8a8f98;'>Pick the clip on the timeline first. Everything here is also used by the Upscale clip button.</span>")))
    try:
        import timeline_upscale
        dt = timeline_upscale.detect_text(g.canvas, g)
    except Exception:
        dt = ""
    if dt:
        ml = QLabel(dt)
        ml.setWordWrap(True)
        ml.setStyleSheet(_palette.theme_qss("color:#b39a55;"))
        v.addWidget(ml)
    from PySide6.QtWidgets import QPlainTextEdit
    import mot_studio_render as M
    import topaz_up
    tz = QPlainTextEdit()
    tz.setPlaceholderText("Only for Detail = Topaz Video. In Topaz Video set up the model on a short clip, press Ctrl+Shift+E, copy the FFmpeg command and paste it here.")
    tz.setPlainText(M.SETTINGS.get("topaz_cmd", ""))
    tz.setFixedHeight(64)
    v.addLayout(_row("Topaz command", tz, "The FFmpeg command Topaz shows (Ctrl+Shift+E). This program replaces the input and output files and runs it with Topaz's own ffmpeg. The model and size come from the command."))
    tx_ = topaz_up.find_exe(M.SETTINGS)
    tl_ = QLabel(("Topaz found: " + tx_) if tx_ else "Topaz's ffmpeg.exe was not found in the usual folders. Install Topaz Video, or set \"topaz_ffmpeg\" in settings.json.")
    tl_.setWordWrap(True)
    tl_.setStyleSheet("color:#8a8f98;font-size:11px;")
    v.addWidget(tl_)
    size = QDoubleSpinBox()
    size.setRange(1.1, 4.0)
    size.setSingleStep(0.1)
    size.setPrefix("x ")
    size.setValue(g.up_scale.value())
    v.addLayout(_row("Size", size, "1.2, 1.5, 2 ... any value from 1.1 to 4. Smaller is faster and lighter on the computer."))
    stp = QSpinBox()
    stp.setRange(1, 3)
    stp.setValue(g.up_steps.value())
    v.addLayout(_row("Steps", stp, "Stepped latent upscaling with MiniMax H3: 1 = one jump. 2 or 3 = the size grows in smaller jumps inside the latent space, with a light redraw of the detail after each (sharper fine detail on big sizes, slower)."))
    det = QComboBox()
    det.addItems(["Faithful: only sharpens", "Balanced (default)", "Maximum: most detail, slower", "Crisp: NVIDIA Open-H3 refiner (Tela only; needs Get extra H3 LoRAs)", "Topaz Video: command, runs by itself (Proteus...)", "Send to Topaz Video (opens the app, e.g. Starlight Precise 2.6)", "Topaz Proteus 4 · 2× local (NVIDIA)"])
    import starlight
    det.addItems(["Send to " + name for name in starlight.MODELS])
    det.setCurrentIndex(g.up_detail.currentIndex())
    v.addLayout(_row("Detail", det))
    note = QLabel("Proteus 4 uses installed Topaz weights and NVIDIA encoding. Fixed 2× size, no extra H3 or Finish pass.")
    note.setWordWrap(True)
    note.setVisible(det.currentIndex()==6)
    det.currentIndexChanged.connect(lambda index: note.setVisible(index==6))
    v.addWidget(note)
    def detail_changed(index):
        if starlight.choice(index):
            note.setText("Select " + starlight.choice(index) + " in Topaz after the clip opens. Choose Device for local export. Cloud exports can cost credits.")
        else:
            note.setText("Proteus 4 uses installed Topaz weights and NVIDIA encoding. Fixed 2× size, no extra H3 or Finish pass.")
        note.setVisible(index >= 6)
        for control in (size,stp):
            control.setEnabled(index < 4)
        tz.setEnabled(index == 4)
    det.currentIndexChanged.connect(detail_changed)
    detail_changed(det.currentIndex())
    upk = QComboBox()
    for i in range(g.upk.count()):
        upk.addItem(g.upk.itemText(i))
    upk.setCurrentIndex(g.upk.currentIndex())
    v.addLayout(_row("Upscaler", upk))
    til = QComboBox()
    for i in range(g.up_tiles.count()):
        til.addItem(g.up_tiles.itemText(i))
    til.setCurrentIndex(g.up_tiles.currentIndex())
    v.addLayout(_row("Tiles", til, "Upscale a big picture in overlapping pieces with soft seams: more detail in every part, less memory. Slower, since each piece is a full upscale."))
    hold = QSlider(Qt.Orientation.Horizontal)
    hold.setRange(0, 100)
    hold.setValue(g.up_hold.value())
    hl = QLabel("%d %%" % hold.value())
    hold.valueChanged.connect(lambda x: hl.setText("%d %%" % x))
    hr = _row("Hold people still", hold, "Inside every person the picture stays the original (enlarged and sharpened), so they cannot morph or drift while walking. 0 = off.")
    hr.addWidget(hl)
    v.addLayout(hr)
    mt = QSlider(Qt.Orientation.Horizontal)
    mt.setRange(0, 100)
    mt.setValue(g.up_match.value())
    ml = QLabel("%d %%" % mt.value())
    mt.valueChanged.connect(lambda x: ml.setText("%d %%" % x))
    mr = _row("Source matching", mt, "How closely the upscale follows your original clip: its shapes, colours and brightness stay, and only fine detail is added. Higher = truer and crisper, 0 = off.")
    mr.addWidget(ml)
    v.addLayout(mr)
    tx = QComboBox()
    tx.addItems([g.calm.itemText(i) for i in range(g.calm.count())])
    tx.setCurrentIndex(g.calm.currentIndex())
    tx.setToolTip("The last pass on the upscaled clip (the same choice as in Finish). The Texture choices fight the plastic, mushy look: noise is steadied over time, edges and pores get back local contrast, and a fine film grain is laid on top.")
    v.addLayout(_row("Texture / flicker", tx, "The last pass on the upscaled clip (the same choice as in Finish). The Texture choices fight the plastic, mushy look of people and surfaces."))
    pt = QSlider(Qt.Orientation.Horizontal)
    pt.setRange(0, 100)
    pt.setValue(g.up_ptex.value())
    ptl = QLabel("%d %%" % pt.value())
    pt.valueChanged.connect(lambda x: ptl.setText("%d %%" % x))
    ptr = _row("Person detail (SAM 3)", pt, "SAM 3 finds every person and follows them through the clip. Only inside them, skin, hair and clothes get their fine texture back (local contrast and a fine grain), against a plastic look. 0 = off.")
    ptr.addWidget(ptl)
    v.addLayout(ptr)
    faces = QCheckBox("Face close-ups from my reference pictures")
    faces.setChecked(g.up_faces.isChecked())
    v.addWidget(faces)
    far = QCheckBox("Fix distant faces (Tela engine: re-draws small faces in wide shots at high detail)")
    far.setChecked(g.up_far.isChecked())
    v.addWidget(far)
    mats = QCheckBox("Material close-ups (roof, stone, timber) from my reference pictures")
    mats.setChecked(g.up_mats.isChecked())
    v.addWidget(mats)
    fast = QCheckBox("Fast: one piece, no material close-ups, lightest refine")
    fast.setChecked(g.up_fast.isChecked())
    fast.setToolTip("Skips the material close-ups and the tiles and uses the lightest detail level. A little quicker and a little less detailed. The face close-ups stay.")
    v.addWidget(fast)
    v.addWidget(QLabel("Reference pictures used (untick one to leave it out):"))
    lst = QListWidget()
    lst.setMaximumHeight(120)
    try:
        pics = node_media.pics_in(g.canvas, g)[:9]
    except Exception:
        pics = []
    for p in pics:
        it = QListWidgetItem(p.title)
        it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        it.setCheckState(Qt.CheckState.Unchecked if p.title in g.up_off else Qt.CheckState.Checked)
        lst.addItem(it)
    if not pics:
        lst.addItem("No pictures are connected to this card.")
    v.addWidget(lst)

    def apply():
        M.SETTINGS["topaz_cmd"] = tz.toPlainText().strip()
        M.save_settings()
        g.up_scale.setValue(size.value())
        g.up_steps.setValue(stp.value())
        g.up_detail.setCurrentIndex(det.currentIndex())
        g.upk.setCurrentIndex(upk.currentIndex())
        g.up_hold.setValue(hold.value())
        g.up_tiles.setCurrentIndex(til.currentIndex())
        g.up_match.setValue(mt.value())
        g.up_faces.setChecked(faces.isChecked())
        g.up_far.setChecked(far.isChecked())
        g.up_mats.setChecked(mats.isChecked())
        g.up_fast.setChecked(fast.isChecked())
        g.calm.setCurrentIndex(tx.currentIndex())
        g.up_ptex.setValue(pt.value())
        g.up_off = [lst.item(i).text() for i in range(lst.count()) if pics and lst.item(i).checkState() == Qt.CheckState.Unchecked]
        g.canvas.touch()
    row = QHBoxLayout()
    row.addStretch(1)
    for text, trial, name in (("Try 2 seconds first", True, ""), ("Upscale clip", False, "go")):
        b = QPushButton(text)
        if name:
            b.setObjectName(name)
        b.clicked.connect(lambda _=False, t=trial: (apply(), d.accept(), __import__("node_timeline_edit")._up_clip(g, t)))
        row.addWidget(b)
    star = QPushButton("Starlight / Import…")
    star.clicked.connect(lambda: (apply(),d.accept(),starlight.show(g)))
    row.addWidget(star)
    cl = QPushButton("Close")
    cl.clicked.connect(lambda: (apply(), d.accept()))
    row.addWidget(cl)
    v.addLayout(row)
    g._up_panel = d
    d.show()
