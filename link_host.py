"""Picture links: some cloud models take pictures only as web links (or very short text). When you set up a place on your own web space,
the program uploads the picture there for the length of one run, gives the model the link, and deletes the file afterwards."""
import ftplib
import io
import os
import threading
import urllib.request
import uuid

import secrets_store

_tl = threading.local()


def _cfg():
    import mot_studio_render as M
    return M.SETTINGS.get("link_host") or {}


def configured():
    c = _cfg()
    return bool(c.get("host") and c.get("user") and c.get("pw_enc") and c.get("base_url"))


def active():
    return bool(getattr(_tl, "on", False)) and configured()


def begin():
    _tl.on = True
    _tl.files = []


def end():
    """Deletes every file this run uploaded."""
    _tl.on = False
    for name in getattr(_tl, "files", []):
        try:
            _delete(name)
        except Exception:
            pass
    _tl.files = []


def _connect():
    c = _cfg()
    pw = secrets_store.unprotect(c.get("pw_enc", ""))
    host, port = c["host"], int(c.get("port") or 21)
    try:
        ftp = ftplib.FTP_TLS(timeout=60)
        ftp.connect(host, port)
        ftp.login(c["user"], pw)
        ftp.prot_p()
    except Exception:
        ftp = ftplib.FTP(timeout=60)
        ftp.connect(host, port)
        ftp.login(c["user"], pw)
    if c.get("folder"):
        ftp.cwd(c["folder"])
    return ftp


def _put(data, name):
    ftp = _connect()
    try:
        ftp.storbinary("STOR " + name, io.BytesIO(data))
    finally:
        try:
            ftp.quit()
        except Exception:
            pass


def _delete(name):
    ftp = _connect()
    try:
        ftp.delete(name)
    finally:
        try:
            ftp.quit()
        except Exception:
            pass


def upload(data, ext=".png"):
    """Puts the picture on the web space under a random name and returns its web address."""
    name = uuid.uuid4().hex + ext
    _put(data, name)
    _tl.files = getattr(_tl, "files", []) + [name]
    return _cfg()["base_url"].rstrip("/") + "/" + name


def test():
    """'' when it works, else a plain message."""
    if not configured():
        return "Fill in every box first."
    name = "test_" + uuid.uuid4().hex + ".txt"
    try:
        _put(b"MOT Studio Render test", name)
    except Exception as ex:
        return "Could not upload: %s" % ex
    try:
        got = urllib.request.urlopen(urllib.request.Request(_cfg()["base_url"].rstrip("/") + "/" + name, headers={"User-Agent": "MOT-Studio-Render"}), timeout=30).read()
        ok = got.startswith(b"MOT Studio Render")
    except Exception as ex:
        ok = False
        why = str(ex)
    try:
        _delete(name)
    except Exception:
        pass
    return "" if ok else "The upload worked, but the web address does not show the file (%s). Check the web address and the folder." % (locals().get("why") or "wrong content")
