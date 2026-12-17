"""World-space pins and camera-aware generation guidance for MOT Studio."""
from pathlib import Path
import math
import os
import numpy as np


def identity(path):
    p = Path(path)
    s = p.stat()
    return f"{os.path.normcase(str(p.resolve()))}|{s.st_size}|{s.st_mtime_ns}"


def capture(path, camera, z, scene):
    """Keep linear camera depth, independent of the contrast of the AI pass."""
    eye, right, up, forward = camera.basis()
    save_view(path,scene,z,eye,[right,-np.asarray(up),forward],camera.fov)


def save_view(path,scene,z,eye,axes,fov,suffix=".scene.npz"):
    import tempfile
    dest = Path(str(path)+suffix)
    tmp = tempfile.NamedTemporaryFile(dir=dest.parent, delete=False)
    try:
        with tmp:
            np.savez(tmp, scene=str(scene), stamp=identity(path), eye=eye,
                     axes=axes, fov=fov,
                     z=np.asarray(z, dtype=np.float32))
        os.replace(tmp.name, dest)
    finally:
        Path(tmp.name).unlink(missing_ok=True)


def native(path,suffix=".scene.npz"):
    try:
        with np.load(str(path)+suffix, allow_pickle=False) as a:
            if str(a["stamp"]) != identity(path):
                return None
            return View(str(a["scene"]), a["z"], a["eye"], a["axes"], float(a["fov"]))
    except (ValueError, OSError, KeyError, EOFError):
        return None


def relative(path, depth, fov):
    from PIL import Image
    with Image.open(path) as im:
        w,h = im.size
    with Image.open(depth) as im:
        if abs(im.width*h/(im.height*w)-1)>.015:
            raise ValueError("Connect a depth map with the same framing as the target.")
        im.thumbnail((1600,1600))
        g = np.asarray(im.convert("L"), dtype=float)/255
    # Relative camera space only. The depth tool defaults to a 1..30 log range.
    z = np.where(g>0, np.power(30., 1-g), np.inf)
    return View("relative:"+identity(path)+identity(depth)+str(fov), z, np.zeros(3), np.eye(3), fov)


class View:
    def __init__(self, scene, z, eye, axes, fov):
        self.scene, self.z = scene, z
        self.eye, self.axes = np.array(eye,float), np.array(axes,float)
        self.h,self.w = z.shape
        self.f = .5/math.tan(math.radians(fov)*.5)

    def depth(self, x, y):
        return float(self.z[min(self.h-1,int(y*self.h)),min(self.w-1,int(x*self.w))])

    def lift(self, x, y):
        z = self.depth(x,y)
        if not 0 < z < math.inf:
            raise ValueError("Choose a solid surface with depth, away from sky or glass.")
        ray = np.array([(x-.5)/self.f,(y-.5)*self.h/self.w/self.f,1.])
        return (self.eye + z*(ray @ self.axes)).tolist()

    def project(self, point):
        x,y,z = self.axes @ (np.asarray(point)-self.eye)
        if z <= .001:
            return None
        x,y = .5+self.f*x/z, .5+self.f*y*self.w/self.h/z
        if not (0<=x<1 and 0<=y<1):
            return None
        surface = self.depth(x,y)
        if 0 < surface < z-max(.05,.025*z):
            return None
        return float(x),float(y)


def align(points, pixels, aspect, fov):
    """Register an imported view from known landmark correspondences."""
    import cv2 as cv
    if len(points)<6:
        raise ValueError("Match at least six landmarks at different depths.")
    xyz = np.asarray(points, np.float64)
    uv = np.asarray(pixels,np.float64)*[1000,1000/aspect]
    if np.linalg.matrix_rank(xyz-xyz.mean(axis=0))<3 or min(np.ptp(uv,axis=0))<80:
        raise ValueError("Spread matches across the frame and across different surfaces.")
    f = 500/math.tan(math.radians(fov)/2)
    k = np.array([[f,0,500],[0,f,500/aspect],[0,0,1.]])
    try:
        ok,r,t,ids = cv.solvePnPRansac(xyz,uv,k,None,iterationsCount=160,
                                        reprojectionError=16,flags=cv.SOLVEPNP_EPNP)
    except cv.error as ex:
        raise ValueError("Camera fit failed. Check the landmark matches.") from ex
    if not ok or ids is None or len(ids)<max(6,math.ceil(.8*len(xyz))):
        raise ValueError("Alignment uncertain. Check the lens and landmark matches.")
    ii = ids.ravel()
    r,t = cv.solvePnPRefineLM(xyz[ii],uv[ii],k,None,r,t)
    axes = cv.Rodrigues(r)[0]
    err = np.linalg.norm(cv.projectPoints(xyz[ii],r,t,k,None)[0].reshape(-1,2)-uv[ii],axis=1)
    if not np.isfinite(err).all() or err.max()>20 or np.min((xyz[ii]@axes.T+t.ravel())[:,2])<=0:
        raise ValueError("Camera fit failed. Check the matches.")
    return dict(axes=axes.tolist(),eye=(-axes.T@t.ravel()).tolist(),fov=fov,
                error=float(err.mean()/10), inliers=len(ii))


def view_for(state,path):
    v = native(path)
    if v and v.scene == state.get("scene"):
        return v
    if state.get("source")==identity(path) and state.get("depth") and Path(state["depth"]).is_file():
        source = relative(path,state["depth"],state["fov"])
        if source.scene==state.get("scene"):
            return source
    if state.get("target")!=identity(path):
        return None
    if state.get("pose"):
        from PIL import Image
        with Image.open(path) as im:
            aspect = im.width/im.height
        p = state["pose"]
        return View(state["scene"],np.full((max(1,round(1000/aspect)),1000),np.inf),
                    p["eye"],p["axes"],p["fov"])
    return None


def prompt(state, pics, offset=0):
    if not state.get("enabled"):
        return ""
    if not pics:
        raise ValueError("Connect the new camera view before using Scene Lock.")
    target = pics[0].path
    first = offset+1
    roles = [f"Picture {first} alone defines camera, lens, perspective, crop and geometry."]
    for i,n in enumerate(pics[1:],first+1):
        if getattr(n,"depth",False):
            roles.append(f"Picture {i} is target depth. White is near, black is far. Ignore its colours.")
        elif getattr(n,"room_proj",False):
            roles.append(f"Picture {i} is projected placement guidance. Ignore holes and smears.")
        elif getattr(n,"site",False):
            roles.append(f"Picture {i} supplies surrounding site context.")
        elif hasattr(n,"nid"):
            roles.append(f"Picture {i} is a reference for identity, materials and detailing only.")
    rule = ("MOT Scene Lock. Reconstruct one unchanged physical scene. Only the camera moves. "
            "Keep every object on its original supporting surface with the same footprint, orientation, "
            "size, count, materials and details. Preserve relationships to openings, walls, boundaries and terrain. "
            "Respect occlusion and cropping. Never move or duplicate an object to make it visible. "
            "Continue established finishes into unseen areas without inventing fixtures. ")
    pins = state.get("pins",[])
    if pins:
        v = view_for(state,target)
        if not v:
            raise ValueError("Scene Lock needs alignment for this camera. Open Scene Lock to match landmarks.")
        roles.append("Fixed attachment points measured from the top left as percentages of target width and height. "
                     "Do not draw labels or markers.")
        for pin in pins:
            xy = v.project(pin["xyz"])
            where = "attachment hidden or outside frame, do not relocate" if xy is None else (
                f"x {xy[0]*100:.2f}%, y {xy[1]*100:.2f}%")
            roles.append(f"{pin['name']} — {where}.")
    return rule+" ".join(roles)


def inherit(target, results):
    """Remember the intended camera only when output framing is compatible."""
    from PIL import Image
    view = native(target)
    if view is None:
        return
    for p in results:
        try:
            with Image.open(p) as im:
                if abs(im.width*view.h/(im.height*view.w)-1)>.015:
                    continue
            save_view(p,view.scene,view.z,view.eye,view.axes,math.degrees(2*math.atan(.5/view.f)))
        except (OSError,ValueError):
            continue
