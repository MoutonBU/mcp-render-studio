"""Cloud writing models (Claude, OpenAI, Gemini) as a second choice next to the local assistant. The same call the local assistant uses:
chat(key, system, user, ...) where key is 'cloud:anthropic', 'cloud:openai' or 'cloud:gemini'. Standard library only.
Words (and pictures, when a card sends them) leave this computer and go to the company you pick. The key is stored encrypted for this Windows user."""
import base64
import json
import urllib.error
import urllib.request

PROVIDERS = {
    "anthropic": {"label": "Claude (Anthropic)", "model": "claude-sonnet-5-5", "models": ("claude-sonnet-5-5", "claude-haiku-5-5", "claude-opus-5-5"),
                  "url": "https://console.anthropic.com/settings/keys", "short": "Claude"},
    "openai": {"label": "ChatGPT (OpenAI)", "model": "gpt-6.1-sol", "models": ("gpt-6.1-sol", "gpt-5.5", "gpt-5.4-mini"),
               "url": "https://platform.openai.com/api-keys", "short": "OpenAI"},
    "gemini": {"label": "Gemini (Google)", "model": "gemini-2.5-flash", "models": ("gemini-2.5-flash", "gemini-2.5-pro", "gemini-3.5-flash"),
               "url": "https://aistudio.google.com/apikey", "short": "Gemini"},
}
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


def api_key(provider):
    import secrets_store
    t = (_store().get(provider) or {}).get("key_enc", "")
    return (secrets_store.unprotect(t) if secrets_store.available() else t) if t else ""


def set_api_key(provider, key):
    import secrets_store
    key = (key or "").strip()
    d = _store().setdefault(provider, {})
    d["key_enc"] = (secrets_store.protect(key) if secrets_store.available() else key) if key else ""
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


def chat(key, system, user, max_tokens=500, temperature=0.7, progress=None, images=None):
    """One question, one answer. images: JPEG bytes the model should look at."""
    prov = provider_of(key)
    k = api_key(prov)
    who = PROVIDERS[prov]["short"]
    if not k:
        raise RuntimeError("Add your %s key first (Models > Voice and assistant)." % who)
    model = model_of(prov)
    images = images or []
    if progress:
        progress("Asking %s..." % who)
    if prov == "anthropic":
        content = [{"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": _b64(b)}} for b in images] + [{"type": "text", "text": user}]
        d = _post("https://api.anthropic.com/v1/messages", {"x-api-key": k, "anthropic-version": "2023-06-01"},
                  {"model": model, "max_tokens": max_tokens, "temperature": min(1.0, temperature), "system": system, "messages": [{"role": "user", "content": content}]}, who)
        return "".join(b.get("text", "") for b in d.get("content", []) if b.get("type") == "text").strip()
    if prov == "openai":
        content = user if not images else [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + _b64(b)}} for b in images] + [{"type": "text", "text": user}]
        d = _post("https://api.openai.com/v1/chat/completions", {"Authorization": "Bearer " + k},
                  {"model": model, "max_completion_tokens": max(1500, max_tokens * 4), "messages": [{"role": "system", "content": system}, {"role": "user", "content": content}]}, who)     # thinking models spend some of the budget on thinking
        return (d["choices"][0]["message"].get("content") or "").strip()
    parts = [{"inline_data": {"mime_type": "image/jpeg", "data": _b64(b)}} for b in images] + [{"text": user}]
    d = _post("https://generativelanguage.googleapis.com/v1beta/models/%s:generateContent" % model, {"x-goog-api-key": k},
              {"systemInstruction": {"parts": [{"text": system}]}, "contents": [{"role": "user", "parts": parts}],
               "generationConfig": {"maxOutputTokens": max(1500, max_tokens * 4), "temperature": temperature}}, who)
    try:
        return "".join(p.get("text", "") for p in d["candidates"][0]["content"]["parts"]).strip()
    except (KeyError, IndexError):
        raise RuntimeError("%s sent no answer (it may have blocked the request)." % who)


def test(key):
    """A tiny request that shows whether the key and the model name work. Returns the reply text."""
    return chat(key, "Reply with the single word: ready", "Say it.", max_tokens=20, temperature=0.0)
