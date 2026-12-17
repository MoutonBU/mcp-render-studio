"""Compare generated takes at their native size, before any finishing filters."""
import cv2 as cv
import numpy as np
from h3_quality import edge_score


def sky_grid(image):
    """Flag a high-frequency pink grid surrounded by smooth blue sky."""
    top = image[:image.shape[0]//4]
    if min(top.shape[:2])<64:
        return False
    coarse = cv.resize(top,(96,16),interpolation=cv.INTER_AREA).astype(np.int16)
    b,g,r = cv.split(coarse)
    sky = (b>g+8)&(g>r+5)&(g>80)
    if sky.mean()<.40:
        return False
    pink = (r>g+7)&(r>105)&(b>g-15)
    area = cv.blur(sky.astype(np.float32),(23,13))
    detail = cv.Laplacian(cv.cvtColor(top,cv.COLOR_BGR2GRAY),cv.CV_32F)
    energy = cv.resize(np.abs(detail),(96,16),interpolation=cv.INTER_AREA)
    match = pink & (area>.30) & (energy>8)
    return bool((cv.boxFilter(match.astype(np.float32),-1,(4,3),normalize=False)>=5).any())


def thumbnail(gray):
    h,w = gray.shape
    f = min(1,480/max(w,h))
    return cv.resize(gray,(max(1,round(w*f)),max(1,round(h*f))),interpolation=cv.INTER_AREA)


def stability(a,b,c):
    # Measure short-term changes after compensating for intentional camera motion.
    xy = cv.goodFeaturesToTrack(b,120,.012,7)
    if xy is None or len(xy)<12:
        return None
    prev,m1,e1 = cv.calcOpticalFlowPyrLK(b,a,xy,None,maxLevel=2)
    nxt,m2,e2 = cv.calcOpticalFlowPyrLK(b,c,xy,None,maxLevel=2)
    valid = (m1*m2).ravel()!=0
    if valid.sum()<10:
        return None
    accel = np.linalg.norm((prev+nxt-2*xy)[valid].reshape(-1,2),axis=1)
    jitter = np.median(accel)
    mismatch = np.median((e1+e2)[valid])*.5
    return float(np.clip(100-18*jitter-2.5*mismatch,0,100))


def fidelity(points,desc,reference):
    if desc is None:
        return None
    target,features = reference
    matches = [a for a,b in cv.BFMatcher(cv.NORM_HAMMING).knnMatch(desc,features,k=2)
               if a.distance<.77*b.distance]
    if len(matches)<10:
        return None
    src = np.float32([points[m.queryIdx].pt for m in matches])
    dst = np.float32([target[m.trainIdx].pt for m in matches])
    matrix,mask = cv.findHomography(src,dst,cv.RANSAC,2.5,maxIters=300)
    if matrix is None or mask.sum()<10:
        return None
    # Saturate coverage rather than rewarding a stationary camera indefinitely.
    return float(60*mask.mean()+40*min(1,mask.sum()/60))


class Rater:
    def __init__(self,paths):
        self.orb = cv.ORB_create(750,fastThreshold=10)
        self.refs = []
        for path in dict.fromkeys(paths):
            try:
                gray = cv.imdecode(np.fromfile(path,np.uint8),cv.IMREAD_GRAYSCALE)
                if gray is not None:
                    key,desc = self.orb.detectAndCompute(thumbnail(gray),None)
                    if desc is not None and len(desc)>=10:
                        self.refs.append((key,desc))
            except (OSError,cv.error,ValueError,TypeError):
                continue

    def measure(self,path):
        cap = None
        edges,motion,refs = [],[],[]
        grid_hits = 0
        try:
            cap = cv.VideoCapture(str(path))
            count = int(cap.get(cv.CAP_PROP_FRAME_COUNT))
            if count<6:
                return {}
            for at in (.15,.38,.62,.85):
                cap.set(cv.CAP_PROP_POS_FRAMES,max(0,round(count*at)-1))
                frames = []
                for i in range(3):
                    ok,image = cap.read()
                    if not ok:
                        break
                    gray = cv.cvtColor(image,cv.COLOR_BGR2GRAY)
                    frames.append(thumbnail(gray))
                    if i==1:
                        grid_hits += sky_grid(image)
                        value = edge_score(gray)
                        if value is not None:
                            edges.append(value)
                if len(frames)!=3:
                    continue
                stable = stability(*frames)
                if stable is not None:
                    motion.append(stable)
                if self.refs:
                    pts,desc = self.orb.detectAndCompute(frames[1],None)
                    scores = [fidelity(pts,desc,r) for r in self.refs]
                    refs.append(max((s for s in scores if s is not None),default=None))
        except (cv.error,ValueError,OverflowError):
            return {}
        finally:
            if cap is not None:
                cap.release()
        # No benefit for extreme edge contrast. Discount brittle, noisy edges.
        result = {"soft":sum(x<.095 for x in edges)>=3}
        if grid_hits>=2:
            result["sky_grid"] = True
        if len(edges)>=2:
            edge = float(np.median(edges))
            result["detail"] = round(float(np.clip(100*(edge-.04)/.16,0,100))*max(.5,1-max(0,edge-.32)))
        if len(motion)>=2:
            result["motion"] = round(float(np.median(motion)))
        aligned = [s for s in refs if s is not None]
        if len(aligned)>=2:
            result["reference"] = round(float(np.median(aligned)))
        return result


def rank(takes):
    """Keep take indices, sound choices and seeds stable. Use comparable evidence."""
    for t in takes:
        t.pop("rank",None)
        t.pop("score",None)
    if len(takes)<2:
        return
    weights = {"detail":.45,"motion":.35,"reference":.20}
    valid = [t for t in takes if "detail" in t.get("quality",{})]
    if len(valid)<2:
        return
    fields = [k for k in weights if all(k in t["quality"] for t in valid)]
    for t in valid:
        q = t["quality"]
        t["score"] = round(sum(q[k]*weights[k] for k in fields)/sum(weights[k] for k in fields),1)
        if q.get("sky_grid"):
            t["score"] = max(0,t["score"]-35)
    for place,t in enumerate(sorted(valid,key=lambda t:-t["score"]),1):
        t["rank"] = place


def explanation(take):
    if "rank" not in take:
        return "Insufficient matching detail for a comparison."
    q = take["quality"]
    scores = [f"{key.title()} {q[key]}" for key in ("detail","motion","reference") if key in q]
    if q.get("sky_grid"):
        scores.append("Possible sky grid · inspect upper frame")
    return f"Rank {take['rank']}  ·  {take['score']:.1f}/100\n"+"   ".join(scores)+"\nEstimated from samples. Only shared measures count toward the rank."
