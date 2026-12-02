"""Cloud models called directly with the Comfy API key (Comfy Router). No ComfyUI needed on this computer.
POST https://api.comfy.org/v2/models/<model id>  with header X-API-Key. Reference pictures go in as data URIs (up to 10)."""
import base64
import json
import math
import time
import urllib.error
import urllib.request
import uuid

BASE = "https://api.comfy.org/v2/models/"
MODELS = {"Seedream 5.5 (cloud)": "byteplus/seedream-5-5-261028"}        # name shown in the program -> Comfy Router model id
MAX_IMAGES = 10


class CloudError(Exception):
    pass


def size_for(w, h):
    """Seedream wants 'WxH' with 0.92 to 4.6 million pixels and an aspect ratio between 1:16 and 16:1. Match the picture's shape, about 4 MP."""
    if not w or not h:
        return "2K"
    ar = max(1 / 16.0, min(16.0, w / float(h)))
    px = 3900000.0
    ww = int(round(math.sqrt(px * ar) / 16.0)) * 16
    hh = int(round(math.sqrt(px / ar) / 16.0)) * 16
    while ww * hh > 4620000:
        ww, hh = ww - 16, hh - 16
    return "%dx%d" % (max(ww, 16), max(hh, 16))


def _explain(code, body, err_type):
    parts = []
    try:
        j = json.loads(body)
        if isinstance(j, dict):
            e = j.get("error")
            for v in ((e.get("message") if isinstance(e, dict) else e), j.get("message"), j.get("detail"), j.get("upstream_detail")):
                if v and str(v) not in parts:
                    parts.append(str(v))
    except Exception:
        pass
    if parts:
        txt = " - ".join(parts)
        return ("Rejected by the cloud (%s): %s" % (code, txt))[:700]
    if code in (401, 403):
        return "The Comfy API key was refused. Check it under Cloud account."
    if code == 402:
        return "Not enough credits on your Comfy account."
    return "The cloud refused the job (%s%s): %s" % (code, " " + err_type if err_type else "", body[:500])


def _post(key, model_id, body, progress=None, msg=""):
    req = urllib.request.Request(BASE + model_id, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"X-API-Key": key, "Content-Type": "application/json", "Idempotency-Key": uuid.uuid4().hex, "User-Agent": "MCP-Render-Studio"})
    if progress and msg:
        progress(msg)
    try:
        with urllib.request.urlopen(req, timeout=620) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as ex:
        raise CloudError(_explain(ex.code, ex.read().decode("utf-8", "replace"), ex.headers.get("X-Comfy-Error-Type", "")))
    except Exception as ex:
        raise CloudError("Could not reach the Comfy cloud: %s" % ex)
    if isinstance(data, dict) and data.get("error"):
        e = data["error"]
        raise CloudError(str(e.get("message") if isinstance(e, dict) else e))
    return data


def _download(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "MCP-Render-Studio"}), timeout=120) as r:
        return r.read()


def generate(key, model_id, prompt, images_png, seed, size, progress=None):
    """Returns a list of PNG/JPEG bytes. Raises CloudError with a plain message."""
    if not (prompt or "").strip():
        raise CloudError("Write a prompt first: this model needs a description of what to make.")
    body = {"prompt": prompt, "response_format": "b64_json", "watermark": False, "size": size}
    if seed is not None and seed >= 0:
        body["seed"] = int(seed)
    if images_png:
        body["image"] = ["data:image/png;base64," + base64.b64encode(p).decode() for p in images_png[:MAX_IMAGES]]
    data = _post(key, model_id, body, progress, "Sending to the cloud... this takes about a minute.")
    out = []
    for it in (data.get("data") or []):
        if it.get("b64_json"):
            out.append(base64.b64decode(it["b64_json"]))
        elif it.get("url"):
            out.append(_download(it["url"]))
    if not out:
        raise CloudError("The cloud finished but sent no picture.")
    return out


UPSCALER = "freepik/ai-image-upscaler-precision-v2"
ASSISTANT = "vertexai/gemini-3.5-flash"


def upscale(key, png, scale=2, flavor="photo", progress=None):
    """AI upscaler (Freepik Precision V2 through the Comfy Router). Returns the picture bytes."""
    data = _post(key, UPSCALER, {"image": base64.b64encode(png).decode(), "scale_factor": int(scale), "flavor": flavor}, progress, "Upscaling in the cloud...")
    d = data.get("data", data) if isinstance(data, dict) else {}
    urls = d.get("generated") or []
    if not urls:
        raise CloudError("The upscaler finished but sent no picture.")
    return _download(urls[0])


def assistant(key, instruction, text, images_png, progress=None):
    """Text out: writes or refines prompts, describes pictures (Gemini through the Comfy Router)."""
    parts = []
    if text:
        parts.append({"text": text})
    for p in (images_png or [])[:6]:
        parts.append({"inlineData": {"mimeType": "image/png", "data": base64.b64encode(p).decode()}})
    if not parts:
        raise CloudError("Give the assistant some text or a picture.")
    body = {"contents": [{"role": "user", "parts": parts}], "generationConfig": {"temperature": 0.7, "maxOutputTokens": 1024}}
    if instruction:
        body["systemInstruction"] = {"parts": [{"text": instruction}]}
    data = _post(key, ASSISTANT, body, progress, "Asking the assistant...")
    d = data.get("data", data) if isinstance(data, dict) and "candidates" not in data else data
    try:
        return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"]).strip()
    except Exception:
        raise CloudError("The assistant sent no text.")


# ---------------------------------------------------------------- video (Seedance through the Comfy Router) and background removal
VIDEO_MODELS = {                                     # name shown -> (model id with pictures, model id for text only)
    "Seedance 2.5": ("byteplus/dreamina-seedance-2-5-260628", "byteplus/dreamina-seedance-2-5-260628"),
    "Seedance 2.0": ("byteplus/dreamina-seedance-2-0-260128", "byteplus/dreamina-seedance-2-0-260128"),
    "Seedance 2.0 Fast": ("byteplus/dreamina-seedance-2-0-fast-260128", "byteplus/dreamina-seedance-2-0-fast-260128"),
    "Seedance 1.0 Pro": ("byteplus/seedance-1-0-pro-250528", "byteplus/seedance-1-0-pro-250528"),
    "Seedance 1.0 Lite": ("byteplus/seedance-1-0-lite-i2v-250428", "byteplus/seedance-1-0-lite-t2v-250428"),
}
REMOVE_BG = "bria/image-edit-remove-background"


def _find(d, names):
    """First string value stored under one of these keys anywhere in a JSON answer (the video address sits at a different depth per model)."""
    if isinstance(d, dict):
        for k in names:
            if isinstance(d.get(k), str) and d[k].startswith("http"):
                return d[k]
            if isinstance(d.get(k), dict) and isinstance(d[k].get("url"), str):
                return d[k]["url"]
        for v in d.values():
            r = _find(v, names)
            if r:
                return r
    elif isinstance(d, list):
        for v in d:
            r = _find(v, names)
            if r:
                return r
    return None


def _call(key, url, method="GET", body=None):
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode("utf-8"), method=method,
                                 headers={"X-API-Key": key, "Content-Type": "application/json", "Idempotency-Key": uuid.uuid4().hex, "User-Agent": "MCP-Render-Studio"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            raw = r.read().decode("utf-8") or "{}"
            return r.status, json.loads(raw), r.headers
    except urllib.error.HTTPError as ex:
        raise CloudError(_explain(ex.code, ex.read().decode("utf-8", "replace"), ex.headers.get("X-Comfy-Error-Type", "")))
    except Exception as ex:
        raise CloudError("Could not reach the Comfy cloud: %s" % ex)


def _queue(key, model_id, body, progress=None, stopped=None, wait_max=1500):
    """Queue mode: submit, then poll the response address (200 = finished, 202 = still running) and honour Retry-After. Long jobs like video use it."""
    from urllib.parse import urljoin
    code, sub, _h = _call(key, BASE + model_id + "/requests", "POST", body)
    rid = sub.get("request_id") if isinstance(sub, dict) else None
    if not rid:
        raise CloudError("The cloud did not accept the video job.")
    resp = urljoin(BASE, sub.get("response_url") or (model_id + "/requests/" + rid))
    if not resp.startswith("http"):
        resp = BASE + model_id + "/requests/" + rid
    t0 = time.time()
    while True:
        if stopped and stopped():
            try:
                if sub.get("cancel_url"):
                    _call(key, urljoin(BASE, sub["cancel_url"]), "POST", {})
            except Exception:
                pass
            raise CloudError("Stopped.")
        code, data, h = _call(key, resp)
        st = str((data or {}).get("status", "")).lower() if isinstance(data, dict) else ""
        if st in ("failed", "error", "cancelled", "canceled", "expired"):
            e = data.get("error")
            raise CloudError("The cloud job %s: %s" % (st, (e.get("message") if isinstance(e, dict) else e) or ""))
        if code == 200:
            return data
        if time.time() - t0 > wait_max:
            raise CloudError("The cloud took too long (over %d minutes)." % (wait_max // 60))
        if progress:
            progress("Rendering in the cloud... %d s%s" % (time.time() - t0, (" (" + st + ")") if st else ""))
        try:
            wait = max(2.0, min(15.0, float(h.get("Retry-After", 5))))
        except Exception:
            wait = 5.0
        end = time.time() + wait
        while time.time() < end:
            if stopped and stopped():
                break
            time.sleep(0.25)


def video(key, model_name, prompt, first=None, last=None, refs=None, duration=5, ratio="16:9", resolution="720p", progress=None, stopped=None):
    """Makes one video clip. first/last/refs are picture bytes. Returns (video bytes, last frame bytes or None)."""
    with_pic, text_only = VIDEO_MODELS[model_name]
    if not (prompt or "").strip() and not first:
        raise CloudError("Write a prompt first (or connect a start picture).")
    content = [{"type": "text", "text": prompt or "Gently animate this picture."}]

    def pic(b, role):
        content.append({"type": "image_url", "role": role, "image_url": {"url": "data:image/png;base64," + base64.b64encode(b).decode()}})
    if first:
        pic(first, "first_frame")
    if last and first:
        pic(last, "last_frame")
    for r in (refs or [])[:4]:
        pic(r, "reference_image")
    body = {"content": content, "duration": int(duration), "ratio": ratio, "resolution": resolution, "return_last_frame": True}
    data = _queue(key, with_pic if (first or refs) else text_only, body, progress, stopped)
    url = _find(data, ("video_url", "video", "url"))
    if not url:
        raise CloudError("The cloud finished but sent no video.")
    if progress:
        progress("Downloading the video...")
    vid = _download(url)
    lf = _find(data, ("last_frame_url",))
    try:
        lastb = _download(lf) if lf else None
    except Exception:
        lastb = None
    return vid, lastb


def remove_background(key, png, progress=None):
    """Cut-out with a transparent background (Bria through the Comfy Router). Returns PNG bytes."""
    data = _post(key, REMOVE_BG, {"image": base64.b64encode(png).decode()}, progress, "Removing the background in the cloud...")
    url = _find(data, ("image_url",))
    if not url:
        raise CloudError("The cloud finished but sent no picture.")
    return _download(url)
