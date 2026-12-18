"""Fixed-camera review sessions for IFC panoramas."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os

import cv2 as cv
import numpy as np
from PIL import Image

import pano360 as p
import pano_job as jobs
import scene_lock as sl


def signature(cad,n,refs):
    parts,scene,eye,axes = cad
    h = hashlib.sha256(repr((scene,n,p.FOV,[sl.identity(path) for path in refs])).encode())
    for arr in (*parts,eye,axes):
        h.update(np.ascontiguousarray(arr).tobytes())
    return h.hexdigest()


def visible(view,ref):
    """Ray coverage in the central 90 degrees, excluding occluded surfaces."""
    axis = (np.arange(64)+.5)/32-1
    x,y = np.meshgrid(axis,axis)
    ray = np.stack((x,y,np.ones_like(x)),axis=-1)@view.axes
    z = view.z[((y/p.TAN+1)*.5*view.h).astype(int),((x/p.TAN+1)*.5*view.w).astype(int)]
    sky = ~np.isfinite(z)
    pts = ray*np.where(sky,1e5,z)[:,:,None]+view.eye-ref.eye
    a,b,c = np.moveaxis(pts@ref.axes.T,-1,0)
    u = .5+ref.f*a/np.maximum(c,.001)
    v = .5+ref.f*b/np.maximum(c,.001)*ref.w/ref.h
    inside = (c>.01)&(u>=0)&(v>=0)&(u<1)&(v<1)
    depth = ref.z[np.clip((v*ref.h).astype(int),0,ref.h-1),np.clip((u*ref.w).astype(int),0,ref.w-1)]
    return inside & np.where(sky,~np.isfinite(depth),abs(depth-c)<.08+.04*c)


def visual_match(target,path):
    """Conservative image-only fallback. Count just the hull of aligned landmarks."""
    import scene_match as sm
    for structural in (False,True):
        a,fa,_ = sm.features(str(target),sl.identity(target),structural)
        b,fb,_ = sm.features(str(path),sl.identity(path),structural)
        if fa is None or fb is None or min(len(fa),len(fb))<12:
            continue
        pairs = sm.match(fa,fb)
        if len(pairs)<12:
            continue
        pts = a[list(pairs)]
        mat,inliers = cv.findHomography(pts,b[list(pairs.values())],cv.RANSAC,.012)
        if mat is None or inliers.sum()<12 or inliers.mean()<.55:
            continue
        hull = cv.convexHull(((pts[inliers.ravel()>0]-.5)*64*p.TAN+32).astype(np.int32))
        mask = cv.fillConvexPoly(np.zeros((64,64),np.uint8),hull,1)
        if mask.mean()>.03:
            return mask.astype(bool)
    return np.zeros((64,64),bool)


def evaluate(folder,refs):
    path = folder/"view.png"
    view = sl.native(path)
    seen = np.zeros((64,64),bool)
    scores = []
    for ref in refs:
        other = sl.native(ref)
        if other and view.scene==other.scene:
            mask = visible(view,other)
        else:
            mask = visual_match(path,ref)
        scores.append(round(float(mask.mean())*100))
        seen |= mask
    return dict(percent=round(float(seen.mean())*100),scores=scores)


def save(session):
    root = Path(session["root"])
    tmp = root/"review.tmp"
    tmp.write_text(json.dumps(session,indent=2),encoding="utf8")
    os.replace(tmp,root/"review.json")


def scan(cad,refs,n,output,stop,progress):
    import pano_raster
    from fusion_cuda import program
    if isinstance(cad[0],list):
        cad = (jobs.site_mesh(cad[0]),*cad[1:])
    key = signature(cad,n,refs)
    root = Path(output)/("MOT 360 Lock "+key[:20])
    root.mkdir(exist_ok=True)
    manifest = root/"review.json"
    if manifest.exists():
        session = json.loads(manifest.read_text(encoding="utf8"))
        if session["key"]==key and all((root/name/"depth.png").exists() and
                sl.native(root/name/"view.png") for name in p.NAMES):
            progress("Restored locked cameras and review")
            for face in session["faces"]:
                if face.get("candidate") and not Path(face["candidate"]).is_file():
                    face.pop("candidate")
                if face.get("accepted") and not Path(face["accepted"]).is_file():
                    face.pop("accepted")
            return session
    try:
        code = program(pano_raster.SOURCE)
        data = pano_raster.prepare(cad)
    except (OSError,RuntimeError,AttributeError):
        code = None
    def worker(device):
        for i in range(device,6,2):
            if stop.is_set():
                raise RuntimeError("Scan stopped")
            folder = root/p.NAMES[i]
            folder.mkdir(exist_ok=True)
            result = None
            if code:
                try:
                    result = pano_raster.render(device,data,cad,i,n,code)
                except (OSError,RuntimeError,AttributeError):
                    pass
            progress(p.NAMES[i]+(" · GPU %d"%(device+1) if result else " · CPU"))
            color,depth,view = result or jobs.capture(cad,i,n)
            path = folder/"view.png"
            path.write_bytes(p.png(color))
            (folder/"depth.png").write_bytes(p.png(depth))
            sl.save_view(path,view.scene,view.z,view.eye,view.axes,p.FOV)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(worker,range(2)))
    faces = []
    for name in p.NAMES:
        if stop.is_set():
            raise RuntimeError("Scan stopped")
        progress("Checking reference coverage · "+name)
        faces.append(evaluate(root/name,refs))
    session = dict(key=key,root=str(root),refs=refs,faces=faces,n=n,
                   stamps=[sl.identity(f) for f in refs],outdoor=cad[1].startswith("site:"))
    save(session)
    return session


def edges(depth):
    return cv.dilate(cv.Canny(depth,20,55),np.ones((3,3),np.uint8))


def compare(image,depth):
    result = image.copy()
    result[edges(depth)>0] = [172,255,49]
    return result


def approved(session):
    return {i:f["accepted"] for i,f in enumerate(session["faces"]) if f.get("accepted")}


def accept(session,index):
    face = session["faces"][index]
    path = face["candidate"]
    v = sl.native(Path(session["root"])/p.NAMES[index]/"view.png")
    if not v:
        raise ValueError("Camera data changed. Scan the model again.")
    sl.save_view(path,v.scene,v.z,v.eye,v.axes,p.FOV)
    face["accepted"] = path
    save(session)


def best(face):
    if "assigned" in face:
        return face["assigned"]
    if face.get("suggestion") is not None and face["percent"]<35:
        return face["suggestion"]
    return int(np.argmax(face["scores"]))


def generate(session,i,canvas,model,memory,key,stop,progress):
    refs = session["refs"]
    if session["stamps"]!=[sl.identity(f) for f in refs]:
        raise ValueError("A reference changed. Rescan before generating.")
    face = session["faces"][i]
    selected = best(face)
    state = dict(memory=memory,approved=refs[1:])
    path = jobs.render(canvas,refs[0],session["root"],session["outdoor"],model,
                       "1K" if session["n"]==1024 else "2K",0,70,None,state,key,stop,progress,
                       locked=(i,approved(session),refs[selected]))
    face["candidate"] = path
    save(session)
    return path


def finish(session,width,progress):
    frames = approved(session)
    if len(frames)!=6:
        raise ValueError("Approve all six views first.")
    images = [p.read(frames[i]) for i in range(6)]
    out = p.stitch(images,width,progress)
    dest = Path(session["root"])/("MOT 360 locked %d.jpg"%width)
    Image.fromarray(out).save(dest,quality=96,subsampling=0)
    return str(dest)
