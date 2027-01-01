"""Cloud writing models (Claude, OpenAI, Gemini) as a second choice next to the local assistant. The same call the local assistant uses:
chat(key, system, user, ...) where key is 'cloud:anthropic', 'cloud:openai' or 'cloud:gemini'. Standard library only.
Words (and pictures, when a card sends them) leave this computer and go to the company you pick. The key is stored encrypted for this Windows user."""
import base64
import json
import urllib.error
import urllib.request

PROVIDERS = {
    "anthropic": {"label": "Claude (Anthropic)", "model": "claude-haiku-5-5", "models": ("claude-haiku-5-5", "claude-sonnet-5-5", "claude-sonnet-5-6", "claude-opus-5-6", "claude-opus-5-5"),
                  "url": "https://console.anthropic.com/settings/keys", "short": "Claude"},
    "openai": {"label": "ChatGPT (OpenAI)", "model": "gpt-6.1-sol", "models": ("gpt-6.1-sol", "gpt-5.5", "gpt-5.4-mini"),
               "url": "https://platform.openai.com/api-keys", "short": "OpenAI"},
    "gemini": {"label": "Gemini (Google)", "model": "gemini-2.5-flash", "models": ("gemini-2.5-flash", "gemini-2.5-pro", "gemini-3.5-flash", "gemini-3.8-flash", "gemini-4-neon"),
               "url": "https://aistudio.google.com/apikey", "short": "Gemini"},
    "openrouter": {"label": "OpenRouter (one key: Claude, ChatGPT, Gemini and more)", "model": "anthropic/claude-sonnet-5.5", "short": "OpenRouter",
                   "models": ("anthropic/claude-sonnet-5.5", "anthropic/claude-haiku-5.5", "anthropic/claude-sonnet-5.6", "anthropic/claude-opus-5.6", "anthropic/claude-opus-5.5", "openai/gpt-6.3-astra", "openai/gpt-6.2-sol", "google/gemini-3.8-flash", "google/gemini-4-neon"),
                   "url": "https://openrouter.ai/settings/keys"},
    "comfy": {"label": "Comfy credits (one key: Claude, ChatGPT, Gemini)", "model": "anthropic/claude-sonnet-5-5", "short": "Comfy",
              "models": ("anthropic/claude-sonnet-5-5", "anthropic/claude-sonnet-5-6", "anthropic/claude-opus-5-6", "anthropic/claude-sonnet-5", "openai/gpt-6.2-sol", "vertexai/gemini-3.8-flash", "openai/gpt-6-sol", "openai/gpt-6-luna", "vertexai/gemini-3.5-flash", "vertexai/gemini-3.1-pro-preview"),
              "url": "https://platform.comfy.org/profile/api-keys"},
}
EFFORTS = (("Medium", "medium"), ("Low (fast, cheapest)", "low"), ("High (thinks longer, costs more)", "high"), ("Provider's own default", ""))
PREFIX = "cloud:"


def is_cloud(key):
    return str(key or "").startswith(PREFIX)


def provider_of(key):
    p = str(key or "")[len(PREFIX):]
    return p if p in PROVIDERS else "anthropic"


def _store():
    import mot_studio_render as M
    return M.SETTINGS.setdefault("cloud_llm", {})


def _save():
    import mot_studio_render as M
    M.save_settings()


def _settings():
    import mot_studio_render as M
    return M.SETTINGS


def api_key(provider):
    import secrets_store
    t = _settings().get("key_enc", "") if provider == "comfy" else (_store().get(provider) or {}).get("key_enc", "")     # Comfy: the same key as the cloud image and video models
    return (secrets_store.unprotect(t) if secrets_store.available() else t) if t else ""


def set_api_key(provider, key):
    import secrets_store
    key = (key or "").strip()
    tok = (secrets_store.protect(key) if secrets_store.available() else key) if key else ""
    if provider == "comfy":
        _settings()["key_enc"] = tok
    else:
        _store().setdefault(provider, {})["key_enc"] = tok
    _save()


def effort_of(provider):
    d = _store().get(provider) or {}
    return d["effort"] if "effort" in d else ("medium" if provider == "comfy" else "")


def set_effort(provider, effort):
    _store().setdefault(provider, {})["effort"] = effort or ""
    _save()


def model_of(provider):
    return (_store().get(provider) or {}).get("model") or PROVIDERS[provider]["model"]


def set_model(provider, model):
    _store().setdefault(provider, {})["model"] = (model or "").strip() or PROVIDERS[provider]["model"]
    _save()


def has_key(key):
    return bool(api_key(provider_of(key)))


def label(key):
    return PROVIDERS[provider_of(key)]["label"]


def _post(url, headers, body, who):
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"), headers=dict({"Content-Type": "application/json"}, **headers))
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as ex:
        detail = ""
        try:
            d = json.loads(ex.read().decode("utf-8"))
            e = d.get("error", d)
            detail = (e.get("message") if isinstance(e, dict) else str(e)) or ""
        except Exception:
            pass
        code = ex.code
        if code in (401, 403):
            msg = "%s did not accept the key. Check it under Models > Voice and assistant." % who
        elif code == 404:
            msg = "%s does not know that model name. Check the model name under Models > Voice and assistant. %s" % (who, detail)
        elif code == 402 or "credit" in detail.lower() or "billing" in detail.lower() or "quota" in detail.lower():
            msg = "Your %s account has no credit or quota left. Add credit with %s, then try again. %s" % (who, who, detail)
        elif code == 429:
            msg = "%s is busy or the rate limit was reached. Wait a minute and try again." % who
        elif code >= 500:
            msg = "%s had a problem on its side. Try again in a moment." % who
        else:
            msg = "%s refused the request: %s" % (who, detail or "no details")
        raise RuntimeError(msg.strip())
    except (urllib.error.URLError, TimeoutError, OSError) as ex:
        raise RuntimeError("Could not reach %s. Check your internet connection and try again. (%s)" % (who, getattr(ex, "reason", ex)))


def _b64(b):
    return base64.b64encode(b).decode("ascii")


def _mime(b):
    return "image/png" if bytes(b[:4]) == b"\x89PNG" else "image/jpeg"


MODEL_LABELS = {"anthropic/claude-sonnet-5-5": "Claude Sonnet 5.5", "anthropic/claude-sonnet-5-6": "Claude Sonnet 5.6", "anthropic/claude-opus-5-6": "Claude Opus 5.6 (costs more)",
                "openai/gpt-6.2-sol": "ChatGPT GPT-6.2 Sol", "vertexai/gemini-3.8-flash": "Gemini 3.8 Flash", "anthropic/claude-sonnet-5": "Claude Sonnet 5", "openai/gpt-6-sol": "ChatGPT GPT-6 Sol",
                "openai/gpt-6-luna": "ChatGPT GPT-6 Luna (cheaper)", "vertexai/gemini-3.5-flash": "Gemini 3.5 Flash (fast, cheap)", "vertexai/gemini-3.1-pro-preview": "Gemini 3.1 Pro"}


def _clean(t):
    return (t or "").strip()


def chat(key, system, user, max_tokens=500, temperature=0.7, progress=None, images=None):
    """One question, one answer. images: JPEG bytes the model should look at. The thinking level (low, medium, high) is sent when the provider takes it;
    if it refuses it, the same question is asked once more without it."""
    prov = provider_of(key)
    if prov == "comfy" and not api_key("comfy") and api_key("openrouter"):
        prov = "openrouter"                           # only an OpenRouter key is saved: it does the writing
    elif prov == "comfy" and api_key("openrouter"):
        try:
            import openrouter
            if openrouter.prefer():
                prov = "openrouter"                   # both keys: OpenRouter first
        except Exception:
            pass
    who = PROVIDERS[prov]["short"]
    k = api_key(prov)
    if not k:
        raise RuntimeError("Add your %s key first (Models > Voice and assistant)." % ("Comfy" if prov == "comfy" else who))
    if progress:
        progress("Asking %s..." % who)
    eff = effort_of(prov)
    try:
        return _ask(prov, k, system, user, max_tokens, temperature, images or [], eff, who)
    except RuntimeError as ex:
        low = str(ex).lower()
        if eff and any(w in low for w in ("effort", "reasoning", "thinking", "output_config", "rejected", "refused", "invalid", "unknown field")) \
                and not any(w in low for w in ("did not accept", "credit", "quota", "busy", "could not reach", "stopped")):
            return _ask(prov, k, system, user, max_tokens, temperature, images or [], "", who)
        raise


def _ask(prov, k, system, user, max_tokens, temperature, images, eff, who):
    model = model_of(prov)
    if prov == "comfy":
        return _ask_comfy(k, model, system, user, max_tokens, temperature, images, eff)
    if prov == "openrouter":
        content = user if not images else [{"type": "image_url", "image_url": {"url": "data:" + _mime(b) + ";base64," + _b64(b)}} for b in images] + [{"type": "text", "text": user}]
        body = {"model": model, "max_tokens": max(1500, max_tokens * 4), "temperature": temperature, "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}]}
        if eff:
            body["reasoning"] = {"effort": eff}
        d = _post("https://openrouter.ai/api/v1/chat/completions", {"Authorization": "Bearer " + k, "X-Title": "MOT Studio Render"}, body, who)
        try:
            return _clean(d["choices"][0]["message"].get("content"))
        except (KeyError, IndexError, TypeError):
            raise RuntimeError("OpenRouter sent no answer. %s" % str((d.get("error") or {}).get("message", ""))[:200])
    if prov == "anthropic":
        content = [{"type": "image", "source": {"type": "base64", "media_type": _mime(b), "data": _b64(b)}} for b in images] + [{"type": "text", "text": user}]
        body = {"model": model, "max_tokens": max_tokens + (2000 if eff else 0), "system": system, "messages": [{"role": "user", "content": content}]}
        if eff:
            body["output_config"] = {"effort": eff}
        else:
            body["temperature"] = min(1.0, temperature)
        d = _post("https://api.anthropic.com/v1/messages", {"x-api-key": k, "anthropic-version": "2023-06-01"}, body, who)
        return _clean("".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text"))
    if prov == "openai":
        content = user if not images else [{"type": "image_url", "image_url": {"url": "data:" + _mime(b) + ";base64," + _b64(b)}} for b in images] + [{"type": "text", "text": user}]
        body = {"model": model, "max_completion_tokens": max(1500, max_tokens * 4), "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}]}
        if eff:
            body["reasoning_effort"] = eff
        d = _post("https://api.openai.com/v1/chat/completions", {"Authorization": "Bearer " + k}, body, who)     # thinking models spend some of the budget on thinking
        return _clean(d["choices"][0]["message"].get("content"))
    parts = [{"inline_data": {"mime_type": _mime(b), "data": _b64(b)}} for b in images] + [{"text": user}]
    cfg = {"maxOutputTokens": max(1500, max_tokens * 4), "temperature": temperature}
    if eff:
        cfg["thinkingConfig"] = {"thinkingLevel": eff}
    d = _post("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % model, {"x-goog-api-key": k},
              {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": parts}], "generationConfig": cfg}, who)
    return _gemini_text(d, who)


def _gemini_text(d, who):
    d = d.get("data", d) if isinstance(d, dict) and "candidates" not in d else d
    try:
        txt = _clean("".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"]))
    except (KeyError, IndexError, TypeError):
        raise RuntimeError("%s sent no answer (it may have blocked the request)." % who)
    if not txt:
        raise RuntimeError("%s used up its room thinking and wrote nothing. Set Thinking to Low and try again." % who)
    return txt


def comfy_body(model, system, user, max_tokens, temperature, images, eff):
    """The request body for one Comfy Router text model; the id says whose format it is."""
    if model.startswith("anthropic/"):
        content = [{"type": "image", "source": {"type": "base64", "media_type": _mime(b), "data": _b64(b)}} for b in images] + [{"type": "text", "text": user}]
        body = {"max_tokens": max_tokens + (2000 if eff else 0), "system": system, "messages": [{"role": "user", "content": content}]}
        if eff:
            body["output_config"] = {"effort": eff}
        return body
    if model.startswith("openai/"):
        inp = user if not images else [{"role": "user", "content": [{"type": "input_image", "image_url": "data:" + _mime(b) + ";base64," + _b64(b)} for b in images] + [{"type": "input_text", "text": user}]}]
        body = {"input": inp, "instructions": system, "max_output_tokens": max(2000, max_tokens * 4)}
        if eff:
            body["reasoning"] = {"effort": eff}
        return body
    parts = [{"inlineData": {"mimeType": _mime(b), "data": _b64(b)}} for b in images] + [{"text": user}]
    cfg = {"maxOutputTokens": max(4000, max_tokens * 4), "temperature": temperature}
    if eff:
        cfg["thinkingConfig"] = {"thinkingLevel": eff}
    return {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": parts}], "generationConfig": cfg}


def parse_comfy(model, d):
    """The text out of a Router answer."""
    if model.startswith("anthropic/"):
        d = d.get("data", d) if isinstance(d, dict) and "content" not in d else d
        return _clean("".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text"))
    if model.startswith("openai/"):
        d = d.get("data", d) if isinstance(d, dict) and "output" not in d and "output_text" not in d else d
        if d.get("output_text"):
            return _clean(d["output_text"])
        return _clean("".join(c.get("text", "") for o in d.get("output", []) if o.get("type") == "message" for c in o.get("content", []) if c.get("type") == "output_text"))
    return _gemini_text(d, "Gemini")


def _ask_comfy(k, model, system, user, max_tokens, temperature, images, eff):
    """The Comfy Router: one Comfy key and Comfy credits for Claude, ChatGPT and Gemini."""
    import cloud_client
    try:
        d = cloud_client._post(k, model, comfy_body(model, system, user, max_tokens, temperature, images, eff))
        return parse_comfy(model, d)
    except cloud_client.CloudError as ex:
        raise RuntimeError(str(ex))


def test(key):
    """A tiny request that shows whether the key and the model name work. Returns the reply text."""
    return chat(key, "Reply with the single word: ready", "Say it.", max_tokens=20, temperature=0.0)
