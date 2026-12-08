"""Distant faces: in a wide shot a face is only 60 to 100 pixels tall and comes out soft or wrong. This finds the small faces, follows each one through the clip, makes a mask video for it
and lets Tela's own --facefix re-render just that cropped area at high detail and blend it back. Needs the Tela engine (Models page) and OpenCV (face detector)."""
import os
import subprocess

import numpy as np

MODEL_URL = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"
MAX_TRACKS = 4
FAR = 0.16                                      # a face shorter than this share of the picture height counts as distant


def available():
    try:
        import cv2
        return hasattr(cv2, "FaceDetectorYN")
    except Exception:
        return False


def _model():
    import mot_studio_render as M
    d = os.path.join(M.DATA_DIR, "models_misc")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "face_detection_yunet_2023mar.onnx")
    if not os.path.isfile(p) or os.path.getsize(p) < 100000:
        import urllib.request
        req = urllib.request.Request(MODEL_URL, headers={"User-Agent": "MOT-Studio-Render"})
        with urllib.request.urlopen(req, timeout=60) as r, open(p, "wb") as f:
            f.write(r.read())
    return p


def _probe(path):
    import node_media
    out = subprocess.run([node_media.ffmpeg_exe(), "-i", path], capture_output=True, text=True, creationflags=getattr(node_media, "NOWIN", 0) or 0).stderr
    import re
    m = re.search(r"[ ,](\d{3,5})x(\d{3,5})[ ,\[]", out.split("Video:")[-1])
    fps = re.search(r"(\d+(?:\.\d+)?) fps", out)
    return int(m.group(1)), int(m.group(2)), float(fps.group(1)) if fps else 24.0


def find_tracks(path, prog=None, stopped=None, step=3):
    """[(frames_total, w, h, {frame_index: (x, y, w, h)})] for each distant face, largest track first."""
    import cv2
    import node_media
    w, h, fps = _probe(path)
    det = cv2.FaceDetectorYN.create(_model(), "", (w, h), 0.6, 0.3, 500)
    p = subprocess.Popen([node_media.ffmpeg_exe(), "-v", "error", "-i", path, "-an", "-f", "rawvideo", "-pix_fmt", "bgr24", "-"], stdout=subprocess.PIPE, creationflags=getattr(node_media, "NOWIN", 0) or 0)
    size, i, tracks = w * h * 3, 0, []
    while True:
        if stopped and stopped():
            p.kill()
            break
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        if i % step == 0:
            img = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            _, faces = det.detect(img)
            for f in (faces if faces is not None else []):
                x, y, bw, bh = [float(v) for v in f[:4]]
                if bh >= FAR * h or bw < 12 or bh < 12:
                    continue
                cx, cy = x + bw / 2, y + bh / 2
                best = None
                for t in tracks:
                    lx, ly, lw, lh = t["last"]
                    d = ((cx - (lx + lw / 2)) ** 2 + (cy - (ly + lh / 2)) ** 2) ** 0.5
                    if d < max(bw, bh) * 1.6 and (best is None or d < best[0]):
                        best = (d, t)
                if best:
                    best[1]["pts"][i] = (x, y, bw, bh)
                    best[1]["last"] = (x, y, bw, bh)
                else:
                    tracks.append({"pts": {i: (x, y, bw, bh)}, "last": (x, y, bw, bh)})
            if prog and i % (step * 12) == 0:
                prog("Looking for distant faces... frame %d" % i)
        i += 1
    p.wait()
    keep = sorted([t for t in tracks if len(t["pts"]) >= 3], key=lambda t: -len(t["pts"]))[:MAX_TRACKS]
    return i, w, h, [t["pts"] for t in keep]


def _box_at(pts, k):
    ks = sorted(pts)
    if k <= ks[0]:
        return pts[ks[0]]
    if k >= ks[-1]:
        return pts[ks[-1]]
    for a, b in zip(ks, ks[1:]):
        if a <= k <= b:
            t = (k - a) / float(b - a)
            return tuple(pa + (pb - pa) * t for pa, pb in zip(pts[a], pts[b]))
    return pts[ks[0]]


def mask_video(pts, n, w, h, dst, grow=1.9):
    """A black and white video (white = this face, a little wider than the face) of n frames."""
    import node_media
    p = subprocess.Popen([node_media.ffmpeg_exe(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "%dx%d" % (w, h), "-r", "24", "-i", "-", "-c:v", "libx264", "-crf", "8", "-pix_fmt", "yuv420p", dst],
                         stdin=subprocess.PIPE, creationflags=getattr(node_media, "NOWIN", 0) or 0)
    for k in range(n):
        x, y, bw, bh = _box_at(pts, k)
        cx, cy, s = x + bw / 2, y + bh / 2, max(bw, bh) * grow
        fr = np.zeros((h, w), np.uint8)
        fr[max(0, int(cy - s / 2)):min(h, int(cy + s / 2)), max(0, int(cx - s / 2)):min(w, int(cx + s / 2))] = 255
        p.stdin.write(fr.tobytes())
    p.stdin.close()
    p.wait()
    return dst


def fix(clip, tmp, folder, seed, refs, prog, stopped):
    """Returns (path of the fixed clip, number of faces fixed). Any trouble returns the clip as it was."""
    import tela_engine as TE
    try:
        n, w, h, tracks = find_tracks(clip, prog, stopped)
    except Exception as ex:
        prog("Distant faces: could not look for faces (%s)." % str(ex)[:100])
        return clip, 0
    if not tracks:
        prog("No distant faces found in the clip.")
        return clip, 0
    cur, done = clip, 0
    for k, pts in enumerate(tracks):
        if stopped and stopped():
            break
        try:
            mk = mask_video(pts, n, w, h, os.path.join(tmp, "far_mask%d.mp4" % k))
            data = TE.render("Sharp natural eyes, nose, lips and skin texture. Keep the same person, light and look exactly as in the clip.", "", w, h, None, seed + k, refs, "", folder,
                             lambda s_, k=k: prog("Distant face %d of %d: %s" % (k + 1, len(tracks), s_)), stopped, cur, mk + ":feather=12", 0.65, "", cur, ["--facefix", "on"])
            nxt = os.path.join(tmp, "far_%d.mp4" % k)
            open(nxt, "wb").write(data)
            cur, done = nxt, done + 1
        except Exception as ex:
            if stopped and stopped():
                raise
            prog("Distant face %d: Tela could not fix it (%s)." % (k + 1, str(ex)[:100]))
    return cur, done
