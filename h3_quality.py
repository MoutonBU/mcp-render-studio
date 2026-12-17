"""Input preparation and conservative, local H3 take checks."""
import re

_CAMERA = re.compile(r"\b(camera|pan(?:s|ning)?|tilt(?:s|ing)?|dolly|orbit\w*|track(?:ing)? shot|"
                     r"push(?:es|ing)? in|pull(?:s|ing)? (?:out|back)|arc shot|locked[- ]off|"
                     r"static|tripod|handheld|drone|fly[- ]?(?:through|over)|zoom\w*|crane|"
                     r"whip|cut to|match cut|shot [2-9]|timelapse|rack focus)\b",re.I)


def can_vary(brief,action,video_refs):
    return action==6 and not video_refs and not _CAMERA.search(brief)


def reference(path,width,height,count=1,crop=None):
    """Read the original once per input. Extract any crop before limiting its size."""
    from PySide6.QtGui import QImageReader
    from PySide6.QtCore import QBuffer,QIODevice,Qt
    reader = QImageReader(str(path))
    reader.setAutoTransform(True)
    image = reader.read()
    if image.isNull():
        raise ValueError(f"Cannot read H3 reference {path}")
    if crop:
        x,y,a,b = crop
        if not (0<=x<a<=1 and 0<=y<b<=1):
            raise ValueError("Invalid reference crop. Select the detail again.")
        w,h = image.width(),image.height()
        image = image.copy(round(x*w),round(y*h),round(a*w)-round(x*w),round(b*h)-round(y*h))
    # Leave sampling headroom around H3's target area, bounded for large sets.
    edge = min(3072,max(1536,round(1.5*max(width,height))))
    pixels = min(edge*edge,18_000_000/max(1,count))
    w,h = image.width(),image.height()
    if min(w,h)<1:
        raise ValueError("Empty H3 reference crop")
    factor = min(1.,edge/max(w,h),(pixels/(w*h))**.5)
    if factor<1:
        image = image.scaled(max(1,round(w*factor)),max(1,round(h*factor)),
                             Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.SmoothTransformation)
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buf,"PNG"):
        raise ValueError("Could not prepare the H3 image")
    return bytes(buf.data())


def edge_score(gray):
    """Estimate narrow-edge energy in textured patches. Ignore blank areas."""
    import cv2 as cv
    import numpy as np
    h,w = gray.shape
    scores = []
    for y in (h//4,h//2,3*h//4):
        for x in (w//4,w//2,3*w//4):
            patch = gray[max(0,y-64):y+64,max(0,x-64):x+64]
            dx = cv.Sobel(patch,cv.CV_32F,1,0)
            dy = cv.Sobel(patch,cv.CV_32F,0,1)
            grad = cv.magnitude(dx,dy)
            edge = grad>max(14.,float(grad.mean()))
            if edge.sum()>=100:
                fine = cv.Laplacian(patch,cv.CV_32F)
                scores.append(float(np.mean(np.abs(fine[edge]))/np.mean(grad[edge])))
    return float(np.percentile(scores,75)) if len(scores)>=3 else None


def soft_take(path):
    """Advisory only. Require repeated softness, never retry a generation."""
    import cv2 as cv
    cap = None
    try:
        cap = cv.VideoCapture(str(path))
        count = int(cap.get(cv.CAP_PROP_FRAME_COUNT))
        scores = []
        for pos in (.15,.38,.62,.85):
            cap.set(cv.CAP_PROP_POS_FRAMES,int(count*pos))
            ok,img = cap.read()
            if ok:
                score = edge_score(cv.cvtColor(img,cv.COLOR_BGR2GRAY))
                if score is not None:
                    scores.append(score)
        return len(scores)>=3 and sum(x<.095 for x in scores)>=3
    except (cv.error,ValueError,OverflowError):
        return False
    finally:
        if cap is not None:
            cap.release()


def message(result):
    pending = result.get("pending")
    if pending:
        takes = pending["takes"]
        best = next((i+1 for i,t in enumerate(takes) if t.get("rank")==1),None)
        if best:
            if all(t.get("soft") for t in takes):
                return f"All takes look soft. Take {best} ranked first. Consider regenerating before finishing."
            return f"Take {best} ranked first. Review the motion and detail before finishing."
        soft = [str(i+1) for i,t in enumerate(takes) if t.get("soft")]
        if soft:
            return "Possible soft focus on take " + ", ".join(soft) + ". Inspect the original before finishing."
        return f"{len(takes)} takes ready. Select one to review before adding it to the timeline."
    return result.get("notice") or "Done. The clips are joined."

def repeating_lines(png):
    """Find broad fields of repeated parallel edges, ignoring isolated silhouettes."""
    import cv2 as cv
    import numpy as np
    try:
        gray = cv.imdecode(np.frombuffer(png,np.uint8),cv.IMREAD_GRAYSCALE)
    except (ValueError,TypeError,cv.error):
        return False
    if gray is None or min(gray.shape)<96:
        return False
    ratio = min(1.,1440/max(gray.shape))
    if ratio<1:
        gray = cv.resize(gray,None,fx=ratio,fy=ratio,interpolation=cv.INTER_AREA)
    x = cv.Sobel(gray,cv.CV_32F,1,0,scale=.125)
    y = cv.Sobel(gray,cv.CV_32F,0,1,scale=.125)
    def avg(v):
        return cv.blur(v,(25,25))
    xx,yy,xy = avg(x*x),avg(y*y),avg(x*y)
    consistent = (xx-yy)**2+4*xy*xy > .72*(xx+yy+1)**2
    def repeats(g):
        # Several rising and falling edges per window, on the same axis.
        return (avg((g>5).astype('f'))>.16)&(avg((g< -5).astype('f'))>.16)
    mask = consistent & (xx+yy>90) & (repeats(x)|repeats(y))
    mask = cv.morphologyEx(mask.astype('uint8'),cv.MORPH_OPEN,np.ones((13,13),'uint8'))
    _,_,stats,_ = cv.connectedComponentsWithStats(mask)
    return any(n>max(4500,gray.size*.012) and min(w,h)>36 and n>.35*w*h
               for _,_,w,h,n in stats[1:])
