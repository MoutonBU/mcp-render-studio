"""OpenRouter: one key for most picture models (Nano Banana 3 / Pro, Seedream 5.5 / 5.0, FLUX, GPT Image, Grok Imagine, Recraft ...) and for the writing assistant (Claude, ChatGPT, Gemini).
The program prefers OpenRouter whenever the model exists there. Whatever only Comfy has (video models, upscalers, background removal, layered SVG, the Nano Banana upscale task, web search grounding, the 3D partner nodes)
automatically uses the Comfy key instead. With only an OpenRouter key saved, the cards that need Comfy say so in plain words.
Picture API: POST https://openrouter.ai/api/v1/images  (model, prompt, n, resolution, aspect_ratio, input_references, seed, background, output_format, response_format)."""
import base64
import json
import os
import re
import time
import urllib.error
import urllib.request

BASE = "https://openrouter.ai/api/v1"
SENTINEL = "or:"                    # what win.cloud_key() returns when only an OpenRouter key is saved: it opens the cards, and any call that really needs Comfy stops with a plain message
NEED_COMFY = "This model only runs on Comfy (it is not on OpenRouter). Add your Comfy API key under Cloud account to use it."
UA = "MOT-Studio-Render"

# the program's Comfy model ids -> OpenRouter ids
ROUTE = {
    "byteplus/seedream-5-5-261028": "bytedance-seed/seedream-5-5",
    "byteplus/seedream-5-0-pro-260628": "bytedance-seed/seedream-5-0-pro",
    "byteplus/seedream-5-0-flash-260915": "bytedance-seed/seedream-5-0-flash",
    "byteplus/seedream-4-5-251128": "bytedance-seed/seedream-4.5",
    "bfl/flux-3.1-image": "black-forest-labs/flux-3-1-image",
    "bfl/flux-2-pro": "black-forest-labs/flux.2-pro",
    "bfl/flux-2-max": "black-forest-labs/flux.2-max",
    "openai/gpt-image-2": "openai/gpt-image-2",
    "vertexai/gemini-nano-banana-pro-3": "google/gemini-nano-banana-3",
    "vertexai/gemini-nano-banana-2.1": "google/gemini-nano-banana-2.1",
    "vertexai/gemini-3.1-flash-lite-image": "google/gemini-3.1-flash-lite-image",
    "vertexai/gemini-3-pro-image": "google/gemini-3-pro-image",
    "vertexai/gemini-3.1-flash-image": "google/gemini-3.1-flash-image",
    "xai/grok-imagine-image-2.0": "x-ai/grok-imagine-image-2.0",
    "xai/grok-imagine-image": "x-ai/grok-imagine-image-2.0",
    "recraft/recraftv3": "recraft/recraft-v3",
    "meta/muse-image-2.0": "meta/muse-image-2",
    "qwen/qwen-image-3.0-pro": "qwen/qwen-image-3-pro",
    "qwen/qwen-image-3.0": "qwen/qwen-image-3",
}


class ORError(Exception):
    pass


# ---------------------------------------------------------------- the key
def _llm():
    import cloud_llm
    return cloud_llm


def key():
    try:
        return _llm().api_key("openrouter")
    except Exception:
        return ""


def has_key():
    return bool(key())


def cheapest():
    """True (the default): when both keys are saved, every run goes to whichever of OpenRouter and Comfy quotes the lower price right now."""
    try:
        import mot_studio_render as M
        return bool(M.SETTINGS.get("or_cheapest", True))
    except Exception:
        return True


def prefer():
    """True (the default): use OpenRouter whenever the model is there. Untick it to keep using Comfy credits for everything."""
    try:
        import mot_studio_render as M
        return bool(M.SETTINGS.get("or_prefer", True))
    except Exception:
        return True


def set_prefer(on):
    import mot_studio_render as M
    M.SETTINGS["or_prefer"] = bool(on)
    M.save_settings()


def is_sentinel(k):
    return str(k or "").startswith(SENTINEL)


# ---------------------------------------------------------------- what OpenRouter has
_IMG = {"t": 0.0, "d": None}


def _cache_file():
    try:
        import mot_studio_render as M
        return os.path.join(M.DATA_DIR, "openrouter_image_models.json")
    except Exception:
        return ""


def image_models(force=False, net=True):
    """{openrouter id: supported_parameters} of every picture model OpenRouter offers (public list, kept for a day). net=False: only what is already saved on this computer (used at start-up, which must not wait for the internet)."""
    if _IMG["d"] is not None and not force and (not net or time.time() - _IMG["t"] < 6 * 3600):
        return _IMG["d"]
    fp = _cache_file()
    try:
        if fp and os.path.isfile(fp) and not force and (not net or time.time() - os.path.getmtime(fp) < 24 * 3600):
            _IMG["d"], _IMG["t"] = json.load(open(fp, encoding="utf-8")), time.time()
            return _IMG["d"]
    except Exception:
        pass
    if not net and not force:
        return {}
    try:
        req = urllib.request.Request(BASE + "/images/models", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read().decode("utf-8"))
        data = data.get("data", data)
        d = {m["id"]: (m.get("supported_parameters") or {}) for m in data if isinstance(m, dict) and m.get("id")}
        if d:
            _IMG["d"], _IMG["t"] = d, time.time()
            if fp:
                json.dump(d, open(fp, "w", encoding="utf-8"))
            return d
    except Exception:
        pass
    try:
        if fp and os.path.isfile(fp):
            _IMG["d"], _IMG["t"] = json.load(open(fp, encoding="utf-8")), time.time()
            return _IMG["d"]
    except Exception:
        pass
    return {}


def or_id_for(comfy_id):
    """The OpenRouter id for one of the program's picture models, or None when OpenRouter does not have it."""
    cid = str(comfy_id or "")
    have = image_models()
    if cid.startswith("openrouter/"):
        return cid[len("openrouter/"):]
    oid = ROUTE.get(cid)
    if not oid:
        m = re.match(r"^vertexai/gemini-nano-banana-(.+)$", cid)
        if m:
            oid = "google/gemini-nano-banana-" + m.group(1)
        else:
            tail = cid.split("/", 1)[-1]
            oid = next((i for i in have if i.split("/", 1)[-1] == tail), None)
    return oid if oid and (not have or oid in have) else None


def pretty(oid):
    n = oid.split("/", 1)[-1].replace("-", " ").replace(".", ".")
    return re.sub(r"\s+", " ", n).strip().title()


def add_models():
    """Adds the OpenRouter picture models that Comfy does not have (Qwen Image, Krea, MAI Image, Riverflow, Hunyuan Image, Meta Muse, newer GPT Image ...) to the lists the cards use, once an OpenRouter key is saved. Uses the saved copy of OpenRouter's list (no waiting for the internet)."""
    import cloud_models as CM
    if not has_key():
        return 0
    have = image_models(net=False)
    if not have:
        try:
            return add_video_models()
        except Exception:
            return 0
    mapped = {ROUTE.get(v[0]) for v in CM.IMAGE_MODELS.values()}          # those already in the list under their Comfy name
    n = 0
    for oid, sp in have.items():
        if ":" in oid or oid in mapped or "remove-background" in oid:
            continue
        if (sp.get("output_format") or {}).get("values") == ["svg"]:
            continue                                         # vector-only models need a different kind of card
        if any(v[0] == "openrouter/" + oid for v in CM.IMAGE_MODELS.values()):
            continue
        name = "%s (OpenRouter)" % pretty(oid)
        if name in CM.IMAGE_MODELS:
            continue
        CM.IMAGE_MODELS[name] = ("openrouter/" + oid, "or")
        n += 1
    CM.MODELS.clear()
    CM.MODELS.update({n_: v[0] for n_, v in CM.IMAGE_MODELS.items()})
    CM.FAMILY.clear()
    CM.FAMILY.update({v[0]: v[1] for v in CM.IMAGE_MODELS.values()})
    try:
        n += add_video_models()
    except Exception:
        pass
    return n


# options that only the Comfy route can do
def comfy_only(opts):
    o = opts or {}
    return bool(o.get("layers") or o.get("search"))


def route(comfy_id, opts=None, comfy_key=""):
    """('or', openrouter id) or ('comfy', None) for one picture run."""
    if not has_key() or not prefer():
        return "comfy", None
    oid = or_id_for(comfy_id)
    if not oid:
        return "comfy", None
    have_comfy = bool(comfy_key) and not is_sentinel(comfy_key)
    if comfy_only(opts):
        return ("comfy", None) if have_comfy else ("none", None)       # layered SVG and search grounding exist only on Comfy
    o = opts or {}
    sp = image_models().get(oid) or {}
    if (o.get("transparent") or o.get("cut")) and "transparent" not in ((sp.get("background") or {}).get("values") or []) and have_comfy:
        return "comfy", None                          # a see-through background that OpenRouter's version of this model does not offer
    return "or", oid


# ---------------------------------------------------------------- errors
def _explain(code, txt):
    detail = ""
    try:
        d = json.loads(txt)
        e = d.get("error", d)
        detail = (e.get("message") if isinstance(e, dict) else str(e)) or ""
        md = e.get("metadata") if isinstance(e, dict) else None
        if isinstance(md, dict) and md.get("limit_source"):
            detail += " (%s)" % md["limit_source"]
    except Exception:
        detail = txt[:200]
    if code == 401:
        return "OpenRouter did not accept the key. Check it under Cloud account."
    if code == 402:
        return "Your OpenRouter account has no credit left (or the key's limit is reached). Add credit at openrouter.ai/credits. %s" % detail
    if code == 403:
        return "OpenRouter refused this request (the model may be blocked for this key or the picture was refused). %s" % detail
    if code == 404:
        return "OpenRouter does not know that picture model. %s" % detail
    if code == 429:
        return "OpenRouter is busy or the rate limit was reached. Wait a minute and try again."
    if code == 502 or code == 503:
        return "The picture model failed on OpenRouter's side (you are not charged for a failed picture). Try again. %s" % detail
    return "OpenRouter refused the request: %s" % (detail or "no details")


def _post(path, body, k, timeout=300):
    req = urllib.request.Request(BASE + path, data=json.dumps(body).encode("utf-8"), method="POST",
                                 headers={"Authorization": "Bearer " + k, "Content-Type": "application/json", "User-Agent": UA, "X-Title": "MOT Studio Render"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as ex:
        err = ORError(_explain(ex.code, ex.read().decode("utf-8", "replace")))
        err.code = ex.code
        raise err
    except Exception as ex:
        raise ORError("Could not reach OpenRouter: %s" % ex)


# ---------------------------------------------------------------- pictures
def _tier_value(tier):
    t = str(tier or "")
    if t.endswith("K"):
        try:
            return float(t[:-1])
        except ValueError:
            return None
    try:
        return float(t) / 1024.0            # "512", "768"
    except ValueError:
        return None


def pick_resolution(values, tier):
    """The model's own resolution setting closest to (and not above) the wanted tier; the highest it has when the wanted one is lower than all of them."""
    want = _tier_value(tier or "2K") or 2.0
    vals = [(v, _tier_value(v)) for v in values if _tier_value(v) is not None]
    if not vals:
        return None
    below = [x for x in vals if x[1] <= want]
    return (max(below, key=lambda x: x[1]) if below else min(vals, key=lambda x: x[1]))[0]


def body_for(or_id, prompt, pngs, seed, size, opts):
    """The /images request for one model, filling only what that model says it takes."""
    import cloud_models as CM
    sp = image_models().get(or_id) or {}
    opts = opts or {}
    prompt = (prompt or "").strip()
    if opts.get("tier") or (opts.get("ratio") and opts.get("ratio") != "Auto"):
        w0, h0 = CM._wh(size)
        size = CM.opts_size(opts, w0, h0, 4.6 if "seedream" in or_id else None)
    w, h = CM._wh(size)
    nb = "banana" in or_id
    if nb and opts.get("style"):
        prompt += "\nStyle: %s" % opts["style"].strip()
    if nb and opts.get("colours"):
        prompt += "\nUse exactly these colours (hex): %s." % opts["colours"].strip()
    if nb and opts.get("font"):
        prompt += "\nSet any text in the font %s." % opts["font"].strip()
    if nb and opts.get("up") and pngs:
        prompt += "\nEnlarge the connected picture to the chosen size. Reproduce it exactly (same composition, objects, colours, materials, light and text), only sharper and cleaner with finer natural detail."
    if nb and opts.get("cut") and pngs:
        prompt += "\nCut out the main subject of the picture (or the part named above) and return only that, with a transparent background."
    body = {"model": or_id, "prompt": prompt, "n": 1, "response_format": "b64_json"}
    ar = sp.get("aspect_ratio") or {}
    if ar.get("values"):
        want = opts.get("ratio") if opts.get("ratio") and opts.get("ratio") != "Auto" else None
        body["aspect_ratio"] = want if want in ar["values"] else CM.nearest(w / float(h), list(ar["values"]))
    rs = sp.get("resolution") or {}
    if rs.get("values"):
        body["resolution"] = pick_resolution(rs["values"], opts.get("tier"))
    if "flux-3-1-image" in or_id and "high" in ((sp.get("quality") or {}).get("values") or []):
        body["quality"] = "high"                              # its Quality mode, as on Comfy
    if "seed" in sp and seed is not None and seed >= 0:
        body["seed"] = int(seed)
    bg = sp.get("background") or {}
    if (opts.get("transparent") or (nb and opts.get("cut") and pngs)) and "transparent" in (bg.get("values") or []):
        body["background"] = "transparent"
        of = sp.get("output_format") or {}
        if "png" in (of.get("values") or ["png"]):
            body["output_format"] = "png"
    ir = sp.get("input_references") or {}
    if pngs and (ir or not sp):
        mx = int(ir.get("max", 8) or 8) if isinstance(ir, dict) else 8
        body["input_references"] = [{"type": "image_url", "image_url": {"url": "data:image/png;base64," + base64.b64encode(p).decode("ascii")}} for p in pngs[:mx]]
    return body


def _download(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


def generate(k, or_id, prompt, pngs, seed, size, progress=None, opts=None):
    """Picture bytes (a list) from one OpenRouter picture model."""
    if progress:
        progress("Sending to OpenRouter (%s)... this takes about a minute." % or_id.split("/", 1)[-1])
    body = body_for(or_id, prompt, pngs, seed, size, opts)
    try:
        d = _post("/images", body, k)
    except ORError as ex:
        low = str(ex).lower()
        if getattr(ex, "code", 0) in (400, 422) and any(w in low for w in ("not support", "unsupported", "unknown", "invalid", "background", "resolution", "output_format", "seed")):
            for f in ("background", "output_format", "resolution", "seed"):          # a setting this model refuses: leave the optional ones out and ask once more
                body.pop(f, None)
            d = _post("/images", body, k)
        else:
            raise
    out = []
    for it in (d.get("data") or []):
        if not isinstance(it, dict):
            continue
        if it.get("b64_json"):
            out.append(base64.b64decode(it["b64_json"]))
        elif it.get("url"):
            out.append(_download(it["url"]))
    if not out:
        raise ORError("OpenRouter finished but sent no picture.")
    note_cost(or_id, (opts or {}).get("tier"), d.get("usage"))
    return out


# ---------------------------------------------------------------- writing assistant models
def text_models():
    """Defaults for the writing assistant (names checked against OpenRouter's public list, which is long: type any other id)."""
    return ("anthropic/claude-sonnet-5.5", "anthropic/claude-sonnet-5.6", "anthropic/claude-opus-5.6", "openai/gpt-6.3-astra", "anthropic/claude-haiku-5.5", "anthropic/claude-opus-5.5", "openai/gpt-6.2-sol", "google/gemini-3.8-flash", "google/gemini-4-neon")


def check_key(k):
    """('ok', text) or raises ORError: asks OpenRouter who this key is."""
    req = urllib.request.Request(BASE + "/key", headers={"Authorization": "Bearer " + k, "User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(r.read().decode("utf-8")).get("data", {})
    except urllib.error.HTTPError as ex:
        raise ORError(_explain(ex.code, ex.read().decode("utf-8", "replace")))
    except Exception as ex:
        raise ORError("Could not reach OpenRouter: %s" % ex)
    left = d.get("limit_remaining")
    return "OpenRouter key works." + (" Credit left on this key: $%.2f." % float(left) if left is not None else "")


def balance(k=None):
    """{'usd': money left, 'known': True} for the header badge; None when OpenRouter cannot say. Account credit (top-ups minus use) when the key may ask for it, else the key's own spending limit."""
    k = k or key()
    if not k:
        return None
    h = {"Authorization": "Bearer " + k, "User-Agent": UA}
    try:
        req = urllib.request.Request(BASE + "/credits", headers=h)
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.loads(r.read().decode("utf-8")).get("data", {})
        left = float(d.get("total_credits", 0)) - float(d.get("total_usage", 0))
        return {"usd": left, "what": "account"}
    except Exception:
        pass
    try:
        req = urllib.request.Request(BASE + "/key", headers=h)
        with urllib.request.urlopen(req, timeout=15) as r:
            d = json.loads(r.read().decode("utf-8")).get("data", {})
        if d.get("limit_remaining") is not None:
            return {"usd": float(d["limit_remaining"]), "what": "key limit"}
        return {"usd": None, "used": float(d.get("usage", 0) or 0), "what": "used"}
    except Exception:
        return None


# ---------------------------------------------------------------- video
# the program's video model names -> OpenRouter ids (what OpenRouter does not have, such as Kling, Wan 2.7, LTX, PixVerse, Pika, Runway Gen-4 Turbo, stays on Comfy)
VROUTE = {
    "Seedance 2.5": "bytedance/seedance-2.5", "Seedance 2.5 Flash": "bytedance/seedance-2.5-flash", "Seedance 2.0": "bytedance/seedance-2.0",
    "Seedance 2.0 Fast": "bytedance/seedance-2.0-fast", "Seedance 2.0 Mini": "bytedance/seedance-2.0-mini",
    "Veo 3.1": "google/veo-3.1", "Veo 3.1 Fast": "google/veo-3.1-fast", "Veo 3.1 Lite": "google/veo-3.1-lite",
    "Seedance 2.6": "bytedance/seedance-2.6", "Seedance 2.6 Flash": "bytedance/seedance-2.6-flash",
    "Grok Imagine Video 1.5 Lite": "x-ai/grok-imagine-video-1.5-lite",
    "Grok Imagine Video": "x-ai/grok-imagine-video", "Grok Imagine Video 1.5": "x-ai/grok-imagine-video-1.5",
}
# the same for models that were found by themselves, by their Comfy id
VROUTE_ID = {
    "wan/happywan": "alibaba/happywan", "wan/happywan-prime": "alibaba/happywan-prime", "wan/wan3.0-video": "alibaba/wan-3.0", "wan/wan3.0-video-prime": "alibaba/wan-3.0-prime",
    "wan/happyhorse-1.1-i2v": "alibaba/happyhorse-1.1", "wan/happyhorse-1.0-i2v": "alibaba/happyhorse-1.0", "bfl/flux-3.1-video": "black-forest-labs/flux-3-1-video",
    "meta/muse-video-2.0": "meta/muse-video-2", "minimax/minimax-h3": "minimax/hailuo-3",
}
_VID = {"t": 0.0, "d": None}


def video_models(force=False, net=True):
    """{openrouter id: its entry} of OpenRouter's video models (public list, kept for a day, also saved on this computer)."""
    if _VID["d"] is not None and not force and (not net or time.time() - _VID["t"] < 6 * 3600):
        return _VID["d"]
    try:
        import mot_studio_render as M
        fp = os.path.join(M.DATA_DIR, "openrouter_video_models.json")
    except Exception:
        fp = ""
    try:
        if fp and os.path.isfile(fp) and not force and (not net or time.time() - os.path.getmtime(fp) < 24 * 3600):
            dd = json.load(open(fp, encoding="utf-8"))
            if dd and "supported_qualities" in next(iter(dd.values())):        # a list saved before prices and qualities were kept is fetched again
                _VID["d"], _VID["t"] = dd, time.time()
                return _VID["d"]
    except Exception:
        pass
    if net or force:
        try:
            req = urllib.request.Request(BASE + "/videos/models", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=20) as r:
                data = json.loads(r.read().decode("utf-8"))
            data = data.get("data", data)
            d = {m["id"]: {k: m.get(k) for k in ("name", "supported_resolutions", "supported_aspect_ratios", "supported_durations", "supported_frame_images", "generate_audio", "seed",
                                                  "required_input_modalities", "input_modalities", "supported_tasks", "supported_qualities", "pricing_skus")} for m in data if isinstance(m, dict) and m.get("id")}
            if d:
                _VID["d"], _VID["t"] = d, time.time()
                if fp:
                    json.dump(d, open(fp, "w", encoding="utf-8"))
                return d
        except Exception:
            pass
    try:
        if fp and os.path.isfile(fp):
            _VID["d"], _VID["t"] = json.load(open(fp, encoding="utf-8")), time.time()
            return _VID["d"]
    except Exception:
        pass
    return {}


def video_route(model_name, spec_id="", res="", refs=0, comfy_key=""):
    """The OpenRouter id for one of the program's video models, or None. With a Comfy key, a size or loose reference pictures that OpenRouter's version does not take go to Comfy."""
    if not has_key() or not prefer():
        return None
    if str(spec_id).startswith("openrouter/"):
        return spec_id[len("openrouter/"):]
    oid = VROUTE.get(model_name) or VROUTE_ID.get(spec_id)
    have = video_models()
    m = have.get(oid) or {}
    if m and comfy_key and not is_sentinel(comfy_key):
        sizes = [str(r).lower() for r in (m.get("supported_resolutions") or [])]
        if res and sizes and str(res).lower() not in sizes:
            return None
        if refs and not any(i.get("type") == "image" and not (i.get("supported_inputs") or {}).get("role") for i in (m.get("input_modalities") or [])):
            return None
    return oid if oid and (not have or oid in have) else None


def add_video_models():
    """Adds the OpenRouter video models the program does not list (HappyWan, HappyHorse, Wan 3.0, Hailuo 3, Gemini Omni, FLUX 3 Video, Runway Gen-4.5, Seedance, Veo ... that are new) to the video model list, marked (OpenRouter)."""
    import cloud_models as CM
    if not has_key():
        return 0
    have = video_models(net=False)
    mapped = {VROUTE.get(n_) or VROUTE_ID.get(v_.get("id")) for n_, v_ in CM.VIDEO_MODELS.items()}       # already in the list under their Comfy name
    n = 0
    for oid, m in have.items():
        if oid in mapped:
            continue
        req = m.get("required_input_modalities") or []
        if "video" in req or "audio" in req:
            continue                                      # edit / upscale / talking-avatar models need other inputs
        name = "%s (OpenRouter)" % (m.get("name") or oid).split(": ", 1)[-1]
        if name in CM.VIDEO_MODELS:
            continue
        durs = tuple(d for d in (m.get("supported_durations") or []) if d and d > 0) or (5,)
        ress = tuple(m.get("supported_resolutions") or ()) or ("720p",)
        ratios = tuple(m.get("supported_aspect_ratios") or ()) or ("16:9",)
        fi = m.get("supported_frame_images") or []
        CM.VIDEO_MODELS[name] = dict(id="openrouter/" + oid, fam="or", durs=durs, ress=ress, ratios=ratios, frames="last_frame" in fi, refs=False,
                                     text_only=False, needs_image=("image" in req), audio=bool(m.get("generate_audio")))
        n += 1
    return n


def _data_url(b, mime="image/png"):
    return "data:%s;base64,%s" % (mime, base64.b64encode(b).decode("ascii"))


def _near(val, options):
    try:
        return min(options, key=lambda o: abs(float(o) - float(val)))
    except Exception:
        return options[0]


def _ratio_num(r):
    try:
        a, b = str(r).split(":")
        return float(a) / float(b)
    except Exception:
        return 1.0


def video(k, or_id, prompt, first=None, last=None, refs=None, duration=5, ratio="16:9", resolution="720p", progress=None, stopped=None, vids=None, auds=None, sound=False, seed=None, timeout=1800):
    """One clip from an OpenRouter video model: submit, poll, download. Returns the mp4 bytes. Only sends what the model says it takes."""
    sp = video_models().get(or_id) or {}
    body = {"model": or_id, "prompt": (prompt or "").strip()}
    ress = [r for r in (sp.get("supported_resolutions") or [])]
    if ress:
        low = {r.lower(): r for r in ress}
        w = str(resolution or "720p").lower()
        if w in low:
            body["resolution"] = low[w]
        else:
            body["resolution"] = min(ress, key=lambda r: abs((_tier_num(r)) - _tier_num(w)))
    ars = sp.get("supported_aspect_ratios") or []
    if ars:
        r = str(ratio or "")
        if r in ars:
            body["aspect_ratio"] = r
        elif ":" in r:
            body["aspect_ratio"] = min(ars, key=lambda a: abs(_ratio_num(a) - _ratio_num(r)))
        elif not first:
            body["aspect_ratio"] = "16:9" if "16:9" in ars else ars[0]
    durs = [d for d in (sp.get("supported_durations") or []) if d and d > 0]
    if durs:
        body["duration"] = int(_near(duration, durs))
    fi = sp.get("supported_frame_images") or ["first_frame"]
    frames = []
    refs = list(refs or [])
    if not first and refs and not (sp.get("input_modalities") and any(m.get("type") == "image" and not (m.get("supported_inputs") or {}).get("role") for m in sp["input_modalities"])):
        first, refs = refs[0], refs[1:]                       # this model takes no loose reference pictures: the first one becomes the start picture
    if first and "first_frame" in fi:
        frames.append({"type": "image_url", "image_url": {"url": _data_url(first)}, "frame_type": "first_frame"})
    if last and "last_frame" in fi:
        frames.append({"type": "image_url", "image_url": {"url": _data_url(last)}, "frame_type": "last_frame"})
    if frames:
        body["frame_images"] = frames
    mods = {m.get("type") for m in (sp.get("input_modalities") or [])}
    ir = []
    if "image" in mods and refs and not frames:
        ir += [{"type": "image_url", "url": _data_url(b)} for b in refs[:4]]
    if "video" in mods:
        ir += [{"type": "video_url", "url": _data_url(b, "video/mp4")} for b in (vids or [])[:2]]
    if "audio" in mods:
        ir += [{"type": "audio_url", "url": _data_url(b, "audio/mpeg")} for b in (auds or [])[:2]]
    if ir:
        body["input_references"] = ir
    if "high" in (sp.get("supported_qualities") or []):
        body["quality"] = "high"
    if sp.get("generate_audio"):
        body["generate_audio"] = bool(sound)
    if sp.get("seed") and seed is not None and seed >= 0:
        body["seed"] = int(seed)
    if progress:
        progress("Sending to OpenRouter (%s)..." % or_id.split("/", 1)[-1])
    try:
        job = _post("/videos", body, k, timeout=120)
    except ORError as ex:
        if getattr(ex, "code", 0) in (400, 422) and "input_references" in body:
            body.pop("input_references")                       # the model refused the reference clips / audio: once more without them
            job = _post("/videos", body, k, timeout=120)
        else:
            raise
    jid = job.get("id")
    if not jid:
        raise ORError("OpenRouter did not start the video.")
    t0 = time.time()
    while time.time() - t0 < timeout:
        if stopped and stopped():
            raise ORError("Stopped.")
        time.sleep(5)
        try:
            req = urllib.request.Request(BASE + "/videos/" + jid, headers={"Authorization": "Bearer " + k, "User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                st = json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as ex:
            if ex.code in (404, 429, 500, 502, 503):
                continue
            raise ORError(_explain(ex.code, ex.read().decode("utf-8", "replace")))
        except Exception:
            continue
        s = st.get("status")
        if progress:
            pr = st.get("progress")
            progress("OpenRouter video: %s%s... %d s" % ((st.get("status_detail") or s or "working").replace("_", " "), (" %d%%" % pr) if isinstance(pr, (int, float)) else "", time.time() - t0))
        if s == "completed":
            break
        if s in ("failed", "cancelled", "expired"):
            raise ORError("OpenRouter's video %s: %s" % (s, st.get("error") or "no details"))
    else:
        raise ORError("OpenRouter took too long to make the video.")
    if progress:
        progress("Downloading the video...")
    last_err = None
    for _i in range(6):
        try:
            req = urllib.request.Request(BASE + "/videos/%s/content?index=0" % jid, headers={"Authorization": "Bearer " + k, "User-Agent": UA})
            with urllib.request.urlopen(req, timeout=300) as r:
                return r.read()
        except urllib.error.HTTPError as ex:
            last_err = ex
            if ex.code in (404, 409, 500, 502, 503):
                time.sleep(4)
                continue
            raise ORError(_explain(ex.code, ex.read().decode("utf-8", "replace")))
        except Exception as ex:
            last_err = ex
            time.sleep(3)
    raise ORError("Could not download the finished video: %s" % last_err)


def _tier_num(r):
    t = str(r).lower().strip()
    try:
        if t.endswith("p"):
            return float(t[:-1])
        if t.endswith("k"):
            return float(t[:-1]) * 1080.0 / 1.0
    except ValueError:
        pass
    return 720.0


# ---------------------------------------------------------------- the rest: upscaling, background removal, the assistant
def can_fall_back(key, ex=None):
    """True when a real Comfy key is saved: whatever OpenRouter cannot do (or refuses, or has no credit for) is then done on Comfy."""
    if not (bool(key) and not is_sentinel(key)):
        return False
    if ex is None:
        return True
    # Only when OpenRouter refused BEFORE making anything (no key, no credit, unknown model, refused, busy): then nothing was charged and Comfy may do it.
    # Never after a timeout, a lost connection, "finished but no picture" or a video that failed part-way: OpenRouter may already have charged, and a second try would pay twice.
    t = str(ex).lower()
    if any(w in t for w in ("could not reach", "took too long", "no picture", "did not start", "stopped", "could not download", "video ")):
        return False
    return any(w in t for w in ("did not accept the key", "no credit", "does not know", "refused", "is busy", "failed on openrouter", "no openrouter key", "no key"))


def _pick(*ids):
    have = image_models()
    return next((i for i in ids if not have or i in have), ids[0])


def _png_out(b):
    from PIL import Image
    import io
    im = Image.open(io.BytesIO(b))
    out = io.BytesIO()
    im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB").save(out, "PNG")
    return out.getvalue()


def upscale(k, png, scale=2, flavor="photo", progress=None):
    """Enlarges a picture with an OpenRouter picture model (Nano Banana Pro at 2K / 4K, told to change nothing). Returns PNG bytes of exactly scale times the size."""
    from PIL import Image
    import io
    im = Image.open(io.BytesIO(png))
    w, h = im.size
    tw, th = int(w * scale), int(h * scale)
    long_side = max(tw, th)
    tier = "4K" if long_side > 2600 else ("2K" if long_side > 1400 else "1K")
    prompt = ("Enlarge this picture. Reproduce it exactly as it is: the same composition, objects, positions, colours, materials, lighting and text, with nothing added, removed or restyled. "
              "Only make it sharper and cleaner with finer natural detail at the higher resolution (%s)." % ("a photograph" if flavor == "photo" else "an illustration"))
    out = generate(k, _pick("google/gemini-3-pro-image", "google/gemini-3.1-flash-image"), prompt, [png], -1, "%dx%d" % (tw, th), progress, {"tier": tier})[0]
    r = Image.open(io.BytesIO(out)).convert("RGB")
    if r.size != (tw, th):
        r = r.resize((tw, th), Image.LANCZOS)
    b = io.BytesIO()
    r.save(b, "PNG")
    return b.getvalue()


def remove_background(k, png, progress=None):
    """A cut-out with a see-through background from an OpenRouter picture model that can make transparent pictures."""
    from PIL import Image
    import io
    w, h = Image.open(io.BytesIO(png)).size
    prompt = ("Remove the background completely and return only the main subject on a fully transparent background. Keep the subject itself pixel-exact: do not redraw, recolour, resize, move or crop it, and keep clean edges.")
    mid = _pick("openai/gpt-image-2.5-flare", "sourceful/riverflow-v2.5-pro", "bytedance-seed/seedream-5-5", "microsoft/mai-image-2.7")
    out = generate(k, mid, prompt, [png], -1, "%dx%d" % (w, h), progress, {"transparent": True})[0]
    return _png_out(out)


def assistant(instruction, text, images_png, progress=None):
    """Text out through OpenRouter's Gemini (the same job the Comfy assistant does)."""
    import cloud_llm
    return cloud_llm.chat(cloud_llm.PREFIX + "comfy", instruction or "You are a helpful assistant for an architect.", text or "Describe the picture.", 1500, 0.7, progress, list(images_png or []))


# ---------- what a run costs on OpenRouter (their own price lists, so the figure follows their latest prices)
_PRICE = {}


def _img_rows(or_id):
    """The price rows of every provider of a picture model, read from OpenRouter's endpoint list; kept for a day."""
    now = time.time()
    c = _PRICE.get(or_id)
    if c and now - c[0] < 24 * 3600:
        return c[1]
    try:
        req = urllib.request.Request(BASE + "/images/models/" + or_id + "/endpoints", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=12) as r:
            eps = json.loads(r.read().decode("utf-8")).get("endpoints") or []
        rows = [e["pricing"] for e in eps if e.get("pricing")]
    except Exception:
        rows = []
    if rows:
        _PRICE[or_id] = (now, rows)
    return rows


def token_price(or_id):
    """USD per output token of a picture model that charges per token, or None."""
    v = [float(p["cost_usd"]) for row in _img_rows(or_id) for p in row if p.get("billable") == "output_image" and p.get("unit") == "token" and p.get("cost_usd") is not None]
    return min(v) if v else None


def quality_for(or_id, sp, refs=0):
    """The quality a request goes out with, or what the model takes by itself when we send none. '' when it has no such setting."""
    if "flux-3-1-image" in or_id:
        return "high"                                         # sent: the same Quality mode as on Comfy
    if "grok-imagine-image-2.0" in or_id:
        return "medium" if refs else "low"                    # not sent: what xAI takes by itself
    return ""


def _cost_file():
    try:
        import mot_studio_render as M
        return os.path.join(M.DATA_DIR, "openrouter_costs.json")
    except Exception:
        return ""


def _costs():
    try:
        with open(_cost_file(), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def note_cost(or_id, tier, usage):
    """Remembers what OpenRouter says a picture really cost, for the models whose price cannot be known before."""
    try:
        v = float((usage or {}).get("cost") or 0)
        if v > 0 and _cost_file():
            d = _costs()
            d["%s|%s" % (or_id, tier or "")] = v
            with open(_cost_file(), "w", encoding="utf-8") as f:
                json.dump(d, f)
    except Exception:
        pass


def quote_image(or_id, tier=None, refs=0):
    """{'usd', 'lo', 'hi'} for one picture at this size with this many pictures sent along ('last' is set when it is what the previous run cost), or None."""
    from render_pricing import image_rate
    sp = image_models().get(or_id) or {}
    vals = (sp.get("resolution") or {}).get("values")
    res = pick_resolution(vals, tier) if vals else ""
    ir = sp.get("input_references") or {}
    refs = min(int(refs or 0), int(ir.get("max") or 8)) if isinstance(ir, dict) and ir else 0
    got = [x for x in (image_rate(or_id, row, res, refs, quality_for(or_id, sp, refs)) for row in _img_rows(or_id)) if x]
    if got:
        usd, lo, hi = min(got)
        return dict(usd=usd, lo=lo, hi=hi)
    last = _costs().get("%s|%s" % (or_id, tier or ""))
    return dict(usd=float(last), lo=float(last), hi=float(last), last=True) if last else None


def quote_video(or_id, res, seconds, sound=False, images=0, video=False, ratio="16:9", refs=0):
    from render_pricing import video_rate
    spec = video_models().get(or_id) or {}
    choices = spec.get("supported_resolutions") or []
    if choices and str(res).lower() not in [x.lower() for x in choices]:
        res = min(choices, key=lambda x: abs(_tier_num(x)-_tier_num(res or "720p")))
    ratios = spec.get("supported_aspect_ratios") or []
    if ratios and ratio not in ratios:
        ratio = min(ratios,key=lambda x: abs(_ratio_num(x)-_ratio_num(ratio))) if ":" in ratio else ("16:9" if "16:9" in ratios else ratios[0])
    return video_rate(spec, res, seconds, sound, images, video, ratio, refs)
