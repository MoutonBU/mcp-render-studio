"""Trace a fixed eye against IFC triangles. Three cube directions per CUDA device."""
import ctypes as C
import numpy as np
import pano360 as p
import scene_lock as sl

SOURCE = r"""
__device__ float3 sub(float3 a,float3 b){return make_float3(a.x-b.x,a.y-b.y,a.z-b.z);}
__device__ float3 cross3(float3 a,float3 b){
 return make_float3(a.y*b.z-a.z*b.y,a.z*b.x-a.x*b.z,a.x*b.y-a.y*b.x);
}
__device__ float dot3(float3 a,float3 b){return a.x*b.x+a.y*b.y+a.z*b.z;}
extern "C" __global__ void raster(float3 *v,int3 *f,unsigned long long *out,int count,int n,float t){
 int tid=blockIdx.x*blockDim.x+threadIdx.x,i=tid/32;
 if(i>=count)return;
 int3 face=f[i];
 float3 a=v[face.x],b=v[face.y],c=v[face.z];
 if(fmaxf(a.z,fmaxf(b.z,c.z))<.05f)return;
 int x0=0,y0=0,x1=n-1,y1=n-1;
 if(fminf(a.z,fminf(b.z,c.z))>.001f){
   float ax=a.x/a.z,bx=b.x/b.z,cx=c.x/c.z;
   float ay=a.y/a.z,by=b.y/b.z,cy=c.y/c.z;
   float k=n*.5f/t;
   x0=max(0,(int)floorf(n*.5f+k*fminf(ax,fminf(bx,cx))));
   y0=max(0,(int)floorf(n*.5f+k*fminf(ay,fminf(by,cy))));
   x1=min(n-1,(int)floorf(n*.5f+k*fmaxf(ax,fmaxf(bx,cx))));
   y1=min(n-1,(int)floorf(n*.5f+k*fmaxf(ay,fmaxf(by,cy))));
 }
 if(x1<x0||y1<y0)return;
 float3 e=sub(b,a),h=sub(c,a),s=make_float3(-a.x,-a.y,-a.z),q=cross3(s,e);
 int w=x1-x0+1;
 for(int j=tid%32;j<w*(y1-y0+1);j+=32){
   int x=x0+j%w,y=y0+j/w;
   float3 d=make_float3(((2*x+1.f)/n-1)*t,((2*y+1.f)/n-1)*t,1);
   float3 r=cross3(d,h);
   float det=dot3(e,r);
   if(fabsf(det)<1e-10f)continue;
   float u=dot3(s,r)/det, b2=dot3(d,q)/det;
   if(u<-.000001f||b2<-.000001f||u+b2>1.000001f)continue;
   float z=dot3(h,q)/det;
   if(z>=.05f)atomicMin(out+y*n+x,((unsigned long long)__float_as_uint(z)<<32)|(unsigned)i);
 }
}
"""


def prepare(cad):
    (v,f,c),scene,eye,axes = cad
    if c.shape[1]==4:
        keep = c[:,3]>=128
        f,c = f[keep],c[keep]
    if not len(f) or f.min()<0 or f.max()>=len(v):
        raise ValueError("Check the model triangles before scanning.")
    v = np.ascontiguousarray((v-eye)@axes.T,dtype=np.float32)
    f = np.ascontiguousarray(f,dtype=np.int32)
    normal = np.cross(v[f[:,1]]-v[f[:,0]],v[f[:,2]]-v[f[:,0]])
    normal /= np.maximum(1e-10,np.linalg.norm(normal,axis=1,keepdims=True))
    light = axes@np.array([.45,-.35,.82])
    rgb = np.clip(c[:,:3]*(.48+.52*abs(normal@light))[:,None],0,255).astype(np.uint8)
    return v,f,rgb


def render(index,data,cad,face,n,code):
    from pano_cuda import launch
    v,f,colors = data
    _,scene,eye,base = cad
    xyz = np.ascontiguousarray(v@p.AXES[face].T)
    # Reject triangles outside a side plane even when they cross the eye plane.
    x,y,z = xyz.T
    keep = np.ones(len(f),bool)
    for plane in (z-.05,z*p.TAN+x,z*p.TAN-x,z*p.TAN+y,z*p.TAN-y):
        keep &= ~np.all(plane[f]<0,axis=1)
    active = f[keep]
    hits = np.full((n,n),2**64-1,np.uint64)
    if len(active):
        launch(index,code,b"raster",(xyz,active),hits,len(active)*32,
               [C.c_int(len(active)),C.c_int(n),C.c_float(p.TAN)],True)
    ids = hits.astype(np.uint32)
    valid = ids<len(active)
    z = (hits>>32).astype(np.uint32).view(np.float32)
    z[~valid] = np.inf
    rgb = np.full((n,n,3),[232,234,238],np.uint8)
    rgb[valid] = colors[keep][ids[valid]]
    slope = 30 if scene.startswith("site:") else 50
    depth = np.where(valid,np.clip(255-slope*np.log(np.maximum(z,.3)/.3),1,255),0).astype(np.uint8)
    return rgb,depth,sl.View(scene,z,eye,p.AXES[face]@base,p.FOV)
