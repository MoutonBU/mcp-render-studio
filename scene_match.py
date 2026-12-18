"""Reciprocal SIFT matching on two NVIDIA devices with an OpenCV fallback."""
import ctypes as C
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
import numpy as np

_KERNEL = r"""
extern "C" __global__ void closest(float *a,float *b,int *out,int rows,int cols){
    int i=blockIdx.x, t=threadIdx.x;
    __shared__ float first[128], second[128];
    __shared__ int chosen[128];
    float best=1e30f, next=1e30f;
    int id=-1;
    for(int j=t;j<cols;j+=128){
        float total=0;
        for(int k=0;k<128;k++){
            float delta=a[i*128+k]-b[k*cols+j];
            total+=delta*delta;
        }
        if(total<best){next=best;best=total;id=j;}
        else if(total<next) next=total;
    }
    first[t]=best;second[t]=next;chosen[t]=id;
    __syncthreads();
    if(t==0){
        for(int k=1;k<128;k++){
            if(first[k]<best){
                next=fminf(best,second[k]);best=first[k];id=chosen[k];
            }else next=fminf(next,first[k]);
        }
        out[i]=best<0.4624f*next?id:-1;
    }
}
"""


def gpu(index, a, b, code):
    from fusion_cuda import check
    d = C.WinDLL("nvcuda.dll")
    ptr = C.c_void_p
    check(d.cuInit(0))
    dev, ctx, mod, fn = C.c_int(), ptr(), ptr(), ptr()
    check(d.cuDeviceGet(C.byref(dev),index))
    check(d.cuDevicePrimaryCtxRetain(C.byref(ctx),dev))
    buffers = []
    try:
        check(d.cuCtxPushCurrent_v2(ctx))
        try:
            check(d.cuModuleLoadData(C.byref(mod),code))
            check(d.cuModuleGetFunction(C.byref(fn),mod,b"closest"))
            out = np.empty(len(a),np.int32)
            for data in (np.ascontiguousarray(a,np.float32),np.ascontiguousarray(b.T,np.float32),out):
                p = ptr()
                check(d.cuMemAlloc_v2(C.byref(p),C.c_size_t(data.nbytes)))
                buffers.append(p)
                if data is not out:
                    check(d.cuMemcpyHtoD_v2(p,ptr(data.ctypes.data),C.c_size_t(data.nbytes)))
            values = buffers+[C.c_int(len(a)),C.c_int(len(b))]
            args = (ptr*5)(*(C.addressof(v) for v in values))
            check(d.cuLaunchKernel(fn,len(a),1,1,128,1,1,0,ptr(),args,ptr()))
            check(d.cuMemcpyDtoH_v2(ptr(out.ctypes.data),buffers[-1],C.c_size_t(out.nbytes)))
            return {i:int(j) for i,j in enumerate(out) if j>=0}
        finally:
            for p in buffers:
                d.cuMemFree_v2(p)
            if mod:
                d.cuModuleUnload(mod)
            d.cuCtxPopCurrent_v2(C.byref(ctx))
    finally:
        d.cuDevicePrimaryCtxRelease(dev)


def match(a,b,progress=None):
    import cv2 as cv
    if min(len(a),len(b))<2:
        return {}
    if a.shape[1]==b.shape[1]==128 and len(a)*len(b)>65536:
        try:
            from fusion_cuda import program
            code = program(_KERNEL)
            with ThreadPoolExecutor(2) as pool:
                left = pool.submit(gpu,0,a,b,code)
                right = pool.submit(gpu,1,b,a,code)
                fwd,rev = left.result(),right.result()
            if progress:
                progress("Scene Memory V2 · matched landmarks on GPUs 1 + 2")
            return {i:j for i,j in fwd.items() if rev.get(j)==i}
        except (OSError,RuntimeError,AttributeError):
            pass

    def pairs(x,y):
        return {m.queryIdx:m.trainIdx for m,n in cv.BFMatcher().knnMatch(x,y,k=2)
                if m.distance<.68*n.distance}
    rev = pairs(b,a)
    return {i:j for i,j in pairs(a,b).items() if rev.get(j)==i}


@lru_cache(maxsize=12)
def features(path, stamp, structural):
    import cv2 as cv
    from PIL import Image
    with Image.open(path) as im:
        im.thumbnail((1280,1280))
        grey = np.asarray(im.convert("L"))
        if structural:
            grey = cv.GaussianBlur(cv.Canny(grey,40,110),(5,5),1.1)
        points,desc = cv.SIFT_create(nfeatures=1800).detectAndCompute(grey,None)
        return np.array([p.pt for p in points])/np.array(im.size) if points else None,desc,im.width/im.height
