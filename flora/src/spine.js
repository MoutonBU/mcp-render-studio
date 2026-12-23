// Spine controls and forces: they reshape each layer of the grown skeleton. 1 and 0 leave the grown form as it is.
// Every value can follow two curves: one along the parent (where the branch starts) and one along the branch itself.
import{rng}from'./engine.js';
const norm=v=>{const l=Math.hypot(v[0],v[1],v[2])||1;return[v[0]/l,v[1]/l,v[2]/l]},crs=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
const qm=(a,b)=>[a[3]*b[0]+a[0]*b[3]+a[1]*b[2]-a[2]*b[1],a[3]*b[1]-a[0]*b[2]+a[1]*b[3]+a[2]*b[0],a[3]*b[2]+a[0]*b[1]-a[1]*b[0]+a[2]*b[3],a[3]*b[3]-a[0]*b[0]-a[1]*b[1]-a[2]*b[2]],rot=(q,v)=>{const t=crs(q,v).map(k=>k*2),u=crs(q,t);return[v[0]+q[3]*t[0]+u[0],v[1]+q[3]*t[1]+u[1],v[2]+q[3]*t[2]+u[2]]};
const about=(a,t)=>{const s=Math.sin(t/2);return[a[0]*s,a[1]*s,a[2]*s,Math.cos(t/2)]},from=(a,b)=>{const c=crs(a,b),w=1+dot(a,b);if(w<1e-6)return[1,0,0,0];const l=Math.hypot(...c,w);return[c[0]/l,c[1]/l,c[2]/l,w/l]};
export const FLAT=[1,1,1,1,1],RISE=[0,.25,.5,.75,1];
export const SP=[['len','Length',0,3,.02,'x',1],['ang','Start angle',-60,60,1,'°',0],['grav','Gravity',-1,1,.02,'',0],['straight','Straightness',0,1,.02,'',0],['twist','Twist',-360,360,5,'°',0],['curl','Curl up',-180,180,2,'°',0],['curlr','Curl right',-180,180,2,'°',0]];
export const FORCES={grav:0,dir:0,az:45,tilt:20,summer:0,winter:0,plane:0,planeAt:.55};
const ev=(c,u)=>{if(!c)return 1;const f=Math.min(3.9999,Math.max(0,u*4)),i=f|0;return c[i]+(c[i+1]-c[i])*(f-i)};
export const spineOn=(sp,fo)=>Object.values(sp||{}).some(l=>SP.some(([k,,,,,,d])=>l[k]&&(l[k].v!==d||l[k].r>0||k==='len'&&l[k].p)))||fo&&(fo.grav||fo.dir||fo.summer||fo.winter||fo.plane);
export function spine(T,groups,sp,fo,o){const n=T.n,X=new Float32Array(T.X),Y=new Float32Array(T.Y),Z=new Float32Array(T.Z),q=new Array(n),share=new Float32Array(n),st=new Int32Array(n).fill(-1),len=new Float32Array(n),pos=new Float32Array(n),R=rng(o.seed+777),rv=new Map;
  const next=i=>{const m=T.mainC[i],l=T.lat[i];return m<0?l:l<0?m:T.rad[l]>T.rad[m]?l:m};
  // running share along each branch
  for(let i=0;i<n;i++){const p=T.par[i];if(p>=0&&next(p)===i&&groups[i]===groups[p]){st[i]=st[p];pos[i]=pos[p]+Math.hypot(T.X[i]-T.X[p],T.Y[i]-T.Y[p],T.Z[i]-T.Z[p])}else{st[i]=i;pos[i]=p>=0?Math.hypot(T.X[i]-T.X[p],T.Y[i]-T.Y[p],T.Z[i]-T.Z[p]):0}}
  for(let i=0;i<n;i++)len[st[i]]=Math.max(len[st[i]],pos[i]);for(let i=0;i<n;i++)share[i]=pos[i]/(len[st[i]]||1);
  const g0=fo?.grav||0,az=(fo?.az||0)*Math.PI/180,ti=(fo?.tilt||0)*Math.PI/180,D=[Math.sin(az)*Math.cos(ti),Math.sin(ti),-Math.cos(az)*Math.cos(ti)];
  // Western Cape: south-easter in summer, north-wester in winter; growth leans away from both
  const lean=[0,0,0];for(const[w,a]of[[fo?.summer||0,135],[fo?.winter||0,315]]){const r=a*Math.PI/180;lean[0]-=Math.sin(r)*w;lean[2]+=Math.cos(r)*w}
  q[0]=[0,0,0,1];for(let i=1;i<n;i++){const p=T.par[i];if(p<0){q[i]=[0,0,0,1];continue}const l=sp?.[groups[i]],s=st[i],u=share[i],pu=T.par[s]>=0?share[T.par[s]]:0,step=Math.hypot(T.X[i]-T.X[p],T.Y[i]-T.Y[p],T.Z[i]-T.Z[p]),du=step/(len[s]||1);
    const val=(k,d)=>{const e=l?.[k];if(!e)return d;const key=s+k;let r=0;if(e.r){r=rv.get(key);if(r===undefined){r=(R()*2-1)*e.r;rv.set(key,r)}}const a=(e.v+r-(k==='len'?0:0))*ev(e.p,pu);return e.b?a*ev(e.b,u):a};
    let d=norm([T.X[i]-T.X[p],T.Y[i]-T.Y[p],T.Z[i]-T.Z[p]]),r=q[p],v=rot(r,d);const first=s===i;
    if(l){if(first&&T.par[p]>=0){const a=val('ang',0);if(a){const pa=norm([X[p]-X[T.par[p]],Y[p]-Y[T.par[p]],Z[p]-Z[T.par[p]]]),ax=crs(pa,v);if(Math.hypot(...ax)>1e-4)v=rot(about(norm(ax),a*Math.PI/180),v)}}
      const g=val('grav',0);if(g)v=norm([v[0],v[1]-g*du*(l.grav.b?3:3*u+.4)*(1-.5*Math.abs(v[1])),v[2]]);
      const t=val('straight',0);if(t&&!first){const pp=T.par[p];if(pp>=0){const w=norm([X[p]-X[pp],Y[p]-Y[pp],Z[p]-Z[pp]]);v=norm([v[0]*(1-t*.9)+w[0]*t*.9,v[1]*(1-t*.9)+w[1]*t*.9,v[2]*(1-t*.9)+w[2]*t*.9])}}
      const c=val('curl',0),cr=val('curlr',0),tw=val('twist',0);if(c||cr){let sd=crs(v,[0,1,0]);if(Math.hypot(...sd)<.05)sd=[1,0,0];sd=norm(sd);if(c)v=rot(about(sd,c*du*Math.PI/180),v);if(cr)v=rot(about([0,1,0],-cr*du*Math.PI/180),v)}
      if(tw){const a0=l._a??=new Map;let ax=a0.get(s);if(!ax){ax=v;a0.set(s,ax)}v=rot(about(ax,tw*du*Math.PI/180),norm([v[0]+ (first?0:0),v[1],v[2]]));const w=crs(ax,v);v=norm([v[0]+w[0]*Math.min(1,Math.abs(tw)/360)*.5,v[1]+w[1]*.5*Math.min(1,Math.abs(tw)/360),v[2]+w[2]*.5*Math.min(1,Math.abs(tw)/360)])}}
    // whole-tree forces act more on thin wood than on thick
    if(fo){const f=Math.min(1,.012/Math.max(.002,T.rad[i]))*Math.min(1,step*3);if(g0)v=norm([v[0],v[1]-g0*f,v[2]]);if(fo.dir)v=norm([v[0]+D[0]*fo.dir*f,v[1]+D[1]*fo.dir*f,v[2]+D[2]*fo.dir*f]);if(lean[0]||lean[2])v=norm([v[0]+lean[0]*f,v[1],v[2]+lean[2]*f]);if(fo.plane){const h=T.Y[i]/o.H,k=fo.plane*Math.min(1,Math.max(0,(h-fo.planeAt)/.25))*(groups[i]==='trunk'?.25:1);if(k>0)v=norm([v[0],v[1]*(1-.93*k),v[2]])}}
    q[i]=qm(from(rot(r,d),v),r);const L=l?Math.max(.02,val('len',1)):1;X[i]=X[p]+v[0]*step*L;Y[i]=Y[p]+v[1]*step*L;Z[i]=Z[p]+v[2]*step*L;if(Y[i]<.04&&T.Y[i]>.04)Y[i]=.04}
  if(sp)for(const l of Object.values(sp))delete l._a;return{...T,X,Y,Z}}
// a bend modifier: everything past the start point curls by the angle over the given length, then carries on straight
export function bendAt(P,m){const[ox,oy,oz]=m.o,w=m.w,b=m.b,a=m.ang*Math.PI/180,L=Math.max(.02,m.len),c=crs(w,b),dx=P[0]-ox,dy=P[1]-oy,dz=P[2]-oz,s=dx*w[0]+dy*w[1]+dz*w[2];if(s<=0||!a&&!m.twist)return P;let r=dx*b[0]+dy*b[1]+dz*b[2],e=dx*c[0]+dy*c[1]+dz*c[2];const k=Math.min(s,L)/L;if(m.twist){const t=m.twist*Math.PI/180*k,C=Math.cos(t),S=Math.sin(t);[r,e]=[r*C-e*S,r*S+e*C]}
  let x=s,y=r;if(Math.abs(a)>1e-4){const rho=L/a,t=a*k,C=Math.cos(t),S=Math.sin(t),ex=Math.max(0,s-L);x=(rho-r)*S+ex*C;y=rho-(rho-r)*C+ex*S}
  return[ox+w[0]*x+b[0]*y+c[0]*e,oy+w[1]*x+b[1]*y+c[1]*e,oz+w[2]*x+b[2]*y+c[2]*e]}
