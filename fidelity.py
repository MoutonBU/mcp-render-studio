"""Fidelity check: does the restyled clip still have the layout of the original? Both clips are read at a small size, frame by frame; the edges of each pair of frames
(the outline of the house, trees, roofs, people) are compared, so a new season (colour, snow, light) does not count against it but a moved or missing tree or person does."""
import os
import subprocess

import numpy as np

W, H, FPS = 128, 72, 6


def _gray_frames(path):
    import node_media
    cmd = [node_media.ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-i", path, "-vf", "fps=%d,scale=%d:%d:flags=area,format=gray" % (FPS, W, H), "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    r = subprocess.run(cmd, capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0)
    a = np.frombuffer(r.stdout, np.uint8)
    n = len(a) // (W * H)
    return a[: n * W * H].reshape(n, H, W).astype(np.float32)


def _edges(f):
    gy, gx = np.gradient(f, axis=(0, 1))
    m = np.hypot(gx, gy)
    k = np.ones(3, np.float32) / 3.0                                       # a small blur so a one pixel shift does not count
    m = np.apply_along_axis(lambda v: np.convolve(v, k, "same"), 1, m)
    m = np.apply_along_axis(lambda v: np.convolve(v, k, "same"), 0, m)
    return m - m.mean()


def _corr(a, b):
    d = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / d) if d > 1e-6 else 1.0


def check(original, restyled):
    """Returns (average 0..1, [(start s, end s, score)] weak stretches, number of frames compared)."""
    a, b = _gray_frames(original), _gray_frames(restyled)
    n = min(len(a), len(b))
    if n < 2:
        return 1.0, [], n
    sc = [max(0.0, _corr(_edges(a[i]), _edges(b[i]))) for i in range(n)]
    avg = float(np.mean(sc))
    low = max(0.0, avg - 0.12)
    weak, i = [], 0
    while i < n:
        if sc[i] < low and sc[i] < 0.75:
            j = i
            while j + 1 < n and sc[j + 1] < low and sc[j + 1] < 0.75:
                j += 1
            weak.append((i / float(FPS), (j + 1) / float(FPS), float(np.mean(sc[i:j + 1]))))
            i = j + 1
        else:
            i += 1
    return avg, weak, n


def text(original, restyled):
    try:
        avg, weak, n = check(original, restyled)
    except Exception as ex:
        return "Fidelity check could not run (%s)." % str(ex)[:60]
    verdict = "held" if avg >= 0.75 else ("mostly held" if avg >= 0.55 else "drifted")
    t = "Layout %s: %d%% match with your original." % (verdict, round(avg * 100))
    if weak:
        t += " Weakest at " + ", ".join("%.1f-%.1f s (%d%%)" % (a, b, round(s * 100)) for a, b, s in weak[:3]) + "."
    return t
