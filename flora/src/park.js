// A real place around the plant: a park near Pretoria, photographed all round in full brightness range (Poly Haven, CC0). Its picture is the
// backdrop and the lawn, its measured light is what falls on the plant. While nothing moves, the view gathers that light pass by pass: every
// pass takes a new point on the sun's disc and a new piece of sky, each with its own shadows, until light and shade are as soft as outside.
import * as THREE from'three';
const EX=1.6,RANGE=2.4,H0=1.65;
export const SUN_U=.60004,SUN_E=[5.025,5.087,5.283].map(v=>v*EX),SUN_EL=.91003,UP_E=[5.06,5.43,5.99].map(v=>v*EX);
// a photo's tone curve: true colours up to three quarters of white, then a soft shoulder
THREE.ShaderChunk.tonemapping_pars_fragment=THREE.ShaderChunk.tonemapping_pars_fragment.replace('vec3 CustomToneMapping( vec3 color ) { return color; }','vec3 CustomToneMapping( vec3 color ) { color=max(color*toneMappingExposure,0.);return mix(color,vec3(.72)+.28*(1.-exp(-(color-.72)/.28)),step(.72,color)); }');
const PARK=`uniform sampler2D tSky,tGr,tLn;uniform vec4 uPk;uniform float uYaw,uSkyI;uniform vec3 uGrM;
vec2 pkUv(vec3 d){float c=cos(uYaw),s=sin(uYaw);d=vec3(c*d.x-s*d.z,d.y,s*d.x+c*d.z);return vec2(atan(d.z,d.x)*.15915494+.5,asin(clamp(d.y,-1.,1.))*.31830989+.5);}
vec3 pkAt(vec3 d){vec2 u=pkUv(d),a=dFdx(u),b=dFdy(u);a.x-=floor(a.x+.5);b.x-=floor(b.x+.5);return textureGrad(tSky,u,a,b).rgb*${RANGE.toFixed(1)}*uSkyI;}
// the lawn from above, cleared of the shadows of the park's own trees
vec2 lnUv(vec2 p){float c=cos(uYaw),s=sin(uYaw);p=vec2(c*p.x-s*p.y,s*p.x+c*p.y)/84.;return vec2(p.x+.5,.5-p.y);}
vec3 lnAt(vec3 q){float r=length(q.xz);vec3 a=texture2D(tLn,lnUv(q.xz*min(1.,41./max(r,.01)))).rgb*${RANGE.toFixed(1)}*uSkyI;return mix(pkAt(normalize(q)),a,smoothstep(5.,8.,r));}
`;
export function park({ren,scene,cam,U}){
  const u={tSky:{value:null},tLn:{value:null},tGr:{value:null},uPk:{value:new THREE.Vector4(0,0,0,80)},uYaw:{value:0},uSkyI:{value:1},uGrM:{value:new THREE.Vector3(.2,.2,.1)},uUpE:{value:new THREE.Vector3(...UP_E)}};
  // the backdrop: a wide dome round the place where the picture was taken, so far trees shift a little when you walk
  const dome=new THREE.Mesh(new THREE.SphereGeometry(1,48,24),new THREE.ShaderMaterial({uniforms:u,side:THREE.BackSide,depthWrite:false,depthTest:false,toneMapped:true,vertexShader:'varying vec3 vR;void main(){vR=position;vec4 p=projectionMatrix*vec4(mat3(viewMatrix)*position,1.);gl_Position=p.xyww;}',fragmentShader:PARK+`varying vec3 vR;void main(){vec3 r=normalize(vR),o=cameraPosition-vec3(uPk.x,uPk.y+${H0},uPk.z);float R=uPk.w,b=dot(o,r),c=dot(o,o)-R*R;vec3 d=r;if(c<0.){float t=-b+sqrt(b*b-c);d=normalize(o+r*t);}gl_FragColor=vec4(pkAt(d),1.);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n}`}));
  dome.frustumCulled=false;dome.renderOrder=-20;dome.visible=false;scene.add(dome);
  // the lawn: the photographed ground laid flat, sharpened with a close picture of grass, darkened where the plant keeps light away
  const gm=new THREE.MeshPhysicalMaterial({color:'#ffffff',roughness:1,specularIntensity:0});
  gm.onBeforeCompile=s=>{Object.assign(s.uniforms,u);s.vertexShader='varying vec3 vG;\n'+s.vertexShader.replace('#include <begin_vertex>','#include <begin_vertex>\nvG=(modelMatrix*vec4(position,1.)).xyz;');
    s.fragmentShader='varying vec3 vG;uniform vec3 uUpE;\n'+PARK+s.fragmentShader.replace('#include <opaque_fragment>',`vec3 q=vG-vec3(uPk.x,uPk.y+${H0},uPk.z);float rr=length(q.xz);if(length(q)>uPk.w)discard;vec3 ph=lnAt(q);
      vec3 g1=texture2D(tGr,vG.xz*.71).rgb,g2=texture2D(tGr,mat2(.8,.6,-.6,.8)*vG.xz*.23).rgb;float dl=dot(g1/uGrM,vec3(.3,.6,.1))*.75+dot(g2/uGrM,vec3(.3,.6,.1))*.25;ph*=mix(1.,clamp(dl,.25,2.2),smoothstep(1.5,7.,rr)*.85);{vec3 g3=texture2D(tGr,mat2(.6,-.8,.8,.6)*vG.xz*.071).rgb;ph*=mix(1.,clamp(dot(g3/uGrM,vec3(.3,.6,.1)),.4,1.8),smoothstep(4.,14.,rr)*.5);}
      vec3 li=(reflectedLight.directDiffuse+reflectedLight.indirectDiffuse)*3.14159265/uUpE;if(!(li.x>=0.&&li.x<99.))li=vec3(.6);outgoingLight=ph*min(li,vec3(1.25));\n#include <opaque_fragment>`)};gm.customProgramCacheKey=()=>'park';
  // real blades of grass near the plant: each takes its colour from the photographed lawn where it stands and its light from the ground there
  const tuft=(()=>{const p=[],nb=11,hue=[];let sd=7;const R=()=>(sd=(sd*16807)%2147483647)/2147483647;for(let i=0;i<nb;i++){const a=R()*6.283,rr=Math.sqrt(R())*.055,h=.030+.042*R()*R()+.012*R(),w=.0016+.0012*R(),ln=(.25+.9*R())*h,b=a+(R()-.5)*2.4,x=Math.cos(a)*rr,z=Math.sin(a)*rr,cx=-Math.sin(b)*w,cz=Math.cos(b)*w,lx=Math.cos(b)*ln,lz=Math.sin(b)*ln,t=.72+.5*R(),q=[[x-cx,0,z-cz],[x+cx,0,z+cz],[x-cx*.8+lx*.3,h*.6,z-cz*.8+lz*.3],[x+cx*.8+lx*.3,h*.6,z+cz*.8+lz*.3],[x+lx,h,z+lz]];for(const k of[0,1,2,2,1,3,2,3,4]){p.push(...q[k]);hue.push(t,R()*.0+(i*.37%1))}}
    const g=new THREE.BufferGeometry;g.setAttribute('position',new THREE.Float32BufferAttribute(p,3));g.setAttribute('normal',new THREE.Float32BufferAttribute(p.map((_,i)=>i%3===1?1:0),3));g.setAttribute('aB',new THREE.Float32BufferAttribute(hue,2));return g})();
  const bm=new THREE.MeshPhysicalMaterial({color:'#ffffff',roughness:1,specularIntensity:0,side:THREE.DoubleSide});
  bm.onBeforeCompile=s=>{Object.assign(s.uniforms,u);s.vertexShader='attribute vec2 aB;varying vec3 vC;'+PARK.replace(/vec3 pkAt[^\n]*\n/,'').replace(/vec3 lnAt[\s\S]*$/,'')+s.vertexShader.replace('#include <begin_vertex>',`#include <begin_vertex>
      {vec3 w=(modelMatrix*instanceMatrix*vec4(0.,0.,0.,1.)).xyz,q=w-vec3(uPk.x,uPk.y+${H0},uPk.z);float qr=length(q.xz);vC=mix(textureLod(tSky,pkUv(normalize(q)),1.5).rgb,textureLod(tLn,lnUv(q.xz*min(1.,41./max(qr,.01))),0.).rgb,smoothstep(5.,8.,qr))*${RANGE.toFixed(1)}*uSkyI;float y=dot(vC,vec3(.3,.6,.1)),dry=step(.80,aB.y);vC*=aB.x*mix(.50,1.32,clamp(position.y/.05,0.,1.));vC=mix(vC*mix(vec3(.90,1.10,.80),vec3(1.25,1.12,.95),dry),vC,.25);}`);
    s.fragmentShader='varying vec3 vC;uniform vec3 uUpE;\n'+s.fragmentShader.replace('#include <normal_fragment_begin>','vec3 normal=normalize((viewMatrix*vec4(0.,1.,0.,0.)).xyz);vec3 nonPerturbedNormal=normal;').replace('#include <opaque_fragment>','vec3 li=(reflectedLight.directDiffuse+reflectedLight.indirectDiffuse)*3.14159265/uUpE;if(!(li.x>=0.&&li.x<99.))li=vec3(.6);vec3 vc=vC.x>=0.?vC:vec3(.12,.13,.05);outgoingLight=vc*min(li,vec3(1.25));\n#include <opaque_fragment>')};bm.customProgramCacheKey=()=>'blade';
  const NG=70000,grass=new THREE.InstancedMesh(tuft,bm,NG);grass.frustumCulled=false;grass.receiveShadow=true;grass.visible=false;scene.add(grass);let gR=0;
  function lawn(R){if(Math.abs(R-gR)<gR*.12)return;gR=R;const m=new THREE.Matrix4,q=new THREE.Quaternion,e=new THREE.Vector3(0,1,0),p=new THREE.Vector3,z=new THREE.Vector3;let sd=11;const rn=()=>(sd=(sd*16807)%2147483647)/2147483647,k=Math.min(2.2,Math.max(.8,Math.sqrt(3.1416*R*R/NG/.0085)));for(let i=0;i<NG;i++){const a=rn()*6.2832,r=R*Math.pow(rn(),.62),f=Math.min(1,(R-r)/(R*.25));p.set(Math.cos(a)*r,0,Math.sin(a)*r);q.setFromAxisAngle(e,rn()*6.2832);const h=(.7+.7*rn())*(.35+.65*f);z.set(k*(.8+.5*rn()),k*.5*h+.5*h,k*(.8+.5*rn()));grass.setMatrixAt(i,m.compose(p,q,z))}grass.instanceMatrix.needsUpdate=true}
  // light
  const sk=new THREE.DirectionalLight('#ffffff',0);sk.castShadow=true;sk.shadow.autoUpdate=false;sk.shadow.needsUpdate=true;sk.shadow.mapSize.set(2048,2048);scene.add(sk,sk.target);
  let cdf=null,row=null,W=0,Hh=0,px=null,tot=0;
  function env(buf){const h=new Uint16Array(buf);W=256;Hh=128;px=new Float32Array(W*Hh*4);for(let i=0;i<W*Hh;i++){for(let c=0;c<3;c++)px[i*4+c]=THREE.DataUtils.fromHalfFloat(h[i*3+c])*EX;px[i*4+3]=1}
    // the first row of the file is the top of the sky; a picture in the graphics card starts at the bottom
    const f=new Float32Array(px.length);for(let y=0;y<Hh;y++)f.set(px.subarray((Hh-1-y)*W*4,(Hh-y)*W*4),y*W*4);const t=new THREE.DataTexture(f,W,Hh,THREE.RGBAFormat,THREE.FloatType);t.mapping=THREE.EquirectangularReflectionMapping;t.minFilter=t.magFilter=THREE.LinearFilter;t.wrapS=THREE.RepeatWrapping;t.needsUpdate=true;const g=new THREE.PMREMGenerator(ren);scene.environment=g.fromEquirectangular(t).texture;g.dispose();
    cdf=new Float64Array(W*Hh);row=new Float64Array(Hh);tot=0;for(let y=0;y<Hh;y++){const dw=Math.cos((.5-(y+.5)/Hh)*Math.PI)*(Math.PI/Hh)*(2*Math.PI/W);let s=0;for(let x=0;x<W;x++){const o=(y*W+x)*4;s+=(.2126*px[o]+.7152*px[o+1]+.0722*px[o+2])*dw;cdf[y*W+x]=s}tot+=s;row[y]=tot}}
  const find=(a,lo,hi,v)=>{while(lo<hi){const m=(lo+hi)>>1;a[m]<v?lo=m+1:hi=m}return lo},hal=(i,b)=>{let f=1,r=0;while(i>0){f/=b;r+=f*(i%b);i=Math.floor(i/b)}return r};
  const V=new THREE.Vector3,Vx=new THREE.Vector3,Vy=new THREE.Vector3;
  function piece(i){const a=(i*.754877666+.5)%1,b=(i*.569840291+.5)%1,y=find(row,0,Hh-1,a*tot),s=y*W,e=cdf[s+W-1],x=find(cdf,s,s+W-1,b*e)-s,o=(s+x)*4,l=.2126*px[o]+.7152*px[o+1]+.0722*px[o+2],el=(.5-(y+hal(i+1,5))/Hh)*Math.PI,az=((x+hal(i+1,7))/W-.5)*2*Math.PI,c=Math.cos(el),dx=c*Math.cos(az),dz=c*Math.sin(az),k=Math.cos(u.uYaw.value),n=Math.sin(u.uYaw.value);return{d:[k*dx+n*dz,Math.sin(el),-n*dx+k*dz],e:[0,1,2].map(q=>px[o+q]*tot/l)}}
  // gathering
  let ms=null,A=null,B=null,n=0,sig='',at=0,sw=0,sh=0;const cam2=new THREE.OrthographicCamera(-1,1,1,-1,0,1),tri=new THREE.BufferGeometry;tri.setAttribute('position',new THREE.Float32BufferAttribute([-1,-1,0,3,-1,0,-1,3,0],3));tri.setAttribute('uv',new THREE.Float32BufferAttribute([0,0,2,0,0,2],2));
  const VS='varying vec2 vU;void main(){vU=uv;gl_Position=vec4(position.xy,0.,1.);}',mAdd=new THREE.ShaderMaterial({uniforms:{a:{value:null},b:{value:null}},vertexShader:VS,fragmentShader:'uniform sampler2D a,b;varying vec2 vU;void main(){vec3 c=texture2D(b,vU).rgb;bool bad=any(isnan(c))||any(isinf(c));gl_FragColor=texture2D(a,vU)+(bad?vec4(0.):vec4(min(max(c,0.),vec3(24.)),1.));}',depthTest:false,depthWrite:false,toneMapped:false}),
    mOut=new THREE.ShaderMaterial({uniforms:{a:{value:null}},vertexShader:VS,fragmentShader:'uniform sampler2D a;varying vec2 vU;void main(){vec4 c=texture2D(a,vU);gl_FragColor=vec4(c.rgb/max(c.a,1.),1.);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n}',depthTest:false,depthWrite:false,toneMapped:true});
  const fq=new THREE.Mesh(tri,mAdd),fs=new THREE.Scene;fq.frustumCulled=false;fs.add(fq);const full=(m,to)=>{fq.material=m;ren.setRenderTarget(to);ren.render(fs,cam2)};
  function size(){const z=ren.getDrawingBufferSize(new THREE.Vector2);if(ms&&z.x===sw&&z.y===sh)return;sw=z.x;sh=z.y;for(const t of[ms,A,B])t?.dispose();ms=new THREE.WebGLRenderTarget(sw,sh,{type:THREE.HalfFloatType,samples:4});const o={type:THREE.FloatType,depthBuffer:false,minFilter:THREE.NearestFilter,magFilter:THREE.NearestFilter};A=new THREE.WebGLRenderTarget(sw,sh,o);B=new THREE.WebGLRenderTarget(sw,sh,o);n=0}
  const reset=()=>{n=0;at=performance.now()};
  function aim(l,d,c,r,far){l.position.set(c[0]+d[0]*far,c[1]+d[1]*far,c[2]+d[2]*far);l.target.position.set(...c);l.target.updateMatrixWorld();l.updateMatrixWorld();const q=l.shadow.camera;q.left=q.bottom=-r;q.right=q.top=r;q.near=Math.max(.1,far-r*1.5);q.far=far+r*1.6;q.updateProjectionMatrix()}
  // one pass. sun: {d,e,...} its direction and colour; b: middle and half size of what throws shadows
  function pass(sun,sd,se,b){const i=n,far=Math.max(60,b.r*2.4),keep={i:sun.intensity,c:sun.color.clone(),e:scene.environmentIntensity,p:sun.position.clone(),t:sun.target.position.clone(),h:b.hemi.intensity,bias:sun.shadow.bias};
    // the sun is a disc behind thin haze
    V.set(...sd);Vx.set(V.z,0,-V.x).normalize();Vy.crossVectors(V,Vx);const a=hal(i+1,2)*6.28319,r=Math.sqrt(hal(i+1,3))*.0095;V.addScaledVector(Vx,Math.cos(a)*r).addScaledVector(Vy,Math.sin(a)*r).normalize();aim(sun,[V.x,V.y,V.z],b.c,b.r,far);sun.shadow.bias=sk.shadow.bias=-.00035;
    const p=piece(i),low=p.d[1]<0?.75:1;aim(sk,p.d,b.c,b.r,far);sk.color.setRGB(...p.e.map(v=>v*low*b.k));sk.intensity=1;sk.shadow.needsUpdate=true;sk.shadow.normalBias=sun.shadow.normalBias*.7;U.uS2.value.set(...p.d);U.uSt.value=1;scene.environmentIntensity=keep.e*.10;b.hemi.intensity=0;
    cam.setViewOffset(sw,sh,hal(i+1,2)-.5,hal(i+1,3)-.5,sw,sh);ren.setRenderTarget(ms);ren.render(scene,cam);cam.clearViewOffset();
    if(!n){ren.setRenderTarget(A);ren.setClearColor(0,0);ren.clear()}mAdd.uniforms.a.value=A.texture;mAdd.uniforms.b.value=ms.texture;full(mAdd,B);[A,B]=[B,A];n++;
    U.uSt.value=0;sk.intensity=0;sun.intensity=keep.i;sun.color.copy(keep.c);sun.position.copy(keep.p);sun.target.position.copy(keep.t);sun.target.updateMatrixWorld();sun.shadow.bias=keep.bias;scene.environmentIntensity=keep.e;b.hemi.intensity=keep.h}
  const show=t=>{mOut.uniforms.a.value=t;full(mOut,null)};
  return{u,dome,gm,sk,grass,lawn,env,reset,get n(){return n},max:256,size,pass,show:()=>show(A.texture),live(){size();ren.setRenderTarget(ms);ren.render(scene,cam);show(ms.texture)},
    wait:180,min:6,
  // as many passes in one frame as the graphics card can take without making the program slow
  step(sun,sd,b){const now=performance.now(),dt=now-(this.t0||0);this.t0=now;this.k=Math.max(1,Math.min(8,(this.k||1)*(dt<24?1.25:dt>45?.6:1)));for(let q=0;q<Math.floor(this.k)&&n<this.max;q++)pass(sun,sd,null,b)},
  changed(s){if(s===sig)return false;sig=s;reset();return true},since:()=>performance.now()-at}}
