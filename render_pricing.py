"""Quote math shared by the workspace, Render and the provider selector."""
import math


def amount(value):
    n = float(value)
    if not math.isfinite(n) or n < 0:
        raise ValueError("Invalid price")
    return n


def comfy(data, rate):
    source = data.get("source")
    try:
        if source == "free":
            return dict(source=source, usd=0., credits=0.)
        if source == "exact":
            credits = amount(data["credits"]) if data.get("credits") is not None else amount(data["amount"])*rate
            usd = amount(data["amount"]) if data.get("amount") is not None else credits/rate
            return dict(source=source, usd=usd, credits=credits)
        if source == "estimated":
            lo, hi = amount(data["min_amount"]), amount(data["max_amount"])
            if hi >= lo:
                return dict(source=source, lo=lo, hi=hi, usd=(lo+hi)/2, credits=hi*rate)
    except (ValueError, TypeError, KeyError, OverflowError):
        pass
    return dict(source="unknown", reason=data.get("reason") or "No reliable provider quote")


_TIER = {"512": .5, "768": .75, "0.5k": .5, "0.75k": .75, "1k": 1, "1.5k": 1.5, "2k": 2, "2.5k": 2.5, "3.5k": 3.5, "4k": 4, "8k": 8}
# Output tokens of one picture, for the models that charge per token. Google publishes them per size; OpenAI's are those of a 1024 x 1024 picture at low, medium and high.
_GOOGLE = {"1k": 1120, "2k": 1680, "4k": 3780, "8k": 11340}
IMAGE_TOKENS = {
    "google/gemini-nano-banana-3": _GOOGLE, "google/gemini-nano-banana-2.1": _GOOGLE,
    "google/gemini-3.1-flash-lite-image": {"1k": 1120}, "google/gemini-3.1-flash-image": {"512": 747, "1k": 1120, "2k": 1680, "4k": 2520},
    "google/gemini-3-pro-image": {"1k": 1120, "2k": 1120, "4k": 2000}, "google/gemini-2.5-flash-image": {"": 1290},
}
GPT_TOKENS = {"gpt-image-2.6": (823, 1449, 1756), "gpt-image-2.5": (439, 439, 439), "gpt-image-2": (196, 1756, 7024)}


def _variant(rows, res, refs):
    """The price row that belongs to a size: its own row, else the nearest smaller one. None when nothing fits."""
    if refs and "style_references" in rows:
        return rows["style_references"]
    want = _TIER.get(res, 0)
    if "high_resolution" in rows:                           # Seedream: one price up to about 2.6 MP, more above it, and again more above 4.6 MP
        if want > 2 and "ultra_high_resolution" in rows:
            return rows["ultra_high_resolution"]
        return rows["high_resolution"] if want >= 2 else rows.get("")
    if res in rows:
        return rows[res]
    below = [(v, rows[k]) for k, v in _TIER.items() if k in rows and v <= want]
    return max(below)[1] if below else rows.get("")


def image_rate(or_id, pricing, res="", refs=0, quality=""):
    """(usual, lowest, highest) USD for one picture from one provider's price rows, or None when they do not say enough.
    res: the size asked for ('2K'), refs: how many pictures go along, quality: the quality setting sent, if any."""
    res, out, inp = str(res or "").lower(), {}, {}
    try:
        for p in pricing or []:
            to = out if p.get("billable") == "output_image" else inp if p.get("billable") in ("input_image", "input_reference") else None
            if to is not None and p.get("unit") != "request" or p.get("billable") == "input_reference":
                to.setdefault((p["billable"], p["unit"]), {})[str(p.get("variant") or "").lower()] = amount(p["cost_usd"])
        made = []                                           # usual, lowest, highest for the picture itself
        rows = out.get(("output_image", "image"))
        if rows:
            marks = [q for q in ("low", "medium", "high") if any(k.startswith(q + "_") and k != "high_resolution" and _TIER.get(k[len(q) + 1:]) for k in rows)]
            if marks:                                       # a price per quality and size
                per = {q: _variant({k[len(q) + 1:]: v for k, v in rows.items() if k.startswith(q + "_")}, res, 0) for q in marks}
                vals = [per[quality]] if per.get(quality) is not None else [v for v in per.values() if v is not None]
                if not vals:
                    return None
                made = [vals[-1], min(vals), max(vals)]
            else:
                v = _variant(rows, res, refs)
                if v is None:
                    return None
                made = [v, v, v]
        mp = out.get(("output_image", "megapixel"), {}).get("")
        if mp is not None:                                  # no size is sent to these, so they make about one megapixel
            made = [x + mp for x in (made or [0., 0., 0.])]
        tok = out.get(("output_image", "token"), {}).get("")
        if tok is not None and not made:
            table = IMAGE_TOKENS.get(or_id)
            gpt = next((v for k, v in GPT_TOKENS.items() if or_id.split("/")[-1].startswith(k)), None)
            if table:
                n = table.get(res) or table.get("") or table["1k"]
                made = [n * tok] * 3
                if or_id.endswith("nano-banana-3"):
                    made[2] += .0124                        # it may think first: at most this much more
            elif gpt:
                lo, mid, hi = (x * tok for x in gpt)
                made = [mid, lo, hi]
            elif "minimax-h3-image" in or_id:               # MiniMax bills every size under 2K as 2K; the prompt and the pictures are tokens as well
                n = (16384 if _TIER.get(res, 2) >= 4 else 4096) * tok
                made = [n + .005, n + .002, n + .0115]
            else:
                return None
        if not made:
            return None
        for (kind, unit), rows in inp.items():
            if not refs:
                break
            c = _variant(rows, res, 0)
            if c is None:
                continue
            if kind == "input_reference":                   # a style set, charged once; per picture only when used as a repair sheet, so that is the upper end
                add = (c, c, c) if unit == "request" else (0., 0., c * refs)
            elif unit == "image":
                add = (c * refs,) * 3
            elif unit == "megapixel":
                add = (c * refs, c * refs, c * min(4 * refs, 8))
            elif "minimax-h3-image" in or_id:
                add = (4096 * c * refs, 2050 * c * refs, 8194 * c * refs)
            elif "gpt-image" in or_id:
                add = (1280 * c * refs, 1020 * c * refs, 1540 * c * refs)
            else:
                add = (560 * c * refs,) * 3
            made = [a + b for a, b in zip(made, add)]
        if refs and mp is not None and or_id.startswith("black-forest-labs/flux.2-") and not inp:
            c = {"black-forest-labs/flux.2-pro": .015, "black-forest-labs/flux.2-max": .03}.get(or_id, 0.)      # only their own price page mentions this
            made = [a + b for a, b in zip(made, (c * refs, c * refs, c * min(4 * refs, 8)))]
        return tuple(amount(x) for x in made)
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def video_rate(spec, resolution, seconds, sound=False, images=0, video=False, ratio="16:9", refs=0):
    """Return USD for a supported rate, never substitute the cheapest unmatched SKU. images: every picture sent, refs: those of them that are loose references."""
    sk = spec.get("pricing_skus") or {}
    supported = spec.get("supported_durations") or []
    if not seconds or seconds <= 0 or video:
        return None  # input video length and continuation pricing vary
    if supported:
        seconds = min(supported, key=lambda d: abs(d-seconds))
    res = str(resolution).lower()
    if spec.get("supported_resolutions") and res not in [x.lower() for x in spec["supported_resolutions"]]:
        return None
    # OpenRouter Seedance video tokens = output pixels × 24 fps × seconds / 1024.
    # Use the nominal dimensions for the aspect ratio, since encoders round to blocks.
    if "video_tokens" in sk:
        short = {"480p":480,"720p":720,"1080p":1080,"4k":2160}.get(res)
        if not short:
            return None
        try:
            a,b = [amount(v) for v in str(ratio).split(":")]
            pixels = short*short*max(a,b)/min(a,b)
            audio_suffix = "_with_audio" if sound else "_without_audio"
            keys = ("video_tokens_"+res+audio_suffix,"video_tokens_"+res,"video_tokens"+audio_suffix,"video_tokens")
            rate = next(amount(sk[k]) for k in keys if k in sk)
            return amount(rate*pixels*24*seconds/1024)
        except (ValueError,TypeError,ZeroDivisionError,OverflowError):
            return None
    audio = "with_audio" if sound and spec.get("generate_audio", True) else "without_audio"
    if audio == "without_audio" and not any("without_audio" in k for k in sk):
        audio = "with_audio"                                # this model has one price, sound or not
    long_ = "long_" if seconds > 10 and any(k.startswith("long_") for k in sk) else ""
    ref_ = "reference_" if refs and any(k.startswith("reference_duration_") for k in sk) else ""
    part = "reference" if refs and any(k.startswith("cents_per_second_reference_") for k in sk) else "output"
    for prefix, scale in ((long_+ref_+"duration_seconds_"+audio,1), (long_+ref_+"duration_seconds",1), ("video_output_seconds",1),
                          ("cents_per_second_"+part+"_high",100),          # low / high quality: high is what we ask for
                          ("cents_per_second_output",100), ("cents_per_video_output_second",100)):
        for key in (prefix+"_"+res, prefix):
            if key not in sk:
                continue
            try:
                total = amount(sk[key])*seconds/scale
                if images:
                    total += images*amount(sk.get("cents_per_image_input",0))/100
                if refs:
                    total += refs*amount(sk.get("reference_input_images",0))
                    total += max(0,refs-5)*amount(sk.get("reference_images",0))      # MiniMax H3: the first five are free
                return max(total, amount(sk.get("minimum_cents_per_generation",0))/100)
            except (TypeError, ValueError, OverflowError):
                return None
    return None


def describe(result, count=1):
    if not result or result.get("source") == "unknown":
        if result and result.get("provider")=="openrouter":
            return result.get("reason") or "OpenRouter · total unavailable"
        return "Estimate unavailable"
    if result.get("provider") == "openrouter":
        if result.get("last"):
            return "OpenRouter · $%.4f last time" % (result["usd"]*count)
        lo,hi = result.get("lo"),result.get("hi")
        if lo is not None and hi is not None and hi > lo*1.02:
            return "OpenRouter · about $%.4f (%.4f–%.4f)" % (result["usd"]*count,lo*count,hi*count)
        return "OpenRouter · about $%.4f" % (result["usd"]*count)
    if result["source"] == "estimated":
        from cloud_client import CREDITS_PER_USD
        lo,hi = result["lo"]*count,result["hi"]*count
        return "Comfy · %.2f–%.2f cr · $%.4f–$%.4f" % (lo*CREDITS_PER_USD,hi*CREDITS_PER_USD,lo,hi)
    return "Comfy · %.2f cr · $%.4f" % (result["credits"]*count,result["usd"]*count)


def batch(key, mid, body, count, variant, seconds, opts):
    """Keep each provider's units separate, including a different final edit tier."""
    import cloud_client as cloud
    opts = dict(opts)
    final = opts.pop("final_tier", None)
    size = opts.pop("estimate_size", None)
    first = cloud.estimate(key, mid, body, variant, seconds, opts.get("tier",""), opts)
    parts = [(first,count)]
    if final:
        from node_media import tiny_png
        opts.update(tier=final,up=True)
        last = cloud.image_body(mid,"x",[tiny_png()],1,size,opts)
        parts.append((cloud.estimate(key,mid,last,tier=final,opts=opts),1))
    result = dict(first)
    result["text"] = " + ".join(("%d× · " % n if n>1 else "") + describe(q,n) for q,n in parts)
    if any(q["source"] == "unknown" for q,n in parts):
        result.update(source="unknown",provider="unavailable")
        return result
    result["comfy"] = sum(q["credits"]*n for q,n in parts if q.get("provider")!="openrouter")
    result["router"] = sum(q["usd"]*n for q,n in parts if q.get("provider")=="openrouter")
    result["range"] = any(q["source"]=="estimated" for q,n in parts)
    return result
