import{FLOWG}from'./garden.js';import{FLOWERW}from'./world.js';import{n1}from'./live.js';
// Flower heads built petal by petal, by kind: daisies, proteas, pincushions, umbels, spikes, plumes and the rest.
// A head is one unit across (or tall, for spikes and plumes) with its base at the origin and +Y pointing out of the plant.
// Colours come from a small strip of paint: each row runs from the base of a petal to its tip, so every renderer and export shows them.
import*as THREE from'three';import{rng}from'./engine.js';
const G=2.39996,TAU=6.28319,ROWS=8,hy=Math.hypot,cs=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],nm=v=>{const l=hy(...v)||1;return v.map(e=>e/l)},mix=(a,b,t)=>a.map((v,i)=>v+(b[i]-v)*t),add=(a,b,k=1)=>a.map((v,i)=>v+b[i]*k);
// paint rows: 0 petals, 1 second petals, 2 centre, 3 tips and pollen, 4 green, 5 bracts, 6 petals in shade, 7 white
export const HEADS=[['','Small, five petals'],['daisy','Daisy'],['vygie','Vygie, many thin petals'],['protea','Protea, open bowl'],['proteacup','Protea, narrow cup'],['pincushion','Pincushion'],['bract','Coloured leaf bracts'],['umbel','Umbel, trumpets on stalks'],['mop','Mophead'],['corymb','Flat cluster'],['spike','Spike'],['lavender','Lavender, in rings'],['silk','Silver grass, open fan'],['tiers','Wild dagga, in tiers'],['poker','Red-hot poker'],['raceme','Aloe candle'],['brush','Bottlebrush'],['cyl','Banksia candle'],['stamens','Gum blossom'],['puff','Pompon'],['mimosa','Strings of pompons'],['thornball','Small balls in clusters, thorn trees'],['panicle','Loose cone of bells'],['pea','Pea flowers'],['claw','Coral claws'],['hibis','Hibiscus'],['tulip','Magnolia'],['double','Rose or camellia'],['star','Star'],['trumpets','Trumpet cluster'],['bells','Heath bells'],['bougain','Paper bracts'],['lily','Lily, six curled petals'],['canna','Canna'],['spathe','Arum'],['flag','Peace lily, anthurium'],['crane','Bird of paradise'],['iris','Iris'],['plume','Feather plume'],['wheat','Ear of wheat'],['ear','Straight ear, marram'],['foxtail','Foxtail'],['seed','Seed head, open'],['cattail','Bulrush'],['scales','Restio scales']];
const ss=(a,b,x)=>{const t=Math.min(1,Math.max(0,(x-a)/(b-a)));return t*t*(3-2*t)};
const maker=(seed,lite)=>{const P=[],U=[],I=[],R=rng(seed);let nth=0;
  // a petal: starts at o, runs along d, faces n; bends towards -n by `curl` radians, cupped across by `cup`
  const petal=(o,d,n,len,wid,{row=0,curl=0,cup=.15,prof='round',r=3,k=2,t0=0,ruf=1}={})=>{d=nm(d);n=nm(add(n,d,-(n[0]*d[0]+n[1]*d[1]+n[2]*d[2])));const skip=lite&&lite.on&&nth++%lite.on;if(lite){r=Math.min(r,prof==='strap'||prof==='thread'?1:2);k=1;if(skip)r=1;wid*=lite.w}else if(wid>.045&&len>.03){/* petals are soft: fine enough to bend smoothly, with a low swell and an uneven rim */r=Math.max(r,wid>.2?ruf>1?11:8:wid<.16?4:5);k=Math.max(k,wid>.2?ruf>1?10:6:prof==='strap'||wid<.16?2:3)}const rf=lite?0:Math.min(1,wid*8),q0=R()*50,q1=(R()-.5)*.24*rf;curl+=(R()-.5)*.30*rf;const s=cs(d,n),at=P.length/3,i0=I.length,u0=U.length;let p=[...o],a=0,end=p;const W=t=>({round:lite&&t>.99?.62:t<.58?.34+.66*Math.sin(t/.58*1.571):Math.sqrt(Math.max(0,1-Math.pow((t-.58)/.46,2.3))),point:Math.pow(Math.sin(Math.PI*Math.pow(t*.96+.04,.75)),.8)*(1-t*.15),strap:t>.98?.25:.9+.1*t,spoon:.25+.75*Math.pow(t,1.6)*(t>.95?.7:1),thread:1-.5*t,claw:Math.sin(Math.PI*(.2+t*.78)),fan:.12+t*.88})[prof];
    for(let i=0;i<=r;i++){const t=i/r,c=Math.cos(a),q=Math.sin(a),dd=d.map((v,j)=>v*c-n[j]*q),nn=n.map((v,j)=>v*c+d[j]*q),w=wid/2*W(t);for(let e=0;e<=k;e++){const u=e/k*2-1;{const e3=rf?rf*w*(.17*n1(t*2.6+u*1.3,q0)+ruf*.34*Math.abs(u)**2.4*n1(t*4.5+(u>0?5:0),q0+2)+(ruf>1?.16*t*n1(u*2.6+q0,q0+5)+.13*t*t*n1(u*5.2+q0,q0+6):0)):0,g=rf?1+.10*rf*u*u*n1(t*5+(u>0?9:0),q0+3):1;P.push(...p.map((v,j)=>v+s[j]*(u*w*g+q1*t*t*len*.5)+nn[j]*(cup*w*u*u+e3)))}U.push(t0+t*(1-t0),(row+.5+u*.22)/ROWS)}end=p;p=add(p,dd,len/r);a+=curl/r}
    for(let i=0;i<r;i++)for(let e=0;e<k;e++){const A=at+i*(k+1)+e,B=A+k+1;I.push(A,A+1,B,B,A+1,B+1)}if(skip){P.length=at*3;U.length=u0;I.length=i0}return end};
  const ring=(c,ax,r)=>{const b=Math.abs(ax[1])<.9?nm(cs(ax,[0,1,0])):[1,0,0],e=cs(ax,b);return a=>c.map((v,j)=>v+(b[j]*Math.cos(a)+e[j]*Math.sin(a))*r)};
  const tube=(pts,rad,row=4,seg=5,cap=0)=>{if(lite){seg=3;if(lite.on&&row!==4&&nth++%2)return;if(pts.length>3){pts=[pts[0],pts[pts.length>>1],pts.at(-1)];rad=[rad[0],Math.max(...rad),rad.at(-1)]}}const at=P.length/3,m=pts.length;for(let i=0;i<m;i++){const ax=nm(add(pts[Math.min(m-1,i+1)],pts[Math.max(0,i-1)],-1)),f=ring(pts[i],ax,rad[Math.min(rad.length-1,i)]);for(let e=0;e<=seg;e++){P.push(...f(e/seg*TAU));U.push(i/(m-1),(row+.5)/ROWS)}}for(let i=0;i<m-1;i++)for(let e=0;e<seg;e++){const A=at+i*(seg+1)+e,B=A+seg+1;I.push(A,B,A+1,B,B+1,A+1)}};
  const ball=(c,rx,ry,row=2,seg=8,h=5,from=-1)=>{if(lite){seg=Math.min(seg,5);h=Math.min(h,3)}const at=P.length/3;for(let i=0;i<=h;i++){const y=from+(1-from)*i/h,r=Math.sqrt(Math.max(0,1-y*y));for(let e=0;e<=seg;e++){const a=e/seg*TAU;P.push(c[0]+Math.cos(a)*r*rx,c[1]+y*ry,c[2]+Math.sin(a)*r*rx);U.push(i/h,(row+.5)/ROWS)}}for(let i=0;i<h;i++)for(let e=0;e<seg;e++){const A=at+i*(seg+1)+e,B=A+seg+1;I.push(A,B,A+1,B,B+1,A+1)}};
  // a small fluffy ball of stamens: loose points round a core, light enough to stand on a tree by the thousand
  const burr=(c,r,n,{row=0,core=.62,w=.42}={})=>{const o=ring([0,0,0],up,1);{const at=P.length/3,q=r*core;for(const[x,y,z]of[[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]]){P.push(c[0]+x*q,c[1]+y*q,c[2]+z*q);U.push(.35,(row+.5)/ROWS)}for(const[a,b,e]of[[0,2,4],[4,2,1],[1,2,5],[5,2,0],[4,3,0],[1,3,4],[5,3,1],[0,3,5]])I.push(at+a,at+b,at+e)}for(let i=0;i<n;i++){const y=1-2*(i+.5)/n,h=Math.sqrt(1-y*y),a=i*G+.3,d=[Math.cos(a)*h,y,Math.sin(a)*h],s=nm(cs(d,Math.abs(y)>.8?[1,0,0]:up)),b=R()*3,t2=cs(d,s),v=s.map((e,j)=>e*Math.cos(b)+t2[j]*Math.sin(b)),at=P.length/3,k=r*(.9+.2*R());P.push(...c.map((e,j)=>e+d[j]*r*core*.7+v[j]*r*w),...c.map((e,j)=>e+d[j]*r*core*.7-v[j]*r*w),...c.map((e,j)=>e+d[j]*k));U.push(.3,(row+.4)/ROWS,.3,(row+.6)/ROWS,1,(row+.5)/ROWS);I.push(at,at+1,at+2)}};
  // points spread evenly over a ball, from the top down
  const sph=(i,n,to=1)=>{const y=1-2*to*(i+.5)/n,r=Math.sqrt(1-y*y),a=i*G;return[Math.cos(a)*r,y,Math.sin(a)*r]};
  // the light version of a small flower: one shallow star
  let fl2=0;const disc=(c,d,s,row,n)=>{if(fl2++%Math.max(1,Math.round(lite.on/3.2)))return;s*=lite.on>3?1.28:1;d=nm(d);const f=ring(c.map((v,j)=>v+d[j]*s*.10),d,s*.5),at=P.length/3,a0=R()*6;P.push(...c);U.push(.1,(row+.5)/ROWS);n=Math.min(n,5);for(let i=0;i<n;i++){P.push(...f(a0+i/n*TAU));U.push(.95,(row+.5)/ROWS)}for(let i=0;i<n;i++)I.push(at,at+1+i,at+1+(i+1)%n)};
  // small whole flowers placed on something bigger: at c, looking along d, across s
  const bloom=(c,d,s,n=5,{row=0,open=1.2,curl=.3,prof='round',w=.62,r=2,k=1,eye=1}={})=>{if(lite?.b)return disc(c,d,s,row,n);d=nm(d);const f=ring([0,0,0],d,1),a0=R()*6;for(let i=0;i<n;i++){const o=f(a0+i/n*TAU),e=nm(add(d.map(v=>v*Math.cos(open)),o,Math.sin(open)));petal(c,e,add(d,o,-.4),s/2,s*w*(5/n)**.5,{row,curl,prof,r,k,cup:.2})}if(eye)petal(add(c,d,s*.04),f(a0),d,s*.09,s*.13,{row:2,r:1,k:1})};
  const horn=(c,d,s,n=5,{row=0,flare=.9,w=.62,neck=.55,r0=.05,r1=.16}={})=>{if(lite?.b)return disc(add(c,nm(d),s*.6),d,s*.95,row,n);d=nm(d);const m=add(c,d,s*neck);tube([c,add(c,d,s*neck*.6),m],[s*r0,s*r0*1.3,s*r1],row,5);const f=ring(m,d,s*r1),a0=R()*6;for(let i=0;i<n;i++){const a=a0+i/n*TAU,p=f(a),o=nm(add(p,m,-1));petal(p,add(d.map(v=>v*Math.cos(flare)),o,Math.sin(flare)),d,s*(1-neck)*.75,s*w*.6,{row,curl:.7,r:2,k:1,t0:.45})}};
  return{P,U,I,R,petal,tube,ball,burr,lite,ring,sph,bloom,horn}};
const up=[0,1,0],pol=(a,y=0)=>[Math.cos(a),y,Math.sin(a)];
const MAKE={
 daisy(m){const n=17;for(let i=0;i<n;i++){const a=i/n*TAU+m.R()*.08;m.petal([Math.cos(a)*.1,.02,Math.sin(a)*.1],pol(a,.16+m.R()*.1),up,.4,.125,{curl:.28+m.R()*.2,prof:'strap',r:3,k:1})}m.ball([0,.015,0],.13,.07,2,10,4,0);for(let i=0;i<10;i++)m.petal([0,-.03,0],pol(i*.628,.1),[0,-1,0],.13,.07,{row:4,r:1,k:1})},
 vygie(m){/* rows of narrow shining petals round a brush of stamens */for(const[n,l,e,h]of[[24,.42,.16,.02],[22,.40,.36,.035],[18,.33,.62,.05]])for(let i=0;i<n;i++){const a=(i+h*9)/n*TAU+(m.R()-.5)*.12;m.petal([Math.cos(a)*.085,h,Math.sin(a)*.085],pol(a,e+(m.R()-.5)*.14),up,l*(.9+.16*m.R()),.036,{row:h>.04?1:0,curl:.35+m.R()*.3,cup:.25,prof:'strap',r:4,k:1})}for(let i=0;i<70;i++){const a=i*G,r=.035+.05*Math.sqrt((i+.5)/70);m.petal([Math.cos(a)*r,.03,Math.sin(a)*r],pol(a+.4,3.2-r*9),pol(a),.12+.05*m.R(),.010,{row:2,curl:-.5*m.R(),prof:'thread',r:2,k:1})}m.ball([0,.02,0],.05,.04,4,8,3,0);m.ball([0,-.055,0],.10,.085,4,8,4);for(let i=0;i<5;i++)m.petal([Math.cos(i*1.257)*.07,-.02,Math.sin(i*1.257)*.07],pol(i*1.257,.55),[0,-1,0],.20,.07,{row:4,r:2,k:1,cup:.5,prof:'point'})},
 protea(m,cup){/* rows of pointed bracts round a tight dome of hundreds of flowers */const o=cup?.42:1,R=m.R,Q=cup?[[14,.30,1.30,.12],[14,.52,1.0,.13],[13,.62,.78,.14],[12,.60,.58,.13]]:[[15,.20,1.30,.12],[15,.37,1.06,.145],[14,.52,.84,.16],[13,.60,.66,.165],[12,.58,.50,.155]];Q.forEach(([n,s,t0,w],q)=>{for(let i=0;i<n;i++){const a=(i+q*.5)/n*TAU+(R()-.5)*.10,t=t0*o+(R()-.5)*.09,r=.17-q*.008,l=s*(.93+.14*R())*(cup?1.25:1);m.petal([Math.cos(a)*r,.02+q*.022,Math.sin(a)*r],[Math.cos(a)*Math.sin(t),Math.cos(t),Math.sin(a)*Math.sin(t)],[-Math.cos(a),.25,-Math.sin(a)],l,w,{row:q<1?5:0,prof:'point',curl:(cup?-.25:-.42+q*.06)+(R()-.5)*.12,cup:.42,r:4,k:2})}});
  const N=cup?120:210;if(!cup)m.ball([0,.10,0],.135,.15,1,14,6,0);for(let i=0;i<N;i++){const u=Math.sqrt((i+.5)/N),a=i*G,r=(cup?.11:.145)*u,e=u*(cup?.55:.95),l=(cup?.56*(1-.40*u*u):.27-.05*u*u)*(.94+R()*.12);m.petal([Math.cos(a)*r,cup?.05:.06+.10*Math.sqrt(1-u*u),Math.sin(a)*r],[Math.cos(a)*Math.sin(e),Math.cos(e),Math.sin(a)*Math.sin(e)],pol(a),l,cup?.026:.017,{row:i%4?1:2,prof:'strap',curl:cup?.75*u:-.55*(1-u*.6),r:3,k:1})}},
 proteacup(m){MAKE.protea(m,1)},
 pincushion(m){m.ball([0,.12,0],.13,.12,5,8,4);for(let i=0;i<150;i++){const d=m.sph(i,150,.66),k=.34+m.R()*.04,p=m.petal([d[0]*.1,.12+d[1]*.1,d[2]*.1],[d[0],d[1]+.12,d[2]],add(up,d,-.5),k,.019,{prof:'strap',curl:-.85-m.R()*.35,r:4,k:1});m.petal(p,add(d,up,.6),d,.035,.034,{row:3,r:1,k:1})}for(let i=0;i<40;i++){const d=m.sph(i,40,.6);m.petal([d[0]*.12,.12+d[1]*.12,d[2]*.12],add(d,[m.R()-.5,m.R()-.5,m.R()-.5],.8),up,.15,.022,{row:1,curl:1.8,prof:'strap',r:3,k:1})}},
 bract(m){for(let q=0;q<3;q++)for(let i=0;i<9;i++){const a=(i+q*.37)/9*TAU,t=[1.15,.85,.5][q];m.petal([0,.04+q*.05,0],[Math.cos(a)*Math.sin(t),Math.cos(t),Math.sin(a)*Math.sin(t)],[-Math.cos(a)*.8,.8,-Math.sin(a)*.8],[.55,.5,.4][q],.17,{prof:'point',curl:-.3,cup:.3,r:3,k:2})}m.ball([0,.2,0],.085,.12,2,8,5)},
 umbel(m){const n=34;for(let i=0;i<n;i++){const d=nm(add(m.sph(i,n,.78),[m.R()-.5,m.R()-.5,m.R()-.5],.22)),L=.30+m.R()*.05,e=nm(add(d,up,-.10)),p=add([0,0,0],d,L);m.tube([[0,0,0],add([0,0,0],d,L*.55),p],[.006,.005,.006],4,3);m.horn(p,add(e,up,.05),.23,6,{flare:.62,neck:.42,w:.42,r0:.05,r1:.13})}},
 mop(m){/* florets of four sepals, crowded and pushing over each other into an uneven dome */const n=170,R=m.R,b=[0,1,2].map(()=>R()*6);for(let i=0;i<n;i++){const d=m.sph(i,n,.80),k=(.80+.30*R())*(1+.07*Math.sin(d[0]*5+b[0])*Math.sin(d[1]*4+b[1])*Math.sin(d[2]*5+b[2])*2),t=add(d,[R()-.5,R()-.5,R()-.5],.75);m.bloom([d[0]*.45*k,.1+.33*(d[1]*k+.75)*.62,d[2]*.45*k],t,.135+.05*R(),4,{open:1.18+.35*R(),curl:-.25-.3*R(),w:.92,row:R()<.86?0:1})}m.ball([0,.28,0],.32,.20,4,10,6)},
 corymb(m,n=30){for(let i=0;i<n;i++){const u=Math.sqrt((i+.5)/n),a=i*G,p=[Math.cos(a)*u*.44,.40-.27*u*u+m.R()*.04,Math.sin(a)*u*.44];m.tube([[0,0,0],mix([0,0,0],p,.6),p],[.007,.005,.005],4,3);m.bloom(p,[Math.cos(a)*u*1.15,1-.25*u,Math.sin(a)*u*1.15],.2,5,{open:1.35,curl:.15})}},
 lavender(m){/* rings of small ribbed cups, the lowest ring apart from the rest; only a few of the cups are in flower at one time */m.tube([[0,0,0],[0,.5,0],[0,.97,0]],[.011,.010,.005],4,4);const Y=[.07,.27,.37,.47,.57,.67,.77,.86,.94];Y.forEach((y0,w)=>{const n=w>7?5:8,k=w>6?.78:1;for(let i=0;i<n;i++){const a=i/n*TAU+w*.4+(m.R()-.5)*.3,y=y0+(m.R()-.5)*.035,e=.62+.35*m.R(),d=[Math.cos(a)*Math.cos(e),Math.sin(e),Math.sin(a)*Math.cos(e)],l=.088*k*(.85+.3*m.R()),p=[Math.cos(a)*.010,y-.015,Math.sin(a)*.010],q=add(p,d,l);m.tube([p,add(p,d,l*.55),q],[.008,.0165*k,.012*k],2,5);if(m.R()<.42)m.bloom(add(p,d,l*.92),add(d,up,.15),.062*k,4,{open:1.05,curl:.4,eye:0,row:m.R()<.6?0:1})}for(let i=0;i<2;i++){const a=i*3.14+w*1.2;m.petal([0,y0-.03,0],[Math.cos(a),.55,Math.sin(a)],up,.055,.030,{row:4,prof:'point',r:1,k:1})}})},
 tiers(m){/* round clusters one above the other on a square stem: green toothed cups, and long furry tubes that arch out of them */m.tube([[0,0,0],[0,.5,0],[0,1.02,0]],[.013,.011,.006],4,4);[[.12,.62],[.42,.95],[.70,1],[.92,.55]].forEach(([y,k],w)=>{for(let i=0;i<26;i++){const d=m.sph(i,26,.92),p=[d[0]*.045*k,y+d[1]*.04*k,d[2]*.045*k],q=add([0,y,0],d,.105*k);m.tube([p,q],[.010,.014],4,4);if(w<3&&m.R()<.80||w===3&&m.R()<.35){const h=nm([d[0]+(m.R()-.5)*.3,d[1]*.5+.25,d[2]+(m.R()-.5)*.3]),L=.20*k*(.8+.4*m.R()),a=q,b=add(a,h,L*.5),e=add(add(b,h,L*.42),[0,-1,0],L*(.12+.2*m.R())),o=m.R()<.7?0:1;m.tube([a,b,e],[.0085,.0125,.0135],o,5);m.petal(e,add(h,[0,-1,0],.35),up,.045*k,.026,{row:o,prof:'round',curl:.5,r:1,k:1})}}for(let i=0;i<2;i++){const a=w*1.571+i*3.142;m.petal([0,y-.02,0],[Math.cos(a),-.15,Math.sin(a)],up,.30*k,.055,{row:4,prof:'point',r:3,k:1,curl:.3})}})},
 silk(m){/* twenty slender silky fingers from a short axis, each hanging over at the end */m.tube([[0,0,0],[.005,.25,0],[0,.48,.004]],[.009,.007,.003],4,4);for(let i=0;i<22;i++){const u=i/21,a=i*G+m.R()*.4,t=.62-.42*u+m.R()*.12,L=(.50+.12*m.R())*(1-.12*u),o=[0,.06+.40*u,0],q=[],h=[Math.cos(a),0,Math.sin(a)];for(let k=0;k<=5;k++){const s=k/5,g=t+.95*s*s*(.7+.6*m.R());q.push(k?add(q[k-1],[h[0]*Math.sin(g),Math.cos(g),h[2]*Math.sin(g)],L/5):o)}m.tube(q,[.0028,.0024,.0016,.0010],5,3);for(let k=0;k<15;k++){const f=(.12+.88*k/15)*5,j=Math.min(4,f|0),p=mix(q[j],q[j+1],f-j),d=nm(add(q[j+1],q[j],-1)),b=m.R()*TAU;m.petal(p,add(d,[Math.cos(b),.2,Math.sin(b)],.42),pol(b,.5),.052+.02*m.R(),.0072,{row:m.R()<.7?0:1,prof:'thread',curl:.3,r:1,k:1})}}},
 spike(m){m.tube([[0,0,0],[0,.5,0],[0,.98,0]],[.012,.01,.004],4,4);const n=78;for(let i=0;i<n;i++){const u=(i+.5)/n,a=i*G,y=.1+.88*u,r=.075*(1-.72*u*u);m.petal([0,y-.02,0],[Math.cos(a)*1,.75,Math.sin(a)],up,r*1.2,.045,{row:5,prof:'point',r:1,k:1});m.bloom([Math.cos(a)*r,y,Math.sin(a)*r],[Math.cos(a),.35,Math.sin(a)],.085*(1-.4*u),4,{open:.95,curl:.5,eye:0,row:m.R()<.75?0:1})}},
 poker(m){m.tube([[0,0,0],[0,.5,0],[0,.97,0]],[.014,.012,.004],4,4);const n=120;for(let i=0;i<n;i++){const u=(i+.5)/n,a=i*G,y=.06+.9*u,r=.03,dn=-.95+1.5*u,L=.17*(1-.55*u);m.tube([[Math.cos(a)*r,y,Math.sin(a)*r],[Math.cos(a)*(r+L*.55),y+L*.45*dn,Math.sin(a)*(r+L*.55)],[Math.cos(a)*(r+L*.78),y+L*(dn-.2),Math.sin(a)*(r+L*.78)]],[.009,.014,.013],u<.32?1:0,4)}},
 raceme(m){m.tube([[0,0,0],[0,.5,0],[0,.985,0]],[.016,.012,.004],5,5);const n=130;for(let i=0;i<n;i++){const u=(i+.5)/n,a=i*G,y=.03+.94*u,dn=-.55+1.55*u,L=.125*(1-.6*u*u);const p=[Math.cos(a)*.012,y,Math.sin(a)*.012],q=[Math.cos(a)*(L*.55),y+L*.35*dn,Math.sin(a)*(L*.55)],e=[Math.cos(a)*(L*.9),y+L*(dn*.95),Math.sin(a)*(L*.9)];m.tube([p,q,e],[.006,.0115,.0095],0,4);if(u<.4)m.petal(e,add(e,q,-1),up,.03,.012,{row:3,r:1,k:1})}},
 brush(m){m.tube([[0,0,0],[0,.5,0],[0,1.05,0]],[.018,.016,.01],4,4);const n=300;for(let i=0;i<n;i++){const u=(i+.5)/n,a=i*G+m.R()*.4,y=.06+.9*u,L=.26*(.85+m.R()*.25)*(1-.25*Math.abs(u-.45)),p=m.petal([0,y,0],[Math.cos(a),.25+m.R()*.3,Math.sin(a)],up,L,.011,{prof:'strap',curl:.15,r:1,k:1});m.petal(p,pol(a,.4),up,.016,.016,{row:3,r:1,k:1})}},
 cyl(m){m.ball([0,.5,0],.17,.5,1,12,9);const n=420;for(let i=0;i<n;i++){const u=(i+.5)/n,a=i*G,y=.05+.9*u,r=.16*Math.pow(Math.sin(Math.PI*(.1+.83*u)),.4),b=y>.9?1:.25;m.petal([Math.cos(a)*r,y,Math.sin(a)*r],[Math.cos(a),b,Math.sin(a)],up,.075,.013,{prof:'strap',curl:1.1,r:2,k:1})}},
 stamens(m){for(let q=0;q<6;q++){const d=q?nm([Math.cos(q*1.256),.55,Math.sin(q*1.256)]):up,c=d.map(v=>v*.26);m.tube([[0,0,0],c],[.012,.03],4,4);for(let i=0;i<30;i++){const e=nm(add(m.sph(i,30,.55),[0,0,0])),f=m.ring([0,0,0],d,1),a=i*G,u=Math.sqrt((i+.5)/30)*1.25;const t=nm(add(d.map(v=>v*Math.cos(u)),f(a),Math.sin(u)));const p=m.petal(c,t,d,.2,.009,{prof:'strap',curl:-.3,r:2,k:1});m.petal(p,t,up,.012,.014,{row:3,r:1,k:1})}}},
 puff(m){if(m.lite?.b){m.burr([0,.42,0],.44,60,{core:.26,w:.10});return}m.ball([0,.42,0],.12,.12,0,8,6);for(let i=0;i<260;i++){const d=m.sph(i,260,.97);const p=m.petal([d[0]*.12,.42+d[1]*.12,d[2]*.12],add(d,[m.R()-.5,m.R()-.5,m.R()-.5],.15),up,.33,.013,{prof:'strap',r:1,k:1});m.petal(p,d,up,.022,.024,{row:3,r:1,k:1})}},
 thornball(m){/* a cushion on the old wood with a handful of stalks, each with a ring of tiny bracts halfway and one round head of some eighty flowers */const n=m.lite?.b?6:8,R=m.R;for(let i=0;i<n;i++){const a=i*G,t=.35+.95*Math.sqrt((i+.5)/n),d=[Math.cos(a)*Math.sin(t),Math.cos(t),Math.sin(a)*Math.sin(t)],L=.40+.22*R(),q=add([0,0,0],d,L*.55),c=add(add([0,0,0],d,L),up,.03);m.tube([[0,0,0],q,c],[.010,.009,.009],4,m.lite?3:5);const r=.098*(.86+.24*R());if(m.lite){m.burr(c,r*1.04,m.lite.b?14:30,{w:m.lite.b?.5:.34});continue}for(let e=0;e<5;e++){const f=m.ring(q,d,.012)(e*1.257);m.petal(f,add(d,add(f,q,-1),30),d,.035,.022,{row:4,r:1,k:1,prof:'point'})}m.ball(c,r*.70,r*.70,0,10,7);for(let e=0;e<96;e++){const s=m.sph(e,96,.99),b=add(c,s,r*.6),w=nm(add(s,[R()-.5,R()-.5,R()-.5],.35)),z=m.petal(b,w,add(up,[R(),0,R()],.5),r*(.40+.14*R()),.0065,{prof:'thread',r:1,k:1,t0:.3});m.petal(z,w,up,.007,.009,{row:3,r:1,k:1})}}},
 mimosa(m){if(m.lite?.b){for(let b=0;b<5;b++){const a=b*G,t=b?.75:.12,d=[Math.cos(a)*Math.sin(t),Math.cos(t),Math.sin(a)*Math.sin(t)],L=b?.62:.92;for(let i=0;i<4;i++){const u=.30+.70*i/3,e=i*G+b,r=.045;m.burr(add([Math.cos(e)*r,b*.05,Math.sin(e)*r],d,L*u),.078*(1.1-.25*u),4,{core:.85,w:.5})}}return}for(let b=0;b<5;b++){const a=b*G,t=b?.75:.12,d=[Math.cos(a)*Math.sin(t),Math.cos(t),Math.sin(a)*Math.sin(t)],L=b?.62:.92;m.tube([[0,b*.05,0],add([0,b*.05,0],d,L)],[.007,.003],4,3);for(let i=0;i<9;i++){const u=.22+.78*i/8,e=i*G+b,r=.05*(1-u*.4),c=add([Math.cos(e)*r,b*.05+Math.sin(e*2)*r*.5,Math.sin(e)*r],d,L*u);m.ball(c,.052*(1.1-.3*u),.052*(1.1-.3*u),0,6,4)}}},
 panicle(m){m.tube([[0,0,0],[0,.5,0],[0,.95,0]],[.012,.009,.004],4,3);const n=58;for(let i=0;i<n;i++){const u=(i+.5)/n,a=i*G,y=.12+.86*u,r=.30*Math.pow(1-u*.93,.75)*(.55+.45*((i*.618)%1)),p=[Math.cos(a)*r,y,Math.sin(a)*r];if(i%2)m.tube([[0,y-.07,0],p],[.004,.003],4,3);m.bloom(p,[Math.cos(a),.1+m.R()*.6,Math.sin(a)],.125,5,{open:.95,curl:.45,eye:0,row:m.R()<.7?0:1,w:.75})}},
 pea(m){m.tube([[0,0,0],[0,.5,0],[0,.97,0]],[.012,.01,.004],4,3);for(let i=0;i<20;i++){const u=(i+.5)/20,a=i*G,y=.12+.85*u,s=.22*(1-.5*u),d=[Math.cos(a),.25,Math.sin(a)],c=add([0,y,0],d,.06);m.petal(c,[Math.cos(a)*.35,1,Math.sin(a)*.35],[-d[0],.2,-d[2]],s*.62,s*.75,{prof:'round',curl:-.6,cup:.1,r:2,k:2});m.petal(c,d,up,s*.6,s*.3,{row:1,prof:'round',cup:.9,r:2,k:2})}},
 claw(m){m.tube([[0,0,0],[0,.5,0],[0,.95,0]],[.022,.018,.008],4,4);for(let i=0;i<34;i++){const u=(i+.5)/34,a=i*G,y=.15+.82*u,L=.34*(1-.5*u),e=-.5+1.6*u;m.petal([0,y,0],[Math.cos(a),e,Math.sin(a)],up,L,.07,{prof:'claw',curl:-.8,cup:.9,r:4,k:2})}},
 hibis(m){for(let i=0;i<5;i++){const a=i/5*TAU,t=.95;m.petal([Math.cos(a)*.03,.03,Math.sin(a)*.03],[Math.cos(a)*Math.sin(t),Math.cos(t),Math.sin(a)*Math.sin(t)],[-Math.cos(a)*.7+Math.sin(a)*.22,.9,-Math.sin(a)*.7-Math.cos(a)*.22],.56,.56,{prof:'round',curl:.75,cup:-.12,r:5,k:4,ruf:1.9})}m.tube([[0,.02,0],[.02,.25,0],[.05,.5,.01]],[.016,.012,.008],1,5);for(let i=0;i<26;i++){const y=.24+.24*i/26,a=i*G;m.petal([.03+y*.03,y,0],pol(a,.3),up,.045,.02,{row:3,prof:'spoon',r:1,k:1})}for(let i=0;i<5;i++)m.petal([0,-.02,0],pol(i*1.256+.6,.7),[0,-1,0],.16,.09,{row:4,prof:'point',r:2,k:1})},
 tulip(m){for(let q=0;q<3;q++)for(let i=0;i<4-(q>1);i++){const n=4-(q>1),a=(i+q*.5)/n*TAU,t=[1.0,.7,.38][q];m.petal([Math.cos(a)*.04,.03,Math.sin(a)*.04],[Math.cos(a)*Math.sin(t),Math.cos(t),Math.sin(a)*Math.sin(t)],[-Math.cos(a),.6,-Math.sin(a)],.55,.33,{prof:'round',curl:-.6+(q<1?.7:0),cup:.5,r:4,k:4})}m.ball([0,.13,0],.05,.11,2,8,6);for(let i=0;i<30;i++)m.petal([0,.06,0],pol(i*G,.8),up,.1,.012,{row:3,r:1,k:1,prof:'strap'})},
 double(m){for(let q=0;q<6;q++){const n=[6,6,6,5,4,3][q];for(let i=0;i<n;i++){const a=(i+q*.45)/n*TAU+q*.3,t=[1.35,1.12,.85,.6,.36,.16][q];m.petal([Math.cos(a)*.03,.05+q*.025,Math.sin(a)*.03],[Math.cos(a)*Math.sin(t),Math.cos(t),Math.sin(a)*Math.sin(t)],[-Math.cos(a),.7,-Math.sin(a)],[.5,.47,.42,.36,.3,.25][q],[.42,.4,.36,.32,.28,.24][q],{row:q>3?1:0,prof:'round',curl:q<3?.45:-.5,cup:.45,r:4,k:4})}}},
 star(m){m.tube([[0,0,0],[0,.18,0]],[.02,.028],1,5);for(let i=0;i<5;i++){const a=i/5*TAU;m.petal([Math.cos(a)*.02,.17,Math.sin(a)*.02],pol(a,.28),up,.46,.26,{prof:'point',curl:.5,cup:.15,r:4,k:2})}m.ball([0,.18,0],.035,.03,2,6,3)},
 trumpets(m){for(let i=0;i<13;i++){const u=Math.sqrt((i+.4)/13),a=i*G,d=nm([Math.cos(a)*u*1.05,.9-.4*u,Math.sin(a)*u*1.05]);m.horn(d.map(v=>v*.08),add(d,[0,0,0]),.48,5,{flare:.9,neck:.6,w:.6,r0:.035,r1:.11})}for(let i=0;i<6;i++)m.petal([0,0,0],pol(i*1.05,.3),up,.18,.07,{row:4,prof:'point',r:2,k:1})},
 bells(m){m.tube([[0,0,0],[0,.5,0],[0,.95,0]],[.012,.01,.005],4,3);for(let i=0;i<44;i++){const u=(i+.5)/44,a=i*G,y=.12+.86*u,s=.16*(1-.35*u),c=[Math.cos(a)*.03,y,Math.sin(a)*.03],e=[Math.cos(a)*.75,-.25-.4*(1-u),Math.sin(a)*.75];m.tube([c,add(c,e,s*.45),add(c,e,s*.85),add(c,e,s)],[.006,.028,.026,.017].map(v=>v*1.0),m.R()<.7?0:1,5)}},
 bougain(m){for(let f=0;f<6;f++){const b=f*G,t=f?.75:.1,o=[Math.cos(b)*Math.sin(t)*.26,Math.cos(t)*.24,Math.sin(b)*Math.sin(t)*.26],d=nm(add(o,up,.12));m.tube([[0,0,0],o],[.006,.005],4,3);const g=m.ring([0,0,0],d,1),a0=m.R()*6;for(let i=0;i<3;i++){const e=g(a0+i*2.094);m.petal(o,add(d.map(v=>v*.9),e,.55),add(d.map(v=>v*.6),e,-1),.30,.24,{prof:'round',curl:.35,cup:.35,r:3,k:2})}m.tube([o,add(o,d,.15)],[.007,.01],7,4);m.bloom(add(o,d,.15),d,.05,5,{row:7,eye:0,r:1})}},
 lily(m){const o=[0,.10,0],head=(d,s,bud)=>{const g=m.ring([0,0,0],d,1),b=add(o,d,.10+.05*m.R());m.tube([o,b],[.012,.014],4,4);if(bud){m.tube([b,add(b,d,s*.18),add(b,d,s*.40),add(b,d,s*.56)],[.014,.036,.034,.006],1,6);return}for(let i=0;i<6;i++){const e=g(i*TAU/6+(m.R()-.5)*.12),q=i%2;m.petal(add(b,e,.012),add(d,e,.36),add(d.map(v=>v*.9),e,-1),s*(q?.62:.60),s*(q?.24:.17),{prof:'point',curl:1.55,cup:.28,r:9,k:4,ruf:q?1.5:1})}for(let i=0;i<6;i++){const e=g(i*TAU/6+.5),a=add(d,e,.20),p=add(b,a,s*.44);m.tube([b,add(b,a,s*.24),p],[.004,.004,.003],0,3);m.tube([add(p,e,-.018*s),add(p,e,.022*s)],[.007,.007],6,4)}m.tube([b,add(b,d,s*.52)],[.005,.004],3,3)};
  head(nm([.55,.80,.12]),1,0);head(nm([-.45,.85,.35]),.62,1);head(nm([-.1,.9,-.5]),.42,1)},
 canna(m){m.tube([[0,0,0],[.01,.4,0],[0,.9,.01]],[.016,.013,.006],4,5);for(let f=0;f<8;f++){const y=.16+.70*f/8,a=f*2.3+(m.R()-.5)*.5,d=nm([Math.cos(a)*.62,.95,Math.sin(a)*.62]),b=add([0,y,0],d,.03),g=m.ring([0,0,0],d,1),s=1-.35*(f/8);if(f>5){m.tube([b,add(b,d,.09*s),add(b,d,.20*s)],[.012,.020,.004],1,5);continue}m.tube([b,add(b,d,.10)],[.014,.020],4,5);const c=add(b,d,.09);for(let i=0;i<4;i++){const e=g(i*1.75+m.R()*.6),w=i<3?.17:.10;m.petal(add(c,e,.008),add(d,e,.30+.35*m.R()),add(d.map(v=>v*.7),e,-1),(.27+.05*m.R())*s,w*s,{prof:'round',curl:.5+1.0*m.R(),cup:.25,r:8,k:5,ruf:1.7})}for(let i=0;i<2;i++){const e=g(i*3+1);m.petal(c,add(d,e,.25),add(d,e,-1),.15*s,.035,{row:4,prof:'point',cup:.5,r:3,k:2})}}},
 spathe(m){const at=m.P.length/3,r=9,k=16;for(let i=0;i<=r;i++){const v=i/r;for(let e=0;e<=k;e++){const u=e/k*2-1,a=u*(Math.PI+.35*(1-v)),lip=.5+.5*Math.cos(a),w=.045+.085*v+.36*Math.pow(v,2.5)*(.60+.40*lip),y=v*(.62+.42*Math.pow(lip,1.6)*v)-.20*Math.pow(v,4)*(1-lip*.4);m.P.push(Math.cos(a)*w*(1+.55*lip*v*v),y,Math.sin(a)*w*(1-.02*u));m.U.push(v,(0+.5+u*.2)/ROWS)}}for(let i=0;i<r;i++)for(let e=0;e<k;e++){const A=at+i*(k+1)+e,B=A+k+1;m.I.push(A,A+1,B,B,A+1,B+1)}m.tube([[0,.05,0],[.0,.35,0],[.01,.62,0],[.015,.66,0]],[.026,.032,.026,.008],2,7)},
 /* a flat shield behind a bare spike, as on peace lily and anthurium */flag(m){const at=m.P.length/3,r=12,k=8;for(let i=0;i<=r;i++){const v=i/r,w=.36*Math.pow(Math.sin(Math.PI*Math.pow(v,.72)),.8)*(1-.25*v)+.004,y=.02+v*1.0-.10*Math.sin(Math.PI*Math.min(1,v*2.2))*(v<.45?1:0);for(let e=0;e<=k;e++){const u=e/k*2-1,b=v<.2?-.13*Math.abs(u)*(1-v/.2):0;m.P.push(-.05-.10*Math.sin(v*2.6)+.42*w*u*u+.05*v*v*v,y+b,u*w);m.U.push(v,(.5+u*.45)/ROWS)}}for(let i=0;i<r;i++)for(let e=0;e<k;e++){const A=at+i*(k+1)+e,B=A+k+1;m.I.push(A,A+1,B,B,A+1,B+1)}m.tube([[0,-.02,0],[.03,.12,0],[.07,.34,0],[.09,.52,0]],[.022,.042,.040,.014],2,7)},
 crane(m){const d=nm([1,.28,0]);m.tube([[0,-.02,0],[.12,.05,0],[.42,.14,0],[.86,.22,0]],[.035,.065,.045,.004],5,7);for(let f=0;f<3;f++){const x=.12+f*.11,b=[x,.10+x*.12,0];for(let i=0;i<3;i++){const s=(i-1)*.34;m.petal(b,[.22+f*.05-i*.12,1,s+.05*(f-1)],[1,-.2,s],.52-.05*f,.115,{prof:'point',curl:-.18,cup:.45,r:4,k:2})}m.petal(b,[.72,.75,.04*(f-1)],[-.7,.7,0],.40,.09,{row:1,prof:'point',cup:.7,r:4,k:2});m.petal(add(b,[.72,.75,0],.24),[.55,.75,.0],[-.7,.7,0],.17,.14,{row:1,prof:'point',cup:.3,r:2,k:2})}},
 iris(m){for(let q=0;q<2;q++)for(let i=0;i<3;i++){const a=(i+q*.5)/3*TAU;m.petal([0,.03,0],pol(a,.42),up,.52,q?.26:.33,{prof:'round',curl:.8,cup:.12,r:5,k:2});if(!q)m.petal([Math.cos(a)*.13,.115,Math.sin(a)*.13],pol(a,.2),up,.13,.08,{row:3,r:1,k:1})}for(let i=0;i<3;i++){const a=(i+.0)/3*TAU;m.petal([0,.05,0],pol(a,1.1),pol(a,-.6),.24,.09,{row:1,prof:'fan',curl:.5,r:3,k:2})}},
 plume(m){const bend=y=>[.17*y*y*y,y-.03*y*y*y,.03*Math.sin(y*3)];m.tube([bend(0),bend(.35),bend(.7),bend(.98)],[.008,.006,.004,.001],4,3);const n=470;for(let i=0;i<n;i++){const u=(i+.5)/n,a=i*G,out=i%5===0,y=.02+.92*u,w=.20*Math.pow(Math.sin(Math.PI*Math.min(1,.16+.80*u)),.75)*(.45+m.R()*.85)*(out?1.35:1),k=.34+.42*m.R()+(out?.2:0);m.petal(bend(y),[Math.cos(a)*k+.20*y,1.0-.15*u,Math.sin(a)*k],pol(a,-.4),w*1.6,out?.006:.009+.007*m.R(),{row:m.R()<.6?0:1,prof:'thread',curl:.7+m.R()*1.4+(out?.5:0),r:3,k:1})}},
 /* an ear of wheat: plump grains in two rows, each with a stiff beard that stands up along the ear */wheat(m){m.tube([[0,0,0],[.01,.5,0],[.03,.97,0]],[.014,.012,.004],4,3);for(let i=0;i<22;i++){const u=i/22,y=.03+.86*u,sd=i%2?1:-1,w=.055*Math.sin(Math.PI*Math.min(1,.22+.72*u));for(const e of[-1,0,1]){const c=[sd*(.030+w*.35)+.03*u*u,y,e*w*.75];m.petal(c,[sd*.32,.95,e*.30],[sd,.1,e*.7],.135,.036,{row:e?0:1,prof:'round',curl:-.25,r:3,k:2});m.petal([c[0]+sd*.03,c[1]+.10,c[2]*1.2],[sd*.20,1,e*.16],[sd,.1,e],.42+.14*m.R(),.0045,{row:0,prof:'thread',curl:.06,r:2,k:1})}}},
 /* marram: a dense, straight, spindle-shaped ear without beards */ear(m){m.tube([[0,0,0],[.01,.5,0],[.03,.97,0]],[.012,.010,.003],4,3);for(let i=0;i<190;i++){const u=(i+.5)/190,a=i*G,y=.02+.93*u,w=.050*Math.pow(Math.sin(Math.PI*Math.min(1,.14+.82*u)),.7);m.petal([Math.cos(a)*w*.5+.03*u*u,y,Math.sin(a)*w*.5],[Math.cos(a)*.24,1,Math.sin(a)*.24],pol(a,-.3),.085,.013,{row:i%3?0:1,prof:'round',curl:-.1,r:2,k:1})}},
 foxtail(m){const bend=y=>[.30*y*y*y,y*(1-.12*y*y),.03*Math.sin(y*4)];m.tube([bend(0),bend(.35),bend(.7),bend(.97)],[.012,.010,.008,.002],4,3);const n=260;for(let i=0;i<n;i++){const u=(i+.5)/n,a=i*G,y=.03+.95*u,L=.17*Math.pow(Math.sin(Math.PI*Math.min(1,.12+.80*u)),.6)*(.8+m.R()*.45);m.petal(bend(y),[Math.cos(a)*.75+.1*y,.8,Math.sin(a)*.75],pol(a,-.4),L,.010,{row:i%4?0:1,prof:'thread',curl:.2,r:2,k:1})}},
 seed(m){m.tube([[0,0,0],[0,.5,0],[0,.97,0]],[.007,.005,.002],4,3);for(let i=0;i<26;i++){const u=(i+.5)/26,a=i*G,y=.08+.86*u,L=.34*Math.pow(1-u*.9,.8),d=nm([Math.cos(a),.85+u,Math.sin(a)]),e=add([0,y,0],d,L);m.tube([[0,y,0],e],[.003,.002],4,3);for(let j=0;j<5;j++){const t=.35+.65*j/4;m.petal(add([0,y,0],d,L*t),add(d,[m.R()-.5,-.3,m.R()-.5],.9),up,.055,.016,{row:j%2,prof:'claw',r:2,k:1})}}},
 cattail(m){m.tube([[0,0,0],[0,.06,0]],[.012,.012],4,5);m.tube([[0,.06,0],[0,.08,0],[0,.3,0],[0,.60,0],[0,.62,0]],[.01,.062,.066,.062,.01],0,10);m.tube([[0,.62,0],[0,.72,0]],[.008,.008],4,4);m.tube([[0,.70,0],[0,.74,0],[0,.95,0],[0,1,0]],[.008,.022,.014,.002],1,6)},
 scales(m){m.tube([[0,-.02,0],[0,1,0]],[.010,.004],4,3);for(let i=0;i<9;i++){const u=i/9,a=i*2.7,y=.05+.9*u;const d=[Math.cos(a)*.35,1,Math.sin(a)*.35];for(let j=0;j<4;j++)m.petal([0,y+j*.03,0],[Math.cos(a+j*1.6)*.4,1,Math.sin(a+j*1.6)*.4],pol(a+j*1.6),.17,.07,{row:j%2,prof:'claw',cup:.6,r:2,k:1})}}};
const THIN=/^(tiers|pincushion|lavender|silk|brush|cyl|stamens|puff|plume|foxtail|wheat|ear|poker|raceme|spike|mop|panicle|bells|umbel|protea|proteacup)$/;
// the light version of a head, for whole trees in flower: about a sixth of the triangles, wider where some are left out
const geos=new Map;// lite 1 is the light version; lite 2 is for thousands of heads on a large tree: a loose tuft of petals in the outline of the head
const TALL=/^(tiers|lavender|silk|spike|poker|raceme|brush|cyl|pea|claw|bells|plume|foxtail|wheat|ear|seed|scales|panicle)$/;
function tuft(m,kind){const tall=TALL.test(kind),n=tall?24:20,w=kind==='panicle'?.24:kind==='brush'?.2:.11;for(let i=0;i<n;i++){const a=i*G,u=(i+.5)/n;if(tall){const y=.08+.88*u,r=w*(1-.75*u*u);m.petal([Math.cos(a)*r*.4,y-.05,Math.sin(a)*r*.4],[Math.cos(a),.45,Math.sin(a)],up,r*1.9+.05,w*1.5,{row:i%3?0:1,r:1,prof:'fan'})}else{const d=m.sph(i,n,.72);m.petal([d[0]*.12,.25+d[1]*.12,d[2]*.12],add(d,[m.R()-.5,m.R()-.5,m.R()-.5],.5),add(up,d,-.6),.36,.30,{row:i%3?0:1,r:1,prof:'fan'})}}}
export function headGeo(kind,lite){const key=kind+(lite>1?'-b':lite?'-l':'');if(lite>1&&!geos.has(key)){const L=headGeo(kind,1).index.count/3,on=Math.max(1,Math.round(L/(TALL.test(kind)?110:90))),m=maker(kind.length*77+kind.charCodeAt(0),{on:L<130?0:on,w:Math.min(2.6,.75+.42*on)*(THIN.test(kind)?1.5:1),b:1});MAKE[kind](m);const g=new THREE.BufferGeometry;g.setAttribute('position',new THREE.Float32BufferAttribute(m.P,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(m.U,2));g.setIndex(m.I);g.computeVertexNormals();geos.set(key,g)}if(geos.has(key))return geos.get(key);const m=maker(kind.length*77+kind.charCodeAt(0),lite?{on:THIN.test(kind)?3:0,w:THIN.test(kind)?1.6:1}:null);MAKE[kind](m);const g=new THREE.BufferGeometry;g.setAttribute('position',new THREE.Float32BufferAttribute(m.P,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(m.U,2));g.setIndex(m.I);g.computeVertexNormals();/* fluff has no hard faces: it takes the light as a soft body */if(/^(plume|foxtail)$/.test(kind)){const P=g.attributes.position.array,N=g.attributes.normal.array;for(let i=0;i<P.length;i+=3){const y=P[i+1],bx=kind==='plume'?.14*y*y:.30*y*y*y;let a=P[i]-bx,b=.05,c=P[i+2];const l=Math.hypot(a,c)||1e-6;a=a/l*.75+N[i]*.25;b=.62+N[i+1]*.15;c=c/l*.75+N[i+2]*.25;const q=Math.hypot(a,b,c)||1;N[i]=a/q;N[i+1]=b/q;N[i+2]=c/q}}geos.set(key,g);return g}
// paint: a pale or deep base running to the tip colour, with fine veins; three colours are given and the rest follow
const paints=new Map;export function paintTex(kind,a,b,c){const key=[kind,a,b,c].join();if(paints.has(key))return paints.get(key);const W=256,HR=64,H=ROWS*HR,cv=document.createElement('canvas');cv.width=W;cv.height=H;const x=cv.getContext('2d'),d=x.createImageData(W,H),hf=new Float32Array(W*H),C=h=>{const v=parseInt(h.slice(1),16);return[v>>16,v>>8&255,v&255]},A=C(a),B=C(b),E=C(c),dark=(v,k)=>v.map(e=>e*k),wh=(v,k)=>v.map(e=>e+(255-e)*k),R=rng(3);
  const deep=/hibis|iris/.test(kind),rows=[[kind==='lily'?E:deep?dark(E,.75):wh(A,.18),kind==='lily'?mix(E,A,.75):A,A],[wh(B,.1),B,B],[dark(E,.8),E,wh(E,.1)],[E,wh(E,.15),wh(E,.25)],[[92,112,52],[104,124,60],[112,132,70]],[dark(A,.55).map((v,i)=>v*.5+[70,84,42][i]*.5),dark(A,.7).map((v,i)=>v*.6+[96,104,58][i]*.4),dark(A,.85)],[dark(A,.55),dark(A,.6),dark(A,.65)],[[222,219,208],[224,221,211],[216,213,198]]];
  if(kind==='crane')rows[5]=[[104,118,74],[112,122,76],[176,72,58]];
  for(let j=0;j<H;j++){const row=ROWS-1-(j/HR|0),r=rows[row],ac=((j%HR)+.5)/HR*2-1,cross=Math.max(-1,Math.min(1,ac/.46)),leafy=row<2||row===5;for(let i=0;i<W;i++){const t=i/(W-1),k=deep&&!row?Math.min(1,t*3.2):t<.5?t*2:1,p=k<1?mix(r[0],r[1],k):mix(r[1],r[2],(t-.5)*2),fan=cross*(1.15-.45*t),w0=.45*n1(t*5,row)+.2*n1(t*13,row+3),vn=leafy?Math.min(1,Math.pow(Math.max(0,Math.cos((fan*4.5+w0)*Math.PI)),7)*(1-.35*t)+Math.pow(Math.max(0,Math.cos((fan*10+w0*2.3)*Math.PI)),7)*.55*ss(.25,.6,t)):0,thr=leafy&&!deep?.10*(1-ss(0,.55,t)):0,crk=leafy?n1(cross*7+t*2.2,row+40)*.6+n1(cross*15+t*4,row+50)*.4:0,mid=leafy?Math.exp(-((cross/.16)**2))*(1-t*.6):0,big=n1(t*3+7,row*3+1)*.05+n1(cross*2+t*5,row+20)*.05,q=(1+big*1.5+.05*crk+.05*(R()-.5))*(1-.17*vn-.08*mid-thr+.07*cross*cross*(leafy?1:0));hf[j*W+i]=crk*.55-vn*.5-mid*.3+(leafy?0:(R()-.5)*.8);for(let e=0;e<3;e++){const c=p[e]*(q-(e===1?.05*vn:0));d.data[(j*W+i)*4+e]=Math.max(0,Math.min(255,c))}d.data[(j*W+i)*4+3]=255}}
  x.putImageData(d,0,0);const t=new THREE.CanvasTexture(cv);t.colorSpace=THREE.SRGBColorSpace;t.generateMipmaps=false;t.minFilter=THREE.LinearFilter;{const c2=document.createElement('canvas');c2.width=W;c2.height=H;const y=c2.getContext('2d'),D=y.createImageData(W,H);for(let j=0;j<H;j++)for(let i=0;i<W;i++){const o=j*W+i,dx=(hf[j*W+Math.min(W-1,i+1)]-hf[j*W+Math.max(0,i-1)])*.9,dy=(hf[Math.min(H-1,j+1)*W+i]-hf[Math.max(0,j-1)*W+i])*.9,m=Math.hypot(dx,dy,1);D.data[o*4]=(-dx/m*.5+.5)*255;D.data[o*4+1]=(dy/m*.5+.5)*255;D.data[o*4+2]=(1/m*.5+.5)*255;D.data[o*4+3]=255}y.putImageData(D,0,0);t.nm=new THREE.CanvasTexture(c2);t.nm.generateMipmaps=false;t.nm.minFilter=THREE.LinearFilter}if(paints.size>30)paints.delete(paints.keys().next().value);paints.set(key,t);return t}
// what each plant carries: head, size in mm, petal, second and centre colour, then for trees and shrubs the share of the crown covered,
// for tufts and rosettes how many stalks; stalk length against the height of the plant; which way it faces; 1 when it is grown for its flowers
export const FL0={kind:'',a:'#eef0d8',b:'#f4f1e2',c:'#d9b13b',cover:.12,stalk:0,arms:1,bare:1};
const T=`Handroanthus serratifolius|trumpets|95|f7ca14 f5bb0c e08a10|.9|0|up|1
Handroanthus|trumpets|95|f2c21c f0b414 e08a10|.45|0|up|0
Handroanthus impetiginosus|trumpets|95|d66aa8 c85a9a f0d060|.45|0|up|0
Brownea|mop|170|e0352c d82a24 f0c040|.05|0|hang|1
Palicourea|bract|85|d81e1a c01814 f0e8d0|.30|0|up|1
Palicourea guianensis|panicle|170|f0b024 f0c83c d85a18|.20|0|up|1
Warszewiczia|bract|230|d41c18 e83020 f0b030|.22|0|up|1
Triplaris|panicle|230|c85a62 d8747a e8a8a0|.30|0|up|1
Parkia|puff|55|8a1c20 a82c28 c87a50|.05|0|hang|0
Samanea|puff|50|e08aa0 f0c8d0 f4e8e0|.10|0|up|0
Costus|cyl|95|c8281c d83a24 f0b838|1|.4|up|1
Renealmia|raceme|230|d83018 e86428 f0c84c|1|.7|up|1
Aechmea|raceme|200|d8401c e8641c f0d040|1|.9|up|1
Guzmania|bract|125|d8281c e8482a f0e4a0|1|.42|up|1
Heliconia rostrata|claw|420|d0241c e03a20 f0c428|3|.78|hang|1
Heliconia bihai|claw|330|c8241c dc4a20 e8b83c|3|.8|up|1
Heliconia psittacorum|claw|120|e8641c f08a2c 2c5a28|2|.85|up|1
Calathea|cyl|180|8f6a34 a8803c d8b040|2|.62|up|1
Calathea crotalifera|cyl|190|c8a02c d8b83c e8d060|2|.6|up|1
Bixa|hibis|50|e8b0c0 f0c8d4 c85a80|.10|0|up|0
Couroupita|hibis|60|d8705c e89a80 f0c040|0|0|out|0
Cecropia|cyl|110|b8b48c c8c49c a8a478|.10|0|hang|0
Hevea|panicle|90|e8e4b0 f0ecc0 d8d090|.20|0|hang|0
Protea cynaroides|protea|235|e58f8c f8ece2 f1ded2|.17|0|up|1
Protea|proteacup|95|dd7c86 f3ded0 f4ead8|.10|0|up|1
Leucospermum|pincushion|105|ee7d1f e2551c f7d24a|.26|0|up|1
Leucadendron argenteum|bract|34|b9bd9a a9ae8c 8a8a5a|.06|0|up|0
Leucadendron|bract|75|d8cf74 cfc25e 9a8a3a|.35|0|up|1
Banksia|cyl|130|dba53a c98f34 8a6a2c|.06|0|up|1
Callistemon|brush|105|c51f2d c51f2d e8c04a|.30|0|out|1
Melaleuca|brush|50|f2ecd8 f2ecd8 e6d69a|.22|0|out|0
Metrosideros|stamens|80|c21d28 c21d28 e8c04a|.6|0|up|0
Grevillea|claw|90|d2402f e58a4a d2402f|.10|0|out|0
Hakea|puff|40|efc7d0 efc7d0 f7e9c8|.10|0|out|0
Corymbia ficifolia|stamens|85|dd3328 dd3328 f0cf60|.36|0|up|1
Corymbia|stamens|45|f3edd6 f3edd6 e6d69a|.10|0|out|0
Eucalyptus|stamens|45|f3edd6 f3edd6 e6d69a|.09|0|out|0
Syzygium|stamens|60|f4f0e0 f4f0e0 e6d69a|.10|0|out|0
Acacia|mimosa|70|f3c51c f3c51c f3c51c|.75|0|out|0
Vachellia|thornball|48|f4c93c f0bd2c d9991c|.13|0|out|0
Vachellia sieberiana|thornball|48|f6efd2 f3e9c0 e2cf8c|.13|0|out|0
Vachellia tortilis|thornball|42|f5eed4 f1e7c2 dfc98a|.15|0|out|0
Vachellia nilotica|thornball|50|f3bf26 efb41e d08f14|.12|0|out|0
Vachellia karroo|thornball|56|f3bb22 efae1a cf8a12|.22|0|out|0
Vachellia robusta|thornball|52|f5edd2 f0e4bc dcc584|.12|0|out|0
Faidherbia|brush|80|f1ebcf eee4be d8c78c|.08|0|out|0
Senegalia|brush|70|f3eed6 f3eed6 e9dca8|.18|0|out|0
Albizia|puff|45|f1dfd2 e58aa0 e58aa0|.16|0|up|0
Calliandra|puff|60|cf2338 cf2338 f0d060|.18|0|out|0
Jacaranda|panicle|260|8a78c8 a596d6 e8e2f4|.75|0|out|0
Paulownia|panicle|300|b59bd0 c9b6dd f0e6c0|.4|0|up|0
Catalpa|panicle|220|f6f2ee f0e6ee e5b53a|.3|0|up|0
Aesculus|panicle|210|f5efe6 f2dcd2 e08a5a|.28|0|up|0
Lagerstroemia|panicle|210|d9528c e47aa6 f0d060|.42|0|up|0
Syringa|panicle|170|a588cc bda6dc f0e6a0|.32|0|up|0
Buddleja|panicle|190|8d62b8 a67fca e88a3a|.24|0|up|0
Ligustrum|panicle|110|f5f1e2 f5f1e2 e6dca0|.24|0|up|0
Nandina|panicle|190|f7f3ea f7f3ea e8d060|.10|0|up|0
Calodendrum|panicle|190|e39fc0 f0c6da b2487e|.42|0|up|0
Cotinus|panicle|220|cfa6a0 dcbdb4 c08a80|.3|0|up|0
Koelreuteria|panicle|280|f2cb3a f2cb3a d8762a|.36|0|up|0
Brachychiton acerifolius|panicle|220|d2281e d2281e f0c060|.55|0|out|0
Erythrina|claw|190|d3271c e24a26 d3271c|.30|0|up|0
Delonix|trumpets|150|dc2f1b e8542a f3c94a|.42|0|up|0
Spathodea|trumpets|180|e2481c e2481c f3c94a|.2|0|up|0
Tipuana|pea|130|f0b429 f0b429 c65a28|.32|0|out|0
Laburnum|pea|220|f3cf33 f3cf33 c99a28|.4|0|hang|0
Virgilia|pea|80|cf8bbd e2b4d4 8c3f78|.38|0|out|0
Bolusanthus|pea|180|7a6fc4 9a92d6 f0ecf6|.4|0|hang|0
Robinia|pea|150|f6f3e8 f6f3e8 e6d060|.28|0|hang|0
Podalyria|pea|50|cf8cc0 e8c2dc 8c3f78|.18|0|out|0
Cercis|pea|55|c2569c d47ab0 9c3a78|.9|0|out|0
Indigofera|pea|90|cf6a9c e29abd a84070|.24|0|up|0
Polygala|pea|60|9a3f9c b566b4 f4eef4|.26|0|up|1
Tecomaria|trumpets|95|ec6a1c ec6a1c f2c050|.18|0|up|1
Tecoma capensis|trumpets|95|ec6a1c ec6a1c f2c050|.18|0|up|1
Tecoma|trumpets|95|f2c41e f2c41e d98a1a|.24|0|up|1
Bougainvillea|bougain|95|c4246c d23e86 f6f2e6|1|0|out|1
Plumbago|corymb|75|8fb0e6 a8c4ee 7a94c8|.50|0|up|1
Hydrangea|mop|180|8ea2dc b09ad6 dfe6c0|.42|0|up|1
Hibiscus|hibis|115|d5283c d5283c 7c1020|.09|0|out|1
Rosa|double|75|d63a58 e2607a f0c8a0|.12|0|up|1
Camellia|double|85|d5385c dc5474 f0c050|.10|0|out|0
Gardenia|double|75|f8f4e6 f6efd8 efe2b0|.07|0|out|0
Magnolia grandiflora|tulip|210|f8f4e6 f8f4e6 d8c68a|.05|0|up|0
Magnolia|tulip|130|eab6c6 f6e2e6 c8b46a|.30|0|up|0
Rhododendron|trumpets|130|c255a4 d277b6 7c2a68|.28|0|up|0
Nerium|trumpets|105|e8688f f0a0b8 f6d8a8|.20|0|up|1
Prunus|corymb|55|f7dde4 f9ebee d88a9a|.9|0|out|0
Malus|corymb|60|f8e2e6 f0b8c6 e8d060|.8|0|out|0
Pyrus|corymb|55|fbf8f2 fbf8f2 c86a7a|.45|0|out|0
Crataegus|corymb|50|faf6ee faf6ee d88a8a|.4|0|out|0
Pyracantha|corymb|45|faf6ee faf6ee e8d8a0|.35|0|out|0
Cotoneaster|corymb|40|f8eeea f0d8d8 d88a8a|.25|0|out|0
Viburnum|corymb|85|f9f5ec f4e6e2 e8dca0|.28|0|up|0
Photinia|corymb|115|f9f5ec f9f5ec e8dca0|.20|0|up|0
Pentas|corymb|80|d8466a e2708a f0e0e0|.3|0|up|1
Ixora|corymb|100|e2512a ea7040 f0b050|.3|0|up|1
Lantana|corymb|45|e88a2a e2506a f3cf3a|.3|0|up|1
Dombeya|corymb|80|faf4ea f6e8e2 e8b8a0|.35|0|out|0
Carissa|star|52|fbfaf5 fbfaf5 efe6c0|.05|0|out|1
Murraya|star|30|faf8f0 faf8f0 e8dc90|.2|0|out|0
Jasminum|star|32|fbf9f4 f0c8d4 e8dc90|.25|0|out|1
Trachelospermum|star|28|fbf9f2 fbf9f2 e8dc90|.3|0|out|1
Plumeria|star|80|fbf6e8 fbf6e8 f3c83a|.2|0|up|0
Lavandula stoechas|lavender|46|6a4a9c 8a62b4 6a4a9c|.45|.20|up|1
Lavandula|lavender|66|7d6cb8 9484c8 6b5f8c|.48|.24|up|1
Salvia leucantha|spike|200|7a4a9c f0ecf4 7a4a9c|.40|.22|up|1
Salvia rosmarinus|spike|20|8f98cc b4bce0 8f98cc|.05|0|up|1
Salvia|spike|150|4a55b8 6a74cc e8e8f4|.25|.16|up|1
Leonotis|tiers|300|e07428 e8843a d85a18|.12|.12|up|1
Veronica|spike|90|8f7cc6 e2dcf0 8f7cc6|.35|0|up|1
Hebe|spike|80|8f7cc6 e2dcf0 8f7cc6|.35|0|up|1
Rosmarinus|spike|45|8c9cdc a8b4e6 f0f0fa|.30|0|up|0
Westringia|star|22|f0edf6 e2dcee c8a0c8|.22|0|out|0
Echium candicans|spike|330|5660c2 7a6cc8 d8607a|.32|0|up|1
Echium pininana|spike|1500|6a70c8 8a7cd0 d8607a|.6|0|up|1
Erica|bells|70|d2659a e08ab4 f0d0dc|.60|0|up|1
Calluna|bells|60|b87ac0 c896cc f0e0f0|.6|0|up|1
Coleonema|corymb|22|e6a6c8 f0c6dc c86a98|.45|0|out|1
Agathosma|corymb|22|e8c6dc f0e0ea c87aa0|.35|0|up|0
Metalasia|corymb|40|f6f0e8 f0dcd8 c8a070|.55|0|up|1
Eriocephalus|corymb|24|f8f4ee f8f4ee a8486a|.5|0|out|1
Euryops|daisy|50|f6c51c f6c51c e2a216|.22|.10|up|1
Osteospermum|daisy|32|f5c21f f5c21f d89a18|.12|.04|up|1
Chrysanthemoides|daisy|32|f5c21f f5c21f d89a18|.12|.04|up|1
Argyranthemum|daisy|45|faf8f2 faf8f2 efbe2a|.30|.08|up|1
Arctotis|daisy|75|f6efe6 e88a3a 5a3a2a|.12|.3|up|1
Gazania|daisy|65|f0961c f0961c 7a3a18|.12|.6|up|1
Carpobrotus|vygie|88|ead65c e8cb58 f0dc78|.06|.6|up|1
Delosperma|vygie|35|d8489c d8489c efd060|.25|.6|up|1
Lampranthus|vygie|40|d8489c d8489c efd060|.3|.6|up|1
Drosanthemum|vygie|22|d678b4 d678b4 efd060|.35|.6|up|1
Felicia|daisy|32|6a8adc 6a8adc efbe2a|.2|.12|up|1
Pelargonium|corymb|75|dc6a9c e890b8 f0c0d4|.16|.10|up|1
Heliotropium|corymb|80|6a4a9c 8a6ab8 f0e8f4|.25|.02|up|1
Strelitzia reginae|crane|210|ef7a1a 2c3fa8 ef7a1a|7|1.02|up|1
Strelitzia nicolai|crane|380|f3efe6 6a78c0 3a3a48|2|.12|out|0
Strelitzia|crane|300|f3efe6 6a78c0 3a3a48|2|.12|out|0
Aloe arborescens|raceme|280|e2481c f0a040 f3c83a|1|.75|up|1
Aloe maculata|raceme|130|ea6a28 f09a4a f3c83a|2|1.9|up|1
Aloe|raceme|480|df4a1c ee8a34 f3c23a|1|.78|up|1
Aloidendron|panicle|240|f0c22a f0c22a e8a020|.25|0|up|0
Agapanthus|umbel|190|6878cf 8c9ade c8d0f2|9|1.75|up|1
Kniphofia|poker|180|ea4f1c f2be3a f2be3a|6|1.45|up|1
Watsonia|pea|420|d56fb0 e79acb f3d4e6|7|1.25|up|1
Gladiolus|pea|380|e07a8a ec9caa f0d0c0|5|1.25|up|1
Dietes grandiflora|iris|85|fbf9f4 9a86cc eeb422|14|1.05|up|1
Dietes|iris|65|fbf9f4 7a86cc eeb422|14|1.05|up|1
Iris|iris|100|5c56b4 7c74c8 eeb422|6|1.05|up|1
Clivia|umbel|190|ec6a1e f09a3a f3cc4a|3|.95|up|1
Crinum|umbel|240|f6ecee f0c0d0 e8c060|2|1.2|up|1
Hemerocallis|lily|150|dd7a34 b8a24a f2c84a|10|1.2|up|1
Zantedeschia|spathe|160|fbf9f2 fbf9f2 efc32a|7|1.12|up|1
Canna|canna|330|dc4526 c2623a f3c83a|1|.5|up|1
Heliconia|claw|300|d8301c e2512a f3c83a|3|.8|up|1
Phormium|panicle|600|8a3a2a a0503a c87040|2|1.6|up|0
Xanthorrhoea|cyl|1100|d9cfa6 a89868 e8e0c0|1|.45|up|0
Yucca|panicle|900|f6f2e4 f2ecd4 e8e4c0|1|.2|up|0
Cordyline|panicle|700|f4efe0 f0e8d0 e8e0c0|2|.05|up|0
Doryanthes|mop|400|c8281e c8281e 7a2a1a|1|2|up|0
Cortaderia|plume|560|c4ad86 b39a74 b89f78|30|1.0|up|1
Pennisetum setaceum|foxtail|240|c08a92 d8b0b0 c8a0a0|60|.98|up|1
Pennisetum|foxtail|170|d8c8a8 c8a890 c8a880|50|1|up|1
Miscanthus|silk|270|b9a08c c9b8a2 a88c70|30|1.10|up|1
Typha|cattail|230|5e3a1f b08a50 5e3a1f|8|1.0|up|1
Phragmites|plume|320|a88a6a c0a888 a88a6a|30|1|up|1
Themeda|seed|210|a4502c 8a5a30 b06a3a|60|1.15|up|1
Imperata|foxtail|160|f3eee2 e8e0d0 e8e0d0|40|1|up|1
Eragrostis|seed|260|c8a878 a89060 c8a878|60|1.05|up|1
Aristida|seed|200|cdb88a b8a070 cdb88a|50|1.05|up|1
Stipa|plume|250|e2d4ac efe6ca e2d4ac|50|1.05|up|1
Elegia|scales|70|7a4a22 b07a3a 7a4a22|200|1|up|1
Chondropetalum|scales|55|5a3a20 8a5a2a 5a3a20|200|1|up|1
Thamnochortus|scales|90|b08a50 d8b878 b08a50|180|1|up|1
Restio|scales|45|8a5a2a b07a3a 8a5a2a|200|1|up|1
Cyperus|seed|120|a8783a c89a58 a8783a|14|1|up|1
Juncus|scales|45|7a5a30 a08048 7a5a30|60|.95|up|1
${FLOWG}
${FLOWERW}`.split('\n').map(l=>{const[n,k,s,c,v,st,f,on]=l.split('|'),h=c.split(' ').map(x=>'#'+x);return{n,kind:k,size:+s,a:h[0],b:h[1],c:h[2],cover:+v,stalk:+st,face:f,on:+on}});
const by=new Map(T.map(e=>[e.n,e]));
// other plants follow their family, in the colour and size on record
const FAM={Aizoaceae:['vygie',4,.2],Crassulaceae:['corymb',2.4,.12],Asteraceae:['daisy',2.2,.16],Fabaceae:['pea',4,.16],Myrtaceae:['stamens',2.6,.14],Proteaceae:['claw',2.5,.1],Ericaceae:['bells',5,.35],Lamiaceae:['spike',7,.2],Malvaceae:['hibis',1.2,.08],Rubiaceae:['star',1.1,.12],Apocynaceae:['star',1.1,.14],Rutaceae:['star',1.1,.12],Rosaceae:['corymb',4,.25],Oleaceae:['panicle',9,.18],Bignoniaceae:['trumpets',2,.2],Acanthaceae:['spike',5,.14],Verbenaceae:['corymb',5,.2],Scrophulariaceae:['spike',6,.18],Solanaceae:['star',1.2,.12],Goodeniaceae:['star',1.2,.14],Dilleniaceae:['hibis',1.1,.12],Thymelaeaceae:['corymb',3,.25],Boraginaceae:['corymb',6,.14],Campanulaceae:['star',1.1,.12],Iridaceae:['iris',1.3,8],Asphodelaceae:['raceme',12,3],Hemerocallidaceae:['panicle',14,3],Amaryllidaceae:['umbel',4,3],Orchidaceae:['pea',6,2],Haemodoraceae:['corymb',4,5],Asparagaceae:['spike',14,3],Poaceae:['seed',0,30,170],Cyperaceae:['scales',0,30,45],Restionaceae:['scales',0,160,45],Juncaceae:['scales',0,30,40],Magnoliaceae:['tulip',1.6,.12],Theaceae:['double',1.2,.08],Meliaceae:['panicle',12,.16],Sapindaceae:['panicle',12,.16],Anacardiaceae:['panicle',14,.16],Araliaceae:['umbel',10,.1],Apiaceae:['corymb',12,.2],Araceae:['spathe',1.6,2],Cactaceae:['daisy',1.1,.05],Aizoaceae:['daisy',1.4,.2]};
const FC={white_cream:'faf6ea f2ead2 e6cf7a',blue_purple:'7a6cc0 9a8ed4 efd060',yellow_orange:'f2bf22 f0a62a d98a1a',green:'b9c67a a8b86a d8d08a',red_brown:'b8402a c8603a e8b050',pink:'dc7aa4 e8a0be f0d8a0',black:'3a2a2a 5a3a3a 8a6a4a',pink_purple:'b85aa8 c880b8 f0d8a0',yellow_green:'ccc85a bcc060 d8d08a'};
export function flowerOf(o,tree){const g=o.name.split(' ')[0],e=by.get(o.name)||by.get(g);if(e&&!e.cover)return null;if(e)return{kind:e.kind,size:e.size,a:e.a,b:e.b,c:e.c,cover:e.cover,stalk:e.stalk,face:e.face,on:e.on,bare:/^(Jacaranda|Cercis|Erythrina|Handroanthus|Tabebuia|Bombax|Brachychiton acerifolius|Paulownia)/.test(o.name)?.12:/^(Prunus (?!laurocerasus|africana|lusitanica)|Magnolia (?!grandiflora)|Malus|Pyrus)/.test(o.name)?.25:1};const f=FAM[o.family];if(!f||o.gym)return null;const[k,m,v,s]=f,col=(FC[o.fcol]||(m?'f6f0e2 eee4cc e6cf7a':'c8b080 a89060 c8b080')).split(' ').map(x=>'#'+x),big=v>1;if(tree&&big)return null;const size=Math.min(300,Math.max(8,s||(o.fl||12)*m));return{kind:k,size,a:col[0],b:col[1],c:col[2],cover:big?v:tree?v:Math.max(5,Math.round(v*40)),stalk:big||!tree?1.08:0,face:big||!tree?'up':'out',on:0}}
