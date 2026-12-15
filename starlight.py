"""Prepare a local, model-labelled clip for Topaz Video and import the user's export."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

# Keep these indices stable. Existing up_detail indices 0 through 6 are saved in projects.
FIRST = 7
MODELS = ("Starlight Precise 2.6", "Starlight Mini", "Starlight Sharp", "Starlight Fast 3", "Starlight HQ")


def choice(index):
    return MODELS[index-FIRST] if FIRST <= index < FIRST+len(MODELS) else None


def selected(node):
    view = node.tl_view
    clip = view.get(view.sel) if view.sel is not None else None
    if clip:
        return dict(clip) if clip["track"].startswith("V") else None
    row = node.lst.currentRow()
    if 0 <= row < len(node.items):
        return {"path":node.items[row]["path"], "in":0, "dur":None}
    return None


def root():
    return Path.home() / "Videos" / "MOT Studio Render" / "To Topaz"


def prepare(clip, model, trial, base=None):
    """Each send owns a folder, so repeated tests cannot overwrite earlier exports."""
    import node_media
    if model not in MODELS:
        raise ValueError("Choose a Starlight model.")
    src = Path(clip["path"])
    if not src.is_file():
        raise FileNotFoundError("The selected source clip is missing.")
    offset = float(clip.get("in",0))
    length = clip.get("dur")
    trimmed = offset > 0 or (length and (not clip.get("src") or length < clip["src"]-.001))
    base = Path(base or root()) / model
    base.mkdir(parents=True,exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="Test-" if trial else "Clip-",dir=base))
    name = src.stem[:54] + " - " + model
    if not trial and not trimmed:
        return Path(shutil.copy2(src, folder / (name + src.suffix)))
    duration = min(2.,length or 2.) if trial else length
    dest = folder / (name + (" - test" if trial else "") + ".mp4")
    args = ["-ss",str(offset),"-i",str(src)]
    if duration:
        args += ["-t",str(duration)]
    node_media.run_ffmpeg(args+["-map","0:v:0","-map","0:a:0?","-c:v","libx264","-preset","fast",
                                "-crf","12","-pix_fmt","yuv420p","-c:a","aac","-b:a","192k",str(dest)],3600)
    return dest


def send(node, trial=False):
    import topaz_up
    import node_media
    import mot_studio_render as studio
    model = choice(node.up_detail.currentIndex())
    clip = selected(node)
    if not model or not clip:
        node.status.setText("Select a video clip and a Starlight model first.")
        return False
    if node.busy:
        return False
    exe = topaz_up.gui_exe(studio.SETTINGS)
    if not exe:
        node.status.setText("Topaz Video was not found. Check its installation.")
        return False
    def work(progress):
        progress("Preparing " + model + "…")
        path = prepare(clip,model,trial)
        if node.canvas._stopped:
            raise RuntimeError("Stopped.")
        subprocess.Popen([exe,str(path)],cwd=os.path.dirname(exe))
        return str(path)
    def ready(path):
        node._starlight_folder = str(Path(path).parent)
    return node_media.local_call(node.canvas,node,work,ready,
        "In Topaz select " + model + ", choose Device and export. Use Import Topaz export to add it as a new clip.")


def show(node):
    from PySide6 import QtWidgets as W
    import node_timeline_edit as edit
    dialog = W.QDialog(node.canvas.window())
    dialog.setWindowTitle("MOT Studio  /  Starlight")
    dialog.setFixedWidth(520)
    box = W.QVBoxLayout(dialog)
    box.setContentsMargins(24,22,24,22)
    box.setSpacing(14)
    heading = W.QLabel("Topaz Starlight")
    heading.setStyleSheet("font-size:21px;font-weight:700;")
    box.addWidget(heading)
    clip = selected(node)
    filename = W.QLabel(Path(clip["path"]).name if clip else "Select a video on the timeline to send it.")
    filename.setWordWrap(True)
    box.addWidget(filename)
    pick = W.QComboBox()
    pick.addItems(MODELS)
    pick.setCurrentIndex(max(0,node.up_detail.currentIndex()-FIRST))
    box.addWidget(pick)
    note = W.QLabel()
    note.setWordWrap(True)
    box.addWidget(note)
    def explain():
        note.setText("MOT prepares a labelled copy of the selected footage. In Topaz Video, select " +
                     pick.currentText() + " and export using Device. Check availability in Model Manager. Cloud exports may cost credits.")
    pick.currentTextChanged.connect(explain)
    explain()
    row = W.QHBoxLayout()
    box.addLayout(row)
    def launch(trial):
        node.up_detail.setCurrentIndex(FIRST+pick.currentIndex())
        node.canvas.touch()
        node.canvas._stopped = False
        dialog.accept()
        send(node,trial)
    for title,trial in (("Send 2-second test",True),("Send selected clip",False)):
        b = W.QPushButton(title)
        b.setProperty("accent",not trial)
        b.setEnabled(bool(clip) and not node.busy)
        b.clicked.connect(lambda checked=False,t=trial:launch(t))
        row.addWidget(b)
    back = W.QPushButton("Import Topaz export as a new clip…")
    back.setEnabled(not node.busy)
    def receive():
        path,_ = W.QFileDialog.getOpenFileName(dialog,"Import Topaz export",
            getattr(node,"_starlight_folder",str(root())), "Video (*.mp4 *.mov *.mkv *.m4v *.webm *.avi)")
        if path:
            dialog.accept()
            edit._tl_add(node,[path])
            edit._tl_fit(node)
    back.clicked.connect(receive)
    box.addWidget(back)
    dialog.exec()
    dialog.deleteLater()
