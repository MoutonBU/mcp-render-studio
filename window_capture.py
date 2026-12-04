"""Capture one program window (ArchiCAD) instead of the whole screen, and a global hotkey that works while ArchiCAD has the focus.
Windows only; everywhere else the callers fall back to the whole screen."""
import sys
import threading

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QImage

WIN = sys.platform == "win32"
HOTKEY_TEXT = "Ctrl+Alt+R"
TITLES = ("archicad", "graphisoft")


if WIN:
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.windll.user32
    gdi32 = ctypes.windll.gdi32
    try:
        dwm = ctypes.windll.dwmapi
    except Exception:
        dwm = None

    class _BMI(ctypes.Structure):
        _fields_ = [("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG), ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
                    ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD), ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
                    ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD), ("biClrImportant", wintypes.DWORD)]

    def _title(hwnd):
        n = user32.GetWindowTextLengthW(hwnd)
        buf = ctypes.create_unicode_buffer(n + 1)
        user32.GetWindowTextW(hwnd, buf, n + 1)
        return buf.value

    def _is_archicad(hwnd):
        t = _title(hwnd).lower()
        return bool(t) and any(k in t for k in TITLES)

    def find_archicad():
        """The top-level ArchiCAD window (the biggest visible one whose title says ARCHICAD), or 0."""
        found = []
        proto = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

        def cb(hwnd, _l):
            if user32.IsWindowVisible(hwnd) and not user32.IsIconic(hwnd) and _is_archicad(hwnd):
                r = wintypes.RECT()
                user32.GetWindowRect(hwnd, ctypes.byref(r))
                found.append(((r.right - r.left) * (r.bottom - r.top), hwnd))
            return True
        user32.EnumWindows(proto(cb), 0)
        return max(found)[1] if found else 0

    def foreground_is_archicad():
        h = user32.GetForegroundWindow()
        return h if h and _is_archicad(h) else 0

    def bring_to_front(hwnd):
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)        # SW_RESTORE
        user32.SetForegroundWindow(hwnd)

    def _rect(hwnd):
        r = wintypes.RECT()
        if dwm is not None and dwm.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(r), ctypes.sizeof(r)) == 0:     # frame without the invisible shadow border
            return r
        user32.GetWindowRect(hwnd, ctypes.byref(r))
        return r

    def grab_window(hwnd):
        """The window's pixels as a QImage (copied from the screen, so the window must be in front)."""
        r = _rect(hwnd)
        w, h = r.right - r.left, r.bottom - r.top
        if w < 50 or h < 50:
            return None
        sdc = user32.GetDC(0)
        mdc = gdi32.CreateCompatibleDC(sdc)
        bmp = gdi32.CreateCompatibleBitmap(sdc, w, h)
        old = gdi32.SelectObject(mdc, bmp)
        gdi32.BitBlt(mdc, 0, 0, w, h, sdc, r.left, r.top, 0x00CC0020)      # SRCCOPY
        bmi = _BMI(ctypes.sizeof(_BMI), w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
        buf = ctypes.create_string_buffer(w * h * 4)
        gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bmi), 0)
        gdi32.SelectObject(mdc, old)
        gdi32.DeleteObject(bmp)
        gdi32.DeleteDC(mdc)
        user32.ReleaseDC(0, sdc)
        img = QImage(buf.raw, w, h, w * 4, QImage.Format.Format_RGB32).copy()
        return img
else:
    def find_archicad():
        return 0

    def foreground_is_archicad():
        return 0

    def bring_to_front(hwnd):
        pass

    def grab_window(hwnd):
        return None


class Hotkey(QObject):
    """Ctrl+Alt+R from anywhere in Windows (also while ArchiCAD is in front). Emits hit()."""
    hit = Signal()
    area = Signal()                                            # Ctrl+Alt+A: pick an area of the screen

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ok = False
        self._tid = 0
        self._th = None
        if WIN:
            ready = threading.Event()
            self._th = threading.Thread(target=self._loop, args=(ready,), daemon=True)
            self._th.start()
            ready.wait(2)

    def _loop(self, ready):
        self._tid = ctypes.windll.kernel32.GetCurrentThreadId()
        # MOD_ALT 1 | MOD_CONTROL 2 | MOD_NOREPEAT 0x4000, key R
        self.ok = bool(user32.RegisterHotKey(None, 0x4D52, 0x4003, ord("R")))
        ok_area = bool(user32.RegisterHotKey(None, 0x4D41, 0x4003, ord("A")))
        ready.set()
        if not (self.ok or ok_area):
            return
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 0x0312 and msg.wParam == 0x4D52:       # WM_HOTKEY
                self.hit.emit()
            elif msg.message == 0x0312 and msg.wParam == 0x4D41:
                self.area.emit()
        user32.UnregisterHotKey(None, 0x4D52)
        user32.UnregisterHotKey(None, 0x4D41)

    def stop(self):
        if WIN and self._tid:
            user32.PostThreadMessageW(self._tid, 0x0012, 0, 0)       # WM_QUIT
            self._tid = 0


_SHARED = []


def shared():
    """One hotkey for the whole program (a second registration of the same keys would fail)."""
    if not _SHARED:
        _SHARED.append(Hotkey())
    return _SHARED[0]
