// User assets: images and meshes. Kept in this browser (IndexedDB) and embedded in saved tree files.
import{asPic}from'./scan.js';import * as THREE from 'three';
import{GLTFLoader}from'three/addons/loaders/GLTFLoader.js';
import{OBJLoader}from'three/addons/loaders/OBJLoader.js';
import{FBXLoader}from'three/addons/loaders/FBXLoader.js';
import{STLLoader}from'three/addons/loaders/STLLoader.js';
import{mergeGeometries}from'three/addons/utils/BufferGeometryUtils.js';
export const A=new Map;
const idb=(mode,fn)=>new Promise(res=>{try{const o=indexedDB.open('mot-flora',1);o.onupgradeneeded=()=>o.result.createObjectStore('kv');o.onerror=()=>res(null);o.onsuccess=()=>{try{const t=o.result.transaction('kv',mode),q=fn(t.objectStore('kv'));t.oncomplete=()=>{res(q?.result);o.result.close()};t.onerror=t.onabort=()=>res(null)}catch{res(null)}}}catch{res(null)}});
export const kvSet=(k,v)=>idb('readwrite',s=>s.put(v,k)),kvGet=k=>idb('readonly',s=>s.get(k)),kvDel=k=>idb('readwrite',s=>s.delete(k));
const ext=n=>(n.match(/\.([a-z0-9]+)$/i)?.[1]||'').toLowerCase();
export const isMesh=n=>['glb','obj','fbx','stl'].includes(ext(n)),isImg=n=>['png','jpg','jpeg','webp','bmp','gif','svg'].includes(ext(n));
export async function register(name,blob,id){
  const a={id:id||'a'+crypto.getRandomValues(new Uint32Array(2)).join(''),name,blob,kind:isMesh(name)?'mesh':'img'};
  if(a.kind==='mesh')await parseMesh(a);else{if(!isImg(name))throw Error(`${name}: use PNG, JPG or WebP for maps, and GLB, FBX, OBJ or STL for meshes`);await parseImg(a)}
  A.set(a.id,a);if(!id)kvSet('asset:'+a.id,{name,blob});return a}
export async function restore(ids){for(const id of ids)if(!A.has(id)){const r=await kvGet('asset:'+id);if(r?.blob)try{await register(r.name,r.blob,id)}catch{}}}
async function parseImg(a){const u=URL.createObjectURL(a.blob.type?a.blob:new Blob([a.blob],{type:ext(a.name)==='svg'?'image/svg+xml':'image/'+ext(a.name).replace('jpg','jpeg')})),i=new Image;i.src=u;try{await i.decode()}catch{throw Error(a.name+' could not be read as an image')}a.img=i;a.url=u;a.info=`${i.naturalWidth} x ${i.naturalHeight}`}
async function parseMesh(a){
  const e=ext(a.name),buf=await a.blob.arrayBuffer();let root;
  try{if(e==='glb'){
      // decode textures through <img>, which works inside a sandboxed page
      const keep=window.createImageBitmap;let p;try{window.createImageBitmap=undefined;p=new GLTFLoader().parseAsync(buf,'')}finally{window.createImageBitmap=keep}root=(await p).scene}
    else if(e==='obj')root=new OBJLoader().parse(new TextDecoder().decode(buf));else if(e==='fbx')root=new FBXLoader().parse(buf,'');else root=new THREE.Group().add(new THREE.Mesh(new STLLoader().parse(buf),new THREE.MeshStandardMaterial({color:'#b9b2a4'})))}
  catch(x){throw Error(`${a.name} could not be read: ${/draco|meshopt/i.test(x.message)?'export it without mesh compression':x.message}`)}
  root.updateMatrixWorld(true);const by=new Map;root.traverse(o=>{if(!o.isMesh)return;const ms=[].concat(o.material),g=o.geometry,P=g.attributes.position;if(!P)return;const all=g.index?g.index.count:P.count;
    for(const r of ms.length>1&&g.groups.length?g.groups:[{start:0,count:all,materialIndex:0}]){const m=ms[r.materialIndex]||ms[0],k=m?.uuid||'x';if(!by.has(k))by.set(k,{m,l:[]});by.get(k).l.push(flat(g,o.matrixWorld,r.start,Math.min(r.count,all-r.start)))}});
  if(!by.size)throw Error(a.name+' has no mesh in it');
  a.raw=mergeGeometries([...by.values()].map(v=>v.l.length>1?mergeGeometries(v.l):v.l[0]),true);a.mats=[...by.values()].map(v=>v.m);await sound(a.mats);
  a.tris=a.raw.index.count/3;a.raw.computeBoundingBox();const s=a.raw.boundingBox.getSize(new THREE.Vector3);if(!(s.length()>0))throw Error(a.name+' has no size');a.info=a.tris.toLocaleString('en-ZA')+' triangles'}
// waits for the pictures inside a model, turns raw ones into canvases, and leaves out those that are missing
async function sound(ms){for(const m of ms)for(const k in m||{}){const t=m[k];if(!t?.isTexture)continue;for(let i=0;i<40&&!t.image;i++)await new Promise(r=>setTimeout(r,50));if(t.image instanceof HTMLImageElement)await t.image.decode().catch(()=>0);const p=asPic(t.image);if(!p){m[k]=null;m.needsUpdate=true}else if(p!==t.image){const n=new THREE.CanvasTexture(p);for(const q of['wrapS','wrapT','colorSpace','flipY','channel'])n[q]=t[q];n.repeat.copy(t.repeat);n.offset.copy(t.offset);n.rotation=t.rotation;m[k]=n;m.needsUpdate=true}}}
function flat(g,M,start,count){const P=g.attributes.position,N=g.attributes.normal,U=g.attributes.uv,map=new Map,p=[],n=[],u=[],ix=[],v=new THREE.Vector3,nm=new THREE.Matrix3().getNormalMatrix(M);
  for(let i=start;i<start+count;i++){const s=g.index?g.index.getX(i):i;let d=map.get(s);if(d===undefined){d=p.length/3;map.set(s,d);v.fromBufferAttribute(P,s).applyMatrix4(M);p.push(v.x,v.y,v.z);if(N){v.fromBufferAttribute(N,s).applyMatrix3(nm).normalize();n.push(v.x,v.y,v.z)}u.push(U?U.getX(s):0,U?U.getY(s):0)}ix.push(d)}
  if(M.determinant()<0)for(let i=0;i<ix.length;i+=3)[ix[i],ix[i+1]]=[ix[i+1],ix[i]];
  const r=new THREE.BufferGeometry;r.setAttribute('position',new THREE.Float32BufferAttribute(p,3));r.setAttribute('uv',new THREE.Float32BufferAttribute(u,2));r.setIndex(ix);if(N)r.setAttribute('normal',new THREE.Float32BufferAttribute(n,3));else r.computeVertexNormals();return r}
// stands the mesh on +Y at unit length, attached where asked
export function fitMesh(a,o,forceTop){const g=a.raw.clone(),R=new THREE.Matrix4;const h=Math.PI/2;
  R.makeRotationFromEuler(new THREE.Euler(...({y:[0,0,0],ny:[Math.PI,0,0],z:[-h,0,0],nz:[h,0,0],x:[0,0,h],nx:[0,0,-h]}[o.axis]||[0,0,0])));g.applyMatrix4(R);g.applyMatrix4(R.makeRotationY((o.turn||0)*Math.PI/180));
  g.computeBoundingBox();const b=g.boundingBox,s=b.getSize(new THREE.Vector3),k=1/(o.fit==='max'?Math.max(s.x,s.y,s.z):s.y>1e-9?s.y:Math.max(s.x,s.z)),pv=forceTop?'top':o.pivot;
  if(pv!=='file')g.translate(-(b.min.x+b.max.x)/2,-(pv==='top'?b.max.y:pv==='mid'?(b.min.y+b.max.y)/2:b.min.y),-(b.min.z+b.max.z)/2);g.scale(k,k,k);return{geo:g,ratio:Math.max(.05,Math.max(s.x,s.z)*k)}}
export function cardGeo(b,flatCard){ // b: {box:[u0,v0,u1,v1],aspect,turn}
  const box=b?.box||[0,0,1,1],ar=b?.aspect||1,t=b?.turn||'up',p=[],n=[],u=[],id=[],C=3,R=flatCard?2:6;
  for(let r=0;r<R;r++)for(let c=0;c<C;c++){const s=c/(C-1),l=r/(R-1),q=t==='down'?[1-s,1-l]:t==='right'?[l,1-s]:t==='left'?[1-l,s]:[s,l];u.push(box[0]+q[0]*(box[2]-box[0]),box[1]+q[1]*(box[3]-box[1]));
    if(flatCard){p.push((s-.5)*ar,Math.abs(s-.5)*.12,.5-l);n.push(0,1,0)}else{p.push((s-.5)*ar,l,-.16*l*l+Math.abs(s-.5)*.2*ar);n.push((.5-s)*.5,.1,1)}}
  for(let r=0;r<R-1;r++)for(let c=0;c<C-1;c++){const o=r*C+c;id.push(o,o+1,o+C,o+C,o+1,o+C+1)}
  const g=new THREE.BufferGeometry;g.setAttribute('position',new THREE.Float32BufferAttribute(p,3));g.setAttribute('normal',new THREE.Float32BufferAttribute(n,3));g.setAttribute('uv',new THREE.Float32BufferAttribute(u,2));g.setIndex(id);g.normalizeNormals();return g}
// ---------- maps
export const SLOTS=[['albedo','Color'],['opacity','Opacity'],['normal','Normal'],['gloss','Gloss'],['spec','Specular'],['metal','Metallic'],['trans','Subsurface %'],['ao','AO'],['height','Height'],['back','Color, back'],['custom','Custom'],['custom2','Custom 2']];
const GUESS=[['custom2',/custom_?2/],['custom',/custom/],['metal',/metal/],['spec',/spec/],['back',/back|under|bottom/],['opacity',/opac|alpha|mask|cutout/],['normal',/norm|nrm|_n(or)?$|_n_|_nor_/],['gloss',/gloss|rough|smooth|_r$|_g$|rgh|gls/],['height',/height|disp|bump|_h$/],['ao',/(^|[_\- ])ao|occl|ambient/],['trans',/trans|subsurf|sss|scatter/],['albedo',/./]];
export const guess=n=>{const s=n.toLowerCase().replace(/\.[a-z]+$/,'').replace(/[_\- ]?\d+k$/,'');return GUESS.find(g=>g[1].test(s))[0]};
export const isRough=n=>/rough|rgh|_r\./i.test(n),isDX=n=>/dx|directx/i.test(n);
let RES=2048;const px=(id,w,h)=>{const i=A.get(id)?.img;if(!i)return null;const k=Math.min(1,RES/Math.max(i.naturalWidth,i.naturalHeight));w??=Math.max(1,Math.round(i.naturalWidth*k));h??=Math.max(1,Math.round(i.naturalHeight*k));const c=document.createElement('canvas');c.width=w;c.height=h;const x=c.getContext('2d',{willReadFrequently:true});x.drawImage(i,0,0,w,h);return{w,h,d:x.getImageData(0,0,w,h).data}};
const tx=(q,srgb)=>{const t=new THREE.DataTexture(new Uint8Array(q.d.buffer,q.d.byteOffset,q.d.length),q.w,q.h,THREE.RGBAFormat);t.flipY=true;t.wrapS=t.wrapT=THREE.RepeatWrapping;t.magFilter=THREE.LinearFilter;t.minFilter=THREE.LinearMipmapLinearFilter;t.generateMipmaps=true;t.anisotropy=8;if(srgb)t.colorSpace=THREE.SRGBColorSpace;t.needsUpdate=true;return t};
export function bakeMaps(m,cut){ // cut: this material may have a see-through outline
  RES=m.res||2048;const M=m.maps,o={box:[0,0,1,1],aspect:1,turn:m.turn,alpha:false,any:Object.values(M).some(i=>A.has(i))};
  let q=px(M.albedo);if(!q&&M.opacity&&(q=px(M.opacity)))q.d.fill(255);
  if(q){const{w,h,d}=q,N=w*h;let a=null;const op=M.opacity&&px(M.opacity,w,h);
    if(op){a=op.d;let own=0;for(let i=3;i<a.length;i+=4)own+=a[i]<250;const ch=own>N*.002?3:0;for(let i=0;i<N;i++)d[i*4+3]=a[i*4+ch]}
    else if(cut&&m.key){let see=0;for(let i=3;i<d.length;i+=4)see+=d[i]<250;if(see<N*.002){const cs=[0,w-1,(h-1)*w,N-1].map(i=>[d[i*4],d[i*4+1],d[i*4+2]]),mean=[0,1,2].map(e=>cs.reduce((s,c)=>s+c[e],0)/4),even=cs.every(c=>Math.hypot(c[0]-mean[0],c[1]-mean[1],c[2]-mean[2])<40);
      if(even)for(let i=0;i<N;i++){const r=d[i*4]-mean[0],g=d[i*4+1]-mean[1],b=d[i*4+2]-mean[2],lum=(r+g+b)/3,ch=Math.hypot(r-lum,g-lum,b-lum),e=Math.abs(lum)*.55+ch*1.7;d[i*4+3]=Math.max(0,Math.min(255,(e-34)*7))}}}
    if(cut){let n=0,x0=w,x1=0,y0=h,y1=0,s=[0,0,0],c=0;const row=new Uint32Array(h),col=new Uint32Array(w);for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=(y*w+x)*4;if(d[i+3]<250)n++;if(d[i+3]>90){row[y]++;col[x]++;if(d[i+3]>240){s[0]+=d[i];s[1]+=d[i+1];s[2]+=d[i+2];c++}}}
      if(n>N*.002&&c){o.alpha=true;for(let y=0;y<h;y++)if(row[y]>1){y0=Math.min(y0,y);y1=Math.max(y1,y+1)}for(let x=0;x<w;x++)if(col[x]>1){x0=Math.min(x0,x);x1=Math.max(x1,x+1)}
        if(x1>x0&&y1>y0)o.box=[x0/w,1-y1/h,x1/w,1-y0/h];for(let i=0;i<d.length;i+=4)if(d[i+3]<90){d[i]=s[0]/c;d[i+1]=s[1]/c;d[i+2]=s[2]/c}}else for(let i=3;i<d.length;i+=4)d[i]=255}
    else for(let i=3;i<d.length;i+=4)d[i]=255;
    const bw=(o.box[2]-o.box[0])*w,bh=(o.box[3]-o.box[1])*h;o.aspect=m.turn==='left'||m.turn==='right'?bh/bw:bw/bh;o.map=tx(q,true)}
  let n=px(M.normal);if(n){if(m.dx)for(let i=1;i<n.d.length;i+=4)n.d[i]=255-n.d[i]}
  else if(M.height&&(n=px(M.height))){const{w,h,d}=n,z=new Float32Array(w*h);for(let i=0;i<w*h;i++)z[i]=d[i*4]/255;for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=(y*w+x)*4,a=(z[y*w+(x+1)%w]-z[y*w+(x+w-1)%w])*w/256*2,b=(z[((y+1)%h)*w+x]-z[((y+h-1)%h)*w+x])*h/256*2,l=Math.hypot(a,b,1);d[i]=(-a/l*.5+.5)*255;d[i+1]=(b/l*.5+.5)*255;d[i+2]=(1/l*.5+.5)*255;d[i+3]=255}}
  if(n)o.normal=tx(n);
  const g=px(M.gloss),mt=M.metal&&px(M.metal,g?.w,g?.h),rm=g||mt;if(rm){const d=new Uint8ClampedArray(rm.d.length);for(let i=0;i<d.length;i+=4){d[i]=255;if(g){const v=m.rough?255-g.d[i]:g.d[i];d[i+1]=255-Math.min(255,v*m.gloss*2)}else d[i+1]=255*(1-m.gloss);d[i+2]=mt?mt.d[i]:255*m.metal;d[i+3]=255}o.rough=tx({w:rm.w,h:rm.h,d})}
  const sp=px(M.spec);if(sp)o.spec=tx(sp,true);
  const ao=px(M.ao);if(ao)o.ao=tx(ao);const tr=px(M.trans);if(tr)o.trans=tx(tr);const bk=px(M.back);if(bk)o.back=tx(bk,true);return o}
export const freeMaps=b=>{for(const k of['map','normal','rough','ao','trans','back','spec'])b?.[k]?.dispose()};
