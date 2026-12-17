"""Track a local still against the shot and restore supported texture on NVIDIA GPUs."""
import os
import time
import subprocess
import tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import cv2 as cv
import numpy as np


def small(y):
    h,w = y.shape
    ratio = min(1.,800/max(w,h))
    return cv.resize(y,(round(w*ratio),round(h*ratio)),interpolation=cv.INTER_AREA)


def transform(a,b):
    if len(a)<15:
        return None
    m,mask = cv.findHomography(a,b,cv.RANSAC,2.,maxIters=400)
    if m is None or mask.sum()<max(15,len(a)*.42):
        return None
    keep = mask.ravel().astype(bool)
    if cv.contourArea(cv.convexHull(a[keep]))<1800:
        return None
    return m,keep


def scale(small_shape,large_shape):
    y,x = np.array(large_shape)/small_shape
    return np.array([[x,0,(x-1)/2],[0,y,(y-1)/2],[0,0,1.]])


class Tracker:
    def __init__(self,paths):
        self.flow = cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_ULTRAFAST)
        self.grid = np.meshgrid((np.arange(128,dtype=np.float32)+.5)/128,(np.arange(96,dtype=np.float32)+.5)/96)
        self.paths = paths
        self.orb = cv.ORB_create(1500,fastThreshold=9)
        self.ref = None
        self.points = None
        self.misses = 0
        self.prev = None

    def match(self,frame):
        k,d = self.orb.detectAndCompute(frame,None)
        if d is None:
            return False
        best = 0
        for path in self.paths:
            if self.ref is None:
                try:
                    image = cv.imdecode(np.fromfile(path,np.uint8),cv.IMREAD_GRAYSCALE)
                except (OSError,cv.error):
                    continue
                if image is None or min(image.shape)<32:
                    continue
                thumb = cv.resize(image,(frame.shape[1],frame.shape[0]),interpolation=cv.INTER_AREA)
                p,b = self.orb.detectAndCompute(thumb,None)
            else:
                image,thumb,p,b = self.ref
            if b is None or len(b)<2:
                continue
            matches = [i for i,j in cv.BFMatcher(cv.NORM_HAMMING).knnMatch(d,b,k=2)
                       if i.distance < .77*j.distance]
            a = np.float32([k[i.queryIdx].pt for i in matches])
            r = np.float32([p[i.trainIdx].pt for i in matches])
            fit = transform(a,r)
            if fit and fit[1].sum()>best:
                _,keep = fit
                best = keep.sum()
                self.points = a[keep][:300],r[keep][:300]
                self.path = path
                chosen = image,thumb,p,b
        if best:
            self.misses = 0
            self.ref = chosen
            self.paths = [self.path]
        return bool(best)

    def matrix(self,y):
        f = small(y)
        if self.points is None:
            if self.misses%10 or not self.match(f):
                self.misses += 1
                return None
        a,r = self.points
        thumb = self.ref[1]
        # Follow visible landmarks between frames. Refine local offsets against
        # the original below, without blending pixels from successive frames.
        if self.prev is None:
            pts,good = a,np.ones(len(a),dtype=bool)
        else:
            pts,mask,diff = cv.calcOpticalFlowPyrLK(self.prev,f,a,None,winSize=(19,19),maxLevel=2)
            good = (mask.ravel()!=0)&(diff.ravel()<18)
        fit = transform(pts[good],r[good])
        if not fit:
            self.points = self.prev = None
            self.misses = 0
            return None
        m,keep = fit
        self.prev = f
        self.points = pts[good][keep],r[good][keep]
        # Skip implausible perspective changes and cuts.
        h,w = f.shape
        corners = np.float32([[0,0],[w,0],[w,h],[0,h]])
        polygon = cv.perspectiveTransform(corners[None],m)[0]
        if not cv.isContourConvex(polygon) or not .10*thumb.size<cv.contourArea(polygon,oriented=True)<6*thumb.size:
            self.points = self.prev = None
            return None
        full = scale(thumb.shape,self.ref[0].shape) @ m @ np.linalg.inv(scale(f.shape,y.shape))
        warped = cv.warpPerspective(thumb,m,(w,h),flags=cv.INTER_LINEAR|cv.WARP_INVERSE_MAP,
                                    borderMode=cv.BORDER_REPLICATE)
        field = self.flow.calc(f,warped,None)
        # Check local parallax against the perspective fit. Ignore a local
        # displacement if it makes the neighbourhood less like this frame.
        field = cv.resize(field,(128,96),interpolation=cv.INTER_AREA)
        x,y = self.grid
        x = x*w-.5
        y = y*h-.5
        def residual(dx,dy):
            sample = cv.remap(warped,x+dx,y+dy,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
            return cv.blur(cv.absdiff(base,sample),(3,3))
        base = cv.remap(f,x,y,cv.INTER_LINEAR)
        worse = residual(field[:,:,0],field[:,:,1]).astype(np.int16)-residual(0,0)
        field *= np.clip(1.25-worse*.25,0.,1.).astype(np.float32)[:,:,None]
        np.clip(field,-5,5,out=field)
        field *= (y.shape[1]/w,y.shape[0]/h)
        return np.ascontiguousarray(full,dtype=np.float32),field


def motion_pair(flow,a,b,w,h):
    """Map each frame to its neighbour, rejecting cuts and inconsistent motion."""
    if cv.absdiff(a,b).mean()>34:
        return None,None
    ab = flow.calc(a,b,None)
    ba = flow.calc(b,a,None)
    y,x = np.indices(a.shape,dtype=np.float32)
    def checked(fwd,rev):
        back = cv.remap(rev,x+fwd[:,:,0],y+fwd[:,:,1],cv.INTER_LINEAR)
        err = cv.magnitude(*(fwd+back).transpose(2,0,1))
        field = cv.resize(fwd,(128,96),interpolation=cv.INTER_AREA)
        field *= (w/a.shape[1],h/a.shape[0])
        field[cv.resize(err,(128,96),interpolation=cv.INTER_AREA)>.8] = 1000
        return field
    return checked(ab,ba),checked(ba,ab)


def compose_motion(first,second,w,h,first_steps=1,second_steps=1):
    """Follow the first displacement into the next field. Never bridge a cut."""
    if first is None or second is None:
        return None
    rows,cols = first.shape[:2]
    y,x = np.indices((rows,cols),dtype=np.float32)
    second_at = cv.remap(second,x+first[:,:,0]*(cols/w),y+first[:,:,1]*(rows/h),
                         cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT,borderValue=(1000,1000))
    combined = first+second_at
    # Reject reversals, accelerated foreground and occlusions rather than
    # transporting a texture two frames along a guessed trajectory.
    # Compare per-frame velocity when one field spans two intervals.
    error = cv.absdiff(first if first_steps==1 else first/first_steps,
                       second_at if second_steps==1 else second_at/second_steps)
    bad = (error[:,:,0]+error[:,:,1]>max(2.5,max(w,h)/500))
    combined[bad] = 1000
    return combined


class DetailAnchor:
    """Keep one sharp, unprocessed frame and track back to it through short soft spells."""
    def __init__(self):
        self.source = None
        self.age = 0
        self.field = None
        self.score = 0.

    @staticmethod
    def detail(y):
        # Sample native pixels. Limit extreme responses from noise and hard edges.
        step = max(2,max(y.shape)//192)
        core = y[1:-1:step,1:-1:step].astype(np.int16)
        lap = 4*core-y[:-2:step,1:-1:step]-y[2::step,1:-1:step]
        lap -= y[1:-1:step,:-2:step].astype(np.int16)+y[1:-1:step,2::step]
        return float(np.minimum(np.abs(lap),24).mean())

    def track(self,y,back,radius):
        score = self.detail(y)
        if (self.source is None or back is None or radius<2 or self.age>=18
                or score>=self.score*1.03 or (self.age>=5 and score>=self.score*.985)):
            self.source,self.score,self.age,self.field = y,score,0,None
            return None
        h,w = y.shape
        self.field = back if not self.age else compose_motion(back,self.field,w,h,second_steps=self.age)
        self.age += 1
        # Do not supply a duplicate vote inside the normal window.
        if self.age>4 and score<self.score*.96:
            return self.source,self.field,self.age
        return None


class SurfaceTracker:
    """Follow patches to a clean source keyframe, independent of the image warp."""
    def __init__(self,w,h,fps):
        self.life = max(9,min(18,round(fps*.46)))
        self.w,self.h = w,h
        scale = min(1.,960/max(w,h))
        self.size = round(w*scale),round(h*scale)
        self.scale = np.float32([w/self.size[0],h/self.size[1]])
        self.grid = np.stack(np.meshgrid((np.arange(64)+.5)*self.size[0]/64-.5,
                                        (np.arange(48)+.5)*self.size[1]/48-.5),axis=-1).astype(np.float32)
        self.key = None
        self.identity = np.eye(3,dtype=np.float32)

    def reset(self,thumb,y):
        self.key = self.prev = thumb
        self.plane = y.copy()
        self.plane.flags.writeable = False
        self.guess = self.grid.copy()
        self.age = 0

    def track(self,y):
        thumb = cv.resize(y,self.size,interpolation=cv.INTER_AREA)
        # Judge cuts on coarse structure. Fine stone can change substantially
        # after a small pan even though the same wall remains in view.
        if (self.key is None or self.age>=self.life or
                cv.absdiff(cv.resize(thumb,(64,48),interpolation=cv.INTER_AREA),
                           cv.resize(self.prev,(64,48),interpolation=cv.INTER_AREA)).mean()>24):
            self.reset(thumb,y)
            return None
        self.prev = thumb
        self.age += 1
        # Track directly to the keyframe to avoid accumulating small errors.
        # A median field follows a surface instead of individual flickering pixels.
        pts = self.grid.reshape(-1,1,2)
        def follow(a,b,p,q):
            return cv.calcOpticalFlowPyrLK(a,b,p,q,winSize=(19,19),maxLevel=1,
                flags=cv.OPTFLOW_USE_INITIAL_FLOW,criteria=(cv.TERM_CRITERIA_COUNT|cv.TERM_CRITERIA_EPS,10,.03))
        moved,ok,err = follow(thumb,self.key,pts,self.guess.copy().reshape(-1,1,2))
        back,valid,_ = follow(self.key,thumb,moved,pts.copy())
        delta = (moved-pts).reshape(self.grid.shape)
        middle = cv.medianBlur(delta,3)
        good = ((ok*valid).ravel()!=0)&(err.ravel()<17)&(np.linalg.norm(back-pts,axis=2).ravel()<1.1)
        good = good.reshape(delta.shape[:2]) & (np.linalg.norm(delta-middle,axis=2)<2.5)
        if good.mean()<.11:
            self.reset(thumb,y)
            return None
        self.guess = self.grid+middle
        field = (.82*middle+.18*delta)*self.scale
        field[~good] = 0
        # Interpolate only through reliable patches. Mark holes after resizing.
        field = cv.resize(field,(128,96))
        field[cv.resize(good.astype(np.float32),(128,96))<.99] = 1000
        fade = min(1.,(self.life-self.age)/4.)
        return self.plane,self.identity,field,-2,fade



class OriginalLock:
    """Track directly into the original on a sparse grid, accepting only rigid patches."""
    def __init__(self,w,h):
        self.size = w,h
        self.previous = None

    def track(self,tracker,still):
        if still is None:
            self.previous = None
            return None
        original,thumb = tracker.ref[:2]
        f = tracker.prev
        h,w = f.shape
        full,offsets = still
        if self.previous is None:
            self.grid = np.stack(np.meshgrid((np.arange(48)+.5)*w/48-.5,
                                (np.arange(32)+.5)*h/32-.5),axis=-1).astype(np.float32)
        ratio = np.float32(self.size)/[w,h]
        points = self.grid
        projection = scale(f.shape,original.shape)
        local = np.linalg.inv(projection) @ full @ scale(f.shape,self.size[::-1])
        guess = cv.perspectiveTransform(points+cv.resize(offsets,(48,32))/ratio.astype(np.float32),local)
        if self.previous is not None:
            valid,prior = self.previous
            guess[valid] = prior[valid]
        # Match limited-range video against the full-range still.
        live = cv.convertScaleAbs(f,alpha=255/219,beta=-16*255/219)
        def follow(a,b,p,q):
            return cv.calcOpticalFlowPyrLK(a,b,p.reshape(-1,1,2),q.reshape(-1,1,2),winSize=(19,19),maxLevel=2,
                flags=cv.OPTFLOW_USE_INITIAL_FLOW,criteria=(cv.TERM_CRITERIA_COUNT|cv.TERM_CRITERIA_EPS,10,.03))
        target,ok,error = follow(live,thumb,points,guess.copy())
        back,rev,_ = follow(thumb,live,target,points.copy())
        target,back = target.reshape(points.shape),back.reshape(points.shape)
        ok,rev,error = [v.reshape(32,48,1) for v in (ok,rev,error)]
        delta = target-points
        stable = cv.medianBlur(delta,3)
        valid = ((ok*rev)[...,0]!=0)&(error[...,0]<14)&(np.linalg.norm(back-points,axis=2)<.8)
        # Independent motion and depth boundaries fall back to the short tracks.
        valid &= np.linalg.norm(stable-delta,axis=2)<.85
        self.previous = valid,points+stable
        if valid.mean()<.05:
            self.previous = None
            return None
        displacement = (.80*stable+.20*delta)*ratio.astype(np.float32)
        field = cv.resize(displacement,(128,96))
        field[cv.resize(valid.astype(np.float32),(128,96))<.99] = 1000
        return np.ascontiguousarray(scale(self.size[::-1],original.shape),np.float32),field


class SurfaceBlend:
    """Start the next patch track before the previous one expires."""
    def __init__(self,w,h,fps):
        self.args = w,h,fps
        self.current = SurfaceTracker(*self.args)
        self.next = None

    def patches(self,plane):
        old = self.current.track(plane)
        if old is None:
            self.next = None
            return []
        if self.current.age < self.current.life-4:
            return [old]
        if self.next is None:
            self.next = SurfaceTracker(*self.args)
        new = self.next.track(plane)
        if old[-1]<=0:
            self.current,self.next = self.next,None
            return [new] if new else []
        if new is None:
            return [old]
        return [old,(*new[:-1],1.-old[-1])]


class Window:
    """Four-frame lookahead with immutable luma planes shared by both CUDA lanes."""
    def __init__(self,w,h,flow):
        self.w,self.h,self.flow = w,h,flow
        self.frames = []
        self.identity = np.eye(3,dtype=np.float32)
        self.links = []
        self.anchor = DetailAnchor()

    def add(self,frame,matrix):
        w,h = self.w,self.h
        y = frame[:w*h].reshape(h,w)
        thumb = cv.resize(y,(min(w,448),min(h,288)),interpolation=cv.INTER_AREA)
        # Only the output copy is writable. Workers can reuse these source
        # planes across consecutive jobs without re-uploading them.
        frame.flags.writeable = False
        y.flags.writeable = False
        neighbors = []
        back_to_prev,radius = None,1
        if self.frames:
            ahead,behind = motion_pair(self.flow,self.frames[-1][2],thumb,w,h)
            radius = 1
            if ahead is not None:
                # Distant samples are useful only on well-tracked slow motion.
                speed = cv.magnitude(ahead[:,:,0],ahead[:,:,1])
                if np.mean(speed<9)>.78:
                    radius = 4 if np.mean(speed<3)>.88 else 3
                elif np.mean(speed<16)>.7:
                    radius = 2
            back_to_prev = behind
            self.links.append((ahead,behind,radius))
            for distance,older in enumerate(reversed(self.frames),1):
                if distance>1:
                    if any(link[2]<distance for link in self.links[-distance:]):
                        break
                    forward,back,_ = self.links[-distance]
                    if forward is None:
                        break
                    ahead = compose_motion(forward,ahead,w,h,second_steps=distance-1)
                    behind = compose_motion(behind,back,w,h,first_steps=distance-1)
                if ahead is None or behind is None:
                    break
                older[3].append((y,self.identity,ahead,distance))
                neighbors.append((older[0][:w*h],self.identity,behind,distance))
        anchor = self.anchor.track(y,back_to_prev,radius)
        if anchor is not None:
            source,field,age = anchor
            neighbors.append((source,self.identity,field,age))
        self.frames.append((frame,matrix,thumb,neighbors))
        if len(self.frames)==5:
            return self.pop()

    def pop(self):
        if self.links:
            self.links.pop(0)
        frame,matrix,_,neighbors = self.frames.pop(0)
        return frame.copy(),(matrix,neighbors)


def upscale_size(w,h,opts):
    """Reconstruct up to 4K. Leave native, downscaled and restored sizes alone."""
    height = (0,1080,2160,2160)[opts["size"]]
    if not height or opts.get("restore_size"):
        return None
    width = height*16//9
    if h>w:
        width,height = height,width
    ratio = min(width/w,height/h)
    if ratio<=1:
        return None
    return tuple(max(2,2*int(n*ratio/2+.5)) for n in (w,h))


def prediction_luma(frame,w,h):
    """Comfy decodes full-range BGR. Match the source's limited-range Y plane."""
    gray = cv.cvtColor(frame,cv.COLOR_BGR2GRAY)
    if gray.shape!=(h,w):
        gray = cv.resize(gray,(w,h),interpolation=cv.INTER_LINEAR)
    return cv.convertScaleAbs(gray,alpha=219/255,beta=16)


def render(exe,clip,args,dest,opts,progress,stopped):
    import engine, fusion_cuda, mot_enhance
    start = time.monotonic()
    paths = opts.get("references") or []
    temporal = opts.get("protect",True) and opts.get("fusion_temporal",False)
    flow = cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_ULTRAFAST)
    tracker = Tracker(paths)
    cap = cv.VideoCapture(str(clip["path"]))
    w,h = (int(cap.get(prop)) for prop in (cv.CAP_PROP_FRAME_WIDTH,cv.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv.CAP_PROP_FPS)
    cap.release()
    if os.name!="nt" or min(w,h)<64 or not 0<fps<=240 or w%2 or h%2:
        return False
    base = [exe,"-v","error","-nostdin"]
    flags = getattr(subprocess,"CREATE_NO_WINDOW",0)
    dual = engine.want_both_gpus()
    prediction = opts.get("_seed_sections")
    scale = ""
    target = upscale_size(w,h,opts) if temporal else None
    if prediction:
        # Keep native source detail when inference ran at a smaller size.
        aw,ah = opts["_seed_size"]
        if aw*ah>w*h:
            w,h = aw,ah
            scale = f",scale={w}:{h}:flags=bicubic"
    if target==(w,h):
        target = None
    ow,oh = target or (w,h)
    progress("Fusion V7 · matching original image…")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp, ExitStack() as stack:
        out = str(Path(tmp)/"result.mp4")
        def launch(cmd,**kwargs):
            proc = subprocess.Popen(base+cmd,creationflags=flags,stderr=subprocess.DEVNULL,**kwargs)
            def close():
                if proc.poll() is None:
                    proc.kill()
                proc.wait()
                if proc.stdout: proc.stdout.close()
                if proc.stdin and not proc.stdin.closed:
                    try: proc.stdin.close()
                    except OSError: pass
            stack.callback(close)
            return proc
        if prediction:
            import mot_detail
            sections = mot_detail.Sections(prediction)
            stack.callback(sections.release)
            fixed = np.eye(3,dtype=np.float32)
            zero = np.zeros((96,128,2),np.float32)
        size = w*h*3//2
        reader = launch(args+["-an","-vf",f"fps={fps}"+scale,"-pix_fmt","yuv420p","-f","rawvideo","-"],stdout=subprocess.PIPE)
        # Trim the audio input only. The decoded video already has the exact
        # frame count and applying -t again can cut off a rounded output frame.
        sound = list(args)
        if "-t" in sound:
            duration = sound.pop(sound.index("-t")+1)
            sound.remove("-t")
            sound = ["-t",duration]+sound
        devices,lanes,queue = [],[],[]
        writer = None
        used = total = matched = 0
        window = Window(w,h,flow)
        stabilize = temporal and opts.get("drift",opts["style"]==1)
        lock = OriginalLock(w,h) if stabilize and paths else None
        surfaces = SurfaceBlend(w,h,fps) if stabilize else None
        amount = (.65,.82,.42)[opts["style"]]
        if opts.get("fusion_detail")=="sharp":
            amount *= .72
        elif opts.get("fusion_detail")=="soft" and not opts.get("fusion_motion"):
            amount = min(.85,amount*1.08)
        # Keep the pipe to NVENC moving while the next motion fields are
        # computed. A single bounded writer retains presentation order.
        writes = []
        def send(frame,future):
            if future:
                frame = future.result()
            writer.stdin.write(memoryview(frame))
        def flush():
            if len(writes)>=3:
                writes.pop(0).result()
            writes.append(sender.submit(send,*queue.pop(0)))
        pending = []
        active = [[],[]]
        def dispatch():
            nonlocal used
            for frame,matrix in pending:
                if surfaces:
                    plane = frame[:w*h].reshape(h,w)
                    matrix[1].extend(surfaces.patches(plane))
                if prediction:
                    ok,estimate = sections.read()
                    if not ok:
                        raise RuntimeError("SeedVR2 returned too few frames.")
                    # Only compare matching indices. Never feed AI pixels back
                    # into the source tracker, motion fields or detail anchor.
                    matrix[1].append((prediction_luma(estimate,w,h),fixed,zero,-1))
                future = None
                if matrix is not None:
                    # Prefer alternating GPUs for cache locality. Shift work
                    # when a busy device still has outstanding frames.
                    lane = used%len(devices)
                    if len(devices)==2:
                        for tasks in active:
                            tasks[:] = [t for t in tasks if not t.done()]
                        if len(active[lane])>len(active[1-lane]):
                            lane = 1-lane
                    future = lanes[lane].submit(devices[lane].apply,frame,matrix,amount)
                    if len(devices)==2:
                        active[lane].append(future)
                    used += 1
                queue.append((frame,future))
            pending.clear()
            while len(queue)>len(devices):
                flush()
        while True:
            if stopped():
                raise RuntimeError("Stopped.")
            frame = np.empty(size,np.uint8)
            n = reader.stdout.readinto(frame)
            if n==0: break
            if n!=size: raise OSError("Incomplete frame")
            y = frame[:w*h].reshape(h,w)
            matrix = tracker.matrix(y) if paths else None
            if lock is not None:
                patch = lock.track(tracker,matrix)
                if patch is not None:
                    matrix = (*matrix,patch)
            matched += int(matrix is not None)
            if writer is None:
                if matrix is None and not temporal:
                    return False
                if matrix is None:
                    paths = []
                for i in range(2 if dual else 1):
                    device = fusion_cuda.Device(i,tracker.ref[0] if tracker.ref else np.zeros((1,1),np.uint8),w,h,target)
                    stack.callback(device.close)
                    devices.append(device)
                    lanes.append(stack.enter_context(ThreadPoolExecutor(max_workers=1)))
                vf = mot_enhance.filters(dict(opts,motion_finished=True,size=0 if target and opts["size"]!=3 else opts["size"]))
                if opts["style"]==2:
                    vf = "hqdn3d=1.1:0.9:1.0:0.8,"+vf
                codec = "hevc_nvenc" if opts["size"]==3 else "h264_nvenc"
                writer = launch(["-f","rawvideo","-pix_fmt","yuv420p","-s",f"{ow}x{oh}","-r",str(fps),
                                 "-i","pipe:0",*sound,"-map","0:v:0","-map","1:a:0?","-vf",vf,
                                 "-c:v",codec,"-gpu","1" if dual else "0","-preset","p4","-cq","15","-b:v","0",
                                 "-c:a","aac","-b:a","192k","-movflags","+faststart",out],stdin=subprocess.PIPE)
                sender = stack.enter_context(ThreadPoolExecutor(max_workers=1))
            if temporal:
                ready = window.add(frame,matrix)
                if ready is not None:
                    pending.append(ready)
            else:
                pending.append((frame,(matrix,[]) if matrix is not None else None))
            total += 1
            if len(pending)==len(devices):
                dispatch()
            if total%8==2:
                fps_now = total/max(.01,time.monotonic()-start)
                if "_meter" in opts:
                    opts["_meter"]["speed"] = f"Fusion {fps_now:.1f} fps"
                progress(f"Fusion V7 · {len(devices)} GPU · {matched}/{total} image matches · {fps_now:.1f} fps")
        while window.frames:
            pending.append(window.pop())
            if len(pending)==len(devices):
                dispatch()
        dispatch()
        if prediction and total!=opts["_seed_count"]:
            raise RuntimeError("Source and SeedVR2 frame counts differ.")
        if reader.wait() or writer is None:
            raise OSError("Video decoding failed")
        while queue: flush()
        for task in writes: task.result()
        writer.stdin.close()
        if writer.wait() or not Path(out).stat().st_size:
            raise OSError("Video encoding failed")
        if stopped(): raise RuntimeError("Stopped.")
        progress(f"Fusion V7 · {matched}/{total} frames matched on {len(devices)} GPU · {total/(time.monotonic()-start):.1f} fps")
        Path(out).rename(dest)
        return True
