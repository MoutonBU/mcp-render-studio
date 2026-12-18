"""MOT 360 Studio. Camera coordinates are right, down, forward."""
from concurrent.futures import ThreadPoolExecutor
import io
from pathlib import Path
import math

import cv2 as cv
import numpy as np
from PIL import Image, ImageOps

FOV = 108
TAN = math.tan(math.radians(FOV/2))
NAMES = ("Front","Right","Back","Left","Up","Down")
# Rows map front-frame rays into each overlapping square camera.
AXES = np.array([np.eye(3), [[0,0,-1],[0,1,0],[1,0,0]],
                 [[-1,0,0],[0,1,0],[0,0,-1]], [[0,0,1],[0,1,0],[-1,0,0]],
                 [[1,0,0],[0,0,1],[0,-1,0]], [[1,0,0],[0,0,-1],[0,1,0]]],np.float32)


def read(path,limit=2048):
    with Image.open(path) as im:
        im.thumbnail((limit,limit),Image.Resampling.LANCZOS)
        return np.array(ImageOps.exif_transpose(im).convert("RGB"))


def png(rgb):
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf,format="PNG",compress_level=1)
    return buf.getvalue()


def square_rays(n,face):
    t = ((np.arange(n,dtype=np.float32)+.5)*2/n-1)*TAN
    x,y = np.meshgrid(t,t)
    return np.stack((x,y,np.ones_like(x)),axis=-1)@AXES[face]


def project(rays,frame,axes,tan):
    h,w = frame.shape[:2]
    x,y,z = np.moveaxis(rays@axes.T,-1,0)
    scale = w/(2*tan)/np.maximum(z,.0001)
    u,v = x*scale,y*scale
    edge = np.maximum(abs(u)*2/w,abs(v)*2/h)
    alpha = np.where(z>0,np.clip((1-edge)*12,0,1),0)
    return cv.remap(frame,u+(w-1)/2,v+(h-1)/2,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE),alpha


def guide(face,n,frames,original=None,fov=70,cad=None):
    rays = square_rays(n,face)
    result = np.full((n,n,3),127,np.uint8) if cad is None else cad.copy()
    best = np.zeros((n,n),np.float32)
    for j,frame in enumerate(frames):
        if np.dot(AXES[face,2],AXES[j,2])<0:
            continue
        pixels,alpha = project(rays,frame,AXES[j],TAN)
        use = alpha>best
        result[use] = pixels[use]
        best[use] = alpha[use]
    if original is not None:
        pixels,alpha = project(rays,original,AXES[0],math.tan(math.radians(fov/2)))
        use = alpha>.05
        result[use] = pixels[use]
        best[use] = alpha[use]
    return result,best


def viewport(rgb,w,h,yaw,pitch,fov):
    a,b = math.radians(yaw),math.radians(pitch)
    f = w/(2*math.tan(math.radians(fov/2)))
    x = (np.arange(w,dtype=np.float32)[None,:]-(w-1)/2)/f
    y = ((h-1)/2-np.arange(h,dtype=np.float32)[:,None])/f
    z = math.cos(b)-y*math.sin(b)
    up = math.sin(b)+y*math.cos(b)
    u = (np.arctan2(x,z)+a)/(2*np.pi)+.5
    v = .5-np.arctan2(up,np.sqrt(x*x+z*z))/np.pi
    return cv.remap(rgb,u*rgb.shape[1]-.5,np.clip(v*rgb.shape[0]-.5,0,rgb.shape[0]-1),
                    cv.INTER_LINEAR,borderMode=cv.BORDER_WRAP)


def cpu(faces,width,out):
    lon = ((np.arange(width,dtype=np.float32)+.5)/width-.5)*2*np.pi
    for y in range(0,width//2,96):
        stop = min(y+96,width//2)
        lat = ((np.arange(y,stop,dtype=np.float32)[:,None]+.5)*2/width-.5)*np.pi
        rays = np.stack(np.broadcast_arrays(np.cos(lat)*np.sin(lon),np.sin(lat),np.cos(lat)*np.cos(lon)),axis=-1)
        total = np.zeros_like(rays)
        weight = np.zeros(rays.shape[:2],np.float32)
        for face,axes in zip(faces,AXES):
            pixels,alpha = project(rays,face,axes,TAN)
            total += pixels*alpha[:,:,None]
            weight += alpha
        out[y:stop] = np.rint(total/np.maximum(weight[:,:,None],1e-8))


def stitch(frames,width,progress=print):
    if len(frames)!=6 or width%4 or width<8:
        raise ValueError("Six overlapping views and a 2:1 output are required.")
    size = min(4096,max(im.shape[0] for im in frames))
    faces = np.stack([cv.resize(im,(size,size),interpolation=cv.INTER_LINEAR) for im in frames])
    out = np.empty((width//2,width,3),np.uint8)
    try:
        import pano_cuda
        code = pano_cuda.compile_kernel()
        with ThreadPoolExecutor(2) as pool:
            jobs = [pool.submit(pano_cuda.run,i,faces,AXES,out,code,TAN) for i in range(2)]
            for job in jobs:
                job.result()
        progress("Stitched on GPUs 1 + 2")
    except (OSError,AttributeError,RuntimeError) as ex:
        progress("Using CPU stitching · "+str(ex)[:80])
        cpu(faces,width,out)
    return out


def balance(image,reference,mask):
    # Bound colour correction. Preserve different light levels in sky and ground.
    valid = mask>.95
    if valid.sum()>512:
        delta = np.clip(np.mean(reference[valid],axis=0)-np.mean(image[valid],axis=0),-12,12)
        image = np.clip(image.astype(np.float32)+delta.astype(np.float32),0,255).astype(np.uint8)
    return image
