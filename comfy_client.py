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

    def interrupt(self):
        try:
            self._req("/interrupt", data=b"", timeout=5).close()
        except Exception:
            pass

    def wait(self, pid, tick=None, timeout=900, want=None):
        t0 = time.time()
        while time.time() - t0 < timeout:
            time.sleep(1.0)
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
                        raise ComfyError(str(m[1].get("exception_message") or "ComfyUI execution error").strip())
                raise ComfyError("ComfyUI execution error")
            if want == "video":
                vids = [im for node in (h.get("outputs") or {}).values() for k in ("images", "gifs", "videos") for im in node.get(k, [])
                        if im.get("type") != "temp" and str(im.get("filename", "")).lower().endswith(self.VIDEO_EXT)]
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
