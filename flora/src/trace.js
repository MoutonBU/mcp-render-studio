// Path tracer: real light transport on the graphics card. Sun with soft shadows, sky light, bounced light, light through leaves,
// the materials' own colour, normal and roughness pictures. Ray search structure: three-mesh-bvh (MIT, Garrett Johnson).
import * as THREE from'three';import{MeshBVH,MeshBVHUniformStruct,CENTER}from'three-mesh-bvh';
const TX=1024,MAXM=28;/* four rows a material; the fourth is the back of a leaf */
const vs=`out vec2 vUv;void main(){vUv=uv;gl_Position=vec4(position.xy,0.,1.);}`;
const fs=`precision highp float;precision highp int;precision highp usampler2D;precision highp sampler2DArray;
in vec2 vUv;layout(location=0)out vec4 oC;layout(location=1)out vec4 oA;layout(location=2)out vec4 oN;
uniform sampler2D tB,tP,tA,tN,tEnv,tGrass;uniform usampler2D tC,tI;uniform sampler2DArray tMap,tNrm;
uniform vec4 uM[${MAXM*4}];uniform mat4 uPi,uCw;uniform vec3 uSun,uSunE,uGround,uFill;uniform float uGy,uRot,uEnvI,uBgI,uSpread,uEps,uExp;uniform vec2 uRes;uniform int uN,uB;uniform bool uHasEnv,uHasGrass;
uvec4 st;uvec4 pcg(uvec4 v){v=v*1664525u+1013904223u;v.x+=v.y*v.w;v.y+=v.z*v.x;v.z+=v.x*v.y;v.w+=v.y*v.z;v=v^(v>>16u);v.x+=v.y*v.w;v.y+=v.z*v.x;v.z+=v.x*v.y;v.w+=v.y*v.z;return v;}
vec4 r4(){st.w++;return vec4(pcg(st))/4294967296.;}
ivec2 at(int i,int w){return ivec2(i%w,i/w);}
vec4 fe(sampler2D t,uint i){return texelFetch(t,at(int(i),textureSize(t,0).x),0);}
uvec4 fu(usampler2D t,uint i){return texelFetch(t,at(int(i),textureSize(t,0).x),0);}
vec3 lin(vec3 c){return pow(max(c,0.),vec3(2.2));}
vec3 unpk(float f){uint u=uint(f);vec3 c=vec3(float(u&255u),float((u>>8u)&255u),float((u>>16u)&255u))/255.;return c*c*4.;}
bool box(uint n,vec3 o,vec3 iv,float tm,out float t){vec3 a=(fe(tB,n*2u).xyz-o)*iv,b=(fe(tB,n*2u+1u).xyz-o)*iv,l=min(a,b),h=max(a,b);t=max(max(l.x,l.y),max(l.z,0.));return t<=min(min(h.x,h.y),min(h.z,tm));}
// nearest hit, or any hit when only a shadow is asked for; cut-out leaves let the ray through where their picture is clear
bool trace(vec3 o,vec3 d,inout float tm,bool sh0,out uvec3 hi,out vec3 hb){vec3 iv=1./mix(d,vec3(1e-9),lessThan(abs(d),vec3(1e-9)));uint sk[48];int s=0;uint n=0u;bool hit=false;float t0,t1;if(!box(0u,o,iv,tm,t0))return false;
  for(int g=0;g<4096;g++){uvec2 c=fu(tC,n).xy;
    if((c.x&0xffff0000u)!=0u){uint k=c.x&0xffffu;for(uint i=0u;i<k;i++){uvec3 ix=fu(tI,c.y+i).xyz;vec3 a=fe(tP,ix.x).xyz,e1=fe(tP,ix.y).xyz-a,e2=fe(tP,ix.z).xyz-a,p=cross(d,e2);float dt=dot(e1,p);if(abs(dt)<1e-14)continue;dt=1./dt;vec3 q=o-a;float u=dot(q,p)*dt;if(u<0.||u>1.)continue;vec3 r=cross(q,e1);float v=dot(d,r)*dt;if(v<0.||u+v>1.)continue;float t=dot(e2,r)*dt;if(t<=uEps*.2||t>=tm)continue;
        vec3 b=vec3(1.-u-v,u,v);vec4 A=fe(tA,ix.x);int m=int(A.w+.5);vec4 mb=uM[m*4+1];if(mb.x>0.){vec2 w=A.xy*b.x+fe(tA,ix.y).xy*b.y+fe(tA,ix.z).xy*b.z;if(textureLod(tMap,vec3(w.x,1.-w.y,mb.w),0.).a<mb.x)continue;}
        tm=t;hi=ix;hb=b;hit=true;if(sh0)return true;}
      if(s==0)break;n=sk[--s];}
    else{uint l=n+1u,r=n+c.y;bool hl=box(l,o,iv,tm,t0),hr=box(r,o,iv,tm,t1);if(hl&&hr){bool f=t0<=t1;if(s<47)sk[s++]=f?r:l;n=f?l:r;}else if(hl)n=l;else if(hr)n=r;else{if(s==0)break;n=sk[--s];}}}
  return hit;}
vec3 env(vec3 d){if(!uHasEnv)return mix(vec3(.62,.72,.78),vec3(.22,.38,.58),clamp(d.y,0.,1.));float a=uRot;vec3 e=vec3(cos(a)*d.x+sin(a)*d.z,d.y,-sin(a)*d.x+cos(a)*d.z);return textureLod(tEnv,vec2(atan(e.z,e.x)*.15915494+.5,asin(clamp(e.y,-1.,1.))*.31830989+.5),0.).rgb;}
// the photographed backdrop is a finished picture, so it is taken back through the tone curve first
vec3 unACES(vec3 c){c=clamp(c,0.,.97);const mat3 I=mat3(.59719,.076,.0284,.35458,.90834,.13383,.04823,.01566,.83777),O=mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602);c=clamp(inverse(O)*c,0.,.97);vec3 a=1.-c*.983729,b=.0245786-c*.4329510,q=-.000090537-c*.238081;c=(-b+sqrt(max(b*b-4.*a*q,0.)))/(2.*a);return max(inverse(I)*c,0.)*.6/uExp;}
void basis(vec3 n,out vec3 t,out vec3 b){float s=n.z>=0.?1.:-1.,a=-1./(s+n.z),c=n.x*n.y*a;t=vec3(1.+s*n.x*n.x*a,s*c,-s*n.x);b=vec3(c,s+n.y*n.y*a,-n.y);}
void main(){st=uvec4(gl_FragCoord.xy,uN,0);vec4 z=r4();vec2 j=vec2(z.x+z.y,z.z+z.w)-.5;vec2 p=(gl_FragCoord.xy-.5+j)/uRes*2.-1.;
  vec4 q=uPi*vec4(p,1.,1.);vec3 o=(uCw*vec4(0,0,0,1)).xyz,d=normalize(mat3(uCw)*(q.xyz/q.w)),L=vec3(0),T=vec3(1),sh=vec3(0),no=o,nd=d;bool shadow=false;int bn=0;vec3 fa=vec3(0),fn=vec3(0);float fz=0.;
  for(int i=0;i<24;i++){float tm=shadow?1e4:1e5;bool gr=false;if(!shadow&&d.y<-1e-5){float t=(uGy-o.y)/d.y;if(t>1e-3){vec3 g=o+d*t;float f=1.-smoothstep(196.,560.,length(g.xz));if(r4().x<f){tm=t;gr=true;}}}
    uvec3 hi;vec3 hb;bool hit=trace(o,d,tm,shadow,hi,hb);
    if(shadow){if(!hit)L+=sh;if(bn>=uB)break;o=no;d=nd;shadow=false;continue;}
    if(!hit&&!gr){vec3 e=bn==0?unACES(env(d)*uBgI):env(d)*uEnvI;if(bn==0)fa=min(e*uExp,vec3(1));L+=T*e;break;}
    vec3 P=o+d*tm,ng,n,al,tr=vec3(0);float ro=1.,sp=0.;
    if(!hit){ng=n=vec3(0,1,0);vec2 g=P.xz;float a=sin(g.x*.071+sin(g.y*.053)*2.)*sin(g.y*.083+sin(g.x*.047)*2.),b=sin(g.x*.43+sin(g.y*.31)*1.7)*sin(g.y*.37+sin(g.x*.29)*1.9);al=(uHasGrass?textureLod(tGrass,g/1.395,log2(max(1.,tm*.55*768./1.395/uRes.y))).rgb:vec3(.12,.16,.05))*uGround*(1.+.05*a+.05*b);al=mix(vec3(dot(al,vec3(.25,.65,.1))),al,.72)*1.12;}
    else{vec4 A=fe(tA,hi.x),B=fe(tA,hi.y),C=fe(tA,hi.z);int m=int(A.w+.5);vec4 m0=uM[m*4],m1=uM[m*4+1],m2=uM[m*4+2],m3=uM[m*4+3];vec2 w=A.xy*hb.x+B.xy*hb.y+C.xy*hb.z;vec3 pa=fe(tP,hi.x).xyz,e1=fe(tP,hi.y).xyz-pa,e2=fe(tP,hi.z).xyz-pa;ng=normalize(cross(e1,e2));n=normalize(fe(tN,hi.x).xyz*hb.x+fe(tN,hi.y).xyz*hb.y+fe(tN,hi.z).xyz*hb.z);if(dot(n,ng)<0.)n=mix(n,-n,m2.y);
      al=m0.rgb*(unpk(A.z)*hb.x+unpk(B.z)*hb.y+unpk(C.z)*hb.z);if(m1.w>=0.){al*=lin(textureLod(tMap,vec3(w.x,1.-w.y,m1.w),0.).rgb);if(m2.w>1.5&&bn==0){vec2 du=B.xy-A.xy,dv=C.xy-A.xy;float px=sqrt(abs(du.x*dv.y-du.y*dv.x)/max(1e-12,length(cross(e1,e2))))*1024.*tm*uPi[1][1]*2./uRes.y,k=1.-smoothstep(.35,1.5,px);if(k>.01){vec2 q1=mat2(.8,.6,-.6,.8)*w*4.7,q2=mat2(.6,-.8,.8,.6)*w*17.;float e=dot(lin(textureLod(tMap,vec3(q1.x,1.-q1.y,m1.w),0.).rgb),vec3(.3,.6,.1))/.265,h=dot(lin(textureLod(tMap,vec3(q2.x,1.-q2.y,m1.w),0.).rgb),vec3(.3,.6,.1))/.265;al*=mix(1.,clamp(e*.62+.38,.25,1.7)*clamp(h*.4+.6,.5,1.5),k*.85);}}}if(m2.y>.5){float y=dot(al,vec3(.25,.65,.1));al=mix(vec3(y),al,.82)*1.2;if(m3.w>0.&&dot(ng,d)>0.)al=mix(al,m3.r<0.?vec3(1.35,1.5,1.05)*y+.008:m3.rgb*clamp(.6+y*4.,.6,1.25),m3.w);sp=max(sp,.5);ro=min(ro,.75);}ro=m2.y>.5?ro:m0.a;sp=m2.y>.5?sp:m1.z;
      if(m2.x>=0.){vec4 x=textureLod(tNrm,vec3(w.x,1.-w.y,m2.x),0.);vec2 du=B.xy-A.xy,dv=C.xy-A.xy;float det=du.x*dv.y-du.y*dv.x;if(abs(det)>1e-12){vec3 t=normalize((e1*dv.y-e2*du.y)/det);t=normalize(t-n*dot(n,t));vec3 b=cross(n,t)*sign(dot(cross(n,t),(e2*du.x-e1*dv.x)/det));vec2 k=(x.xy*2.-1.)*m1.y;n=normalize(t*k.x+b*k.y+n*max(.2,sqrt(max(0.,1.-dot(k,k)))));}ro*=x.b;}
      if(dot(ng,d)>0.)ng=-ng;if(dot(n,ng)<0.)n=-n;if(m2.y>.5){tr=al*vec3(1.2,1.15,.55)*m2.z;}}
    al=min(al,.9);if(dot(n,d)>-.02)n=normalize(n-d*(dot(n,d)+.03));ro=clamp(ro,.08,1.);if(bn==0){fa=al;fn=n;fz=tm;}vec3 v=-d,t,b;float a2=ro*ro;a2*=a2;float nv=max(.001,dot(n,v)),F=(.04+.96*pow(1.-nv,5.)*(1.-ro*.8))*sp;
    // sunlight, from a point on its disc
    z=r4();basis(uSun,t,b);float ra=uSpread*sqrt(z.x),ph=6.2831853*z.y;vec3 l=normalize(uSun+t*cos(ph)*ra+b*sin(ph)*ra);float nl=dot(n,l);vec3 f=vec3(0);
    if(nl>0.&&dot(ng,l)>0.){f=al*(1.-F)*nl*.31830989;if(sp>0.){vec3 h=normalize(l+v);float nh=max(0.,dot(n,h)),D=a2/(3.14159*pow(nh*nh*(a2-1.)+1.,2.)),k=ro*ro*.5,G=1./((nv*(1.-k)+k)*(nl*(1.-k)+k)*4.);f+=vec3((.04+.96*pow(1.-max(0.,dot(v,h)),5.))*sp*D*G*nl);}}else if(nl<0.)f=tr*-nl*.31830989;
    sh=min(T*f*uSunE,vec3(20.));
    // next bounce
    vec4 y=r4();vec3 w;float ps=sp>0.?clamp(F*2.,.05,.6):0.;
    if(z.z<ps){float c=sqrt((1.-y.x)/(1.+(a2-1.)*y.x)),s=sqrt(max(0.,1.-c*c));basis(n,t,b);vec3 h=t*s*cos(6.2831853*y.y)+b*s*sin(6.2831853*y.y)+n*c;w=reflect(d,h);if(dot(w,ng)<=0.)T*=0.;T*=F/ps;}
    else{float mt=max(tr.r,max(tr.g,tr.b)),ma=max(al.r,max(al.g,al.b)),pt=mt/(mt+ma+1e-5);vec3 N=n;bool thru=z.w<pt;if(thru){N=-n;T*=tr/pt;}else T*=al*(1.-F)/(1.-pt);T/=1.-ps;basis(N,t,b);float r=sqrt(y.x);w=normalize(t*r*cos(6.2831853*y.y)+b*r*sin(6.2831853*y.y)+N*sqrt(max(0.,1.-y.x)));if(!thru&&dot(w,ng)<=0.)w=reflect(w,ng);}
    bn++;float mx=max(T.r,max(T.g,T.b));if(bn>2){float k=clamp(mx,.05,.95);if(y.z>k)T*=0.;else T/=k;}
    no=P+(dot(w,ng)>0.?ng:-ng)*uEps;nd=w;bool end=max(T.r,max(T.g,T.b))<1e-4;
    if(max(sh.r,max(sh.g,sh.b))>1e-5){o=P+(dot(l,ng)>0.?ng:-ng)*uEps;d=l;shadow=true;if(end)bn=99;}else{if(end||bn>=uB)break;o=no;d=nd;}}
  if(any(isnan(L))||any(isinf(L)))L=vec3(0);L=min(L,vec3(24.));oC=vec4(L,1.);float l=dot(L/(fa+.03),vec3(.25,.65,.1));oA=vec4(fa,l*l);oN=vec4(fn,fz);}`;
// ---- the page's own denoiser: an edge-avoiding wavelet filter (Dammertz et al. 2010, with the variance guide of SVGF, Schied et al. 2017).
// Leaf and bark colour are divided out first, so only the light is smoothed and the picture keeps its detail.
const head=`precision highp float;precision highp int;in vec2 vUv;uniform sampler2D tS,tA,tN,tC;uniform int uK;uniform float uCnt;uniform mat3 uV;`;
const prep=head+`out vec4 oC;vec4 g(ivec2 p){vec4 s=texelFetch(tS,p,0);float n=max(s.a,1e-4);vec4 a=texelFetch(tA,p,0)/n;vec3 c=s.rgb/n/(a.rgb+.03);float l=dot(c,vec3(.25,.65,.1));return vec4(c,max(0.,a.a-l*l)/n);}
void main(){ivec2 p=ivec2(gl_FragCoord.xy),z=textureSize(tS,0)-1;vec4 c=g(p);float v=0.,w=0.,m=0.,m2=0.;for(int j=-2;j<=2;j++)for(int i=-2;i<=2;i++){vec4 q=g(clamp(p+ivec2(i,j),ivec2(0),z));float k=exp(-float(i*i+j*j)*.3),l=dot(q.rgb,vec3(.25,.65,.1));v+=q.a*k;w+=k;m+=l*k;m2+=l*l*k;}v/=w;m/=w;m2/=w;if(uCnt<4.)v=max(v,max(0.,m2-m*m));
  float l=dot(c.rgb,vec3(.25,.65,.1)),lim=m+4.*sqrt(max(m2-m*m,0.))/2.5+.05;if(l>lim)c.rgb*=lim/l;oC=vec4(c.rgb,v);}`;
const wave=head+`out vec4 oC;void main(){ivec2 p=ivec2(gl_FragCoord.xy),z=textureSize(tC,0)-1;vec4 c=texelFetch(tC,p,0),n=texelFetch(tN,p,0)/uCnt;vec3 a=texelFetch(tA,p,0).rgb/uCnt;if(n.w<=0.){oC=c;return;}
  float l=dot(c.rgb,vec3(.25,.65,.1)),sl=2.6*sqrt(max(c.a,0.))+1e-3;vec3 s=vec3(0);float w=0.,v=0.;for(int j=-2;j<=2;j++)for(int i=-2;i<=2;i++){ivec2 q=p+ivec2(i,j)*uK;if(any(lessThan(q,ivec2(0)))||any(greaterThan(q,z)))continue;vec4 e=texelFetch(tC,q,0),m=texelFetch(tN,q,0)/uCnt;if(m.w<=0.)continue;vec3 b=texelFetch(tA,q,0).rgb/uCnt,dn=n.xyz-m.xyz,da=a-b;
    float h=(i==0?.375:abs(i)==1?.25:.0625)*(j==0?.375:abs(j)==1?.25:.0625),k=h*exp(-abs(l-dot(e.rgb,vec3(.25,.65,.1)))/sl-dot(dn,dn)*1.7-dot(da,da)*34.-abs(n.w-m.w)/(n.w*.02*float(uK)+.02));s+=e.rgb*k;v+=e.a*k*k;w+=k;}
  oC=vec4(s/w,v/(w*w));}`;
const join=head+`out vec4 oC;void main(){ivec2 p=ivec2(gl_FragCoord.xy);oC=vec4(texelFetch(tC,p,0).rgb*(texelFetch(tA,p,0).rgb/uCnt+.03),1.);}`;
// what the OptiX denoiser of the graphics driver takes: light, surface colour and direction, each averaged over the passes
const hand=head+`layout(location=0)out vec4 oC;void main(){ivec2 p=ivec2(gl_FragCoord.xy);vec4 c=texelFetch(tS,p,0);float n=max(c.a,1e-4);if(uK==0)oC=vec4(c.rgb/n,1.);else if(uK==1)oC=vec4(texelFetch(tA,p,0).rgb/n,1.);else{vec3 m=uV*(texelFetch(tN,p,0).xyz/n);oC=vec4(m*.5+.5,1.);}}`;
const show=`precision highp float;in vec2 vUv;out vec4 oC;uniform sampler2D tS;uniform float uExp;void main(){vec4 a=texture(tS,vUv);vec3 c=a.rgb/max(a.a,1e-4)*uExp/.6;const mat3 I=mat3(.59719,.076,.0284,.35458,.90834,.13383,.04823,.01566,.83777),O=mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602);c=I*c;c=(c*(c+.0245786)-.000090537)/(c*(.983729*c+.4329510)+.238081);c=clamp(O*c,0.,1.);oC=vec4(mix(pow(c,vec3(.41666))*1.055-.055,c*12.92,lessThanEqual(c,vec3(.0031308))),1.);}`;
const rawTex=(a,w,h,f=THREE.RGBAFormat)=>{const t=new THREE.DataTexture(a,w,h,f,THREE.FloatType);t.needsUpdate=true;return t};
// parts: {geo, inst:{m:Float32Array,c:Float32Array|null,n}, mat:{color,rough,spec,map,normal,ns,roughMap,alpha,leaf,light}}
export class Tracer{
  constructor(ren){this.ren=ren;this.n=0;this.on=false;this.tiles=3;this.tile=0;this.cam=new THREE.OrthographicCamera(-1,1,1,-1,0,1);const g=new THREE.PlaneGeometry(2,2),u=v=>({value:v});
    this.m=new THREE.RawShaderMaterial({glslVersion:THREE.GLSL3,vertexShader:'in vec3 position;in vec2 uv;'+vs,fragmentShader:fs,depthTest:false,depthWrite:false,blending:THREE.CustomBlending,blendSrc:THREE.OneFactor,blendDst:THREE.OneFactor,blendEquation:THREE.AddEquation,transparent:true,uniforms:{tB:u(null),tP:u(null),tA:u(null),tN:u(null),tC:u(null),tI:u(null),tEnv:u(null),tGrass:u(null),tMap:u(null),tNrm:u(null),uM:u(Array.from({length:MAXM*4},()=>new THREE.Vector4)),uPi:u(new THREE.Matrix4),uCw:u(new THREE.Matrix4),uSun:u(new THREE.Vector3(0,1,0)),uSunE:u(new THREE.Vector3),uGround:u(new THREE.Vector3(1,1,1)),uFill:u(new THREE.Vector3),uGy:u(0),uRot:u(0),uEnvI:u(1),uBgI:u(1),uSpread:u(.012),uEps:u(1e-4),uExp:u(1),uRes:u(new THREE.Vector2),uN:u(0),uB:u(5),uHasEnv:u(false),uHasGrass:u(false)}});
    this.d=new THREE.RawShaderMaterial({glslVersion:THREE.GLSL3,vertexShader:'in vec3 position;in vec2 uv;'+vs,fragmentShader:show,depthTest:false,depthWrite:false,uniforms:{tS:u(null),uExp:u(1)}});
    this.f={};for(const[k,f]of Object.entries({prep,wave,join,hand}))this.f[k]=new THREE.RawShaderMaterial({glslVersion:THREE.GLSL3,vertexShader:'in vec3 position;in vec2 uv;'+vs,fragmentShader:f,depthTest:false,depthWrite:false,uniforms:{tS:u(null),tA:u(null),tN:u(null),tC:u(null),uK:u(1),uCnt:u(1),uV:u(new THREE.Matrix3)}});this.q=new THREE.Mesh(g,this.m);this.q.frustumCulled=false;this.sc=new THREE.Scene;this.sc.add(this.q)}
  build(parts){this.free();const ms=[],lay=[],nl=[],cv=document.createElement('canvas');cv.width=cv.height=TX;const cx=cv.getContext('2d',{willReadFrequently:true}),pix=i=>{cx.clearRect(0,0,TX,TX);cx.drawImage(i,0,0,TX,TX);return cx.getImageData(0,0,TX,TX).data};
    const layer=(arr,key,make)=>{let i=arr.findIndex(e=>e.key===key);if(i<0){arr.push({key,data:make()});i=arr.length-1}return i};let nv=0,ni=0;
    for(const p of parts){const c=p.inst?p.inst.n:1,g=p.geo;nv+=g.attributes.position.count*c;ni+=(g.index?g.index.count:g.attributes.position.count)*c}
    const P=new Float32Array(nv*3),I=new Uint32Array(ni),W=Math.ceil(Math.sqrt(nv)),A=new Float32Array(W*W*4),N=new Float32Array(W*W*4),U=this.m.uniforms.uM.value,M=new THREE.Matrix4,v=new THREE.Vector3;let o=0,k=0;const e8=c=>Math.min(255,Math.round(Math.sqrt(Math.max(0,c)/4)*255));
    parts.slice(0,MAXM).forEach((p,mi)=>{const m=p.mat,g=p.geo,ps=g.attributes.position,no=g.attributes.normal,uv=g.attributes.uv,co=g.attributes.color,ix=g.index,vc=ps.count,cn=p.inst?p.inst.n:1;
      const l=m.map?layer(lay,m.map,()=>pix(m.map)):-1,nn=m.normal||m.roughMap?layer(nl,m.normal||m.roughMap,()=>{const a=m.normal?Uint8ClampedArray.from(pix(m.normal)):new Uint8ClampedArray(TX*TX*4).fill(128),r=m.roughMap?pix(m.roughMap):null;for(let i=0;i<TX*TX;i++)a[i*4+2]=r?r[i*4+1]:255;return a}):-1;
      U[mi*4].set(m.color.r,m.color.g,m.color.b,m.rough);U[mi*4+1].set(l>=0?m.alpha:0,m.ns??1,m.spec??1,l);U[mi*4+2].set(nn,m.leaf?1:0,m.light??.7,m.flag||0);U[mi*4+3].set(...(m.under||[0,0,0,0]));
      for(let c=0;c<cn;c++){const b=o;if(p.inst)M.fromArray(p.inst.m,c*16);const ic=p.inst?.c,pk=ic?e8(ic[c*3])+e8(ic[c*3+1])*256+e8(ic[c*3+2])*65536:0;for(let i=0;i<vc;i++,o++){v.fromBufferAttribute(ps,i);if(p.inst)v.applyMatrix4(M);P[o*3]=v.x;P[o*3+1]=v.y;P[o*3+2]=v.z;v.fromBufferAttribute(no,i);if(p.inst)v.transformDirection(M);N[o*4]=v.x;N[o*4+1]=v.y;N[o*4+2]=v.z;A[o*4]=uv?uv.getX(i):0;A[o*4+1]=uv?uv.getY(i):0;A[o*4+2]=ic?co?e8(ic[c*3]*co.getX(i))+e8(ic[c*3+1]*co.getY(i))*256+e8(ic[c*3+2]*co.getZ(i))*65536:pk:co?e8(co.getX(i))+e8(co.getY(i))*256+e8(co.getZ(i))*65536:e8(1)*65793;A[o*4+3]=mi}
        const nc=ix?ix.count:vc;for(let i=0;i<nc;i++)I[k++]=b+(ix?ix.getX(i):i)}});
    const G=new THREE.BufferGeometry;G.setAttribute('position',new THREE.BufferAttribute(P,3));G.setIndex(new THREE.BufferAttribute(I,1));const bvh=new MeshBVH(G,{strategy:CENTER,targetLeafSize:4,setBoundingBox:false}),s=this.s=new MeshBVHUniformStruct;s.updateFrom(bvh);
    const arr=l=>{const n=Math.max(1,l.length),a=new Uint8Array(TX*TX*4*n);l.forEach((e,i)=>a.set(e.data,i*TX*TX*4));const t=new THREE.DataArrayTexture(a,TX,TX,n);t.minFilter=t.magFilter=THREE.LinearFilter;t.wrapS=t.wrapT=THREE.RepeatWrapping;t.needsUpdate=true;return t};
    const u=this.m.uniforms;u.tB.value=s.bvhBounds;u.tC.value=s.bvhContents;u.tI.value=s.index;u.tP.value=s.position;this.own=[u.tA.value=rawTex(A,W,W),u.tN.value=rawTex(N,W,W),u.tMap.value=arr(lay),u.tNrm.value=arr(nl)];this.tris=ni/3;this.reset()}
  free(){this.s?.dispose();this.own?.forEach(t=>t.dispose());this.s=this.own=null}
  scene(o){const u=this.m.uniforms;u.uSun.value.copy(o.sun);u.uSunE.value.set(o.sunE.r,o.sunE.g,o.sunE.b);u.tEnv.value=o.env||null;u.uHasEnv.value=!!o.env;u.uRot.value=o.rot;u.uGy.value=o.gy||0;u.uEnvI.value=o.envI;u.uBgI.value=o.bgI;u.tGrass.value=o.grass||null;u.uHasGrass.value=!!o.grass;u.uGround.value.set(o.ground.r,o.ground.g,o.ground.b);u.uExp.value=this.d.uniforms.uExp.value=o.exp;u.uEps.value=Math.max(2e-5,o.size*1.2e-5);u.uB.value=o.bounces;this.reset()}
  reset(){this.n=0;this.tile=0;this.clean=true;this.age=(this.age||0)+1;this.shown=null}
  target(k,type,w=this.rt.width,h=this.rt.height){const t=this.tg??={};if(!t[k]||t[k].width!==w||t[k].height!==h){t[k]?.dispose();t[k]=new THREE.WebGLRenderTarget(w,h,{type,minFilter:THREE.LinearFilter,magFilter:THREE.LinearFilter,depthBuffer:false})}return t[k]}
  pass(m,to,set){const r=this.ren,was=r.getRenderTarget(),t=r.toneMapping,[a,b,c]=this.rt.textures,u=m.uniforms;u.tS.value=a;u.tA.value=b;u.tN.value=c;u.uCnt.value=Math.max(1,this.n);for(const k in set)u[k].value=set[k];r.toneMapping=THREE.NoToneMapping;r.setRenderTarget(to);this.q.material=m;r.render(this.sc,this.cam);r.setRenderTarget(was);r.toneMapping=t}
  // smooths the light collected so far; the collected light itself stays as it is
  denoise(){const H=THREE.HalfFloatType,f=this.f;let a=this.target('a',H),b=this.target('b',H);this.pass(f.prep,a);for(const k of[1,2,4,8,16]){this.pass(f.wave,b,{tC:a.texture,uK:k});[a,b]=[b,a]}const o=this.target('out',H);this.pass(f.join,o,{tC:a.texture});this.shown=o.texture}
  // the three pictures for the OptiX denoiser, and the way back
  layers(cam){const w=this.rt.width,h=this.rt.height,o=[],V=new THREE.Matrix3().setFromMatrix4(cam.matrixWorldInverse);for(let k=0;k<3;k++){const t=this.target('h'+(k?1:0),k?THREE.UnsignedByteType:THREE.HalfFloatType),d=k?new Uint8Array(w*h*4):new Uint16Array(w*h*4);this.pass(this.f.hand,t,{uK:k,uV:V});this.ren.readRenderTargetPixels(t,0,0,w,h,d);o.push(new Uint8Array(d.buffer))}return{w,h,color:o[0],albedo:o[1],normal:o[2],age:this.age,n:this.n}}
  take(l,bytes){if(l.age!==this.age||!bytes||bytes.length!==l.w*l.h*8)return false;this.back?.dispose();const t=this.back=new THREE.DataTexture(new Uint16Array(bytes.buffer,bytes.byteOffset,l.w*l.h*4),l.w,l.h,THREE.RGBAFormat,THREE.HalfFloatType);t.minFilter=t.magFilter=THREE.LinearFilter;t.needsUpdate=true;this.shown=t;return true}
  size(w,h){if(this.rt&&this.rt.width===w&&this.rt.height===h)return;this.rt?.dispose();this.rt=new THREE.WebGLRenderTarget(w,h,{count:3,type:THREE.FloatType,minFilter:THREE.LinearFilter,magFilter:THREE.LinearFilter,depthBuffer:false});this.m.uniforms.uRes.value.set(w,h);this.reset()}
  // one tile of one sample; tiles grow or shrink so that the screen stays responsive
  step(cam){const r=this.ren,u=this.m.uniforms,k=this.tiles,{width:w,height:h}=this.rt,x=this.tile%k,y=k-1-(this.tile/k|0),x0=Math.floor(w*x/k),y0=Math.floor(h*y/k),was=r.getRenderTarget(),ac=r.autoClear;cam.updateMatrixWorld();u.uPi.value.copy(cam.projectionMatrixInverse);u.uCw.value.copy(cam.matrixWorld);u.uN.value=this.n;r.autoClear=false;r.setRenderTarget(this.rt);if(this.clean){const c=r.getClearColor(new THREE.Color),al=r.getClearAlpha();r.setClearColor(0,0);r.clear(true,false,false);r.setClearColor(c,al);this.clean=false}
    this.rt.scissorTest=true;this.rt.scissor.set(x0,y0,Math.floor(w*(x+1)/k)-x0,Math.floor(h*(y+1)/k)-y0);r.setRenderTarget(this.rt);this.q.material=this.m;r.render(this.sc,this.cam);this.rt.scissorTest=false;r.setRenderTarget(was);r.autoClear=ac;if(++this.tile>=k*k){this.tile=0;this.n++;return true}return false}
  pace(ms){if(this.tile)return;const r=this.reps||1;if(ms>70){if(r>1)this.reps=Math.max(1,r>>1);else if(this.tiles<14)this.tiles++}else if(ms<24){if(this.tiles>1)this.tiles--;else if(r<32)this.reps=r+1}}
  draw(){const r=this.ren,t=r.toneMapping;r.toneMapping=THREE.NoToneMapping;this.d.uniforms.tS.value=this.shown||this.rt.textures[0];this.q.material=this.d;r.render(this.sc,this.cam);r.toneMapping=t}
}
