// Plants that do not grow like trees: palms and tree ferns, rosettes (aloe, agave, strelitzia), grasses and reeds.
// They have no side branching to simulate, so stem and leaf counts follow the leaf arrangement directly.
import{rng}from'./engine.js';
const G=2.39996;
export const isTree=f=>!f||f==='tree'||f==='shrub'||f==='mallee';
export function growForm(p){const R=rng(p.seed),N=[],[ox,oz]=[0,0],add=(par,x,y,z,r,b=1,l=.95)=>{N.push({par,x,y,z,r,b,l,m:-1,s:-1});const i=N.length-1;if(par>=0){if(N[par].m<0)N[par].m=i;else if(N[par].s<0)N[par].s=i;else{let q=par;while(N[q].s>=0&&N[q].m>=0&&q>0)q=N[q].par;if(N[q].s<0)N[q].s=i;else N[q].m=i;N[i].par=q}}return i};
  const H=p.height,rt=(p.trunkRef||200)/2000,stem=(h,r0,r1,lean)=>{let q=add(-1,0,0,0,r0*1.12);const n=Math.max(3,Math.ceil(h/.12)),ph=R()*6.28;for(let k=1;k<=n;k++){const u=k/n;q=add(q,Math.sin(ph)*lean*h*u*u,h*u,Math.cos(ph)*lean*h*u*u,r0+(r1-r0)*Math.min(1,u*1.3))}return q};
  const arch=(q0,az,len,up,droop,r,seg,l)=>{let q=q0,{x,y,z}=N[q0],a=up;for(let k=1;k<=seg;k++){a-=droop/seg*(k/seg+.35);x+=Math.cos(a)*Math.sin(az)*len/seg;z+=Math.cos(a)*Math.cos(az)*len/seg;y=Math.max(.02,y+Math.sin(a)*len/seg);q=add(q,x,y,z,r*(1-.8*k/seg),0,l)}return q};
  if(p.form==='palm'){const L=p.length/1000,h=Math.max(.15,H-L*.45);let top=stem(h,rt,rt*.82,.03);const n=Math.round(p.lnum||34);for(let k=0;k<n;k++){const u=k/n;top=add(top,N[top].x,h+u*.16*rt*8,N[top].z,rt*.55);arch(top,k*G+R()*.15,L*(.8+R()*.25)*(u<.12?.75:1),1.35*u-.25+R()*.14,1.35-.35*u,Math.max(.006,L*.005),14,.75+.25*u)}}
  else if(p.form==='reed'){add(-1,0,0,0,.01);let hub=0;const n=Math.round(p.lnum||160);for(let k=0;k<n;k++){const a=k*G,r=Math.sqrt(k/n)*H*.13;const s=add(hub,Math.sin(a)*r,.01,Math.cos(a)*r,.003);hub=s;arch(s,a+R()*.4,H*(.75+R()*.35),1.5-.42*Math.sqrt(k/n)-R()*.12,.28+R()*.25,Math.max(.0012,rt*.25),8,.9)}}
  else{const h=p.form==='rosette'?Math.max(.03,H-p.length/1000*.35):.02;stem(h,p.form==='rosette'?rt:.01,p.form==='rosette'?rt*.8:.01,p.form==='rosette'?.05:0)}
  const n=N.length,map=new Int32Array(n).fill(-1),ord=[],st=[0];while(st.length){const i=st.pop();if(i<0||map[i]>=0)continue;map[i]=ord.length;ord.push(i);st.push(N[i].s,N[i].m)}
  const T={n:ord.length,cycles:1,hist:[]},F=k=>Float32Array.from(ord,i=>N[i][k]),I=k=>Int32Array.from(ord,i=>N[i][k]<0?-1:map[N[i][k]]);Object.assign(T,{X:F('x'),Y:F('y'),Z:F('z'),rad:F('r'),light:F('l'),par:I('par'),mainC:I('m'),lat:I('s'),born:new Float32Array(ord.length),bare:F('b')});return T}
// direct leaves for those plants: position, outward direction, axis, length scale
export function formLeaves(p,T){const R=rng(p.seed+5),out=[],L=p.length/1000;let top=0;for(let i=0;i<T.n;i++)if(T.bare[i]&&T.Y[i]>T.Y[top])top=i;
  if(p.form==='rosette'){const n=Math.round(p.lnum||38),dis=p.arr==='distichous';for(let k=0;k<n;k++){const u=k/n,a=dis?(k%2)*Math.PI+1.571+(R()-.5)*.25:k*G,e=dis?.15+1.35*Math.pow(u,.7)+(R()-.5)*.1:-.25+1.5*Math.pow(u,.8)+(R()-.5)*.12,y=T.Y[top]-(1-u)*Math.min(T.Y[top]*.5,L*.16);out.push({at:[T.X[top],y,T.Z[top]],d:[Math.cos(e)*Math.sin(a),Math.sin(e),Math.cos(e)*Math.cos(a)],s:.62+.38*Math.sin(Math.min(1,u*1.5+.25)*1.571)-.3*Math.max(0,u-.75),l:.6+.4*u})}}
  else if(p.form==='grass'){const n=Math.round(p.lnum||420),W=p.tuft||L*.2;for(let k=0;k<n;k++){const u=Math.sqrt((k+.5)/n),a=k*G,e=1.52-.75*u-R()*.18;out.push({at:[Math.sin(a)*u*W*.5,0,Math.cos(a)*u*W*.5],d:[Math.cos(e)*Math.sin(a+R()*.5),Math.sin(e),Math.cos(e)*Math.cos(a+R()*.5)],s:.6+R()*.45,l:.62+.38*u})}}
  return out}
