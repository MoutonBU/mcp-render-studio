// A tree that shapes itself: year after year every living bud is given wood according to the light that reaches it, and what stays in the
// dark dies and falls (after Palubicki et al. 2009, "Self-organizing tree models"). New shoots break near the end of last year's shoot, so limbs
// run long and clean and fork at their ends, and the leaves end up where they are on a real tree: out at the light, on the youngest wood.
// The outline of the species is only where growth fades out, limb by limb, each limb a little short of it or past it.
import{field}from'./noise.js';
const RAD=Math.PI/180,G=2.39996,cl=(x,a,b)=>x<a?a:x>b?b:x,hyp=Math.hypot;
export function selfGrow({R,trunk,H,Rm,y0,lowY,edge,cen,top,want,cfg,blocked}){
  const Hc=H-y0,m0=Math.cbrt(2.1*Rm*Rm*Hc/want)*(cfg.step||.62),MX=Math.max(6000,want*7|0);
  const x=new Float32Array(MX),y=new Float32Array(MX),z=new Float32Array(MX),a=new Float32Array(MX),b=new Float32Array(MX),c=new Float32Array(MX),par=new Int32Array(MX),km=new Int32Array(MX).fill(-1),kl=new Int32Array(MX).fill(-1),yr=new Int16Array(MX),ord=new Uint8Array(MX),dead=new Uint8Array(MX),bud=new Float32Array(MX),tip=new Uint8Array(MX),az=new Float32Array(MX),reach=new Float32Array(MX).fill(1),Q=new Float32Array(MX),E=new Float32Array(MX),V=new Float32Array(MX),N=new Int32Array(MX),TL=new Float32Array(MX),stub=new Uint8Array(MX);
  let n=0;const put=(q,X,Y,Z,A,B,C,t,o)=>{const i=n++;par[i]=q;x[i]=X;y[i]=Y;z[i]=Z;a[i]=A;b[i]=B;c[i]=C;yr[i]=t;ord[i]=o;return i};
  const T=trunk.length;for(let i=0;i<T;i++){const o=trunk[i];put(o.p,o.x,o.y,o.z,o.a,o.b,o.c,0,0);if(o.p>=0)km[o.p]<0?km[o.p]=i:kl[o.p]=i;az[i]=i*G+R();bud[i]=o.y>=lowY&&!o.stem?(cfg.lead?.9:(cl((o.y-lowY)/Math.max(.01,top-lowY),0,1)**2*.9+.05)*(R()<(cfg.keep??.55)?1:0)):0;reach[i]=1.02}
  for(let i=0;i<T;i++)if(km[i]<0&&!trunk[i].stem)tip[i]=1;
  // how far the outline is from the middle of the crown in every direction
  const yc=y0+Hc*.30,NE=26,NA=36,far=new Float32Array((NE+1)*NA),big=hyp(Rm*1.3,Hc),isIn=(X,Y,Z)=>{if(Y>=H||Y<y0*.8)return 0;return hyp(X,Z)<=edge(Y,Math.atan2(X,Z))};
  for(let e=0;e<=NE;e++)for(let k=0;k<NA;k++){const el=(e/NE-.5)*Math.PI,A=k/NA*6.28319,h=Math.cos(el),d=[Math.sin(A)*h,Math.sin(el),Math.cos(A)*h];let lo=0,hi=big;for(let s=0;s<9;s++){const m=(lo+hi)/2;isIn(d[0]*m,yc+d[1]*m,d[2]*m)?lo=m:hi=m}far[e*NA+k]=Math.max(lo,Rm*.05)*(cfg.fit??1)}
  const ratio=(X,Y,Z)=>{const cx=cen(Math.min(Y,H*.999)),u=X-cx,v=Y-yc,g=hyp(u,v,Z)||1e-6,e=cl((Math.asin(cl(v/g,-1,1))/Math.PI+.5)*NE,0,NE-.001),k=((Math.atan2(u,Z)/6.28319+1)%1)*NA,i=e|0,j=k|0,fe=e-i,fk=k-j,j1=(j+1)%NA;return g/((far[i*NA+j]*(1-fk)+far[i*NA+j1]*fk)*(1-fe)+(far[(i+1)*NA+j]*(1-fk)+far[(i+1)*NA+j1]*fk)*fe)};
  // daylight: comes from the whole sky, sinks down through the leaves layer by layer and spreads sideways
  const vx=m0*1.6,bx=Rm*1.7+vx*3,NX=Math.ceil(bx*2/vx)+1,NY=Math.ceil(H*1.5/vx)+3,NN=NX*NX,Dn=new Float32Array(NN*NY),L=new Float32Array(NN*NY).fill(1),at=(X,Y,Z)=>{const i=((X+bx)/vx)|0,j=(Y/vx)|0,k=((Z+bx)/vx)|0;return i<1||j<1||k<1||i>=NX-1||k>=NX-1||j>=NY-1?-1:(j*NX+k)*NX+i};
  // some parts of the crown run ahead of others: the outline is lobed, never clipped
  const f0=R()*90,W0=cfg.wild??1,lobe=i=>{const u=x[i],v=y[i]-yc,w=z[i],g=hyp(u,v,w)||1;return cl(1+v/g*.6,.78,1)*(1.03+.31*(1-W0)+.62*W0*field(u/g*2.3+f0,v/g*2.3,w/g*2.3+f0)*(.6+.8*field(u/g*7+f0,v/g*7+9,w/g*7)))};
  const lam=cfg.lam??.52,nMax=cfg.shoot||7,young=cfg.young||2,cyc=cfg.years||24,ke=(cfg.dark||1)*.5*m0*m0/(vx*vx)*(cfg.leafArea||1.6);
  const ws=cfg.side??.4,Ls=new Float32Array(L.length),Lt=new Float32Array(L.length);let live=0,t=1;const sky=()=>{Dn.fill(0);live=0;for(let i=T;i<n;i++)if(!dead[i]){if(stub[i])continue;live++;if(t-yr[i]<=young||km[i]<0&&kl[i]<0){const o=at(x[i],y[i],z[i]);if(o>=0)Dn[o]+=1}}
    for(let j=NY-2;j>=0;j--)for(let k=1;k<NX-1;k++){let o=(j*NX+k)*NX+1;for(let i=1;i<NX-1;i++,o++){const u=o+NN,s=.28*L[u]+.13*(L[u-1]+L[u+1]+L[u-NX]+L[u+NX])+.05*(L[u-1-NX]+L[u+1-NX]+L[u-1+NX]+L[u+1+NX]);L[o]=Dn[o]?s*Math.exp(-ke*Dn[o]):s}}
    // and from low in the sky on every side
    if(ws>0){for(let o=0;o<L.length;o++)Ls[o]=0;for(const[st,cr,cnS]of[[1,NX,0],[-1,NX,0],[NX,1,1],[-NX,1,1]]){Lt.fill(1);for(let k=1;k<NX-1;k++){const u0=st>0?k:NX-1-k;for(let j=1;j<NY-1;j++)for(let i=1;i<NX-1;i++){const o=cnS?(j*NX+u0)*NX+i:(j*NX+i)*NX+u0,u=o-st,s=.10*Lt[u]+.40*Lt[u+NN]+.06*Lt[u-NN]+.22*(Lt[u-cr]+Lt[u+cr]);Lt[o]=Dn[o]?s*Math.exp(-ke*Dn[o]):s}}for(let o=0;o<L.length;o++)Ls[o]+=Lt[o]*.25}for(let o=0;o<L.length;o++)L[o]=L[o]*(1-ws)+Ls[o]*ws}};
  const light=(X,Y,Z)=>{const o=at(X,Y,Z);return o<0?.5:L[o]},pay=l=>Math.max(0,(l-(cfg.min??.06))/(1-(cfg.min??.06)));
  const lit=(i,X,Y,Z)=>{const r=ratio(X,Y,Z)/reach[i];return r>1.06?0:pay(light(X,Y,Z))*(r<.8?1:1-.82*cl((r-.8)/.26,0,1))};
  const dirOf=(i,ang,ph)=>{let ux=-c[i],uz=a[i],g=hyp(ux,uz);if(g<.05){ux=1;uz=0;g=1}ux/=g;uz/=g;const p=b[i]*uz,q=c[i]*ux-a[i]*uz,r=-b[i]*ux,s=Math.sin(ang),k=Math.cos(ang),cp=Math.cos(ph),sp=Math.sin(ph);return[a[i]*k+(ux*cp+p*sp)*s,b[i]*k+q*sp*s,c[i]*k+(uz*cp+r*sp)*s]};
  const shoot=(i,d,k,o,rc,lead)=>{let q=i,D=d,made=0;let ph=R()*6.283;const sg=R()<.5?1:-1,l0=m0*(.80+.30*R())*(o<=1?1.12:1),wb=(cfg.wob??.16)*(1+.35*Math.min(3,o)),et=lead?cfg.upLead??.10:o<=1?cfg.up1??.06:cfg.up2??.05;
    for(let s=0;s<k&&n<MX-2;s++){const e=at(x[q]+D[0]*l0,y[q]+D[1]*l0,z[q]+D[2]*l0);let gx=0,gy=0,gz=0;if(e>=NN&&e<L.length-NN){gx=L[e+1]-L[e-1];gy=L[e+NN]-L[e-NN];gz=L[e+NX]-L[e-NX]}const gl=hyp(gx,gy,gz),xi=gl>1e-4?(o<=1?cfg.seek1??.08:cfg.seek??.17)*Math.min(1,gl*3)/gl:0;
      const ox=x[q],oy=(y[q]-yc)*.8,oz=z[q],og=(cfg.out??.05)/(hyp(ox,oy,oz)||1);let A=D[0]+gx*xi+ox*og+(R()-.5)*wb,B=D[1]+gy*xi+oy*og+et+(R()-.5)*wb*.8,C=D[2]+gz*xi+oz*og+(R()-.5)*wb;const m=hyp(A,B,C)||1;A/=m;B/=m;C/=m;const X=x[q]+A*l0,Y=y[q]+B*l0,Z=z[q]+C*l0;
      if(Y<Math.min(lowY*.7,y[i]*.8)||ratio(X,Y,Z)>rc*1.05||e>=0&&L[e]<(cfg.min??.06)||blocked&&blocked(X,Y,Z)){tip[q]=0;break}
      const j=put(q,X,Y,Z,A,B,C,t,o);reach[j]=rc;ph+=G*sg;az[j]=ph;if(q===i)(lead===1&&km[i]<0||km[i]<0&&kl[i]>=0)?km[i]=j:kl[i]<0?kl[i]=j:km[i]=j;else km[q]=j;q=j;D=[A,B,C];made++}
    if(made){let j=q;for(let s=0;s<made;s++){bud[j]=(s===0?cfg.b0??.75:s===1?cfg.b1??.8:s===2?cfg.b2??.35:cfg.b3??.10)*(.6+.8*R());j=par[j]}tip[q]=1;if(o>0&&R()<(cfg.fork??.35)){tip[q]=0;bud[q]=1;az[q]=R()*6.283;if(made>1)bud[par[q]]=Math.max(bud[par[q]],.9)}}
    return made};
  for(;t<=cyc&&n<MX*.92;t++){sky();
    for(let i=n-1;i>=0;i--){Q[i]=0;N[i]=1;TL[i]=0}
    for(let i=n-1;i>=0;i--){if(dead[i]){N[i]=0;continue}let s=0;if(tip[i]&&km[i]<0)s+=TL[i]=lit(i,x[i]+a[i]*m0,y[i]+b[i]*m0,z[i]+c[i]*m0);if(bud[i]>0&&kl[i]<0&&(km[i]>=0||!tip[i]))s+=bud[i]*lit(i,x[i],y[i],z[i]);
      // leaves earn too, so a twig that has reached the outline stays alive
      const own=km[i]<0&&kl[i]<0?pay(light(x[i],y[i],z[i])):0;Q[i]+=s;E[i]=own+s*.5;if(km[i]>=0&&!dead[km[i]])E[i]+=E[km[i]];if(kl[i]>=0&&!dead[kl[i]])E[i]+=E[kl[i]];if(par[i]>=0){Q[par[i]]+=Q[i];N[par[i]]+=N[i]}}
    if(t>3&&live>want*.02)for(let i=T;i<n;i++){if(dead[i])continue;const p=par[i];if(dead[p]){dead[i]=1;continue}if(stub[i])continue;if((kl[p]===i||p<T)&&t-yr[i]>=(cfg.wait||3)){const q=E[i]/N[i];if(q<(cfg.shed??.045)*(N[i]>60?.45:1)){if(p>=T&&R()<(cfg.stubs??.3)){/* a dead stub stays behind */let q=i;stub[i]=1;for(let s=0;s<2&&km[q]>=0;s++){const m=km[q];if(R()<.45)break;stub[m]=1;q=m}for(let e=q;;){if(km[q]>=0){dead[km[q]]=1;km[q]=-1}break}for(let e=i;e>=0;e=km[e]){if(kl[e]>=0){dead[kl[e]]=1;kl[e]=-1}tip[e]=0;bud[e]=0}}else{dead[i]=1;if(kl[p]===i)kl[p]=-1;else km[p]=-1}}}}
    const room=want*1.03-live;if(room<want*.01&&t>8)break;
    const early=cl((t-1)/7,0,1),bg=Math.min(room*.45+20,want*(.012+.11*early*early)+18);V.fill(0,0,n);V[0]=bg*1.3;const jobs=[],cur=n;
    for(let i=0;i<cur;i++){const v=V[i];if(dead[i]||v<=0)continue;const m=km[i],l=kl[i],hasT=m<0&&tip[i],hasB=l<0&&bud[i]>0&&(m>=0||!tip[i]);let qm=0,ql=0;if(m>=0)qm=Q[m];else if(hasT)qm=TL[i];if(l>=0)ql=Q[l];else if(hasB)ql=bud[i]*lit(i,x[i],y[i],z[i]);const d=lam*qm+(1-lam)*ql;if(d<=1e-6)continue;const vm=v*lam*qm/d,vl=v-vm;if(m>=0)V[m]=vm;else if(hasT&&vm>=.6)jobs.push([i,0,vm]);if(l>=0)V[l]=vl;else if(hasB&&vl>=.6)jobs.push([i,1,vl])}
    for(const[i,side,v]of jobs){let k=Math.min(nMax,Math.floor(v+R()*.8));if(k<1)continue;if(ord[i]<=1)k=Math.max(k,3);
      if(!side){let d=[a[i],b[i],c[i]];if(i>=T||!cfg.lead){const q=(cfg.kink??.22)*(.35+1.3*R()),d2=dirOf(i,q,R()*6.283);if(d2[1]<d[1]-.12)d2[1]=d[1]-.12*R();const g=hyp(...d2);d=d2.map(e=>e/g)}shoot(i,d,k,ord[i],reach[i],1);continue}
      const onT=i<T,forkd=km[i]<0,hh=cl((y[i]-lowY)/Math.max(.01,H-lowY),0,1),ang0=onT?(cfg.a0+(cfg.a1-cfg.a0)*hh):(cfg.a2??42)*(ord[i]<=1?.80:1),ang=(forkd?ang0*.62:ang0)*RAD*(.85+.3*R()),rc=onT?(cfg.r0??.78)+(cfg.r1??.28)*R():Math.min(lobe(i),reach[i]*(.92+.15*R()));let best=-1,bd=null;
      for(let q=0;q<6;q++){const ph=az[i]+q*G,d=dirOf(i,ang,ph),X=x[i]+d[0]*m0*2.4,Y=y[i]+d[1]*m0*2.4,Z=z[i]+d[2]*m0*2.4;let l=light(X,Y,Z)+.5*light(X+d[0]*m0*4,Y+d[1]*m0*4,Z+d[2]*m0*4)+d[1]*(cfg.rise??.08)-q*.02+R()*.10;{const v=(Y-yc)*.8,g=hyp(X,v,Z)||1;l+=(d[0]*X+d[1]*v+d[2]*Z)/g*(cfg.spread??.18)}if(cfg.flat&&hyp(a[i],c[i])>.3)l-=Math.abs(d[1]-b[i]*Math.cos(ang))*cfg.flat;if(l>best||!bd){best=l;bd=d}}
      const had=km[i]<0;bud[i]=0;const m=shoot(i,bd,k,Math.min(9,ord[i]+(forkd&&!onT?0:1)),rc,0);if(had&&m&&R()<.88){const q=2*Math.cos(ang),op=[q*a[i]-bd[0],q*b[i]-bd[1],q*c[i]-bd[2]],g=hyp(...op)||1;shoot(i,op.map(e=>e/g),Math.max(1,k-(R()<.4?1:0)),onT?1:ord[i],onT?(cfg.r0??.78)+(cfg.r1??.28)*R():Math.min(lobe(i),reach[i]*(.92+.15*R())),0)}}
  }
  // long bare whips that carry next to nothing break off
  {const kids=(i,f)=>{if(km[i]>=0&&!dead[km[i]])f(km[i]);if(kl[i]>=0&&!dead[kl[i]])f(kl[i])};N.fill(0,0,n);for(let i=n-1;i>=0;i--)if(!dead[i]){N[i]+=1;if(par[i]>=0)N[par[i]]+=N[i]}
    for(let i=T;i<n;i++){const p=par[i];if(dead[i])continue;if(dead[p]){dead[i]=1;continue}if(stub[i])continue;if(p>=T&&kl[p]!==i&&!(kl[p]>=0&&N[kl[p]]>N[i]))continue;let k=0,q=i;for(;;){let c=0,m=-1;kids(q,e=>{c++;if(m<0||N[e]>N[m])m=e});k++;if(c!==1&&(c===0||N[q]-1-N[m]>Math.max(6,.10*N[i])))break;q=m}if(k>9&&N[i]<k*(p<T?16:ord[i]<=1?6:2.4))dead[i]=1}}
  const map=new Int32Array(n).fill(-1),out=[];for(let i=0;i<n;i++){if(dead[i]||i>=T&&map[par[i]]<0)continue;if(i<T){map[i]=i;continue}map[i]=T+out.length;out.push({p:map[par[i]],x:x[i],y:y[i],z:z[i],o:ord[i],age:t-yr[i],stub:stub[i]})}
  if(globalThis.DBG)console.log('years',t,'made',n,'kept',out.length,'want',want,'m0',m0.toFixed(3),'grid',NX,NY);
  return out}
