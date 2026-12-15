"""Local Starlight processing through the installed Neuroserver command line."""
import json
import time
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


def prepare(clip, model, trial, base):
    """Keep trims and previews isolated from the original."""
    import node_media
    if model not in MODELS:
        raise ValueError("Choose a Starlight model.")
    src = Path(clip["path"])
    if not src.is_file():
        raise FileNotFoundError("The selected source clip is missing.")
    offset = float(clip.get("in",0))
    length = clip.get("dur")
    trimmed = offset > 0 or (length and (not clip.get("src") or length < clip["src"]-.001))
    base = Path(base) / model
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


# Neuroserver's filter names differ from its on-disk package names.
FILTERS = dict(zip(MODELS, ("slp-26", "astra", "astrasharp", "slf-3", "astrahq")))
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def engine(settings):
    import topaz_up
    exe = topaz_up.find_exe(settings)
    home = Path(exe).parent
    runner = home / "neuroserver" / "neuroserver.exe"
    probe = home / "ffprobe.exe"
    if not exe or not runner.is_file() or not probe.is_file():
        raise RuntimeError("The local Topaz video engine or FFprobe is missing.")
    env = topaz_up.model_env(exe)
    store = Path(env.get("TVAI_MODEL_DATA_DIR", "")) / "models"
    if not store.is_dir():
        raise RuntimeError("Local Starlight models were not found.")
    env.update(TOPAZ_MODEL_STORE=str(store), PATH=str(home)+os.pathsep+env.get("PATH",""))
    return runner, probe, env


def require_offline():
    # Enumerate interfaces locally. Never ping an external address to check connectivity.
    from PySide6.QtNetwork import QNetworkInterface
    flags = QNetworkInterface.InterfaceFlag
    interfaces = QNetworkInterface.allInterfaces()
    if not interfaces:
        raise RuntimeError("Cannot verify offline status. Starlight is blocked.")
    for interface in interfaces:
        state = interface.flags()
        if state & flags.IsRunning and not state & flags.IsLoopBack:
            raise RuntimeError("Starlight is offline only. An active network adapter was detected.")


def description(model):
    return model + " · Offline only · up to 2× (4K maximum). Requires a disconnected PC, installed weights and a valid cached Topaz licence. No cloud fallback."


def info(probe, path):
    raw = subprocess.check_output([str(probe), "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,avg_frame_rate,nb_frames,codec_name,pix_fmt",
        "-of", "json", str(path)], timeout=60, creationflags=FLAGS, stderr=subprocess.DEVNULL)
    stream = json.loads(raw)["streams"][0]
    if not stream.get("nb_frames","").isdigit():
        count = subprocess.check_output([str(probe), "-v", "error", "-select_streams", "v:0",
            "-count_frames", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(path)],
            timeout=1800, creationflags=FLAGS, stderr=subprocess.DEVNULL)
        stream["nb_frames"] = int(count.strip())
    return stream


def target(w, h):
    scale = min(2,3840/max(w,h),2160/min(w,h))
    return tuple(max(2,round(n*scale/2)*2) for n in (w,h))


def render(clip, model, trial, dst, settings, progress, stopped):
    import node_media
    require_offline()
    runner, probe, env = engine(settings)
    cache = Path(os.environ.get("LOCALAPPDATA", tempfile.gettempdir())) / "MOT Studio Render" / "Starlight"
    cache.mkdir(parents=True,exist_ok=True)
    progress("Preparing " + model + "…")
    with tempfile.TemporaryDirectory() as folder:
        src = prepare(clip,model,trial,folder).resolve()
        raw = Path(folder)/"enhanced.mp4"
        meta = info(probe,src)
        frames = int(meta["nb_frames"])
        w,h = meta["width"],meta["height"]
        x,y = target(w,h)
        if frames < 1 or meta["avg_frame_rate"] in ("0/0","0/1"):
            raise RuntimeError("Could not read the frame count or frame rate.")
        args = [str(runner),"--once","--filters",json.dumps([{"model":FILTERS[model]}]),
                "--input-path",str(src),"--output-path",str(raw),
                "--input-width",str(w),"--input-height",str(h),"--input-frame-rate",meta["avg_frame_rate"],
                "--start-frame-idx","0","--end-frame-idx",str(frames-1),
                "--output-width",str(x),"--output-height",str(y),"--output-bit-depth","8",
                "--ffmpeg-encoding","-c:v h264_nvenc -cq 15 -b:v 0 -pix_fmt yuv420p"]
        if stopped():
            raise RuntimeError("Stopped.")
        require_offline()
        with tempfile.TemporaryFile() as log:
            with subprocess.Popen(args,cwd=cache,env=env,creationflags=FLAGS,stdin=subprocess.DEVNULL,
                                  stdout=log,stderr=subprocess.STDOUT) as proc:
                started = time.monotonic()
                last = -1
                try:
                    while proc.poll() is None:
                        require_offline()
                        if stopped():
                            raise RuntimeError("Stopped.")
                        elapsed = int(time.monotonic()-started)
                        if elapsed != last:
                            progress(f"{model} · offline · {frames} frames · {elapsed}s")
                            last = elapsed
                        time.sleep(.25)
                finally:
                    if proc.poll() is None:
                        proc.kill()
                require_offline()
            if proc.returncode or not raw.is_file():
                log.seek(max(0,log.tell()-8192))
                tail = log.read().lower()
                reason = "Check the installed model files and GPU memory."
                if b"license" in tail and b"checked out successfully" not in tail:
                    reason = "Check your Topaz licence."
                if b"out of memory" in tail:
                    reason = "GPU memory is full. Close other renders and retry."
                raise RuntimeError(model + " could not finish locally. " + reason)
        progress("Checking frames and restoring audio…")
        got = info(probe, raw)
        if int(got["nb_frames"]) != frames:
            raise RuntimeError("Starlight returned an incomplete video. The original is unchanged.")
        video = ["-c:v","copy"]
        if (got["width"],got["height"],got["codec_name"],got["pix_fmt"]) != (x,y,"h264","yuv420p"):
            video = ["-vf",f"scale={x}:{y}:flags=lanczos,setsar=1","-c:v","libx264","-preset","fast",
                     "-crf","15","-pix_fmt","yuv420p"]
        if stopped():
            raise RuntimeError("Stopped.")
        final = Path(folder)/"final.mp4"
        node_media.run_ffmpeg(["-i",str(raw),"-i",str(src),"-map","0:v:0","-map","1:a:0?",*video,
                               "-c:a","aac","-b:a","192k","-movflags","+faststart",str(final)],7200)
        if stopped():
            raise RuntimeError("Stopped.")
        with open(dst,"xb") as out, final.open("rb") as inp:
            shutil.copyfileobj(inp,out)
        return str(dst)


def send(node, trial=False):
    import node_media
    import node_timeline_edit as edit
    import mot_studio_render as studio
    model = choice(node.up_detail.currentIndex())
    clip = selected(node)
    if not model or not clip or node.busy:
        node.status.setText("Select a video and wait for any running job to finish.")
        return False
    dst = node_media.new_video_path(node.canvas,model + (" test" if trial else ""))
    def work(progress):
        return render(clip,model,trial,dst,studio.SETTINGS,progress,lambda:node.canvas._stopped)
    def ready(path):
        if trial:
            node._pv_file = path
            node._pv_key = None
            node._pv_failed = True  # keep playback inside the editor
            node.tl_prev.load(path)
            node.tl_prev.play_from(0)
        else:
            edit._tl_add(node,[path])
            edit._tl_fit(node)
    return node_media.local_call(node.canvas,node,work,ready,
        model + (" preview ready. Your timeline is unchanged." if trial else " added as a new clip."))



def show(node):
    from PySide6 import QtWidgets as W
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
    filename = W.QLabel(Path(clip["path"]).name if clip else "Select a video on the timeline.")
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
        note.setText(description(pick.currentText()))
    pick.currentTextChanged.connect(explain)
    explain()
    try:
        require_offline()
        allowed = True
    except Exception as exc:
        allowed = False
        status = W.QLabel(str(exc))
        status.setWordWrap(True)
        box.addWidget(status)
    row = W.QHBoxLayout()
    box.addLayout(row)
    def launch(trial):
        node.up_detail.setCurrentIndex(FIRST+pick.currentIndex())
        node.canvas.touch()
        node.canvas._stopped = False
        dialog.accept()
        send(node,trial)
    for title,trial in (("Preview 2 seconds",True),("Render selected clip",False)):
        b = W.QPushButton(title)
        b.setProperty("accent",not trial)
        b.setEnabled(allowed and bool(clip) and not node.busy)
        b.clicked.connect(lambda checked=False,t=trial:launch(t))
        row.addWidget(b)
    dialog.exec()
    dialog.deleteLater()
