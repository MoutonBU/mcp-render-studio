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


def video_rate(spec, resolution, seconds, sound=False, images=0, video=False, ratio="16:9"):
    """Return USD for a supported rate, never substitute the cheapest unmatched SKU."""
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
    if seconds > 10 and any(k.startswith("long_") for k in sk):
        return None
    if images and any(k.startswith("reference_duration_") for k in sk):
        return None
    for prefix, scale in (("duration_seconds_"+audio,1), ("duration_seconds",1),
                          ("cents_per_second_output",100), ("cents_per_video_output_second",100)):
        for key in (prefix+"_"+res, prefix):
            if key not in sk:
                continue
            try:
                total = amount(sk[key])*seconds/scale
                if images:
                    total += images*amount(sk.get("cents_per_image_input",0))/100
                    total += images*amount(sk.get("reference_images",sk.get("reference_input_images",0)))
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
