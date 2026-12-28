// Curves: how much of a thing happens, and where. One value per layer and per thing (gravity, angle, length...), and up to four curves that say
// where on the plant it counts: from the ground to the top, along what the branch stands on, along the twig and along the branch or leaf itself.
// A curve point is [place 0..1, strength -1..1]: 1 is the value as set, 0 nothing, below 0 the other way round. Everything works on the grown plant.
import{levelOf}from'./angle.js';
const cl=(v,a,b)=>v<a?a:v>b?b:v,hyp=Math.hypot,PI2=Math.PI*2;
export const CL=[['all','Whole tree'],['trunk','Trunk'],['boughs','Limbs'],['branches','Branches'],['small','Small branches'],['twigs','Twigs'],['leaf','Leaves']];
export const CW={grav:['Gravity','Lifts','Hangs'],ang:['Angle','Steeper','Wider'],len:['Length','Shorter','Longer'],thk:['Thickness','Thinner','Thicker'],zig:['Zigzag','Straighter','More corners'],curl:['Curl','Rolls up','Rolls under'],twi:['Twist','To the left','To the right'],num:['How many','Fewer','More'],sky:['To the sky','Edge up, like gum leaves','Face to the sky'],out:['Outward','Faces inward','Faces outward']};
const WH={all:['grav','ang','len','thk','zig','curl','twi','num'],trunk:['grav','ang','thk','zig','curl','twi'],boughs:['grav','ang','len','thk','zig','curl','twi','num'],twigs:['grav','ang','len','zig','curl','num'],leaf:['grav','ang','len','curl','twi','sky','out','num']};WH.branches=WH.small=WH.boughs;
export const whats=(k,tree)=>tree?WH[k]:k==='leaf'?['grav','ang','len','curl','num']:k==='trunk'?['ang','thk','curl']:['grav','ang','len','curl','num'];
// which places a thing can follow. h: the plant from the ground up, p: what it stands on, s l c: the trunk, the limb and the branch further back
// that carry it (the parent's parent and so on), t: the twig, b: itself. Each has its own curve and they work together
export const AXS='hslcptb',PAR='pcls';
export const axesOf=(k,w,tree)=>k==='trunk'?'b':k==='leaf'?(tree?'hplst':w==='curl'?'':'p')+(w==='grav'||w==='curl'?'b':''):'h'+(tree?{branches:'ps',small:'pls',twigs:'cls'}[k]||'p':'p')+(w==='ang'||w==='num'?'':'b');
const okc=c=>Array.isArray(c)&&c.length>1&&c.length<13&&c.every((p,i)=>Array.isArray(p)&&p.length===2&&p.every(Number.isFinite)&&(!i||p[0]>=c[i-1][0]));
export const EVEN=[[0,1],[1,1]],isEven=c=>!c||c.every(p=>Math.abs(p[1]-1)<.004);
export function cleanCur(j){const q={};if(j&&typeof j==='object')for(const[k]of CL){const l=j[k];if(!l||typeof l!=='object')continue;for(const w of WH[k]){const e=l[w];if(!e||typeof e!=='object')continue;const o={v:cl(+e.v||0,-1,1),r:cl(+e.r||0,0,1)};if(Math.abs(o.v)<.004&&o.r<.004)continue;for(const a of AXS)if(okc(e[a])&&!isEven(e[a])){const c=e[a].map(p=>[cl(p[0],0,1),cl(p[1],-1,1)]);c[0][0]=0;c.at(-1)[0]=1;o[a]=c}if(typeof e.m==='string'){const m=[...PAR].filter(a=>e.m.includes(a)&&o[a]).join('');if(m)o.m=m}if(e.u===true&&[...AXS].filter(a=>o[a]).length>1)o.u=true;(q[k]??={})[w]=o}}if(j&&j.nat===false&&Object.keys(q).length)q.nat=false;return q}
const WOOD=['all','trunk','boughs','branches','small','twigs'];
export const curOn=c=>!!c&&WOOD.some(k=>c[k]&&Object.keys(c[k]).length);
// a smooth line through the points that never swings past them
export function lineOf(c){const n=c.length,x=c.map(p=>p[0]),y=c.map(p=>p[1]),h=[],d=[],m=[];for(let i=0;i<n-1;i++){h[i]=Math.max(1e-6,x[i+1]-x[i]);d[i]=(y[i+1]-y[i])/h[i]}for(let i=0;i<n;i++)m[i]=!i?d[0]:i===n-1?d[n-2]:d[i-1]*d[i]<=0?0:(()=>{const a=2*h[i]+h[i-1],b=h[i]+2*h[i-1];return(a+b)/(a/d[i-1]+b/d[i])})();
  return u=>{u=cl(u,0,1);let i=0;while(i<n-2&&u>x[i+1])i++;const t=cl((u-x[i])/h[i],0,1),a=t*t,b=a*t;return y[i]*(2*b-3*a+1)+m[i]*h[i]*(b-2*a+t)+y[i+1]*(3*a-2*b)+m[i+1]*h[i]*(b-a)}}
const N=64,tab=c=>{if(isEven(c))return null;const f=lineOf(c);return Float32Array.from({length:N+2},(_,i)=>f(Math.min(1,i/N)))},at=(t,u)=>{if(!t)return 1;const f=cl(u,0,1)*N,i=f|0;return t[i]+(t[i+1]-t[i])*(f-i)};
const avg=t=>{if(!t)return 1;let s=0;for(let i=0;i<=N;i++)s+=Math.abs(t[i]);return s/(N+1)};
const comp=e=>e?{v:e.v,r:e.r||0,h:tab(e.h),s:tab(e.s),l:tab(e.l),c:tab(e.c),p:tab(e.p),t:tab(e.t),b:tab(e.b),m:e.m||'',u:!!e.u}:null;
const hash=(a,b,c)=>{const x=Math.sin(a*127.1+b*311.7+c*74.7)*43758.5453;return x-Math.floor(x)};
const crs=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],nrm=v=>{const l=hyp(v[0],v[1],v[2])||1;return[v[0]/l,v[1]/l,v[2]/l]};
const mul=(a,b)=>[a[3]*b[0]+a[0]*b[3]+a[1]*b[2]-a[2]*b[1],a[3]*b[1]-a[0]*b[2]+a[1]*b[3]+a[2]*b[0],a[3]*b[2]+a[0]*b[1]-a[1]*b[0]+a[2]*b[3],a[3]*b[3]-a[0]*b[0]-a[1]*b[1]-a[2]*b[2]],turn=(q,v)=>{const a=q[1]*v[2]-q[2]*v[1],b=q[2]*v[0]-q[0]*v[2],c=q[0]*v[1]-q[1]*v[0],x=2*a,y=2*b,z=2*c;return[v[0]+q[3]*x+q[1]*z-q[2]*y,v[1]+q[3]*y+q[2]*x-q[0]*z,v[2]+q[3]*z+q[0]*y-q[1]*x]},about=(a,t)=>{const s=Math.sin(t/2);return[a[0]*s,a[1]*s,a[2]*s,Math.cos(t/2)]};
// a chance either way; longer and thicker counts for less than shorter and thinner, so the average stays as it was
const luck=(r,R,big)=>{const x=r*(2*R-1);return big&&x>0?x*.62:x};
const PI_=['grav','ang','len','thk','zig','curl','twi','num','sky','out'];
// where every branch stands: on the trunk, on the limb, on the branch and on whatever it grows from. Raw places run from the foot of the parent to
// its tip; measured ones (the usual way) from the first branch of that kind on the parent to the last, so a bare stem does not eat up half the curve
export function places(T,u){const n=T.n,st=u.st,lv=u.lv,raw={s:new Float32Array(n).fill(-1),l:new Float32Array(n).fill(-1),c:new Float32Array(n).fill(-1),p:new Float32Array(n).fill(-1)},kind=new Uint8Array(n),R=[new Map,new Map];
  for(let i=1;i<n;i++){const p=T.par[i];if(p<0||st[i]!==i||!lv[i])continue;const a=st[p],L=lv[i];kind[i]=u.key(i)==='twigs'?1:0;raw.p[i]=u[p];if(L===1)raw.s[i]=u[p];else{raw.s[i]=raw.s[a];if(L===2)raw.l[i]=u[p];else{raw.l[i]=raw.l[a];raw.c[i]=L===3?u[p]:raw.c[a]}}const m=R[kind[i]],e=m.get(a);if(!e)m.set(a,[u[p],u[p],1]);else{e[0]=Math.min(e[0],u[p]);e[1]=Math.max(e[1],u[p]);e[2]++}}
  const rel=(i,x)=>{const e=R[kind[i]].get(st[T.par[i]]);return!e||e[2]<3||e[1]-e[0]<.12?x:cl((x-e[0])/(e[1]-e[0]),0,1)},out={raw,s:raw.s.slice(),l:raw.l.slice(),c:raw.c.slice(),p:raw.p.slice()};
  for(let i=1;i<n;i++){const p=T.par[i];if(p<0||st[i]!==i||!lv[i])continue;const a=st[p],L=lv[i],q=rel(i,u[p]);out.p[i]=q;if(L===1)out.s[i]=q;else{out.s[i]=out.s[a];if(L===2)out.l[i]=q;else{out.l[i]=out.l[a];out.c[i]=L===3?q:out.c[a]}}}
  out.of=(e,x,s)=>{const v=(e.m&&e.m.includes(x)?raw:out)[x][s];return v};return out}
// Several curves at once. Usually a thing happens where all of them say so: the strengths are multiplied, as a parent curve times the curve of the
// parent's parent. With u it happens wherever one of them says so
const both=(e,L)=>{if(e.u&&L.length>1&&L.every(v=>v>=0)){let k=1;for(const v of L)k*=1-Math.min(1,v);return 1-k}let k=1;for(const v of L)k*=v;return k};
const stand=(e,W,s,L)=>{for(const x of PAR)if(e[x]){const v=W.of(e,x,s);if(v>=0)L.push(at(e[x],v))}return L};
// Real weight. A branch is a beam held at one end: it bends by the weight beyond a point times how far out that weight hangs, divided by the
// stiffness of the wood there, which grows with the fourth power of the thickness. So long, thin, leafy wood hangs and stout wood hardly moves.
// Rising the other way is the work of the young end that grows to the light. Gives the share along each branch and how each compares with its layer
export function burden(T,u,twig){const n=T.n,st=u.st,M=new Float64Array(n),mx=new Float64Array(n),mz=new Float64Array(n),K=new Float32Array(n),tot=new Float32Array(n),len=new Float32Array(n),F=new Float32Array(n).fill(1),fine=twig*1.48;
  for(let i=n-1;i>0;i--){const p=T.par[i];if(p<0)continue;const d=hyp(T.X[i]-T.X[p],T.Y[i]-T.Y[p],T.Z[i]-T.Z[p]),r=T.rad[i],w=3.1416*r*r*d*950+(r<fine?d*.09:0);M[i]+=w;mx[i]+=w*T.X[i];mz[i]+=w*T.Z[i];M[p]+=M[i];mx[p]+=mx[i];mz[p]+=mz[i];const q=M[i]||1e-9,a=hyp(mx[i]/q-T.X[p],mz[i]/q-T.Z[p]);K[i]=q*Math.max(a,d*.15)/Math.pow(Math.max(r,.0015),4);const s=st[i];tot[s]+=K[i]*d;len[s]+=d}
  const by={};for(let i=1;i<n;i++)if(st[i]===i&&T.par[i]>=0&&u.lv[i]&&tot[i]>0)(by[u.key(i)]??=[]).push(tot[i]);for(const k in by){by[k].sort((a,b)=>a-b);by[k]=by[k][by[k].length>>1]||1}
  for(let i=1;i<n;i++){const s=st[i];if(T.par[i]<0||!u.lv[i])continue;if(s===i)F[i]=cl(Math.pow(tot[i]/(by[u.key(i)]||1),.3),.45,1.6)}const W=new Float32Array(n).fill(1),sum=new Float32Array(n);for(let i=1;i<n;i++){const p=T.par[i],s=st[i];if(p<0)continue;W[i]=.2+.8*cl(K[i]*len[s]/(tot[s]||1),.05,3);if(p>0&&st[p]===s)W[i]=W[p]*.55+W[i]*.45;const d=hyp(T.X[i]-T.X[p],T.Y[i]-T.Y[p],T.Z[i]-T.Z[p]);sum[s]+=W[i]*d}for(let i=1;i<n;i++){const s=st[i];if(T.par[i]>=0&&sum[s]>0)W[i]*=len[s]/sum[s]}return{W,F}}
// what one branch gets of one thing: the value of its layer and that of the whole tree together
function reader(cu,seed,W,B){const C={};for(const k of WOOD)if(cu[k]){C[k]={};for(const w in cu[k])C[k][w]=comp(cu[k][w])}
  const one=(e,w,s,h,b,i)=>{if(!e)return 0;let v=e.v;if(e.r)v+=luck(e.r,hash(s,PI_.indexOf(w)+1,seed),w==='len'||w==='thk');const L=[];if(e.h)L.push(at(e.h,h));stand(e,W,s,L);if(e.b)L.push(at(e.b,b));v*=both(e,L);if(e.b&&(w==='grav'||w==='curl'))v/=Math.max(.24,avg(e.b));if(w==='grav'&&B)v*=v>0?B.F[s]*(e.b?1:B.W[i]):e.b?1:.35+1.3*b;return v};
  return(k,w,s,h,b,i)=>one(C[k]?.[w],w,s,h,b,i)+(C.all&&k!=='trunk'?one(C.all[w],w,s,h,b,i):0)}
const has=(cu,w)=>WOOD.some(k=>cu[k]?.[w]);
// the branches that go when there are to be fewer
export function fewer(T,cu,{twig,seed=1}){if(!has(cu,'num'))return[];const u=levelOf(T,twig),get=reader(cu,seed,places(T,u)),o=[];let H=.01;for(let i=0;i<T.n;i++)H=Math.max(H,T.Y[i]);for(let i=1;i<T.n;i++){const p=T.par[i];if(p<0||u.st[i]!==i||!u.lv[i])continue;const v=get(u.key(i),'num',i,T.Y[p]/H,0,i);if(v<0&&hash(i,91,seed)>1+v)o.push(i)}return o}
export function curveWood(T,cu,{twig,seed=1}){const n=T.n,u=levelOf(T,twig),st=u.st,get=reader(cu,seed,places(T,u),cu.nat!==false&&has(cu,'grav')?burden(T,u,twig):null),fine=twig*1.48,on={};for(const w of PI_)on[w]=has(cu,w);
  const X=new Float32Array(T.X),Y=new Float32Array(T.Y),Z=new Float32Array(T.Z),rad=new Float32Array(T.rad),q=new Float32Array(n*4),len=new Float32Array(n),end=new Int32Array(n).fill(-1),foot=new Int32Array(n).fill(-1),S=new Float32Array(n).fill(1),B0=new Float32Array(n).fill(1),out=T.out&&T.out.length===n*3?new Float32Array(T.out):null;let H=.01;
  for(let i=0;i<n;i++)H=Math.max(H,T.Y[i]);for(let i=1;i<n;i++){const p=T.par[i],s=st[i];if(p<0)continue;len[s]+=hyp(T.X[i]-T.X[p],T.Y[i]-T.Y[p],T.Z[i]-T.Z[p]);end[s]=i;if(foot[s]<0||u[i]<=.35)foot[s]=i}
  const Q=i=>[q[i*4],q[i*4+1],q[i*4+2],q[i*4+3]],put=(i,r)=>{const m=hyp(r[0],r[1],r[2],r[3])||1;for(let e=0;e<4;e++)q[i*4+e]=r[e]/m},hv=s=>nrm([hash(s,1,seed)-.5,hash(s,2,seed)-.5,hash(s,3,seed)-.5]),side=(d,s)=>{const a=crs(d,hv(s));return hyp(...a)<.05?nrm(crs(d,[.31,.2,.93])):nrm(a)},roll=new Map,lean0=hash(7,8,seed)*PI2,lean=[Math.cos(lean0),0,Math.sin(lean0)];q[3]=1;let tl=0;
  for(let i=1;i<n;i++){const p=T.par[i];if(p<0){put(i,[0,0,0,1]);continue}const v=[T.X[i]-T.X[p],T.Y[i]-T.Y[p],T.Z[i]-T.Z[p]],m0=hyp(...v)||1e-6,s=st[i],first=s===i,lv=u.lv[i],k=u.key(i),b=u[i],h=T.Y[i]/H,ps=T.par[s],hf=ps>=0?T.Y[ps]/H:0,ds=m0/(len[s]||1),G=w=>on[w]?get(k,w,s,h,b,i):0;let r=Q(p),own=null;
    if(on.ang){if(!lv){/* the trunk leans, as far at every height as the curve says */const f=j=>get('trunk','ang',s,0,u[j],j)*58*Math.PI/180,w=f(i)-(st[p]===s?f(p):0);if(w)r=mul(about(lean,w),r)}
      else if(first){const a=get(k,'ang',s,hf,0,i)*72*Math.PI/180;if(a){const g=T.par[p],pd=turn(r,g>=0?nrm([T.X[p]-T.X[g],T.Y[p]-T.Y[g],T.Z[p]-T.Z[g]]):[0,1,0]),c=foot[i]<0?i:foot[i],bd=turn(r,nrm([T.X[c]-T.X[p],T.Y[c]-T.Y[p],T.Z[c]-T.Z[p]])),t=Math.acos(cl(dot(pd,bd),-1,1));let x=crs(pd,bd);if(hyp(...x)<.02)x=side(pd,i);r=mul(about(nrm(x),cl(t+a,.06,2.9)-t),r)}}}
    const g=G('grav');if(g){const d=nrm(turn(r,v)),sg=g>0?-1:1;let a=crs(d,[0,sg,0]),m=hyp(...a);if(m<.12){a=lv?side(d,s):lean;m=.25}const left=Math.acos(cl(d[1]*sg,-1,1)),w=Math.min(left*.5,Math.abs(g)*(lv?2.5:1.5)*ds*Math.min(1,m*1.3+.12));r=mul(about(nrm(a),w),r)}
    const c=G('curl');if(c){let a=roll.get(s);if(!a){const d=nrm(turn(r,v));a=crs(d,[0,-1,0]);if(hyp(...a)<.12)a=lv?side(d,s):lean;a=nrm(a);roll.set(s,a)}r=mul(about(a,c*4.6*ds),r)}
    const t=G('twi');if(t){const d=nrm(turn(r,v)),e1=side(d,s),e2=crs(d,e1),th=t*PI2*2.4*b,co=Math.min(.7,Math.abs(t)*.62)*Math.min(1,b*5);r=mul(about(d,t*PI2*1.2*ds),r);own=nrm([0,1,2].map(e=>d[e]*Math.cos(co)+(e1[e]*Math.cos(th)+e2[e]*Math.sin(th))*Math.sin(co)))}
    const z=G('zig');if(z>0){const d=own||nrm(turn(r,v)),D=len[s]/cl(Math.round(len[s]/(T.rad[s]*22+1e-4)),4,11),x=b*len[s]/D+.5+.35*(hash(s,4,seed)-.5),j=x|0,a=side(d,s*3+((j/3)|0));own=turn(about(a,(j%2?1:-1)*z*.72*(.6+.7*hash(s,j+9,seed))*Math.min(1,b*len[s]/D*2)),d)}else if(z<0&&end[s]>=0){const d=own||nrm(turn(r,v)),e=end[s],c=turn(r,nrm([T.X[e]-T.X[ps],T.Y[e]-T.Y[ps],T.Z[e]-T.Z[ps]])),w=Math.min(1,-z);own=nrm(d.map((q,e)=>q*(1-w)+c[e]*w))}
    // length: what hangs on a branch follows it a good part of the way
    if(on.len){if(first)B0[s]=Math.pow(S[p],.62);const f=lv?get(k,'len',s,hf,b,i):0;S[i]=Math.max(.03,B0[s]*(f>=0?1+1.5*f:1+.96*Math.max(-1,f)))}
    put(i,r);const w=own?own.map(x=>x*m0):turn(Q(i),v),L=S[i];X[i]=X[p]+w[0]*L;Y[i]=Y[p]+w[1]*L;Z[i]=Z[p]+w[2]*L;if(T.Y[i]>=0&&Y[i]<Math.min(T.Y[i],H*.008))Y[i]=Math.min(T.Y[i],H*.008);tl=Math.max(tl,Y[i]);
    if(on.thk||L!==1){const f=on.thk?get(k,'thk',s,h,b,i):0,x=(f>=0?1+1.7*f:1+.85*Math.max(-1,f))*(L<1?Math.pow(L,.55):Math.pow(L,.3));if(Math.abs(x-1)>.002){const r0=T.rad[i];rad[i]=r0<fine?Math.min(fine*.985,Math.max(r0*.4,r0*x)):Math.max(fine*1.02,r0*x)}}if(rad[i]>=fine&&first&&lv)rad[i]=Math.max(fine*1.02,Math.min(rad[i],rad[p]*.97));
    if(out){const o=turn(Q(i),[T.out[i*3],T.out[i*3+1],T.out[i*3+2]]);out[i*3]=o[0];out[i*3+1]=o[1];out[i*3+2]=o[2]}}
  const scl=on.len?(T.scl?.length===n?S.map((v,i)=>v*T.scl[i]):S):T.scl;return{...T,X,Y,Z,rad,...(scl?{scl}:{}),...(out?{out}:{})}}
// where every leaf hangs: on the branch one sees (a twig counts by the place where it leaves that branch), on the limb and on the trunk
export function onBranch(T,twig,u=levelOf(T,twig)){const n=T.n,W=places(T,u),p=new Float32Array(n),l=new Float32Array(n),s=new Float32Array(n);for(let i=0;i<n;i++){const q=T.par[i],L=u.lv[i];p[i]=q<0||L<3?u[i]:p[q];s[i]=L?Math.max(0,W.s[u.st[i]]):u[i];l[i]=L===1?u[i]:L?Math.max(0,W.l[u.st[i]]):0}return{p,l,s}}
// ---- the leaves and the finest twigs, which are put on when the picture is made. h: height, p: place on the branch, t: place on the twig
export function leafCur(cu,seed=1){const L=cu?.leaf,W=cu?.twigs,A=cu?.all;if(!L&&!W&&!A?.grav)return null;const C={},c=(o,k,pre)=>{for(const w in o||{})C[pre+w]=comp(o[w])};c(L,0,'l');c(W,0,'t');if(A?.grav)C.agrav=comp(A.grav);if(!Object.keys(C).some(k=>k!=='tnum'&&k!=='tzig'&&k!=='tcurl'))return null;
  // q: the places of this leaf, {h, p, l, s}
  const pl=(e,q)=>{if(!e.u)return at(e.h,q.h)*at(e.p,q.p)*at(e.l,q.l)*at(e.s,q.s)*at(e.c,q.p);const L=[];for(const x of'hpls')if(e[x])L.push(at(e[x],q[x]));return both(e,L)},f0=(k,q,R)=>{const e=C[k];return e?(e.v+(e.r?luck(e.r,R,/len/.test(k)):0))*pl(e,q):0},f=(k,q,t,R)=>{const e=C[k];return e?f0(k,q,R)*at(e.t,t):0},mt=k=>C[k]?avgS(C[k].t):1;
  return{C,twig:(w,q,R)=>f0('t'+w,q,R)+(w==='grav'?f0('agrav',q,R)*.8:0),leaf:(w,q,t,R)=>f('l'+w,q,t,R)+(w==='grav'?f0('agrav',q,R)*.6:0),shoot:(w,q,R)=>f0('l'+w,q,R)*mt('l'+w)+(w==='grav'?f0('agrav',q,R)*.6:0),keep:C.lnum?q=>{const e=C.lnum;return Math.max(.004,1+e.v*pl(e,q)*(e.v<0&&e.t?1:mt('lnum')))}:null}}
const avgS=t=>{if(!t)return 1;let s=0;for(let i=0;i<=N;i++)s+=t[i];return s/(N+1)};
// one shoot is one shape used many times: this is what differs along it, at five places; the rest is done shoot by shoot
export function shootCur(cu){const L=cu?.leaf;if(!L)return null;const o={};for(const w of['grav','ang','len','num']){const e=comp(L[w]);if(!e?.t)continue;const m=avgS(e.t),k=avgS(e.h)*avgS(e.p)*avgS(e.l)*avgS(e.s);o[w]=[0,1,2,3,4].map(i=>+(e.v*k*(at(e.t,i/4)-(w==='num'&&e.v<0?0:m))).toFixed(4))}return Object.keys(o).length?o:null}
// how far the blade itself has bent at nine places along it, in degrees
// m: the strength of the curl of these leaves when it differs from place to place on the tree
export const curlBy=cu=>{const e=cu?.leaf?.curl;return!!e&&(e.r>.004||[...'hplst'].some(a=>e[a]&&!isEven(e[a])))};
// how far the leaves of a whole shoot turn to the sky, on average
export const skyMean=cu=>{const e=comp(cu?.leaf?.sky);return e?cl(e.v*avgS(e.h)*avgS(e.p)*avgS(e.l)*avgS(e.s)*avgS(e.t),-1,1):0};
export function bladeCur(cu,m){const g=comp(cu?.leaf?.grav),c=comp(cu?.leaf?.curl);if(!g&&!c)return null;const o=[0],k=g?avgS(g.h)*avgS(g.p)*avgS(g.l)*avgS(g.s)*avgS(g.t):0;let s=0;for(let i=0;i<8;i++){const u=(i+.5)/8;if(g)s+=g.v*k*(g.b?85/Math.max(.24,avg(g.b)):50)*at(g.b,u)/8;if(c)s+=(m??c.v*avgS(c.h)*avgS(c.p)*avgS(c.l)*avgS(c.s)*avgS(c.t))*320*at(c.b,u)/Math.max(.24,avg(c.b))/8;o.push(+s.toFixed(2))}return o.some(v=>Math.abs(v)>.5)?o:null}
// plants without wood: every leaf or blade stands on its own. p runs from the outside of the plant to its middle
export function curveLeaves(D,cu,seed=1){const L=cu?.leaf;if(!L||!D?.length)return D;const C={};for(const w in L)C[w]=comp(L[w]);const up=D.map(e=>e.d[1]/(hyp(...e.d)||1)),lo=Math.min(...up),hi=Math.max(...up),f=(w,p,i)=>{const e=C[w];return e?(e.v+(e.r?luck(e.r,hash(i,PI_.indexOf(w)+1,seed),w==='len'):0))*at(e.p,p):0};
  return D.flatMap((e,i)=>{const p=(up[i]-lo)/(hi-lo||1),k=f('num',p,i);if(k<0&&hash(i,91,seed)>1+k)return[];let d=nrm(e.d),n=e.n||[0,1,0];const a=f('ang',p,i)*66*Math.PI/180,g=f('grav',p,i)*48*Math.PI/180,w=a+g;if(w){let x=crs([0,1,0],d);if(hyp(...x)<.02)x=side0(i);const t=Math.acos(cl(d[1],-1,1)),q=about(nrm(x),cl(t+w,.02,2.75)-t);d=turn(q,d);n=turn(q,n)}const l=f('len',p,i);return[{...e,d,n,s:e.s*(l>=0?1+1.5*l:1+.92*Math.max(-1,l))}]})}
const side0=i=>[Math.cos(i*2.4),0,Math.sin(i*2.4)];
// where a thing counts, for every piece of wood: -1..1, or 9 where it does not belong to the layer
export function whereOf(T,e,k,w,twig){const u=levelOf(T,twig),n=T.n,o=new Float32Array(n).fill(9),C=comp(e||{v:1}),leaf=k==='leaf',W=places(T,u);let H=.01;for(let i=0;i<n;i++)H=Math.max(H,T.Y[i]);const ob=leaf?onBranch(T,twig,u):null,one=w==='ang'||w==='num';for(let i=1;i<n;i++){const p=T.par[i];if(p<0)continue;const q=u.key(i);if(!(k==='all'?q!=='trunk':leaf?T.rad[i]<twig*1.48:q===k))continue;const s=u.st[i],ps=T.par[s],h=(one&&ps>=0&&!leaf?T.Y[ps]:T.Y[i])/H;if(k==='trunk'){o[i]=at(C.b,u[i]);continue}const L=C.h?[at(C.h,h)]:[];if(leaf){for(const x of'pls')if(C[x])L.push(at(C[x],ob[x][i]))}else{stand(C,W,s,L);if(C.b&&!one)L.push(at(C.b,u[i]))}o[i]=both(C,L)}return o}
// the layers this plant really has
export function layersOf(T,twig){const u=levelOf(T,twig),o=new Set(['all','leaf']);for(let i=0;i<T.n;i++)if(u.st[i]===i||i===0)o.add(u.key(i));return o}
