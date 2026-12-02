"""Keeps the Comfy API key encrypted with the Windows account (DPAPI), so only this Windows user can read it. Standard library only."""
import base64
import ctypes
import sys


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", ctypes.c_ulong), ("pbData", ctypes.POINTER(ctypes.c_char))]


def available():
    return sys.platform == "win32"


def _make(b):
    buf = ctypes.create_string_buffer(b, len(b))
    return _Blob(len(b), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf


def _run(fn, data):
    inp, _keep = _make(data)
    out = _Blob()
    if not fn(ctypes.byref(inp), None, None, None, None, 0, ctypes.byref(out)):
        raise OSError("Windows could not encrypt or decrypt the key.")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def protect(text):
    if not available():
        raise OSError("Secure storage needs Windows.")
    return base64.b64encode(_run(ctypes.windll.crypt32.CryptProtectData, text.encode("utf-8"))).decode("ascii")


def unprotect(token):
    if not token or not available():
        return ""
    try:
        return _run(ctypes.windll.crypt32.CryptUnprotectData, base64.b64decode(token)).decode("utf-8")
    except Exception:
        return ""
