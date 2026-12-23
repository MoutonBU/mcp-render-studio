// Turns the grown skeleton into geometry: branch tubes, twigs, leaves, flowers, fruit, bark texture.
import * as THREE from 'three';
import{rng}from'./engine.js';
import{groups}from'./skeleton.js';
import{spots,chains,pointOn,azimuth,perNode}from'./place.js';
import{maskAt,dispAt}from'./surface.js';
const V=THREE.Vector3;
// secondary growth straightens thick wood: relax the skeleton once, joints stay joined
export const next=(T,i)=>{const m=T.mainC[i],l=T.lat[i];return m<0?l:l<0?m:T.rad[l]>T.rad[m]?l:m};
export function relax(T){for(let k=0;k<4;k++)for(let i=1;i<T.n;i++){const c=next(T,i),p=T.par[i];if(c<0)continue;const w=T.rad[i]>.03?.42:T.rad[i]>.01?.22:.08;for(const A of[T.X,T.Y,T.Z])A[i]+=w*((A[p]+A[c])/2-A[i])}}
export const LEVELS=['trunk','boughs','branches'];
// bark tubes, one geometry per generator, with displacement, sculpting, vertex paint and a cover mask
export function barkMesh(T,minR,o){const gr=groups(T,LEVELS),st={};const go=(q)=>{(st[gr[q]]??=[]).push(q)};go(0);for(let i=0;i<T.n;i++){const m=T.mainC[i],l=T.lat[i];if(m>=0&&l>=0)go(next(T,i)===m?l:m)}
  const J=o.joint>0&&!o.coarse?joints(T,minR,o,Object.values(st).flat()):null;
  const out={};for(const k in st)if(!o.only||o.only.includes(k))out[k]=tubes(T,minR,o,k,st[k],J);return out}
// the path and radii of one limb, from inside its parent to its tip
function limbOf(T,s,minR){const P=[],Rr=[],at=new Map,r0=T.rad[s];if(T.par[s]>=0){const p=T.par[s];P.push(new V(T.X[p],T.Y[p],T.Z[p]));Rr.push(Math.min(r0*1.3,T.rad[p]*.95))}else{P.push(new V(0,-.35,0));Rr.push(T.rad[0])}
  for(let i=s;i>=0;i=next(T,i)){if(T.rad[i]<minR&&P.length>1)break;at.set(i,P.length);P.push(new V(T.X[i],T.Y[i],T.Z[i]));Rr.push(T.rad[i])}
  for(let k=0;k<2;k++)for(let i=1;i<Rr.length-1;i++)Rr[i]=Rr[i]*.5+(Rr[i-1]+Rr[i+1])*.25;return{P,Rr,at,r0}}
const smooth=t=>{t=Math.min(1,Math.max(0,t));return t*t*(3-2*t)};
// Joints: where limbs meet, both surfaces are pulled onto one smooth union, the way a subdivision surface rounds a corner
function joints(T,minR,o,starts){const L=new Map,own=new Int32Array(T.n).fill(-1);for(const s of starts){if(T.rad[s]<minR)continue;const l=limbOf(T,s,minR);if(l.P.length<2)continue;l.s=s;l.join=[];L.set(s,l);for(const i of l.at.keys())own[i]=s}
  for(const l of L.values()){if(l.s===0||l.r0<.009)continue;const p=T.par[l.s],par=L.get(own[p]);if(!par)continue;const rp=T.rad[p],k=Math.min(l.r0*1.45,rp*1.15)*o.joint,j={c:new V(T.X[p],T.Y[p],T.Z[p]),k,reach:rp*1.6+l.r0*2+k*2.5};l.up={...j,l:par,seg:1};par.join.push({...j,l,seg:par.at.get(p)})}
  for(const l of L.values()){l.all=[...l.join];if(l.up){l.all.push(l.up);for(const e of l.up.l.join)if(e.l!==l&&e.c.distanceTo(l.up.c)<e.reach+l.up.reach*.5)l.all.push({...e,k:Math.min(e.k,l.up.k)})}}
  const poly=l=>{if(l.poly)return l.poly;const c=new THREE.CatmullRomCurve3(l.P,false,'centripetal'),n=(l.P.length-1)*3,q=[];for(let k=0;k<=n;k++){const f=k/3,i=Math.min(l.P.length-2,Math.floor(f)),w=f-i,p=c.getPoint(k/n);let r=l.Rr[i]*(1-w)+l.Rr[i+1]*w;if(l.s===0)r*=1+o.flare*Math.exp(-Math.max(0,p.y)/.28);q.push([p.x,p.y,p.z,r])}return l.poly=q};
  // distance from a point to a limb, with the direction away from it
  const D=[0,0,0,0];const dist=(j,x,y,z)=>{const q=poly(j.l);let b=1e9,bi=0;const a=j.near??=(()=>{let lo=q.length,hi=0;for(let i=0;i<q.length;i++)if(Math.hypot(q[i][0]-j.c.x,q[i][1]-j.c.y,q[i][2]-j.c.z)<j.reach*1.5+.2){lo=Math.min(lo,i);hi=Math.max(hi,i)}return lo>hi?[0,Math.min(3,q.length-1)]:[Math.max(0,lo-1),Math.min(q.length-1,hi+1)]})();
    for(let i=a[0];i<a[1];i++){const A=q[i],B=q[i+1],ux=B[0]-A[0],uy=B[1]-A[1],uz=B[2]-A[2],l2=ux*ux+uy*uy+uz*uz||1e-9,t=Math.min(1,Math.max(0,((x-A[0])*ux+(y-A[1])*uy+(z-A[2])*uz)/l2)),dx=x-A[0]-ux*t,dy=y-A[1]-uy*t,dz=z-A[2]-uz*t,m=Math.hypot(dx,dy,dz),d=m-A[3]*(1-t)-B[3]*t;if(d<b){b=d;const v=m||1;D[1]=dx/v;D[2]=dy/v;D[3]=dz/v}}D[0]=b;return D};
  // returns [x,y,z,nx,ny,nz,closeness] or null when no joint is near
  const blend=(l,p,n)=>{const js=l.all.filter(j=>Math.hypot(p.x-j.c.x,p.y-j.c.y,p.z-j.c.z)<j.reach);if(!js.length)return null;let x=p.x,y=p.y,z=p.z,gx=n.x,gy=n.y,gz=n.z,near=0,hid=1;
    for(let t=0;t<6;t++){let f=(x-p.x)*n.x+(y-p.y)*n.y+(z-p.z)*n.z;gx=n.x;gy=n.y;gz=n.z;for(const j of js){const e=dist(j,x,y,z),d=e[0],k=j.k*smooth((j.reach-Math.hypot(p.x-j.c.x,p.y-j.c.y,p.z-j.c.z))/(j.reach*.35));if(k<1e-5)continue;if(!t){near=Math.max(near,1-smooth(Math.abs(d)/(k*1.1)));hid=Math.min(hid,smooth((d+k*1.1+j.k*.2)/(k*.5+1e-6)))}const h=Math.min(1,Math.max(0,.5+.5*(d-f)/k));f=d*(1-h)+f*h-k*h*(1-h);gx=e[1]*(1-h)+gx*h;gy=e[2]*(1-h)+gy*h;gz=e[3]*(1-h)+gz*h}
      const m=Math.hypot(gx,gy,gz)||1;gx/=m;gy/=m;gz/=m;const c=Math.max(-.05,Math.min(.05,f))*.9;x-=gx*c;y-=gy*c;z-=gz*c}
    const w=hid;gx=n.x*(1-w)+gx*w;gy=n.y*(1-w)+gy*w;gz=n.z*(1-w)+gz*w;const m=Math.hypot(gx,gy,gz)||1;return[p.x+(x-p.x)*w,p.y+(y-p.y)*w,p.z+(z-p.z)*w,gx/m,gy/m,gz/m,hid<1?1:near]};
  return{L,blend}}
function tubes(T,minR,o,name,starts,J){
  const pos=[],nor=[],uv=[],col=[],mix=[],jn=[],idx=[],a=new V,b=new V,tan=new V,up=new V,side=new V,q=new V,trunk=o.col||[.50,.46,.41],twig=o.col||[.42,.38,.29],lvl=LEVELS.includes(name)?name:'branches',ds=o.flat?[]:o.disps.filter(d=>d[lvl]);
  for(const s of starts){
    const r0=T.rad[s];if(r0<minR)continue;const lb=J?.L.get(s)||limbOf(T,s,minR),{P,Rr}=lb;if(P.length<2)continue;const js=lb.all||[];let lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9];
    for(const p of P){lo=[Math.min(lo[0],p.x),Math.min(lo[1],p.y),Math.min(lo[2],p.z)];hi=[Math.max(hi[0],p.x),Math.max(hi[1],p.y),Math.max(hi[2],p.z)]}
    const near=l=>l.filter(d=>[0,1,2].every(e=>d.p[e]>lo[e]-r0-d.r&&d.p[e]<hi[e]+r0+d.r)),sc=near(o.sculpt),pt=near(o.paint),disp=r0>.03?ds:[];
    const crv=new THREE.CatmullRomCurve3(P,false,'centripetal');let sub=r0>.1?3:r0>.02?2:1,sides=r0>.12?18:r0>.05?11:r0>.02?7:r0>.008?5:3;
    if(o.coarse){sub=1;sides=Math.max(3,Math.round(sides*.45))}else if(disp.length||sc.length||pt.length&&r0>.02){const len0=crv.getLength(),cell=Math.max(.012,Math.min(.05,r0*.18));sides=Math.max(sides,Math.min(56,Math.round(6.283*r0/cell)));sub=Math.max(sub,Math.min(14,Math.ceil(len0/(P.length-1)/cell)))}
    // more rings and sides only where a joint needs them
    const nS=P.length-1,U=[];if(js.length){const kb=Math.max(...js.map(j=>j.k));sides=Math.max(sides,Math.min(30,Math.max(8,Math.round(6.283*r0/Math.max(.004,kb*.42)))))}
    for(let i=0;i<nS;i++){const sl=P[i].distanceTo(P[i+1]);let n=sub;for(const j of js){const e=Math.min(P[i].distanceTo(j.c),P[i+1].distanceTo(j.c));if(e<j.reach*.8)n=Math.max(n,Math.min(9,Math.ceil(sl/Math.max(.008,j.k*.4))))}for(let q=0;q<n;q++)U.push((i+q/n)/nS)}U.push(1);
    const m=U.length-1,rep=Math.max(1,Math.round(2*Math.PI*r0/o.tile)),moved=disp.length||sc.length;let len=0;side.set(1,0,0);const base=pos.length/3;
    for(let k=0;k<=m;k++){const u=U[k],f=u*(P.length-1),i=Math.min(P.length-2,Math.floor(f)),w=f-i;
      crv.getPoint(u,a);if(k)len+=a.distanceTo(b);b.copy(a);crv.getTangent(u,tan);up.crossVectors(tan,side).normalize();if(up.lengthSq()<.1)up.set(0,0,1);side.crossVectors(up,tan).normalize();
      let r=Rr[i]*(1-w)+Rr[i+1]*w;if(k===m)r*=.35;let calm=1;for(const e of js)calm=Math.min(calm,smooth(a.distanceTo(e.c)/(e.reach*1.1)-.25));const mx0=Math.min(1,r/.05);
      for(let j=0;j<=sides;j++){const jj=j%sides,t=jj/sides*Math.PI*2,c=Math.cos(t),d=Math.sin(t);let rr=r;
        if(r>.04){rr*=1+calm*o.lumps*(.07*Math.sin(3*t+a.y*2.1+s)+.05*Math.sin(5*t-a.y*3.7));if(a.y<1&&s===0)rr*=1+o.flare*Math.exp(-Math.max(0,a.y)/.28)*(1+.45*calm*Math.sin(5*t+1))}
        q.copy(side).multiplyScalar(c).addScaledVector(up,d);let x=a.x+q.x*rr,y=a.y+q.y*rr,z=a.z+q.z*rr,pa=0,jw=0;if(js.length){const e=J.blend(lb,{x,y,z},q);if(e){x=e[0];y=e[1];z=e[2];q.set(e[3],e[4],e[5]);jw=e[6]}}const mx=jw?mx0+(Math.max(mx0,Math.min(1,(lb.up?T.rad[T.par[s]]:r)/.05))-mx0)*jw:mx0;jn.push(jw);const cl=[0,1,2].map(e=>twig[e]*(1-mx)+trunk[e]*mx);
        for(const e of pt){const l=Math.hypot(x-e.p[0],y-e.p[1],z-e.p[2])/e.r;if(l<1){const g=(1-l*l)*e.o;if(e.mask)pa=e.mask>0?Math.min(1,pa+g):Math.max(0,pa-g);else for(let h=0;h<3;h++)cl[h]+=(e.c[h]/(o.photo?1:.75)-cl[h])*g}}
        const ctx={x,y,z,nx:q.x,ny:q.y,nz:q.z,u:t*r0,v:len,H:o.H,paint:pa};let dd=0;for(const e of disp)dd+=dispAt(e,ctx)*maskAt(o.masks[e.mask],ctx)*(1-jw);
        for(const e of sc){const l=Math.hypot(x-e.p[0],y-e.p[1],z-e.p[2])/e.r;if(l<1){const g=(1-l*l)**2;dd+=e.k==='knot'?e.s*(l<.45?(l/.45)**2*1.1-.35:g*2.1):e.k==='crack'?-Math.abs(e.s)*(1-l)**.6:e.s*g}}
        dd=Math.max(-r*.8,dd);pos.push(x+q.x*dd,y+q.y*dd,z+q.z*dd);nor.push(q.x,q.y,q.z);uv.push(j/sides*rep,len/o.tile);for(let e=0;e<3;e++)col.push(cl[e]);mix.push(o.cover?maskAt(o.masks[o.cover.mask],ctx)*o.cover.amt:0)}
      if(k)for(let j=0;j<sides;j++){const e=base+(k-1)*(sides+1)+j,n=e+sides+1;idx.push(e,e+1,n,n,e+1,n+1)}}
    if(moved){const S=sides+1,g=(k,j)=>base+Math.max(0,Math.min(m,k))*S+(j%sides+sides)%sides;for(let k=0;k<=m;k++)for(let j=0;j<=sides;j++){const e=g(k,j+1)*3,f=g(k,j-1)*3,h=g(k+1,j)*3,l=g(k-1,j)*3;a.set(pos[e]-pos[f],pos[e+1]-pos[f+1],pos[e+2]-pos[f+2]);b.set(pos[h]-pos[l],pos[h+1]-pos[l+1],pos[h+2]-pos[l+2]);q.crossVectors(a,b);const n=(base+k*S+j)*3;if(q.x*nor[n]+q.y*nor[n+1]+q.z*nor[n+2]<0)q.negate();if(q.lengthSq()>1e-16){q.normalize();const w=jn[base+k*S+j];q.multiplyScalar(1-w);q.x+=nor[n]*w;q.y+=nor[n+1]*w;q.z+=nor[n+2]*w;q.normalize();nor[n]=q.x;nor[n+1]=q.y;nor[n+2]=q.z}}}
  }
  const g=new THREE.BufferGeometry;for(const[k,v,n]of[['position',pos,3],['normal',nor,3],['uv',uv,2],['color',col,3],['aMix',mix,1],['aJoin',jn,1]])g.setAttribute(k,new THREE.Float32BufferAttribute(v,n));g.setIndex(idx);return g}
// one blade at unit length, on its own stalk
export const LEAFS={milkwood:[[0,.0],[.12,.42],[.36,.86],[.62,1],[.84,.8],[.97,.34]],elliptic:[[0,0],[.14,.52],[.34,.92],[.56,1],[.8,.66],[1,.03]],lanceolate:[[0,0],[.12,.6],[.28,1],[.5,.86],[.76,.44],[1,.02]],ovate:[[0,.1],[.1,.72],[.27,1],[.5,.86],[.76,.46],[1,.02]],obovate:[[0,0],[.22,.34],[.48,.78],[.72,1],[.89,.78],[1,.12]],round:[[0,.12],[.12,.68],[.34,.98],[.6,1],[.85,.68],[1,.08]],needle:[[0,.5],[.1,1],[.4,1],[.7,1],[.9,.8],[1,.05]],blade:[[0,.9],[.1,1],[.25,1],[.4,.95],[.55,.82],[.7,.62],[.85,.36],[1,.03]],sword:[[0,1],[.12,.97],[.3,.88],[.5,.72],[.7,.5],[.87,.26],[1,.02]]};
const ARCH={blade:-.62,sword:.12},FOLD={sword:.34,blade:.16};
// a compound leaf: leaflets in pairs along a rachis (pinnate) or spread from one point (palmate)
function compound(ratio,stalk,palm){const p=[],n=[],u=[],id=[],pairs=palm?5:9;const leaf=(x,y,ang,l,w)=>{const o=p.length/3,c=Math.cos(ang),s=Math.sin(ang);for(const[a,b]of[[0,0],[-.5,.45],[.5,.45],[0,1]]){const lx=a*w,ly=b*l;p.push(x+lx*c+ly*s,y-lx*s+ly*c,-.1*y*y-.25*Math.abs(x+ly*s)**1.5);n.push(a*.3,.1,1);u.push(a+.5,b)}id.push(o,o+2,o+1,o+1,o+2,o+3)};
  if(palm){for(let k=0;k<5;k++)leaf(0,stalk,(k-2)*.62,1-Math.abs(k-2)*.12,ratio*.62)}else{for(let k=0;k<pairs;k++){const y=stalk+.1+.84*k/pairs,t=(k+.5)/pairs,l=ratio*.52*Math.pow(Math.sin(Math.PI*(.16+.8*t)),.6);for(const q of[-1,1])leaf(0,y,q*1.12,l,Math.min(.88/pairs,l*.42))}leaf(0,stalk+.92,0,ratio*.28,ratio*.13)}
  const o=p.length/3;p.push(-.007,0,0,.007,0,0,0,stalk+(palm?.02:.95),-.09);n.push(0,0,1,0,0,1,0,0,1);u.push(.5,0,.5,0,.5,.02);id.push(o,o+1,o+2);const g=new THREE.BufferGeometry;g.setAttribute('position',new THREE.Float32BufferAttribute(p,3));g.setAttribute('normal',new THREE.Float32BufferAttribute(n,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(u,2));g.setIndex(id);g.normalizeNormals();return g}
export function leafGeo(ratio,stalk,kind){
  if(kind==='pinnate'||kind==='palmate')return compound(ratio,stalk,kind==='palmate');const ac=ARCH[kind]??-.16,fo=FOLD[kind]??.10;
  const rows=LEAFS[kind]||LEAFS.milkwood,p=[],n=[],id=[];
  for(const[y,w]of rows){const x=w*ratio/2,fold=fo*w*ratio,arch=ac*y*y;const yc=y>.9?.94:y;p.push(-x,stalk+y,arch+fold,0,stalk+yc,ac*yc*yc,x,stalk+y,arch+fold);n.push(-.25,.1,1,0,.1,1,.25,.1,1)}
  for(let r=0;r<rows.length-1;r++){const o=r*3;for(const c of[0,1])id.push(o+c,o+c+1,o+c+3,o+c+3,o+c+1,o+c+4)}
  const s=p.length/3,sw=Math.min(.012,ratio*.25);p.push(-sw,0,0,sw,0,0,0,stalk+.02,0);n.push(0,0,1,0,0,1,0,0,1);id.push(s,s+1,s+2);const u=[];for(let i=0;i<p.length;i+=3)u.push(p[i]/ratio+.5,Math.max(0,(p[i+1]-stalk)));
  const g=new THREE.BufferGeometry;g.setAttribute('position',new THREE.Float32BufferAttribute(p,3));g.setAttribute('normal',new THREE.Float32BufferAttribute(n,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(u,2));g.setIndex(id);g.normalizeNormals();return g}
// tiny leaves are placed a shoot at a time: k leaves in their real arrangement along one twig, in leaf lengths
export function sprayGeo(ratio,k,arr,twig,kind){const p=[],n=[],u=[],id=[],w=(kind==='needle'?1:.92)*ratio/2,mid=kind==='obovate'?.62:.42,pn=perNode(arr),nodes=Math.max(1,Math.ceil(k/pn));
  for(let i=0;i<k;i++){const h=(Math.floor(i/pn)+.6)/nodes,a=azimuth(arr,i),op=1.12-.6*h,s=Math.sin(op),c=Math.cos(op),ox=Math.cos(a),oz=Math.sin(a),y0=twig*h,l=.8+.35*((i*.618)%1)*(1.1-h*.3),o=p.length/3,sx=-oz*w*l,sz=ox*w*l,nx=-ox*c,ny=s,nz=-oz*c;for(const[f,q]of[[0,0],[mid,-1],[mid,1],[1,0]]){const r=f*l,b=q?w*.12:0;p.push(ox*s*r+sx*q+nx*b,y0+c*r+ny*b-.08*r*r,oz*s*r+sz*q+nz*b);n.push(nx-sx*q*4,ny+.35,nz-sz*q*4);u.push(q*.5+.5,f)}id.push(o,o+2,o+1,o+1,o+2,o+3)}
  const g=new THREE.BufferGeometry;g.setAttribute('position',new THREE.Float32BufferAttribute(p,3));g.setAttribute('normal',new THREE.Float32BufferAttribute(n,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(u,2));g.setIndex(id);g.normalizeNormals();return g}
export const leafTotal=o=>o.lai*o.area/(o.length*o.length*o.ratio*.72);
export function hostWeight(T,twig){let s=0;for(let i=1;i<T.n;i++)if(T.rad[i]<twig*1.48&&!T.bare?.[i])s+=.25+T.light[i];return s||1}
const AUT=[[.62,.26,.02],[.5,.09,.015],[.58,.42,.04],[.3,.14,.04]];
export function foliage(T,o){
  // leaves sit in a spiral (137.5 deg) on short twigs carried by the youngest wood
  const R=rng(o.seed+99),host=[];for(let i=1;i<T.n;i++)if(T.rad[i]<o.twig*1.48&&!T.bare?.[i])host.push(i);
  const wsum=host.reduce((s,i)=>s+.25+T.light[i],0)||1,total=Math.round(o.lai*o.area/(o.length*o.length*o.ratio*.72)*wsum/o.weight0),sea=o.sea,sp=o.spray>1?o.spray:0;
  const f=Math.min(1,Math.max(o.detail*(sp?2.9:1),2600/Math.max(1,total)),150000/Math.max(1,total/(sp||1))),scale=1/Math.sqrt(f),cl=!o.lg||o.lg.mode==='classic',avg=cl?9:Math.max(1,spots({...o.lg,arr:o.arr},o.twigLen,.0015,rng(5)).length),perTwig=cl?Math.max(Math.max(2,perNode(o.arr)),Math.round(9*f)):avg,thin=Math.max(.25,o.twig/.0042),M=new THREE.Matrix4,ax=new V,out=new V,x=new V,y=new V,z=new V,p=new V,d=new V,ref=new V,c=new THREE.Color,fl=new THREE.Color;
  const leaves=[],cols=[],twigs=[],flowers=[],fruit=[];let carry=0;
  if(o.direct)direct(T,o,R,scale,leaves,cols);else for(const i of host){const par=T.par[i];ax.set(T.X[i]-T.X[par],T.Y[i]-T.Y[par],T.Z[i]-T.Z[par]);const L=ax.length()||.1;ax.normalize();
    carry+=total*f*(.25+T.light[i])/wsum/(sp||perTwig);
    while(carry>=1){carry--;const a=R()*6.283,u=R();ref.set(R()-.5,R()-.5,R()-.5).cross(ax).normalize();
      const tl=o.twigLen*(.5+R());d.copy(ax).multiplyScalar(.55+R()*.4).addScaledVector(ref,.9);d.y+=.28;d.normalize();
      p.set(T.X[par],T.Y[par],T.Z[par]).addScaledVector(ax,u*L);
      z.copy(d);x.set(d.z,0,-d.x);if(x.lengthSq()<1e-4)x.set(1,0,0);x.normalize();y.crossVectors(z,x);
      M.makeBasis(x.clone().multiplyScalar((scale>1.5?1.6:1)*thin),d.clone().multiplyScalar(tl),y.clone().multiplyScalar((scale>1.5?1.6:1)*thin)).setPosition(p);twigs.push(...M.elements);
      const lx=x.clone(),ly=y.clone(),dd=d.clone(),pp=p.clone(),li=T.light[i],pn=perNode(o.arr),set=cl?null:o.lg.mode==='fork'?[[o.lg.first,a,0]]:spots({...o.lg,arr:o.arr,free:1},tl,.0015,R),nL=sp?1:cl?perTwig:set.length;
      for(let k=0;k<nL;k++){const ph=cl?a+azimuth(o.arr,k):set[k][1],h=sp?.5:cl?o.lg?o.lg.first+(o.lg.last-o.lg.first)*(Math.floor(k/pn)*pn+.7)/perTwig:(Math.floor(k/pn)*pn+.7)/perTwig:set[k][0],open=(1.15-.65*h)*(o.lg?.open??1);
        const len=o.length*scale*(.72+R()*.5)*sea.size,gone=R()>sea.keep,turn=Math.min(1,Math.max(0,sea.autumn*1.5-R()*.5)),pal=AUT[Math.floor(R()*4)];
        out.copy(lx).multiplyScalar(Math.cos(ph)).addScaledVector(ly,Math.sin(ph));
        const Y=out.clone().multiplyScalar(Math.sin(open)).addScaledVector(dd,Math.cos(open));Y.y+=.12;Y.normalize();
        // blades turn their upper face to the light
        const N=dd.clone().multiplyScalar(.6);N.y+=.75;N.addScaledVector(Y,-N.dot(Y)).normalize();const X=new V().crossVectors(Y,N).normalize();
        X.multiplyScalar(len);Y.multiplyScalar(len);N.multiplyScalar(len);if(sp)M.makeBasis(X.copy(lx).multiplyScalar(len),Y.copy(dd).multiplyScalar(len),N.copy(ly).multiplyScalar(-len)).setPosition(pp);else M.makeBasis(X,Y,N).setPosition(pp.x+dd.x*tl*h,pp.y+dd.y*tl*h,pp.z+dd.z*tl*h);
        if(!gone){leaves.push(...M.elements);
        const old=o.old&&R()<.006,occ=.42+.58*li;if(old)c.setRGB(.42,.08,.03);else if(o.col){const v=.8+R()*.4;c.setRGB(o.col[0]*v,o.col[1]*v,o.col[2]*v)}else c.setHSL(.285+R()*.035+(h>.85?-.03:0),.38+R()*.12,(.10+R()*.04+(h>.85?.04:0)));
        if(o.photo){const v=(.88+R()*.24);c.setRGB(v,v,v*.97);}
        // new growth is paler; turning leaves lose green first
        const k=o.photo?4:1;if(sea.flush)c.lerp(fl.setRGB(.2*k,.34*k,.05*k),sea.flush*R()*.8);if(turn)c.lerp(fl.setRGB(pal[0]*(o.photo?2.2:1),pal[1]*(o.photo?2.2:1),pal[2]*(o.photo?2.2:1)),turn*.92);const vv=1+(R()-.5)*o.vary;const G=o.gain||[1,1,1],oc=o.gain?.3+.7*occ:occ;cols.push(c.r*oc*vv*G[0],c.g*oc*vv*G[1],c.b*oc*vv*G[2])}
        if(o.season&&li>.35&&k<nL*.75&&R()<(o.season===1?.5*o.bloom:.13*o.crop)/Math.sqrt(f)){const isF=o.season===1,s=(isF?o.flowerSize*(.85+R()*.3):o.berry*(.75+R()*.3))/1000;frame(out,isF?o.flowerFace:o.fruitFace,0,R,M,s);M.setPosition(pp.x+dd.x*tl*h+out.x*.004,pp.y+dd.y*tl*h,pp.z+dd.z*tl*h+out.z*.004);(o.season===1?flowers:fruit).push(...M.elements)}
      }}}
  return{leaves:new Float32Array(leaves),cols:new Float32Array(cols),twigs:new Float32Array(twigs),flowers:new Float32Array(flowers),fruit:new Float32Array(fruit),realCount:total,leafArea:total*o.length*o.length*o.ratio*.72}}
// palms, rosettes, grasses and reeds: leaves placed straight on the stem or frond in their arrangement
function direct(T,o,R,scale,leaves,cols){const M=new THREE.Matrix4,Yv=new V,N=new V,X=new V,c=new THREE.Color,fl=new THREE.Color,keep=o.direct.length>200||o.fronds?o.detail<1?Math.max(.3,o.detail*1.6):1:1,w=1/Math.sqrt(Math.min(1,keep));
  const one=(at,d,up,len,l,wide=1)=>{if(R()>o.sea.keep||keep<1&&R()>keep)return;Yv.set(...d).normalize();N.set(...up);N.addScaledVector(Yv,-N.dot(Yv));if(N.lengthSq()<1e-4)N.set(1,0,0).addScaledVector(Yv,-Yv.x);N.normalize();X.crossVectors(Yv,N).normalize();const s=len*(.9+R()*.2);M.makeBasis(X.clone().multiplyScalar(s*wide*w),Yv.clone().multiplyScalar(s),N.clone().multiplyScalar(s)).setPosition(...at);leaves.push(...M.elements);
    if(o.photo){const v=.88+R()*.24;c.setRGB(v,v,v*.97)}else if(o.col){const v=.8+R()*.4;c.setRGB(o.col[0]*v,o.col[1]*v,o.col[2]*v)}else c.setHSL(.26+R()*.04,.36+R()*.12,.12+R()*.05);const k=o.photo?3:1;if(o.sea.autumn>.5)c.lerp(fl.setRGB(.5*k,.36*k,.12*k),.75);const occ=(.45+.55*l)*(1+(R()-.5)*o.vary);cols.push(c.r*occ,c.g*occ,c.b*occ)};
  for(const e of o.direct)one(e.at,e.d,[0,1,0],o.length*e.s,e.l);
  if(o.fronds){const ch=chains(T,i=>!T.bare[i],q=>next(T,q));for(const q of ch){const l=q.len;for(const[u,az]of spots({mode:o.lg.mode==='classic'?'phyllo':o.lg.mode,num:o.lg.num,step:o.lg.mode==='classic'?o.fronds.step:o.lg.step,arr:o.lg.mode==='classic'?'oppdist':o.arr,first:o.fronds.first,last:1,jumble:o.lg.jumble},l,.004,R)){const e=pointOn(T,q,u,az),sz=o.fronds.len*Math.pow(Math.sin(Math.PI*Math.min(1,.12+.86*u)),.55),d=e.out.map((v,k)=>v*.86+e.ax[k]*.5);d[1]+=o.fronds.lift-.35*u;one(e.at,d,[0,1,0],sz,e.light)}}}}
// orientation of a placed mesh: its +Y points out, up or along; 'hang' keeps it upright below its attachment point
const fx=new V,fy=new V,fz=new V;
function frame(dir,face,tilt,R,M,s){if(face==='hang')fy.set(0,1,0);else if(face==='up')fy.copy(dir).multiplyScalar(.25).setY(1);else fy.copy(dir);if(tilt){const k=Math.tan(Math.min(80,tilt)*Math.PI/180)*R();const a=R()*6.283;fy.normalize();fx.set(Math.cos(a),R()-.5,Math.sin(a));fy.addScaledVector(fx,k)}fy.normalize();
  const a=R()*6.283;fx.set(Math.cos(a),.13,Math.sin(a));fx.addScaledVector(fy,-fx.dot(fy));if(fx.lengthSq()<1e-4)fx.set(fy.y,-fy.x,0);fx.normalize();fz.crossVectors(fx,fy);return M.makeBasis(fx.multiplyScalar(s),fy.clone().multiplyScalar(s),fz.multiplyScalar(s))}
// custom generator: spreads any mesh over the chosen wood
export function scatter(T,c,H,W,seed,twig,mask){const R=rng(seed),L=groups(T,LEVELS),out=[],M=new THREE.Matrix4,ax=new V,pr=new V,q=new V;const n=Math.round(c.count);
  if(c.on==='ground'){for(let k=0;k<n;k++){const r=Math.sqrt(R())*W*.5+.3,a=R()*6.283;frame(q.set(0,1,0),'up',c.tilt,R,M,c.size/1000*(1+c.vary*(R()*2-1)));M.setPosition(Math.cos(a)*r,c.lift/1000,Math.sin(a)*r);out.push(...M.elements)}return new Float32Array(out)}
  const tw=i=>T.rad[i]<twig*1.48&&(!T.tag?.[i]||c.on==='twigs'),ch=chains(T,i=>(tw(i)?'twigs':L[i])===c.on,q=>next(T,q));if(!ch.length)return new Float32Array;
  const put=q=>{const y=q.at[1]/H;if(y<c.lo||y>c.hi||q.light<c.light)return false;ax.set(...q.ax);pr.set(...q.out);if(c.face==='hang'&&pr.y>0)pr.y*=-1;if(mask&&R()>maskAt(mask,{x:q.at[0],y:q.at[1],z:q.at[2],nx:pr.x,ny:pr.y,nz:pr.z,u:0,v:q.at[1],H,paint:0}))return false;const z=c.size/1000*(1+c.vary*(R()*2-1));frame(c.face==='along'?ax:pr,c.face,c.tilt,R,M,z);const g=q.r*.96+c.lift/1000;M.setPosition(q.at[0]+pr.x*g,q.at[1]+pr.y*g,q.at[2]+pr.z*g);out.push(...M.elements);return true};
  if(!c.mode||c.mode==='classic'){const cum=[];let s=0;for(const q of ch){s+=q.len*(c.on==='twigs'?.3+T.light[q.c[0]]:Math.sqrt(T.rad[q.c[0]]));cum.push(s)}let made=0;for(let k=0;k<n*4&&made<n;k++){const v=R()*s;let a=0,b=ch.length-1;while(a<b){const m=(a+b)>>1;cum[m]<v?a=m+1:b=m}if(put(pointOn(T,ch[a],c.first+R()*(c.last-c.first),R()*6.283)))made++}}
  else if(c.mode==='fork'){for(const q of ch)for(let e=0;e<q.c.length;e++)if(T.mainC[q.c[e]]>=0&&T.lat[q.c[e]]>=0){const u=q.l[e+1]/q.len;if(u>=c.first&&u<=c.last)put(pointOn(T,q,u,R()*6.283))}}
  else{let made=0;for(const q of ch){for(const[u,az]of spots({...c,num:c.amt,free:1},q.len,T.rad[q.c[0]],R))if(put(pointOn(T,q,u,az)))made++;if(made>40000)break}}
  return new Float32Array(out)}
export function barkTextures(){
  // grey-brown bark cracked into rectangular plates; 0.5 m tile
  const S=512,R=rng(5),h=new Float32Array(S*S).fill(1),tone=new Float32Array(S*S);const rows=[];let v=0;while(v<S){const e=Math.min(S,v+20+Math.floor(R()*30));rows.push([v,S-e<18?S:e]);v=rows.at(-1)[1]}
  for(const[a,b]of rows){const cs=[];let u=R()*30;while(u<S-14){cs.push(u);u+=18+R()*30}
    for(let y=a;y<b;y++)for(let x=0;x<S;x++){const wx=x+4*Math.sin(y*.14)+2.5*Math.sin(y*.37+x*.05),wy=y+3*Math.sin(x*2*Math.PI/S*9)+2*Math.sin(x*2*Math.PI/S*23);let e=Math.min(Math.abs(wy-a),Math.abs(b-wy)),t=0;for(let i=0;i<cs.length;i++){let q=Math.abs(wx-cs[i]);q=Math.min(q,S-q);e=Math.min(e,q);if(wx>cs[i])t=i+1}
      const o=y*S+x;h[o]=Math.min(1,e/5);tone[o]=((Math.sin((t%cs.length+1)*91.7+a*13.1)*43758.5)%1+1)%1}}
  for(let i=0;i<S*S;i++)h[i]=h[i]*.85+.15*R();
  const mk=f=>{const c=document.createElement('canvas');c.width=c.height=S;const x=c.getContext('2d'),d=x.createImageData(S,S);for(let i=0;i<S*S;i++){const p=f(i);d.data.set([p[0],p[1],p[2],255],i*4)}x.putImageData(d,0,0);const t=new THREE.CanvasTexture(c);t.wrapS=t.wrapT=THREE.RepeatWrapping;t.anisotropy=8;return t};
  const map=mk(i=>{const k=(.34+.6*h[i])*(.8+.34*tone[i])*255;return[k,k*.97,k*.93]});map.colorSpace=THREE.SRGBColorSpace;
  const normal=mk(i=>{const x=i%S,y=(i/S)|0,dx=h[y*S+(x+1)%S]-h[y*S+(x+S-1)%S],dy=h[((y+1)%S)*S+x]-h[((y+S-1)%S)*S+x],m=Math.hypot(dx*1.6,dy*1.6,1);return[(-dx*1.6/m*.5+.5)*255,(dy*1.6/m*.5+.5)*255,(1/m*.5+.5)*255]});
  return{map,normal}}
// convex canopy outline for the site-plan symbol
export function outline(T){const pts=[];for(let i=0;i<T.n;i++)pts.push([T.X[i],-T.Z[i]]);const N=48,o=[];for(let a=0;a<N;a++){const t=a/N*6.28319,c=Math.cos(t),s=Math.sin(t);let m=.3;for(const[x,y]of pts){const r=x*c+y*s;if(r>m&&Math.abs(-x*s+y*c)<r*.16+.1)m=r}o.push([c*(m+.12),s*(m+.12)])}return o}
