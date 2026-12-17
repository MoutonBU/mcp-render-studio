"""Build a novel camera guide from the full frame and its estimated or measured depth."""
import math
from pathlib import Path
import numpy as np
import scene_lock as sl


def orbit(view, box, side, above, closer, centre):
    """Orbit around a 3D point. Translation changes perspective, focal length stays fixed."""
    x,y,w,h = box
    cx,cy = x+w/2,y+h/2
    z = view.z
    ys,xs = z.shape
    patch = z[int((cy-.22*h)*ys):int((cy+.22*h)*ys)+1,
              int((cx-.22*w)*xs):int((cx+.22*w)*xs)+1]
    valid = patch[np.isfinite(patch)&(patch>0)]
    if not valid.size:
        raise ValueError("Select a visible object with depth.")
    distance = float(np.median(valid))
    ray = np.array([(cx-.5)/view.f,(cy-.5)*ys/xs/view.f,1.])
    anchor = distance*ray
    a,b = np.radians([side,above])
    c,s = np.cos(a),np.sin(a)
    t,u = np.cos(b),np.sin(b)
    rot = np.array([[c,0,-s],[0,1,0],[s,0,c]]) @ np.array([[1,0,0],[0,t,u],[0,-u,t]])
    eye = anchor - rot @ anchor*(1-closer/100.)
    if centre:
        forward = anchor-eye
        forward /= np.linalg.norm(forward)
        right = np.cross([0,1,0],forward)
        right /= np.linalg.norm(right)
        rot = np.array([right,np.cross(forward,right),forward]).T
    return view.eye+eye@view.axes,rot.T@view.axes,view.eye+anchor@view.axes


def project(view, rgb, eye, axes):
    """Forward projection with a nearest-depth test. Unknown areas remain grey."""
    import cv2 as cv
    h,w = view.z.shape
    fx = view.f*w
    depth = np.full((h,w),np.inf,np.float32)
    color = np.full_like(rgb,127)
    R = (view.axes @ axes.T).astype(np.float32)
    T = ((view.eye-eye) @ axes.T).astype(np.float32)
    for y0 in range(0,h,128):
        z = view.z[y0:y0+128]
        ys,xs = np.nonzero(np.isfinite(z)&(z>0))
        d = z[ys,xs]
        ys += y0
        pts = np.column_stack(((xs+.5-w/2)*d/fx,(ys+.5-h/2)*d/fx,d)).astype(np.float32)
        moved = pts @ R + T
        zz = moved[:,2]
        uv = moved[:,:2]*(fx/np.maximum(.001,zz))[:,None]+[w/2,h/2]
        x,y = np.floor(uv).astype(np.int32).T
        good = (zz>.01)&(x>=0)&(x<w)&(y>=0)&(y<h)
        x,y,zz = x[good],y[good],zz[good]
        np.minimum.at(depth,(y,x),zz)
        keep = zz==depth[y,x]
        color[y[keep],x[keep]] = rgb[ys[good][keep],xs[good][keep]]
    # Fill single-pixel sampling gaps only. Never stretch an edge over new geometry.
    known = np.isfinite(depth)
    _,labels = cv.distanceTransformWithLabels((~known).astype(np.uint8),cv.DIST_L2,5,
                                              labelType=cv.DIST_LABEL_PIXEL)
    if not known.any():
        raise ValueError("No overlap. Reduce the camera movement.")
    tiny = ~known & (cv.dilate(known.astype(np.uint8),np.ones((3,3),np.uint8))>0)
    lookup = labels[tiny]-1
    color[tiny] = color[known][lookup]
    depth[tiny] = depth[known][lookup]
    return color, depth


def build(path, folder, box, side, above, closer, centre, fov, subject, notes, progress):
    from PIL import Image
    import cv2 as cv
    import img3d
    import uuid
    with Image.open(path) as src:
        src.thumbnail((1536,1536))
        rgb = np.asarray(src.convert("RGB"))
    h,w = rgb.shape[:2]
    view = sl.native(path)
    measured = view is not None
    if view is None:
        try:
            disp,_ = img3d.disparity_fine(path,progress,n=1)
        except (OSError,RuntimeError):
            disp,_ = img3d.disparity(path,progress)
        # Metric scale is unknown. Bound parallax and smooth high frequency
        # depth errors that otherwise tear thin fixtures and foliage apart.
        raw = img3d.to_depth(cv.resize(disp,(w,h)),1,5).astype(np.float32)
        z = cv.bilateralFilter(raw,9,.20,5)
        x,y,bw,bh = box
        x0,y0,x1,y1 = int(x*w),int(y*h),int((x+bw)*w),int((y+bh)*h)
        roi = z[y0:y1,x0:x1]
        if roi.size and max(bw,bh)<.4:
            # Keep the chosen detail locally coherent while leaving its surround intact.
            yy,xx = np.mgrid[-1:1:complex(0,roi.shape[0]),-1:1:complex(0,roi.shape[1])]
            weight = np.clip((1-np.maximum(abs(xx),abs(yy)))*3,0,.75)
            roi += (np.median(roi)-roi)*weight
        view = sl.View("estimate:"+sl.identity(path),z,np.zeros(3),np.eye(3),fov)
    else:
        view.z = cv.resize(view.z,(w,h),interpolation=cv.INTER_NEAREST)
        view.w,view.h = w,h
    progress("Projecting the full scene into the new camera…")
    eye,axes,anchor = orbit(view,box,side,above,closer,centre)
    aim = axes @ (anchor-eye)
    tx,ty = .5+view.f*aim[0]/aim[2], .5+view.f*w*aim[1]/h/aim[2]
    image,z = project(view,rgb,eye,axes)
    if np.linalg.norm(eye-view.eye)<1e-6 and not centre:
        raise ValueError("Set a camera move or centre the subject before creating the guide.")
    visible = np.isfinite(z)
    share = visible.mean()
    if share<.45:
        raise ValueError("Too much of this angle is unseen. Try a smaller move or use a CAD view.")
    lo,hi = np.percentile(z[visible],[1,99])
    depth = np.zeros((h,w),np.uint8)
    depth[visible] = np.clip(255-250*np.log(z[visible]/lo)/max(.01,np.log(hi/lo)),5,255)
    root = Path(folder)/uuid.uuid4().hex
    root.mkdir(parents=True)
    guide,dp = root/"view.png",root/"depth.png"
    Image.fromarray(image).save(guide)
    Image.fromarray(depth).save(dp)
    if not measured:
        sl.save_view(guide,view.scene,view.z,view.eye,view.axes,fov,".source.npz")
    sl.save_view(guide,view.scene,z,eye,axes,math.degrees(2*math.atan(.5/view.f)))
    x,y,bw,bh = box
    text = (f"Photograph the same scene from the new camera in picture 1. The subject is {subject or 'the selected detail'} "
            f"in the complete original (picture 2), within x {100*x:.1f}–{100*(x+bw):.1f}% and "
            f"y {100*y:.1f}–{100*(y+bh):.1f}% from top left. This area identifies the object only. "
            f"Keep the subject centred near x {tx*100:.1f}%, y {ty*100:.1f}% in the new view. "
            f"The camera moves {abs(side):g} degrees to the {'right' if side>=0 else 'left'}, "
            f"{abs(above):g} degrees {'above' if above>=0 else 'below'} its old position, {closer:g}% closer. "
            "Keep the full composition of picture 1 and the same lens. Preserve the entire visible environment. "
            "Picture 1 is a rough spatial projection. Reconstruct grey gaps, stretched or broken edges from "
            "picture 2 and the surrounding geometry. Use picture 3 for depth, ignoring empty black regions. "
            "Keep the subject fixed on its support and preserve nearby objects, background, lights and materials. "
            "Do not crop to the selection or draw boxes. "+notes)
    return str(guide),str(dp),text,float(share),measured
