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
    "vertexai/gemini-3-pro-image": "google/gemini-3-pro-image",
    "vertexai/gemini-3.1-flash-image": "google/gemini-3.1-flash-image",
    "xai/grok-imagine-image": "x-ai/grok-imagine-image-2.0",
    "recraft/recraftv3": "recraft/recraft-v3",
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
        return 0
    mapped = set(ROUTE.values())
    n = 0
    for oid, sp in have.items():
        if ":" in oid or oid in mapped or "banana" in oid:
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
    return n


# options that only the Comfy route can do
def comfy_only(opts):
    o = opts or {}
    return bool(o.get("layers") or o.get("up") or o.get("search"))


def route(comfy_id, opts=None, comfy_key=""):
    """('or', openrouter id) or ('comfy', None) for one picture run."""
    if not has_key() or not prefer():
        return "comfy", None
    oid = or_id_for(comfy_id)
    if not oid:
        return "comfy", None
    have_comfy = bool(comfy_key) and not is_sentinel(comfy_key)
    if comfy_only(opts) and have_comfy:
        return "comfy", None                          # layered SVG, the upscale task and search grounding exist only on Comfy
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
    return out


# ---------------------------------------------------------------- writing assistant models
def text_models():
    """Defaults for the writing assistant (names checked against OpenRouter's public list, which is long: type any other id)."""
    return ("anthropic/claude-sonnet-5.5", "anthropic/claude-haiku-5.5", "anthropic/claude-opus-5.5", "openai/gpt-6.2-sol", "google/gemini-3.8-flash", "google/gemini-4-neon")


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
