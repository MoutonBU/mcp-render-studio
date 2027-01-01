"""Finds every picture and video model your Comfy key can use.
The Router lists its models (GET /v2/models) and publishes each model's request schema (GET /v2/models/<id>/openapi.json). From that schema we work out
which fields take the prompt, start and end frame, reference pictures / videos / audio, the lengths, ratios and qualities the model really offers.
The result is cached in a file, so the lists are there at start-up and are refreshed in the background. Models whose request shape we cannot read are
left out rather than guessed."""
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor

import cloud_client
import cloud_models as M

_VID = re.compile(r"seedance|kling|veo|wan|ltx|pixverse|pika|runway|grok-imagine-video|magi|minimax|hailuo|luma|happyhorse|omnihuman|p-video|higgsfield|kelly|flux-3-max|h3-max|video", re.I)
_IMG = re.compile(r"image|t2i|i2i|seedream|flux|nano-banana|ideogram|recraft|krea|uni-1|fibo|sdxl|sd3|generate-|quiver|qwen", re.I)
_BAD = re.compile(r"upscal|edit|erase|remove|background|lipsync|sync|green|avatar|clean|motion|viggle|reframe|hdr|3d|meshy|tripo|audio|music|sfx|eleven|control|mask|inpaint|"
                  r"outpaint|relight|restore|vector|utility|anthropic|tryon|vto|fill|expand|swing|rigging|remesh|relief|animations|chat|/o3|flux-3-max-keyframes|layerize|compositing|layout-to-render|grok-imagine-image-(pro|quality)|gemini-[0-9.]+-(pro|flash)(-preview)?$|"
                  r"gemini-4|lite$|aleph|omni|reference-to|style-transfer|extend|identify|detect|openrouter|gpt-[0-9.]+$|embedding|^byteplus/seed-", re.I)


def classify(mid):
    """'image', 'video' or '' (not a picture or video generator we can drive)."""
    if _BAD.search(mid) and not re.search(r"/magi-|-omni|reference-to-video", mid, re.I):
        return ""
    if _IMG.search(mid) and not re.search(r"video|i2v|t2v|r2v|to-video|flux-3-max", mid, re.I):
        return "image"
    if _VID.search(mid):
        return "video"
    return ""


def wan_limits(mid):
    """(resolutions, lengths) the Wan / HappyHorse / HappyWan models really take. They share one schema that lists everything for all of them; what each one takes is only in its text."""
    m = mid.split("/")[-1]
    low = ("480P", "720P", "1080P")
    for start, ress, durs in (("happywan-prime", low + ("4K",), M.rng(2, 45)), ("happywan", low, M.rng(2, 45)), ("wan3.0", low, M.rng(2, 30)),
                              ("wan2.7-r2v", low[1:], M.rng(2, 10)), ("wan2.7", low[1:], M.rng(2, 15)), ("wan2.6-r2v", low[1:], (5, 10)), ("wan2.6", low[1:], (5, 10, 15)),
                              ("wan2.5", low, (5, 10)), ("happyhorse-1.0", low[1:], M.rng(3, 15)), ("happyhorse-1.1", low, M.rng(3, 15))):
        if m.startswith(start):
            return ress, durs
    return None


BFL_SIZES = {"720p": "hd", "1080p": "fhd", "2K": "qhd", "4K": "uhd"}                 # the size names of Black Forest Labs
LENGTHS = {"meta/muse-video-2.0": M.rng(4, 30), "fal/h3-max": M.rng(5, 15), "fal/h3-max-turbo": M.rng(5, 15)}        # lengths a schema does not list


def pretty(mid):
    prov, mod = mid.split("/", 1)
    words = re.sub(r"[-_]+", " ", mod).strip()
    words = re.sub(r"\b(\d{6,})\b", "", words).strip()
    return "%s%s (%s)" % (words[:1].upper(), words[1:], prov)


# ------------------------------------------------------------------ reading a schema
def _res(j, s, depth=0):
    while isinstance(s, dict) and "$ref" in s and depth < 8:
        s = j.get("components", {}).get("schemas", {}).get(s["$ref"].split("/")[-1], {})
        depth += 1
    return s if isinstance(s, dict) else {}


def _props(j, s, depth=0):
    """All properties of an object schema, merging allOf, with references resolved."""
    s = _res(j, s)
    out = dict(s.get("properties") or {})
    if depth < 4:
        for sub in list(s.get("allOf") or []):
            out.update(_props(j, sub, depth + 1))
    return out


def request_schema(j):
    try:
        path = next(iter(j["paths"]))
        return j["paths"][path]["post"]["requestBody"]["content"]["application/json"]["schema"]
    except Exception:
        return None


ROLES = (("prompt", ("prompt", "text", "positive_prompt"), "str"),
         ("first", ("image", "image_url", "first_frame", "start_image", "img_url", "input_image", "init_image", "first_frame_image", "start_frame", "image_start"), "str"),
         ("last", ("last_frame", "end_image", "image_tail", "tail_image", "last_frame_image", "end_frame", "image_end", "final_frame"), "str"),
         ("refs_img", ("images", "reference_images", "image_urls", "reference_image_urls", "input_images", "image_references", "reference_images_urls", "ref_images",
                       "subject_images", "subject_reference", "reference_image", "references", "image_list", "image_ref", "image"), "arr"),
         ("refs_vid", ("videos", "reference_videos", "video_urls", "reference_video_urls", "ref_videos", "reference_video", "video_list"), "arr"),
         ("refs_aud", ("audios", "reference_audios", "audio_urls", "reference_audio_urls", "ref_audios", "reference_audio", "audio_list"), "arr"),
         ("dur", ("duration", "duration_s", "seconds", "length"), "any"),
         ("ratio", ("aspect_ratio", "ratio"), "any"),
         ("res", ("resolution",), "any"),
         ("size", ("size", "image_size"), "any"),
         ("width", ("width",), "any"), ("height", ("height",), "any"),
         ("seed", ("seed",), "any"),
         ("n", ("n", "num_images", "number_of_images"), "any"),
         ("sound", ("generate_audio", "sound", "with_audio", "audio_enabled", "enable_audio"), "any"))
_CONT = ("input", "parameters", "settings", "options", "config", "params")


def _containers(j, top):
    yield None, top
    for c in _CONT:
        if c in top:
            sub = _res(j, top[c])
            if sub.get("type") == "object" or sub.get("properties") or sub.get("allOf"):
                yield c, _props(j, sub)


def _item_is_text(j, f):
    it = _res(j, f.get("items") or {})
    return it.get("type") in (None, "string") and not it.get("properties")


def _item_wrap(j, f):
    """A list of pictures where each one sits in a small object ({"image_url": ...}): the name of the field the picture goes in, or ''."""
    props = _res(j, f.get("items") or {}).get("properties") or {}
    if "data" in props and "media_type" in props:
        return "data"
    return next((k for k in ("base64", "image_url", "image", "url") if _res(j, props.get(k) or {}).get("type") == "string"), "")


def _list_form(j, f):
    """A field that takes one text or a list of texts: its list form."""
    if f.get("type"):
        return f
    for o in (f.get("anyOf") or f.get("oneOf") or []):
        o = _res(j, o)
        if o.get("type") == "array" and _item_is_text(j, o):
            return dict(o, description=f.get("description") or o.get("description") or "")
    return f


def _enum_list(j, f):
    f = _res(j, f)
    if f.get("enum"):
        return list(f["enum"])
    for k in ("anyOf", "oneOf"):
        for sub in f.get(k) or []:
            e = _res(j, sub).get("enum")
            if e:
                return list(e)
    return []


PROFILE_VERSION = 4                   # raise when the way a schema is read changes, so every model is read again
LEARNED = set()                      # models the cloud itself refused because they only take web links for pictures
LEARN_FILE = ""


def learn_url_only(mid):
    LEARNED.add(mid)
    if LEARN_FILE:
        try:
            with open(LEARN_FILE, "w", encoding="utf-8") as f:
                json.dump(sorted(LEARNED), f)
        except Exception:
            pass


def load_learned(path):
    global LEARN_FILE
    LEARN_FILE = path
    try:
        with open(path, encoding="utf-8") as f:
            LEARNED.update(json.load(f))
    except Exception:
        pass


def profile(mid, kind, j):
    """What we know about one model from its schema, or None when it is not something we can drive."""
    top_s = request_schema(j)
    if not top_s:
        return None
    top = _props(j, top_s)
    if not top:
        return None
    mp, fs = {}, {}
    pf_url = False
    for cname, props in _containers(j, top):
        for role, names, want in ROLES:
            if role in mp:
                continue
            for nm in names:
                f = _res(j, props.get(nm) or {})
                if not f:
                    continue
                if role == "refs_img":
                    f = _list_form(j, f)
                wrap = _item_wrap(j, f) if role == "refs_img" and f.get("type") == "array" else ""
                typ = f.get("type") or ("string" if _enum_list(j, f) else None)
                is_arr = typ == "array"
                if role == "refs_img" and nm == "image" and not is_arr:
                    continue
                if role == "first" and is_arr:
                    continue
                if want == "str" and typ != "string":
                    continue
                if want == "arr" and (not is_arr or not (wrap or _item_is_text(j, f))):
                    continue
                if role in ("first", "last", "refs_img", "refs_vid", "refs_aud"):
                    desc = (f.get("description") or "") + " " + (_res(j, f.get("items") or {}).get("description") or "")
                    raw = "base64" in desc.lower() and "data:" not in desc.lower() and "url" not in desc.lower()
                else:
                    raw = False
                fs[role] = f
                mp[role] = dict(c=cname, n=nm, t=typ, raw=raw or (role == "refs_img" and mid.startswith(("bfl/", "kling/"))), min=f.get("minimum"), max=f.get("maximum"), mx=f.get("maxItems"))
                if wrap:
                    mp[role]["wrap"] = wrap
                    it = _res(j, f.get("items") or {})
                    kinds = [str(x) for x in _enum_list(j, (it.get("properties") or {}).get("type") or {})]
                    if "type" in (it.get("required") or []) and kinds:
                        mp[role]["kind"] = next((x for x in kinds if "image" in x), kinds[0])
                if role == "sound":
                    en_ = [str(x) for x in _enum_list(j, f)]
                    if en_:
                        mp[role]["en"] = en_
                if role in ("first", "last", "refs_img"):                      # a short text limit on a picture field: the picture itself cannot be sent, only a web link
                    ml = f.get("maxLength") or _res(j, f.get("items") or {}).get("maxLength")
                    if ml and int(ml) < 100000:
                        mp[role]["cap"] = int(ml)          # a short text limit: the picture is shrunk to fit it (see cloud_models._enc)
                if role in ("first", "last", "refs_img") and str(f.get("pattern") or (_res(j, f.get("items") or {}).get("pattern") or "")).startswith("^http"):
                    pf_url = True
                break
    for cname, props in _containers(j, top):          # other reference lists, named in the model's own way (for example MiniMax H3)
        for nm, raw_f in props.items():
            f = _res(j, raw_f or {})
            if f.get("type") != "array" or not _item_is_text(j, f) or nm in {v["n"] for v in mp.values()}:
                continue
            low = nm.lower()
            role = "refs_vid" if "video" in low else "refs_aud" if "audio" in low else "refs_img" if re.search(r"image|img|ref|subject|character|frame", low) else ""
            if role and role not in mp:
                mp[role] = dict(c=cname, n=nm, t="array", raw=False, min=None, max=None, mx=f.get("maxItems"))
                ml = _res(j, f.get("items") or {}).get("maxLength")
                if role == "refs_img" and ml and int(ml) < 100000:
                    mp[role]["cap"] = int(ml)
    if "prompt" not in mp:
        return None
    pf = dict(id=mid, kind=kind, map=mp)
    try:                                               # every field of the request we did not map, with its type and a short description (so a model's own way of taking pictures / videos can be added)
        left = []
        used = {v["n"] for v in mp.values()}
        for cname_, props_ in _containers(j, top):
            for nm_, raw_ in props_.items():
                if nm_ in used or nm_ in ("model",):
                    continue
                f_ = _res(j, raw_ or {})
                it_ = _res(j, f_.get("items") or {}) if f_.get("type") == "array" else {}
                left.append("%s.%s: %s%s %s" % (cname_ or "", nm_, f_.get("type") or "?", ("[" + (it_.get("type") or "?") + (" {" + ",".join(list((it_.get("properties") or {}).keys())[:8]) + "}" if it_.get("properties") else "") + "]") if it_ else "",
                                                 ((f_.get("description") or "")[:90]).replace("\n", " ")))
        if left:
            pf["unmapped"] = left[:40]
    except Exception:
        pass
    for cname_, props_ in _containers(j, top):                 # a "background" setting that can be "transparent"
        f_ = _res(j, props_.get("background") or {})
        if f_ and "transparent" in [str(x) for x in _enum_list(j, f_)]:
            pf["transp"] = dict(c=cname_, n="background")
            break
    if pf_url:
        pf["url_only"] = True                       # wants a web address for pictures; we only have the picture itself
    mapped = {v["n"] for v in mp.values()}
    known = {nm for _r, names, _w in ROLES for nm in names} | {"model"}
    extra = []
    for rq in (_res(j, top_s).get("required") or []):
        if rq in mapped or rq in known:
            continue
        f = _res(j, top.get(rq) or {})
        en = _enum_list(j, f)
        v = f.get("default") if f.get("default") is not None else (en[0] if en else {"prompt_expansion_mode": "balanced"}.get(rq))
        if v is not None:
            extra.append(dict(c="", n=rq, v=v))
    if extra:
        pf["extra"] = extra
    get = lambda role: fs.get(role, {})  # noqa: E731
    if "dur" in mp:
        f = get("dur")
        en = [int(x) for x in _enum_list(j, f) if str(x).lstrip("-").isdigit() and int(x) > 0]
        if en:
            pf["durs"] = sorted(set(en))
        elif f.get("minimum") is not None and f.get("maximum") is not None:
            lo, hi = max(1, int(f["minimum"])), int(f["maximum"])
            pf["durs"] = list(range(lo, hi + 1))                   # every whole second the model takes
    for role, key in (("ratio", "ratios"), ("res", "ress"), ("size", "sizes")):
        if role in mp:
            en = [str(x) for x in _enum_list(j, get(role))]
            if role == "res" and not en:                      # named only in the text: "1k or 2k."
                en = list(dict.fromkeys(re.findall(r"\b(?:\d(?:\.\d)?k|\d{3,4}p)\b", str(get(role).get("description") or ""), re.I)))
            if role == "size":
                en = [x for x in en if re.fullmatch(r"\d+x\d+", x)]
            if en:
                pf[key] = en
    pf["mi"] = min(10, int(mp["refs_img"]["mx"] or 4)) if "refs_img" in mp else (1 if "first" in mp else 0)
    pf["mv"] = min(5, int(mp["refs_vid"]["mx"] or 3)) if "refs_vid" in mp else 0
    pf["ma"] = min(5, int(mp["refs_aud"]["mx"] or 3)) if "refs_aud" in mp else 0
    req = set(_res(j, top_s).get("required") or [])
    pf["needs_image"] = "-i2i" in mid or any(mp[r]["n"] in req for r in ("first", "refs_img") if r in mp)
    pf["text_only"] = not any(r in mp for r in ("first", "refs_img", "refs_vid"))
    pf["frames"] = "first" in mp and "last" in mp
    return pf


# ------------------------------------------------------------------ the catalog
def list_ids(key):
    out, cur = [], None
    for _ in range(40):
        url = cloud_client.BASE.rstrip("/") + "?limit=100" + ("&cursor=" + cur if cur else "")
        _c, d, _h = cloud_client._call(key, url, "GET", None)
        out += [(e["id"], e.get("schema_etag", "")) for e in d.get("data", []) if e.get("id") and not e.get("realtime")]
        cur = d.get("next_cursor")
        if not d.get("has_more") or not cur:
            break
    return out


def refresh(key, path, progress=None):
    """Asks the Router what it offers, reads the schema of every picture / video model (only the changed ones), saves and returns the profiles."""
    old = load(path)
    ids = list_ids(key)
    todo, keep = [], {}
    for mid, et in ids:
        kind = classify(mid)
        if mid in M.VIDEO_STATIC_IDS:
            kind = "video"
        elif mid in M.IMAGE_STATIC_IDS:
            kind = "image"
        if not kind:
            continue
        o = (old.get("models") or {}).get(mid)
        if o and o.get("etag") == et and o.get("etag") and o.get("pv") == PROFILE_VERSION:
            keep[mid] = o
        else:
            todo.append((mid, et, kind))
    done = [0]

    def one(t):
        mid, et, kind = t
        try:
            _c, j, _h = cloud_client._call(key, cloud_client.BASE + mid + "/openapi.json", "GET", None)
            try:
                import mot_studio_render as MS
                sd = os.path.join(MS.DATA_DIR, "model_settings")
                os.makedirs(sd, exist_ok=True)
                with open(os.path.join(sd, mid.replace("/", "__") + ".json"), "w", encoding="utf-8") as fh:
                    json.dump(j, fh, indent=1)
            except Exception:
                pass
            pf = profile(mid, kind, j)
        except Exception:
            return mid, None
        done[0] += 1
        if progress:
            progress("Reading model %d of %d..." % (done[0], len(todo)))
        return mid, dict(pf or {}, etag=et, kind=kind, skip=pf is None, pv=PROFILE_VERSION)

    with ThreadPoolExecutor(8) as ex:
        for mid, pf in ex.map(one, todo):
            if pf is not None:
                keep[mid] = pf
    data = {"models": keep, "available": [i for i, _e in ids]}
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except Exception:
        pass
    return data


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def apply(data):
    """Puts the found models into the lists the program uses. Safe to call again: it always starts from the built-in list."""
    M.IMAGE_MODELS.clear()
    M.IMAGE_MODELS.update(M._STATIC_IMAGE)
    M.VIDEO_MODELS.clear()
    M.VIDEO_MODELS.update(M._STATIC_VIDEO)
    M.IMAGE_AUTO.clear()
    models = (data or {}).get("models") or {}
    avail = set((data or {}).get("available") or [])
    if avail:                                           # hide built-in entries the key cannot use
        for n in [n for n, v in M.IMAGE_MODELS.items() if v[0] not in avail]:
            del M.IMAGE_MODELS[n]
        for n in [n for n, v in M.VIDEO_MODELS.items() if v["id"] not in avail]:
            del M.VIDEO_MODELS[n]
    have_v = {v["id"] for v in M.VIDEO_MODELS.values()} | {v.get("id_t2v") for v in M.VIDEO_MODELS.values()}
    have_i = {v[0] for v in M.IMAGE_MODELS.values()}
    for mid, pf in sorted(models.items()):
        if pf.get("skip") or not pf.get("map"):
            continue
        lim = wan_limits(mid) if mid.startswith("wan/") else None
        if lim:
            pf = dict(pf, ress=list(lim[0]), durs=list(lim[1]))
        if pf.get("url_only") or mid in LEARNED or mid in ("bfl/flux-3-video", "pika/pika-h3-flex-reference-to-video", "pika/pika-h3-flex-text-to-video", "pika/pika-seedance-2.0"):                           # only takes web addresses for pictures: cannot be driven from here
            for n in [n for n, v in M.VIDEO_MODELS.items() if v["id"] == mid]:
                del M.VIDEO_MODELS[n]
            continue
        if mid in M.VIDEO_STATIC_IDS or mid in M.IMAGE_STATIC_IDS:       # built-in model: take the lengths / ratios / qualities from its schema
            for sp in M.VIDEO_MODELS.values():
                if sp["id"] == mid and sp["fam"] != "pixverse":
                    if pf.get("durs"):
                        sp["durs"] = tuple(pf["durs"])
                    if pf.get("ress") and sp["fam"] != "ltx":          # LTX lists pixel sizes for both of its models together
                        sp["ress"] = tuple(pf["ress"])
                    if pf.get("ratios"):
                        sp["ratios"] = tuple(pf["ratios"])
            continue
        if pf["kind"] == "video" and mid not in have_v and mid in ("kling/kling-4.0", "kling/kling-4.0-flash", "kling/kling-4.5-preview"):
            clips = mid != "kling/kling-4.5-preview"           # 4.5 Preview takes up to 9 reference pictures (since 25 December 2026), but no clips
            M.VIDEO_MODELS[pretty(mid)] = dict(
                id=mid, fam="kling_contents", durs=tuple(pf.get("durs") or (5,)), ress=tuple(pf.get("ress") or ()),
                ratios=tuple(pf.get("ratios") or ()), frames=not mid.endswith("-flash"), refs=True,
                mi=10 if clips else 9, mv=5 if clips else 0, ma=0, text_only=False, needs_image=False)
        elif pf["kind"] == "video" and mid not in have_v and mid.startswith("wan/wan3.0-video"):      # the same list of media as HappyWan
            M.VIDEO_MODELS[pretty(mid)] = dict(id=mid, fam="wan3", durs=tuple(pf["durs"]), ress=tuple(pf["ress"]), ratios=("16:9", "9:16", "1:1", "4:3", "3:4"),
                                               frames=True, refs=True, mi=10, mv=5, ma=5, text_only=False, needs_image=False, audio=True)
        elif pf["kind"] == "video" and mid not in have_v and mid.startswith("wan/happywan"):         # own body: first / last frame, up to 10 reference pictures, 3 clips, 3 sounds
            M.VIDEO_MODELS[pretty(mid)] = dict(id=mid, fam="happywan", map=pf["map"], durs=tuple(pf.get("durs") or (5,)), ress=tuple(pf.get("ress") or ("480P", "720P", "1080P")),
                                               ratios=tuple(pf.get("ratios") or ()), frames=True, refs=True, mi=10, mv=3, ma=3, text_only=False, needs_image=False, audio=True, extra=None)
        elif pf["kind"] == "video" and mid not in have_v:
            if mid in LENGTHS:
                pf = dict(pf, durs=list(LENGTHS[mid]))
            sizes = BFL_SIZES if mid == "bfl/flux-3.1-video" else None
            M.VIDEO_MODELS[pretty(mid)] = dict(id=mid, fam="auto", map=pf["map"], res_map=sizes, durs=tuple(pf.get("durs") or (5,)), ress=tuple(sizes or pf.get("ress") or ()),
                                               ratios=tuple(pf.get("ratios") or ()), frames=bool(pf.get("frames")), refs=bool(pf["mi"] > 1 or pf["mv"] or pf["ma"]),
                                               mi=pf["mi"], mv=pf["mv"], ma=pf["ma"], text_only=pf["text_only"], needs_image=pf["needs_image"], sound="sound" in pf["map"], extra=pf.get("extra"))
        elif pf["kind"] == "image" and mid not in have_i:
            nm = pretty(mid)[:-1] + ", cloud)"
            fam = "openai" if mid.startswith("openai/gpt-image-") else "seedream" if mid.startswith("byteplus/seedream-") else "auto"      # the same request as their built-in sisters, with pictures
            M.IMAGE_MODELS[nm] = (mid, fam)
            if fam == "auto":
                M.IMAGE_AUTO[mid] = pf
    for mid in sorted(set(avail) | set(models)):                   # Google's Nano Banana models (2.1, Pro 3, 3 ...): Vertex-style request, so they are driven like the built-in Gemini picture models
        if re.match(r"^vertexai/gemini-(nano-banana-|[0-9.]+-(pro|flash|flash-lite)-image$)", mid) and mid not in M.IMAGE_STATIC_IDS and mid not in M.IMAGE_AUTO and (not avail or mid in avail):
            tail = mid.split("/", 1)[1]
            nm = re.sub(r"\s+", " ", (tail.replace("gemini-", "", 1) if "banana" in tail else tail).replace("-", " ")).strip().title() + " (cloud)"
            if nm not in M.IMAGE_MODELS:
                M.IMAGE_MODELS[nm] = (mid, "gemini")
    M.MODELS.clear()
    M.MODELS.update({n: v[0] for n, v in M.IMAGE_MODELS.items()})
    M.FAMILY.clear()
    M.FAMILY.update({v[0]: v[1] for v in M.IMAGE_MODELS.values()})
    try:
        import openrouter
        openrouter.add_models()                               # picture models only OpenRouter has (when an OpenRouter key is saved)
    except Exception:
        pass
