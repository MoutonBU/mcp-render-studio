"""Motion-compensated detail recovery for SDR architecture footage."""
import subprocess
import tempfile

import cv2 as cv
import numpy as np


def blur(a,s):
    return cv.GaussianBlur(a,(0,0),s)


def detail(source, prediction=None):
    # Keep the source's low frequencies. Suppress over-sharpening at silhouettes.
    fine = source - blur(source,1.25)
    base = .55*fine + .18*(source-blur(source,2.6))
    if prediction is None:
        return np.clip(base,-13,13)
    residual = prediction-source
    mismatch = blur(np.abs(residual),2.2)
    confidence = 1/(1+(mismatch/36)**2)
    # A large unsupported change (e.g. a new opening in a wall) is unreliable.
    band = residual-.72*blur(residual,3.5)
    strength = blur(np.abs(fine),1.4)
    bound = np.minimum(65,4+5*strength)
    return np.clip(base*.28 + .97*confidence*np.clip(band,-bound,bound),-55,55)


class Sections:
    """Read each local AI segment once, blending only frames with the same source index."""
    def __init__(self, parts):
        self.parts = iter(parts)
        self.pending = next(self.parts,None)
        self.streams = []
        self.index = 0

    def read(self):
        i = self.index
        if self.pending and self.pending[0] == i:
            start,end,path = self.pending
            self.streams.append((start,end,cv.VideoCapture(str(path))))
            self.pending = next(self.parts,None)
        frames = []
        for start,end,stream in self.streams:
            ok,frame = stream.read()
            if not ok:
                return False,None
            frames.append(frame)
        if len(frames)==2:
            begin,end = self.streams[1][0],self.streams[0][1]
            t = (i-begin+1)/(end-begin+1)
            t = t*t*(3-2*t)
            result = cv.addWeighted(frames[0],1-t,frames[1],t,0.)
        elif frames:
            result = frames[0]
        else:
            return False,None
        self.index += 1
        while self.streams and self.streams[0][1] <= self.index:
            self.streams.pop(0)[2].release()
        return True,result

    def release(self):
        for _,_,stream in self.streams:
            stream.release()


def read_frame(source, ai, size):
    ok,bgr = source.read()
    if not ok:
        return None
    base = cv.cvtColor(cv.resize(bgr,size,interpolation=cv.INTER_LANCZOS4),cv.COLOR_BGR2YCrCb)
    y = base[:,:,0].astype(np.float32)
    pred = None
    if ai is not None:
        ok,frame = ai.read()
        if not ok:
            raise RuntimeError("Restored video ended before the source.")
        pred = cv.cvtColor(cv.resize(frame,size),cv.COLOR_BGR2GRAY).astype(np.float32)
    small = cv.resize(base[:,:,0],(max(32,size[0]//3),max(32,size[1]//3)),interpolation=cv.INTER_AREA)
    return base,y,small,detail(y,pred)


def align(flow,grid,cur,other):
    h,w = cur[1].shape
    delta = flow.calc(cur[2],other[2],None)
    delta *= (w/cur[2].shape[1], h/cur[2].shape[0])
    coords = cv.resize(delta,(w,h)) + grid
    def warp(plane):
        return cv.remap(plane,coords,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    error = warp(other[1])-cur[1]
    weight = .52*np.exp(-blur(np.abs(error),1.35)**2/110.)
    weight[np.abs(error)>22] = 0
    return weight,warp(other[3]),error


def stabilize(cur,neighbors,flow,grid):
    base,y,_,signal = cur
    total = np.ones_like(y)
    acc = signal.copy()
    for other in neighbors:
        if other is None:
            continue
        weight,other_signal,error = align(flow,grid,cur,other)
        acc += weight*(other_signal + np.clip(error,-6,6)*.38)
        total += weight
    value = y + acc/total
    margin = np.minimum(16,3+np.abs(signal)*.65)
    lo = cv.erode(y,None)-margin
    hi = cv.dilate(y,None)+margin
    out = base.copy()
    out[:,:,0] = np.clip(np.clip(value,lo,hi),0,255).round().astype(np.uint8)
    return cv.cvtColor(out,cv.COLOR_YCrCb2BGR)


def render(exe, src, parts, dest, size, fps, count, progress, stopped):
    if stopped():
        raise RuntimeError("Stopped.")
    source = cv.VideoCapture(str(src))
    ai = Sections(parts) if parts else None
    try:
        flow = cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_FAST)
        grid = np.stack(np.meshgrid(np.arange(size[0],dtype=np.float32),
                                    np.arange(size[1],dtype=np.float32)),axis=-1)
        command = [exe,"-v","error","-nostdin","-f","rawvideo","-pix_fmt","bgr24",
                   "-s",f"{size[0]}x{size[1]}","-r",str(fps),"-i","pipe:0","-i",str(src),
                   "-map","0:v:0","-map","1:a:0?","-c:v","libx264","-preset","veryfast",
                   "-crf","13","-pix_fmt","yuv420p","-c:a","copy","-movflags","+faststart","-t",str(count/fps),str(dest)]
        with tempfile.TemporaryFile() as errors, subprocess.Popen(command,stdin=subprocess.PIPE,
                stderr=errors,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0)) as job:
            try:
                prev = None
                cur = read_frame(source,ai,size)
                for i in range(count):
                    if stopped():
                        raise RuntimeError("Stopped.")
                    if cur is None:
                        raise RuntimeError("Source frame count mismatch.")
                    if i%4==0:
                        progress(f"Stabilising architectural detail · frame {i+1} of {count}")
                    nxt = read_frame(source,ai,size) if i+1<count else None
                    job.stdin.write(stabilize(cur,(prev,nxt),flow,grid).tobytes())
                    prev,cur = cur,nxt
                job.stdin.close()
                if job.wait(timeout=120):
                    errors.seek(0)
                    raise RuntimeError(errors.read().decode(errors="replace")[-300:])
            finally:
                if job.poll() is None:
                    job.kill()
    finally:
        source.release()
        if ai is not None:
            ai.release()
