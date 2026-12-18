"""Local luma-only texture transfer. Optional NVIDIA driver and bundled NVRTC."""
import ctypes as C
import os
from functools import lru_cache
from pathlib import Path

# Warp the reference once. Compare local contrast in aligned 5x5 neighbourhoods.
# Blend only the difference in detail, never amplify the reference or video.
_SOURCE = r"""
// Catmull-Rom interpolation, bounded to the local sample range at output.
__device__ float cubic(float a,float b,float c,float d,float t){
    return b+.5f*t*(c-a+t*(2*a-5*b+4*c-d+t*(3*(b-c)+d-a)));
}
__device__ float interpolate(const unsigned char *src,int k,int w,float x,float y){
    float row[4];
    #pragma unroll
    for(int j=0;j<4;j++){
        const unsigned char *p=src+k+(j-1)*w;
        row[j]=cubic(p[-1],p[0],p[1],p[2],x);
    }
    return cubic(row[0],row[1],row[2],row[3],y);
}
__device__ float linear(const unsigned char *p,int w,float x,float y){
    return (1-y)*((1-x)*p[0]+x*p[1])+y*((1-x)*p[w]+x*p[w+1]);
}
extern "C" __global__ void reconstruct(const unsigned char *src,unsigned char *dst,
    int w,int h,int W,int H,const float4 *first,const float4 *second,int count,float strength){
    int x=blockIdx.x*blockDim.x+threadIdx.x,y=blockIdx.y*blockDim.y+threadIdx.y;
    if(x>=W||y>=H) return;
    float u=fmaxf(0.f,(x+.5f)*w/W-.5f),v=fmaxf(0.f,(y+.5f)*h/H-.5f);
    int a=min(w-2,(int)u),b=min(h-2,(int)v),k=b*w+a;
    float dx=u-a,dy=v-b;
    float lo=fminf(fminf(src[k],src[k+1]),fminf(src[k+w],src[k+w+1]));
    float hi=fmaxf(fmaxf(src[k],src[k+1]),fmaxf(src[k+w],src[k+w+1]));
    float value=linear(src+k,w,dx,dy);
    if(a>=1&&b>=1&&a<w-2&&b<h-2){
        value=interpolate(src,k,w,dx,dy);
        float sum=0,weight=0,mass=0;
        for(int i=0;i<count;i++){
            float4 p=(i?second:first)[k];
            float q=p.w*__saturatef(1-2*fabsf(dx-p.x))*__saturatef(1-2*fabsf(dy-p.y));
            sum+=q*p.z; weight+=q; mass+=q*fabsf(p.z);
        }
        float support=fabsf(sum)/fmaxf(.01f,mass);
        float extra=strength*support*sum/fmaxf(.65f,weight);
        value+=__saturatef((96.f-hi+lo)/56.f)*fminf(4.f,fmaxf(-4.f,extra));
    }
    dst[y*W+x]=(unsigned char)__float2int_rn(fminf(hi,fmaxf(lo,value)));
    if(x<W/2&&y<H/2){
        float cx=fmaxf(0.f,(x+.5f)*w/W-.5f),cy=fmaxf(0.f,(y+.5f)*h/H-.5f);
        int i=min(w/2-2,(int)cx),j=min(h/2-2,(int)cy);
        for(int c=0;c<2;c++){
            const unsigned char *p=src+w*h+c*w*h/4+j*(w/2)+i;
            dst[W*H+c*W*H/4+y*(W/2)+x]=(unsigned char)__float2int_rn(linear(p,w/2,cx-i,cy-j));
        }
    }
}

extern "C" __global__ void warp(const unsigned char *r, float *out,
    int rw,int rh,int w,int h,const float *m,const float2 *flow,int temporal,float4 *sample) {
    int x=blockIdx.x*blockDim.x+threadIdx.x, y=blockIdx.y*blockDim.y+threadIdx.y;
    if(x>=w||y>=h) return;
    if(sample) sample[y*w+x]=make_float4(0,0,0,0);
    float fx=__saturatef(((x+.5f)*128.f/w-.5f)/127.f)*126.999f;
    float fy=__saturatef(((y+.5f)*96.f/h-.5f)/95.f)*94.999f;
    int ix=(int)fx,iy=(int)fy;
    fx-=ix; fy-=iy;
    float X=x,Y=y;
    for(int b=0;b<2;b++) for(int a=0;a<2;a++){
        float weight=(a?fx:1-fx)*(b?fy:1-fy);
        float2 d=flow[(iy+b)*128+ix+a];
        // Invalid motion cells must not interpolate into a plausible shift.
        if(temporal && weight>0.f && d.x>=999.f){out[y*w+x]=-1;return;}
        X+=weight*d.x;Y+=weight*d.y;
    }
    float travel=fabsf(X-x)+fabsf(Y-y);
    float z=m[6]*X+m[7]*Y+m[8];
    float u=(m[0]*X+m[1]*Y+m[2])/z, v=(m[3]*X+m[4]*Y+m[5])/z;
    int i=y*w+x;
    if((temporal && temporal>-2 && travel>40)||!(u>=0&&v>=0&&u<rw-1&&v<rh-1)){out[i]=-1;return;}
    int a=(int)u,b=(int)v;
    float dx=u-a,dy=v-b;
    int j=b*rw+a;
    // A raw adjacent pixel falls at this fractional position in the
    // current frame. Keep its position instead of rounding it away.
    if(sample) sample[i]=make_float4(1-dx,1-dy,r[j+rw+1],0);
    if(temporal<=-2 && a>0 && b>0 && a<rw-2 && b<rh-2){
        float value=interpolate(r,j,rw,dx,dy);
        out[i]=temporal==-3?16.f+.85882353f*value:value;
        return;
    }
    if(temporal==-3){out[i]=-1;return;}
    out[i]=(temporal?0.f:16.f)+(temporal?1.f:0.85882353f)*((1-dy)*((1-dx)*r[j]+dx*r[j+1])
                          +dy*((1-dx)*r[j+rw]+dx*r[j+rw+1]));
}
// Limit changes to real local contrast. Suppress ringing beside hard edges.
__device__ float natural(const unsigned char *src,int k,int w,float delta,float baseline=0.f){
    float center=src[k],lo=center,hi=center;
    for(int j=-1;j<=1;j++) for(int i=-1;i<=1;i++){
        float p=src[k+j*w+i];
        lo=fminf(lo,p); hi=fmaxf(hi,p);
    }
    float span=hi-lo;
    float protect=__saturatef((104.f-span)/64.f);
    float margin=fminf(4.f,span*.18f)*protect;
    return fminf(hi-center+margin,fmaxf(lo-center-margin,baseline+(delta-baseline)*protect));
}
extern "C" __global__ void restore(const unsigned char *src,const float *ref,
    unsigned char *dst,int w,int h,float amount,float *acc,int temporal,float4 *sample) {
    int x=blockIdx.x*blockDim.x+threadIdx.x,y=blockIdx.y*blockDim.y+threadIdx.y;
    if(x>=w||y>=h) return;
    int k=y*w+x;
    if(!temporal) dst[k]=src[k];
    if(x<2||y<2||x>=w-2||y>=h-2||ref[k]<0) return;
    float s=0,r=0,ss=0,rr=0,sr=0,inner=0;
    int radius=temporal<=-2?3:2;
    if(x<radius||y<radius||x>=w-radius||y>=h-radius) return;
    for(int j=-radius;j<=radius;j++) for(int i=-radius;i<=radius;i++){
        int n=k+j*w+i;
        float a=src[n],b=ref[n];
        if(b<0) return;
        if(i>=-1 && i<=1 && j>=-1 && j<=1) inner+=b-a;
        s+=a;r+=b;ss+=a*a;rr+=b*b;sr+=a*b;
    }
    if(temporal<=-2){
        float scale=25.f/49.f;
        s*=scale;r*=scale;ss*=scale;rr*=scale;sr*=scale;
    }
    s*=.04f;r*=.04f;
    float va=fmaxf(0,ss*.04f-s*s),vb=fmaxf(0,rr*.04f-r*r);
    float corr=(sr*.04f-s*r)*rsqrtf((va+5)*(vb+5));
    float gate=__saturatef((corr-.34f)*2.f)*__saturatef(1.f-fabsf(r-s)/26.f);
    // Separate the 3x3 fine residual from the surrounding 5x5 band.
    // Transfer extra medium detail only where both bands agree in sign.
    float fine=(ref[k]-src[k])-inner/9.f;
    float mid=inner/9.f-(r-s);
    float aligned=__saturatef(corr*5.f-3.6f);
    float support=(fine*mid>=0.f)?aligned:0.f;
    float texture=fine+mid+support*.22f*mid;
    // When the two exposures match, do not pass the observed sample.
    float limit=fabsf(ref[k]-src[k])+.22f*fabsf(r-s);
    texture=fminf(limit,fmaxf(-limit,texture));
    float sourceFine=src[k]-.25f*(src[k-1]+src[k+1]+src[k-w]+src[k+w]);
    float refFine=ref[k]-.25f*(ref[k-1]+ref[k+1]+ref[k-w]+ref[k+w]);
    float phase=sourceFine*refFine;
    if(temporal<=-2){
        // Only stabilize the texture band. Preserve current-frame lighting,
        // colour, strong silhouettes and independent movement.
        float norm=fminf(1.20f,fmaxf(.80f,sqrtf((va+9.f)/(vb+9.f))));
        float band=norm*(ref[k]-r)-(src[k]-s);
        float trust=__saturatef((corr-.02f)*2.9f)*__saturatef(1.f-fabsf(r-s)/42.f)
                  *__saturatef(va/24.f)*__saturatef(vb/24.f)*__saturatef(1.f-va/3400.f);
        float base=dst[k]-src[k];
        // A weighted average loses texture energy when samples differ.
        // Compensate only for that loss, within both local contrast limits.
        float alpha=trust*amount;
        if(temporal==-3){
            // Blend once toward matched reference texture, never add two full corrections.
            alpha*=__saturatef((corr-.18f)*2.5f);
            base*=1.f-alpha;
        }
        float mix=(src[k]-s)+alpha*band;
        float energy=fminf(1.25f,rsqrtf(fmaxf(.5f,1.f-2.f*alpha*(1.f-alpha)*(1.f-corr))));
        float changeBand=alpha*fminf(20.f,fmaxf(-20.f,band))+(energy-1.f)*mix;
        float net=base+changeBand;
        float change=natural(src,k,w,net,base);
        dst[k]=(unsigned char)__float2int_rn(fminf(255.f,fmaxf(0.f,src[k]+fminf(17.f,fmaxf(-17.f,change)))));
        return;
    }
    if(temporal){
        // Match structure, not just brightness. Reject occlusions and large
        // contrast changes such as a sharp object passing across a blurred one.
        float err=fmaxf(0,2*(sqrtf(va*vb)-(sr*.04f-s*r)));
        float agree=__saturatef((corr-.65f)*3.8f)*__saturatef(1.f-fabsf(r-s)/12.f)
                     *__saturatef(1.f-err/100.f)*__saturatef(1.f-fabsf(src[k]-ref[k])/22.f);
        if(sample && agree>.12f && phase>=0.f){
            float4 p=sample[k];
            float shift=fmaxf(p.x*(1-p.x),p.y*(1-p.y))*4.f;
            float predicted=interpolate(src,k,w,p.x,p.y);
            float residual=p.z-predicted-(r-s);
            // Skip integer motion, exposure jumps and ambiguous surfaces.
            float trust=shift*agree*__saturatef(1.f-fabsf(residual)/16.f);
            sample[k]=make_float4(p.x,p.y,residual,trust);
        }
        float gain=__saturatef((vb-va)/(vb+4.f)*2.f);
        // Reduce deblurring on already crisp edges. Favour temporal agreement
        // over stronger edges, especially for the more distant neighbours.
        float weight=agree*(temporal>=4?.18f:temporal==3?.30f:(temporal==2?.60f:1.f));
        float crisp=__saturatef(1.f-va/1500.f);
        // The anchor is older. Require stronger local structure agreement,
        // positive detail gain, and matching edge direction at this pixel.
        if(temporal<0){
            // Ultra V2: one same-frame neural prediction, never an extra
            // motion sample. Reject mismatched contours and unsupported detail.
            if(corr<.72f || phase<0.f || gain<.05f || err>65.f) return;
            weight=1.85f*agree*__saturatef((corr-.72f)*5.f)*crisp;
            texture=fminf(6.f,fmaxf(-6.f,texture));
        } else if(temporal>4){
            if(phase<0.f || corr<.82f || gain<.12f || err>32.f) return;
            weight=agree*gain*crisp*__saturatef((corr-.82f)*9.f)
                   *__saturatef(1.f-err/32.f)*(1.65f-.05f*temporal);
        } else if(phase<-4.f) weight*=.2f;
        float detail=texture;
        // Prefer aligned finer texture to soft copies. Keep weak changes
        // from washing out detail that only the current frame contains.
        // Near-identical soft copies carry little evidence for or against
        // a sharper observation. Retain some weight to damp flicker.
        weight*=.14f+.86f*__saturatef(1.25f*gain);
        // Recover blur only when the aligned neighbour resolves the
        // same contour more clearly, without boosting isolated noise.
        float resolved=__saturatef((fabsf(refFine)-fabsf(sourceFine))*.35f);
        if(phase>0.f) detail*=1.f+.16f*aligned*resolved*crisp;
        float delta=weight*(.10f+.90f*gain*crisp)*fminf(9.f,fmaxf(-9.f,detail));
        acc[k]+=delta;
        acc[k+w*h]+=weight;
        acc[k+2*w*h]+=fabsf(delta);
        acc[k+3*w*h]+=weight*limit;
        return;
    }
    gate*=__saturatef((vb-va)/(vb+1.f)*2.f);
    // Low correlation and phase reversals indicate a displaced texture.
    if(phase<-4.f) gate*=.12f;
    // Selectively recover soft texture only where the reference actually
    // resolves finer detail. Leave flat areas and strong contours alone.
    float missing=__saturatef((fabsf(refFine)-fabsf(sourceFine))*.4f);
    float safe=aligned*missing*__saturatef(1.f-fabsf(sourceFine)/9.f);
    gate*=1.f+.30f*safe;

    float delta=texture;
    float change=amount*gate*(1.f+.32f*__saturatef(1.f-va/500.f))*fminf(10.f,fmaxf(-10.f,delta));
    change=fminf(limit,fmaxf(-limit,change));
    change=natural(src,k,w,fminf(8.f,fmaxf(-8.f,change)));
    dst[k]=(unsigned char)__float2int_rn(fminf(255.f,fmaxf(0.f,src[k]+change)));
}
extern "C" __global__ void finish(unsigned char *dst,const unsigned char *src,const float *acc,int w,int h){
    int x=blockIdx.x*blockDim.x+threadIdx.x,y=blockIdx.y*blockDim.y+threadIdx.y;
    if(x>=w||y>=h) return;
    int k=y*w+x;
    if(x<2||y<2||x>=w-2||y>=h-2||acc[k]==0.f) return;
    float agreement=fabsf(acc[k])/fmaxf(.01f,acc[k+2*w*h]);
    float change=agreement*acc[k]/fmaxf(1.12f,acc[k+w*h]);
    // Never stack a large still correction and a temporal correction.
    float still=dst[k]-src[k];
    float video=fminf(5.f,fmaxf(-5.f,change));
    // Allow agreement to recover a weak signal, but never add two
    // corrections past the observed texture envelope.
    float observed=acc[k+3*w*h]/fmaxf(.01f,acc[k+w*h]);
    // Disagreement between aligned frames is a warning for ghosting.
    if(still*video<0.f) still*=1.f-.45f*agreement*__saturatef(fabsf(video)*.5f);
    float net=still+video;
    if(still*video>0.f){
        float shared=fminf(fabsf(still),fabsf(video));
        net-=copysignf(.22f*shared,net);
        net=copysignf(fminf(fabsf(net),fmaxf(fabsf(still),observed)),net);
    }
    // The still has already passed the local edge limiter. Limit only the added correction.
    net=natural(src,k,w,net,still);
    dst[k]=(unsigned char)__float2int_rn(fminf(255.f,fmaxf(0.f,src[k]+fminf(8.f,fmaxf(-8.f,net)))));
}
"""
P = C.c_void_p
I = C.c_int


def check(code):
    if code:
        raise RuntimeError(f"Fusion CUDA error {code}")


@lru_cache(maxsize=2)
def program(source=_SOURCE):
    import engine
    folder = Path(engine.folder())/"python_embeded/Lib/site-packages/torch/lib"
    dll = next(iter(folder.glob("nvrtc64_*_0.dll")),None)
    if not dll or os.name!="nt" or not list(folder.glob('nvrtc-builtins64_*.dll')):
        raise OSError("Local CUDA compiler unavailable")
    with os.add_dll_directory(str(folder)):
        builtins = C.WinDLL(str(next(folder.glob('nvrtc-builtins64_*.dll'))))
        lib = C.WinDLL(str(dll))
        prog = P()
        check(lib.nvrtcCreateProgram(C.byref(prog),source.encode(),b"fusion.cu",0,None,None))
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
    def __init__(self,index,reference,w,h,target=None):
        self.target = target
        self.gpu = index
        self.w,self.h = w,h
        self.rh,self.rw = reference.shape
        self.buffers = []
        self.resident = {}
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
                self.reconstruct = P()
                check(d.cuModuleGetFunction(C.byref(self.reconstruct),self.mod,b"reconstruct"))
                self.warp,self.restore,self.finish = P(),P(),P()
                for func,name in ((self.warp,b"warp"),(self.restore,b"restore"),(self.finish,b"finish")):
                    check(d.cuModuleGetFunction(C.byref(func),self.mod,name))
                extra = [16*w*h,16*w*h,target[0]*target[1]*3//2] if target else []
                for size in (reference.nbytes,w*h*4,w*h,w*h*3//2,36,128*96*8,w*h,w*h*16,*([w*h]*9),*extra):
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
        ref,warped,src,out,m,flow,other,acc,*slots = self.buffers[:17]
        samples = self.buffers[17:19]
        count = 0
        still,neighbors = matrix
        matrix,field = still[:2] if still is not None else (None,None)
        if frame.nbytes<(w*h*3//2 if self.target else w*h) or not frame.flags.c_contiguous or not frame.flags.writeable:
            raise ValueError("Invalid Fusion frame layout")
        def launch(fn,*args,grid=(w,h)):
            params = (P*len(args))(*(C.addressof(a) for a in args))
            check(d.cuLaunchKernel(fn,(grid[0]+31)//32,(grid[1]+7)//8,1,32,8,1,0,None,params,None))
        check(d.cuCtxPushCurrent_v2(self.ctx))
        try:
            def transfer(image,rw,rh,mat,offsets,temporal,strength=amount):
                if (mat.nbytes!=36 or offsets.nbytes!=128*96*8 or
                        not mat.flags.c_contiguous or not offsets.flags.c_contiguous):
                    raise ValueError("Invalid motion map")
                check(d.cuMemcpyHtoD_v2(flow,P(offsets.ctypes.data),C.c_size_t(offsets.nbytes)))
                check(d.cuMemcpyHtoD_v2(m,P(mat.ctypes.data),C.c_size_t(36)))
                nonlocal count
                phase = P()
                if temporal==1 and count<len(samples):
                    phase = samples[count]
                    count += 1
                launch(self.warp,image,warped,I(rw),I(rh),I(w),I(h),m,flow,I(temporal),phase)
                launch(self.restore,src,warped,out,I(w),I(h),C.c_float(strength),acc,I(temporal),phase)
            check(d.cuMemcpyHtoD_v2(src,P(frame.ctypes.data),C.c_size_t(w*h)))
            if matrix is not None:
                transfer(ref,self.rw,self.rh,matrix,field,0)
            else:
                check(d.cuMemcpyDtoD_v2(out,src,C.c_size_t(w*h)))
            if neighbors:
                check(d.cuMemsetD32_v2(acc,0,C.c_size_t(4*w*h)))
                surfaces = []
                for item in neighbors:
                    image,identity,offsets = item[:3]
                    distance = item[3] if len(item)>3 else 1
                    if image.nbytes!=w*h or not image.flags.c_contiguous:
                        raise ValueError("Invalid adjacent frame")
                    if distance==-2:
                        surfaces.append(item)
                        continue
                    # Retain the host view until eviction so addresses cannot
                    # be recycled. Mutable external inputs bypass the cache.
                    key = image.ctypes.data
                    if image.flags.writeable:
                        buf = other
                        check(d.cuMemcpyHtoD_v2(buf,P(key),C.c_size_t(w*h)))
                    elif key in self.resident:
                        view,buf = self.resident.pop(key)
                        self.resident[key] = view,buf
                    else:
                        if len(self.resident)==len(slots):
                            _,buf = self.resident.pop(next(iter(self.resident)))
                        else:
                            buf = slots[len(self.resident)]
                        check(d.cuMemcpyHtoD_v2(buf,P(key),C.c_size_t(w*h)))
                        self.resident[key] = image,buf
                    transfer(buf,w,h,identity,offsets,distance)
                launch(self.finish,out,src,acc,I(w),I(h))
                if still is not None and len(still)>2:
                    transfer(ref,self.rw,self.rh,*still[2],-3,.54)
                for image,identity,offsets,_,fade in surfaces:
                    check(d.cuMemcpyHtoD_v2(other,P(image.ctypes.data),C.c_size_t(w*h)))
                    transfer(other,w,h,identity,offsets,-2,.98*fade)
            if self.target:
                import numpy as np
                W,H = self.target
                result = np.empty(W*H*3//2,np.uint8)
                check(d.cuMemcpyHtoD_v2(P(out.value+w*h),P(frame.ctypes.data+w*h),C.c_size_t(w*h//2)))
                launch(self.reconstruct,out,self.buffers[-1],I(w),I(h),I(W),I(H),*samples,
                       I(count),C.c_float(amount),grid=self.target)
                check(d.cuMemcpyDtoH_v2(P(result.ctypes.data),self.buffers[-1],C.c_size_t(result.nbytes)))
                return result
            check(d.cuMemcpyDtoH_v2(P(frame.ctypes.data),out,C.c_size_t(w*h)))
            return frame
        finally:
            d.cuCtxPopCurrent_v2(C.byref(P()))
