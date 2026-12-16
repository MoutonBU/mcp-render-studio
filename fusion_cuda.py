"""Local luma-only texture transfer. Optional NVIDIA driver and bundled NVRTC."""
import ctypes as C
import os
from functools import lru_cache
from pathlib import Path

# Warp the reference once. Compare local contrast in aligned 5x5 neighbourhoods.
# Blend only the difference in detail, never amplify the reference or video.
_SOURCE = r"""
extern "C" __global__ void warp(const unsigned char *r, float *out,
    int rw,int rh,int w,int h,const float *m,const float2 *flow) {
    int x=blockIdx.x*blockDim.x+threadIdx.x, y=blockIdx.y*blockDim.y+threadIdx.y;
    if(x>=w||y>=h) return;
    float fx=__saturatef(((x+.5f)*128.f/w-.5f)/127.f)*126.999f;
    float fy=__saturatef(((y+.5f)*96.f/h-.5f)/95.f)*94.999f;
    int ix=(int)fx,iy=(int)fy;
    fx-=ix; fy-=iy;
    float X=x,Y=y;
    for(int b=0;b<2;b++) for(int a=0;a<2;a++){
        float weight=(a?fx:1-fx)*(b?fy:1-fy);
        float2 d=flow[(iy+b)*128+ix+a];
        X+=weight*d.x;Y+=weight*d.y;
    }
    float z=m[6]*X+m[7]*Y+m[8];
    float u=(m[0]*X+m[1]*Y+m[2])/z, v=(m[3]*X+m[4]*Y+m[5])/z;
    int i=y*w+x;
    if(!(u>=0&&v>=0&&u<rw-1&&v<rh-1)){out[i]=-1;return;}
    int a=(int)u,b=(int)v;
    float dx=u-a,dy=v-b;
    int j=b*rw+a;
    out[i]=16.f+0.85882353f*((1-dy)*((1-dx)*r[j]+dx*r[j+1])
                          +dy*((1-dx)*r[j+rw]+dx*r[j+rw+1]));
}
extern "C" __global__ void restore(const unsigned char *src,const float *ref,
    unsigned char *dst,int w,int h,float amount) {
    int x=blockIdx.x*blockDim.x+threadIdx.x,y=blockIdx.y*blockDim.y+threadIdx.y;
    if(x>=w||y>=h) return;
    int k=y*w+x;
    dst[k]=src[k];
    if(x<2||y<2||x>=w-2||y>=h-2||ref[k]<0) return;
    float s=0,r=0,ss=0,rr=0,sr=0;
    for(int j=-2;j<=2;j++) for(int i=-2;i<=2;i++){
        int n=k+j*w+i;
        float a=src[n],b=ref[n];
        if(b<0) return;
        s+=a;r+=b;ss+=a*a;rr+=b*b;sr+=a*b;
    }
    s*=.04f;r*=.04f;
    float va=fmaxf(0,ss*.04f-s*s),vb=fmaxf(0,rr*.04f-r*r);
    float corr=(sr*.04f-s*r)*rsqrtf((va+5)*(vb+5));
    float gate=__saturatef((corr-.34f)*2.f)*__saturatef(1.f-fabsf(r-s)/26.f);
    gate*=__saturatef((vb-va)/(vb+1.f)*2.f);
    float delta=(ref[k]-r)-(src[k]-s);
    float change=amount*gate*fminf(11.f,fmaxf(-11.f,delta));
    dst[k]=(unsigned char)__float2int_rn(fminf(255.f,fmaxf(0.f,src[k]+change)));
}
"""
P = C.c_void_p
I = C.c_int


def check(code):
    if code:
        raise RuntimeError(f"Fusion CUDA error {code}")


@lru_cache(maxsize=1)
def program():
    import engine
    folder = Path(engine.folder())/"python_embeded/Lib/site-packages/torch/lib"
    dll = next(iter(folder.glob("nvrtc64_*_0.dll")),None)
    if not dll or os.name!="nt" or not list(folder.glob('nvrtc-builtins64_*.dll')):
        raise OSError("Local CUDA compiler unavailable")
    with os.add_dll_directory(str(folder)):
        builtins = C.WinDLL(str(next(folder.glob('nvrtc-builtins64_*.dll'))))
        lib = C.WinDLL(str(dll))
        prog = P()
        check(lib.nvrtcCreateProgram(C.byref(prog),_SOURCE.encode(),b"fusion.cu",0,None,None))
        try:
            if lib.nvrtcCompileProgram(prog,0,None):
                n = C.c_size_t()
                lib.nvrtcGetProgramLogSize(prog,C.byref(n))
                log = C.create_string_buffer(n.value)
                lib.nvrtcGetProgramLog(prog,log)
                raise RuntimeError(log.value.decode(errors='replace')[:400])
            size = C.c_size_t()
            check(lib.nvrtcGetPTXSize(prog,C.byref(size)))
            code = C.create_string_buffer(size.value)
            check(lib.nvrtcGetPTX(prog,code))
            return code.raw
        finally:
            lib.nvrtcDestroyProgram(C.byref(prog))


class Device:
    """Private allocations, one primary context per worker. Never reset a shared GPU."""
    def __init__(self,index,reference,w,h):
        self.gpu = index
        self.w,self.h = w,h
        self.rh,self.rw = reference.shape
        self.buffers = []
        self.driver = d = C.WinDLL("nvcuda.dll")
        code = program()
        check(d.cuInit(0))
        dev = I()
        check(d.cuDeviceGet(C.byref(dev),index))
        self.dev = dev
        self.ctx = P()
        self.mod = P()
        check(d.cuDevicePrimaryCtxRetain(C.byref(self.ctx),dev))
        try:
            check(d.cuCtxPushCurrent_v2(self.ctx))
            try:
                check(d.cuModuleLoadData(C.byref(self.mod),code))
                self.warp,self.restore = P(),P()
                for func,name in ((self.warp,b"warp"),(self.restore,b"restore")):
                    check(d.cuModuleGetFunction(C.byref(func),self.mod,name))
                for size in (reference.nbytes,w*h*4,w*h,w*h,36,128*96*8):
                    ptr = P()
                    check(d.cuMemAlloc_v2(C.byref(ptr),C.c_size_t(size)))
                    self.buffers.append(ptr)
                check(d.cuMemcpyHtoD_v2(self.buffers[0],P(reference.ctypes.data),C.c_size_t(reference.nbytes)))
            finally:
                d.cuCtxPopCurrent_v2(C.byref(P()))
        except Exception:
            self.close()
            raise

    def close(self):
        d = self.driver
        if d.cuCtxPushCurrent_v2(self.ctx)==0:
            for ptr in self.buffers:
                d.cuMemFree_v2(ptr)
            if self.mod:
                d.cuModuleUnload(self.mod)
            d.cuCtxPopCurrent_v2(C.byref(P()))
        d.cuDevicePrimaryCtxRelease_v2(self.dev)

    def apply(self,frame,matrix,amount):
        d = self.driver
        w,h = self.w,self.h
        ref,warped,src,out,m,flow = self.buffers
        matrix,field = matrix
        if (matrix.nbytes!=36 or field.nbytes!=128*96*8 or frame.nbytes<w*h
                or not all(a.flags.c_contiguous for a in (frame,matrix,field))):
            raise ValueError("Invalid Fusion frame layout")
        def launch(fn,*args):
            params = (P*len(args))(*(C.addressof(a) for a in args))
            check(d.cuLaunchKernel(fn,(w+31)//32,(h+7)//8,1,32,8,1,0,None,params,None))
        check(d.cuCtxPushCurrent_v2(self.ctx))
        try:
            check(d.cuMemcpyHtoD_v2(flow,P(field.ctypes.data),C.c_size_t(field.nbytes)))
            check(d.cuMemcpyHtoD_v2(m,P(matrix.ctypes.data),C.c_size_t(36)))
            check(d.cuMemcpyHtoD_v2(src,P(frame.ctypes.data),C.c_size_t(w*h)))
            launch(self.warp,ref,warped,I(self.rw),I(self.rh),I(w),I(h),m,flow)
            launch(self.restore,src,warped,out,I(w),I(h),C.c_float(amount))
            check(d.cuMemcpyDtoH_v2(P(frame.ctypes.data),out,C.c_size_t(w*h)))
            return frame
        finally:
            d.cuCtxPopCurrent_v2(C.byref(P()))
