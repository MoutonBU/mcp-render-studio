"""The cloud models of the Comfy Router and how to ask each one. No network here: only the model lists and the request bodies, so the price
quote (/estimate) and the real run send exactly the same thing. Every field name below comes from the Router's published schema of that model
(https://docs.comfy.org/router-schemas/<provider>/<model>.json)."""
import base64
import math
import random
import re


class CloudError(Exception):
    pass


def b64(b):
    return base64.b64encode(b).decode()


def uri(b):
    return "data:image/png;base64," + b64(b)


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


def _wh(size):
    try:
        a, b = str(size).lower().split("x")
        return int(a), int(b)
    except Exception:
        return 1024, 1024


def wh_for(size, mp, mult=16):
    """Same shape as `size`, but about `mp` million pixels, sides a multiple of `mult`."""
    w, h = _wh(size)
    ar = w / float(h)
    ww = int(round(math.sqrt(mp * 1e6 * ar) / mult)) * mult
    hh = int(round(math.sqrt(mp * 1e6 / ar) / mult)) * mult
    return max(ww, mult), max(hh, mult)


def nearest(ratio, options, sep=":"):
    """The option ('16:9') closest to the wanted w/h ratio."""
    def val(o):
        a, b = o.split(sep)
        return float(a) / float(b)
    ok = [o for o in options if o.count(sep) == 1 and all(x.replace(".", "", 1).isdigit() for x in o.split(sep))]
    if not ok:
        return options[0]                                     # only words such as "auto"
    return min(ok, key=lambda o: abs(math.log(val(o) / ratio)))


# ------------------------------------------------------------------ pictures
IMAGE_MODELS = {                                    # name shown -> (Router model id, family)
    "Seedream 5.5 (cloud)": ("byteplus/seedream-5-5-261028", "seedream"),
    "Seedream 5.0 Pro (cloud)": ("byteplus/seedream-5-0-pro-260628", "seedream"),
    "Seedream 5.0 Flash (cloud)": ("byteplus/seedream-5-0-flash-260915", "seedream"),
    "Seedream 4.5 (cloud)": ("byteplus/seedream-4-5-251128", "seedream"),
    "FLUX 3.1 Image (cloud)": ("bfl/flux-3.1-image", "bfl31"),
    "FLUX.2 Pro (cloud)": ("bfl/flux-2-pro", "bfl"),
    "FLUX.2 Max (cloud)": ("bfl/flux-2-max", "bfl"),
    "GPT Image 2 (cloud)": ("openai/gpt-image-2", "openai"),
    "Nano Banana 3 (cloud)": ("vertexai/gemini-nano-banana-pro-3", "gemini"),
    "Nano Banana 2.1 (cloud)": ("vertexai/gemini-nano-banana-2.1", "gemini"),
    "Nano Banana 2 Lite (cloud)": ("vertexai/gemini-3.1-flash-lite-image", "gemini"),
    "Nano Banana Pro, Gemini 3 Pro Image (cloud)": ("vertexai/gemini-3-pro-image", "gemini"),
    "Gemini 3.1 Flash Image (cloud)": ("vertexai/gemini-3.1-flash-image", "gemini"),
    "Grok Imagine Image 2.0 (cloud)": ("xai/grok-imagine-image-2.0", "grok"),
    "Grok Imagine Image (cloud)": ("xai/grok-imagine-image", "grok"),
    "Qwen Image 3.5 (cloud)": ("qwen/qwen-image-3.5", "qwen"),
    "Qwen Image 3.0 Pro (cloud)": ("qwen/qwen-image-3.0-pro", "qwen"),
    "Qwen Image 3.0 (cloud)": ("qwen/qwen-image-3.0", "qwen"),
    "Kling Image 4.0 (cloud)": ("kling/kling-image-4.0", "klingimg"),
    "Ideogram v3, text only (cloud)": ("ideogram/ideogram-v3", "ideogram"),
    "Recraft v3, text only (cloud)": ("recraft/recraftv3", "recraft"),
}
_STATIC_IMAGE = dict(IMAGE_MODELS)
RENAMED = {                                         # names in saved cards -> what the same model is called now
    "Nano Banana Pro 3 (cloud)": "Nano Banana 3 (cloud)",
    "Grok imagine image 2.0 (xai, cloud)": "Grok Imagine Image 2.0 (cloud)",
    "Gemini 3.1 Flash Lite Image (OpenRouter)": "Nano Banana 2 Lite (cloud)",
    "Seedance 2.6 (OpenRouter)": "Seedance 2.6", "Seedance 2.6 Flash (OpenRouter)": "Seedance 2.6 Flash",
    "Grok Imagine Video 1.5 Lite (OpenRouter)": "Grok Imagine Video 1.5 Lite",
    "Wan2.7 r2v (wan)": "Wan 2.7", "Kling 4.5 Preview": "Kling 4.5 preview (kling)",
    **{"Happyhorse %s %s (wan)" % (v, k): "HappyHorse " + v for v in ("1.0", "1.1") for k in ("i2v", "t2v", "r2v")},
    **{"HappyHorse %s (OpenRouter)" % v: "HappyHorse " + v for v in ("1.0", "1.1")},
    "HappyWan (OpenRouter)": "Happywan (wan)", "HappyWan Prime (OpenRouter)": "Happywan prime (wan)",
    "Wan 3.0 (OpenRouter)": "Wan3.0 video (wan)", "Wan 3.0 Prime (OpenRouter)": "Wan3.0 video prime (wan)",
    "FLUX 3.1 Video (OpenRouter)": "Flux 3.1 video (bfl)", "Muse Video 2 (OpenRouter)": "Muse video 2.0 (meta)", "H3 (OpenRouter)": "MiniMax H3 (cloud)",
    "V7 (pixverse)": "PixVerse V7, text only", "V6 max (pixverse)": "PixVerse V6 Max, text only",
}


def is_nb3(model_id):
    """Nano Banana 3. Comfy calls it gemini-nano-banana-pro-3, OpenRouter gemini-nano-banana-3."""
    return "banana-3" in (model_id or "") or "banana-pro-3" in (model_id or "")


IMAGE_STATIC_IDS = {v[0] for v in IMAGE_MODELS.values()}
IMAGE_AUTO = {}                                     # Router model id -> profile of a model found in the catalog (see cloud_catalog)
MODELS = {n: v[0] for n, v in IMAGE_MODELS.items()}
FAMILY = {v[0]: v[1] for v in IMAGE_MODELS.values()}
MAX_IMAGES = 10
GEMINI_RATIOS = ("1:1", "2:3", "3:2", "3:4", "4:3", "4:5", "5:4", "9:16", "16:9", "21:9")
NB3_RATIOS = GEMINI_RATIOS + ("1:4", "4:1", "1:8", "8:1")                    # Nano Banana 3 takes any shape from 1:8 to 8:1
GROK_RATIOS = ("1:1", "3:4", "4:3", "9:16", "16:9", "2:3", "3:2")
IDEOGRAM_RATIOS = ("1x1", "4x3", "3x4", "16x9", "9x16", "3x2", "2x3")
RECRAFT_SIZES = ("1024x1024", "1365x1024", "1024x1365", "1536x1024", "1024x1536", "1820x1024", "1024x1820")


TIER_MP = {"0.5K": 0.25, "1K": 1.0, "1.5K": 2.25, "2K": 4.0, "3K": 9.0, "4K": 16.0, "8K": 64.0}
FAM_MAX_TIER = {"seedream": "2K", "bfl": "2K", "bfl31": "4K", "openai": "1K", "gemini": "4K", "grok": "2K", "ideogram": "1K", "recraft": "1K", "auto": "2K", "qwen": "2K"}
MODEL_TIERS = {"gemini-3.1-flash-lite-image": ("0.5K", "1K"), "kling-image-4.0": ("2K", "4K", "8K")}        # models with their own short list of sizes
SEEDREAM_TRANSPARENT = ("seedream-5-5", "seedream-5-0-pro", "seedream-5-0-flash")        # their schema documents background: transparent
IMAGE_RATIOS = ("Auto", "1:1", "4:3", "3:2", "16:9", "21:9", "3:4", "2:3", "9:16")


def image_caps(model_id):
    """What the picture settings of a model offer: sizes (1K..4K), shapes, and whether it can make a see-through (transparent) picture."""
    fam = FAMILY.get(model_id, "auto")
    order = ["0.5K", "1K", "1.5K", "2K", "3K", "4K", "8K"]
    top = "8K" if is_nb3(model_id) else FAM_MAX_TIER.get(fam, "2K")
    orp = {}
    if str(model_id or "").startswith("openrouter/"):       # a model only OpenRouter has: its own list says how large it goes
        try:
            import openrouter
            orp = openrouter.image_models(net=False).get(model_id[len("openrouter/"):]) or {}
            vals = [v.upper() for v in ((orp.get("resolution") or {}).get("values") or [])]
            top = next((t for t in reversed(order) if t in vals), top)
        except Exception:
            orp = {}
    tiers = [t for t in order if order.index(t) <= order.index(top)]          # sizes the model has no exact setting for are made at the next size up and brought down (see fit_tier)
    ratios = list(IMAGE_RATIOS)
    tiers = next((list(v) for k, v in MODEL_TIERS.items() if (model_id or "").endswith(k)), tiers)
    pf = IMAGE_AUTO.get(model_id)
    if pf:                                                  # a model found through the API key: offer what its own schema lists
        rs = [r_ for r_ in (pf.get("ratios") or []) if r_.count(":") == 1 and all(x.replace(".", "", 1).isdigit() for x in r_.split(":"))]
        if rs:
            ratios = ["Auto"] + rs
        ts = [t for t in order if t.lower() in [x.lower() for x in (pf.get("ress") or [])]]
        if ts:
            tiers = ts
    if "seedream" in (model_id or ""):                      # one shared schema lists it for all Seedream models, only some really do it
        tr = any(k in model_id for k in SEEDREAM_TRANSPARENT)
    else:
        tr = fam == "openai" or "gpt-image" in (model_id or "") or bool(pf and pf.get("transp")) or "qwen-image-3.5" in (model_id or "") or "transparent" in ((orp.get("background") or {}).get("values") or [])
    nb = "banana" in (model_id or "")                       # Nano Banana models (Vertex-style): transparent background and editable layers are documented in their schema
    if nb:
        tr = True
    if is_nb3(model_id):
        ratios = ["Auto"] + [r_ for r_ in ("1:1", "4:3", "3:2", "16:9", "21:9", "3:4", "2:3", "9:16", "4:1", "1:4", "8:1", "1:8")]
    return {"tiers": tiers, "ratios": ratios, "transparent": tr, "layers": nb}


def opts_size(opts, w, h, cap_mp=None):
    """'WxH' for the chosen shape and size (1K = about 1 megapixel, 2K = 4, 4K = 16), sides in steps of 16."""
    ratio = (opts or {}).get("ratio") or "Auto"
    if ratio != "Auto":
        a, b = ratio.split(":")
        ar = float(a) / float(b)
    else:
        ar = (w / float(h)) if w and h else 1.0
    mp = max(1.0, TIER_MP.get((opts or {}).get("tier") or "2K", 4.0))         # a model is never asked for less than 1K; 0.5K is brought down afterwards
    if cap_mp:
        mp = min(mp, cap_mp)
    ww = int(round(math.sqrt(mp * 1e6 * ar) / 16.0)) * 16
    hh = int(round(math.sqrt(mp * 1e6 / ar) / 16.0)) * 16
    return "%dx%d" % (max(ww, 16), max(hh, 16))


def image_body(model_id, prompt, pngs, seed, size, opts=None):
    """The request body for a picture model. pngs: reference pictures (bytes). size: 'WxH' of the wanted shape (or '2K')."""
    fam = FAMILY.get(model_id, "seedream")
    prompt = (prompt or "").strip()
    opts = opts or {}
    if opts.get("tier") or (opts.get("ratio") and opts.get("ratio") != "Auto"):
        w0, h0 = _wh(size)
        size = opts_size(opts, w0, h0, 4.6 if fam == "seedream" else None)
    w, h = _wh(size)
    ratio = w / float(h)
    pngs = list(pngs or [])[:MAX_IMAGES]
    if fam == "or":
        return {"prompt": prompt, "n_refs": len(pngs)}        # an OpenRouter-only model: its real request is made by openrouter.py
    if fam == "auto":
        return auto_image_body(IMAGE_AUTO[model_id], prompt, pngs, seed, w, h, opts)
    if fam == "seedream":
        body = {"prompt": prompt, "response_format": "b64_json", "watermark": False, "size": size}
        if opts.get("transparent") and any(k in model_id for k in SEEDREAM_TRANSPARENT):
            body["background"] = "transparent"
            body["output_format"] = "png"
        if seed is not None and seed >= 0:
            body["seed"] = int(seed)
        if pngs:
            body["image"] = [uri(p) for p in pngs]
        return body
    if fam == "bfl":
        ww, hh = wh_for(size, 2.0 if not opts.get("tier") else max(1.0, min(4.0, TIER_MP.get(opts["tier"], 2.0))))
        k = min(1.0, 2048.0 / max(ww, hh))                  # no side over 2048
        ww, hh = int(ww * k) // 16 * 16, int(hh * k) // 16 * 16
        body = {"prompt": prompt, "width": ww, "height": hh, "output_format": "png"}
        if seed is not None and seed >= 0:
            body["seed"] = int(seed)
        for i, p in enumerate(pngs[:9]):
            body["input_image" if i == 0 else "input_image_%d" % (i + 1)] = b64(p)
        return body
    if fam == "bfl31":                                      # FLUX 3.1 Image: exact size up to 16 MP (4K), up to 10 reference pictures (field "images"), Quality mode (text, fine detail, 4K)
        ww, hh = wh_for(size, max(1.0, min(16.0, TIER_MP.get(opts.get("tier") or "2K", 4.0))))
        body = {"prompt": prompt, "width": ww, "height": hh, "mode": "quality", "output_format": "png"}
        if pngs:
            body["images"] = [b64(p) for p in pngs[:10]]
        return body
    if fam == "openai":
        osz = "auto" if (opts.get("ratio") in (None, "Auto") and not opts.get("tier")) else min(("1024x1024", "1536x1024", "1024x1536"), key=lambda s_: abs(math.log((_wh(s_)[0] / float(_wh(s_)[1])) / ratio)))
        body = {"prompt": prompt, "n": 1, "output_format": "png", "quality": "auto", "size": osz}
        if opts.get("transparent"):
            body["background"] = "transparent"
        if pngs:
            body["image"] = [uri(p) for p in pngs]
        return body
    if fam == "gemini":
        nb3 = is_nb3(model_id)
        nb = "banana" in model_id
        if nb and opts.get("style"):
            prompt += "\nStyle: %s" % opts["style"].strip()
        if nb and opts.get("colours"):
            prompt += "\nUse exactly these colours (hex): %s." % opts["colours"].strip()
        if nb and opts.get("font"):
            prompt += "\nSet any text in the font %s." % opts["font"].strip()
        if nb and opts.get("cut") and pngs:
            prompt += "\nCut out the main subject of the picture (or the part named above) and return only that, with a transparent background."
        parts = [{"text": prompt}] + [{"inlineData": {"mimeType": "image/png", "data": b64(p)}} for p in pngs[:(14 if nb else 10)]]
        ic = dict({"aspectRatio": nearest(ratio, NB3_RATIOS if nb3 else GEMINI_RATIOS)},
                  **({"imageSize": {"1.5K": "2K", "2K": "2K", "3K": "4K", "4K": "4K", "8K": "8K" if nb3 else "4K"}[opts["tier"]]} if opts.get("tier") in ("1.5K", "2K", "3K", "4K", "8K") and ("gemini-3" in model_id or nb) and "lite" not in model_id else {}))
        if nb and opts.get("transparent") or (nb and opts.get("cut") and pngs):
            ic["background"] = "TRANSPARENT"                          # a PNG with a see-through background
        if nb and opts.get("layers") and pngs:
            ic["task"] = "SVG_LAYERING"                               # an editable layered SVG of the connected picture
        elif nb and opts.get("up") and pngs:
            ic["task"] = "UPSCALE"                                    # enlarge the connected picture to the chosen size
        body = {"contents": [{"role": "user", "parts": parts}], "generationConfig": {"responseModalities": ["IMAGE"], "imageConfig": ic}}
        if nb and opts.get("search"):
            body["tools"] = [{"googleSearch": {}}]                   # search grounding: real places, products, facts
        return body
    if fam == "grok":
        body = {"prompt": prompt, "n": 1, "aspect_ratio": nearest(ratio, GROK_RATIOS), "resolution": "1k" if opts.get("tier") in ("0.5K", "1K") else "2k", "response_format": "b64_json"}
        if pngs:
            body["images"] = [{"type": "image_url", "url": uri(p)} for p in pngs[:5]]
        return body
    if fam == "qwen":                                       # Qwen Image 3.x: one message with the pictures first and then the text
        mp = TIER_MP.get(opts.get("tier") or "2K", 4.0)
        par = {"size": "%d*%d" % wh_for(size, max(1.0, min(4.0, mp))), "n": 1, "watermark": False, "prompt_extend": False}      # the prompt goes in as written, not rewritten
        if seed is not None and seed >= 0:
            par["seed"] = int(seed) % 2147483647
        if opts.get("transparent") and "3.5" in model_id:
            par["force_rgba"] = True
        return {"input": {"messages": [{"role": "user", "content": [{"image": uri(p)} for p in pngs[:(10 if "3.5" in model_id else 3)]] + [{"text": prompt}]}]}, "parameters": par}
    if fam == "klingimg":                                   # Kling Image 4.0: typed contents, like Kling 4.0 video
        res = {"4K": "4k", "3K": "4k", "8K": "8k"}.get(opts.get("tier"), "2k")
        return {"contents": [{"type": "prompt", "text": prompt}] + [{"type": "refer_image", "url": uri(p)} for p in pngs[:10]],
                "settings": {"result_type": "single", "n": 1, "resolution": res, "aspect_ratio": nearest(ratio, ("16:9", "9:16", "1:1", "4:3", "3:4", "3:2", "2:3", "21:9"))}}
    if fam == "ideogram":
        return {"prompt": prompt, "rendering_speed": "DEFAULT", "aspect_ratio": nearest(ratio, IDEOGRAM_RATIOS, "x"), "num_images": 1,
                **({"seed": int(seed)} if seed is not None and seed >= 0 else {})}
    if fam == "recraft":
        best = min(RECRAFT_SIZES, key=lambda s: abs(math.log((_wh(s)[0] / float(_wh(s)[1])) / ratio)))
        return {"prompt": prompt, "size": best, "n": 1, "response_format": "b64_json"}
    raise CloudError("Unknown model family %s" % fam)


def url_keys_skip(k):
    k = k.lower()
    return any(w in k for w in ("last_frame", "watermark", "thumbnail", "cover", "status", "response_url", "cancel", "callback", "first_frame"))


def all_urls(d, key="", out=None):
    """Every http address in a JSON answer, in order, as (key, url)."""
    out = [] if out is None else out
    if isinstance(d, dict):
        for k, v in d.items():
            all_urls(v, k, out)
    elif isinstance(d, list):
        for v in d:
            all_urls(v, key, out)
    elif isinstance(d, str) and d.startswith("http"):
        out.append((key, d))
    return out


def first_url(d, exts=()):
    cands = [(k, u) for k, u in all_urls(d) if not url_keys_skip(k)]
    if exts:
        for k, u in cands:
            if u.split("?")[0].lower().endswith(exts):
                return u
    return cands[0][1] if cands else None


def find_b64(d, keys=("b64_json", "bytesBase64Encoded", "data")):
    """A base64 picture or video hiding in an answer: (bytes or None)."""
    if isinstance(d, dict):
        for k in ("b64_json", "bytesBase64Encoded"):
            if isinstance(d.get(k), str) and len(d[k]) > 200:
                return base64.b64decode(d[k])
        im = d.get("inlineData")
        if isinstance(im, dict) and isinstance(im.get("data"), str):
            return base64.b64decode(im["data"])
        for v in d.values():
            r = find_b64(v)
            if r:
                return r
    elif isinstance(d, list):
        for v in d:
            r = find_b64(v)
            if r:
                return r
    return None


# ------------------------------------------------------------------ video
RATIOS_ALL = ("16:9", "9:16", "1:1", "4:3", "3:4", "21:9")


def rng(a, b):
    return tuple(range(a, b + 1))

VIDEO_MODELS = {                                    # name shown -> spec (id / id_t2v: the Router model; fam: which request shape)
    "Seedance 2.5": dict(id="byteplus/dreamina-seedance-2-5-260628", fam="seedance", durs=rng(4, 30), ress=("720p", "1080p", "480p", "4k"), ratios=RATIOS_ALL + ("adaptive",), frames=True, refs=True, mi=9, mv=3, ma=3, audio=True),
    "Seedance 2.5 Flash": dict(id="byteplus/dreamina-seedance-2-5-flash-261115", fam="seedance", durs=rng(4, 30), ress=("720p", "480p"), ratios=RATIOS_ALL + ("adaptive",), frames=True, refs=True, mi=9, mv=3, ma=3, audio=True),
    "Seedance 2.6": dict(id="byteplus/dreamina-seedance-2-6-261215", fam="seedance", durs=rng(4, 30), ress=("720p", "1080p", "4k"), ratios=RATIOS_ALL + ("adaptive",), frames=True, refs=True, mi=9, mv=3, ma=3, audio=True),
    "Seedance 2.6 Flash": dict(id="byteplus/dreamina-seedance-2-6-flash-261215", fam="seedance", durs=rng(4, 30), ress=("720p", "1080p", "480p"), ratios=RATIOS_ALL + ("adaptive",), frames=True, refs=True, mi=9, mv=3, ma=3, audio=True),
    "MiniMax H3 (cloud)": dict(id="minimax/minimax-h3", fam="h3", durs=rng(4, 15), ress=("768P", "2K"), ratios=RATIOS_ALL + ("adaptive",), frames=True, refs=True, mi=9, mv=3, ma=3),
    "Seedance 2.0": dict(id="byteplus/dreamina-seedance-2-0-260128", fam="seedance", durs=rng(4, 15), ress=("720p", "1080p", "480p", "4k"), ratios=RATIOS_ALL + ("adaptive",), frames=True, refs=True, mi=9, mv=3, ma=3, audio=True),
    "Seedance 2.0 Fast": dict(id="byteplus/dreamina-seedance-2-0-fast-260128", fam="seedance", durs=rng(4, 15), ress=("720p", "480p"), ratios=RATIOS_ALL + ("adaptive",), frames=True, refs=True, mi=9, mv=3, ma=3, audio=True),
    "Seedance 2.0 Mini": dict(id="byteplus/dreamina-seedance-2-0-mini", fam="seedance", durs=rng(4, 15), ress=("720p", "480p"), ratios=RATIOS_ALL + ("adaptive",), frames=True, refs=True, mi=9, mv=3, ma=3, audio=True),
    "Seedance 1.0 Pro": dict(id="byteplus/seedance-1-0-pro-250528", fam="seedance", durs=(5, 8, 10), ress=("720p", "1080p", "480p"), ratios=RATIOS_ALL + ("adaptive",), frames=True, refs=False),
    "Seedance 1.0 Pro Fast": dict(id="byteplus/seedance-1-0-pro-fast-251015", fam="seedance", durs=(5, 8, 10), ress=("720p", "1080p", "480p"), ratios=RATIOS_ALL + ("adaptive",), frames=False, refs=False),
    "Seedance 1.0 Lite": dict(id="byteplus/seedance-1-0-lite-i2v-250428", id_t2v="byteplus/seedance-1-0-lite-t2v-250428", fam="seedance", durs=(5, 8, 10), ress=("720p", "480p", "1080p"), ratios=RATIOS_ALL + ("adaptive",), frames=True, refs=False),
    "Kling 3.0": dict(id="kling/kling-v3", fam="kling", durs=(5, 10), ress=("std", "pro", "4k"), ratios=("16:9", "9:16", "1:1"), frames=True, refs=False),
    "Kling 2.6": dict(id="kling/kling-v2-6", fam="kling", durs=(5, 10), ress=("std", "pro"), ratios=("16:9", "9:16", "1:1"), frames=True, refs=False),
    "Veo 3.1 Fast": dict(id="veo/veo-3.1-fast-generate-001", fam="veo", durs=(4, 6, 8), ress=("720p", "1080p", "4k"), ratios=("16:9", "9:16"), frames=True, refs=True),
    "Veo 3.1": dict(id="veo/veo-3.1-generate-001", fam="veo", durs=(4, 6, 8), ress=("720p", "1080p", "4k"), ratios=("16:9", "9:16"), frames=True, refs=True),
    "Veo 3.1 Lite": dict(id="veo/veo-3.1-lite-generate-001", fam="veo", durs=(4, 6, 8), ress=("720p", "1080p"), ratios=("16:9", "9:16"), frames=True, refs=True),
    "Wan 2.7": dict(id="wan/wan2.7-i2v", id_t2v="wan/wan2.7-t2v", id_r2v="wan/wan2.7-r2v", fam="wanmedia", durs=rng(2, 15), ress=("720P", "1080P"), ratios=("16:9", "9:16", "1:1", "4:3", "3:4"), frames=True, refs=True, mi=5, mv=3, ma=0),
    "HappyHorse 1.1": dict(id="wan/happyhorse-1.1-i2v", id_t2v="wan/happyhorse-1.1-t2v", id_r2v="wan/happyhorse-1.1-r2v", fam="wanmedia", durs=rng(3, 15), ress=("720P", "1080P", "480P"), ratios=("16:9", "9:16", "1:1", "4:3", "3:4"), frames=False, refs=True, mi=9, mv=0, ma=0),
    "HappyHorse 1.0": dict(id="wan/happyhorse-1.0-i2v", id_t2v="wan/happyhorse-1.0-t2v", id_r2v="wan/happyhorse-1.0-r2v", fam="wanmedia", durs=rng(3, 15), ress=("720P", "1080P"), ratios=("16:9", "9:16", "1:1", "4:3", "3:4"), frames=False, refs=True, mi=9, mv=0, ma=0),
    "Wan 2.6": dict(id="wan/wan2.6-i2v", id_t2v="wan/wan2.6-t2v", fam="wan", durs=(5, 10), ress=("720P", "1080P"), ratios=("16:9", "9:16", "1:1", "4:3", "3:4"), frames=False, refs=False),
    "Grok Imagine Video": dict(id="xai/grok-imagine-video", fam="grok", durs=(5, 8, 10), ress=("720p", "480p"), ratios=("16:9", "9:16", "1:1", "4:3", "3:4", "3:2", "2:3"), frames=False, refs=True),
    "Grok Imagine Video 1.5": dict(id="xai/grok-imagine-video-1.5", fam="grok", durs=(5, 8, 10), ress=("720p", "1080p", "480p"), ratios=("16:9", "9:16", "1:1", "4:3", "3:4", "3:2", "2:3"), frames=False, refs=True),
    "Grok Imagine Video 1.5 Lite": dict(id="xai/grok-imagine-video-1.5-lite", fam="grok", durs=(5, 8, 10), ress=("720p", "1080p", "480p"), ratios=("16:9", "9:16", "1:1", "4:3", "3:4", "3:2", "2:3"), frames=False, refs=False),
    "LTX 2.5 Fast, text only": dict(id="ltx/ltx-2-5-fast", fam="ltx", durs=(4, 6, 8, 10), ress=("720p", "1080p", "1440p", "4k"), ratios=("16:9", "9:16"), frames=False, refs=False, text_only=True),
    "LTX 2.5 Pro, text only": dict(id="ltx/ltx-2-5-pro", fam="ltx", durs=(4, 6, 8, 10), ress=("720p", "1080p"), ratios=("16:9", "9:16"), frames=False, refs=False, text_only=True),
    "PixVerse V7, text only": dict(id="pixverse/v7", fam="pixverse", durs=(5, 8, 10, 15), ress=("720p", "1080p", "480p", "2k"), ratios=("16:9", "9:16", "1:1", "4:3", "3:4", "21:9"), frames=False, refs=False, text_only=True),
    "PixVerse V6 Max, text only": dict(id="pixverse/v6-max", fam="pixverse", durs=(5, 8, 10, 15), ress=("720p", "1080p", "540p"), ratios=("16:9", "9:16", "1:1", "4:3", "3:4", "21:9"), frames=False, refs=False, text_only=True),
    "PixVerse V6, text only": dict(id="pixverse/v6", fam="pixverse", durs=(5, 8), ress=("720p", "1080p", "540p"), ratios=("16:9", "9:16", "1:1", "4:3", "3:4", "21:9"), frames=False, refs=False, text_only=True),
    "Pika 2.5": dict(id="pika/pika-2.5-image-to-video", id_t2v="pika/pika-2.5-text-to-video", fam="pika", durs=(5, 10), ress=("720p", "1080p"), ratios=("same as picture",), frames=False, refs=False),
    "Runway Gen-4 Turbo, needs a start picture": dict(id="runway/gen4_turbo", fam="runway", durs=(5, 10), ress=("720p",), ratios=("16:9", "9:16", "4:3", "3:4", "1:1"), frames=False, refs=False, needs_image=True),
}
_STATIC_VIDEO = dict(VIDEO_MODELS)


def current_name(name, known):
    """The name a saved card uses, or what that model is called now."""
    return name if name in known else RENAMED.get(name, name)


VIDEO_STATIC_IDS = {v[k] for v in VIDEO_MODELS.values() for k in ("id", "id_t2v", "id_r2v") if v.get(k)}


def ref_caps(sp):
    """How many reference pictures, videos and audio files a video model takes."""
    if sp.get("text_only"):
        return 0, 0, 0
    return sp.get("mi", 4 if sp.get("refs") else 0), sp.get("mv", 0), sp.get("ma", 0)


RUNWAY_RATIO = {"16:9": "1280:720", "9:16": "720:1280", "4:3": "1104:832", "3:4": "832:1104", "1:1": "960:960"}
WAN_SIZE = {"720P": {"16:9": "1280*720", "9:16": "720*1280", "1:1": "960*960", "4:3": "1088*832", "3:4": "832*1088"},
            "1080P": {"16:9": "1920*1080", "9:16": "1080*1920", "1:1": "1440*1440", "4:3": "1632*1248", "3:4": "1248*1632"}}


def video_body(name, prompt, first=None, last=None, refs=None, dur=5, ratio="16:9", res="720p", vids=None, auds=None, sound=False):
    """(Router model id, request body) for one clip. first / last: start and end frame, refs: reference pictures (bytes)."""
    sp = VIDEO_MODELS[name]
    fam = sp["fam"]
    prompt = (prompt or "").strip()
    if fam == "kling_contents":
        return kling_contents_body(sp, prompt, first, last, refs or [], vids or [], auds, dur, ratio, res)
    refs = list(refs or [])[:ref_caps(sp)[0]]
    vids = list(vids or [])[:ref_caps(sp)[1]]
    auds = list(auds or [])[:ref_caps(sp)[2]]
    if sp.get("text_only"):
        first = last = None
        refs, vids, auds = [], [], []
    if not sp.get("frames"):
        last = None
    if fam == "or":
        return sp["id"], {"prompt": prompt}                     # an OpenRouter-only model: its real request is made by openrouter.py
    if fam == "auto":
        return auto_video_body(sp, prompt, first, last, refs, vids, auds, dur, ratio, res, sound)
    if fam in ("happywan", "wan3"):
        return happywan_body(sp, prompt, first, last, refs, vids, auds, dur, ratio, res, sound)
    if first is None and not prompt and not refs and not vids:
        raise CloudError("Write a prompt first (or connect a start picture).")
    if sp.get("needs_image") and first is None:
        raise CloudError("This model needs a start picture: connect a picture and use \"Start frame\".")
    mid = sp["id"] if (first is not None or refs or vids or not sp.get("id_t2v")) else sp["id_t2v"]
    if fam in ("seedance", "h3"):
        content = [{"type": "text", "text": prompt or "Gently animate this picture."}]
        if first is not None:
            content.append({"type": "image_url", "role": "first_frame", "image_url": {"url": uri(first)}})
            if last is not None:
                content.append({"type": "image_url", "role": "last_frame", "image_url": {"url": uri(last)}})
        else:
            for r in refs:
                content.append({"type": "image_url", "role": "reference_image", "image_url": {"url": uri(r)}})
            for v in vids:
                content.append({"type": "video_url", "role": "reference_video", "video_url": {"url": "data:video/mp4;base64," + b64(v)}})
            for a in auds:
                content.append({"type": "audio_url", "role": "reference_audio", "audio_url": {"url": "data:audio/mpeg;base64," + b64(a)}})
        if fam == "h3":                                  # MiniMax H3: the same content list; a clip from text only must have a real shape
            body = {"content": content, "duration": int(dur), "resolution": res}
            if first is None:
                body["ratio"] = ratio if (ratio != "adaptive" or refs or vids) else "16:9"
            return mid, body
        body = {"content": content, "duration": int(dur), "resolution": res, "return_last_frame": True}
        if first is None and last is None:
            body["ratio"] = ratio                        # with a start / end picture the shape follows the picture and the Router refuses a ratio
        if sp.get("audio"):
            body["generate_audio"] = bool(sound)
        return mid, body
    if fam == "kling":
        body = {"prompt": prompt, "duration": str(int(dur)), "aspect_ratio": ratio if ratio in ("16:9", "9:16", "1:1") else "16:9", "mode": {"720p": "std", "1080p": "pro", "4k": "4k"}.get(str(res).lower(), res), "sound": "on" if sound else "off"}
        if first is not None:
            body["image"] = b64(first)
            if last is not None:
                body["image_tail"] = b64(last)
        return mid, body
    if fam == "veo":
        inst = {"prompt": prompt}
        if first is not None:
            inst["image"] = {"bytesBase64Encoded": b64(first), "mimeType": "image/png"}
            if last is not None:
                inst["lastFrame"] = {"bytesBase64Encoded": b64(last), "mimeType": "image/png"}
        elif refs:
            inst["referenceImages"] = [{"image": {"bytesBase64Encoded": b64(r), "mimeType": "image/png"}, "referenceType": "asset"} for r in refs[:3]]
        return mid, {"instances": [inst], "parameters": {"aspectRatio": ratio if ratio in ("16:9", "9:16") else "16:9", "durationSeconds": int(dur), "resolution": res,
                                                         "sampleCount": 1, "generateAudio": bool(sound)}}
    if fam == "wanmedia":                                   # Wan 2.7 and HappyHorse: a model of its own for a start picture, for references and for words alone; pictures go in one list
        media = []
        if refs or vids:
            mid = sp["id_r2v"]
            pics = ([first] if first is not None else []) + refs
            media = [{"type": "reference_image", "url": uri(x)} for x in pics[:sp["mi"]]] + [{"type": "reference_video", "url": _clip_link(x)} for x in vids[:max(0, sp["mi"] - len(pics))]]
        elif first is not None:
            media = [{"type": "first_frame", "url": uri(first)}] + ([{"type": "last_frame", "url": uri(last)}] if last is not None else [])
        inp = {"prompt": prompt or "Gently animate this picture."}
        if media:
            inp["media"] = media
        par = {"resolution": res, "duration": min(int(dur), 10) if mid == "wan/wan2.7-r2v" else int(dur), "watermark": False}
        if "wan2.7" in mid:
            par["prompt_extend"] = True
            if not media:
                par["size"] = WAN_SIZE.get(res, WAN_SIZE["720P"]).get(ratio, "1280*720")
        elif first is None:
            par["ratio"] = ratio
        return mid, {"input": inp, "parameters": par}
    if fam == "wan":
        inp = {"prompt": prompt}
        par = {"resolution": res, "duration": int(dur), "prompt_extend": True, "watermark": False}
        if first is not None:
            inp["img_url"] = uri(first)
        else:
            par["size"] = WAN_SIZE.get(res, WAN_SIZE["720P"]).get(ratio, "1280*720")
        return mid, {"input": inp, "parameters": par}
    if fam == "grok":
        body = {"prompt": prompt or "Gently animate this picture.", "duration": int(dur), "aspect_ratio": ratio, "resolution": res}
        if first is not None:
            body["image"] = {"type": "image_url", "url": uri(first)}
        elif refs:
            body["reference_images"] = [{"url": uri(r)} for r in refs[:4]]
        return mid, body
    if fam == "ltx":
        w, h = {"720p": (1280, 720), "1440p": (2560, 1440), "4k": (3840, 2160)}.get(str(res).lower(), (1920, 1080))
        if ratio == "9:16":
            w, h = h, w
        return mid, {"prompt": prompt, "duration": int(dur), "resolution": "%dx%d" % (w, h), "fps": 24, "generate_audio": bool(sound)}
    if fam == "pixverse":
        return mid, {"prompt": prompt, "aspect_ratio": ratio, "duration": int(dur), "quality": res, "generate_audio_switch": bool(sound)}
    if fam == "pika":
        body = {"duration_s": int(dur), "resolution": res}
        if prompt:
            body["prompt"] = prompt
        if first is not None:
            body["image"] = uri(first)
        elif not prompt:
            raise CloudError("Write a prompt first (or connect a start picture).")
        return mid, body
    if fam == "runway":
        return mid, {"promptImage": uri(first), "promptText": prompt, "ratio": RUNWAY_RATIO.get(ratio, "1280:720"), "duration": int(dur), "seed": random.randint(0, 2 ** 31 - 1)}
    raise CloudError("Unknown model family %s" % fam)


# ------------------------------------------------------------------ models found in the catalog (request shape read from the model's own schema)
def shrink_to(data, chars):
    """A JPEG of the picture whose base64 text is at most `chars` long (for cloud fields with a short text limit). Small, but it fits."""
    from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
    from PySide6.QtGui import QImage
    im = QImage()
    im.loadFromData(data)
    if im.isNull():
        return data
    for side in (384, 288, 224, 176, 144, 112, 96, 72, 56, 40, 24):
        sc = im.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
        for q in (70, 50, 30, 15):
            ba = QByteArray()
            buf = QBuffer(ba)
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            sc.save(buf, "JPG", q)
            if len(ba) * 4 // 3 + 4 <= chars:
                return bytes(ba)
    return bytes(ba)


def _enc(f, data, mime="image/png"):
    import link_host
    if f.get("cap") and mime == "image/png" and link_host.active():          # the model takes only short text: it gets a link to the full picture (kept in your Comfy account)
        try:
            return link_host.upload(data)
        except Exception:
            pass                                                              # no link possible: the shrunk picture below is used instead
    if f.get("cap") and mime == "image/png":
        mime = "image/jpeg"
        data = shrink_to(data, int(f["cap"]) - len("data:image/jpeg;base64,") - 8)
    return b64(data) if f.get("raw") else "data:%s;base64,%s" % (mime, b64(data))


def _enc_ref(f, data):
    """One reference picture for a list of pictures, in the small object some models want it in."""
    w = f.get("wrap")
    if w == "data":
        return {"data": b64(data), "media_type": "image/png"}
    v = _enc(f, data)
    return dict({"type": f["kind"]} if f.get("kind") else {}, **{w: v}) if w else v


def _put(body, f, value):
    d = body
    if f.get("c"):
        d = body.setdefault(f["c"], {})
    d[f["n"]] = value


def _num(f, v):
    return str(v) if f.get("t") == "string" else v


def kling_names(prompt, n):
    """Kling 4.5 links a picture to the words by @image1, @image2 ... The cards write "picture 1": that becomes the name, and a picture nobody mentions is added at the end."""
    def name(m):
        return "@image%d" % int(m.group(1)) if 1 <= int(m.group(1)) <= n else m.group(0)
    prompt = re.sub(r"(?:@|\b)(?:picture|image)[ _]?(\d+)\b", name, prompt or "", flags=re.I)
    left = ["@image%d" % i for i in range(1, n + 1) if not re.search(r"@image%d\b" % i, prompt)]
    return (prompt + "\n" if prompt else "") + "Use %s as reference." % ", ".join(left) if left else prompt


def kling_contents_body(sp, prompt, first, last, refs, vids, auds, dur, ratio, res):
    """Comfy Kling 4 uses either a top-level prompt or typed contents, never both."""
    import link_host
    if auds:
        raise CloudError("Kling 4 does not accept audio files.")
    if last is not None and not sp["frames"]:
        raise CloudError("Kling 4.0 Flash takes only a start frame.")
    named = sp["id"] == "kling/kling-4.5-preview"           # 4.5 Preview: every reference picture has a name that the prompt must use
    if named and vids:
        raise CloudError("Kling 4.5 Preview takes reference pictures, not clips. Use Kling 4.0 for a reference video.")
    if named and refs and (first is not None or last is not None):
        raise CloudError("Kling 4.5 Preview takes a start / end frame or reference pictures, not both.")
    if named and len(refs) > 9:
        raise CloudError("Kling 4.5 Preview takes up to 9 reference pictures.")
    if named and refs:
        prompt = kling_names(prompt, len(refs))
    frames = [(kind, img) for kind, img in (("first_frame", first), ("last_frame", last)) if img is not None]
    if len(refs) + len(frames) > 10 or len(vids) > 5:
        raise CloudError("Kling 4.0 accepts up to 10 pictures including frames and 5 reference videos.")
    if not prompt and not frames and not refs and not vids:
        raise CloudError("Write a prompt or connect a picture or video.")
    if res not in sp["ress"] or int(dur) not in sp["durs"]:
        raise CloudError("Choose an available Kling resolution and duration.")
    settings = {"resolution": res, "duration": int(dur)}
    if not frames and ratio in sp["ratios"] and (ratio != "adaptive" or refs or vids):
        settings["aspect_ratio"] = ratio
    if not frames and not refs and not vids:
        return sp["id"], {"prompt": prompt, "settings": settings}
    items = [{"type": "prompt", "text": prompt or "Add gentle motion."}]
    items.extend({"type": kind, "url": uri(img)} for kind, img in frames)
    items.extend(dict({"type": "refer_image", "url": uri(img)}, **({"id": "image%d" % i} if named else {})) for i, img in enumerate(refs, 1))
    for clip in vids:
        # Estimates run outside the upload context and must never upload media.
        url = link_host.upload(clip, ext="mp4", mime="video/mp4") if link_host.active() else "https://example.com/reference.mp4"
        items.append({"type": "feature_video", "url": url})
    return sp["id"], {"contents": items, "settings": settings}


def _clip_link(data, ext="mp4", mime="video/mp4"):
    """A clip or sound as a web link, kept in your own Comfy account. A price question never uploads anything."""
    import link_host
    return link_host.upload(data, ext=ext, mime=mime) if link_host.active() else "https://example.com/reference." + ext


def happywan_body(sp, prompt, first, last, refs, vids, auds, dur, ratio, res, sound):
    """HappyWan / HappyWan Prime: one `media` list (first_frame, last_frame, reference_image, reference_video, reference_audio). A start / end frame cannot be mixed with
    references in one request, so any reference picture, clip or sound makes it a reference run (the start picture then joins the reference pictures)."""
    hw = "happywan" in sp["id"]                             # Wan 3.0 takes the same list, but sounds only as a link and no task name
    refs, vids, auds = list(refs or []), list(vids or []), list(auds or [])
    media, task = [], "auto"
    if refs or vids or auds:
        task = "reference"
        pics = ([first] if first is not None else []) + refs
        media += [{"type": "reference_image", "url": uri(x)} for x in pics]
        for v in vids:                                      # clips only go in as a web link: kept in your own Comfy cloud account, like the pictures
            media.append({"type": "reference_video", "url": _clip_link(v)})
        media += [{"type": "reference_audio", "url": "data:audio/mpeg;base64," + b64(a) if hw else _clip_link(a, "mp3", "audio/mpeg")} for a in auds]
    else:
        if first is not None:
            media.append({"type": "first_frame", "url": uri(first)})
        if last is not None:
            media.append({"type": "last_frame", "url": uri(last)})
    if not prompt and not media:
        raise CloudError("Write a prompt first (or connect a start picture).")
    inp = {"prompt": prompt or "Gently animate this picture."}
    if media:
        inp["media"] = media
    par = {"resolution": str(res).upper() if str(res).upper() in ("480P", "720P", "1080P", "4K") else "1080P", "duration": int(dur), **({"reference_task_type": task} if hw else {}),
           "ratio": "adaptive" if (first is not None or last is not None) and task == "auto" else (ratio if ratio in (sp.get("ratios") or ()) else "adaptive"),
           "audio": bool(sound) if sp.get("audio") else True}
    return sp["id"], {"input": inp, "parameters": par}


def auto_video_body(sp, prompt, first, last, refs, vids, auds, dur, ratio, res, sound):
    m = sp["map"]
    body = {}
    if not prompt and first is None and not refs and not vids:
        raise CloudError("Write a prompt first (or connect a start picture).")
    if not m.get("prompt"):
        raise CloudError("This model has no prompt field.")
    _put(body, m["prompt"], prompt or "Gently animate this picture.")
    imgs = list(refs)
    if first is None and imgs and m.get("first") and not m.get("refs_img"):      # a picture-to-video model has only a start picture slot: the connected picture goes there
        first = imgs.pop(0)
    if first is not None:
        if m.get("first"):
            _put(body, m["first"], _enc(m["first"], first))
        elif m.get("refs_img"):
            imgs = [first] + imgs
    elif sp.get("needs_image") and not imgs:
        raise CloudError("This model needs a picture: connect one.")
    if last is not None and m.get("last"):
        _put(body, m["last"], _enc(m["last"], last))
    if imgs and m.get("refs_img"):
        _put(body, m["refs_img"], [_enc_ref(m["refs_img"], x) for x in imgs])
    if vids and m.get("refs_vid"):
        _put(body, m["refs_vid"], [_enc(m["refs_vid"], x, "video/mp4") for x in vids])
    if auds and m.get("refs_aud"):
        _put(body, m["refs_aud"], [_enc(m["refs_aud"], x, "audio/mpeg") for x in auds])
    if m.get("dur"):
        _put(body, m["dur"], _num(m["dur"], int(dur)))
    if m.get("ratio") and ratio in (sp.get("ratios") or ()):
        _put(body, m["ratio"], ratio)
    if m.get("res") and res in (sp.get("ress") or ()):
        _put(body, m["res"], (sp.get("res_map") or {}).get(res, res))
    if m.get("sound"):
        en = m["sound"].get("en")
        _put(body, m["sound"], (("on" if sound else "off") if "on" in en else (en[-1] if sound else en[0])) if en else bool(sound))
    for x in sp.get("extra") or []:
        if x["n"] not in body:
            _put(body, x, x["v"])
    return sp["id"], body


def auto_image_body(pf, prompt, pngs, seed, w, h, opts=None):
    m = pf["map"]
    body = {}
    if not m.get("prompt"):
        raise CloudError("This model has no prompt field.")
    _put(body, m["prompt"], prompt)
    if pngs:
        if m.get("refs_img"):
            _put(body, m["refs_img"], [_enc_ref(m["refs_img"], x) for x in pngs[:pf.get("mi", 4)]])
        elif m.get("first"):
            _put(body, m["first"], _enc(m["first"], pngs[0]))
    elif pf.get("needs_image"):
        raise CloudError("This model needs a picture: connect one.")
    ratio = w / float(h)
    if m.get("ratio") and pf.get("ratios"):
        sep = "x" if "x" in pf["ratios"][0] and ":" not in pf["ratios"][0] else ":"
        _put(body, m["ratio"], nearest(ratio, pf["ratios"], sep))
    if m.get("size"):
        if pf.get("sizes"):
            _put(body, m["size"], min(pf["sizes"], key=lambda s: abs(math.log((_wh(s)[0] / float(_wh(s)[1])) / ratio))))
    if m.get("width") and m.get("height"):
        ww, hh = wh_for("%dx%d" % (w, h), 1.5, 64)
        for k, v in (("width", ww), ("height", hh)):
            f = m[k]
            if f.get("min"):
                v = max(v, int(f["min"]))
            if f.get("max"):
                v = min(v, int(f["max"]))
            _put(body, f, v)
    if (opts or {}).get("transparent") and pf.get("transp"):
        _put(body, pf["transp"], "transparent")
    if m.get("res") and pf.get("ress"):
        want = ((opts or {}).get("tier") or "").lower()
        pick = [r_ for r_ in pf["ress"] if r_.lower() == want]
        _put(body, m["res"], pick[0] if pick else pf["ress"][0])
    if m.get("seed") and seed is not None and seed >= 0:
        _put(body, m["seed"], int(seed))
    if m.get("n"):
        _put(body, m["n"], 1)
    for x in pf.get("extra") or []:
        if x["n"] not in body:
            _put(body, x, x["v"])
    return body


def fit_tier(imgs, opts, model_id):
    """Brings a picture down to the chosen size when the model could not make exactly that size: 0.5K for every model, and 1.5K / 3K for models that only have fixed settings
    (they were asked for the next size up). Only ever makes a picture smaller."""
    tier = (opts or {}).get("tier")
    if tier not in ("0.5K", "1.5K", "3K"):
        return imgs
    fam = FAMILY.get(model_id, "seedream")
    if tier != "0.5K" and fam not in ("gemini", "grok", "openai", "klingimg"):
        return imgs                                          # the other families were asked for exactly this many pixels
    try:
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
        from PySide6.QtGui import QImage
    except Exception:
        return imgs
    target = TIER_MP[tier] * 1e6
    out = []
    for data in imgs:
        try:
            im = QImage.fromData(data)
            px = im.width() * im.height()
            if im.isNull() or px <= target * 1.05:
                out.append(data)
                continue
            k = math.sqrt(target / px)
            im = im.scaled(max(16, int(im.width() * k)), max(16, int(im.height() * k)), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
            ba = QByteArray()
            buf = QBuffer(ba)
            buf.open(QIODevice.OpenModeFlag.WriteOnly)
            im.save(buf, "PNG")
            out.append(bytes(ba))
        except Exception:
            out.append(data)
    return out
