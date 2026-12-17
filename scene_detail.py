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


def arrow_angles(start,end,aspect):
    """A quarter-frame drag gives about five degrees, independent of preview size."""
    dx,dy = end[0]-start[0],(start[1]-end[1])/aspect
    scale = 20*min(1.,aspect)
    return round(dx*scale,2), round(dy*scale,2)


def direct(view,side,above,closer,mode,arrow=None):
    """Translate in camera space or turn in place without changing the lens."""
    a,b = np.radians([side,above])
    valid = view.z[np.isfinite(view.z)&(view.z>0)]
    if not valid.size:
        raise ValueError("This camera has no visible surfaces.")
    distance = float(np.percentile(valid,30))
    offset = np.array([0.,0.,closer/100.])
    axes = view.axes
    if mode=="travel":
        if not arrow:
            raise ValueError("Draw the travel direction first.")
        start,end = arrow
        u,v = end
        length = math.hypot(u-start[0],(v-start[1])*view.h/view.w)
        # The arrowhead defines a ray through the lens. A conservative travel
        # distance keeps objects near the camera from crossing its near plane.
        forward = min(.25,length*.4)
        offset = forward*np.array([(u-.5)/view.f,(v-.5)*view.h/view.w/view.f,1.])
    elif mode=="move":
        offset[:2] = np.tan(a), -np.tan(b)
    elif mode=="turn":
        c,s = np.cos(a),np.sin(a)
        t,u = np.cos(b),np.sin(b)
        axes = np.array([[1,0,0],[0,t,u],[0,-u,t]]) @ np.array([[c,0,-s],[0,1,0],[s,0,c]]) @ axes
    else:
        raise ValueError("Unknown camera movement.")
    return view.eye+distance*(offset@view.axes),axes


def build(path, folder, box, side, above, closer, centre, fov, subject, notes, progress, mode="orbit", arrow=None):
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
        x,y,bw,bh = box if mode=="orbit" else (0,0,1,1)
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
    if mode=="orbit":
        eye,axes,anchor = orbit(view,box,side,above,closer,centre)
        aim = axes @ (anchor-eye)
        tx,ty = .5+view.f*aim[0]/aim[2], .5+view.f*w*aim[1]/h/aim[2]
    else:
        eye,axes = direct(view,side,above,closer,mode,arrow)
    if np.linalg.norm(eye-view.eye)<1e-6 and np.allclose(axes,view.axes):
        raise ValueError("Set a camera move before creating the guide.")
    image,z = project(view,rgb,eye,axes)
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
    text = "Photograph the same scene from the new camera in picture 1. "
    if mode=="orbit":
        x,y,bw,bh = box
        text += (f"The subject is {subject or 'the selected detail'} in the complete original (picture 2), "
                 f"within x {100*x:.1f}–{100*(x+bw):.1f}% and y {100*y:.1f}–{100*(y+bh):.1f}% from top left. "
                 f"Keep it near x {tx*100:.1f}%, y {ty*100:.1f}% in the new view. ")
    if mode=="travel":
        u,v = arrow[1]
        text += (f"The camera advances toward x {100*u:.1f}%, y {100*v:.1f}% in the original, "
                 "measured from top left. Keep the lens fixed and show natural foreground parallax. ")
        side = above = closer = 0
    verb = {"travel":"advances","turn":"turns","move":"travels","orbit":"orbits"}[mode]
    directions = []
    if side:
        directions.append(f"{abs(side):g}° {'right' if side>0 else 'left'}")
    if above:
        directions.append(f"{abs(above):g}° {'up' if above>0 else 'down'}")
    if directions:
        text += f"The camera {verb} "+" and ".join(directions)+". "
    if closer:
        text += f"Move {closer:g}% closer. "
    text += ("Keep the full composition of picture 1 and the same lens. "
             "Picture 1 is a rough spatial projection. Reconstruct grey gaps and broken edges from "
             "the original in picture 2 and surrounding geometry. Use picture 3 for depth, ignoring empty black regions. "
             "Keep every object stationary. Preserve the background, lights and materials. "
             "Do not crop or draw annotations. "+notes)
    return str(guide),str(dp),text,float(share),measured
