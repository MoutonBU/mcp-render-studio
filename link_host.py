"""Picture links: some cloud models take pictures only as web links (or very short text). The program uploads the full-size picture to YOUR Comfy cloud
account (its own input storage), asks Comfy for the temporary signed link of that file, and gives the model that link. Nothing goes to any third party."""
import json
import threading
import urllib.error
import urllib.parse
import urllib.request
import uuid

BASE = "https://cloud.comfy.org"
_tl = threading.local()


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


def begin(key):
    _tl.key = key


def end():
    _tl.key = ""


def active():
    return bool(getattr(_tl, "key", ""))


def _multipart(name, data, fields, mime="image/png"):
    b = uuid.uuid4().hex
    out = b""
    for k, v in fields.items():
        out += ('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (b, k, v)).encode()
    out += ('--%s\r\nContent-Disposition: form-data; name="image"; filename="%s"\r\nContent-Type: %s\r\n\r\n' % (b, name, mime)).encode() + data + ("\r\n--%s--\r\n" % b).encode()
    return out, "multipart/form-data; boundary=" + b


def upload(data, base=None, ext="png", mime="image/png"):
    """Uploads the picture to the Comfy cloud and returns a temporary web address for it."""
    base = base or BASE
    key = getattr(_tl, "key", "")
    name = uuid.uuid4().hex + "." + ext
    body, ctype = _multipart(name, data, {"type": "input", "overwrite": "true"}, mime)
    req = urllib.request.Request(base + "/api/upload/image", data=body, method="POST", headers={"X-API-Key": key, "Content-Type": ctype, "User-Agent": "MOT-Studio-Render"})
    with urllib.request.urlopen(req, timeout=120) as r:
        j = json.loads(r.read().decode("utf-8"))
    fn = j.get("name") or name
    q = urllib.parse.urlencode({"filename": fn, "subfolder": j.get("subfolder", ""), "type": j.get("type", "input")})
    op = urllib.request.build_opener(_NoRedirect)
    try:
        r = op.open(urllib.request.Request(base + "/api/view?" + q, headers={"X-API-Key": key, "User-Agent": "MOT-Studio-Render"}), timeout=60)
        r.read()
    except urllib.error.HTTPError as ex:
        loc = ex.headers.get("Location")
        if ex.code in (301, 302, 303, 307, 308) and loc:
            return loc
        raise
    raise RuntimeError("The Comfy cloud gave no web link for the picture.")
