// Works on the grown skeleton: extra branch and root generators, and hand edits (move, bend, draw, trim...).
// Edits are stored by position, so they find the nearest wood again if the growth settings change.
import{rng}from'./engine.js';
const F=['par','mainC','lat','X','Y','Z','rad','light','born','tag','bare'];
export function open(T){const S={};for(const k of F)S[k]=T[k]?Array.from(T[k]):new Array(T.n).fill(0);S.dead=new Array(T.n).fill(false);S.hist=T.hist;S.cycles=T.cycles;return S}
const add=(S,o)=>{const i=S.X.length;for(const k of F)S[k].push(o[k]??0);S.dead.push(false);return i};
// a node carries one side branch; a second one gets a node of its own at the same place
export function attach(S,h){if(S.lat[h]<0)return h;if(S.mainC[h]<0)return h;const m=S.mainC[h],j=add(S,{par:h,mainC:m,lat:-1,X:S.X[h]*.7+S.X[m]*.3,Y:S.Y[h]*.7+S.Y[m]*.3,Z:S.Z[h]*.7+S.Z[m]*.3,rad:S.rad[h]*.7+S.rad[m]*.3,light:S.light[h],born:S.born[h],tag:S.tag[h],bare:S.bare[h]});S.mainC[h]=j;S.par[m]=j;return S.lat[j]<0?j:attach(S,j)}
export function sub(S,i){const o=[],st=[i];while(st.length){const n=st.pop();if(n<0||S.dead[n])continue;o.push(n);st.push(S.mainC[n],S.lat[n])}return o}
export function nearest(S,a,skip){let b=-1,bd=1e9;for(let i=0;i<S.X.length;i++){if(S.dead[i]||skip?.has(i))continue;const d=(S.X[i]-a[0])**2+(S.Y[i]-a[1])**2+(S.Z[i]-a[2])**2;if(d<bd){bd=d;b=i}}return b}
const norm=v=>{const l=Math.hypot(...v)||1;return[v[0]/l,v[1]/l,v[2]/l]},crs=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
// grows a limb along given points, then side shoots and twigs on it by the same thinning rule as the tree
function limb(S,host,pts,r0,o,R,depth=0){host=attach(S,host);let prev=host,ids=[];const n=pts.length;for(let k=0;k<n;k++){const u=(k+1)/n,r=Math.max(o.twig/2,r0*Math.pow(1-u*.92,.8));const i=add(S,{par:prev,mainC:-1,lat:-1,X:pts[k][0],Y:pts[k][1],Z:pts[k][2],rad:r,light:.85,born:S.born[host],tag:o.tag,bare:o.leafy?0:1});if(k)S.mainC[prev]=i;else if(S.lat[prev]<0)S.lat[prev]=i;else S.mainC[prev]=i;ids.push(i);prev=i}
  if(depth>2||o.sub<=0)return ids;let L=0;const at=i=>[S.X[i],S.Y[i],S.Z[i]];for(let k=1;k<n;k++)L+=Math.hypot(pts[k][0]-pts[k-1][0],pts[k][1]-pts[k-1][1],pts[k][2]-pts[k-1][2]);
  let ph=R()*6.28;for(let k=Math.floor(n*(depth?.12:.18));k<n-1;k++){if(R()>o.sub*.85)continue;ph+=2.4;const i=ids[k],a=at(i),b=at(ids[k+1]),ax=norm([b[0]-a[0],b[1]-a[1],b[2]-a[2]]),p1=norm(crs(ax,Math.abs(ax[1])<.9?[0,1,0]:[1,0,0])),p2=crs(ax,p1),an=(38+R()*30)*Math.PI/180,l=L*(1-k/n)*(.35+R()*.35)+.06;if(l<.05)continue;
    let d=ax.map((v,e)=>v*Math.cos(an)+(p1[e]*Math.cos(ph)+p2[e]*Math.sin(ph))*Math.sin(an));shoot(S,i,d,l,S.rad[i]*.55,o,R,depth+1)}
  return ids}
function shoot(S,host,d,len,r0,o,R,depth){const st=Math.max(.05,Math.min(.16,len/4)),n=Math.max(2,Math.round(len/st)),pts=[];let p=[S.X[host],S.Y[host],S.Z[host]];d=norm(d);for(let k=0;k<n;k++){d=norm([d[0]+(R()-.5)*o.gnarl,d[1]+(R()-.5)*o.gnarl+o.up*.14,d[2]+(R()-.5)*o.gnarl]);if(o.floor!==undefined){d[1]=(o.floor(k/n)-p[1])*1.2;d=norm(d)}p=[p[0]+d[0]*st,p[1]+d[1]*st,p[2]+d[2]*st];pts.push(p)}return limb(S,host,pts,r0,o,R,depth)}
export function groups(S,names){ // which generator each piece of wood belongs to
  const n=S.X.length??S.n,g=new Array(n),lv=new Uint8Array(n);for(let i=0;i<n;i++){const t=S.tag?.[i];g[i]=t?'b'+t:names[lv[i]];const m=S.mainC[i],l=S.lat[i],c=m<0?l:l<0?m:S.rad[l]>S.rad[m]?l:m;for(const q of[m,l])if(q>=0)lv[q]=Math.min(2,lv[i]+(q===c?0:1))}return g}
export function addGenerators(S,gens,o){for(const g of gens){const R=rng(o.seed*17+g.num*101),q={twig:o.twig,tag:g.num,leafy:g.leafy,gnarl:g.curl*.9,up:g.up,sub:g.sub};S=refresh(S);
    if(g.kind==='roots'){const r=S.rad[0];for(let k=0;k<g.count;k++){const a=k/g.count*6.283+(R()-.5)*.7,l=g.len*(1+g.vary*(R()*2-1)),ph=R()*6;shoot(S,0,[Math.cos(a),0,Math.sin(a)],l,r*g.thick,{...q,leafy:false,up:0,sub:g.sub*.5,floor:u=>.12*r/.25*(1-u)*(1-u)+.02+.03*Math.sin(u*9+ph)-u*u*.14},R,1)}continue}
    const gr=groups(S,o.names),hs=[],cum=[];let s=0;for(let i=1;i<S.X.length;i++){const tw=S.rad[i]<o.twig*1.48&&!S.tag[i],w=tw?'twigs':gr[i],y=S.Y[i]/o.H;if(w!==g.on||y<g.lo||y>g.hi||S.light[i]<g.light)continue;s+=tw?.2:Math.sqrt(S.rad[i]);hs.push(i);cum.push(s)}if(!hs.length)continue;
    const nn=Math.min(g.count,Math.floor(45000/Math.max(4,g.len*20)));for(let k=0;k<nn;k++){const v=R()*s;let a=0,b=hs.length-1;while(a<b){const m=(a+b)>>1;cum[m]<v?a=m+1:b=m}const i=hs[a],p=S.par[i],ax=norm([S.X[i]-S.X[p],S.Y[i]-S.Y[p],S.Z[i]-S.Z[p]]),p1=norm(crs(ax,Math.abs(ax[1])<.9?[0,1,0]:[1,0,0])),p2=crs(ax,p1),f=R()*6.283,an=g.angle*Math.PI/180;
      shoot(S,i,ax.map((v,e)=>v*Math.cos(an)+(p1[e]*Math.cos(f)+p2[e]*Math.sin(f))*Math.sin(an)),g.len*(1+g.vary*(R()*2-1)),Math.max(o.twig*.6,S.rad[i]*g.thick),q,R,g.len<.4?2:1)}}
  return S}
const refresh=S=>open(close(S));
const shift=(S,l,d,w)=>{for(const i of l){S.X[i]+=d[0]*w;S.Y[i]+=d[1]*w;S.Z[i]+=d[2]*w}};
// moves a point; the rest of its branch follows, down to where the branch starts
export function moveNode(S,i,d,fall){if(i<=0)return;shift(S,sub(S,i),d,1);const chain=[];let c=i,p=S.par[i],L=0;while(p>0){L+=Math.hypot(S.X[c]-S.X[p]-(c===i?d[0]:0),S.Y[c]-S.Y[p]-(c===i?d[1]:0),S.Z[c]-S.Z[p]-(c===i?d[2]:0));chain.push([p,c,L]);if(S.lat[p]===c&&S.mainC[p]>=0&&S.rad[S.mainC[p]]>=S.rad[c]*.8)break;c=p;p=S.par[p]}
  const tot=fall||L||1;for(const[q,from,l]of chain){const w=Math.max(0,1-l/tot);if(w<=0)break;const k=w*w*(3-2*w);S.X[q]+=d[0]*k;S.Y[q]+=d[1]*k;S.Z[q]+=d[2]*k;const o=S.mainC[q]===from?S.lat[q]:S.mainC[q];if(o>=0)shift(S,sub(S,o),d,k)}}
export const branchStart=(S,i)=>{let c=i;while(S.par[c]>0){const p=S.par[c],o=S.mainC[p]===c?S.lat[p]:S.mainC[p];if(o>=0&&S.rad[o]>S.rad[c])break;c=p}return c};
const cutOff=(S,i)=>{const p=S.par[i];if(p<0)return;if(S.mainC[p]===i)S.mainC[p]=-1;if(S.lat[p]===i)S.lat[p]=-1;for(const q of sub(S,i))S.dead[q]=true};
export function applyEdits(S,edits,o){edits.forEach((e,n)=>{const at=a=>nearest(S,a);
    if(e.t==='move')moveNode(S,at(e.a),e.d,e.f);
    else if(e.t==='rot'||e.t==='scl'){const i=at(e.a);if(i<=0)return;const p=[S.X[i],S.Y[i],S.Z[i]];for(const j of sub(S,i)){let v=[S.X[j]-p[0],S.Y[j]-p[1],S.Z[j]-p[2]];if(e.t==='rot'){const[x,y,z,w]=e.q,t=crs([x,y,z],v).map(k=>k*2),u=crs([x,y,z],t);v=v.map((k,m)=>k+w*t[m]+u[m])}else{v=v.map(k=>k*e.s);if(S.rad[j]>o.twig*1.48)S.rad[j]=Math.max(o.twig*1.5,S.rad[j]*e.s)}S.X[j]=p[0]+v[0];S.Y[j]=p[1]+v[1];S.Z[j]=p[2]+v[2]}}
    else if(e.t==='thk'){const i=at(e.a);if(i<0)return;for(const j of sub(S,i))if(S.rad[j]>o.twig*1.48)S.rad[j]=Math.max(o.twig*1.5,S.rad[j]*e.s)}
    else if(e.t==='graft'){const i=at(e.a);if(i<=0)return;const l=sub(S,i),set=new Set(l),p=S.par[i];if(S.mainC[p]===i)S.mainC[p]=-1;else S.lat[p]=-1;shift(S,l,e.d,1);let h=nearest(S,[S.X[i],S.Y[i],S.Z[i]],set);h=attach(S,h);S.par[i]=h;if(S.lat[h]<0)S.lat[h]=i;else S.mainC[h]=i}
    else if(e.t==='trim')for(const a of e.a){const i=at(a);if(i>0)cutOff(S,i)}
    else if(e.t==='draw'){const R=rng(o.seed+n*37+5),h=at(e.p[0]);if(h<0||e.p.length<2)return;limb(S,h,e.p.slice(1),Math.min(e.r,Math.max(o.twig,S.rad[h]*.85)),{twig:o.twig,tag:S.tag[h],leafy:e.leafy!==false,gnarl:.35,up:.25,sub:e.sub},R,e.sub>0?0:3)}});return S}
export function close(S){const T={},map=new Map,ord=[],st=[0];while(st.length){const i=st.pop();if(i<0||S.dead[i]||map.has(i))continue;map.set(i,ord.length);ord.push(i);st.push(S.lat[i],S.mainC[i])}
  const n=T.n=ord.length;for(const k of F)T[k]=k==='par'||k==='mainC'||k==='lat'?new Int32Array(n):new Float32Array(n);ord.forEach((i,j)=>{for(const k of F)T[k][j]=k==='par'||k==='mainC'||k==='lat'?(S[k][i]>=0&&map.has(S[k][i])?map.get(S[k][i]):-1):S[k][i]});T.hist=S.hist;T.cycles=S.cycles;return T}
