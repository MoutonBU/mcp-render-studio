"""The program's own voice and writing assistant, no setup needed by the user:
- Whisper (speech to text) in three sizes, run inside the program
- Gemma or Qwen (a small language model) that turns a few spoken or typed words into a proper image / video prompt
Files are downloaded once, on request, into the program's data folder. Nothing is sent to the cloud."""
import atexit
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile

HF = "https://huggingface.co/%s/resolve/main/%s?download=true"


class _DropAuthOnRedirect(urllib.request.HTTPRedirectHandler):
    """Hugging Face hands big files over to a CDN; the login token must not travel there (the CDN refuses it)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None and urllib.parse.urlparse(newurl).netloc != urllib.parse.urlparse(req.full_url).netloc:
            new.headers.pop("Authorization", None)
            new.unredirected_hdrs.pop("Authorization", None)
        return new


_OPENER = urllib.request.build_opener(_DropAuthOnRedirect)


_TOKEN = {"v": ""}


def set_token(t):
    """The token the user pasted in the program (kept encrypted in the settings, handed over here before a download)."""
    _TOKEN["v"] = (t or "").strip()


def hf_token():
    """A Hugging Face login token for gated models: the one pasted in the program, else the HF_TOKEN setting of Windows, else the one 'hf auth login' saved."""
    t = _TOKEN["v"] or os.environ.get("HF_TOKEN") or os.environ.get("HUGGING_FACE_HUB_TOKEN") or ""
    if not t:
        for f in (os.path.join(os.path.expanduser("~"), ".cache", "huggingface", "token"), os.path.join(os.path.expanduser("~"), ".huggingface", "token")):
            try:
                t = open(f, encoding="utf-8").read().strip()
            except Exception:
                t = ""
            if t:
                break
    return t


def _hdr(url, extra=None):
    h = {"User-Agent": "MOT-Studio-Render"}
    if "://huggingface.co/" in url and hf_token():
        h["Authorization"] = "Bearer " + hf_token()
    h.update(extra or {})
    return h


def check_access(url):
    """Can this download start? 'ok', 'no_token' (no login yet), 'bad_token' (login not accepted), 'no_licence' (logged in, but the licence is not accepted yet) or 'offline'."""
    req = urllib.request.Request(url, headers=_hdr(url, {"Range": "bytes=0-0"}))
    try:
        with _OPENER.open(req, timeout=30):
            return "ok"
    except urllib.error.HTTPError as ex:
        if ex.code == 401:
            return "bad_token" if hf_token() else "no_token"
        if ex.code == 403:
            return "no_licence"
        return "offline"
    except Exception:
        return "offline"


GATED = "This model needs a one-time free Hugging Face sign-in. Open Models, press Get a model, pick it again and the program walks you through it."
WHISPER = [("low", "Low (fastest)", "ggerganov/whisper.cpp", "ggml-base-q5_1.bin", 60),
           ("medium", "Medium (balanced)", "ggerganov/whisper.cpp", "ggml-small-q5_1.bin", 190),
           ("high", "High (most accurate)", "ggerganov/whisper.cpp", "ggml-large-v3-turbo-q5_0.bin", 574)]
LLMS = [("gemma4_12b", "Gemma 4 12B (best wording, 12 GB card)", "unsloth/gemma-4-12b-it-GGUF", "gemma-4-12b-it-Q4_K_M.gguf", 7290, 10),
        ("gemma4b", "Gemma 3 4B (recommended)", "unsloth/gemma-3-4b-it-GGUF", "gemma-3-4b-it-Q4_K_M.gguf", 2490, 4),
        ("gemma12b", "Gemma 3 12B (best wording, 12 GB card)", "unsloth/gemma-3-12b-it-GGUF", "gemma-3-12b-it-Q4_K_M.gguf", 7301, 10),
        ("gemma1b", "Gemma 3 1B (very small, any computer)", "unsloth/gemma-3-1b-it-GGUF", "gemma-3-1b-it-Q4_K_M.gguf", 806, 0),
        ("qwen4b", "Qwen3 4B", "unsloth/Qwen3-4B-GGUF", "Qwen3-4B-Q4_K_M.gguf", 2497, 4),
        ("qwen8b", "Qwen3 8B (strong, 8 GB card)", "unsloth/Qwen3-8B-GGUF", "Qwen3-8B-Q4_K_M.gguf", 5028, 7),
        ("qwen17b", "Qwen3 1.7B (small)", "unsloth/Qwen3-1.7B-GGUF", "Qwen3-1.7B-Q4_K_M.gguf", 1107, 0)]
PORT = 8765


def ai_dir():
    base = os.environ.get("RS_AI_DIR")
    if not base:
        import mot_studio_render as M
        base = os.path.join(M.DATA_DIR, "ai")
    d = base
    os.makedirs(d, exist_ok=True)
    return d


def models_dir():
    d = os.path.join(ai_dir(), "models")
    os.makedirs(d, exist_ok=True)
    return d


def whisper_item(key):
    return next((w for w in WHISPER if w[0] == key), WHISPER[1])


def llm_item(key):
    return next((m for m in LLMS if m[0] == key), LLMS[0])


def whisper_path(key):
    return os.path.join(models_dir(), whisper_item(key)[3])


def llm_path(key):
    return os.path.join(models_dir(), llm_item(key)[3])


def can_see(key):
    """Gemma 3 (4B, 12B) and Gemma 4 read pictures when a small companion file (mmproj) is next to them. Cloud models (Claude, ChatGPT, Gemini) all read pictures."""
    if str(key).startswith("cloud:"):
        return True
    m = llm_item(key)
    return m[0].startswith("gemma") and "1b" not in m[0]


def mmproj_path(key):
    return llm_path(key) + ".mmproj.gguf"


def ensure_mmproj(key, progress=None, cancel=None):
    """The companion file that lets the writing assistant look at pictures (about 175 to 850 MB, downloaded once). Returns its path or '' when this model cannot see."""
    if not can_see(key):
        return ""
    p = mmproj_path(key)
    if not os.path.exists(p):
        download(HF % (llm_item(key)[2], "mmproj-F16.gguf"), p, progress, cancel, "Picture reader")
    return p


def recommend_llm(gpu_gb):
    if gpu_gb >= 12:
        return "gemma4_12b" if gpu_gb >= 16 else "gemma4b"
    if gpu_gb >= 4:
        return "gemma4b"
    return "gemma1b"


class Cancelled(Exception):
    pass


CONNECTIONS = 64                     # parallel connections per download (like a download manager): 32, 64 or 128
CHUNK = 8 * 1024 * 1024              # each connection fetches its own pieces


def load_connections():
    try:
        import mot_studio_render as M
        set_connections(int(M.SETTINGS.get("dl_connections", 64)))
    except Exception:
        pass


def set_connections(n):
    global CONNECTIONS, CHUNK
    CONNECTIONS = int(n)
    CHUNK = (16 if n <= 32 else 8) * 1024 * 1024


STATS = {}


def _probe(url):
    """(size, ranges supported) of a download, following redirects."""
    req = urllib.request.Request(url, headers=_hdr(url, {"Range": "bytes=0-0"}))
    try:
        with _OPENER.open(req, timeout=60) as r:
            cr = r.headers.get("Content-Range") or ""
            if r.status == 206 and "/" in cr:
                return int(cr.rsplit("/", 1)[1]), True
            return int(r.headers.get("Content-Length") or 0), False
    except urllib.error.HTTPError as ex:
        raise RuntimeError("Download failed (%s). %s" % (ex.code, GATED if ex.code in (401, 403) else ""))


def download(url, dest, progress=None, cancel=None, label=""):
    """Downloads with up to 32 connections at once (each fetches its own 16 MB pieces), and carries on where it stopped.
    Small files, or servers that do not allow pieces, use one connection."""
    load_connections()
    size, ranged = _probe(url)
    if not ranged or size < 2 * CHUNK:
        return _download_one(url, dest, progress, cancel, label)
    part, state_f = dest + ".part", dest + ".part.json"
    n = (size + CHUNK - 1) // CHUNK
    done = set()
    if os.path.exists(part) and os.path.exists(state_f):
        try:
            st = json.load(open(state_f))
            if st.get("size") == size:
                done = set(st.get("done", []))
        except Exception:
            done = set()
    elif os.path.exists(part):                                  # an older single-connection download: keep the whole pieces it already has
        have = os.path.getsize(part)
        done = {i for i in range(n) if (i + 1) * CHUNK <= have}
    with open(part, "ab") as f:
        pass
    with open(part, "r+b") as f:
        f.truncate(size)
    lock = threading.Lock()
    todo = [i for i in range(n) if i not in done]
    got = [sum(min(CHUNK, size - i * CHUNK) for i in done)]
    start_got, t0 = got[0], time.time()
    err = []

    def save_state():
        try:
            with open(state_f, "w") as fh:
                json.dump({"size": size, "done": sorted(done)}, fh)
        except OSError:
            pass

    def worker():
        fh = open(part, "r+b")
        try:
            while True:
                with lock:
                    if not todo or err:
                        return
                    i = todo.pop(0)
                a, b = i * CHUNK, min(size, (i + 1) * CHUNK) - 1
                for attempt in range(6):
                    if cancel and cancel():
                        with lock:
                            err.append("cancel")
                        return
                    try:
                        req = urllib.request.Request(url, headers=_hdr(url, {"Range": "bytes=%d-%d" % (a, b)}))
                        with _OPENER.open(req, timeout=60) as r:
                            if r.status != 206:
                                raise RuntimeError("no piece")
                            pos = a
                            while True:
                                if cancel and cancel():
                                    raise Cancelled()
                                data = r.read(1 << 20)
                                if not data:
                                    break
                                fh.seek(pos)
                                fh.write(data)
                                pos += len(data)
                                with lock:
                                    got[0] += len(data)
                            if pos != b + 1:
                                raise RuntimeError("short piece")
                        with lock:
                            done.add(i)
                        break
                    except Cancelled:
                        with lock:
                            err.append("cancel")
                        return
                    except Exception as ex:
                        with lock:
                            got[0] -= 0
                        if attempt == 5:
                            with lock:
                                err.append(str(ex))
                            return
                        time.sleep(1 + attempt * 2)
        finally:
            fh.close()

    threads = [threading.Thread(target=worker, daemon=True) for _ in range(min(CONNECTIONS, len(todo)))]
    for t in threads:
        t.start()
    last = 0
    while any(t.is_alive() for t in threads):
        time.sleep(0.25)
        STATS.update(done=got[0], size=size, rate=(got[0] - start_got) / max(0.1, time.time() - t0), conns=sum(t.is_alive() for t in threads))
        if progress:
            rate = (got[0] - start_got) / max(0.1, time.time() - t0)
            progress(min(1.0, got[0] / float(size)), "%s %.0f of %.0f MB  (%.1f MB/s, %d connections)" % (label, got[0] / 1048576.0, size / 1048576.0, rate / 1048576.0,
                                                                                                         sum(t.is_alive() for t in threads)))
        if time.time() - last > 5:
            last = time.time()
            with lock:
                save_state()
    with lock:
        save_state()
    if "cancel" in err:
        raise Cancelled()
    if err or len(done) != n:
        raise RuntimeError("Download stopped (%s). Press again to carry on where it stopped." % (err[0] if err else "pieces missing"))
    os.replace(part, dest)
    try:
        os.remove(state_f)
    except OSError:
        pass
    return dest


def _download_one(url, dest, progress=None, cancel=None, label=""):
    """Downloads with resume. progress(fraction, text)."""
    part = dest + ".part"
    have = os.path.getsize(part) if os.path.exists(part) else 0
    req = urllib.request.Request(url, headers=_hdr(url, {"Range": "bytes=%d-" % have} if have else None))
    try:
        r = _OPENER.open(req, timeout=60)
    except urllib.error.HTTPError as ex:
        if ex.code == 416 and have:                    # the .part file is already complete
            os.replace(part, dest)
            return dest
        raise RuntimeError("Download failed (%s). %s" % (ex.code, GATED if ex.code in (401, 403) else ""))
    total = int(r.headers.get("Content-Length") or 0) + (have if r.status == 206 else 0)
    if r.status != 206:
        have = 0
    t0, got = time.time(), have
    with open(part, "ab" if have else "wb") as f:
        while True:
            if cancel and cancel():
                raise Cancelled()
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
            STATS.update(done=got, size=total, rate=(got - have) / max(0.1, time.time() - t0), conns=1)
            if progress and total:
                rate = (got - have) / max(0.1, time.time() - t0)
                progress(got / float(total), "%s %.0f of %.0f MB  (%.1f MB/s)" % (label, got / 1048576.0, total / 1048576.0, rate / 1048576.0))
    os.replace(part, dest)
    return dest


def whisper_ready(key):
    return os.path.exists(whisper_path(key))


def llm_ready(key):
    if str(key).startswith("cloud:"):                       # a cloud assistant is ready once its key is saved
        import cloud_llm
        return cloud_llm.has_key(key)
    return os.path.exists(llm_path(key)) and bool(llama_exe())


def install_whisper(key, progress=None, cancel=None):
    w = whisper_item(key)
    download(HF % (w[2], w[3]), whisper_path(key), progress, cancel, "Voice model")


def install_llm_model(key, progress=None, cancel=None):
    m = llm_item(key)
    download(HF % (m[2], m[3]), llm_path(key), progress, cancel, m[1].split(" (")[0])


# ---------------------------------------------------------------- the llama.cpp program (runs the language model)
def llama_exe():
    env = os.environ.get("LLAMA_SERVER")
    if env and os.path.exists(env):
        return env
    root = os.path.join(ai_dir(), "llama")
    name = "llama-server.exe" if sys.platform == "win32" else "llama-server"
    for r, _d, files in os.walk(root):
        if name in files:
            return os.path.join(r, name)
    return ""


def _github_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "MOT-Studio-Render", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8"))


def pick_llama_assets(names, nvidia):
    """Which downloads of a llama.cpp release to take on Windows: CUDA (with its runtime) on NVIDIA cards, else Vulkan, else plain CPU."""
    out = []
    if nvidia:
        cu = []
        for n in names:
            m = re.search(r"bin-win-cuda-(\d+)\.(\d+)-x64\.zip$", n)
            if m and not n.startswith("cudart"):
                cu.append(((int(m.group(1)), int(m.group(2))), n))
        if cu:
            old = [x for x in cu if x[0][0] <= 12]                # CUDA 12 runs on every current NVIDIA driver; 13 needs a very new one
            ver, main = max(old or cu)
            rt = [n for n in names if n.startswith("cudart") and ("cuda-%d.%d-" % ver) in n]
            return [main] + rt[:1]
    for pat in (r"bin-win-vulkan-x64\.zip$", r"bin-win-cpu-x64\.zip$", r"bin-win-avx2-x64\.zip$"):
        hit = [n for n in names if re.search(pat, n)]
        if hit:
            return hit[:1]
    return out


def install_llama(nvidia, progress=None, cancel=None):
    if sys.platform != "win32":
        raise RuntimeError("Automatic download of the language-model engine is for Windows. Set LLAMA_SERVER to a llama-server file.")
    assets, picks = {}, []
    try:                                           # the releases list, newest first: llama.cpp marks its builds 'pre-release', so 'latest' can point at a tag with no programs in it
        rels = _github_json("https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=12")
    except Exception:
        rels = [_github_json("https://api.github.com/repos/ggml-org/llama.cpp/releases/latest")]
    for rel in rels:
        assets = {a["name"]: a["browser_download_url"] for a in rel.get("assets", [])}
        picks = pick_llama_assets(list(assets), nvidia)
        if picks:
            break
    if not picks:
        raise RuntimeError("No Windows build was found in the latest llama.cpp release.")
    dest = os.path.join(ai_dir(), "llama")
    os.makedirs(dest, exist_ok=True)
    for i, n in enumerate(picks):
        z = os.path.join(dest, n)
        download(assets[n], z, (lambda f, t, i=i: progress((i + f) / len(picks), t)) if progress else None, cancel, "Engine")
        with zipfile.ZipFile(z) as zf:
            zf.extractall(dest)
        os.remove(z)


# ---------------------------------------------------------------- the writing assistant
SYSTEMS = {
    "image": ("You write prompts for AI image generators for an architecture and interior design studio in South Africa. The user describes what they want in a few words; the words may be spoken, "
              "misspelled, or in Afrikaans. Fix the wording and write ONE detailed English prompt of 50 to 110 words: the subject and layout, materials and colours, light and time of day, camera "
              "view and lens, mood. Photorealistic unless the user asks for another style. Keep every fact the user gave and do not invent room sizes. Output only the prompt, with no quotes and no explanation."),
    "video": ("You write prompts for AI video generators for an architecture studio. The user describes the shot in a few words (spoken, misspelled or Afrikaans is fine). Write ONE English prompt of "
              "40 to 90 words for a single continuous shot: what is in view, the camera movement (slow push in, orbit, pan, drone rise), the motion in the scene, light and mood. No cuts. "
              "Output only the prompt, with no quotes and no explanation."),
    "edit": ("You write short instructions for an AI picture-editing model. The user says what should change in a picture (spoken, misspelled or Afrikaans is fine). Write ONE clear English "
             "instruction of 1 to 3 sentences that says what to change and to keep everything else the same. Output only the instruction."),
    "fix": ("Correct the spelling, grammar and wording of the user's text. Keep its meaning and language. Output only the corrected text."),
}


def clean_reply(t):
    t = re.sub(r"<think>.*?</think>", "", t or "", flags=re.S).strip()
    t = re.sub(r"^(prompt|instruction)\s*:\s*", "", t, flags=re.I).strip()
    return t.strip("\"' \n")


class Llm:
    """The language model server on this computer: starts when needed, stops when idle or when the program closes."""
    proc = None
    key = ""
    vision = False
    lock = threading.Lock()
    idle = None

    @classmethod
    def alive(cls):
        try:
            with urllib.request.urlopen("http://127.0.0.1:%d/health" % PORT, timeout=2) as r:
                return r.status == 200
        except Exception:
            return False

    @classmethod
    def start(cls, key, progress=None, vision=False):
        with cls.lock:
            if cls.proc and cls.proc.poll() is None and cls.key == key and (cls.vision or not vision) and cls.alive():
                return
            cls.stop()
            exe, model = llama_exe(), llm_path(key)
            if not exe or not os.path.exists(model):
                raise RuntimeError("The writing assistant is not installed yet (Models > Voice and assistant).")
            args = [exe, "-m", model, "--host", "127.0.0.1", "--port", str(PORT), "-c", "8192" if vision else "4096", "-ngl", "99"]
            if vision and os.path.exists(mmproj_path(key)):
                args += ["--mmproj", mmproj_path(key)]
            cls.vision = bool(vision and os.path.exists(mmproj_path(key)))
            cls.proc = subprocess.Popen(args, cwd=os.path.dirname(exe), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        creationflags=0x08000000 if sys.platform == "win32" else 0)
            cls.key = key
            for i in range(240):
                time.sleep(0.5)
                if progress and i % 4 == 0:
                    progress("Waking the assistant...")
                if cls.proc.poll() is not None:
                    raise RuntimeError("The writing assistant could not start (the engine closed). A smaller model may suit this computer.")
                if cls.alive():
                    return
            raise RuntimeError("The writing assistant did not start in two minutes.")

    @classmethod
    def stop(cls):
        if cls.proc and cls.proc.poll() is None:
            try:
                cls.proc.terminate()
                cls.proc.wait(5)
            except Exception:
                try:
                    cls.proc.kill()
                except Exception:
                    pass
        cls.proc = None

    @classmethod
    def _arm_idle(cls):
        if cls.idle:
            cls.idle.cancel()
        cls.idle = threading.Timer(600, cls.stop)         # frees the graphics card after ten idle minutes
        cls.idle.daemon = True
        cls.idle.start()

    @classmethod
    def chat(cls, key, system, user, max_tokens=500, temperature=0.7, progress=None, images=None):
        """images: JPEG bytes of pictures the assistant should look at (needs a Gemma model and its picture reader, fetched here once)."""
        import base64
        if str(key).startswith("cloud:"):
            import cloud_llm
            return clean_reply(cloud_llm.chat(key, system, user, max_tokens, temperature, progress, images))
        if images and can_see(key):
            if progress and not os.path.exists(mmproj_path(key)):
                progress("Getting the picture reader (once)...")
            ensure_mmproj(key, (lambda f, t: progress(t)) if progress else None)
        else:
            images = None
        cls.start(key, progress, vision=bool(images))
        if key.startswith("qwen"):
            user = user + " /no_think"
        content = user if not images else [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(b).decode("ascii")}} for b in images] + [{"type": "text", "text": user}]
        body = {"messages": [{"role": "system", "content": system}, {"role": "user", "content": content}], "max_tokens": max_tokens, "temperature": temperature, "stream": False}
        req = urllib.request.Request("http://127.0.0.1:%d/v1/chat/completions" % PORT, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                d = json.loads(r.read().decode("utf-8"))
        except Exception as ex:
            raise RuntimeError("The writing assistant did not answer: %s" % ex)
        cls._arm_idle()
        return clean_reply(d["choices"][0]["message"]["content"])


atexit.register(Llm.stop)


# How each local image model likes its prompt. Matched by words in the model's name (first match wins).
STYLES = [
    (("moss",), "MOSS-Image. Write flowing natural-language description of 70 to 120 words: say what is in the foreground, middle and background and where things sit "
                "(left, right, centre). Put any text that must appear in the picture in double quotes. No keyword lists, no weights, no negative wording."),
    (("flux 3", "flux3"), "FLUX 3 Image Klein, editing a supplied picture. Write ONE imperative instruction of 60 to 110 words that starts with the scope, e.g. "
                          "\"Convert the entire image into a photorealistic architectural photograph ...\", says to keep the building's massing, proportions, openings and camera angle exactly as in the "
                          "picture, then names materials, vegetation, sky, light and mood. Natural sentences only, no keyword lists, no negative wording."),
    (("flux",), "FLUX. Write natural sentences of 50 to 90 words: the main subject first, then setting, materials, light, camera and lens, mood. No keyword lists, no quality tags, "
                "no weights, and nothing about what should NOT appear (it has no negative prompt)."),
    (("qwen-image-edit", "qwen image edit"), "Qwen-Image-Edit, editing a supplied picture. Write ONE imperative instruction of 40 to 90 words in clear sentences, e.g. \"Convert this "
                                            "architectural render into a photorealistic photograph ...\" or \"Change the ... to ...\", and say to keep the building's massing, proportions, openings "
                                            "and camera angle exactly as in the picture. Name materials, vegetation, sky and light. Put any text that must appear in double quotes. No keyword lists, no negative wording."),
    (("qwen",), "Qwen-Image. Write a rich, detailed description of 80 to 140 words in clear sentences: subject, layout, materials, colours, light, style. Put any text that must "
                "appear in the picture in double quotes. No keyword lists and no negative wording."),
    (("z-image", "z image", "zimage"), "Z-Image. Write a compact, concrete description of 40 to 80 words in plain sentences: subject, setting, light, camera. Photographic detail works well. "
                                       "No keyword lists, no negative wording."),
    (("sdxl", "sd 3", "sd3", "stable diffusion", "checkpoint"), "Stable Diffusion style. Write comma-separated phrases, not sentences, 35 to 70 words: subject, setting, materials, "
                                                                "lighting, lens, then quality words such as highly detailed, sharp focus, professional photograph."),
]
STYLE_DEFAULT = "Write clear natural sentences of 50 to 100 words: subject, setting, materials, light, camera, mood."


def style_for(model_name):
    n = (model_name or "").lower()
    for words, text in STYLES:
        if any(w in n for w in words):
            return text, words[0]
    return STYLE_DEFAULT, ""


def write_prompt_for(key, text, model_name, shape="", progress=None):
    """Rewrites a short description into the form one image model understands best."""
    style, _w = style_for(model_name)
    system = ("You write prompts for AI image generators for an architecture and interior design studio in South Africa. The user gives a brief idea; it may be spoken, "
              "misspelled or in Afrikaans, or may already be detailed. Fix the wording and write ONE English prompt for this model: " + style +
              " Keep every fact the user gave (and any style they named, such as a film or artist look, expressed in visual terms) and do not invent room sizes. "
              "Photorealistic unless the user asks for another style." + (" The picture shape is %s, so compose for it." % shape if shape and shape != "Auto" else "") +
              " Output only the prompt, with no quotes and no explanation.")
    return Llm.chat(key, system, text, max_tokens=400, progress=progress)


def write_prompt(key, text, kind="image", progress=None):
    return Llm.chat(key, SYSTEMS.get(kind, SYSTEMS["image"]), text, progress=progress)


# ---------------------------------------------------------------- Whisper
_WH = {}


def transcribe(key, audio, progress=None):
    """audio: float32 numpy array, 16 kHz mono. Returns the text."""
    from pywhispercpp.model import Model
    path = whisper_path(key)
    if not os.path.exists(path):
        raise RuntimeError("The voice model is not installed yet (Models > Voice and assistant).")
    if _WH.get("key") != key:
        if progress:
            progress("Loading the voice model...")
        _WH["m"], _WH["key"] = Model(path, n_threads=max(2, (os.cpu_count() or 4) - 1), print_progress=False, print_realtime=False), key
    segs = _WH["m"].transcribe(audio, language="")           # empty language: Whisper detects English or Afrikaans by itself
    return " ".join(s.text.strip() for s in segs).strip()


def pcm_to_float(data, rate, channels, fmt):
    """Raw microphone bytes -> 16 kHz mono float32. fmt: 'int16', 'int32', 'uint8' or 'float32'."""
    import numpy as np
    dt = {"int16": np.int16, "int32": np.int32, "uint8": np.uint8, "float32": np.float32}[fmt]
    a = np.frombuffer(data, dtype=dt).astype(np.float32)
    if fmt == "int16":
        a /= 32768.0
    elif fmt == "int32":
        a /= 2147483648.0
    elif fmt == "uint8":
        a = (a - 128.0) / 128.0
    if channels > 1:
        a = a[: len(a) // channels * channels].reshape(-1, channels).mean(axis=1)
    if rate != 16000 and len(a):
        n = int(len(a) * 16000.0 / rate)
        a = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)
    return a
