// The shape of one leaf: fold along the midrib, rolled edges, curl from stalk to tip, twist and wavy margins, applied to real geometry.
// The blade is bent without stretching, so a curled leaf keeps its length and width.
import{at5}from'./taper.js';import{at0}from'./angle.js';import*as THREE from'three';import{perNode,azimuth}from'./place.js';import{rng}from'./engine.js';
export const LF0={fold:0,curl:0,tip:.4,roll:0,twist:0,wave:0,waves:4,cup:0,tear:0,vary:.35},RD=Math.PI/180;
export const lfBent=f=>!!f&&['fold','curl','roll','twist','wave','cup'].some(k=>f[k]);
export const lfOn=f=>!!f&&['fold','curl','roll','twist','wave','cup','tear'].some(k=>f[k]);
export const LFP=[['own','As grown',{}],['folded','Folded, like olive',{fold:38,curl:12}],['cupped','Cupped, like milkwood',{cup:45,curl:10}],['droop','Arching over',{curl:95,tip:.3}],['rolled','Rolled edges, dry site',{roll:-110,curl:25,vary:.4}],['wavy','Wavy edge',{wave:.35,waves:5,curl:15,twist:10}],['twisted','Twisted',{twist:110,curl:25}],['wilted','Wilted',{curl:120,fold:45,wave:.2,tip:.1,vary:.7}],['dry','Dry and curled up',{curl:-170,roll:120,twist:50,wave:.3,vary:.8,tip:.3}]];
// one leaf varies from the next by up to `vary`, and has a small bend of its own
export const ownForm=(f,R)=>{const v=f.vary??.35,k=()=>1+(R()-.5)*2*v;return{fold:f.fold*k(),curl:f.curl*k()+(R()-.5)*26*v,tip:f.tip??.4,roll:f.roll*k(),twist:f.twist*k()+(R()-.5)*24*v,wave:f.wave*k(),waves:f.waves||4,cup:f.cup*k(),tear:f.tear||0,ph:R()*6.28}};
// p: across, along (0 to 1), off the surface; hw: half the width there and hm: half the full width. Returns the bent point
export function bend(x,y,z,f,hm){
  const s=Math.sign(x),a=Math.abs(x),u=hm>0?Math.min(1.2,a/hm):0;let X=x,Z=z;
  if(f.wave)Z+=f.wave*hm*.9*u*u*Math.sin(6.283*f.waves*y+f.ph+(s>0?0:2.1))*Math.min(1,y*5);
  if(f.cup){const c=f.cup*RD,r=c*u;Z+=hm*(1-Math.cos(r))/Math.max(.05,Math.abs(c))*Math.sign(c)*1.3+Math.sin(c*.5)*.18*(y-.5)*(y-.5)*2}
  if(f.roll){const q=f.roll*RD*u*u*.75,w=q*.62;X=s*a*Math.cos(w)*(1-.12*Math.abs(q)*u);Z+=a*Math.sin(w)}
  if(f.fold){const q=f.fold*RD,n=X;X=n*Math.cos(q);Z+=Math.abs(n)*Math.sin(q)}
  if(f.twist){const t=f.twist*RD*y,c=Math.cos(t),d=Math.sin(t),n=X;X=n*c-Z*d;Z=n*d+Z*c}
  if(f.curl){const K=f.curl*RD,e=1+2.6*(f.tip??.4);let Y=0,W=0;const m=8;for(let i=0;i<m;i++){const t=(i+.5)/m*y,g=K*Math.pow(t,e);Y+=Math.cos(g)*y/m;W-=Math.sin(g)*y/m}const g=K*Math.pow(y,e);return[X,Y+Z*Math.sin(g),W+Z*Math.cos(g)]}
  return[X,y,Z]}
// bends geometry made elsewhere, such as an aloe leaf or a grass blade; the stalk stays where it is
// `stalk` is where the blade starts and `span` how long it is
export function formGeo(g,f,stalk=0,span=1){const p=g.attributes.position;let hm=0,z0=0,b=9;for(let i=0;i<p.count;i++){hm=Math.max(hm,Math.abs(p.getX(i)));const d=Math.abs(p.getY(i)-stalk)+Math.abs(p.getX(i));if(d<b){b=d;z0=p.getZ(i)}}hm/=span;const o={...f,ph:f.ph||0};for(let i=0;i<p.count;i++){const y=(p.getY(i)-stalk)/span;if(y<=0)continue;const q=bend(p.getX(i)/span,y,(p.getZ(i)-z0)/span,o,hm);p.setXYZ(i,q[0]*span,q[1]*span+stalk,q[2]*span+z0)}g.computeVertexNormals();return g}
// how far one free-standing leaf reaches, up and out, with its own arch and curl: [top, half width]
export function reach(e,L,arch,f,stalk=0,span=1){const d=e.d,m=Math.hypot(...d)||1,D=d.map(v=>v/m),n0=e.n||[0,1,0],q=n0[0]*D[0]+n0[1]*D[1]+n0[2]*D[2],N=n0.map((v,i)=>v-q*D[i]),k=Math.hypot(...N)||1;let H=e.at[1],W=Math.hypot(e.at[0],e.at[2]);for(const t of[.3,.45,.6,.72,.84,.93,1]){let y=t,z=arch*t*t;const u=(t-stalk)/span;if(f&&f.curl&&u>0){const b=bend(0,u,(z-arch*stalk*stalk)/span,f,1);y=b[1]*span+stalk;z=b[2]*span+arch*stalk*stalk}const p=[0,1,2].map(i=>e.at[i]+(D[i]*y+N[i]/k*z)*L*e.s);H=Math.max(H,p[1]);W=Math.max(W,Math.hypot(p[0],p[2]))}return[H,W]}
// the leaf picture holds four leaves of the species side by side: this one is number t
export const tileOf4=(u,v,t)=>[(u+(t&1))*.5,(v+(t>1?0:1))*.5];
export const tileUV=(g,t)=>{const u=g.attributes.uv;for(let i=0;i<u.count;i++)u.setXY(i,...tileOf4(u.getX(i),u.getY(i),t));return g};
// how often each of the four is used: two clean ones, one spotted, one eaten
export const TILES=[.36,.34,.2,.1],pickTile=r=>r<.36?0:r<.7?1:r<.9?2:3;
// one picture leaf as a strip: rows along it, columns across it
function strip(o,f,R,rows,K,P,N,U,I,map){const at=P.length/3,hm=o.aspect/2,z0=(x,y)=>o.z?o.z(x,y):-.18*y*y+Math.abs(x)*.24,E=.004;const pt=(x,y)=>f?bend(x,y,z0(x,y),f,hm):[x,y,z0(x,y)];
  for(let r=0;r<=rows;r++)for(let k=0;k<=K;k++){const y=r/rows,x=(k/K-.5)*o.aspect,q=pt(x,y),s=x<-1e-6?1:x>1e-6?-1:0,a=s?[pt(x+s*hm*.12,y),q]:[pt(-hm*.12,y),pt(hm*.12,y)],b=[pt(x,Math.max(0,y-E)),pt(x,Math.min(1,y+E))];const du=s>0?a[0].map((v,i)=>v-a[1][i]):s<0?a[1].map((v,i)=>v-a[0][i]):a[1].map((v,i)=>v-a[0][i]),dv=b[1].map((v,i)=>v-b[0][i]),n=[du[1]*dv[2]-du[2]*dv[1],du[2]*dv[0]-du[0]*dv[2],du[0]*dv[1]-du[1]*dv[0]],l=Math.hypot(...n)||1;P.push(...map.p(q));N.push(...map.n(n.map(v=>v/l)));U.push(...(o.tile>=0?tileOf4(k/K,y,o.tile):[k/K,y]));if(o.col)o.col.push(...o.rgb)}
  for(let r=0;r<rows;r++)for(let k=0;k<K;k++){const a=at+r*(K+1)+k,q=K+1;I.push(a,a+1,a+q,a+q,a+1,a+q+1)}}
const done=(P,N,U,I,C)=>{const g=new THREE.BufferGeometry;if(C)g.setAttribute('color',new THREE.Float32BufferAttribute(C,3));g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g.setAttribute('normal',new THREE.Float32BufferAttribute(N,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(U,2));g.setIndex(I);return g};
export function oneLeaf({aspect,stalk=0,rows=8,K=4,z,form,seed=1}){const P=[],N=[],U=[],I=[],R=rng(seed*7+3),f=form?ownForm(form,R):null;strip({aspect,z},f,R,rows,K,P,N,U,I,{p:q=>[q[0],q[1]+stalk,q[2]],n:q=>q});if(stalk){const s=P.length/3;P.push(-.01,0,0,.01,0,0,0,stalk+.03,0);N.push(0,0,1,0,0,1,0,0,1);U.push(.5,.4,.5,.4,.5,.4);I.push(s,s+1,s+2)}return done(P,N,U,I)}
// a leafy shoot with every leaf as its own bent blade, in the arrangement of the species
export function shootGeo({aspect,n,arr,twig,rows=2,K=2,form,open=1,seed=1,bunch=0,tiles=0,sz=null,an=null,gr=null}){const Q=rng(seed*31+9),C=[],P=[],N=[],U=[],I=[],R=rng(seed*13+5),pn=perNode(arr),nodes=Math.max(1,Math.ceil(n/pn)),base=form||{...LF0};
  for(let i=0;i<n;i++){const h=Math.pow((Math.floor(i/pn)+.35+R()*.4)/nodes,1-.55*bunch),a=azimuth(arr,i)+(R()-.5)*.5,op=Math.max(.03,Math.min(2.9,(1.2-.72*h)*open+(R()-.5)*.34+at0(an,h)*.0174533)),s=Math.sin(op),c=Math.cos(op),ox=Math.cos(a),oz=Math.sin(a),l=(.72+.5*R())*(1.06-.22*Math.max(0,h-.6))*at5(sz,h),ro=(R()-.5)*.7,cr=Math.cos(ro),sr=Math.sin(ro);
    const gv=at0(gr,h),lie=v=>{/* a shoot lies with its under side towards +z: leaves hang that way or lift off it */if(!gv)return v;const w=gv*1.25,q=Math.cos(w),e=Math.sin(w),m=Math.hypot(v[0],v[1])||1,z=v[2]*q+m*e,f=(m*q-v[2]*e)/m;return[v[0]*f,v[1]*f,z]},D=lie([ox*s,c,oz*s]),W0=[-oz,0,ox],/* right-handed, so the upper face is the front */N0=gv?(()=>{const q=[D[1]*W0[2]-D[2]*W0[1],D[2]*W0[0]-D[0]*W0[2],D[0]*W0[1]-D[1]*W0[0]],m=Math.hypot(...q)||1;return q.map(v=>v/m)})():[-ox*c,s,-oz*c],W=W0.map((v,k)=>v*cr+N0[k]*sr),M=N0.map((v,k)=>v*cr-W0[k]*sr),st=.05,b=.84+.26*Q()+.12*Math.max(0,h-.55),y=(Q()-.5)*.16+.12*Math.max(0,h-.6);strip({aspect,tile:tiles?pickTile(Q()):-1,col:C,rgb:[b*(1+y),b*(1+y*.35),b*(1-y)]},ownForm(base,R),R,rows,K,P,N,U,I,{p:q=>[0,1,2].map(k=>(W[k]*q[0]+D[k]*(q[1]+st)+M[k]*q[2])*l+(k===1?twig*h:0)),n:q=>[0,1,2].map(k=>W[k]*q[0]+D[k]*q[1]+M[k]*q[2])})}
  return done(P,N,U,I,C)}
