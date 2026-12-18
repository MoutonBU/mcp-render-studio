"""Scene Memory V2. Durable source geometry and per-camera placement."""
from pathlib import Path
from collections import OrderedDict
import copy
import threading
import json
import hashlib
import os
import tempfile

import numpy as np
from PIL import Image
import scene_lock as sl


_recent = OrderedDict()
_guard = threading.Lock()


def cache_key(stamps,sources,target,state):
    # Include sidecars because camera alignment can change without a new RGB image.
    files = [Path(str(p)+".scene.npz") for p in sources+[target]]
    files.append(Path(str(target)+".source.npz"))
    if Path(target).stem.startswith("room_shot_"):
        files.append(Path(target).with_name(Path(target).stem.replace("room_shot_","room_map_")+".npz"))
    if state.get("depth"):
        files.append(Path(state["depth"]))
    pose = {k:state.get(k) for k in ("pose","scene","pins","source","target","fov")}
    return token(json.dumps([stamps,[sl.identity(f) for f in files if f.is_file()],pose],sort_keys=True))


def token(text):
    return hashlib.sha256(text.encode()).hexdigest()[:20]


def reconstruction(path, folder, progress, fov=65):
    """Cache a depth surface in camera space. Never label monocular depth as measured."""
    import cv2 as cv
    import img3d
    stamp = sl.identity(path)
    dest = Path(folder)/("surface-"+token(stamp+str(fov))+".npy")
    try:
        z = np.load(dest,allow_pickle=False)
    except (ValueError,OSError,EOFError):
        if not img3d.have_model():
            return None
        progress("Scene Memory V2 · reconstructing visible surfaces")
        disp,_ = img3d.disparity(path,progress)
        if max(disp.shape)>1280:
            scale = 1280/max(disp.shape)
            disp = cv.resize(disp,None,fx=scale,fy=scale,interpolation=cv.INTER_AREA)
        z = cv.bilateralFilter(img3d.to_depth(disp,1,5).astype(np.float32),9,.20,5)
        dest.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as f:
            np.save(f,z)
        try:
            os.replace(f.name,dest)
        finally:
            Path(f.name).unlink(missing_ok=True)
    return sl.View("estimate:"+stamp,z,np.zeros(3),np.eye(3),fov)


def describe(path,items,view):
    """Store visible dimensions and principal direction, never infer the hidden back."""
    with Image.open(path) as im:
        im.thumbnail((720,720))
        rgb = np.asarray(im.convert("RGB"))
    h,w = rgb.shape[:2]
    quadrants = ("upper left","upper right","lower left","lower right")
    light = [a.mean() for half in np.array_split(rgb,2) for a in np.array_split(half,2,axis=1)] if min(w,h)>1 else [0]
    mean = rgb.mean(axis=(0,1))
    levels = np.percentile(rgb.mean(axis=2),[5,50,95])
    style = ("Match the approved light direction, reflections and white balance. "
             "Reference RGB mean %d/%d/%d, shadow/mid/high levels %d/%d/%d (0–255). "
             "Keep material texture under changing perspective. Do not print values."%
             (*mean,*levels))
    if np.ptp(light)>18:
        style += " The brightest area of the original is "+quadrants[int(np.argmax(light))]+". Keep light sources fixed in the scene, not the frame."
    for item in items:
        x,y,r,b = item["box"]
        crop = rgb[int(y*h):max(int(y*h)+1,round(b*h)),int(x*w):max(int(x*w)+1,round(r*w))]
        item.update(origin=str(path),uid=token(sl.identity(path)+str(item["box"])),
                    swatch="#%02x%02x%02x"%tuple(np.median(crop.reshape(-1,3),axis=0).astype(int)))
        if view is None:
            continue
        try:
            item["xyz"] = view.lift(*item["uv"])
        except ValueError:
            continue
        item["space"] = view.scene
        pts = []
        for u in np.linspace(x,r,9):
            for v in np.linspace(y,b,9):
                try:
                    pts.append(view.lift(u,v))
                except ValueError:
                    continue
        if len(pts)<10:
            continue
        pts = np.asarray(pts)
        pts = pts[np.argsort(np.linalg.norm(pts-item["xyz"],axis=1))[:int(len(pts)*.8)]]
        _,_,axes = np.linalg.svd(pts-pts.mean(axis=0),full_matrices=False)
        item["axis"] = axes[0].tolist()
        item["extent"] = np.ptp(pts@axes.T,axis=0).tolist()
    return style


def merge(objects,additional):
    """Only consolidate repeated instances with geometric evidence."""
    for row in additional:
        same = [o for o in objects if o["kind"].casefold()==row["kind"].casefold()
                and o["origin"]!=row["origin"]]
        def close(o):
            if o.get("space") and o["space"]==row.get("space"):
                scale = max(o.get("extent",[.1]))
                return np.linalg.norm(np.subtract(o["xyz"],row["xyz"]))<max(.025,.15*scale)
            return ("target" in row and "target" in o and
                    np.linalg.norm(np.subtract(o["target"],row["target"]))<.035)
        found = next((o for o in same if close(o)),None)
        if found:
            if found["status"]=="unmatched" and "target" in row:
                found.update(target=row["target"],status="projected",estimated=row["estimated"])
            continue
        if same and ("target" not in row or any(o["status"]=="unmatched" for o in same)):
            continue
        if any(o["name"]==row["name"] for o in objects):
            row["name"] += " "+row["uid"][:4]
        objects.append(row)


def apply_positions(rows,state,target):
    override = state.get("placements",{})
    if override.get("camera")==sl.identity(target):
        for item in rows:
            xy = override["points"].get(item["uid"])
            if xy is not None:
                item.update(target=xy,status="projected",manual=True,estimated=False)


def prepare(canvas,key,source,target,exterior,progress,state):
    import mot_studio_render as M
    import node_angle as A
    import scene_memory as sm
    folder = Path(M.DATA_DIR)/"object_memory"
    sources = list(dict.fromkeys([str(source)]+state.get("approved",[])))
    stamps = [sl.identity(p) for p in sources+[target]]
    cache = cache_key(stamps,sources,target,state)
    with _guard:
        if cache in _recent:
            rows = copy.deepcopy(_recent[cache])
            apply_positions(rows,state,target)
            progress("Scene Memory V2 · reused camera alignment")
            return rows
    objects = []
    for index,path in enumerate(sources):
        def ask():
            pic = A.small(canvas._png_of(path)[0],1600)
            scope = sm.EXTERIOR if exterior else sm.INTERIOR if exterior is not None else sm.INTERIOR+" "+sm.EXTERIOR
            return A.ask(key,sm.SYSTEM,scope,6500,[pic],low=False)
        items = sm.scan(path,folder,ask,progress)
        src = sl.native(path)
        if state.get("scene") and state.get("source")==stamps[index]:
            src = sl.view_for(state,path) or src
        if not src and Path(target).name=="view.png":
            saved = sl.native(target,".source.npz")
            if saved and saved.scene=="estimate:"+stamps[index]:
                src = saved
        if not src:
            src = reconstruction(path,folder,progress,state.get("fov",65))
        style = describe(path,items,src)
        rows = sm.locate(items,path,target,src,state,progress)
        if index==0:
            rows[0]["style"] = style
            objects = rows
        else:
            merge(objects,rows)
    if stamps!=[sl.identity(p) for p in sources+[target]]:
        raise ValueError("Inputs changed. Preview the camera again.")
    with _guard:
        _recent[cache] = copy.deepcopy(objects)
        if len(_recent)>12:
            _recent.popitem(last=False)
    apply_positions(objects,state,target)
    progress("Scene Memory V2 · %d objects, %d placed"%(len(objects),sum("target" in o for o in objects)))
    return objects
