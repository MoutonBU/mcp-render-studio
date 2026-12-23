"""Six fixed-eye cameras, local CAD rendering and sequential overlap-guided generation."""
import hashlib
import io
import json
import math
from pathlib import Path
import secrets
import numpy as np
from PIL import Image

import pano360 as p
import scene_lock as sl
from angle_projection import project


class Camera:
    fov = p.FOV

    def __init__(self,eye,axes):
        self.origin = eye
        self.axes = axes

    def basis(self):
        return self.origin,self.axes[0],-self.axes[1],self.axes[2]


def snapshot(canvas,outdoor):
    viewer = getattr(canvas,"_site_viewer" if outdoor else "_room_viewer",None)
    if viewer is None or not viewer.isVisible():
        raise ValueError("Open the 3D viewer and position its camera first.")
    if outdoor:
        parts = list(viewer._parts())
        if not parts:
            raise ValueError("Load a site or exterior model first.")
        transforms = [tuple(o.get(k) for k in ("name","scale","rot","ox","oy","oz")) for o in viewer.objs]
        site = viewer.site
        scene = "site:"+str(((site["lat"],site["lon"]) if site else None,transforms))
        cam = viewer.cam
    else:
        if viewer.mesh is None:
            raise ValueError("Load a room model first.")
        parts = viewer._parts()
        vertices = viewer.mesh[0]
        digest = hashlib.sha256(vertices[::max(1,len(vertices)//512)].tobytes()).hexdigest()
        scene = "room:"+str(viewer.name)+":"+digest
        cam = viewer.eye.camera()
    eye,r,u,f = cam.basis()
    return parts,scene,eye,np.array([r,-np.asarray(u),f])


def site_mesh(parts):
    """Convert the site once. Use nearest surfaces for depth, including pole views."""
    import viewer3d
    vs,fs,cs = [],[],[]
    offset = 0
    for part in parts:
        mesh = viewer3d.as_mesh(part[0])
        vertices = np.asarray(mesh.v,np.float32).reshape(-1,3)
        faces = np.asarray(mesh.f,np.int32).reshape(-1,3)
        if not len(faces):
            continue
        colors = np.asarray(mesh.c,np.uint8).reshape(len(faces),-1)[:,:3]
        if len(part)>2 and part[2] is not None:
            keep = np.any(vertices[faces,2]>=part[2],axis=1)
            faces,colors = faces[keep],colors[keep]
        vs.append(vertices)
        fs.append(faces+offset)
        cs.append(colors)
        offset += len(vertices)
    if not fs:
        raise ValueError("The site has no visible triangles.")
    return tuple(np.concatenate(group) for group in (vs,fs,cs))


def capture(cad,face,n):
    import zbuf
    parts,scene,eye,base = cad
    cam = Camera(eye,p.AXES[face]@base)
    data = {"private":True}
    color = zbuf._rgb(zbuf.render(parts,cam,n,n,depth_out=data))
    z = data.get("z",np.full((n,n),np.inf,np.float32))
    # A shared log scale keeps depth consistent where two cameras overlap.
    slope = 30 if scene.startswith("site:") else 50
    depth = np.where(np.isfinite(z),np.clip(255-slope*np.log(np.maximum(z,.3)/.3),1,255),0).astype(np.uint8)
    return color,depth,sl.View(scene,z,eye,cam.axes,p.FOV)


def quote(key,model,tier,cad,memory,count=6,extra=0):
    import cloud_client as cloud
    import render_pricing
    opts = dict(tier=tier,ratio="1:1")
    refs = [p.png(np.zeros((64,64,3),np.uint8))]*(2+int(cad)+int(memory)+extra)
    body = cloud.image_body(model,"Panorama perspective view",refs,1,"1024x1024",opts)
    return render_pricing.describe(cloud.estimate(key,model,body,tier=tier,opts=opts),count)


def signature(source,outdoor,model,tier,fov,cad,state,finishes=""):
    """Everything that decides how the six views look. A run is only continued when all of it is the same
    (panorama size is left out: it only changes the blending)."""
    parts = [sl.identity(source),bool(outdoor),str(model),str(tier),bool(state.get("memory")),str(finishes),
             [sl.identity(v) for v in state.get("approved",[]) if Path(v).is_file()]]
    digest = hashlib.sha256()
    if cad:
        sidecar = Path(str(source)+".scene.npz")
        parts += ["projection-v2", sl.identity(sidecar) if sidecar.is_file() else None]
        if state.get("memory"):
            for path in state.get("approved",[]):
                calibration = Path(str(path)+".scene.npz")
                if calibration.is_file():
                    parts.append(sl.identity(calibration))
        mesh,scene,eye,axes = cad
        parts += ["cad",scene,np.round(np.asarray(eye,float),3).tolist(),np.round(np.asarray(axes,float),4).tolist()]
        for data in mesh:
            digest.update(np.ascontiguousarray(data).tobytes())
    else:
        parts += ["photo",fov]
    digest.update(json.dumps(parts).encode())
    return digest.hexdigest()


def finished_view(folder,n=None):
    """The finished picture of one direction, or None when it is missing or unreadable."""
    try:
        with Image.open(Path(folder)/"face.png") as im:
            image = np.asarray(im.convert("RGB"))
    except (OSError,ValueError,SyntaxError):
        return None
    return image if n is None or image.shape[:2]==(n,n) else None


def unfinished(outputs,sig):
    """The newest run of exactly this job that has finished views but no panorama: (folder, views done)."""
    found = []
    for job in Path(outputs).glob("MOT 360 */job.json"):
        root = job.parent
        try:
            if json.loads(job.read_text(encoding="utf-8")).get("signature")!=sig or (root/"MOT 360.jpg").exists():
                continue
            done = 0
            while done<6 and finished_view(root/p.NAMES[done]) is not None:
                done += 1
            if done:
                found.append((job.stat().st_mtime,str(root),done))
        except (OSError,ValueError,AttributeError):
            continue
    if not found:
        return None,0
    _,root,done = max(found)
    return Path(root),done


def remember(root,sig):
    (Path(root)/"job.json").write_text(json.dumps(dict(signature=sig)),encoding="utf-8")


def render(canvas,source,root,outdoor,model,tier,width,fov,cad,state,key,stop,progress,locked=None):
    import cloud_client as cloud
    import scene_memory as sm
    import scene_v2
    import mot_studio_render as M
    root = Path(root)
    from mot_twin import finish_prompt
    finishes = finish_prompt(getattr(canvas, "store", None))
    stamp = sl.identity(source)
    if cad and isinstance(cad[0],list):
        cad = (site_mesh(cad[0]),*cad[1:])
    frames = []
    original = p.read(source)
    ref = p.png(original)
    n = 1024 if tier=="1K" else 2048
    native = sl.native(source)
    if native and not cad and not locked:
        fov = math.degrees(2*math.atan(.5/native.f))
    source_view = native
    if not locked and not cad and not native and state.get("memory"):
        source_view = scene_v2.reconstruction(source,Path(M.DATA_DIR)/"object_memory",progress,fov)
    sheet = None
    def check():
        if stop.is_set():
            raise RuntimeError("Stopped. Completed views are saved in "+str(root))
        if sl.identity(source)!=stamp:
            raise ValueError("The approved render changed during generation.")
    for index,name in enumerate(p.NAMES):
        if locked and index!=locked[0]:
            continue
        check()
        done = None if locked else finished_view(root/name,n)
        if done is not None:                                  # already paid for in an earlier try of this same job
            progress(f"{index+1}/6 · {name} already done")
            frames.append(done)
            continue
        progress(f"{index+1}/6 · Preparing {name}")
        folder = root/name
        folder.mkdir(exist_ok=True)
        path = str(folder/"view.png")
        depth = None
        color = None
        view = None
        if locked:
            import cv2
            import pano_lock
            _,accepted,selected = locked
            cad = True
            color = p.read(path)
            depth = np.asarray(Image.open(folder/"depth.png").convert("L"))
            view = sl.native(path)
            if view is None:
                raise ValueError("Camera data changed. Scan again.")
            guide,used = project(color,view,[selected,source])
            mask = np.zeros((n,n),np.float32)
            rays = p.square_rays(n,index)
            for j,other in accepted.items():
                if abs(index-j)==0 or np.dot(p.AXES[index,2],p.AXES[j,2])!=0:
                    continue
                pixels,alpha = p.project(rays,p.read(other),p.AXES[j],p.TAN)
                use = alpha>mask
                guide[use] = pixels[use]
                mask[use] = alpha[use]
            # The exact CAD image remains intact. Overlap and edge constraints
            # are carried by a separate guide, even after a rejected generation.
            refs = [Path(path).read_bytes(),ref,(folder/"depth.png").read_bytes(),
                    p.png(pano_lock.compare(guide,depth))]
            if selected!=source:
                refs.append(p.png(p.read(selected)))
        else:
            if cad:
                color,depth,view = capture(cad,index,n)
            elif source_view:
                view = sl.View(source_view.scene,np.full((n,n),np.inf,np.float32),source_view.eye,
                               p.AXES[index]@source_view.axes,p.FOV)
            guide,mask = p.guide(index,n,frames,None if cad else original,fov,color)
            guide_png = p.png(guide)
            Path(path).write_bytes(guide_png)
            if view:
                sl.save_view(path,view.scene,view.z,view.eye,view.axes,p.FOV)
                if not cad and not native:
                    sl.save_view(path,source_view.scene,source_view.z,source_view.eye,source_view.axes,fov,".source.npz")
            refs = [guide_png,ref]
            if cad:
                extra = list(state.get("approved",[])) if state.get("memory") else []
                hint,used = project(guide,view,[source]+extra,mask)
                if used.any():
                    refs[0] = p.png(hint)
                refs.append(p.png(depth))
                (folder/"depth.png").write_bytes(refs[-1])
        if cad:
            if locked:
                used &= mask == 0
            progress(f"{name} · {used.mean():.1%} covered by projected finishes")
        memory = ""
        if state.get("memory"):
            check()
            rows = sm.prepare(canvas,key,source,path,outdoor,progress,state)
            memory = sm.guidance(rows)
            if sheet is None:
                from PIL import ImageDraw
                objects = [o for o in rows if o.get("origin")][:12]
                sheet = b""
                if objects:
                    grid = Image.new("RGB",(4*320,((len(objects)+3)//4)*340),"#16191b")
                    draw = ImageDraw.Draw(grid)
                    active = None
                    for i,item in enumerate(objects):
                        if active!=item["origin"]:
                            active = item["origin"]
                            photo = Image.fromarray(p.read(active))
                        box = [round(x*size) for x,size in zip(item["box"],photo.size*2)]
                        crop = photo.crop(box)
                        if min(crop.size)<1:
                            continue
                        crop.thumbnail((316,312))
                        x,y = i%4*320,i//4*340
                        grid.paste(crop,(x+(320-crop.width)//2,y+(312-crop.height)//2))
                        draw.text((x+5,y+315),str(i+1),fill="white")
                    sheet = p.png(np.asarray(grid))
            if sheet:
                refs.append(sheet)
                memory += f"\nPicture {len(refs)} is the numbered identity sheet matching the list. Never draw its labels or layout."
        direction = ("straight forward","90 degrees right","behind the starting camera","90 degrees left",
                     "straight up, front at bottom","straight down, front at top")[index]
        scene = "exterior" if outdoor else "interior"
        prompt = (f"Produce ONE square rectilinear 108 degree horizontal and vertical field of view photograph of this {scene}, "
                  f"looking {direction}. Rotate around a fixed eye. No translation, fisheye, panorama layout, borders, text or collage. "
                  "Picture 1 is the target projection. Exactly continue any photographic edge strips, lines and light. "
                  "Picture 2 is the approved appearance reference. Do not copy its composition or duplicate objects. "
                  + ("Match the CAD geometry in picture 1. Picture 3 gives its depth, near white. Replace clay surfaces with matching finishes. "
                     if cad else "Fill blank grey regions with plausible unseen surroundings of this same place. Keep existing pixels aligned. ")
                  +memory+finishes)
        check()
        if cad and used.any():
            prompt += (f" Picture {4 if locked else 1} includes reprojected finishes. Keep them aligned "
                       "with the geometry and complete uncovered areas without copying projection artifacts.")
        if locked:
            prompt += ("\nGeometry lock. Picture 1 fixes perspective and silhouettes. Picture 4 shows lime depth edges and any approved overlap strips. "
                       "Keep every wall, opening, stair, column, roof and ground boundary on those edges. Continue adjacent finishes across seams. "
                       "Never render guide lines. Do not change the camera or invent openings.")
            if selected!=source:
                prompt += " Use picture 5 for the appearance of this direction."
        result = cloud.generate(key,model,prompt,refs,secrets.randbelow(2**31),"1024x1024",
                                lambda msg:progress(f"{index+1}/6 · {name} · {msg}"),dict(tier=tier,ratio="1:1"))
        if not result:
            raise RuntimeError("No image returned for "+name)
        with Image.open(io.BytesIO(result[0])) as im:
            if abs(im.width/im.height-1)>.04:
                raise ValueError("The model did not return a square "+name+" view.")
            image = np.asarray(im.convert("RGB").resize((n,n),Image.Resampling.LANCZOS))
        image = p.balance(image,guide,mask)
        if index==0 and not cad:
            alpha = mask[:,:,None]
            image = np.rint(image*(1-alpha)+guide*alpha).astype(np.uint8)
        if locked:
            from uuid import uuid4
            dest = folder/("take-"+uuid4().hex+".png")
            dest.write_bytes(p.png(image))
            return str(dest)
        part = folder/"face.part"
        part.write_bytes(p.png(image))
        part.replace(folder/"face.png")                       # never leave half a picture to be reused
        frames.append(image)
    check()
    progress("Blending six overlapping views…")
    out = p.stitch(frames,width,progress)
    dest = root/"MOT 360.jpg"
    Image.fromarray(out).save(dest,quality=96,subsampling=0)
    return str(dest)
