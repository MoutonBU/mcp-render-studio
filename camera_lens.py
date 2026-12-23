"""Local rectilinear lens estimation. No inference of metric camera position."""
import math
from pathlib import Path
import numpy as np

UNCLEAR = "No reliable lens estimate. Use a manual FOV or a photo with two sets of receding straight edges."


def perspective(gray):
    """Assume square pixels, centred principal point and orthogonal horizontal axes."""
    import cv2
    h,w = gray.shape
    segments = cv2.createLineSegmentDetector().detect(gray)[0]
    if segments is None:
        raise ValueError(UNCLEAR)
    ends = (segments.reshape(-1,2,2).astype(float)-[w/2,h/2])/w
    delta = ends[:,1]-ends[:,0]
    length = np.linalg.norm(delta,axis=1)
    valid = (length>.06) & (abs(delta[:,0])>.6*length)
    ids = np.flatnonzero(valid)
    ids = ids[np.argsort(-length[ids])[:100]]
    if len(ids)<12:
        raise ValueError(UNCLEAR)
    mid = ends[ids].mean(axis=1)
    normal = delta[ids,::-1]*[-1,1]/length[ids,None]
    rhs = (normal*mid).sum(axis=1)
    lines = np.column_stack((normal,-rhs))
    a,b = np.triu_indices(len(ids),1)
    points = np.cross(lines[a],lines[b])
    points = points[abs(points[:,2])>.10]
    points = points[:,:2]/points[:,2,None]
    groups = []
    for side in (-1,1):
        candidates = points[(points[:,0]*side>.24)&(points[:,0]*side<5)&(abs(points[:,1])<.55)]
        if not len(candidates):
            raise ValueError(UNCLEAR)
        def support(v):
            distances = np.linalg.norm(v[:,None,:]-mid,axis=2)
            return abs(v@normal.T-rhs)<.009*distances
        masks = support(candidates)
        mask = masks[np.argmax(masks@length[ids])]
        for _ in range(2):
            if mask.sum()<6 or np.ptp(mid[mask,1])<.12:
                raise ValueError(UNCLEAR)
            vp,_,_,sv = np.linalg.lstsq(normal[mask],rhs[mask],rcond=None)
            if sv[-1]<.045*sv[0]:
                raise ValueError(UNCLEAR)
            mask = support(vp[None])[0]
        if mask.sum()<6 or vp[0]*side<=.24:
            raise ValueError(UNCLEAR)
        groups.append((vp,mask))
    (left,m),(right,n) = groups
    focal2 = -float(left@right)
    if (focal2<=0 or abs(left[1]-right[1])>.2*(right[0]-left[0])
            or (m&n).sum()>.2*min(m.sum(),n.sum()) or (m|n).sum()<.45*len(ids)):
        raise ValueError(UNCLEAR)
    return math.degrees(2*math.atan(.5/math.sqrt(focal2)))


def estimate(path):
    import scene_lock as sl
    from PIL import Image, ImageOps
    if not path or not Path(path).is_file():
        raise ValueError("Choose a photo first.")
    view = sl.native(path)
    if view:
        return math.degrees(2*math.atan(.5/view.f)), "Saved camera"
    with Image.open(path) as im:
        exif = im.getexif()
        try:
            mm = float(exif.get(41989) or exif.get_ifd(34665).get(41989,0))
        except (ValueError,TypeError,KeyError,ZeroDivisionError):
            mm = 0
        w,h = im.size
        if exif.get(274) in (5,6,7,8):
            w,h = h,w
        if 1<=mm<=2000:
            width = math.hypot(36,24)*w/math.hypot(w,h)
            return math.degrees(2*math.atan(width/(2*mm))),"Photo metadata"
        im.thumbnail((1280,1280))
        gray = np.asarray(ImageOps.exif_transpose(im).convert("L"))
    return perspective(gray),"Perspective estimate · assumes perpendicular edges"


def apply(path, field, report):
    try:
        degrees,method = estimate(path)
        if not field.minimum()<=degrees<=field.maximum():
            raise ValueError(f"{degrees:.1f}° falls outside this tool’s range. Lens unchanged.")
        field.setValue(round(degrees) if not hasattr(field,"decimals") else degrees)
        mm = 18/math.tan(math.radians(degrees)/2)
        report(f"{method} · {degrees:.1f}° horizontal · {mm:.1f} mm on a 36 mm wide sensor")
        return True
    except Exception as exc:
        report(str(exc))
        return False
