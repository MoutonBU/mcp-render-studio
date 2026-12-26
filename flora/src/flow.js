// The wood of a crown, found from the leaves inwards. Every shoot sends its sap back along the shortest way to the stem; ways that run close together
// join, the thin one bending to the thick one, and so twigs become branches and branches become limbs. (After the particle flows of Rodkaew 2003 and
// Neubert, Franken and Deussen 2007.) What comes out is what a bare winter tree shows: limbs that fan out from the fork, and side branches that
// point outwards, never a row of upright shoots on a level limb.
import{field}from'./noise.js';
const cl=(x,a,b)=>x<a?a:x>b?b:x,hyp=Math.hypot,RAD=Math.PI/180;
export function flowGrow({R,trunk,H,Rm,y0,lowY,cfg,want},px,py,pz,M,S,free){
  const T=trunk.length,Hc=H-y0,kid=new Uint8Array(T);for(let i=1;i<T;i++)if(trunk[i].p>=0)kid[trunk[i].p]++;const tops=[];for(let i=0;i<T;i++)if(!kid[i]&&!trunk[i].stem)tops.push(i);
  const chains=tops.map(tj=>{const ch=[];let q=tj;while(q>0&&trunk[q].y>=lowY&&!trunk[q].stem){ch.unshift(q);q=trunk[q].p}if(!ch.length)ch.push(tj);return ch});
  const angA=cfg.ang||[cfg.a0,(cfg.a0+cfg.a1)/2,cfg.a1],ang=u=>{u=cl(u,0,1);return(u<.5?angA[0]+(angA[1]-angA[0])*u*2:angA[1]+(angA[2]-angA[1])*(u*2-1))*RAD};
  // ---- where each way reaches the stem: as much lower as its angle asks
  const NN=M*22+4000,X=new Float32Array(NN),Y=new Float32Array(NN),Z=new Float32Array(NN),W=new Float32Array(NN),c0=new Int32Array(NN).fill(-1),c1=new Int32Array(NN).fill(-1),wi=new Float32Array(NN),ln=new Float32Array(NN),done=new Int32Array(NN).fill(-1);let n=0;
  const ax=new Float32Array(NN),ay=new Float32Array(NN),az=new Float32Array(NN),dx=new Float32Array(NN),dy=new Float32Array(NN),dz=new Float32Array(NN),at=new Int32Array(NN);
  const stemOf=(x,y,z)=>{let b=0,bd=1e9;if(chains.length>1)chains.forEach((ch,k)=>{const t=trunk[ch.at(-1)],w=1+.9*Math.max(0,y/Math.max(.01,t.y)-1),d=hyp(x-t.x*w,z-t.z*w);if(d<bd){bd=d;b=k}});return b};
  const jit=cfg.fjit??.10,aim=(i,x,y,z)=>{const ch=chains[at[i]],t=trunk[ch.at(-1)],r=hyp(x-t.x,z-t.z),ya=y-r/Math.tan(cl(ang((y-y0)/Hc),.2,1.75))+wi[i]*Hc*jit;let k=ch.length-1;while(k>0&&trunk[ch[k]].y>ya)k--;return ch[k]};
  const live=[];for(let i=0;i<M;i++){X[n]=px[i];Y[n]=py[i];Z[n]=pz[i];W[n]=1;at[n]=stemOf(px[i],py[i],pz[i]);wi[n]=R()-.5;live.push(n++)}
  const tc=cfg.tip||[39,23,14],tw=cfg.tipw??1;
  const tgt=new Int32Array(NN);for(const i of live)tgt[i]=aim(i,X[i],Y[i],Z[i]);
  const left=i=>{const t=trunk[tgt[i]];return hyp(X[i]-t.x,Y[i]-t.y,Z[i]-t.z)};for(const i of live){const t=trunk[tgt[i]],gx=X[i]-t.x,gz=Z[i]-t.z,r=hyp(gx,gz)||1,u=cl((Y[i]-y0)/Hc,0,1),te=((u<.5?tc[0]+(tc[1]-tc[0])*u*2:tc[1]+(tc[2]-tc[1])*(u*2-1))+(R()+R()-1)*30)*RAD;dx[i]=-gx/r*Math.sin(te)*tw;dy[i]=-Math.cos(te)*tw;dz[i]=-gz/r*Math.sin(te)*tw}
  let far=0;for(const i of live)far=Math.max(far,left(i));
  const cln=Math.pow(cfg.clean??1,1.3),h=(cfg.fh??.5)*S/Math.cbrt(want)*1.0,m0=Math.cbrt(Rm*Rm*Hc*3/M),f0=R()*90,kSp=(cfg.fsp??2)*cln,pull=cfg.fpull??4,iner=cfg.finer??.8,home=cfg.fhome??.7;
  // how far apart the ways should lie at this distance from the stem: twigs lie close, limbs far apart
  const lay=cfg.lay||0,lim=(cfg.flim??cl(4.6-.52*(cfg.main??4),1.1,4))*cln,gapAt=(s,t)=>m0*.75+Math.min(kSp*t,lim*s);
  let act=live.slice(),F=far;const LI=new Int32Array(NN),CK=new Int32Array(NN),SI=new Int32Array(NN),SX=new Float32Array(NN),SY=new Float32Array(NN),SZ=new Float32Array(NN),SW=new Float32Array(NN);
  for(let step=0;step<400&&act.length&&n<NN-4;step++){F-=h;const s0=F;act=act.filter(i=>done[i]<0);if(!act.length)break;
    // those whose turn it is
    const go=[],L=new Map();for(const i of act){const l=left(i);if(l>F-h*.5)go.push(i);L.set(i,l)}
    const g=Math.max(h*1.5,gapAt(Math.max(0,s0),far-s0));/* the ways of this round, sorted into boxes as wide as the widest gap */let m=0,x0=1e9,y1=1e9,z0=1e9,xm=-1e9,ym=-1e9,zm=-1e9;for(const i of act){if(L.get(i)<F-h*2.5)continue;LI[m++]=i;const x=X[i],y=Y[i],z=Z[i];if(x<x0)x0=x;if(x>xm)xm=x;if(y<y1)y1=y;if(y>ym)ym=y;if(z<z0)z0=z;if(z>zm)zm=z}
    const gx=Math.max(1,Math.min(60,((xm-x0)/g|0)+1)),gy=Math.max(1,Math.min(60,((ym-y1)/g|0)+1)),gz=Math.max(1,Math.min(60,((zm-z0)/g|0)+1)),cx=x=>Math.max(0,Math.min(gx-1,(x-x0)/g|0)),cy=y=>Math.max(0,Math.min(gy-1,(y-y1)/g|0)),cz=z=>Math.max(0,Math.min(gz-1,(z-z0)/g|0)),st=new Int32Array(gx*gy*gz+1);for(let e=0;e<m;e++){const i=LI[e],k=cx(X[i])+gx*(cy(Y[i])+gy*cz(Z[i]));CK[e]=k;st[k+1]++}for(let k=0;k<gx*gy*gz;k++)st[k+1]+=st[k];const fp=st.slice(0,-1);for(let e=0;e<m;e++){const i=LI[e],q=fp[CK[e]]++;SI[q]=i;SX[q]=X[i];SY[q]=Y[i];SZ[q]=Z[i];SW[q]=1/(1+(cfg.fw??.35)*cln*Math.log2(1+W[i]))}
    const ly=1+3*lay,near=(i,rad)=>{let b=-1,bd=1e9;const xi=X[i],yi=Y[i],zi=Z[i],r2=rad*rad,ai=at[i],kx=cx(xi),ky=cy(yi),kz=cz(zi);for(let c=Math.max(0,kz-1);c<=kz+1&&c<gz;c++)for(let d=Math.max(0,ky-1);d<=ky+1&&d<gy;d++){const o=gx*(d+gy*c),e0=st[o+Math.max(0,kx-1)],e1=st[o+Math.min(gx-1,kx+1)+1];for(let q=e0;q<e1;q++){const dx=SX[q]-xi,dy=SY[q]-yi,dz=SZ[q]-zi,D2=dx*dx+dy*dy+dz*dz;if(D2>=r2)continue;const e=lay?dx*dx+dy*dy*ly*ly+dz*dz:D2,w=/* the way to a thick neighbour counts as shorter */e*SW[q]*SW[q];if(w<bd){const j=SI[q];if(j!==i&&done[j]<0&&at[j]===ai){bd=w;b=j}}}}return b};
    for(const i of go){if(done[i]>=0)continue;const l=L.get(i),t=trunk[tgt[i]],gap=Math.min(g,gapAt(l,ln[i]));
      if(l<h*1.35){done[i]=-2-tgt[i];continue}
      let vx=(t.x-X[i])/l,vy=(t.y-Y[i])/l,vz=(t.z-Z[i])/l;const j=near(i,gap);
      let ux=vx*home+dx[i]*iner,uy=vy*home+dy[i]*iner,uz=vz*home+dz[i]*iner;
      if(j>=0&&l>h*2.5){const D=hyp(X[j]-X[i],Y[j]-Y[i],Z[j]-Z[i])||1e-6,w=pull*(.35+.65*cl(1-D/gap,0,1))*2*Math.pow(W[j],.7)/(Math.pow(W[j],.7)+Math.pow(W[i],.7));
        // it runs to where the neighbour will be, not to where it is
        const e=D*.6,qx=X[j]+vx*e-X[i],qy=Y[j]+vy*e-Y[i],qz=Z[j]+vz*e-Z[i],Q=hyp(qx,qy,qz)||1;ux+=qx/Q*w;uy+=qy/Q*w;uz+=qz/Q*w;
        if(D<h*.95){// they join
          const a=W[i]/(W[i]+W[j]),k=n++;X[k]=X[i]*a+X[j]*(1-a)+vx*h*.6;Y[k]=Y[i]*a+Y[j]*(1-a)+vy*h*.6;Z[k]=Z[i]*a+Z[j]*(1-a)+vz*h*.6;W[k]=W[i]+W[j];ln[k]=Math.max(ln[i],ln[j])+h*.6;c0[k]=W[i]>=W[j]?i:j;c1[k]=W[i]>=W[j]?j:i;done[i]=done[j]=k;at[k]=at[i];wi[k]=W[i]>W[j]?wi[i]:wi[j];const b=c0[k];dx[k]=dx[b];dy[k]=dy[b];dz[k]=dz[b];tgt[k]=trunk[tgt[i]].y<trunk[tgt[j]].y&&W[i]>W[j]?tgt[i]:tgt[b];act.push(k);continue}}
      if(lay>0){/* flat sprays: a shoot runs level through its layer before it goes down to the limb */const k=lay*.9*cl(1-ln[i]/(S*.42),0,1);uy*=1-k}if(Y[i]<H*.07&&l>h*2.5&&Y[i]-t.y<l*.22)uy+=.9;/* a low branch arches over the ground, it does not lie on it */let U=hyp(ux,uy,uz)||1;ux/=U;uy/=U;uz/=U;{/* wood bends slowly: no way turns by more than some degrees in one step, less as it gets thicker */const c=ux*dx[i]+uy*dy[i]+uz*dz[i],G=hyp(dx[i],dy[i],dz[i]);if(G>.5&&ln[i]>h&&l>h*7){const mx=(cfg.fturn??34)*(1-(.18+.36*Math.min(1,lay))*cl(ln[i]/(S*.35),0,1))*RAD/(1+.10*Math.log2(W[i])),a=Math.acos(cl(c/G,-1,1));if(a>mx){const k=Math.sin(a-mx)/Math.sin(a),q=Math.sin(mx)/Math.sin(a);ux=dx[i]/G*k+ux*q;uy=dy[i]/G*k+uy*q;uz=dz[i]/G*k+uz*q;U=hyp(ux,uy,uz)||1;ux/=U;uy/=U;uz/=U}}/* and it always comes nearer to the stem */const b=ux*vx+uy*vy+uz*vz,lo=l<h*7?.6:.3;if(b<lo){const k=(lo-b)*1.4;ux+=vx*k;uy+=vy*k;uz+=vz*k;U=hyp(ux,uy,uz)||1;ux/=U;uy/=U;uz/=U}}const st=Math.min(h,l);const k=n++;X[k]=X[i]+ux*st;Y[k]=Y[i]+uy*st;Z[k]=Z[i]+uz*st;W[k]=W[i];ln[k]=ln[i]+st;c0[k]=i;done[i]=k;at[k]=at[i];wi[k]=wi[i];dx[k]=ux;dy[k]=uy;dz[k]=uz;tgt[k]=tgt[i];act.push(k)}
  }
  for(const i of act)if(done[i]<0)done[i]=-2-tgt[i];
  // ---- from the stem outwards again
  const out=[],nk=new Uint8Array(T);for(let i=1;i<T;i++)if(trunk[i].p>=0)nk[trunk[i].p]++;const roots=[];for(let i=0;i<n;i++)if(done[i]<-1)roots.push(i);roots.sort((a,b)=>W[b]-W[a]);
  // long bare stretches need fewer points than twigs
  const skip=q=>{let k=0;const m=ln[q]>h*14?2:ln[q]>h*3.2?1:0;while(k<m&&q>=0&&c1[q]<0&&c0[q]>=0&&c1[c0[q]]<0&&c0[c0[q]]>=0){q=c0[q];k++}return q};
  const id=new Int32Array(n).fill(-1);const st=[];const put=(p,i,o)=>{out.push({p,x:X[i],y:Y[i],z:Z[i],o:Math.min(9,o),age:0,stub:0,d:0,k:0,w:W[i]});id[i]=T+out.length-1;st.push(i)};
  for(const r of roots){let t=-2-done[r];const ch=chains[at[r]];let k=ch.indexOf(t);if(nk[t]>=2){let b=-1;for(let e=1;e<ch.length;e++){if(k-e>=0&&nk[ch[k-e]]<2){b=ch[k-e];break}if(k+e<ch.length&&nk[ch[k+e]]<2){b=ch[k+e];break}}if(b<0)continue;t=b}nk[t]++;put(t,r,1)}
  while(st.length){const i=st.pop(),o=out[id[i]-T].o;if(c0[i]>=0)put(id[i],skip(c0[i]),o);if(c1[i]>=0){const c=c1[i];if(cfg.storm&&W[c]>M*.006&&W[c]<M*.2&&R()<cfg.storm*.4){/* a storm takes whole limbs and leaves a splintered stub */let q=c,L=0;while(c0[q]>=0){q=c0[q];L++}L=Math.max(2,Math.round(L*(.1+.28*R())));let p=id[i];q=c;for(let e=0;e<L&&q>=0;e++){out.push({p,x:X[q],y:Y[q],z:Z[q],o:Math.min(9,o+1),age:0,stub:e===L-1?1:0,d:0,k:0,w:W[c]*.5});p=T+out.length-1;q=c0[q]}}else put(id[i],c,o+1)}}
  // no sharp corners in old wood
  {const kid=new Int32Array(out.length).fill(-1);out.forEach((e,i)=>{if(e.p>=T){const k=e.p-T;if(kid[k]<0||out[kid[k]].w<e.w)kid[k]=i}});for(let t=0;t<(cfg.fsm??6);t++)out.forEach((e,i)=>{const c=kid[i];if(c<0||e.stub)return;const p=e.p<T?trunk[e.p]:out[e.p-T],q=out[c],k=.5*cl(.3+Math.log2(e.w+1)/6,0,1);e.x+=((p.x+q.x)/2-e.x)*k;e.y+=((p.y+q.y)/2-e.y)*k;e.z+=((p.z+q.z)/2-e.z)*k})}
  // distance from the ground, and the crookedness of real wood: slow waves on limbs, quick small ones on twigs
  const P=i=>i<T?trunk[i]:out[i-T];for(const e of out){const p=P(e.p);e.d=(p.d||0)+hyp(e.x-p.x,e.y-p.y,e.z-p.z)}
  const wb=cfg.fwob??1,kk=(cfg.kink??.25);for(const e of out){const t=cl(e.d/(S*1.2),0,1)*cl(1-1/(1+e.w*.7),0,1),a=S*.055*wb*(.4+kk*2)*t,fr=2.6/S,b=S*.022*wb*(.4+kk*2)*cl(e.d/(S*.5),0,1),f2=8.5/S;e.x+=a*(field(e.x*fr+f0,e.y*fr,e.z*fr)-.5)*2+b*(field(e.x*f2+f0,e.y*f2+7,e.z*f2)-.5)*2;e.y+=a*(field(e.x*fr+31,e.y*fr+f0,e.z*fr)-.5)*1.6+b*(field(e.x*f2+3,e.y*f2+f0,e.z*f2)-.5)*2;e.z+=a*(field(e.x*fr,e.y*fr+57,e.z*fr+f0)-.5)*2+b*(field(e.x*f2,e.y*f2+13,e.z*f2+f0)-.5)*2}
  // dead snags on the older wood
  if(cfg.snag!==0){const m=out.length;for(let i=0;i<m;i++){const e=out[i];if(e.w<M*.006||e.w>M*.3||e.stub||R()>(cfg.snag??.05)*.35)continue;let c=0;for(let k=0;k<m;k++)if(out[k].p===i+T)c++;if(c>1)continue;let q=i+T,{x,y,z}=e,D=[R()-.5,R()*.5-.1,R()-.5];const g=hyp(...D)||1;D=D.map(v=>v/g);const L=1+Math.floor(R()*2.6);for(let s=0;s<L;s++){D=D.map(v=>v+(R()-.5)*.5);x+=D[0]*h;y+=D[1]*h;z+=D[2]*h;out.push({p:q,x,y,z,o:Math.min(9,e.o+1),age:0,stub:1,d:e.d+(s+1)*h,k:0,w:1});q=T+out.length-1}}}
  // where a tree weeps, its thin wood gives way first: every shoot arches over, and all that it carries goes with it
  if(cfg.wilt>0){const nx=new Float32Array(out.length*3),dr=new Float32Array(out.length*3);for(let i=0;i<out.length;i++){const e=out[i],p=P(e.p),q=e.p>=T?e.p-T:-1,bx=q<0?p.x:nx[q*3],by=q<0?p.y:nx[q*3+1],bz=q<0?p.z:nx[q*3+2],x=e.x-p.x,y=e.y-p.y,z=e.z-p.z,L=hyp(x,y,z)||1e-6,soft=1/(1+e.w*.22),o=q<0?0:dr[q*3],a=Math.min(1.9,(o||0)+cfg.wilt*soft*.9*L/(S*.06)*.35),h=hyp(x,z)||1e-6;let el=Math.asin(cl(y/L,-1,1))-a*(.35+.65*soft);el=Math.max(-1.45,el);const k=Math.cos(el)*L/h;nx[i*3]=bx+x*k;nx[i*3+1]=by+Math.sin(el)*L;nx[i*3+2]=bz+z*k;dr[i*3]=a}for(let i=0;i<out.length;i++){out[i].x=nx[i*3];out[i].y=Math.max(H*.02,nx[i*3+1]);out[i].z=nx[i*3+2]}}
  const ord=out.map((_,i)=>i).sort((a,b)=>out[a].d-out[b].d||a-b),to=new Int32Array(out.length);ord.forEach((k,i)=>to[k]=i);const res=ord.map(k=>out[k]);for(const e of res)if(e.p>=T)e.p=T+to[e.p-T];res.free=free;return res}
