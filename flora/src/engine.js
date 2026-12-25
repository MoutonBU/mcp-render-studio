// Growth engine: self-organising tree model after Palubicki et al. 2009
// (light competition by shadow propagation + Borchert-Honda resource allocation + shedding)
// with pipe-model thickening (Shinozaki 1964). Units: metres. No imported code.
// Several plants can grow in one light field, so a cluster competes for the sun.
import{turnOf}from'./place.js';import{useCrown,growCrowns}from'./crown.js';
export function rng(seed){let a=(seed*2654435761)>>>0||1;return()=>{a=(a+0x6D2B79F5)|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
export const grow=(p,onStep)=>growMany([p],onStep)[0];
const reach=p=>p.hull?.length?p.height*1.1:p.height*Math.min(1.1,1.25*Math.max(1,...(p.profile||[1]))/p.spread/(p.flat?.82:1)+.12);
export function growMany(list,onStep){
  if(list.every(useCrown))return growCrowns(list);
  const p0=list[0],L0=Math.min(...list.map(p=>p.segment));let ext=0,top=0;for(const p of list){const[x,z]=p.site||[0,0];ext=Math.max(ext,Math.abs(x)+reach(p),Math.abs(z)+reach(p));top=Math.max(top,p.height)}
  const G=list.length>1?176:128,cell=Math.max(L0,ext*2/G),HG=Math.min(224,Math.ceil(top*1.15/cell)+4),S=new Float32Array(G*G*HG),half=G/2,QM=Math.min(12,Math.max(3,Math.round(Math.min(1.6,top*.18)/cell))),B=1.45;
  const cx=x=>Math.floor(x/cell+half),cy=y=>Math.floor(y/cell);
  const shade=(x,y,z,a)=>{const i=cx(x),j=cy(y),k=cx(z);for(let q=0;q<=QM;q++){const jj=j-q;if(jj<0)break;if(jj<HG){const i0=Math.max(0,i-q),i1=Math.min(G-1,i+q),k0=Math.max(0,k-q),k1=Math.min(G-1,k+q);for(let kk=k0;kk<=k1;kk++){let o=(jj*G+kk)*G+i0;for(let ii=i0;ii<=i1;ii++)S[o++]+=a}}a/=B}};
  const sh=(x,y,z)=>{const i=cx(x),j=cy(y),k=cx(z);if(i<0||k<0||i>=G||k>=G||j<0||j>=HG)return j<0?9:0;return S[(j*G+k)*G+i]};
  const plants=list.map(p=>plant(p,{shade,sh,cell},list.length>1));let live=plants.slice(),t=0;const maxT=160;
  while(live.length&&t<maxT){t++;live=live.filter(q=>q.step(t));if(onStep)onStep(t)}
  return plants.map(q=>q.done())}
function plant(p,F,crowd){
  const R=rng(p.seed),MAX=Math.min(160000,p.maxNodes+4000),L=p.segment,{shade,sh,cell}=F,[ox,oz]=p.site||[0,0];let n=0,T=0;
  const par=new Int32Array(MAX),mainC=new Int32Array(MAX),lat=new Int32Array(MAX);
  const X=new Float32Array(MAX),Y=new Float32Array(MAX),Z=new Float32Array(MAX);
  const dx=new Float32Array(MAX),dy=new Float32Array(MAX),dz=new Float32Array(MAX);
  const born=new Int16Array(MAX),phi=new Float32Array(MAX),Q=new Float32Array(MAX),qT=new Float32Array(MAX),qL=new Float32Array(MAX),V=new Float32Array(MAX),cnt=new Int32Array(MAX),rad=new Float32Array(MAX),core=new Float64Array(MAX);
  const A=p.shade,light=(x,y,z)=>Math.max(0,1-Math.max(0,sh(x,y,z)-A));
  const wa=p.windDir*Math.PI/180,ux=Math.sin(wa),uz=-Math.cos(wa); // unit vector pointing INTO the wind
  let H=0,stall=0,extra=p.mature;
  // hydraulic limit: shoots too far from the root run out of water, so the crown closes as a dome.
  // salt wind kills windward buds, which pulls that limit in on the windward side and shears the crown.
  // the crown profile (five widths from ground to top) widens or narrows that dome by height.
  const prof=y=>{const c=p.profile;if(!c)return 1;const f=Math.max(0,Math.min(3.999,y/p.height*4)),i=f|0;return c[i]+(c[i+1]-c[i])*(f-i)};
  // an outline from a photo replaces the dome: [left, right] reach per height band, depth taken as equal to width
  const hb=p.hull?.length?p.hull.map((e,i,a)=>{let l=e[0],r=e[1];const m=a[Math.min(a.length-1,i+1)];l=Math.min(l,m[0]*.6+l*.4);r=Math.max(r,m[1]*.6+r*.4);const c=(l+r)/2;return[c*p.height,Math.max((r-l)/2,.05)*p.height]}):null;
  const band=y=>{const f=Math.max(0,Math.min(hb.length-1.001,y/p.height*hb.length-.5)),i=f|0,u=f-i;return[hb[i][0]*(1-u)+hb[i+1][0]*u,hb[i][1]*(1-u)+hb[i+1][1]*u]};
  // where the photo shows sky inside the crown, buds are held back; where it shows leaves, they grow
  const mp=p.map?.g?{...p.map,g:Float32Array.from(p.map.g,c=>+c/9)}:null,seen=(x,y)=>{if(!mp)return 1;const i=Math.floor((x/p.height/mp.half+1)/2*mp.nx),j=Math.floor(y/p.height*mp.ny);return i<0||j<0||i>=mp.nx||j>=mp.ny?0:mp.g[j*mp.nx+i]};
  // real crowns are not smooth domes: some boughs reach further than others, which gives the masses and hollows
  const B0=rng(p.seed+313),bumps=p.lumpy&&!hb?Array.from({length:22},(_,i)=>{const y=-.15+1.1*((i+.5)/22),a=i*2.39996+B0()*.9,r=Math.sqrt(Math.max(0,1-y*y));return[Math.sin(a)*r,y,Math.cos(a)*r,(B0()-.42)*1.9]}):null;
  const lump=(x,y,z)=>{if(!bumps)return 1;const cy=p.height*.42,X0=x*p.spread,Y0=(y-cy)*1.5,Z0=z*p.spread,m=Math.hypot(X0,Y0,Z0)||1;let s=0,w=0;for(const b of bumps){const c=Math.max(0,(X0*b[0]+Y0*b[1]+Z0*b[2])/m),k=Math.pow(c,14);s+=k*b[3];w+=k}const e=Math.min(1,Math.max(0,(1-y/p.height)/.22));return 1+p.lumpy*(w>1e-6?s/(w+.08):0)*(.25+.75*e)};
  const flat=p.flat||0,far=(x,y,z)=>{if(hb){if(y>p.height)return 2;const[c,h]=band(y);return Math.hypot(x-c,z)/h}const s=p.spread/Math.max(.05,prof(y)),w=(x*ux+z*uz)/p.height,r=s*Math.hypot(x,z)/p.height,h=y/p.height,dome=Math.hypot(h,r),plate=Math.max(h,r*.82);
    return(dome*(1-flat)+plate*flat)*(1/lump(x,y,z))*(1+p.windExposure*(w>0?2.2*w:.35*w)+p.windExposure*.12)};
  const add=(pr,x,y,z,a,b,c,ph,t)=>{const i=n++;par[i]=pr;mainC[i]=-1;lat[i]=-1;core[i]=0;X[i]=x;Y[i]=y;Z[i]=z;dx[i]=a;dy[i]=b;dz[i]=c;phi[i]=ph;born[i]=t;shade(x+ox,y,z+oz,A);return i};
  add(-1,0,0,0,0,1,0,R()*6.28,0);const hist=[];let framed=0;if(p.arch&&!hb)frame(p.arch);
  const latDir=(i)=>{ // axillary direction: branch angle off the axis, divergence from the leaf arrangement
    const a=dx[i],b=dy[i],c=dz[i];let px,py,pz;if(Math.abs(b)<.9){px=c;py=0;pz=-a}else{px=0;py=-c;pz=b}
    let m=Math.hypot(px,py,pz)||1;px/=m;py/=m;pz/=m;const qx=b*pz-c*py,qy=c*px-a*pz,qz=a*py-b*px;
    const an=(p.branchAngle+(R()-.5)*22)*Math.PI/180,s=Math.sin(an),k=Math.cos(an),cp=Math.cos(phi[i]),sp=Math.sin(phi[i]);
    return[a*k+s*(px*cp+qx*sp),b*k+s*(py*cp+qy*sp),c*k+s*(pz*cp+qz*sp)]};
  // the species' own framework: how far the trunk carries on as one stem, how many main boughs it bears, how steeply they leave it low down
  // and high up, whether they come in yearly tiers, and which way they bend. Everything finer grows from it by competition for light.
  function frame(f){const R=rng(p.seed+71),Ht=p.height,top=Math.min(.97,f.trunk)*Ht,L1=L*1.0,rad=Math.PI/180;
    const run=(from,d,len,opt)=>{let pr=from,[a,b,c]=d,s=0,k=0;const out=[];while(s<len&&n<MAX-50){const q=s/len,wob=opt.wob;a+=(R()-.5)*wob;b+=(R()-.5)*wob*.7+opt.bend*(L1/len)*(opt.late?q*2:1);c+=(R()-.5)*wob;const g=Math.hypot(a,b,c)||1;a/=g;b/=g;c/=g;const x=X[pr]+a*L1,y=Y[pr]+b*L1,z=Z[pr]+c*L1;if(k>(f.tier?3:1)&&(far(x,y,z)>opt.lim||y<Math.min(.5,Ht*.06)))break;const i=add(pr,x,y,z,a,b,c,R()*6.28,0);if(opt.lat&&k===0)lat[pr]=i;else mainC[pr]=i;pr=i;out.push(i);s+=L1;k++}return out};
    // trunk: stations where boughs leave are worked out first, so that a tier can sit close together
    const lo=Math.max(p.clear,f.n?Ht*.012:0),hs=[];if(f.tier){const gap=Math.max(f.tier,Ht/46);for(let y=lo;y<top;y+=gap*(.85+R()*.3))for(let k=0,m=Math.max(3,Math.round(f.n*Math.min(1,1.7*(1-y/Ht)+.15)));k<m;k++)hs.push([y+k*.035*Math.min(1,Ht/8),k])}else for(let i=0;i<f.n;i++)hs.push([lo+(Math.max(top,lo+L1*f.n*.35)-lo)*Math.pow((i+.15+R()*.6)/f.n,f.low||1),i]);hs.sort((a,b)=>a[0]-b[0]);
    let pr=0,h=0,x=0,z=0,w=[0,0];const st=[];const to=y=>{while(y-h>1e-3){const d=Math.min(L1,y-h);w[0]=w[0]*.86+(R()-.5)*f.sway;w[1]=w[1]*.86+(R()-.5)*f.sway;x+=w[0]*d;z+=w[1]*d;h+=d;const g=Math.hypot(w[0],1,w[1]),i=add(pr,x,h,z,w[0]/g,1/g,w[1]/g,R()*6.28,0);mainC[pr]=i;pr=i}};
    for(const e of hs){to(Math.max(h+.02,e[0]));st.push([pr,e[1],h])}to(Math.max(top,h+L1));let az=R()*360;
    for(const[i,k,y]of st){if(lat[i]!==-1)continue;const u=Math.min(1,Math.max(0,(y-lo)/Math.max(.01,Ht-lo)));if(f.tier){if(k===0)az+=36+R()*40;az+=360/f.n*(.85+R()*.3)}else az+=137.5+(R()-.5)*70;
      const an=(f.a0+(f.a1-f.a0)*u+(R()-.5)*(f.tier?8:18))*rad,A=az*rad,s=Math.sin(an),d=[s*Math.sin(A),Math.cos(an),s*Math.cos(A)];const lim=f.reach||.8,b=run(i,d,Ht,{wob:f.wob,bend:f.bend,late:f.late,lim:lim*(.8+R()*.25),lat:1});
      // side boughs: left and right of the main bough, in its own plane where the species spreads its branches flat
      const m=b.length,cnt=Math.min(Math.round(f.sub*Math.min(1.6,m*L1/Math.max(1,Ht*.25))),Math.floor(m/2));for(let q=0;q<cnt;q++){const j=b[Math.min(m-2,Math.floor(m*(.22+.7*(q+R()*.6)/cnt)))];if(j===undefined||lat[j]!==-1)continue;const a=dx[j],e=dy[j],c=dz[j],g=Math.hypot(a,c)||1,side=(q%2?1:-1),t=(f.sa||48)*rad*(.85+R()*.3),ph=f.plane?0:(R()-.5)*1.5,sx=c/g*side,sz=-a/g*side,D=[a*Math.cos(t)+Math.sin(t)*sx*Math.cos(ph),e*Math.cos(t)+Math.sin(t)*Math.abs(Math.sin(ph))+(f.plane?0:.12),c*Math.cos(t)+Math.sin(t)*sz*Math.cos(ph)];run(j,D,(m-b.indexOf(j))*L1*.75,{wob:f.wob,bend:f.bend*.7,late:f.late,lim:lim*.98,lat:1})}}
    framed=n;for(let i=0;i<n;i++)born[i]=2}
  const div=turnOf(p.arr);
  const shoot=(from,d,v,isLat,t)=>{let m=Math.min(p.maxFlush,Math.floor(v));const len=L*Math.min(1.25,v/m);let pr=from,[a,b,c]=d;
    for(let s=0;s<m&&n<Math.min(MAX-2,p.maxNodes);s++){const x=X[pr],y=Y[pr],z=Z[pr];let gx=0,gy=0,gz=0;const stem=!isLat&&y<p.clear&&p.clear>.6;
      for(let i=-1;i<=1;i++)for(let j=-1;j<=1;j++)for(let k=-1;k<=1;k++){if(!i&&!j&&!k)continue;const w=sh(x+ox+i*cell*2,y+j*cell*2,z+oz+k*cell*2);gx-=i*w;gy-=j*w;gz-=k*w}
      let g=Math.hypot(gx,gy,gz)||1;const j=stem?p.gnarl*.25:p.gnarl;if(hb){const[hc,h]=band(y+len*2),e=Math.hypot(x-hc,z)/h;if(e>.7){a-=(x-hc)/h*.35*e;c-=z/h*.35*e}}
      const lk=p.light*(crowd?1.35:1);a+=lk*gx/g+(R()-.5)*j-ux*p.windExposure*.16;b+=lk*gy/g+p.tropism+(R()-.5)*j;c+=lk*gz/g+(R()-.5)*j-uz*p.windExposure*.16;
      if(p.arch&&isLat){const e=Math.hypot(x,z)||1,o=p.arch.out??.06;a+=x/e*o;c+=z/e*o;b-=o*.6}
      if(flat&&y>p.height*.62&&b>0)b*=1-flat*.7*(y/p.height-.62)/.38;
      g=Math.hypot(a,b,c)||1;a/=g;b/=g;c/=g;if(y+b*len<.35&&pr!==0&&b<0&&p.height>1.2){b=.05;g=Math.hypot(a,b,c);a/=g;b/=g;c/=g}
      const q=add(pr,x+a*len,y+b*len,z+c*len,a,b,c,phi[pr]+div+(R()-.5)*.2,t);
      if(isLat&&s===0)lat[pr]=q;else mainC[pr]=q;pr=q}};
  function pipe(){const e=p.pipe,r0=Math.pow(p.twig/2,e);for(let i=0;i<n;i++)rad[i]=core[i];for(let i=n-1;i>=0;i--){if(mainC[i]<0&&lat[i]<0)rad[i]+=r0;const q=par[i];if(q>=0)rad[q]+=rad[i];rad[i]=Math.pow(rad[i],1/e)}}
  function dbh(){const at=Math.min(1.3,H*.15);let a=0;for(let i=1;i<n;i++){const q=par[i];if(Y[q]<=at&&Y[i]>at)a+=rad[i]*rad[i]}return 2*Math.sqrt(a)}
  function step(t0){const t=t0-(p.start||0);if(t<1)return true;if(p.stop&&t>p.stop)return false;T=t;
    // 1. light reaching each bud, accumulated towards the base
    for(let i=0;i<n;i++){const q=light(X[i]+ox,Y[i],Z[i]+oz)*(mp?.12+.88*seen(X[i],Y[i]):1);qT[i]=mainC[i]===-1?q:0;qL[i]=lat[i]===-1&&i>0?q*(t-born[i]<=p.budLife?1:0):0;cnt[i]=1}
    for(let i=n-1;i>=0;i--){Q[i]=qT[i]+qL[i];if(mainC[i]>=0){Q[i]+=Q[mainC[i]];qT[i]=Q[mainC[i]];cnt[i]+=cnt[mainC[i]]}if(lat[i]>=0){Q[i]+=Q[lat[i]];qL[i]=Q[lat[i]];cnt[i]+=cnt[lat[i]]}}
    // 2. resource back up to the buds (extended Borchert-Honda)
    V[0]=p.vigour*Q[0];const n0=n,lam=p.apical;
    for(let i=0;i<n0;i++){const v=V[i],den=lam*qT[i]+(1-lam)*qL[i];const vm=den>0?v*lam*qT[i]/den:0,vl=den>0?v-vm:0;
      if(mainC[i]>=0)V[mainC[i]]=vm;if(lat[i]>=0)V[lat[i]]=vl;
      if(mainC[i]!==-1&&lat[i]!==-1)continue;const room=far(X[i],Y[i],Z[i])<.985&&(!mp||Y[i]<p.height*.12||seen(X[i],Y[i])>.04||R()<.25);
      if(mainC[i]===-1&&vm>=1&&room)shoot(i,[dx[i],dy[i],dz[i]],vm,false,t);
      if(lat[i]===-1&&i>0&&vl>=1&&room&&Y[i]>=p.clear)shoot(i,latDir(i),vl,true,t)}
    // 3. shed branches that cost more than they earn
    const dead=new Uint8Array(n);let nd=0;
    for(let i=0;i<n0;i++){const c=lat[i];if(c>=0&&c<n0&&t-born[c]>4&&(!framed||t>9)&&!(framed&&born[c]===2&&(p.arch.keep!==0||Y[c]>p.height*.6))&&Q[c]/cnt[c]<p.shed)dead[c]=1}
    for(let i=1;i<n;i++){if(dead[par[i]])dead[i]=1;nd+=dead[i]}
    if(nd){for(let i=1;i<n;i++)if(dead[i]&&!dead[par[i]])core[par[i]]+=p.heart*Math.pow(rad[i],p.pipe); // disused pipes stay behind as heartwood
      const map=new Int32Array(n);let m=0;for(let i=0;i<n;i++){if(dead[i]){shade(X[i]+ox,Y[i],Z[i]+oz,-A);map[i]=-2}else map[i]=m++}
      for(let i=0;i<n;i++){if(dead[i])continue;const j=map[i];par[j]=par[i]<0?-1:map[par[i]];const mc=mainC[i],lc=lat[i];mainC[j]=mc>=0?map[mc]:mc;lat[j]=lc>=0?map[lc]:lc;for(const F of[X,Y,Z,dx,dy,dz,phi,born,core])F[j]=F[i]}n=m}
    let h=0;for(let i=0;i<n;i++)if(Y[i]>h)h=Y[i];stall=h>H+.01?0:stall+1;H=h;pipe();hist.push({t,H,D:dbh(),n});
    if(H>=p.height*(hb?.93:.97-.3*p.windExposure)){if(extra--<=0)return false}
    return stall<=(crowd?40:25)}
  const done=()=>{const s=F=>F.slice(0,n),lt=new Float32Array(n);for(let i=0;i<n;i++)lt[i]=Math.min(1,Math.max(0,1-(sh(X[i]+ox,Y[i],Z[i]+oz)-A)*.28));return{n,cycles:T,par:s(par),mainC:s(mainC),lat:s(lat),X:s(X),Y:s(Y),Z:s(Z),rad:s(rad),light:lt,born:s(born),hist}};
  return{step,done}}
// allometry and dimensions measured off the finished tree, not read back from the sliders
export function measure(T){
  let H=0,x0=0,z0=0;for(let i=0;i<T.n;i++)H=Math.max(H,T.Y[i]);x0=T.X[0];z0=T.Z[0];
  let w=0;for(let a=0;a<18;a++){const c=Math.cos(a*Math.PI/18),s=Math.sin(a*Math.PI/18);let lo=1e9,hi=-1e9;for(let i=0;i<T.n;i++){const v=T.X[i]*c+T.Z[i]*s;if(v<lo)lo=v;if(v>hi)hi=v}w+=hi-lo}
  w/=18;if(T.over){H+=T.over*.8;w+=2*T.over}const at=Math.min(1.3,H*.15);let a=0,stems=0,rm=0;for(let i=1;i<T.n;i++){const q=T.par[i];if(q>=0&&T.Y[q]<=at&&T.Y[i]>at)rm=Math.max(rm,T.rad[i])}for(let i=1;i<T.n;i++){const q=T.par[i];if(q>=0&&T.Y[q]<=at&&T.Y[i]>at&&T.rad[i]>Math.min(.03,H*.004,rm*.4)){a+=T.rad[i]**2;stems++}}
  const D=2*Math.sqrt(a);let fork=H,i=0;while(i>=0){const m=T.mainC[i],l=T.lat[i];if(m>=0&&l>=0&&Math.min(T.rad[m],T.rad[l])>.45*Math.max(T.rad[m],T.rad[l])){fork=T.Y[i];break}i=(l>=0&&(m<0||T.rad[l]>T.rad[m]))?l:m}
  let sx=0,sy=0,sxx=0,sxy=0,k=0;for(const h of T.hist||[])if(h.D>.03&&h.H<H*.97){const x=Math.log(h.D),y=Math.log(h.H);sx+=x;sy+=y;sxx+=x*x;sxy+=x*y;k++}
  const slope=k>4?(k*sxy-sx*sy)/(k*sxx-sx*sx):NaN;
  return{H,W:w,D,stems,fork,slope,safety:80.5*Math.pow(D,2/3)/H,area:Math.PI*w*w/4};
}
