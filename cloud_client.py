"""Cloud models called directly with the Comfy API key (Comfy Router). No ComfyUI needed on this computer.
POST https://api.comfy.org/v2/models/<model id>  with header X-API-Key. Reference pictures go in as data URIs (up to 10)."""
import base64
import json
import math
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
