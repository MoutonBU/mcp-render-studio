"""ComfyUI client: sends a workflow to a running ComfyUI and collects the pictures. Standard library only.

Workflows are ComfyUI 'API format' JSON. Placeholders in any text value:
  {{prompt}} {{seed}} {{width}} {{height}} {{image}} {{markup}} {{mask}}
{{image}} = the original screenshot, {{markup}} = screenshot with the drawn markup, {{mask}} = white-on-black brush mask."""
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

CLOUD_NODE = re.compile(r"ByteDance|Seedream|OpenAIDalle|OpenAIGPTImage|GeminiImage|IdeogramV|Recraft|BFL|FluxPro|FluxKontextPro|FluxKontextMax|StabilityStable|Luma|Kling|Runway|Vidu|Pika|MinimaxImage|Moonvalley|Tripo|Rodin", re.I)


def quality_of(wf):
    """(defaults, presets) for a workflow that has {{steps}} / {{cfg}} placeholders, else None. A node's _meta may carry rs_defaults {steps, cfg} and
    rs_presets {"Low": [steps, cfg], "Medium": ..., "High": ...}; they feed the Steps / CFG boxes and the quality presets on the generator card."""
    if not isinstance(wf, dict) or "{{steps}}" not in json.dumps(wf):
        return None
    d, pr = {"steps": 20, "cfg": 1.0}, {}
    for n in wf.values():
        m = (n.get("_meta") or {}) if isinstance(n, dict) else {}
        d.update(m.get("rs_defaults") or {})
        pr = m.get("rs_presets") or pr
    return d, pr


def fill_workflow(template, vars_):
    numeric = {"seed": vars_["seed"], "width": vars_["width"], "height": vars_["height"], "frames": vars_.get("frames", 0), "fps": vars_.get("fps", 0)}
    q = quality_of(template)
    if q:
        numeric["steps"] = int(vars_["steps"]) if vars_.get("steps") is not None else int(q[0]["steps"])
        numeric["cfg"] = float(vars_["cfg"]) if vars_.get("cfg") is not None else float(q[0]["cfg"])
    text = {"prompt": vars_["prompt"], "image": vars_.get("image", ""), "markup": vars_.get("markup", ""), "mask": vars_.get("mask", "")}

    def walk(v):
        if isinstance(v, str):
            m = re.fullmatch(r"\{\{(\w+)\}\}", v)
            if m and m.group(1) in numeric:
                return numeric[m.group(1)]
            return re.sub(r"\{\{(\w+)\}\}", lambda mm: text.get(mm.group(1), str(numeric.get(mm.group(1), mm.group(0)))), v)
        if isinstance(v, list):
            return [walk(x) for x in v]
        if isinstance(v, dict):
            return {k: walk(x) for k, x in v.items()}
        return v
    return walk(template)


def is_cloud_workflow(wf):
    return any(isinstance(n, dict) and CLOUD_NODE.search(str(n.get("class_type", ""))) for n in wf.values())


def needs_image(wf):
    return bool(re.search(r"\{\{(image|markup|mask)\}\}", json.dumps(wf)))


class ComfyError(Exception):
    pass


class ComfyClient:
    def __init__(self, base):
        self.base = base.rstrip("/")
        self.client_id = uuid.uuid4().hex

    def _req(self, path, data=None, headers=None, timeout=30):
        req = urllib.request.Request(self.base + path, data=data, headers=headers or {})
        return urllib.request.urlopen(req, timeout=timeout)

    def alive(self):
        try:
            with self._req("/system_stats", timeout=2.5) as r:
                return r.status == 200
        except Exception:
            return False

    def upload(self, name, png_bytes):
        b = uuid.uuid4().hex
        parts = []
        for k, v in (("overwrite", "true"),):
            parts.append(("--%s\r\nContent-Disposition: form-data; name=\"%s\"\r\n\r\n%s\r\n" % (b, k, v)).encode())
        parts.append(("--%s\r\nContent-Disposition: form-data; name=\"image\"; filename=\"%s\"\r\nContent-Type: image/png\r\n\r\n" % (b, name)).encode())
        parts.append(png_bytes)
        parts.append(("\r\n--%s--\r\n" % b).encode())
        try:
            with self._req("/upload/image", data=b"".join(parts), headers={"Content-Type": "multipart/form-data; boundary=" + b}, timeout=120) as r:
                j = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as ex:
            raise ComfyError("Upload failed (%s)." % ex.code)
        return (j["subfolder"] + "/" + j["name"]) if j.get("subfolder") else j["name"]

    FILE_INPUTS = ("unet_name", "clip_name", "clip_name1", "clip_name2", "clip_name3", "vae_name", "lora_name", "ckpt_name", "control_net_name", "model_name")

    def _options(self, cls, key):
        """The file names ComfyUI itself lists for one loader setting (exact spelling, with its own slashes)."""
        cache = self.__dict__.setdefault("_opt_cache", {})
        if cls not in cache:
            try:
                with self._req("/object_info/" + urllib.parse.quote(cls), timeout=30) as r:
                    cache[cls] = json.loads(r.read().decode("utf-8")).get(cls, {})
            except Exception:
                cache[cls] = {}
        spec = ((cache[cls].get("input") or {}).get("required") or {}).get(key) or ((cache[cls].get("input") or {}).get("optional") or {}).get(key)
        if not spec:
            return []
        if isinstance(spec[0], list):
            return spec[0]
        if len(spec) > 1 and isinstance(spec[1], dict):
            return spec[1].get("options") or []
        return []

    def match_files(self, workflow):
        """Writes each model file name the way ComfyUI lists it: Windows uses \\ in sub folders (H3\\x.safetensors), and a file may sit in a
        sub folder the workflow does not name. Matched by the full path first, then by the file name alone."""
        wf = json.loads(json.dumps(workflow))
        norm = lambda s: s.replace("\\", "/").lower()       # noqa: E731
        for n in wf.values():
            if not isinstance(n, dict):
                continue
            ins = n.get("inputs") or {}
            for k in self.FILE_INPUTS:
                v = ins.get(k)
                if not isinstance(v, str) or not v or "{{" in v:
                    continue
                opts = [o for o in self._options(n.get("class_type", ""), k) if isinstance(o, str)]
                if not opts or v in opts:
                    continue
                hit = next((o for o in opts if norm(o) == norm(v)), None) or \
                    next((o for o in opts if norm(o).rsplit("/", 1)[-1] == norm(v).rsplit("/", 1)[-1]), None)
                if hit:
                    ins[k] = hit
        return wf

    def watch_previews(self, on_image, on_step=None):
        """Listens to ComfyUI's live previews (a small picture of the clip as it forms, every step) and calls on_image(jpeg/png bytes).
        on_step(value, max) gets the step progress. Returns a stop() function. Does nothing when the websocket package is missing."""
        try:
            import websocket
        except Exception:
            return lambda: None
        import struct
        import threading
        url = self.base.replace("http://", "ws://").replace("https://", "wss://") + "/ws?clientId=" + self.client_id
        state = {"stop": False, "ws": None}

        def run():
            while not state["stop"]:
                try:
                    ws = websocket.create_connection(url, timeout=10)
                    state["ws"] = ws
                    ws.settimeout(1.0)
                    while not state["stop"]:
                        try:
                            op, data = ws.recv_data()
                        except websocket.WebSocketTimeoutException:
                            continue
                        if op == 2 and len(data) > 8:                       # binary: 4 bytes event, 4 bytes picture type, picture
                            ev = struct.unpack(">I", data[:4])[0]
                            if ev == 1:
                                on_image(bytes(data[8:]))
                            elif ev == 4:                                   # newer ComfyUI: 4 bytes length, metadata json, picture
                                ln = struct.unpack(">I", data[4:8])[0]
                                on_image(bytes(data[8 + ln:]))
                        elif op == 1 and on_step:
                            try:
                                j = json.loads(data.decode("utf-8"))
                                if j.get("type") == "progress":
                                    on_step(j["data"].get("value", 0), j["data"].get("max", 0))
                                elif j.get("type") == "executing" and j["data"].get("node"):
                                    on_step(-1, str(j["data"]["node"]))          # which part of the job is running now
                            except Exception:
                                pass
                except Exception:
                    if state["stop"]:
                        break
                    import time as _t
                    _t.sleep(1.0)
            try:
                state["ws"] and state["ws"].close()
            except Exception:
                pass
        threading.Thread(target=run, daemon=True).start()

        def stop():
            state["stop"] = True
        return stop

    def queue(self, workflow, api_key=""):
        try:
            workflow = self.match_files(workflow)
        except Exception:
            pass
        body = {"prompt": workflow, "client_id": self.client_id, "extra_data": {}}
        if api_key:
            body["extra_data"]["api_key_comfy_org"] = api_key     # how ComfyUI learns the Comfy account key for paid Partner Nodes
        try:
            with self._req("/prompt", data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"}) as r:
                return json.loads(r.read().decode("utf-8"))["prompt_id"]
        except urllib.error.HTTPError as ex:
            raise ComfyError(_explain(ex.read().decode("utf-8", "replace"), ex.code))

    VIDEO_EXT = (".mp4", ".webm", ".mov", ".mkv", ".webp", ".gif")

    def _running(self):
        """Number of prompts the engine is running or holding right now (None when it does not answer)."""
        try:
            with self._req("/queue", timeout=4) as r:
                q = json.loads(r.read().decode("utf-8"))
            return len(q.get("queue_running") or []) + len(q.get("queue_pending") or [])
        except Exception:
            return None

    def interrupt(self):
        """Stops the running prompt and drops everything waiting behind it. When the engine is wedged (the prompt does not leave the queue within 15 s: stuck in a model load, nothing in the log),
        the engine this program started is stopped so the next run starts a fresh one, instead of every new press piling another prompt behind the stuck one."""
        try:
            self._req("/queue", data=json.dumps({"clear": True}).encode("utf-8"), headers={"Content-Type": "application/json"}, timeout=5).close()
        except Exception:
            pass
        try:
            self._req("/interrupt", data=b"", timeout=5).close()
        except Exception:
            pass
        t0 = time.time()
        while time.time() - t0 < 15:
            n = self._running()
            if not n:
                return
            time.sleep(1.0)
        try:
            import mot_studio_render as M
            M.restart_engine_later()
        except Exception:
            pass

    # ---- live step progress: ComfyUI sends it over a web socket (a small reader of our own, no extra package)
    def _watch(self, pid):
        import base64
        import os
        import socket
        import struct
        import urllib.parse as up
        u = up.urlparse(self.base)
        self.steps = None
        self._watching = True
        try:
            sk = socket.create_connection((u.hostname, u.port or 80), timeout=10)
            key = base64.b64encode(os.urandom(16)).decode()
            sk.sendall(("GET /ws?clientId=%s HTTP/1.1\r\nHost: %s:%s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n"
                        % (self.client_id, u.hostname, u.port or 80, key)).encode())
            buf = b""
            while b"\r\n\r\n" not in buf:
                d = sk.recv(4096)
                if not d:
                    return
                buf += d
            buf = buf.split(b"\r\n\r\n", 1)[1]
            sk.settimeout(2.0)

            def need(n):
                nonlocal buf
                while len(buf) < n:
                    if not self._watching:
                        raise EOFError
                    try:
                        d = sk.recv(65536)
                    except socket.timeout:
                        continue
                    if not d:
                        raise EOFError
                    buf += d
                out, buf = buf[:n], buf[n:]
                return out
            while self._watching:
                h = need(2)
                op, ln = h[0] & 15, h[1] & 127
                if ln == 126:
                    ln = struct.unpack(">H", need(2))[0]
                elif ln == 127:
                    ln = struct.unpack(">Q", need(8))[0]
                data = need(ln) if ln < 50_000_000 else b""
                if op == 8:
                    return
                if op == 1:
                    try:
                        m = json.loads(data.decode("utf-8"))
                    except Exception:
                        continue
                    d = m.get("data") or {}
                    if m.get("type") == "progress" and d.get("max", 0) > 1 and d.get("prompt_id", pid) == pid:
                        self.steps = (int(d.get("value", 0)), int(d["max"]), time.time())
                    elif m.get("type") == "progress_state" and d.get("prompt_id", pid) == pid:
                        for nd in (d.get("nodes") or {}).values():
                            if nd.get("state") == "running" and nd.get("max", 0) > 1:
                                self.steps = (int(nd.get("value", 0)), int(nd["max"]), time.time())
        except Exception:
            pass
        finally:
            self._watching = False

    def step_text(self):
        """'step 3 of 8, about 2:10 left' while a sampler runs, else ''."""
        st = getattr(self, "steps", None)
        if not st:
            return ""
        v, mx, _t = st
        t0 = getattr(self, "_step_t0", None)
        if v <= 1 or not t0:
            if v <= 1:
                self._step_t0 = time.time() if not t0 or v == 0 else t0
            return "step %d of %d" % (v, mx)
        per = (time.time() - t0) / max(1, v - 1)
        left = int(per * (mx - v))
        return "step %d of %d, about %d:%02d left" % (v, mx, left // 60, left % 60)

    def wait(self, pid, tick=None, timeout=900, want=None, poll_interval=1.0):
        import threading
        self.steps, self._step_t0 = None, None
        threading.Thread(target=self._watch, args=(pid,), daemon=True).start()
        try:
            return self._wait(pid, tick, timeout, want, poll_interval)
        finally:
            self._watching = False

    def _wait(self, pid, tick=None, timeout=900, want=None, poll_interval=1.0):
        t0 = time.time()
        while time.time() - t0 < timeout:
            time.sleep(poll_interval)
            if tick:
                tick(int(time.time() - t0))
            try:
                with self._req("/history/" + pid) as r:
                    h = json.loads(r.read().decode("utf-8")).get(pid)
            except Exception:
                continue
            if not h:
                continue
            st = h.get("status", {})
            if st.get("status_str") == "error":
                for m in st.get("messages", []):
                    if m and m[0] == "execution_error":
                        msg = str(m[1].get("exception_message") or "ComfyUI execution error").strip()
                        if "show_progress_bar" in msg:             # an unreadable taeh3 preview file: turn it off, the next run works
                            try:
                                import model_kits
                                model_kits.disable_preview_decoder()
                            except Exception:
                                pass
                            raise ComfyError("The live-preview file for MiniMax could not be read by this engine, so I turned it off. Press the button again.")
                        raise ComfyError(msg)
                raise ComfyError("ComfyUI execution error")
            if want == "video":
                vids = [im for node in (h.get("outputs") or {}).values() for k in ("images", "gifs", "videos") for im in node.get(k, [])
                        if im.get("type") not in ("temp", "input") and str(im.get("filename", "")).lower().endswith(self.VIDEO_EXT)]       # not the clip we sent in: a Load Video node lists it in the history too
                if vids:
                    return vids
                if st.get("completed"):
                    raise ComfyError("The workflow finished but made no video. It needs a Save Video node.")
                continue
            imgs = [im for node in (h.get("outputs") or {}).values() for im in node.get("images", []) if im.get("type") != "temp"]
            if imgs:
                return imgs
            if st.get("completed"):
                raise ComfyError("The workflow finished but made no picture. It needs a Save Image node.")
        raise ComfyError("Timed out waiting for ComfyUI.")

    def fetch_image(self, im):
        q = urllib.parse.urlencode({"filename": im["filename"], "subfolder": im.get("subfolder", ""), "type": im.get("type", "output")})
        with self._req("/view?" + q, timeout=120) as r:
            return r.read()


def _explain(text, status):
    try:
        j = json.loads(text)
        out = []
        if isinstance(j.get("error"), dict) and j["error"].get("message"):
            out.append(j["error"]["message"])
        for n in (j.get("node_errors") or {}).values():
            for e in n.get("errors", []):
                out.append("%s: %s%s" % (n.get("class_type"), e.get("message"), (" - " + e["details"]) if e.get("details") else ""))
        if out:
            return "\n".join(out)
    except Exception:
        pass
    return "ComfyUI refused the job (%s): %s" % (status, text[:400])


DETAIL_PROMPT = ("Keep the picture exactly as it is: same building, composition, camera, colours and light. Only add fine photographic detail: crisp material texture "
                 "(brick, plaster, timber grain, stone, roof tiles, glass reflections), realistic foliage and grass, natural surface wear. Do not add or remove objects.")


def refine_workflow(wf, denoise=0.35):
    """A light second pass from a first result: the same model, but the (enlarged) result is also the starting latent, redrawn only a little (denoise).
    Returns a new workflow, or None when this one has no sampler, VAE or picture input to build it from."""
    import copy
    w = copy.deepcopy(wf)
    ks = [k for k, n in w.items() if isinstance(n, dict) and n.get("class_type") == "KSampler"]
    dec = [n for n in w.values() if isinstance(n, dict) and n.get("class_type") == "VAEDecode"]
    scale = [k for k, n in w.items() if isinstance(n, dict) and n.get("class_type") == "ImageScale"]
    if len(ks) != 1 or not dec or not scale or not needs_image(wf):
        return None
    vae = dec[0]["inputs"].get("vae")
    nid = str(max(int(k) for k in w if k.isdigit()) + 1)
    w[nid] = {"class_type": "VAEEncode", "inputs": {"pixels": [scale[0], 0], "vae": vae}, "_meta": {"title": "Encode first result"}}
    w[ks[0]]["inputs"]["latent_image"] = [nid, 0]
    w[ks[0]]["inputs"]["denoise"] = float(denoise)
    return w
