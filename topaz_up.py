"""Topaz Video as an upscaler (the Topaz program you have installed does the work; this program only calls it).

Topaz's own ffmpeg runs its models from the command line. The easy, reliable way to use any model, Starlight included:
  1. In Topaz Video, set up the model and settings you want on a short clip.
  2. Press Ctrl+Shift+E (or right-click > FFmpeg command) and copy the command.
  3. Paste it in Upscale options > Topaz command. This program swaps in the clip it is upscaling and the file it writes, and runs it.
If the model cannot be called from the command line (Topaz says that some Starlight models are not available there), the clip is placed in a folder and Topaz is shown, so you can finish it there.
"""
import os
import re
import shlex
import subprocess
import sys

NAMES = ("Topaz Video", "Topaz Video AI", "Topaz Video AI BETA", "Topaz Video BETA")


def _roots():
    out = []
    for var in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        b = os.environ.get(var)
        if b:
            out.append(b)
    return out or ["C:\\Program Files"]


def find_exe(settings=None):
    """Topaz's ffmpeg.exe: the path in settings ('topaz_ffmpeg') or the usual install folders. '' when not found."""
    p = (settings or {}).get("topaz_ffmpeg", "") if settings else ""
    if p and os.path.isfile(p):
        return p
    for root in _roots():
        for nm in NAMES:
            for sub in ("Topaz Labs LLC", "Topaz Labs", ""):
                cand = os.path.join(root, sub, nm, "ffmpeg.exe") if sub else os.path.join(root, nm, "ffmpeg.exe")
                if os.path.isfile(cand):
                    return cand
    return ""


def model_env(exe):
    """TVAI_MODEL_DIR / TVAI_MODEL_DATA_DIR for Topaz's ffmpeg: the usual ProgramData folders, when they exist."""
    env = dict(os.environ)
    base = os.environ.get("ProgramData", "C:\\ProgramData")
    for nm in NAMES:
        d = os.path.join(base, "Topaz Labs LLC", nm, "models")
        if os.path.isdir(d):
            env.setdefault("TVAI_MODEL_DIR", d)
            env.setdefault("TVAI_MODEL_DATA_DIR", d)
            break
    return env


def _unquote(t):
    return t[1:-1] if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'" else t


def build(pasted, src, dst, exe=""):
    """The pasted Topaz command with this clip as the input (after the first -i) and dst as the output (the last argument). Returns the argument list."""
    txt = re.sub(r"\^\s*\r?\n|\\\s*\r?\n|`\s*\r?\n", " ", pasted or "").strip()
    txt = re.sub(r"\s*\r?\n\s*", " ", txt)
    try:
        toks = [_unquote(t) for t in shlex.split(txt, posix=False)]
    except ValueError:
        raise RuntimeError("The Topaz command could not be read: check the quotes.")
    if not toks:
        raise RuntimeError("The Topaz command is empty.")
    if "-i" not in toks:
        raise RuntimeError("The Topaz command has no -i (input) part. Copy the whole FFmpeg command from Topaz.")
    if re.search(r"ffmpeg(\.exe)?$", toks[0], re.I) or toks[0].lower().endswith("ffmpeg.exe"):
        if exe:
            toks[0] = exe
    else:
        toks.insert(0, exe or "ffmpeg")
    i = toks.index("-i")
    toks[i + 1] = src
    if "-y" not in toks:
        toks.insert(1, "-y")
    toks[-1] = dst
    return toks


def proteus_command(trial=False):
    """A local-only 2x pass. Keep the input aspect ratio, frame rate and audio."""
    return ("ffmpeg -nostdin -hide_banner -loglevel error -stats " + ("-t 2 " if trial else "") +
            "-i input.mp4 -map 0:v:0 -map 0:a:0? "
            "-vf tvai_up=model=prob-4:scale=2:download=0:device=-2:vram=0.5:details=0.18:blur=0.15:halo=0.08 "
            "-pix_fmt yuv420p -c:v h264_nvenc -cq 16 -b:v 0 -c:a aac -b:a 192k -movflags +faststart output.mp4")


def run(src, dst, pasted, settings, prog, stopped=None):
    """Runs the pasted Topaz command. Returns '' on success or a short error text."""
    exe = find_exe(settings)
    if not pasted.strip():
        return "Paste the Topaz command first (Upscale options > Topaz command). In Topaz Video press Ctrl+Shift+E to copy it."
    args = build(pasted, src, dst, exe)
    if not os.path.isfile(args[0]) and os.path.basename(args[0]).lower() not in ("ffmpeg", "ffmpeg.exe"):
        return "Topaz's ffmpeg was not found at %s." % args[0]
    prog("Topaz is upscaling the clip (this can take a while)...")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    p = subprocess.Popen(args, env=model_env(exe), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", creationflags=flags)
    last = []
    for line in p.stdout:
        line = line.strip()
        if line:
            last.append(line)
            last = last[-12:]
            m = re.search(r"time=(\d+:\d+:\d+)", line)
            if m:
                prog("Topaz is upscaling the clip... at %s of the clip" % m.group(1).split(".")[0])
        if stopped and stopped():
            p.kill()
            return "Stopped."
    p.wait()
    if p.returncode != 0 or not os.path.isfile(dst) or os.path.getsize(dst) < 1000:
        tail = " | ".join(last[-3:])
        starlight = bool(re.search(r"slp|astra|starlight|No such filter|Model not found", " ".join(last), re.I))
        return ("Topaz could not run this model from the command line (%s)." % tail[:200] + (" Some Starlight models can only be run inside the Topaz window: open the clip there." if starlight else ""))
    return ""


def ask_command(parent):
    """A small window to paste the Topaz FFmpeg command (saved in settings). Used by the Video Upscaler card."""
    from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout
    import mot_studio_render as M
    d = QDialog(parent)
    d.setWindowTitle("Topaz command")
    d.resize(680, 300)
    v = QVBoxLayout(d)
    ex = find_exe(M.SETTINGS)
    t = QLabel("In Topaz Video set up the model you want (Starlight, Proteus...) on a short clip, press Ctrl+Shift+E, copy the FFmpeg command and paste it here. "
               "The program swaps in your video and the file it writes. The size and model come from this command.<br><span style='color:#8a8f98;'>"
               + (("Topaz found: " + ex) if ex else "Topaz's ffmpeg.exe was not found in the usual folders (set topaz_ffmpeg in settings.json if it is elsewhere).") + "</span>")
    t.setWordWrap(True)
    v.addWidget(t)
    ed = QPlainTextEdit()
    ed.setPlainText(M.SETTINGS.get("topaz_cmd", ""))
    v.addWidget(ed, 1)
    r = QHBoxLayout()
    r.addStretch(1)
    ok = QPushButton("Save")

    def save():
        M.SETTINGS["topaz_cmd"] = ed.toPlainText().strip()
        M.save_settings()
        d.accept()
    ok.clicked.connect(save)
    r.addWidget(ok)
    v.addLayout(r)
    d.exec()


def gui_exe(settings=None):
    """The Topaz Video program itself (next to its ffmpeg.exe). '' when not found."""
    ff = find_exe(settings)
    base = os.path.dirname(ff) if ff else ""
    for nm in ("Topaz Video.exe", "Topaz Video AI.exe", "Topaz Video AI BETA.exe"):
        c = os.path.join(base, nm) if base else ""
        if c and os.path.isfile(c):
            return c
    for root in _roots():
        for nm in NAMES:
            for sub in ("Topaz Labs LLC", "Topaz Labs"):
                for exe in ("Topaz Video.exe", "Topaz Video AI.exe"):
                    c = os.path.join(root, sub, nm, exe)
                    if os.path.isfile(c):
                        return c
    return ""


def send(src, settings=None):
    """Puts a copy of the clip in a 'To Topaz' folder, shows it, and opens Topaz Video on it. Returns a short message for the card."""
    import shutil
    dst_dir = os.path.join(os.path.expanduser("~"), "Videos", "MOT Studio Render", "To Topaz")
    os.makedirs(dst_dir, exist_ok=True)
    dst = os.path.join(dst_dir, os.path.basename(src))
    if os.path.abspath(dst) != os.path.abspath(src):
        shutil.copy2(src, dst)
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    gui = gui_exe(settings)
    opened = False
    if gui:
        try:
            subprocess.Popen([gui, dst], cwd=os.path.dirname(gui), creationflags=flags)
            opened = True
        except Exception:
            opened = False
    if sys.platform == "win32":
        try:
            subprocess.Popen(["explorer", "/select,", os.path.normpath(dst)])
        except Exception:
            pass
    return ("The clip is in %s%s. In Topaz Video choose the model (for example Starlight Precise 2.5) and press Export." % (dst_dir, " and Topaz Video is opening on it" if opened else ""))
