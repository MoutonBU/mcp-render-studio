"""Graphics card for the blur work (OpenCL through OpenCV: NVIDIA, AMD and Intel cards). At the first use the card and the processor race on a typical blur; whichever is faster is used from then on.
If anything goes wrong on the card the work silently falls back to the processor."""
import time

import cv2
import numpy as np

_state = {"use": None, "name": "processor", "ms": (0.0, 0.0)}


def _test():
    try:
        if not cv2.ocl.haveOpenCL():
            return False
        cv2.ocl.setUseOpenCL(True)
        a = (np.random.rand(540, 960, 3) * 255).astype(np.float32)
        k = np.ones((41, 41), np.float32) / (41 * 41)
        t = time.time()
        r0 = cv2.filter2D(a, -1, k, borderType=cv2.BORDER_REFLECT)
        t_cpu = time.time() - t
        cv2.filter2D(cv2.UMat(a), -1, k, borderType=cv2.BORDER_REFLECT).get()          # warm-up (compiles the kernels)
        t = time.time()
        r1 = cv2.filter2D(cv2.UMat(a), -1, k, borderType=cv2.BORDER_REFLECT).get()
        t_gpu = time.time() - t
        ok = float(np.abs(r0 - r1).max()) < 0.5
        try:
            _state["name"] = cv2.ocl.Device.getDefault().name()
        except Exception:
            _state["name"] = "graphics card"
        _state["ms"] = (t_cpu * 1000, t_gpu * 1000)
        return bool(ok and t_gpu < t_cpu * 0.85)
    except Exception:
        return False


def enabled():
    """Off unless the environment variable MOT_GPU=1 is set: the OpenCL path crashed the program on one machine (a driver fault cannot be caught), so it must be asked for."""
    if _state["use"] is None:
        import os
        _state["use"] = _test() if os.environ.get("MOT_GPU") == "1" else False
    return _state["use"]


def info():
    enabled()
    return "%s (processor %.0f ms, card %.0f ms on a test blur)" % ((_state["name"] if _state["use"] else "processor", _state["ms"][0], _state["ms"][1]))


def filter2d(a, k, border=cv2.BORDER_REFLECT):
    if enabled():
        try:
            return cv2.filter2D(cv2.UMat(a), -1, k, borderType=border).get()
        except Exception:
            _state["use"] = False
    return cv2.filter2D(a, -1, k, borderType=border)


def gauss(a, sigma):
    if enabled():
        try:
            return cv2.GaussianBlur(cv2.UMat(a), (0, 0), sigma).get()
        except Exception:
            _state["use"] = False
    return cv2.GaussianBlur(a, (0, 0), sigma)
