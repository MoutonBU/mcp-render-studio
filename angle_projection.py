"""Local appearance hints from calibrated renders. Never change the output image."""
import io
from pathlib import Path
import numpy as np
from PIL import Image
import scene_lock as sl


def compatible(view, w, h):
    return (view is not None and view.scene and not view.scene.startswith("relative:")
            and view.w and view.h and abs(w*view.h/(h*view.w)-1) <= .015
            and view.eye.shape == (3,) and np.isfinite(view.eye).all()
            and view.axes.shape == (3,3) and np.allclose(view.axes @ view.axes.T, np.eye(3), atol=.001)
            and 0 < view.f < np.inf)


def project(base, target, paths, protected=None):
    """First visible reference wins. Leave disocclusions and approved edges intact."""
    h,w = base.shape[:2]
    used = np.zeros((h,w), bool)
    result = base.copy()
    if not compatible(target,w,h):
        return result,used
    x = (np.arange(w)+.5)/w
    cols = (x*target.w).astype(int)
    for path in dict.fromkeys(paths):
        try:
            src = sl.native(path)
            if not src or src.scene != target.scene:
                continue
            with Image.open(path) as im:
                if not compatible(src,*im.size):
                    continue
                rgb = np.asarray(im.convert("RGB"))
        except (OSError, ValueError, IndexError, ZeroDivisionError):
            continue
        rotation = target.axes @ src.axes.T
        offset = (target.eye-src.eye) @ src.axes.T
        horizontal = ((x-.5)/target.f)[:,None]*rotation[0]+rotation[2]
        for start in range(0,h,96):
            rows = slice(start,start+96)
            y = (np.arange(start,min(start+96,h))+.5)/h
            depth = target.z[(y*target.h).astype(int)[:,None],cols]
            valid = (depth>.001) & np.isfinite(depth) & ~used[rows]
            if protected is not None:
                valid &= protected[rows] == 0
            if not valid.any():
                continue
            vertical = (y-.5)*target.h/(target.w*target.f)
            rays = horizontal + vertical[:,None,None]*rotation[1]
            camera = rays*np.where(valid,depth,0)[...,None]+offset
            z = camera[...,2]
            scale = src.f/np.where(z>.001,z,1)
            u = .5+camera[...,0]*scale
            v = .5+camera[...,1]*scale*src.w/src.h
            i,j = np.where(valid & (z>.001) & (u>=0) & (u<1) & (v>=0) & (v<1))
            a,b = u[i,j],v[i,j]
            # Both nearer occluders and deeper background samples are unsafe.
            sampled = src.z[(b*src.h).astype(int),(a*src.w).astype(int)]
            keep = np.abs(sampled-z[i,j]) <= .015*z[i,j]
            dest = (start+i[keep],j[keep])
            result[dest] = rgb[(b[keep]*len(rgb)).astype(int),(a[keep]*rgb.shape[1]).astype(int)]
            used[dest] = True
    return result,used


def angle_png(path, png, paths):
    if not Path(str(path)+".scene.npz").is_file():
        return None
    try:
        view = sl.native(path)
        if view is None:
            return None
        with Image.open(io.BytesIO(png)) as im:
            base = np.asarray(im.convert("RGB"))
        guide,used = project(base,view,paths)
        if used.any():
            out = io.BytesIO()
            Image.fromarray(guide).save(out,format="PNG")
            return out.getvalue()
    except (OSError, ValueError, IndexError, ZeroDivisionError):
        return None
