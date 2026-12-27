// Thick leaves: agave, aloe and sour fig. They have an upper and an under side with real flesh between them, sharp edges, and thorns where the plant has them.
import*as THREE from'three';import{rng}from'./engine.js';
const make=(P,U,C,I)=>{const g=new THREE.BufferGeometry;g.setAttribute('position',new THREE.Float32BufferAttribute(P,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(U,2));g.setAttribute('color',new THREE.Float32BufferAttribute(C,3));g.setIndex(I);g.computeVertexNormals();return g};
const at=(q,t)=>{let k=0;while(k<q.length-2&&q[k+1][0]<t)k++;const e=Math.min(1,Math.max(0,(t-q[k][0])/(q[k+1][0]-q[k][0])));return q[k][1]+(q[k+1][1]-q[k][1])*(e*e*(3-2*e)*.6+e*.4)};
// gutter: how deep the upper side is hollowed, thick: flesh at the middle as a share of the width, teeth: pairs along the edge, size of a tooth, spine: the dark needle at the tip
export const FAT={agave:{out:[[0,.80],[.05,.74],[.13,.60],[.26,.74],[.42,.95],[.55,1],[.70,.85],[.83,.55],[.92,.30],[.975,.12],[1,.06]],gutter:.62,thick:.46,teeth:27,size:.0105,spine:.030,mound:.9,tip:.95},
  sword:{out:[[0,1],[.10,.98],[.30,.88],[.50,.73],[.70,.52],[.86,.28],[.96,.10],[1,.02]],gutter:.60,thick:.36,teeth:26,size:.0085,spine:0,mound:.25,tip:.96},
  spoon:{out:[[0,.40],[.12,.44],[.30,.62],[.55,.92],[.74,1],[.88,.86],[.95,.54],[.985,.22],[1,.05]],gutter:.34,thick:.40,teeth:0,size:.004,spine:0,mound:0,tip:.98,puff:.55}};
export function fatGeo(kind,ratio,seed=1,{teeth=1,thorn=[.45,.17,.11],lite=0}={}){const F=FAT[kind],R=rng(seed*211+13),P=[],U=[],C=[],I=[],n=teeth?F.teeth:0,N=lite?14:Math.max(30,n*2),A=lite?F.puff?4:2:F.puff?12:8,B=lite?F.puff?4:2:F.puff?10:6,w0=ratio/2,v=(x,y,z,a,b,q)=>{P.push(x,y,z);U.push(a,b);C.push(...q);return P.length/3-1};
  // where the teeth stand: closer together towards the tip
  const T=[];for(let i=0;i<n;i++){const t=(i+.6)/n;T.push(.05+.88*(t*1.18-.18*t*t))}const near=(y,s)=>{let b=0;for(const t of T)b=Math.max(b,Math.exp(-(((y-t-s*.006)/.0085)**2)));return b};
  const wob=[R()*6,R()*6],wd=y=>at(F.out,y)*w0*(1+.025*Math.sin(y*9+wob[0])),row=(y,s)=>wd(y)+F.mound*F.size*.42*near(y,s)*Math.min(1,(1-y)*8),z=(u,y,h)=>F.gutter*h*u*u+.05*h*Math.sin(y*13+wob[1])*u,th=(y,h)=>F.thick*w0*Math.pow(Math.max(.02,1-y),.62)*(.55+.45*Math.min(1,h/w0+.3))+.0015;
  const o0=0;for(let i=0;i<=N;i++){const y=i/N,p=y<.10?1+.30*(1-y/.10):1,h=row(y,1),g=row(y,-1);for(let k=0;k<=A;k++){const u=F.puff?Math.sin((k/A*2-1)*1.5708):k/A*2-1,H=u<0?g:h,e=F.puff?0:Math.pow(Math.abs(u),10)*.22;v(u*H,y,z(u,y,H)+(F.puff?F.puff*th(y,H)*Math.sqrt(Math.max(0,1-u*u)):0),.5+u*.48*at(F.out,y),y,[p*(1-e*.5),p*(1-e),p*(1-e*1.2)])}}
  for(let i=0;i<N;i++)for(let k=0;k<A;k++){const a=o0+i*(A+1)+k,b=a+A+1;I.push(a,a+1,b,b,a+1,b+1)}
  const o1=P.length/3;for(let i=0;i<=N;i++){const y=i/N,p=y<.10?1+.35*(1-y/.10):1,h=row(y,1),g=row(y,-1);for(let k=0;k<=B;k++){const u=F.puff?Math.sin((k/B*2-1)*1.5708):k/B*2-1,H=u<0?g:h;v(u*H,y,z(u,y,H)-th(y,H)*Math.pow(Math.max(0,1-u*u),.62),.5+u*.48*at(F.out,y),y,[p*.97,p*.98,p])}}
  for(let i=0;i<N;i++)for(let k=0;k<B;k++){const a=o1+i*(B+1)+k,b=a+B+1;I.push(a,b,a+1,a+1,b,b+1)}
  // hooked teeth on small swellings of the edge
  if(!lite)T.forEach((t,i)=>{for(const s of[-1,1]){const y=t+s*.006,h=row(y,s),q=F.size*(.8+.4*R())*(t>.86?.7:1),b=F.size*.34,up=(R()<.72?-.25:.5)*q,zz=z(1,y,h),d=thorn,dk=d.map(x=>x*.55),e=[v(s*h*.985,y-b,zz,.5,.5,d),v(s*h*.985,y+b,zz,.5,.5,d),v(s*h*.985,y,zz+b*.6,.5,.5,d),v(s*h*.985,y,zz-b*.6,.5,.5,d),v(s*(h+q),y+up,zz+.1*q,.5,.5,dk)];s>0?I.push(e[0],e[4],e[2],e[2],e[4],e[1],e[1],e[4],e[3],e[3],e[4],e[0]):I.push(e[0],e[2],e[4],e[2],e[1],e[4],e[1],e[3],e[4],e[3],e[0],e[4])}});
  if(F.spine&&!lite){const S=6,y0=.982,r=.0042,dk=[thorn[0]*.42,thorn[1]*.45,thorn[2]*.55],a=P.length/3,zc=z(0,1,wd(1))-.002;for(let j=0;j<=2;j++)for(let k=0;k<=S;k++){const e=k/S*6.2832,q=[1.15,.7,.04][j]*r;v(Math.cos(e)*q,y0+F.spine*[0,.45,1][j],zc+Math.sin(e)*q,.5,.5,dk)}for(let j=0;j<2;j++)for(let k=0;k<S;k++){const b=a+j*(S+1)+k,c=b+S+1;I.push(b,c,b+1,b+1,c,c+1)}}
  return make(P,U,C,I)}
// the leaf of a sour fig: three flat sides, the keel below, bent inwards a little
export function fingerGeo(ratio,seed=1,{edge=[1.9,.62,.6]}={}){const R=rng(seed*97+5),P=[],U=[],C=[],I=[],N=9,b=.10+.12*R(),red=.25+.65*R(),out=[[0,.78],[.12,.94],[.34,1],[.70,.96],[.86,.76],[.95,.42],[1,.04]],mix=(a,k)=>a.map((x,i)=>1+(x-1)*k*red);
  const side=[[[-1,.40],[-.5,.31],[0,.27],[.5,.31],[1,.40]],[[1,.40],[.80,-.06],[.42,-.55],[0,-.98]],[[0,-.98],[-.42,-.55],[-.80,-.06],[-1,.40]]];
  for(const S of side){const o=P.length/3,K=S.length;for(let j=0;j<=N;j++){const y=j/N,w=at(out,y)*ratio/2;for(let k=0;k<K;k++){const[x,z]=S[k],ed=k===0||k===K-1?1:0;P.push(x*w,y,z*w*(.86+.14*y)+b*y*y);U.push((k+.5)/K,y*.94);const q=mix(edge,Math.min(1,ed*(.25+.75*y)+Math.max(0,y-.86)*4.2));C.push(...(y<.08?q.map(v=>v*1.25):q))}}for(let j=0;j<N;j++)for(let k=0;k<K-1;k++){const a=o+j*K+k,c=a+K;I.push(a,a+1,c,c,a+1,c+1)}}
  return make(P,U,C,I)}
