"""Cloud models called directly with the Comfy API key (Comfy Router). No ComfyUI needed on this computer.
POST https://api.comfy.org/v2/models/<model id>  with header X-API-Key. Reference pictures go in as data URIs (up to 10)."""
import base64
import json
import re
import threading
import time
import urllib.error
import urllib.request
import uuid

BASE = "https://api.comfy.org/v2/models/"
from cloud_models import (MAX_IMAGES, MODELS, VIDEO_MODELS, CloudError, find_b64, first_url, fit_tier, image_body, ref_caps, size_for, video_body)  # noqa: E402,F401

REMOVE_BG = "bria/image-edit-remove-background"
CREDITS_PER_USD = 211.0
_KEEP = (MAX_IMAGES, MODELS, VIDEO_MODELS, size_for)        # used by other files through this module
_tl = threading.local()


def _add_credits(headers):
    """Remember the credits a call cost (the Router's X-Comfy-Credits-Used header), per thread, so a node can show exactly what its run used."""
    try:
        v = headers.get("X-Comfy-Credits-Used")
        if v not in (None, ""):
            _tl.credits = getattr(_tl, "credits", 0.0) + float(v)
            _tl.known = True
    except Exception:
        pass


def pop_credits():
    """Credits used by the calls this thread made since the last pop: a number, or None when the Router reported no cost."""
    v = getattr(_tl, "credits", 0.0) if getattr(_tl, "known", False) else None
    _tl.credits, _tl.known = 0.0, False
    return v


DROPPED = {}        # model id -> fields the cloud said it does not accept (learned while running, so the next run does not send them)


def _problems(body):
    """The list of (field, message, type) a 422 answer names, or []."""
    try:
        j = json.loads(body)
        d = j.get("detail") if isinstance(j, dict) else None
        out = []
        for it in (d if isinstance(d, list) else []):
            if isinstance(it, dict) and it.get("msg"):
                loc = [str(x) for x in (it.get("loc") or []) if x not in ("body",)]
                out.append((".".join(loc), str(it["msg"]), str(it.get("type", ""))))
        return out
    except Exception:
        return []


def _explain(code, body, err_type):
    pr = _problems(body)
    if pr:
        return ("Rejected by the cloud (%s): %s" % (code, "; ".join("%s: %s" % (f or "request", m) for f, m, _t in pr[:4])))[:700]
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


def _need_comfy(key):
    """Only an OpenRouter key is saved (win.cloud_key() gave the OpenRouter marker): anything that reaches the Comfy cloud stops here with a plain message."""
    import openrouter
    if openrouter.is_sentinel(key):
        raise CloudError(openrouter.NEED_COMFY)


def _upload(payload, progress):
    # http.client requests the next chunk only after sending the previous one.
    for start in range(0, len(payload), 256 * 1024):
        yield payload[start:start + 256 * 1024]
    progress("Upload complete. Waiting for the cloud result...")


def _post(key, model_id, body, progress=None, msg="", image_progress=False):
    _need_comfy(key)
    if progress and msg:
        progress(msg)
    body = {k: v for k, v in body.items() if k not in DROPPED.get(model_id, ())}
    data = None
    idem = uuid.uuid4().hex          # the same key on a retry, so a slow job is never charged twice
    for attempt in (0, 1, 2):
        payload = json.dumps(body).encode("utf-8")
        report = progress if image_progress else None
        if report:
            report("Uploading image request (%.2f MB), attempt %d..." % (len(payload)/1e6, attempt+1))
        req = urllib.request.Request(BASE + model_id, data=_upload(payload, report) if report else payload, method="POST",
                                     headers={"Content-Length": str(len(payload)), "X-API-Key": key, "Content-Type": "application/json", "Idempotency-Key": idem, "User-Agent": "MOT-Studio-Render"})
        try:
            with urllib.request.urlopen(req, timeout=(200 if attempt < 2 else 420)) as r:
                if report:
                    report("Cloud response received. Reading the result...")
                data = json.loads(r.read().decode("utf-8"))
                _add_credits(r.headers)
            break
        except urllib.error.HTTPError as ex:
            txt = ex.read().decode("utf-8", "replace")
            # the cloud names settings this model does not take: leave them out and try once more (and remember it)
            bad = [f.split(".")[0] for f, m, t in _problems(txt) if (t == "extra_forbidden" or "extra inputs" in m.lower() or "not permitted" in m.lower()) and f.split(".")[0] in body]
            if ex.code == 422 and bad and attempt == 0:
                DROPPED.setdefault(model_id, set()).update(bad)
                body = {k: v for k, v in body.items() if k not in bad}
                continue
            raise CloudError(_explain(ex.code, txt, ex.headers.get("X-Comfy-Error-Type", "")))
        except Exception as ex:
            if attempt < 2 and ("timed out" in str(ex).lower() or isinstance(ex, TimeoutError)):
                if progress:
                    progress("The cloud is slow - sending the job again (not charged twice)...")
                continue
            raise CloudError("Could not reach the Comfy cloud: %s" % ex)
    if isinstance(data, dict) and data.get("error"):
        e = data["error"]
        raise CloudError(str(e.get("message") if isinstance(e, dict) else e))
    return data


def _download(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "MOT-Studio-Render"}), timeout=120) as r:
        return r.read()


SVG = []                                                     # layered SVG text(s) that came with the last answer (see take_svg)


def take_svg():
    """The layered SVG(s) of the last picture request (and forgets them)."""
    out = list(SVG)
    del SVG[:]
    return out


def svg_png(svg, size=1600):
    """A picture of an SVG, so the layered result can be shown on the card."""
    try:
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
        from PySide6.QtGui import QColor, QImage, QPainter
        from PySide6.QtSvg import QSvgRenderer
        r = QSvgRenderer(QByteArray(svg.encode("utf-8")))
        if not r.isValid():
            return None
        sz = r.defaultSize()
        k = size / float(max(sz.width(), sz.height(), 1))
        im = QImage(max(1, int(sz.width() * k)), max(1, int(sz.height() * k)), QImage.Format.Format_ARGB32)
        im.fill(QColor(0, 0, 0, 0))
        p = QPainter(im)
        r.render(p)
        p.end()
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        im.save(buf, "PNG")
        return bytes(buf.data())
    except Exception:
        return None


def images_from(data):
    """All pictures (bytes) in a Router answer: OpenAI / Seedream style data[], Gemini inlineData, BFL result.sample, or any picture address."""
    out = []
    d = data
    if isinstance(d, dict) and isinstance(d.get("data"), list):
        for it in d["data"]:
            if isinstance(it, dict):
                if it.get("b64_json"):
                    out.append(base64.b64decode(it["b64_json"]))
                elif it.get("url"):
                    out.append(_download(it["url"]))
    if out:
        return out
    try:
        for p in d["candidates"][0]["content"]["parts"]:
            if isinstance(p.get("inlineData"), dict):
                out.append(base64.b64decode(p["inlineData"]["data"]))
            tc = p.get("toolCall") or p.get("functionCall")
            svg = ((tc or {}).get("args") or {}).get("svg_code") if isinstance(tc, dict) else None
            if svg:
                SVG.append(svg)                                           # the layered SVG of the SVG_LAYERING task
    except Exception:
        pass
    if not out and SVG:
        png = svg_png(SVG[-1])
        if png:
            return [png]
    if out:
        return out
    b = find_b64(d)
    if b:
        return [b]
    u = first_url(d, (".png", ".jpg", ".jpeg", ".webp"))
    return [_download(u)] if u else []


_CQ = {}


def _comfy_quote(key, model_id, body, tag):
    """USD that Comfy's Router quotes for this run, or None when it gives no firm figure. Kept for ten minutes per model and settings."""
    import time as _t
    import hashlib
    k = (model_id, tag, hashlib.sha256(json.dumps(body,sort_keys=True).encode()).digest())
    hit = _CQ.get(k)
    if hit and _t.time() - hit[0] < 600:
        return hit[1]
    usd = None
    try:
        _c, d, _h = _call(key, BASE + model_id + "/estimate", "POST", body)
        from render_pricing import comfy
        q = comfy(d, CREDITS_PER_USD)
        if q["source"] in ("free", "exact"):
            usd = q["usd"]
        elif q["source"] == "estimated":
            usd = q["hi"]
    except Exception:
        usd = None
    _CQ[k] = (_t.time(), usd)
    return usd


def comfy_is_cheaper(key, model_id, body, or_usd, tag):
    """True when both services can run this model, the setting is on, and Comfy quotes clearly less than OpenRouter."""
    import openrouter
    try:
        if or_usd is None or not openrouter.cheapest() or openrouter.is_sentinel(key) or not key:
            return False
        if str(model_id).startswith("openrouter/"):
            return False
        cu = _comfy_quote(key, model_id, body, tag)
        return cu is not None and cu < or_usd * 0.98
    except Exception:
        return False


def _comfy_twin(names_to_ids, name):
    """A model that runs on the Comfy credits and is the same one (or the nearest) as an OpenRouter-only model: {shown name: id} in, the shown name out, or None."""
    toks = lambda t: set(re.findall(r"[a-z0-9.]+", re.sub(r"\(openrouter\)", "", str(t).lower())))
    want = toks(name)
    best, bs = None, 0.0
    for n, i in names_to_ids.items():
        if str(i).startswith("openrouter/") or "(openrouter)" in n.lower():
            continue
        have = toks(n)
        sc = len(want & have) / float(len(want | have) or 1)
        if sc > bs:
            best, bs = n, sc
    return best if bs >= 0.5 else None


def _comfy_ready(key):
    import openrouter
    return bool(key) and not openrouter.is_sentinel(key)


def generate(key, model_id, prompt, images_png, seed, size, progress=None, opts=None):
    """Returns a list of PNG/JPEG bytes. Raises CloudError with a plain message."""
    if not (prompt or "").strip():
        raise CloudError("Write a prompt first: this model needs a description of what to make.")
    import openrouter
    where, oid = openrouter.route(model_id, opts, key)
    if where == "or":
        try:                                                    # both services can do it: the cheaper one at this moment
            tier = str((opts or {}).get("tier") or "")
            bd = image_body(model_id, prompt, images_png, seed, size, opts)
            if comfy_is_cheaper(key, model_id, bd, (openrouter.quote_image(oid, tier, len(images_png or [])) or {}).get("usd"), "%s|%s|%d" % (size, tier, len(images_png or []))):
                if progress:
                    progress("Comfy is cheaper for this one right now: using Comfy.")
                where = "comfy"
        except Exception:
            pass
    if where == "or":
        try:
            out = openrouter.generate(openrouter.key(), oid, prompt, images_png, seed, size, progress, opts)
            return fit_tier(out, opts, model_id)
        except openrouter.ORError as ex:
            if openrouter.can_fall_back(key, ex) and model_id.startswith("openrouter/"):
                from cloud_models import IMAGE_MODELS
                nm = next((n for n, v in IMAGE_MODELS.items() if v[0] == model_id), "")
                tw = _comfy_twin({n: v[0] for n, v in IMAGE_MODELS.items()}, nm) if nm else None
                if tw:
                    if progress:
                        progress("OpenRouter could not do this one (%s): using %s on your Comfy credits." % (str(ex)[:60], tw))
                    return generate(key, IMAGE_MODELS[tw][0], prompt, images_png, seed, size, progress, opts)
                raise CloudError(str(ex))
            if openrouter.can_fall_back(key, ex):
                if progress:
                    progress("OpenRouter could not do this one (%s): using Comfy instead..." % str(ex)[:80])       # Comfy has it
            else:
                raise CloudError(str(ex))
    elif where == "none":
        raise CloudError("Editable layers (SVG) and search grounding only run on Comfy. Add your Comfy API key under Cloud account, or untick them.")
    elif model_id.startswith("openrouter/"):
        if not openrouter.has_key() and _comfy_ready(key):             # no OpenRouter key: the same model on the Comfy credits, or the nearest one
            from cloud_models import IMAGE_MODELS
            nm = next((n for n, v in IMAGE_MODELS.items() if v[0] == model_id), "")
            tw = _comfy_twin({n: v[0] for n, v in IMAGE_MODELS.items()}, nm) if nm else None
            if tw:
                if progress:
                    progress("No OpenRouter key: using %s on your Comfy credits instead." % tw)
                return generate(key, IMAGE_MODELS[tw][0], prompt, images_png, seed, size, progress, opts)
            raise CloudError("This model only runs through OpenRouter and there is no OpenRouter key. Pick the same model without (OpenRouter) in its name to use your Comfy credits, or add an OpenRouter key under Cloud account.")
        raise CloudError("This model runs through OpenRouter: add your OpenRouter key under Cloud account (and keep 'Use OpenRouter first' ticked).")
    elif openrouter.is_sentinel(key):
        raise CloudError(openrouter.NEED_COMFY)
    body = image_body(model_id, prompt, images_png, seed, size, opts)
    try:
        data = _post(key, model_id, body, progress, image_progress=True)
    except CloudError as ex:
        if (opts or {}).get("tier") == "8K" and "banana" in model_id and "Stopped" not in str(ex):     # the 8K setting is new: if this model refuses it, 4K
            if progress:
                progress("This model refused 8K: making 4K instead...")
            body = image_body(model_id, prompt, images_png, seed, size, dict(opts, tier="4K"))
            data = _post(key, model_id, body, progress, image_progress=True)
            opts = dict(opts, tier="4K")
        else:
            raise
    out = images_from(data)
    if not out:
        raise CloudError("The cloud finished but sent no picture.")
    return fit_tier(out, opts, model_id)


def count_pics(body):
    """How many pictures a request carries, whatever shape the model wants them in."""
    if isinstance(body, dict) and "n_refs" in body:
        return body["n_refs"]
    if isinstance(body, dict):
        return sum(1 if isinstance(v, str) and len(v) > 40 and (v.startswith("data:image") or re.match(r"^(input_image(_\d+)?|image|data|bytesBase64Encoded)$", str(k)))
                   else sum(1 if isinstance(x, str) else count_pics(x) for x in v) if isinstance(v, list) and re.search(r"image|picture|reference", str(k)) else count_pics(v)
                   for k, v in body.items())
    if isinstance(body, list):
        return sum(count_pics(x) for x in body)
    return 0


def estimate(key, model_id, body, variant="", seconds=0, tier="", opts=None):
    """What a run would cost, without running it (the Router's /estimate; OpenRouter's own price list when the run goes through OpenRouter).
    Returns {'source', 'credits', 'usd', 'lo', 'hi', 'reason', 'provider'} or raises CloudError."""
    import openrouter
    if model_id in (UPSCALER, ASSISTANT, REMOVE_BG) and openrouter.has_key() and openrouter.prefer():
        return {"source": "unknown", "reason": "Billed by OpenRouter at its own price (see your OpenRouter activity page)."}
    import render_pricing
    opts = opts or {}
    vname = opts.get("video_name") or next((n for n, s in VIDEO_MODELS.items() if model_id in (s.get("id"),s.get("id_t2v"))),None)
    if vname:
        oid = openrouter.video_route(vname, VIDEO_MODELS.get(vname,{}).get("id",model_id), variant.split("|")[0], opts.get("refs",0), key)
    else:
        route, oid = openrouter.route(model_id,opts,key)
        if route != "or":
            oid = None
    if oid:
        if vname:
            parts = variant.split("|")
            usd = openrouter.quote_video(oid,parts[0],seconds,"snd" in parts,opts.get("images",0),opts.get("video",False),opts.get("ratio","16:9"),opts.get("refs",0))
            quote = {"usd":usd}
        else:
            quote = openrouter.quote_image(oid,tier,opts.get("n_pics",count_pics(body))) or {"usd":None}
            usd = quote["usd"]
        if not comfy_is_cheaper(key,model_id,body,usd,"%s|%s|%s"%(variant,seconds,tier)):
            if usd is None:
                rate = None if vname else openrouter.token_price(oid)
                note = ("OpenRouter · $%.4f per 1K output tokens · total varies" % (rate*1000)
                        if rate else "OpenRouter · total unavailable")
                return dict(source="unknown",provider="openrouter",reason=note)
            return dict(quote,source="catalog",provider="openrouter",credits=usd*CREDITS_PER_USD)
    if str(model_id).startswith("openrouter/") or openrouter.is_sentinel(key):
        return dict(source="unknown",provider="openrouter",reason="Provider unavailable")
    _c, data, _h = _call(key, BASE + model_id + "/estimate", "POST", body)
    return render_pricing.comfy(data, CREDITS_PER_USD)


UPSCALER = "freepik/ai-image-upscaler-precision-v2"
ASSISTANT = "vertexai/gemini-3.5-flash"


def upscale_body(png, scale=2, flavor="photo"):
    return {"image": base64.b64encode(png).decode(), "scale_factor": int(scale), "flavor": flavor}


def upscale(key, png, scale=2, flavor="photo", progress=None):
    """AI upscaler (OpenRouter first; otherwise Freepik Precision V2 through the Comfy Router). Returns the picture bytes."""
    import openrouter
    if openrouter.has_key() and openrouter.prefer():
        try:
            return openrouter.upscale(openrouter.key(), png, scale, flavor, progress)
        except openrouter.ORError as ex:
            if not openrouter.can_fall_back(key, ex):
                raise CloudError(str(ex))
            if progress:
                progress("OpenRouter could not upscale (%s): using Comfy instead..." % str(ex)[:80])
    elif openrouter.is_sentinel(key):
        raise CloudError(openrouter.NEED_COMFY)
    data = _post(key, UPSCALER, upscale_body(png, scale, flavor), progress, "Upscaling in the cloud...")
    d = data.get("data", data) if isinstance(data, dict) else {}
    urls = d.get("generated") or []
    if not urls:
        raise CloudError("The upscaler finished but sent no picture.")
    return _download(urls[0])


def assistant_body(instruction, text, images_png):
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
    return body


def assistant(key, instruction, text, images_png, progress=None):
    """Text out: writes or refines prompts, describes pictures (OpenRouter first; otherwise Gemini through the Comfy Router)."""
    import openrouter
    if openrouter.has_key() and openrouter.prefer():
        try:
            return openrouter.assistant(instruction, text, images_png, progress)
        except Exception as ex:
            if not openrouter.can_fall_back(key, ex):
                raise CloudError(str(ex))
            if progress:
                progress("OpenRouter could not answer (%s): using Comfy instead..." % str(ex)[:80])
    elif openrouter.is_sentinel(key):
        raise CloudError(openrouter.NEED_COMFY)
    body = assistant_body(instruction, text, images_png)
    data = _post(key, ASSISTANT, body, progress, "Asking the assistant...")
    d = data.get("data", data) if isinstance(data, dict) and "candidates" not in data else data
    try:
        return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"]).strip()
    except Exception:
        raise CloudError("The assistant sent no text.")


# ---------------------------------------------------------------- video (Seedance through the Comfy Router) and background removal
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
    _need_comfy(key)
    req = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode("utf-8"), method=method,
                                 headers={"X-API-Key": key, "Content-Type": "application/json", "Idempotency-Key": uuid.uuid4().hex, "User-Agent": "MOT-Studio-Render"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            payload = r.read()
            if (r.status==200 and "/requests/" in url and
                    (payload.startswith((b"RIFF", b"ID3", b"fLaC", b"OggS", b"glTF")) or
                     (len(payload)>1 and payload[0]==255 and payload[1]&224==224))):
                _add_credits(r.headers)
                return r.status,payload,r.headers
            raw = payload.decode("utf-8") or "{}"
            if r.status == 200:
                _add_credits(r.headers)
            return r.status, json.loads(raw), r.headers
    except urllib.error.HTTPError as ex:
        txt = ex.read().decode("utf-8", "replace")
        err = CloudError(_explain(ex.code, txt, ex.headers.get("X-Comfy-Error-Type", "")))
        err.raw, err.code = txt, ex.code
        raise err
    except Exception as ex:
        raise CloudError("Could not reach the Comfy cloud: %s" % ex)


def _refused_fields(err, body):
    """Settings the cloud says this model does not take (a 422 'extra inputs are not permitted')."""
    if getattr(err, "code", 0) != 422:
        return []
    return [f.split(".")[0] for f, m, t in _problems(getattr(err, "raw", "")) if (t == "extra_forbidden" or "extra inputs" in m.lower() or "not permitted" in m.lower()) and f.split(".")[0] in body]


def _queue(key, model_id, body, progress=None, stopped=None, wait_max=2400):
    """Queue mode: submit, then poll the response address (200 = finished, 202 = still running) and honour Retry-After. Long jobs like video use it."""
    from urllib.parse import urljoin
    converting = "draft_id" in body
    if not converting:
        body = {k: v for k, v in body.items() if k not in DROPPED.get(model_id, ())}
    try:
        code, sub, _h = _call(key, BASE + model_id + "/requests", "POST", body)
    except CloudError as ex:
        if converting:
            raise  # Never strip draft_id and retry as a new generation.
        bad = _refused_fields(ex, body)
        if not bad:
            raise
        DROPPED.setdefault(model_id, set()).update(bad)           # leave those settings out, and remember it for the next run
        code, sub, _h = _call(key, BASE + model_id + "/requests", "POST", {k: v for k, v in body.items() if k not in bad})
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


KLING_PREVIEW = "kling/kling-4.5-preview"


def kling_output(data):
    for task in data.get("data") or []:
        for item in task.get("outputs") or []:
            url = item.get("url") or item.get("watermark_url")
            if url and item.get("type", "video") == "video":
                return _download(url), item.get("id")
    raise CloudError("Kling returned no playable video.")


def kling_final(key, draft, progress, stopped):
    if not draft.get("id") or time.time() >= draft.get("created", 0) + 14 * 86400:
        raise CloudError("Select a Kling 4.5 draft less than 14 days old.")
    data = _queue(key, KLING_PREVIEW, {"draft_id": draft["id"]}, progress, stopped)
    return kling_output(data)[0]


def video_from(data):
    """(video bytes, last frame url) out of a Router answer; every provider puts the address somewhere else, Veo sends the bytes."""
    b = None
    try:
        b = base64.b64decode(data["response"]["videos"][0]["bytesBase64Encoded"])
    except Exception:
        pass
    url = first_url(data, (".mp4", ".mov", ".webm", ".m4v"))
    if b is None and not url:
        raise CloudError("The cloud finished but sent no video.")
    return (b if b is not None else _download(url)), _find(data, ("last_frame_url",))


def video(key, model_name, prompt, first=None, last=None, refs=None, duration=5, ratio="16:9", resolution="720p", progress=None, stopped=None, vids=None, auds=None, sound=False, draft_info=None):
    """Makes one video clip. first/last/refs are picture bytes. Returns (video bytes, last frame bytes or None)."""
    import openrouter
    spec = VIDEO_MODELS.get(model_name) or {}
    oid = openrouter.video_route(model_name, spec.get("id", ""), resolution, 0 if first else len(refs or []), key)
    if oid and spec.get("id") and not str(spec.get("id", "")).startswith("openrouter/"):
        try:                                                    # both services can do it: the cheaper one at this moment
            mid_, bd = video_body(model_name, prompt, first, last, refs or [], duration, ratio, resolution, vids or [], auds or [], sound)
            if comfy_is_cheaper(key, mid_, bd, openrouter.quote_video(oid, resolution, duration, sound, int(bool(first))+int(bool(last))+len(refs or []), bool(vids), ratio, 0 if first else len(refs or [])), "%s|%s|%s" % (resolution, duration, "ref" if refs else "frm")):
                if progress:
                    progress("Comfy is cheaper for this one right now: using Comfy.")
                oid = None
        except Exception:
            pass
    if oid:
        try:
            if progress:
                progress("Sending to OpenRouter...")
            vid = openrouter.video(openrouter.key(), oid, prompt, first, last, refs, duration, ratio, resolution, progress, stopped, vids, auds, sound)
            return vid, None
        except openrouter.ORError as ex:
            real = openrouter.can_fall_back(key, ex) and not str(spec.get("id", "")).startswith("openrouter/")
            if not real and str(spec.get("id", "")).startswith("openrouter/") and openrouter.can_fall_back(key, ex):
                tw = _comfy_twin({n: v.get("id", "") for n, v in VIDEO_MODELS.items()}, model_name)       # OpenRouter is out of credit or refused: the same model on the Comfy credits
                if tw:
                    if progress:
                        progress("OpenRouter could not do this one (%s): using %s on your Comfy credits." % (str(ex)[:60], tw))
                    return video(key, tw, prompt, first, last, refs, duration, ratio, resolution, progress, stopped, vids, auds, sound)
            if real:
                if progress:
                    progress("OpenRouter could not do this one (%s): using Comfy instead..." % str(ex)[:80])
            else:
                raise CloudError(str(ex))
    elif str(spec.get("id", "")).startswith("openrouter/"):
        if not openrouter.has_key() and _comfy_ready(key):             # no OpenRouter key: the same model on the Comfy credits, or the nearest one
            tw = _comfy_twin({n: v.get("id", "") for n, v in VIDEO_MODELS.items()}, model_name)
            if tw:
                if progress:
                    progress("No OpenRouter key: using %s on your Comfy credits instead." % tw)
                return video(key, tw, prompt, first, last, refs, duration, ratio, resolution, progress, stopped, vids, auds, sound)
            raise CloudError("This video model only runs through OpenRouter and there is no OpenRouter key. Pick a model without (OpenRouter) in its name (Seedance, Veo, Kling...) to use your Comfy credits, or add an OpenRouter key under Cloud account.")
        raise CloudError("This model runs through OpenRouter: add your OpenRouter key under Cloud account (and keep 'Use OpenRouter first' ticked).")
    elif openrouter.is_sentinel(key):
        raise CloudError(openrouter.NEED_COMFY)
    import link_host
    link_host.begin(key)
    try:
        mid, body = video_body(model_name, prompt, first, last, refs, duration, ratio, resolution, vids, auds, sound)
        try:
            data = _queue(key, mid, body, progress, stopped)
        except CloudError as ex:
            m = re.search(r"maximum string length is (\d+)", str(ex))
            mp = (VIDEO_MODELS.get(model_name) or {}).get("map")
            if not (m and mp):
                raise
            for role in ("first", "last", "refs_img"):            # the cloud told us the text limit of the picture fields: shrink the pictures to fit it and try again
                if mp.get(role):
                    mp[role]["cap"] = int(m.group(1))
            mid, body = video_body(model_name, prompt, first, last, refs, duration, ratio, resolution, vids, auds, sound)
            data = _queue(key, mid, body, progress, stopped)
    finally:
        link_host.end()
    if progress:
        progress("Downloading the video...")
    if mid == KLING_PREVIEW:
        vid, output_id = kling_output(data)
        if draft_info is not None and resolution == "480p" and output_id:
            draft_info.update(id=output_id, created=time.time(), duration=duration)
        return vid, None
    vid, lf = video_from(data)
    try:
        lastb = _download(lf) if lf else None
    except Exception:
        lastb = None
    return vid, lastb


def remove_bg_body(png):
    return {"image": base64.b64encode(png).decode()}


def remove_background(key, png, progress=None):
    """Cut-out with a transparent background (OpenRouter first; otherwise Bria through the Comfy Router). Returns PNG bytes."""
    import openrouter
    if openrouter.has_key() and openrouter.prefer():
        try:
            return openrouter.remove_background(openrouter.key(), png, progress)
        except openrouter.ORError as ex:
            if not openrouter.can_fall_back(key, ex):
                raise CloudError(str(ex))
            if progress:
                progress("OpenRouter could not do it (%s): using Comfy instead..." % str(ex)[:80])
    elif openrouter.is_sentinel(key):
        raise CloudError(openrouter.NEED_COMFY)
    data = _post(key, REMOVE_BG, remove_bg_body(png), progress, "Removing the background in the cloud...")
    url = _find(data, ("image_url",))
    if not url:
        raise CloudError("The cloud finished but sent no picture.")
    return _download(url)


def balance(key):
    """What is left on the account: {'usd', 'credits', 'prepaid_usd', 'plan_usd'} from the Comfy cloud billing report (amounts there are in cents)."""
    req = urllib.request.Request("https://cloud.comfy.org/api/billing/usage/timeseries?months=1&granularity=month", headers={"X-API-Key": key, "User-Agent": "MOT-Studio-Render"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            d = json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as ex:
        raise CloudError("Balance not available (%s)." % ex.code)
    except Exception as ex:
        raise CloudError("Could not reach the Comfy cloud: %s" % ex)
    b = ((d.get("summary") or {}).get("balance")) or None
    if not b:
        raise CloudError("The account did not report a balance.")
    usd = float(b.get("amount_micros", 0)) / 100.0
    return dict(usd=usd, credits=usd * CREDITS_PER_USD, prepaid_usd=float(b.get("prepaid_balance_micros", 0)) / 100.0, plan_usd=float(b.get("cloud_credit_balance_micros", 0)) / 100.0)


SWITCHX = "beeble/switchx"


def switchx_body(video_bytes, prompt, alpha_mode, res=720, alpha_png=None, ref_png=None):
    """Beeble SwitchX through the Comfy Router: the clip, what to say, and which part to keep or change.
    alpha_mode: auto (it finds and tracks the main subject), fill (the whole frame is redrawn), select (alpha_png is a picture of the first frame: white = keep)."""
    b64 = lambda b: base64.b64encode(b).decode("ascii")                  # noqa: E731
    body = {"alpha_mode": alpha_mode, "generation_type": "video", "max_resolution": int(res), "source_uri": "data:video/mp4;base64," + b64(video_bytes)}
    if prompt:
        body["prompt"] = prompt[:2000]
    if alpha_png and alpha_mode in ("select", "custom"):
        body["alpha_uri"] = "data:image/png;base64," + b64(alpha_png)
    if ref_png:
        body["reference_image_uri"] = "data:image/png;base64," + b64(ref_png)
    return body


def switchx_video(key, video_bytes, prompt, alpha_mode, res=720, alpha_png=None, ref_png=None, progress=None, stopped=None):
    """Edits a clip with Beeble SwitchX. Returns the new video's bytes."""
    data = _queue(key, SWITCHX, switchx_body(video_bytes, prompt, alpha_mode, res, alpha_png, ref_png), progress, stopped)
    out = data.get("output") if isinstance(data, dict) else None
    url = (out or {}).get("render") if isinstance(out, dict) else None
    url = url or first_url(data, (".mp4", ".mov", ".webm", ".m4v")) or _find(data, ("render",))
    if not url:
        err = data.get("error") if isinstance(data, dict) else ""
        raise CloudError("SwitchX finished but sent no video. %s" % (err or ""))
    if progress:
        progress("Downloading the video...")
    return _download(url)


def route_note(name):
    """One plain line saying where a model in the drop-down runs: OpenRouter, ComfyUI, or OpenRouter first with ComfyUI as the backup."""
    try:
        import openrouter
        have_or = openrouter.has_key()
        have_cf = bool(_comfy_key_hint())
        first = have_or and openrouter.prefer()
        if name in VIDEO_MODELS:
            sp = VIDEO_MODELS[name]
            if sp.get("fam") == "or" or str(sp.get("id", "")).startswith("openrouter/"):
                return "Runs on OpenRouter only."
            if first and openrouter.video_route(name, sp.get("id", "")):
                return "Runs on OpenRouter first" + (", ComfyUI if that fails." if have_cf else ".")
            return "Runs on ComfyUI only."
        mid = MODELS.get(name)
        if mid:
            if str(mid).startswith("openrouter/"):
                return "Runs on OpenRouter only."
            if first and openrouter.or_id_for(mid):
                return "Runs on OpenRouter first" + (", ComfyUI if that fails." if have_cf else ".")
            return "Runs on ComfyUI only."
    except Exception:
        pass
    return ""


def _comfy_key_hint():
    try:
        import mot_studio_render as M
        return M.secrets_store.unprotect(M.SETTINGS.get("key_enc", ""))
    except Exception:
        return ""
