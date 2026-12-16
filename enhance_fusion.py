"""Low-latency SDR finishing for MOT Enhance."""
import cv2 as cv
import numpy as np


def inspect_clip(clip, duration, stopped):
    """Measure fine edges at native resolution and motion on small previews."""
    cap = cv.VideoCapture(str(clip["path"]))
    edges, changes = [], []
    previous = None
    try:
        if clip.get("in"):
            cap.set(cv.CAP_PROP_POS_MSEC, float(clip["in"])*1000)
        fps = cap.get(cv.CAP_PROP_FPS) or 24
        limit = min(6, max(1, round(duration*fps))) if duration else 6
        for _ in range(limit):
            if stopped():
                raise RuntimeError("Stopped.")
            ok, frame = cap.read()
            if not ok:
                break
            h,w = frame.shape[:2]
            patch = frame[max(0,h//2-240):h//2+240,max(0,w//2-360):w//2+360]
            y = cv.cvtColor(patch,cv.COLOR_BGR2GRAY)
            # Normalise for contrast so a dark shot isn't automatically treated as blurry.
            gradient = cv.magnitude(cv.Sobel(y,cv.CV_32F,1,0),cv.Sobel(y,cv.CV_32F,0,1))
            if gradient.mean() > 5:
                edges.append(cv.Laplacian(y,cv.CV_32F).std()/max(1,gradient.std()))
            thumb = cv.resize(frame,(160,90),interpolation=cv.INTER_AREA)
            if previous is not None:
                changes.append(np.mean(cv.absdiff(previous,thumb)>12))
            previous = thumb
    finally:
        cap.release()
    if previous is None:
        return "normal", False, False, False
    ratio = float(np.median(edges)) if edges else .3
    detail = "soft" if ratio < .18 else "sharp" if ratio > .48 else "normal"
    moving = bool(changes and np.median(changes)>.10)
    return detail, moving, len(changes)>=4, max(w,h)<=1280 and min(w,h)<=720


def plan(clip,duration,opts,progress,stopped):
    progress("Fusion · checking texture and motion…")
    detail,moving,temporal,small = inspect_clip(clip,duration,stopped)
    if opts.get("fusion_ai") and small and detail=="soft" and opts["style"]!=2:
        progress("Fusion · soft low-resolution footage · using Pro")
        return dict(opts,mode=1,protect=True)
    return dict(opts,fusion_detail=detail,fusion_motion=moving,fusion_temporal=temporal,fusion_duration=duration)


def chain(opts):
    style = opts["style"]
    detail = opts["fusion_detail"]
    moving = opts["fusion_motion"]
    steps = []
    if opts["fusion_temporal"] and opts.get("protect",True):
        if opts.get("fusion_duration"):
            # Prevent a frame beyond a timeline cut leaking into its last neighbour.
            steps.append(f"trim=duration={float(opts['fusion_duration'])}")
        # Reject mismatched neighbours more aggressively during movement.
        a,b = (.012,.022) if moving else (.020,.036)
        if style==2:
            a,b = (.024,.045) if moving else (.036,.066)
        steps.append(f"atadenoise=s=5:p=1:0a={a}:0b={b}")
    if style==2:
        steps.append("hqdn3d=1.1:0.9:1.0:0.8")
    if opts.get("reference_skipped"):
        return ",".join(steps) or "null"
    strength = {"soft":(.37,.56,.18),"normal":(.16,.30,.10),"sharp":(.04,.10,.03)}[detail][style]
    steps.append(f"cas=strength={strength}:planes=1")
    return ",".join(steps)
