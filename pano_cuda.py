"""Split spherical output at the equator. Both devices sample all six faces."""
import ctypes as C

KERNEL = r"""
extern "C" __global__ void panorama(unsigned char* faces,unsigned char* lows,float* axes,unsigned char* out,
                                   int n,int w,int start,float tangent,float seam){
    int i=blockDim.x*blockIdx.x+threadIdx.x;
    if(i>=w*(w/4))return;
    float a=((i%w+.5f)/w-.5f)*6.28318530718f;
    float b=((start+i/w+.5f)*2/w-.5f)*3.14159265359f;
    float x=cosf(b)*sinf(a),y=sinf(b),z=cosf(b)*cosf(a);
    float edge[6],nearest=9.f;
    for(int j=0;j<6;j++){
        float* m=axes+j*9;
        float d=(m[6]*x+m[7]*y+m[8]*z)*tangent;
        edge[j]=9.f;
        if(d>0)edge[j]=fmaxf(fabsf(m[0]*x+m[1]*y+m[2]*z),fabsf(m[3]*x+m[4]*y+m[5]*z))/d;
        nearest=fminf(nearest,edge[j]);
    }
    float base[3]={0,0,0},detail[3]={0,0,0},weight=0,sharp=0;
    for(int j=0;j<6;j++){
        float e=edge[j];
        if(e>=1)continue;
        float* m=axes+j*9;
        float d=(m[6]*x+m[7]*y+m[8]*z)*tangent;
        float u=(m[0]*x+m[1]*y+m[2]*z)/d;
        float v=(m[3]*x+m[4]*y+m[5]*z)/d;
        float t=fminf(1.f,(1-e)*12.f);
        float s=t*fmaxf(0.f,1-(e-nearest)/seam);
        weight+=t;
        sharp+=s;
        u=fmaxf(0.f,(u+1)*.5f*n-.5f);
        v=fmaxf(0.f,(v+1)*.5f*n-.5f);
        int l=(int)u,h=(int)v;
        float fx=u-l,fy=v-h;
        int p=((j*n+h)*n+l)*3;
        int dx=l+1<n?3:0,dy=h+1<n?n*3:0;
        for(int c=0;c<3;c++){
            unsigned char* f=faces+p+c;
            unsigned char* g=lows+p+c;
            float full=(1-fy)*((1-fx)*f[0]+fx*f[dx])+fy*((1-fx)*f[dy]+fx*f[dy+dx]);
            float low=(1-fy)*((1-fx)*g[0]+fx*g[dx])+fy*((1-fx)*g[dy]+fx*g[dy+dx]);
            base[c]+=t*low;
            detail[c]+=s*(full-low);
        }
    }
    for(int c=0;c<3;c++){
        float value=base[c]/weight+detail[c]/sharp;
        out[3*i+c]=(unsigned char)(fminf(255.f,fmaxf(0.f,value))+.5f);
    }
}
"""


def compile_kernel():
    from fusion_cuda import program
    return program(KERNEL)


def run(index,faces,lows,axes,image,code,tangent,seam):
    w = image.shape[1]
    start = index*(w//4)
    out = image[start:start+w//4]
    launch(index,code,b"panorama",(faces,lows,axes),out,w*(w//4),
           [C.c_int(faces.shape[1]),C.c_int(w),C.c_int(start),C.c_float(tangent),C.c_float(seam)])


def launch(index,code,name,inputs,out,threads,params,clear=False):
    from fusion_cuda import check
    d = C.WinDLL("nvcuda.dll")
    ptr = C.c_void_p
    check(d.cuInit(0))
    dev,ctx,mod,fn = C.c_int(),ptr(),ptr(),ptr()
    check(d.cuDeviceGet(C.byref(dev),index))
    check(d.cuDevicePrimaryCtxRetain(C.byref(ctx),dev))
    buffers = []
    try:
        check(d.cuCtxPushCurrent_v2(ctx))
        try:
            check(d.cuModuleLoadData(C.byref(mod),code))
            check(d.cuModuleGetFunction(C.byref(fn),mod,name))
            for data in (*inputs,out):
                p = ptr()
                check(d.cuMemAlloc_v2(C.byref(p),C.c_size_t(data.nbytes)))
                buffers.append(p)
                if data is not out:
                    check(d.cuMemcpyHtoD_v2(p,ptr(data.ctypes.data),C.c_size_t(data.nbytes)))
            if clear:
                check(d.cuMemsetD8_v2(buffers[-1],255,C.c_size_t(out.nbytes)))
            values = buffers+params
            args = (ptr*len(values))(*(C.addressof(v) for v in values))
            check(d.cuLaunchKernel(fn,(threads+255)//256,1,1,256,1,1,0,ptr(),args,ptr()))
            check(d.cuMemcpyDtoH_v2(ptr(out.ctypes.data),buffers[-1],C.c_size_t(out.nbytes)))
        finally:
            for p in buffers:
                d.cuMemFree_v2(p)
            if mod:
                d.cuModuleUnload(mod)
            d.cuCtxPopCurrent_v2(C.byref(ctx))
    finally:
        d.cuDevicePrimaryCtxRelease(dev)
