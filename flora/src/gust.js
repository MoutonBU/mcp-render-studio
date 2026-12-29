// The wind in the live view. Not a set of sine waves laid over the plant, but the plant answering a real wind: gusts with the energy fall of measured wind pass through the crown from the windward side,
// and the trunk and twenty-four groups of limbs (eight directions, three heights) are damped springs that are pushed by the air at their own place, and shaken by the trunk that carries them.
// The trunk swings by the rule for its height, thickness and wood; leaves add damping (8.6 per cent in leaf against 3.9 bare, measured on trees by Jackson et al. 2019) and slow the swing by about a fifth.
import{freqOf}from'./moving.js';
const cl=(v,a,b)=>v<a?a:v>b?b:v,TAU=6.28318530718,rnd=s=>{let a=(s*2654435761)>>>0||1;return()=>{a=(a+0x6D2B79F5)|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}};
export const AZ=8,LV=3,speedOf=w=>w<=0?0:16*Math.pow(w,1.15);
export function airflow(U){const K=44,R=rnd(41),W=[[],[]];for(const l of W)for(let k=0;k<K;k++){const f=.018*Math.pow(160,k/(K-1));l.push([f,R()*TAU,R()])}
  const blow=(i,t,u)=>{/* one number, about -2.5 to 2.5: how the wind is above or below its mean */let s=0,e=0;for(const[f,p]of W[i]){const x=f*60/u,a=Math.sqrt(f*(60/u)/Math.pow(1+6*x,5/3));s+=a*Math.sin(TAU*f*t+p);e+=a*a/2}return s/Math.sqrt(e)};
  const n=AZ*LV,st={x:new Float64Array(n+1),vx:new Float64Array(n+1),y:new Float64Array(n+1),vy:new Float64Array(n+1),z:new Float64Array(n+1),vz:new Float64Array(n+1)},own=Array.from({length:n},()=>[.88+.26*R(),(R()-.5)*.5]);let last=NaN,key='',ax=0,ay=0;
  const out={trunk:U.uTk.value,limb:U.uLm.value,f0:0,u:0,mean:0};
  function step(t,o){const u0=speedOf(o.wind);out.mean=u0;if(!(u0>.05)){U.uTk.value.set(0,0,0,0);U.uFw.value=0;U.uLe.value=0;for(const v of U.uLm.value)v.set(0,0,0);last=NaN;out.f0=0;return}
    const{H,D,R:Rc,bio,seed}=o,leafy=o.leafy?1:0,small=H<2.2,f0=(small?cl(2.6/Math.pow(Math.max(.15,H),.45)*(bio.kind==='grass'?.62:1),.9,3.2):freqOf(D,H,Rc*2,bio.stiff))*(leafy?1:1.19),ex=2-.6*bio.vogel,slim=small?1:cl(H/Math.max(.02,D)/26,.12,1.5)/cl(bio.stiff,.8,1.25);out.f0=f0;const k=[H,D,Rc,o.wind,bio.name].join();let from=last;if(k!==key||!(t>=last)||t-last>1.2){key=k;from=t-5;if(!(t>=last)||t-last>1.2)for(const q in st)st[q].fill(0)}last=t;if(t<=from)return;
    const I=(bio.kind==='grass'?.40:.27)*(.35+1.3*o.gust),m=Math.max(1,Math.ceil((t-from)*(f0>1.6?140:90))),h=(t-from)/m,ca=o.dx,sa=o.dz,b=small?.16:.045+.045*leafy,al=new Float64Array(n),c0=new Float64Array(n),fz=new Float64Array(n),sc=new Float64Array(n);
    for(let l=0;l<LV;l++)for(let a=0;a<AZ;a++){const i=l*AZ+a,q=a/AZ*TAU,hz=.22+.36*l,wx=Math.cos(q)*ca+Math.sin(q)*sa;c0[i]=wx*Rc*.62/u0;/* high shoots are shorter and quicker than the long low limbs */const rel=cl((Rc/H)*(1.15-.32*l),.12,1);fz[i]=TAU*cl(f0*Math.pow(1/rel,.62)*own[i][0],f0*1.05,small?4:3.4);sc[i]=(bio.kind==='palm'?.24:.105)*Math.pow(hz*H/10+.08,.2*ex)*(.55+.45*Math.sqrt(Math.max(0,1-wx*wx)))/Math.pow(cl(bio.stiff,.7,1.4),.7)}
    const om=TAU*f0,T=n;for(let s=1;s<=m;s++){const q=from+s*h,g=blow(0,q,u0),c=blow(1,q,u0),u=Math.max(0,u0*(1+I*g))*Math.pow(Math.max(.12,H*.7/10),.2);out.u=u;const mx=small?.42:.20,to=mx*Math.tanh((small?.16:.015*slim)*Math.pow(u/8,ex)/mx),tc=(small?.05:.007*slim)*c*Math.pow(u0/8,ex),za=b+.0035*u;
      ax=om*om*(to-st.x[T])-2*za*om*st.vx[T];ay=om*om*1.08*(tc-st.y[T])-2*za*om*st.vy[T];st.vx[T]+=ax*h;st.x[T]+=st.vx[T]*h;st.vy[T]+=ay*h;st.y[T]+=st.vy[T]*h;
      // the limbs need the wind at their own place; it is worked out at every fourth step, which is far finer than a gust
      if(s===1||s%4===0)for(let i=0;i<n;i++)al[i]=Math.max(0,u0*(1+I*blow(0,q-c0[i],u0)));
      for(let i=0;i<n;i++){const w=fz[i],z=b*1.25+.0035*u,ui=al[i],p=2.6*Math.tanh(Math.pow(ui/8,ex)/2.6),fx=sc[i]*p,fy=sc[i]*.42*Math.sin(TAU*(.23+.03*(i%5))*q+i*1.3+c)*p,fv=sc[i]*(.30*Math.sin(w*.9*q+i*2.1)*.35*p-own[i][1]*p*.5);
        st.vx[i]+=(w*w*(fx-st.x[i])-2*z*w*st.vx[i]-ax*1.5)*h;st.x[i]+=st.vx[i]*h;st.vy[i]+=(w*w*1.12*(fy-st.y[i])-2*z*w*st.vy[i]-ay*1.5)*h;st.y[i]+=st.vy[i]*h;st.vz[i]+=(w*w*(fv-st.z[i])-2*z*w*st.vz[i])*h;st.z[i]+=st.vz[i]*h}}
    U.uTk.value.set(cl(st.x[T],-.45,.45)*H,cl(st.y[T],-.3,.3)*H,Rc,out.u);const L=Math.max(.05,Rc);for(let i=0;i<n;i++)U.uLm.value[i].set(cl(st.x[i],-.5,bio.kind==='palm'?.78:.5)*L,cl(st.z[i],-.4,.4)*L,cl(st.y[i],-.4,.4)*L);
    U.uFw.value=bio.flutter*cl(.05+.30*Math.pow(out.u/9,.8),0,.62);U.uLe.value=cl((out.u-4)/26,0,.7)*(bio.conifer?.4:1)}
  return{step,out,speedOf}}
// what a point of the plant does: x along the wind, y up, z across
export const SWAY=`uniform float uGu,uT,uW,uH,uF,uFr,uPm,uFw,uLe;uniform vec3 uD,uC;uniform vec4 uTk;uniform vec3 uLm[24];vec3 limbAt(float a,int l){float f=a*8.;int i=int(floor(f));f-=floor(f);f=f*f*(3.-2.*f);return mix(uLm[l*8+(i&7)],uLm[l*8+((i+1)&7)],f);}
/* the fronds of a palm nod and swing, each in its own time, most at the tip */vec3 frondSway(vec3 p){float d=length(p.xz-uC.xz),q=clamp(d/uPm,0.,1.3),a=atan(p.x-uC.x,p.z-uC.z),k=sin(a*3.)*2.1+sin(a*7.+1.)*1.3;vec2 t=vec2(cos(a),-sin(a));float n=q*q*min(1.,uTk.w/13.)*uPm;return vec3(t.x*sin(uT*1.2+k-q*1.4)*n*.06,(sin(uT*1.6+k*1.7-q*1.6)+.4*sin(uT*3.1+k-q*2.4))*n*.055,t.y*sin(uT*1.2+k-q*1.4)*n*.06);}
vec3 sway(vec3 p){
#ifdef STILL
return vec3(0.);
#endif
if(uTk.w<=0.)return vec3(0.);vec3 c=vec3(-uD.z,0.,uD.x);float h=clamp(p.y/uH,0.,1.15);vec3 b=(uD*uTk.x+c*uTk.y)*h*h*(1.5-.5*h);b.y-=dot(b,b)/max(.4,p.y+.3)*.5;
float r=length(p.xz),q=clamp(r/max(.05,uTk.z),0.,1.25),a=r<1e-4?0.:fract(atan(p.z,p.x)/6.2831853+1.),v=clamp((h-.22)/.36,0.,1.999);int l=int(v);v-=float(l);v=v*v*(3.-2.*v);vec3 m=mix(limbAt(a,l),limbAt(a,l+1),v)*pow(q,1.45);vec3 s=uD*m.x+c*m.z;s.y=m.y-dot(s,s)/max(.4,r)*.35;
/* the thin wood at the end of the limbs is quicker than the limb: neighbours still go together */float k=2.2/max(2.,uH),e=uT*4.6-dot(p.xz,uD.xz)*k*3.;s+=(uD*sin(e+p.y*k*2.1)+c*.8*sin(e*.83+p.y*k*1.9+dot(p.xz,c.xz)*k*2.)+vec3(0.,.8,0.)*sin(e*1.17+r*k*2.6))*min(uTk.z,3.5)*.0075*min(1.6,uTk.w/8.)*q;
return b+s+(uPm>0.?frondSway(p):vec3(0.));}
`;
