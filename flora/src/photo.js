// Photo to tree: finds the tree in a photo, measures its outline, and searches growth settings that reproduce it.
import{grow,measure}from'./engine.js';
export const BANDS=24,GX=48,GY=48;
// ---------- cut the tree out: colour statistics inside the box against outside it, refined in a loop
export function segment(img,box,strokes=[],W=400){const k=Math.min(1,W/Math.max(img.width,img.height)),w=Math.max(8,Math.round(img.width*k)),h=Math.max(8,Math.round(img.height*k)),c=document.createElement('canvas');c.width=w;c.height=h;const x=c.getContext('2d',{willReadFrequently:true});x.drawImage(img,0,0,w,h);const d=x.getImageData(0,0,w,h).data,N=w*h;
  const x0=box[0]*w,x1=box[2]*w,y0=box[1]*h,y1=box[3]*h,cx=(x0+x1)/2,cy=(y0+y1)/2,rx=(x1-x0)/2,ry=(y1-y0)/2,bin=new Uint16Array(N),fix=new Int8Array(N),pr=new Float32Array(N);let p=new Float32Array(N);
  for(let i=0;i<N;i++){bin[i]=(d[i*4]>>4)<<8|(d[i*4+1]>>4)<<4|d[i*4+2]>>4;const X=i%w,Y=(i/w)|0;if(X<x0||X>x1||Y<y0||Y>y1){fix[i]=-1;p[i]=0}else{const e=Math.hypot((X-cx)/rx,(Y-cy)/ry);pr[i]=e<.55?1:e<1?.2:-1.1;p[i]=e<.7?.85:e<1?.55:.15}}
  for(const s of strokes){const R=s.r*w;for(const[a,b]of s.p){const X=a*w,Y=b*h;for(let j=Math.max(0,Y-R|0);j<Math.min(h,Y+R);j++)for(let i=Math.max(0,X-R|0);i<Math.min(w,X+R);i++)if(Math.hypot(i-X,j-Y)<=R)fix[j*w+i]=s.add?2:-2}}
  // backdrops are layered: sky, hills and ground at a given height look alike on both sides of the tree
  const row=new Float32Array(N),L=Math.max(2,Math.min(x0,w)|0),R=Math.min(w-3,Math.max(0,x1|0)),mean=(a,b,y)=>{const v=[0,0,0];let n=0;for(let i=a;i<b;i++){const o=(y*w+i)*4;for(let e=0;e<3;e++)v[e]+=d[o+e];n++}return v.map(q=>q/Math.max(1,n))};
  for(let y=0;y<h;y++){const a=mean(0,L,y),b=mean(R+1,w,y);for(let i=0;i<w;i++){const o=(y*w+i)*4,u=i/w,c=[0,1,2].map(e=>d[o+e]-(a[e]*(1-u)+b[e]*u)),da=Math.hypot(d[o]-a[0],d[o+1]-a[1],d[o+2]-a[2]),db=Math.hypot(d[o]-b[0],d[o+1]-b[1],d[o+2]-b[2]);row[y*w+i]=Math.max(-3.5,Math.min(2.5,(Math.min(Math.hypot(...c),da,db)-26)/9))}}
  const soft=H=>{const o=new Float32Array(4096);for(let r=0;r<16;r++)for(let g=0;g<16;g++)for(let b=0;b<16;b++){const v=H[r<<8|g<<4|b];if(!v)continue;for(let a=-1;a<2;a++)for(let e=-1;e<2;e++)for(let f=-1;f<2;f++){const R=r+a,G=g+e,B=b+f;if(R<0||G<0||B<0||R>15||G>15||B>15)continue;o[R<<8|G<<4|B]+=v*(a||e||f?.12:1)}}return o};
  const blur=(s,r)=>{const o=new Float32Array(N),q=new Float32Array(N);for(let y=0;y<h;y++){let a=0;for(let i=-r;i<=r;i++)a+=s[y*w+Math.min(w-1,Math.max(0,i))];for(let i=0;i<w;i++){o[y*w+i]=a/(2*r+1);a+=s[y*w+Math.min(w-1,i+r+1)]-s[y*w+Math.max(0,i-r)]}}for(let i=0;i<w;i++){let a=0;for(let y=-r;y<=r;y++)a+=o[Math.min(h-1,Math.max(0,y))*w+i];for(let y=0;y<h;y++){q[y*w+i]=a/(2*r+1);a+=o[Math.min(h-1,y+r+1)*w+i]-o[Math.max(0,y-r)*w+i]}}return q};
  for(let t=0;t<8;t++){const f=new Float32Array(4096),b=new Float32Array(4096);let sf=0,sb=0;for(let i=0;i<N;i++){const v=fix[i]>0?1:fix[i]<0?0:p[i],e=Math.abs(fix[i])===2?6:1;f[bin[i]]+=v*e;b[bin[i]]+=(1-v)*e;sf+=v*e;sb+=(1-v)*e}const F=soft(f),B=soft(b);
    const q=new Float32Array(N);for(let i=0;i<N;i++)q[i]=fix[i]<0?0:fix[i]>0?1:1/(1+Math.exp(-(Math.log((F[bin[i]]/sf+2e-6)/(B[bin[i]]/sb+2e-6))*.9+row[i]+pr[i]*(t<4?.8:.3))));p=blur(q,Math.max(1,Math.round(w/200)))}
  const m=new Uint8Array(N);for(let i=0;i<N;i++)m[i]=fix[i]===2?1:fix[i]<0?0:p[i]>.5?1:0;
  // keep the main body and sizeable neighbours
  const id=new Int32Array(N),sz=[0],st=new Int32Array(N);for(let i=0;i<N;i++){if(!m[i]||id[i])continue;const n=sz.length;let a=0,z=0;st[a++]=i;id[i]=n;while(a){const j=st[--a];z++;const X=j%w;for(const q of[X&&j-1,X<w-1&&j+1,j-w,j+w])if(q&&q>0&&q<N&&m[q]&&!id[q]){id[q]=n;st[a++]=q}}sz.push(z)}
  const big=Math.max(...sz),main=sz.indexOf(big);let ml=w,mr=0;for(let i=0;i<N;i++)if(id[i]===main){ml=Math.min(ml,i%w);mr=Math.max(mr,i%w)}const out=new Set;for(let i=0;i<N;i++)if(m[i]&&id[i]!==main&&(i%w<ml-w*.01||i%w>mr+w*.01))out.add(id[i]);for(let i=0;i<N;i++)if(m[i]&&fix[i]!==2&&(sz[id[i]]<big*.02||out.has(id[i])&&sz[id[i]]<big*.6))m[i]=0;shadow(m,w,h,fix);return{m,w,h,d}}
// a shadow on the ground flares out below a narrower stem: follow the stem down and drop the rest
function shadow(m,w,h,fix){let top=-1,bot=-1;const wd=[];for(let y=0;y<h;y++){let n=0;for(let x=0;x<w;x++)n+=m[y*w+x];wd.push(n);if(n){if(top<0)top=y;bot=y}}if(top<0)return;const H=bot-top,s=y=>{let a=0,n=0;for(let i=Math.max(0,y-2);i<=Math.min(h-1,y+2);i++){a+=wd[i];n++}return a/n};
  let nk=-1,nv=1e9;for(let y=Math.round(top+H*.55);y<bot-H*.02;y++){const v=s(y);if(v<nv&&v>0){nv=v;nk=y}}if(nk<0)return;let lo=0;for(let y=nk;y<=bot;y++)lo=Math.max(lo,s(y));if(lo<nv*1.9)return;
  let a=0,b=0,best=0,run=0;for(let x=0;x<=w;x++){if(x<w&&m[nk*w+x])run++;else{if(run>best){best=run;a=x-run;b=x}run=0}}
  // keep a short foot under the narrowest point, about as deep as the stem is wide
  const foot=nk+Math.max(3,Math.round((b-a)*1.2));for(let y=nk;y<=bot;y++){const k=(y-nk)*.3,l=a-k-2,r=b+k+2;for(let x=0;x<w;x++){const i=y*w+x;if(m[i]&&(x<l||x>r||y>foot)&&fix[i]!==2)m[i]=0}}}

// ---------- measurements off the outline, as shares of tree height
export function measureMask(s){const{m,w,h,d}=s,rows=[];let tot=0;for(let y=0;y<h;y++){let n=0;for(let x=0;x<w;x++)n+=m[y*w+x];rows.push(n);tot+=n}
  if(tot<w*h*.004)return null;const need=Math.max(1,w*.004);let top=rows.findIndex(n=>n>=need),bot=h-1;while(bot>top&&rows[bot]<need)bot--;const H=bot-top+1;if(H<12)return null;
  const ext=(a,b)=>{const xs=[];for(let y=a;y<b;y++)for(let x=0;x<w;x++)if(m[y*w+x])xs.push(x);if(!xs.length)return null;xs.sort((p,q)=>p-q);return[xs[Math.floor(xs.length*.01)],xs[Math.min(xs.length-1,Math.floor(xs.length*.99))]+1,xs[xs.length>>1]]};
  const foot=ext(Math.floor(bot-H*.05),bot+1)||[w/2,w/2,w/2],bx=foot[2],hull=[];for(let i=0;i<BANDS;i++){const b=bot+1-i*H/BANDS,e=ext(Math.max(0,Math.floor(b-H/BANDS)),Math.ceil(b));hull.push(e?[(e[0]-bx)/H,(e[1]-bx)/H]:hull.at(-1)||[-.02,.02])}
  const wd=hull.map(e=>e[1]-e[0]),mx=Math.max(...wd);let cb=wd.findIndex(v=>v>mx*.36);cb=Math.max(0,cb);
  // trunk: narrowest median run below the crown
  const tw=[];for(let y=Math.floor(bot-H*Math.max(.06,cb/BANDS*.8));y<bot-H*.025;y++){let run=0,best=0;for(let x=0;x<w;x++){run=m[y*w+x]?run+1:0;best=Math.max(best,run)}if(best)tw.push(best)}tw.sort((a,b)=>a-b);const trunk=cb>=2&&tw.length?tw[tw.length>>1]/H:null;
  const grid=new Float32Array(GX*GY),half=Math.max(...hull.map(e=>Math.max(-e[0],e[1])),.1)*1.04;for(let j=0;j<GY;j++)for(let i=0;i<GX;i++){const X0=bx+((i/GX)*2-1)*half*H,X1=bx+(((i+1)/GX)*2-1)*half*H,Y1=bot+1-j/GY*H,Y0=bot+1-(j+1)/GY*H;let n=0,a=0;for(let y=Math.floor(Y0);y<Math.max(Y0+1,Y1);y++)for(let x=Math.floor(X0);x<Math.max(X0+1,X1);x++){a++;if(x>=0&&x<w&&y>=0&&y<h)n+=m[y*w+x]}grid[j*GX+i]=n/a}
  const gr=[];for(let i=0;i<w*h;i+=3)if(m[i]&&((i/w)|0)<bot-H*(cb/BANDS)){const r=d[i*4],g=d[i*4+1],b=d[i*4+2];if(g>=r*.92&&g>=b)gr.push([r+g+b,r,g,b])}gr.sort((a,b)=>a[0]-b[0]);const pk=gr.slice(Math.floor(gr.length*.45),Math.floor(gr.length*.75)),leaf=pk.length>30?[1,2,3].map(e=>pk.reduce((q,v)=>q+v[e],0)/pk.length):null;
  return{hull,crownBase:cb/BANDS,widthRatio:Math.max(...hull.map(e=>e[1]))-Math.min(...hull.map(e=>e[0])),trunk,grid,half,leaf,top,bot,bx,H}}
// ---------- how well a grown tree covers the photo outline, seen from the camera side
export function cover(T,M,H,leaves){const g=new Uint8Array(GX*GY),put=(x,y,r)=>{const cx=(x/H/M.half+1)/2*GX,cy=y/H*GY,rx=r/H/M.half/2*GX,ry=r/H*GY;for(let j=Math.max(0,Math.floor(cy-ry));j<=Math.min(GY-1,Math.floor(cy+ry));j++)for(let i=Math.max(0,Math.floor(cx-rx));i<=Math.min(GX-1,Math.floor(cx+rx));i++)g[j*GX+i]=1};
  for(let i=0;i<T.n;i++)put(T.X[i],T.Y[i],Math.max(T.rad[i],leaves||T.lat[i]>=0?0:H*.012));if(leaves)for(let i=0;i<leaves.length;i+=16)put(leaves[i+12],leaves[i+13],.03);
  let a=0,b=0;for(let i=0;i<g.length;i++){const p=M.grid[i];a+=Math.min(p,g[i]);b+=Math.max(p,g[i])}return b?a/b:0}
// ---------- search: outline fixes the space, growth rules fill it; settings are varied until the fill matches
export async function fit(base,M,o,tick){const H=base.height,score=T=>{const me=measure(T);let s=cover(T,M,H);if(me.H<H*.9)s-=(H*.9-me.H)/H;return s};
  const lim={shed:[.02,.12],shade:[.08,.2],light:[0,.4],apical:[.45,.54],gnarl:[.1,.8],branchAngle:[38,72],tropism:[-.06,.08],vigour:[2.2,3.1]};let best=null,n=0;const total=o.tries;
  const run=async q=>{n++;const p={...base,...q,stop:0,_extra:undefined},T=grow(p),s=score(T);if(!best||s>best.s)best={s,q,T};tick(n,total,best.s);await new Promise(r=>setTimeout(r));return!o.stop?.()};
  const pull=(k,v,w)=>{const[a,b]=lim[k];return+Math.min(b,Math.max(a,v+(Math.random()*2-1)*(b-a)*w)).toFixed(4)};
  const q0=Object.fromEntries(Object.keys(lim).map(k=>[k,pull(k,base[k],0)]));if(!await run({...q0,seed:base.seed}))return best;
  for(let i=1;i<total;i++){const w=i<total*.45?.32:.32*(1-i/total)+.04,from=i<total*.45?q0:best.q,q={seed:i%3?1+Math.floor(Math.random()*99998):best.q.seed};for(const k in lim)q[k]=o.lock?.includes(k)?from[k]:pull(k,from[k],w);if(!await run(q))break}
  return best}
export const ASK=`The image is a photo of a tree or large shrub. Identify it and describe how it is built, for a botanical growth model. The user is probably in the Western Cape, South Africa, but judge from the picture.
Reply with only one JSON object:
{"common":string,"latin":string,"confidence":"high"|"medium"|"low","supported":boolean (false for palms, tree ferns, bamboos, cacti, aloes, grasses, or if no single tree is visible),"why":string (max 25 words: visible features used),
"box":[left,top,right,bottom] (whole tree including trunk to the ground, as fractions 0-1 of the image),
"height_m":number (best estimate for this tree from scale cues),"height_range_m":[min,max] (mature for the species),"trunk_mm":number (diameter at 1.3 m),"trunk_visible":boolean,
"leaf_shape":"elliptic"|"lanceolate"|"ovate"|"obovate"|"round"|"needle","compound":boolean,"leaf_length_mm":number (leaflet if compound),"leaf_width_mm":number,"arrangement":"spiral"|"opposite"|"distichous"|"whorled",
"branch_angle_deg":number (30-80),"habit":"single leader"|"spreading"|"multi-stem","droop":number (-1 weeping, 0 neutral, 1 strongly upright),"gnarl":number 0-1,"leaf_area_index":number (1-6),"leaf_hex":"#rrggbb" (sunlit leaf albedo),"bark_hex":"#rrggbb","bark":"smooth"|"fissured"|"plated","notes":string (max 30 words: what the photo cannot show)}`;
const num=(v,a,b,d)=>Number.isFinite(+v)&&v!==null?Math.min(b,Math.max(a,+v)):d,str=(v,n)=>typeof v==='string'?v.slice(0,n):'',pick=(v,l,d)=>l.includes(v)?v:d,hex=v=>/^#[0-9a-f]{6}$/i.test(v)?v:'';
export function tidy(j){if(!j||typeof j!=='object')return null;const b=Array.isArray(j.box)&&j.box.length===4&&j.box.every(v=>Number.isFinite(v)&&v>=0&&v<=1)&&j.box[2]-j.box[0]>.08&&j.box[3]-j.box[1]>.08?j.box:null,hr=Array.isArray(j.height_range_m)?j.height_range_m:[];
  return{name:str(j.common,50)||'Unnamed tree',latin:str(j.latin,60),conf:pick(j.confidence,['high','medium','low'],'low'),ok:j.supported!==false,why:str(j.why,220),notes:str(j.notes,240),box:b,height:num(j.height_m,1.5,40,0),hMin:num(hr[0],1,80,0),hMax:num(hr[1],1,120,0),trunk:num(j.trunk_mm,20,4000,0),seen:!!j.trunk_visible,shape:pick(j.leaf_shape,['elliptic','lanceolate','ovate','obovate','round','needle'],'elliptic'),compound:!!j.compound,len:num(j.leaf_length_mm,8,300,60),wid:num(j.leaf_width_mm,1,250,25),arr:pick(j.arrangement,['spiral','opposite','distichous','whorled'],'spiral'),angle:num(j.branch_angle_deg,35,75,50),habit:pick(j.habit,['single leader','spreading','multi-stem'],'spreading'),droop:num(j.droop,-1,1,0),gnarl:num(j.gnarl,0,1,.4),lai:num(j.leaf_area_index,1,6,3.5),leaf:hex(j.leaf_hex),bark:hex(j.bark_hex),tex:pick(j.bark,['smooth','fissured','plated'],'plated')}}
