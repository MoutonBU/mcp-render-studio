"""Optional second engine for MiniMax H3 clips: Tela (Sfumato AI, Apache 2.0), one native program with no Python and no ComfyUI.
Off by default (Models page). When it is on and installed, H3 clips from the Video Generator go through it; anything it cannot do, or any failure, falls back to ComfyUI."""
import glob
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import zipfile

ZIP = "https://github.com/sfumato-ai/tela/releases/latest/download/tela-windows-x86_64-%s.zip"
NOWIN = 0x08000000 if os.name == "nt" else 0


def _settings():
    import mot_studio_render as M
    return M.SETTINGS


def home():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/.local")
    return os.path.join(base, "tela")


def exe():
    """Path of tela(.exe), or ''."""
    cands = [_settings().get("tela_exe", "")]
    for d in (home(), os.path.join(home(), "bin")):
        cands += [os.path.join(d, "tela.exe"), os.path.join(d, "tela")]
    cands += glob.glob(os.path.join(home(), "**", "tela.exe"), recursive=True)
    cands.append(shutil.which("tela") or "")
    for p in cands:
        if p and os.path.isfile(p):
            return p
    return ""


def ffdir():
    return os.path.join(home(), "ffmpeg")


def _have_ff():
    d = ffdir()
    if os.path.isfile(os.path.join(d, "ffmpeg.exe" if os.name == "nt" else "ffmpeg")) and os.path.isfile(os.path.join(d, "ffprobe.exe" if os.name == "nt" else "ffprobe")):
        return True
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


def ensure_ffmpeg(progress=None, cancel=None):
    """Tela needs ffmpeg AND ffprobe on the PATH. The program's own ffmpeg has no ffprobe, so a full build is fetched once into the Tela folder. Returns '' or an error text."""
    import urllib.request
    say = progress or (lambda t: None)
    if _have_ff() or os.name != "nt":
        return ""
    url = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip"
    os.makedirs(ffdir(), exist_ok=True)
    zp = os.path.join(ffdir(), "ff.zip")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "MOT-Studio-Render"}), timeout=60) as r, open(zp, "wb") as f:
            got = 0
            while True:
                if cancel and cancel():
                    return "Stopped."
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b)
                got += len(b)
                say("Downloading ffmpeg for Tela... %d MB" % (got >> 20))
        with zipfile.ZipFile(zp) as z:
            for nm in z.namelist():
                base = os.path.basename(nm)
                if base in ("ffmpeg.exe", "ffprobe.exe"):
                    with z.open(nm) as src, open(os.path.join(ffdir(), base), "wb") as dst:
                        shutil.copyfileobj(src, dst)
        os.remove(zp)
    except Exception as ex:
        return "Could not download ffmpeg: %s" % str(ex)[:120]
    return "" if _have_ff() else "ffmpeg was downloaded but ffprobe was not found."


def env(comfy_folder=""):
    """The environment Tela runs in: ffmpeg/ffprobe on the PATH, and the ComfyUI models folder as its fallback model root."""
    e = dict(os.environ, NO_COLOR="1", TELA_PREVIEW_PROTO="off", TELA_MODELS=models_home())
    if os.path.isdir(ffdir()):
        e["PATH"] = ffdir() + os.pathsep + e.get("PATH", "")
    cands = []
    try:
        import mot_studio_render as M
        import model_kits
        cands.append(model_kits.models_root())                    # where this program puts the models it downloads (MOT_Studio_Render\\comfy_models)
        cands += [d for d in (M.SETTINGS.get("model_folders") or []) if d]
        if not comfy_folder:
            comfy_folder = M.comfy_target()[1]
    except Exception:
        pass
    cands.append(models_dir(comfy_folder))
    try:                                                           # the folders of your own ComfyUI (Models > My models), read from the file the program writes for ComfyUI
        import re as _re
        import mot_studio_render as M
        ep = open(M.EXTRA_PATHS_FILE, encoding="utf-8").read()
        cands += [m_.replace("/", os.sep) for m_ in _re.findall(r'base_path:\s*"([^"]+)"', ep)]
    except Exception:
        pass

    def score(d):
        """How many of the files Tela wants are in this models folder (Tela can read only one fallback folder, so the fullest one is used)."""
        pts = 0
        for sub, keys in (("text_encoders", ("qwen3vl_32b",)), ("clip", ("qwen3vl_32b",)), ("vae", ("minimax_h3_video_vae", "minimax_h3_audio_vae")),
                          ("diffusion_models", ("singularity", "minimax-h3", "minimax_h3")), ("unet", ("singularity", "minimax-h3", "minimax_h3")), ("loras", ("pika_h3",))):
            try:
                names = [f.lower() for f in os.listdir(os.path.join(d, sub))]
            except Exception:
                continue
            pts += sum(1 for k in keys if any(k in n for n in names))
        return pts
    cands = [d for d in cands if d and os.path.isdir(d)]
    for extra in list(cands):                                      # a ComfyUI root or portable root given instead of its models folder
        m = models_dir(extra)
        if m and m not in cands:
            cands.append(m)
    pick = max(cands, key=score) if cands else ""
    if pick:
        e["COMFYUI_MODELS"] = pick
        e["TELA_COMFY_PICK"] = pick
    return e


def installed():
    return bool(exe())


def enabled():
    return bool(_settings().get("tela_on")) and installed()


def _cuda_variant():
    try:
        out = subprocess.run(["nvidia-smi"], capture_output=True, text=True, timeout=15, creationflags=NOWIN).stdout
        m = re.search(r"CUDA Version:\s*(\d+)", out)
        if m and int(m.group(1)) >= 13:
            return "cu134"
    except Exception:
        pass
    return "cu128"


def install(progress=None, cancel=None):
    """Downloads the Windows build from GitHub into %LOCALAPPDATA%\\tela. Returns '' or an error text."""
    import urllib.request
    say = progress or (lambda s: None)
    if os.name != "nt":
        return "The Tela engine download here is for Windows. Put tela in your PATH or set its path."
    var = _cuda_variant()
    os.makedirs(home(), exist_ok=True)
    zp = os.path.join(home(), "tela.zip")
    try:
        req = urllib.request.Request(ZIP % var, headers={"User-Agent": "MOT-Studio-Render"})
        with urllib.request.urlopen(req, timeout=60) as r, open(zp, "wb") as f:
            total = int(r.headers.get("Content-Length") or 0)
            got, t0 = 0, time.time()
            while True:
                if cancel and cancel():
                    return "Stopped."
                b = r.read(1 << 20)
                if not b:
                    break
                f.write(b)
                got += len(b)
                say("Downloading Tela (%s)... %d MB%s" % (var, got >> 20, (" of %d MB" % (total >> 20)) if total else ""))
        with zipfile.ZipFile(zp) as z:
            z.extractall(home())
        os.remove(zp)
    except Exception as ex:
        return "Could not download Tela: %s" % str(ex)[:120]
    if not installed():
        return "Tela was downloaded but tela.exe was not found in %s." % home()
    return ensure_ffmpeg(progress, cancel)


def doctor():
    """(ok, text): what `tela doctor` says about this computer."""
    p = exe()
    if not p:
        return False, "Tela is not installed."
    try:
        r = subprocess.run([p, "doctor"], capture_output=True, text=True, timeout=90, creationflags=NOWIN, env=env())
        txt = re.sub(r"\x1b\[[0-9;]*m", "", (r.stdout + r.stderr)).strip()
        return r.returncode == 0, txt[-3000:]
    except Exception as ex:
        return False, str(ex)[:200]


def models_dir(comfy_folder):
    """The ComfyUI models folder Tela should read, or '' to let Tela find it."""
    for d in (os.path.join(comfy_folder or "", "models"), os.path.join(comfy_folder or "", "ComfyUI", "models"), os.path.join(comfy_folder or "", "ComfyUI_windows_portable", "ComfyUI", "models")):
        if os.path.isdir(os.path.join(d, "diffusion_models")):
            return d
    return ""


def can_do(camref, loras, steps, mode):
    """Why Tela is not used for this clip ('' when it can do it)."""
    if camref:
        return "camera-from-video clips"
    return ""


# ---------------------------------------------------------------- Tela server: keeps the model loaded between clips (much faster for 2nd, 3rd... clip)
_SRV = {"p": None, "key": None, "bad": False, "last": 0.0, "log": None}
_PORT = 8765


def _http(path, body=None, timeout=30):
    import json
    import urllib.request
    rq = urllib.request.Request("http://127.0.0.1:%d%s" % (_PORT, path), data=(json.dumps(body).encode("utf-8") if body is not None else None), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(rq, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace") or "{}")


def stop_server():
    p = _SRV.get("p")
    _SRV["p"], _SRV["key"] = None, None
    if p is not None and p.poll() is None:
        try:
            p.terminate()
            p.wait(10)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass


def _idle_watch():
    while True:
        time.sleep(30)
        p = _SRV.get("p")
        if p is None or p.poll() is not None:
            return
        if time.time() - _SRV["last"] > 600:                      # 10 minutes unused: give the graphics memory back
            stop_server()
            return


def _serve_ready(args, comfy_folder, say, stopped):
    key = tuple(args)
    p = _SRV.get("p")
    if p is not None and p.poll() is None and _SRV.get("key") == key:
        return
    stop_server()
    try:
        import mot_studio_render as M
        lf = open(os.path.join(M.DATA_DIR, "tela_serve.log"), "w", encoding="utf-8", errors="replace")
    except Exception:
        lf = subprocess.DEVNULL
    cmd = [exe(), "serve", "--lora", "none"] + list(args) + ["--listen", "127.0.0.1:%d" % _PORT]
    p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, env=env(comfy_folder), creationflags=NOWIN)
    _SRV["p"], _SRV["key"] = p, key
    t0 = time.time()
    while True:
        if stopped and stopped():
            stop_server()
            raise RuntimeError("Stopped.")
        if p.poll() is not None:
            raise RuntimeError("Tela server stopped (exit %s)" % p.returncode)
        try:
            if _http("/health", timeout=3).get("ready"):
                break
        except Exception:
            pass
        if time.time() - t0 > 420:
            stop_server()
            raise RuntimeError("Tela server did not start in 7 minutes")
        say("Tela: loading the models (once, then clips are faster)...  %d:%02d" % ((time.time() - t0) // 60, (time.time() - t0) % 60))
        time.sleep(1.0)
    threading.Thread(target=_idle_watch, daemon=True).start()


def _serve_render(args, prompt, dst, width, height, frames, seed, refs, comfy_folder, say, stopped):
    """One clip through the running server. Returns True when dst was made; raises RuntimeError otherwise."""
    _serve_ready(args, comfy_folder, say, stopped)
    body = {"refs": [str(r) for r in refs], "prompt": prompt, "size": "%dx%d" % (width, height), "seed": int(seed), "out": dst}
    if frames:
        body["frames"] = int(frames)
    box = {}

    def go():
        try:
            box["r"] = _http("/render", body, timeout=3600)
        except Exception as ex:
            box["e"] = ex
    th = threading.Thread(target=go, daemon=True)
    th.start()
    t0 = time.time()
    while th.is_alive():
        if stopped and stopped():
            stop_server()
            raise RuntimeError("Stopped.")
        s = time.time() - t0
        say("Tela (server): making the clip...  %d:%02d" % (s // 60, s % 60))
        time.sleep(0.5)
    _SRV["last"] = time.time()
    if "e" in box:
        raise RuntimeError("Tela server: %s" % str(box["e"])[:120])
    r = box.get("r") or {}
    try:
        import json
        import mot_studio_render as M
        open(os.path.join(M.DATA_DIR, "tela_serve_last.json"), "w", encoding="utf-8").write(json.dumps({"request": body, "response": r}, indent=1))
    except Exception:
        pass
    if not r.get("ok") or not os.path.isfile(dst):
        raise RuntimeError("Tela server: %s" % str(r)[:120])
    if frames and abs(int(r.get("frames", frames)) - int(frames)) > 1:
        raise RuntimeError("Tela server ignored the clip length (%s frames, wanted %s)" % (r.get("frames"), frames))
    return True


import atexit
atexit.register(stop_server)


def render(prompt, out, width, height, frames, seed, refs=(), first_frame="", comfy_folder="", prog=None, stopped=None, canvas="", mask="", denoise=None, pins="", audio="", extra=(), kind_=""):
    """One clip through `tela render`. Returns the mp4 bytes; raises RuntimeError with a short reason on failure."""
    say = prog or (lambda s: None)
    tmp = tempfile.mkdtemp(prefix="tela_")
    want_n = 0
    if canvas and frames and _grid(frames) != int(frames):          # H3 works on 17k+5 frames: the canvas gets its last frame repeated, and the result is cut back
        want_n, need = int(frames), _grid(frames)
        try:
            cp = os.path.join(tmp, "canvas_pad.mp4")
            _pad(canvas, cp, need)
            if audio and audio == canvas:
                audio = cp
            canvas, frames = cp, need
            if mask:
                mp = os.path.join(tmp, "mask_pad.mp4")
                _pad(mask, mp, need)
                mask = mp
        except Exception:
            want_n = 0
    pf = os.path.join(tmp, "prompt.txt")
    open(pf, "w", encoding="utf-8").write(prompt)
    dst = os.path.join(tmp, "out.mp4")
    cmd = [exe(), "render", "--prompt", "@" + pf, "-o", dst, "--size", "%dx%d" % (width, height), "--seed", str(int(seed))]
    if frames:
        cmd += ["--frames", str(int(frames))]
    kind = "fl2va" if (first_frame or (not refs and not canvas)) else "ref2va"
    cmd += flags(kind, bool(first_frame), refs)
    if first_frame:
        cmd += ["--first-frame", first_frame]
    if canvas:
        cmd += ["--canvas", canvas]
    if mask:
        cmd += ["--mask", mask]
    if denoise is not None:
        cmd += ["--denoise", "%.2f" % denoise]
    if pins:
        cmd += ["--pins", pins]
    if audio:
        cmd += ["--audio", audio]
    if "--knots" in extra and "--knots" in cmd:                    # the caller's own sigma schedule replaces the preset's
        i_ = cmd.index("--knots")
        del cmd[i_:i_ + 2]
    cmd += list(extra)
    long_ = bool(frames) and int(frames) > 150 and "--window-frames" not in cmd      # over about 6 s: render in overlapping time windows (Tela's MultiDiffusion), which keeps memory flat and is faster than one block
    if long_:
        cmd += ["--window-frames", "141", "--window-overlap", "39", "--window-rope", "local"]
    cmd += _card_flags(cmd)
    for i_, a_ in enumerate(cmd):                                  # every LoRA must be where Tela can read it
        if a_ == "--lora" and i_ + 1 < len(cmd):
            nm = cmd[i_ + 1].split(":")[0]
            if nm and nm.lower() != "none" and not ensure_lora(nm):
                raise RuntimeError("The LoRA %s is not in Tela's models folder: press Get Tela models on the Models page." % nm)
    if (kind == "ref2va" and refs and "--checkpoint" in cmd and not (first_frame or canvas or mask or denoise is not None or pins or audio or extra)
            and _settings().get("tela_serve", True) and "--preset" not in cmd and not long_ and not _SRV["bad"]):
        try:
            _serve_render(cmd[cmd.index("--checkpoint"):], prompt, dst, width, height, frames, seed, refs, comfy_folder, say, stopped)
            data = open(dst, "rb").read()
            shutil.rmtree(tmp, ignore_errors=True)
            return data
        except Exception as ex:
            if str(ex) == "Stopped." or (stopped and stopped()):
                raise
            _SRV["bad"] = True                                       # the server cannot do it here: use the one-shot command from now on
            stop_server()
            say("Tela server not used (%s): one-shot Tela instead." % str(ex)[:80])
    for r in refs:
        cmd += ["--ref", r]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=env(comfy_folder), creationflags=NOWIN)
    tail, full, t0 = [], [], time.time()
    state = {"line": ""}
    try:                                                           # written while Tela runs, so the log can be read during a long clip
        import mot_studio_render as M
        live = open(os.path.join(M.DATA_DIR, "tela_last.log"), "w", encoding="utf-8", errors="replace")
        live.write(" ".join('"%s"' % a for a in cmd) + "\n\n")
        live.flush()
    except Exception:
        live = None

    def pump():
        for ln in p.stdout:
            ln = ln.rstrip()
            if ln:
                state["line"] = ln
                tail.append(ln)
                full.append("[%4.0fs] %s" % (time.time() - t0, ln))
                if live:
                    try:
                        live.write(full[-1] + "\n")
                        live.flush()
                    except Exception:
                        pass
                del tail[:-12]
    th = threading.Thread(target=pump, daemon=True)
    th.start()
    while p.poll() is None:
        if stopped and stopped():
            p.terminate()
            raise RuntimeError("Stopped.")
        s = time.time() - t0
        ln = state["line"]
        m = re.search(r"(\d+)\s*/\s*(\d+)", ln)
        say("Tela: %s...  %d:%02d%s" % ("making the clip", s // 60, s % 60, ("   step %s of %s" % m.groups()) if m else ("   (" + re.sub(r"\s+", " ", ln)[:48] + ")" if ln else "")))
        time.sleep(0.5)
    th.join(2)
    try:
        if live:
            live.close()
    except Exception:
        pass
    try:                                                           # the whole Tela output with times, kept for every run (shows where the time goes)
        import mot_studio_render as M
        with open(os.path.join(M.DATA_DIR, "tela_last.log"), "w", encoding="utf-8") as lf:
            lf.write(" ".join('"%s"' % a for a in cmd) + "\n\nTotal %.0f s, exit %s\n\n" % (time.time() - t0, p.returncode) + "\n".join(full))
    except Exception:
        pass
    if p.returncode != 0 or not os.path.isfile(dst):
        bad = [re.sub(r"^\[\s*\d+s\]\s*", "", l) for l in full if re.search(r"\]\s*tela:", l)] or [l for l in full if re.search(r"error|fail|cannot|can't|not found|missing|unsupported|invalid|out of memory|exception|abort|requires", l, re.I)]
        raise RuntimeError("Tela stopped (exit %s): %s" % (p.returncode, " | ".join((bad[-3:] or full[-3:]))[:300]))
    data = open(dst, "rb").read()
    shutil.rmtree(tmp, ignore_errors=True)
    if want_n:
        data = _trim(data, want_n)
    return data


_CARD = ([], 0)


def use_card(loras, steps):
    """The LoRAs [(file name, strength)] and the step count (0 = auto) chosen on the card; the next renders pass them to Tela."""
    global _CARD
    _CARD = (list(loras or []), int(steps or 0))


def ensure_lora(name):
    """Tela reads LoRAs from its own folder or from ONE other models folder. A LoRA that sits in another of your folders (for example the program's own) is copied into Tela's folder once."""
    dst = os.path.join(models_home(), "loras", name)
    if os.path.isfile(dst):
        return True
    roots = []
    try:
        import mot_studio_render as M
        import model_kits
        roots = [model_kits.models_root()] + [d for d in (M.SETTINGS.get("model_folders") or []) if d]
        roots += [m_ for m_ in (models_dir(d) for d in list(roots)) if m_]
    except Exception:
        pass
    for r in roots:
        src = os.path.join(r, "loras", name)
        if os.path.isfile(src):
            try:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(src, dst + ".part")
                os.replace(dst + ".part", dst)
                return True
            except Exception:
                return False
    return False


def _card_flags(cmd):
    loras, steps = _CARD
    have = " ".join(cmd)
    out = []
    for name, st in loras:
        if name and name not in have:
            out += ["--lora", "%s:%.2f%s" % (name, float(st), ":branch" if "-int4.safetensors" in have else "")]    # on an INT4 model a LoRA must run as its own branch; on INT8 it is folded in
    if steps <= 0:                                               # a "4step" / "8step" speed LoRA on the card sets its own step count
        for name, st in loras:
            m_ = re.search(r"(\d+)step", (name or "").lower())
            if m_ and name not in have:
                steps = int(m_.group(1))
                break
    if steps > 0:
        out += ["--steps", str(steps)]
        if "--knots" in cmd:                                     # the preset's sigma schedule belongs to its own step count
            i = cmd.index("--knots")
            del cmd[i:i + 2]
    return out


def _grid(n):
    """The next frame count H3 accepts (17k+5) that is at least n."""
    n = int(n)
    return n if n >= 5 and (n - 5) % 17 == 0 else 17 * (-(-(max(n, 5) - 5) // 17)) + 5


def _pad(src, dst, need):
    """Copy of the video with its last frame repeated (and sound padded with silence) until it has `need` frames at 24 fps."""
    _ff(["-i", src, "-vf", "fps=24,tpad=stop_mode=clone:stop=%d,format=yuv420p" % max(0, need), "-af", "apad", "-frames:v", str(need), "-c:v", "libx264", "-crf", "10", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", dst], 900)


def _trim(data, n):
    """The first n frames of the clip (mp4 bytes)."""
    tmp = tempfile.mkdtemp(prefix="telatrim_")
    try:
        a, b = os.path.join(tmp, "a.mp4"), os.path.join(tmp, "b.mp4")
        open(a, "wb").write(data)
        _ff(["-i", a, "-frames:v", str(int(n)), "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", "-c:a", "aac", b], 900)
        return open(b, "rb").read()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def enlarge(data, w, h):
    """The clip (mp4 bytes) scaled up to w x h with a sharp filter; sound is kept."""
    tmp = tempfile.mkdtemp(prefix="telabig_")
    try:
        a, b = os.path.join(tmp, "a.mp4"), os.path.join(tmp, "b.mp4")
        open(a, "wb").write(data)
        _ff(["-i", a, "-vf", "scale=%d:%d:flags=lanczos,unsharp=5:5:0.4" % (w, h), "-c:v", "libx264", "-crf", "14", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-c:a", "copy", b], 900)
        return open(b, "rb").read()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _ff(args, timeout=900):
    from node_media import run_ffmpeg
    run_ffmpeg(args, timeout)


def fill_canvas(head, tail, ctx, total, w, h, tmp):
    """For clips that continue from / join other clips: a canvas video (the last `ctx` frames of the head clip, grey filler, the first `ctx` frames of the tail clip)
    and a mask video (black = keep, white = make), both `total` frames at 24 fps. Returns (canvas, mask)."""
    nh = ctx if head else 0
    nt = ctx if tail else 0
    mid = max(1, total - nh - nt)
    fmt = "scale=%d:%d:flags=lanczos,setsar=1,fps=24,format=yuv420p" % (w, h)
    inputs, labels, mlabels = [], [], []
    k = 0
    if nh:
        inputs += ["-i", head]
        labels.append("[%d:v]trim=end_frame=%d,setpts=PTS-STARTPTS,%s[c%d]" % (k, nh, fmt, k))
        mlabels.append("color=c=black:s=%dx%d:r=24,format=yuv420p,trim=end_frame=%d,setpts=PTS-STARTPTS[m%d]" % (w, h, nh, k))
        k += 1
    labels.append("color=c=0x808080:s=%dx%d:r=24,format=yuv420p,trim=end_frame=%d,setpts=PTS-STARTPTS[c%d]" % (w, h, mid, k))
    mlabels.append("color=c=white:s=%dx%d:r=24,format=yuv420p,trim=end_frame=%d,setpts=PTS-STARTPTS[m%d]" % (w, h, mid, k))
    k += 1
    if nt:
        inputs += ["-i", tail]
        labels.append("[%d:v]trim=end_frame=%d,setpts=PTS-STARTPTS,%s[c%d]" % (k - 1 if not nh else 1, nt, fmt, k))
        mlabels.append("color=c=black:s=%dx%d:r=24,format=yuv420p,trim=end_frame=%d,setpts=PTS-STARTPTS[m%d]" % (w, h, nt, k))
        k += 1
    canvas, mask = os.path.join(tmp, "canvas.mp4"), os.path.join(tmp, "mask.mp4")
    cs = "".join("[c%d]" % i for i in range(k))
    ms = "".join("[m%d]" % i for i in range(k))
    fc = ";".join(labels) + ";" + cs + "concat=n=%d:v=1:a=0[o]" % k
    _ff(inputs + ["-filter_complex", fc, "-map", "[o]", "-r", "24", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", canvas])
    fm = ";".join(mlabels) + ";" + ms + "concat=n=%d:v=1:a=0[o]" % k
    _ff(["-filter_complex", fm, "-map", "[o]", "-r", "24", "-c:v", "libx264", "-crf", "8", "-pix_fmt", "yuv420p", mask])
    return canvas, mask


def render_to(prompt, tdir, name, width, height, frames, seed, refs, comfy_folder, label, prog, stopped, canvas="", mask="", denoise=None, pins=""):
    """Like render(), but keeps the clip as a file in tdir (for a first pass that feeds a second one). Returns its path."""
    data = render(prompt, "", width, height, frames, seed, refs, "", comfy_folder, (lambda s_: prog(label + s_)) if prog else None, stopped, canvas, mask, denoise, pins)
    fp = os.path.join(tdir, name)
    open(fp, "wb").write(data)
    return fp


# ---------------------------------------------------------------- Tela's own model files (INT4 set from Sfumato AI, as its docs list them)
KNOTS_R2V = "1.0,0.972973,0.923077,0.8,0.571429,0.333333,0.0"
KNOTS_FL = "1.0,0.976744,0.947368,0.909091,0.857143,0.782609,0.666667,0.461538,0.0"
PIKA = "pika_h3_flex_ref2va_v1_bf16.safetensors"
TURBO_FL = "minimax_h3_fl2v_turbo_8step_v1.0_comfyui_bf16.safetensors"
FILES = [   # (repo, path in repo, folder in Tela's models, size in GB)
    ("Comfy-Org/MiniMax-H3", "vae/minimax_h3_video_vae_int8_convrot.safetensors", "vae", 2.5),
    ("Comfy-Org/MiniMax-H3", "vae/minimax_h3_audio_vae_fp32.safetensors", "vae", 0.6),
    ("sfumato-ai/MiniMax-H3-INT4", "text_encoders/qwen3vl_32b_minimax_h3_int4.safetensors", "text_encoders", 14.73),
    ("sfumato-ai/MiniMax-H3-INT4", "dit/minimax-h3-ref2va-int4.safetensors", "diffusion_models", 11.77),
    ("sfumato-ai/MiniMax-H3-INT4", "dit/minimax-h3-fl2va-int4.safetensors", "diffusion_models", 11.78),
    ("Comfy-Org/MiniMax-H3", "loras/" + TURBO_FL, "loras", 1.96),
    ("Comfy-Org/MiniMax-H3", "loras/" + PIKA, "loras", 1.96),
]


EXTRAS = [   # optional speed / quality LoRAs for H3 (work with Singularity v1.3 / v2 and the fused turbo model; use ONE speed LoRA at a time)
    ("sfumato-ai/AnyFlow2-H3-safetensors", "anyflow2_h3_ref2va_33b_4step_bf16.safetensors", "loras", 2.8),
    ("sfumato-ai/AnyFlow2-H3-safetensors", "anyflow2_h3_t2va_33b_4step_bf16.safetensors", "loras", 2.8),
    ("Halpak/MiniMax-H3-Turbo-Lora-ComfyUI", "minimax_h3_fl2v_turbo_4step_v1.1_768p_comfyui_resized_avg_rank_28_bf16.safetensors", "loras", 0.39),
    ("Halpak/MiniMax-H3-Turbo-Lora-ComfyUI", "minimax_h3_ref2v_turbo_4step_v0.1_comfyui_resized_avg_rank_21_bf16.safetensors", "loras", 0.33),
    ("Halpak/MiniMax-H3-Turbo-Lora-ComfyUI", "minimax_h3_turbo_v4_step600_ema_pruned_comfyui.safetensors", "loras", 0.62),
    ("Kijai/MiniMax-H3-experimental", "loras/minimax_h3_open_regenerate_2k_refiner_rank_384_bf16.safetensors", "loras", 5.87),
    ("Kijai/MiniMax-H3-experimental", "loras/minimax_h3_open_regenerate_2k_refiner_rank_16_bf16.safetensors", "loras", 0.16),
]


REFINER = "minimax_h3_open_regenerate_2k_refiner_rank_384_bf16.safetensors"
REFINER_FAST = "minimax_h3_open_regenerate_2k_refiner_rank_16_bf16.safetensors"      # 155 MB: loads fast, a little less detail


def refiner_name(fast=False):
    """The refiner file to use: with Fast, the small one when it is here (it loads much faster)."""
    if fast and (os.path.isfile(os.path.join(models_home(), "loras", REFINER_FAST)) or ensure_lora(REFINER_FAST)):
        return REFINER_FAST
    return REFINER


def refiner_ready(fast=False):
    nm = refiner_name(fast)
    return os.path.isfile(os.path.join(models_home(), "loras", nm)) or bool(ensure_lora(nm))


def refiner_args(fast=False):
    """NVIDIA's Open-H3-Regenerate-2K recipe: refiner LoRA at 1.0 beside the turbo LoRA, 3 Euler steps from sigma 0.909, no CFG."""
    return ["--lora", refiner_name(fast) + ":1.0:branch", "--knots", "0.909091,0.857143,0.666667,0.0"]


def missing_extras():
    return [f for f in EXTRAS if not os.path.isfile(_path(f))]


def get_extras(progress=None, cancel=None):
    """Downloads the optional LoRAs into Tela's loras folder and the app's own ComfyUI loras folder. Returns '' or an error text."""
    import local_ai, shutil
    try:
        import model_kits
        model_kits.apply_token()
    except Exception:
        model_kits = None
    todo = missing_extras()
    total = sum(f[3] for f in todo) or 1.0
    done = 0.0
    try:
        for f in todo:
            os.makedirs(os.path.dirname(_path(f)), exist_ok=True)
            base, share = done / total, f[3] / total
            name = f[1].rsplit("/", 1)[-1]
            local_ai.download(local_ai.HF % (f[0], f[1]), _path(f), (lambda fr, tx, b=base, sh=share: progress(b + fr * sh, tx)) if progress else None, cancel, name[:34])
            done += f[3]
    except Exception as ex:
        return "Download stopped: %s" % str(ex)[:140]
    try:
        if model_kits:
            d = os.path.join(model_kits.models_root(), "loras")
            os.makedirs(d, exist_ok=True)
            for f in EXTRAS:
                dst = os.path.join(d, f[1])
                if os.path.isfile(_path(f)) and not os.path.isfile(dst):
                    shutil.copy2(_path(f), dst)
    except Exception:
        pass
    return "" if not missing_extras() else "Some files are still missing."


def models_home():
    return os.path.join(os.path.expanduser("~"), ".tela", "models")


def _path(f):
    return os.path.join(models_home(), f[2], f[1].rsplit("/", 1)[-1])


def missing_models():
    return [f for f in FILES if not os.path.isfile(_path(f))]


def models_ready():
    return not missing_models()


def get_models(progress=None, cancel=None):
    """Downloads Tela's own model files into ~/.tela/models (about 41 GB, carries on where it stopped). Returns '' or an error text."""
    import local_ai
    try:
        import model_kits
        model_kits.apply_token()
    except Exception:
        pass
    todo = missing_models()
    total = sum(f[3] for f in todo) or 1.0
    done = 0.0
    try:
        for f in todo:
            os.makedirs(os.path.dirname(_path(f)), exist_ok=True)
            base, share = done / total, f[3] / total
            local_ai.download(local_ai.HF % (f[0], f[1]), _path(f), (lambda fr, tx, b=base, sh=share: progress(b + fr * sh, tx)) if progress else None, cancel, f[1].rsplit("/", 1)[-1][:34])
            done += f[3]
    except Exception as ex:
        return "Download stopped: %s" % str(ex)[:140]
    return "" if models_ready() else "Some files are still missing."


ANYFLOW_R2V = "anyflow2_h3_ref2va_33b_4step_bf16.safetensors"


def anyflow_flags(kind):
    """AnyFlow 2 four-step mode (Settings tela_anyflow): Tela's own AnyFlow preset on the INT8 Singularity model, LoRA folded in, 4 steps. [] when it does not apply (no reference-image clip, no INT8 Singularity file, no AnyFlow file)."""
    if kind != "ref2va" or not _settings().get("tela_anyflow"):
        return []
    base = int8_flags("ref2va")
    if not base or not (os.path.isfile(os.path.join(models_home(), "loras", ANYFLOW_R2V)) or ensure_lora(ANYFLOW_R2V)):
        return []
    return ["--preset", "anyflow2-ref2va", "--checkpoint", base[1], "--quant", "dit=int8", "--quant", "text=int8", "--quant", "vae-video-dec=int8",
            "--spark", "on", "--lora", ANYFLOW_R2V + ":1.0:fold", "--steps", "4"]


def flags(kind, has_first, refs):
    """The model flags for a render: Sfumato's INT4 checkpoints with the LoRA and sampler settings from Tela's own examples. [] when the INT4 files are not there (Tela then uses its default)."""
    af = anyflow_flags(kind)
    if af:
        return af
    ck = "minimax-h3-%s-int4.safetensors" % ("fl2va" if kind == "fl2va" else "ref2va")
    if not os.path.isfile(os.path.join(models_home(), "diffusion_models", ck)):
        return int8_flags(kind)
    base = ["--checkpoint", ck, "--quant", ("dit=w4a8" if _settings().get("tela_hq") else "dit=w4a4"), "--quant", "vae-video-dec=int8", "--spark", "on"]
    if kind == "fl2va":
        return base + ["--lora", TURBO_FL + ":1.0:branch", "--sampler", "euler", "--cfg", "1.0", "--shift", "6/3", "--knots", KNOTS_FL]
    return base + ["--lora", PIKA + ":1.0:branch", "--knots", KNOTS_R2V]


def int8_flags(kind):
    """No INT4 files: use the INT8 Singularity model you already have in your ComfyUI folders (settings from Tela's default preset). [] when there is none (Tela then tries its default)."""
    if kind == "fl2va":
        return []
    root = env().get("TELA_COMFY_PICK", "")
    for sub in ("diffusion_models", "unet"):
        try:
            names = [f for f in os.listdir(os.path.join(root, sub)) if "singularity" in f.lower() and f.lower().endswith(".safetensors")]
        except Exception:
            continue
        if names:
            return ["--checkpoint", sorted(names)[-1], "--quant", "dit=int8", "--quant", "vae-video-dec=int8", "--spark", "on", "--lora", PIKA + ":1.0", "--knots", KNOTS_R2V]
    return []
