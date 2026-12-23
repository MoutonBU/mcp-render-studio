import * as T from 'three'
import {OrbitControls} from 'three/addons/controls/OrbitControls.js'
import {GLTFExporter} from 'three/addons/exporters/GLTFExporter.js'
const $=id=>document.getElementById(id), V=T.Vector3, up=new V(0,1,0), TAU=Math.PI*2
const scene=new T.Scene(), cam=new T.PerspectiveCamera(35,1,.02,500)
let r
try{r=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true})}
catch(e){$('notice').textContent='WebGL unavailable. Enable hardware acceleration and reopen in Chrome or Edge.';throw e}
r.setPixelRatio(Math.min(2,devicePixelRatio))
$('stage').prepend(r.domElement)
const orbit=new OrbitControls(cam,r.domElement)
orbit.autoRotateSpeed=1.7
const grid=new T.GridHelper(100,100,0x88958c,0x748179)
grid.material.transparent=true;grid.material.opacity=.17
scene.add(grid,new T.HemisphereLight(0xfffbe3,0xa3b5a8,1.55))
function sun(x,y,z,power,color){let l=new T.DirectionalLight(color,power);l.position.set(x,y,z);scene.add(l)}
sun(5,9,3,2.2,0xffefce);sun(-4,5,-6,1.8,0xd1edff)
new ResizeObserver(()=>{let {clientWidth:w,clientHeight:h}=$('stage');r.setSize(w,h,false);cam.aspect=w/h;cam.updateProjectionMatrix();frame()}).observe($('stage'))
const forms={
'Field oak':[9,36,9,8,32,18,69,45,9,19,18],
'Flat-top acacia':[7,29,16,7,43,11,72,39,7,17,13],
'Mountain pine':[14,30,4,6,14,35,81,20,3,21,15],
'Weeping willow':[8,40,12,9,33,14,57,30,35,22,20],
'Silver birch':[11,18,7,5,27,19,43,20,12,11,12]}
const groups={'Structure':[['Stem length · m',3,22,.5],['Base radius · cm',8,90,1],['Curvature',0,30,1],['Roots',0,18,1]],'Branching':[['First branch · %',5,75,1],['Primary limbs',4,42,1],['Angle · °',20,100,1],['Reach · %',10,55,1],['Droop',0,45,1]],'Foliage':[['Density',0,32,1],['Leaf size · cm',4,36,1]]}
let inputs=[],tree,foliage,twist=[],timer,span,center,triangles
for(let key in forms)$('preset').add(new Option(key))
for(let [title,items] of Object.entries(groups)){
 let d=document.createElement('details');d.open=true;d.innerHTML='<summary>'+title+'</summary>';$('controls').append(d)
 for(let [label,min,max,step] of items){
 let l=document.createElement('label');l.innerHTML=label+'<output></output><input type="range">';d.append(l)
 let s=l.lastChild;Object.assign(s,{min,max,step});inputs.push(s);s.oninput=()=>{s.previousSibling.value=s.value;queue()}
 }}
function rng(seed){return ()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}}
function geometry(){return {position:[],uv:[],color:[],index:[]}}
function vert(g,p,c,u,v){g.position.push(p.x,p.y,p.z);g.uv.push(u,v);g.color.push(c.r,c.g,c.b)}
function tube(g,path,rad,sides,tint){
 let X=new V(1,0,0),len=0
 for(let i=0;i<path.length;i++){
 let P=path[i],t=i/(path.length-1),dir=path[Math.min(i+1,path.length-1)].clone().sub(path[Math.max(i-1,0)]).normalize()
 X.addScaledVector(dir,-dir.dot(X)).normalize()
 let Y=dir.clone().cross(X),start=g.position.length/3
 if(i)len+=P.distanceTo(path[i-1])
 for(let j=0;j<=sides;j++){
 let a=j*TAU/sides,k=rad*Math.pow(1-.95*t,.74)*(1+.05*Math.sin(a*5+i*.25))
 let point=P.clone().addScaledVector(X,k*Math.cos(a)).addScaledVector(Y,k*Math.sin(a))
 vert(g,point,tint.clone().multiplyScalar(.76+.18*Math.cos(a*3+i*.4)+.19*Math.cos(a*11+i*.15)+.23*t),j/sides,len/(TAU*rad))
 let b=start+j,f=b-sides-1
 if(i&&j<sides)g.index.push(f,f+1,b,b,f+1,b+1)
 }
 if(i===0||i===path.length-1)for(let j=1;j<sides-1;j++)g.index.push(start,start+j+(i?0:1),start+j+(i?1:0))
 }}
function makeMesh(g,name,roughness){
 let geo=new T.BufferGeometry()
 for(let key of ['position','color','uv'])geo.setAttribute(key,new T.Float32BufferAttribute(g[key],key==='uv'?2:3))
 geo.setIndex(g.index);geo.computeVertexNormals()
 let mat=new T.MeshStandardMaterial({vertexColors:true,side:T.DoubleSide,roughness})
 mat.name=name;let m=new T.Mesh(geo,mat);m.name=name;tree.add(m);triangles+=g.index.length/3
 twist.push([m,geo.attributes.position.array.slice()]);return m
}
function radial(a){return new V(Math.cos(a),0,Math.sin(a))}
function build(){
 clearTimeout(timer)
 if(tree){scene.remove(tree);tree.children.forEach(m=>{m.geometry.dispose();m.material.dispose()})}
 tree=new T.Group();tree.name='MOT Flora';scene.add(tree);twist=[];triangles=0
 const [H,R,bend,roots,base,count,angle,reach,drop,density,size]=inputs.map(s=>+s.value)
 const seed=+$('seed').value,rand=rng(seed),leafRand=rng(seed+12345),lod=$('lod').selectedIndex,season=$('season').selectedIndex
 const kind=$('preset').selectedIndex,pine=kind===2,willow=kind===3,flat=kind===1
 const wood=geometry(),leaves=geometry(),bark=new T.Color(kind===4?0xc2b8a2:0x614d3e)
 let trunk=[new V()],phase=rand()*TAU,segments=30
 for(let i=1;i<=segments;i++){
 let t=i/segments
 let p=radial(phase+2.5*t).multiplyScalar(bend*.004*H*Math.sin(t*5)*t)
 p.y=H*t;p.x+=H*bend*.0015*Math.sin(t*10)
 trunk.push(p)}
 tube(wood,trunk,R/100,28-lod*8,bark)
 for(let i=0;i<roots;i++){
 let a=TAU*(i+rand()*.5)/roots,path=[],length=R*.01*(3+rand()*3)
 for(let j=0;j<=8;j++){
 let t=j/8,p=radial(a+.25*Math.sin(t*5)).multiplyScalar(length*t)
 p.y=R*.01*(1.5*Math.pow(1-t,4)-.25*t);path.push(p)}
 tube(wood,path,R*.006,9-2*lod,bark)}
 let branches=0,leafCount=0
 const palette=season===2?[0xf0af39,0xb7491e,0xdd7422]:season===1?[0xaad853,0x86bb4a,0xbbdf75]:pine?[0x285745,0x3c7150,0x527544]:[0x648b37,0x82a845,0x426d35]
 function cluster(path){
 let L=size*.01*(pine?.82:1),width=L*(pine?.15:willow?.21:.4)
 for(let j=0;j<density*2;j++){
 let a=leafRand()*TAU,t=.2+.799*leafRand(),k=t*(path.length-1),i=Math.floor(k)
 let p=path[i].clone().lerp(path[i+1],k-i)
 let axis=radial(a).addScaledVector(up,leafRand()*1.6-(willow?2:.62)).normalize()
 let side=radial(a+Math.PI/2).addScaledVector(up,leafRand()-.5).normalize()
 let c=new T.Color(palette[Math.floor(leafRand()*3)]).multiplyScalar((.6+leafRand()*.55)*(.56+.57*p.y/H))
 let l=L*(.8+leafRand()*.8)*(1+lod*.38)
 if(j%(1<<lod))continue
 let b=leaves.position.length/3,m=p.clone().addScaledVector(axis,l*.49)
 vert(leaves,p,c,.5,0);vert(leaves,m.clone().addScaledVector(side,width),c,0,.45)
 vert(leaves,p.clone().addScaledVector(axis,l),c.clone().multiplyScalar(1.22),.5,1)
 vert(leaves,m.clone().addScaledVector(side,-width),c,1,.45)
 leaves.index.push(b,b+1,b+2,b,b+2,b+3);leafCount++
 }}
 function limb(start,dir,length,radius,depth){
 branches++
 let path=[start],steps=depth===0?10:6
 for(let i=1;i<=steps;i++){
 let t=i/steps
 dir.addScaledVector(radial(rand()*TAU),.04+rand()*.22)
 dir.y+=(rand()-.5)*.18+(.075-drop*.007*t)*(depth+1)
 if(flat)dir.y+=.13-.23*t
 if(willow&&depth===2)dir.y-=.38
 dir.normalize();path.push(path[i-1].clone().addScaledVector(dir,length/steps))}
 let simplified=lod?path.filter((p,i)=>i%(lod+1)===0||i===steps):path
 tube(wood,simplified,radius,Math.max(3,9-depth*2-lod*2),bark)
 if(depth===2){if(season!==3)cluster(path);return}
 let az=rand()*TAU,n=depth===0?9:6
 for(let j=0;j<n;j++){
 let i=Math.round(steps*(.22+.78*(j+rand()*.55)/n)),v=path[i].clone().sub(path[i-1]).normalize()
 let axis=radial(az+j*2.4).addScaledVector(up,rand()*.95-.18)
 v.multiplyScalar(.63).add(axis).normalize()
 limb(path[i],v,length*(.32+rand()*.32)*(1.2-.35*i/steps),radius*(.56-.29*i/steps),depth+1)
 }}
 for(let j=0;j<count;j++){
 let u=(j+rand()*.55)/count,t=base/100+(1-base/100)*u
 let k=t*segments,i=Math.floor(k),start=trunk[i].clone().lerp(trunk[i+1],k-i)
 let theta=(angle+rand()*20-10-u*(pine?9:23))*Math.PI/180
 let v=radial(phase+j*2.4+rand()*.5).multiplyScalar(Math.sin(theta)).addScaledVector(up,Math.cos(theta))
 let length=H*reach*.01*(.83+rand()*.33)*(pine?1-.86*u:flat?1.15-.76*u:Math.pow(1-u,.42))
 limb(start,v,length,R*.0055*Math.pow(1-t,.6),0)}
 makeMesh(wood,'Bark',.92);foliage=leafCount?makeMesh(leaves,'Leaves',.72):null
 let bounds=new T.Box3().setFromObject(tree),dims=bounds.getSize(new V())
 center=bounds.getCenter(new V());span=new T.Sphere();bounds.getBoundingSphere(span)
 $('stats').textContent=dims.y.toFixed(2)+' m tall   ·   '+branches+' limbs   ·   '+leafCount.toLocaleString()+' leaves   ·   '+triangles.toLocaleString()+' triangles'
 $('name').textContent=$('preset').value+'  /  '+seed
 visuals()
}
function frame(){
 if(!center)return
 let target=orbit.target,dir=cam.position.clone().sub(target).normalize()
 if(!dir.length())dir.set(.35,.12,1).normalize()
 let size=new T.Box3().setFromObject(tree).getSize(new V())
 let distance=1.36*Math.max(size.y,Math.hypot(size.x,size.z)*.82/cam.aspect)/(2*Math.tan(cam.fov*Math.PI/360))
 target.copy(center);cam.position.copy(center).addScaledVector(dir,distance);orbit.update()
}
function queue(){clearTimeout(timer);timer=setTimeout(()=>{build();frame()},95)}
function visuals(){
 if(foliage)foliage.visible=!$('bare').classList.contains('active')
 tree.children.forEach(m=>m.material.wireframe=$('wire').classList.contains('active'))
 orbit.autoRotate=$('rotate').classList.contains('active')
}
function load(values,seed=174){
 $('seed').value=seed
 inputs.forEach((s,i)=>{s.value=values[i];s.previousSibling.value=s.value})
 build();frame()
}
for(let id of ['bare','rotate','wire','wind'])$(id).onclick=()=>{$(id).classList.toggle('active');visuals()}
$('preset').onchange=$('reset').onclick=()=>{ $('season').selectedIndex=$('lod').selectedIndex=0;load(forms[$('preset').value]) }
$('fit').onclick=frame
$('roll').onclick=()=>{$('seed').value=1+Math.floor(Math.random()*999999);build();frame()}
$('seed').onchange=()=>{$('seed').value=Math.max(1,Math.min(999999,Math.round(+$('seed').value)));build();frame()}
$('season').onchange=$('lod').onchange=()=>{build();frame()}
function download(blob,ext){
 const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=$('preset').value.replaceAll(' ','-')+'-'+$('seed').value+ext;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),15000)}
$('save').onclick=()=>download(new Blob([JSON.stringify({version:1,form:$('preset').value,seed:+$('seed').value,values:inputs.map(s=>+s.value),season:$('season').selectedIndex,lod:$('lod').selectedIndex})]),'.flora.json')
$('open').onclick=()=>$('file').click()
$('file').onchange=async e=>{
 try{let d=JSON.parse(await e.target.files[0].text())
 if(d.version!==1||!Object.hasOwn(forms,d.form)||!Array.isArray(d.values)||d.values.length!==inputs.length||!d.values.every(Number.isFinite)||!Number.isInteger(d.seed)||d.seed<1||d.seed>999999||![0,1,2].includes(d.lod)||![0,1,2,3].includes(d.season))throw Error()
 $('preset').value=d.form;$('season').selectedIndex=d.season;$('lod').selectedIndex=d.lod;load(d.values,d.seed);$('notice').textContent=''
 }catch{$('notice').textContent='Choose a valid Flora project.'}e.target.value=''
}
$('export').onclick=async()=>{
 $('export').disabled=true
 let out=new T.Group()
 try{
 build()
 for(let m of tree.children){let copy=m.clone();copy.geometry=m.geometry.clone();copy.material=m.material.clone();copy.visible=true;copy.material.wireframe=false;out.add(copy)}
 let data=await new GLTFExporter().parseAsync(out,{binary:true})
 download(new Blob([data],{type:'model/gltf-binary'}),'.glb');$('notice').textContent='Static GLB exported'
 }catch(e){$('notice').textContent=e.message}finally{out.children.forEach(m=>{m.geometry.dispose();m.material.dispose()});$('export').disabled=false}
}
$('png').onclick=()=>{grid.visible=false;r.render(scene,cam);r.domElement.toBlob(blob=>download(blob,'.png'));grid.visible=true}
load(forms[$('preset').value])
let moving=false
r.setAnimationLoop(t=>{
 orbit.update()
 let wind=$('wind').classList.contains('active')
 if(wind||moving)for(let [mesh,rest] of twist){
 let pos=mesh.geometry.attributes.position
 for(let i=0;i<rest.length;i+=3){
 let h=rest[i+1]
 pos.array[i]=rest[i]+(wind&&h>0?.003*h*h*Math.sin(t*.0016+h*.19+rest[i+2]*.25):0)}
 pos.needsUpdate=true}
 moving=wind;r.render(scene,cam)
})
