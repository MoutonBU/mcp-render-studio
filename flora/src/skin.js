// The skin of big leaves, painted on the graphics card: veins of three orders, the little fields between them, wax, streaks, spots, dry tips and eaten edges.
// Every picture holds four different leaves of the plant side by side, so no two neighbours look alike. Colours are shares of the leaf colour, .48 being the colour itself.
import*as THREE from'three';
let ren=null;export const setPainter=r=>{ren=r};
const NOISE=`
float h1(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
vec2 h2(vec2 p){vec3 q=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));q+=dot(q,q.yzx+33.33);return fract((q.xx+q.yz)*q.zy);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*f*(f*(f*6.-15.)+10.);return mix(mix(h1(i),h1(i+vec2(1,0)),f.x),mix(h1(i+vec2(0,1)),h1(i+vec2(1,1)),f.x),f.y);}
float fb(vec2 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*vn(p);p=mat2(1.6,1.2,-1.2,1.6)*p+7.3;a*=.5;}return s/.97;}
float f3(vec2 p){return (vn(p)*.57+vn(p*2.1+3.7)*.28+vn(p*4.3+9.1)*.15);}
// distance to the nearest point, to the border between two cells, and a number for the cell
vec3 vor(vec2 p){vec2 i=floor(p),f=fract(p),mg,mr;float md=9.,id=0.;for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){vec2 g=vec2(x,y),r=g+h2(i+g)*.86+.07-f;float d=dot(r,r);if(d<md){md=d;mr=r;mg=g;id=h1(i+g+.5);}}float me=9.;for(int y=-2;y<=2;y++)for(int x=-2;x<=2;x++){vec2 g=mg+vec2(x,y),r=g+h2(i+g)*.86+.07-f;if(dot(mr-r,mr-r)>1e-5)me=min(me,dot(.5*(mr+r),normalize(r-mr)));}return vec3(sqrt(md),me,id);}
float ss(float a,float b,float x){float t=clamp((x-a)/(b-a),0.,1.);return t*t*(3.-2.*t);}
float tri(float x){return abs(fract(x)-.5)*2.;}`;
const FRAG=`precision highp float;varying vec2 vU;uniform int uPass;uniform float uNx,uNy,uAsp,uScanOn;uniform vec2 uPx;uniform sampler2D tScan;${NOISE}
#if KIND>=4
const vec3 TAN=vec3(.46,.21,.13),DARK=vec3(.22,.10,.07),YEL=vec3(.62,.50,.34);
#else
const vec3 TAN=vec3(1.,.42,.64),DARK=vec3(.60,.20,.28),YEL=vec3(.86,.60,.38);
#endif
// spots, dry edges and dry tips. q: place on the blade in half widths, e: distance to the edge, y: along the leaf, k: how much this leaf has suffered
void harm(vec2 q,float e,float y,float s,float k,float y0,inout vec3 c,inout float r,inout float h){
  for(int o=0;o<2;o++){float sc=o==0?2.2:9.;vec3 v=vor(q*sc+s*17.+float(o)*5.);float on=step(1.-k*(o==0?.05:.10),v.z),wr=fb(q*sc*4.+s),d=v.x*(1.+1.1*(wr-.5)),rr=(.05+.20*fract(v.z*97.)*fract(v.z*97.))*(o==0?1.:.8);
    float hal=on*ss(rr*2.8,rr*.8,d),ct=on*ss(rr*1.25,rr*.75,d);c=mix(c,YEL*(.8+.3*vn(q*30.)),hal*.40);c=mix(c,mix(TAN,DARK,ss(.45,.7,wr))*(.75+.4*fb(q*22.+s)),ct*.88);r=mix(r,1.,ct);h-=ct*.12;}
  float n=fb(vec2(y*7.,s*3.+sign(q.x)*5.)),m=fb(q*9.+s),w=(n-.74+.20*k)*.45+.006*k,dr=ss(w+.016,w-.016,e+.06*(m-.5)),ha=ss(w+.12,w,e);
  float tp=1.-(.006+.075*k*vn(vec2(s*3.1,4.)))-.05*(m-.5)*(.15+k),dt=ss(tp-.006,tp+.006,y),ht=ss(tp-.07,tp,y);
  c=mix(c,YEL*(.75+.4*m),max(ha*step(.0,w),ht*(.3+.7*k))*.6);float dd=max(dr*step(.0,w),dt);c=mix(c,mix(TAN,DARK,ss(.55,.75,m))*(.75+.45*fb(q*vec2(26.,9.)+s)),dd*.95);r=mix(r,1.05,dd);h+=dd*(m-.5)*.6;
  // dust and rain marks
  float du=ss(.52,.80,fb(q*3.1+s*2.))*.10;c=mix(c,vec3(.62,.58,.62),du);r=mix(r,1.,du*2.5);}
void leaf(vec2 uv,out vec3 c,out float r,out float h){float t=floor(uv.x*4.),x=clamp((fract(uv.x*4.)*2.-1.)/.965,-1.,1.),y=clamp(uv.y,0.,1.),a=abs(x),s=t*7.31+KSEED,k=t<.5?.05:t<1.5?.16:t<2.5?.34:.80;vec2 q=vec2(x,y/uAsp);
  float big=fb(q*vec2(1.1,.9)+s),mid=fb(q*vec2(3.2,3.)+s*2.),fin=fb(q*vec2(21.,21.)+s);c=vec3(.48);r=.84;h=0.;float lum=1.+(big-.5)*.46+(mid-.5)*.26,hue=(fb(q*.9+s*5.)-.5)*1.;float age=(t-1.5)*.05;
#if KIND==0
  // parallel veins: grasses, irises, lilies, palms
  float wob=(vn(vec2(y*5.,s))-.5)*.10,p=(x*.5+.5)*NV+wob*(1.-a),id=floor(p),str=.35+.65*h1(vec2(id,s)),ve=ss(.42,0.,abs(fract(p)-.5)),fi=tri(p*2.+wob*3.),st=f3(vec2(x*46.+s*9.,y*2.2+s)),st2=f3(vec2(x*17.+s*3.,y*5.5));
  float cr=ss(.80,1.,tri(y*150./max(uAsp*12.,1.)+h1(vec2(id,3.))*7.+vn(vec2(p*2.,y*60.))))*.5;
  h=ve*str*.50+fi*.14+(mid-.5)*.5-ss(.10,.0,a)*KEEL;lum*=1.+(st-.5)*.34+(st2-.5)*.22+ve*str*.10-(1.-fi)*.04+cr*cr*.035*ss(.5,.8,mid);c*=lum;c*=mix(vec3(1.),vec3(1.26,1.16,1.05),ss(.055,.0,a)*KEEL);
  c=mix(c,vec3(.86,.70,.62)*(.9+.2*st),ss(.10,.0,y)*.55);c*=mix(vec3(1.),vec3(1.12,1.03,.86),ss(.55,1.,y)*.6);c=mix(c,YEL*lum,ss(.70,.86,st2)*ss(.4,.8,h1(vec2(id*3.,s)))*.22*k);r+=(st-.5)*.22-ve*.05;
  harm(vec2(x*1.5,y*4./max(.06,uAsp)*.12),1.-a,y,s,k,0.,c,r,h);
#elif KIND==1
  // a heart or arrow blade: strong side veins that branch, fields between them that bulge up
  float v=(y-.48)/.515;if(v<0.){float g=f3(vec2(x*9.,y*70.+s));c=vec3(.60,.52,.42)*(.82+.36*g);h=g*.4;r=.74;return;}
  float n=NV,tq=pow(a,.9),p=v*n+(vn(vec2(a*2.4,v*n*.7+s))-.5)*.18-.10,d=fract(p)-.5,sv=floor(p),wd=mix(.085,.020,tq),ve=ss(wd,wd*.25,abs(d))*ss(1.02,.93,a),vs=ss(wd*4.5,wd,abs(d));
  // branches of the side veins, leaning towards the edge
  float sd=sign(d),ad=abs(d)*2.,b=a*6.5-ad*.75+h1(vec2(sv,sd+s))*3.+(vn(vec2(a*9.,ad*4.+sv))-.5)*.5,bw=mix(.10,.05,ad),br=ss(bw,bw*.3,abs(fract(b)-.5))*ss(1.05,.6,ad)*ss(.03,.12,a);
  vec3 ne=vor(vec2(a*30.,v*n*7.5)+s*3.),n2=vor(vec2(a*74.,v*n*18.)+s);float net=ss(.11,.02,ne.y),nf=ss(.13,.02,n2.y);
  float mr=ss(.055,.018,a),ed=ss(.975,.995,a);h=(1.-ad*.0)*(ss(0.,.55,abs(d))*.95)+ss(.0,.35,abs(fract(b)-.5))*.30-net*.16-nf*.05-mr*1.1+(mid-.5)*.5;
  lum*=1.-.10*(1.-net)+(ne.z-.5)*.07+(n2.z-.5)*.05;c*=lum;c*=mix(vec3(.94,.97,.98),vec3(1.22,1.13,1.04),vs*.55);c=mix(c,vec3(.80,.72,.52)*(.92+.2*fin),clamp(ve*.80+br*.34+net*.10+nf*.05+mr*.95,0.,1.));c=mix(c,vec3(.74,.58,.44),ed*.6);r+=(ne.z-.5)*.10+(mid-.5)*.18-vs*.05;
  harm(vec2(x*1.25,v*1.5+.4),1.-a,.5+v*.5,s,k,0.,c,r,h);
#elif KIND==2
  // banana and strelitzia: hundreds of fine side veins, a thick pale midrib, a brown torn edge
  float y0=Y0;if(y<y0){float g=f3(vec2(x*7.,y*40.+s));c=vec3(.66,.58,.44)*(.80+.40*g);h=g*.4-ss(.35,0.,a)*.6;r=.72;return;}
  float p=(y+a*.075+(vn(vec2(a*2.,y*7.+s))-.5)*.008)*NV,id=floor(p),str=h1(vec2(id,s+sign(x))),li=ss(.45,.05,abs(fract(p)-.5)),wide=vn(vec2(p*.17,s+sign(x)*3.)),pl=vn(vec2(p*.055,s*2.+sign(x)));
  h=li*(.10+.45*str*str)*RIB+wide*.9+pl*1.5+(mid-.5)*.9-ss(.10,.03,a)*1.2;lum*=1.+(str-.5)*.16+(wide-.5)*.28+li*.05*RIB+(f3(vec2(a*5.,p*1.3))-.5)*.14+(f3(vec2(p*.6,a*2.+s))-.5)*.12;c*=lum;c*=mix(vec3(1.),vec3(1.10,1.03,.86),pl*.5);
  float mr=ss(.055,.028,a);c=mix(c,vec3(.86,.78,.52)*(.9+.2*fin),mr*.92);c=mix(c,vec3(.66,.52,.40),ss(.982,.998,a)*.8);
  float sp=step(.955-.03*k,h1(vec2(floor(p*.5),s*2.+sign(x))))*ss(1.-.55*h1(vec2(floor(p*.5),9.)),1.,a)*ss(.5,.1,abs(fract(p*.5)-.5));c=mix(c,TAN*.8,sp*.85);r+=(wide-.5)*.16+(big-.5)*.12;harm(vec2(x*1.6,y/uAsp*2.),1.-a,y,s,k,0.,c,r,h);
#elif KIND==3
  // a fern leaflet: midrib, side veins that fork on their way out, fields that arch between them
  float w=(fb(vec2(x*2.,y*5.)+s)-.5)*.16,p=y*12.-a*1.1+w,d=abs(fract(p)-.5),fk=ss(.35,.55,a),d2=min(abs(fract(p)-.5-(a-.40)*.42),abs(fract(p)-.5+(a-.40)*.42)),ve=ss(.085,.02,mix(d,d2,fk))*ss(1.02,.82,a),rb=ss(.085,.02,a);vec3 ne=vor(vec2(x*11.,y*22.)+s);
  h=ss(0.,.4,mix(d,d2,fk))*.42-rb*.9+(fin-.5)*.30+(mid-.5)*.6;lum*=1.+(ne.z-.5)*.10+(fin-.5)*.14;c*=lum;c=mix(c,vec3(.78,.70,.46),clamp(ve*.13+rb*.62,0.,1.));c*=mix(vec3(1.),vec3(1.14,1.05,.88),ss(.5,1.,y)*.7);c=mix(c,vec3(.70,.55,.40),ss(.96,1.,a)*.35);r+=(fin-.5)*.16;
  harm(vec2(x*.75,y*2.),1.-a,y,s,k*.7,0.,c,r,h);
#else
  // thick leaves under wax: the wax wears off in rubs, runs and scars
  float fib=f3(vec2(x*34.+s,y*3.)),wax=fb(q*vec2(2.4,2.)+s*3.),rub=ss(.56,.80,fb(q*vec2(5.,3.5)+s*4.)),run=ss(.62,.80,f3(vec2(x*13.+s*5.,y*2.4))),pit=vor(q*vec2(26.,26.)+s).x,dt=ss(.30,.12,pit)*step(.55,h1(floor(q*26.)+s));
  h=(wax-.5)*1.1+(fib-.5)*.30+dt*.10-rub*.10+(fin-.5)*.42+(fb(q*vec2(60.,60.)+s)-.5)*.22;lum*=1.+(wax-.5)*.34+(fib-.5)*.10;c*=lum;c=mix(c,vec3(.60,.56,.62)*lum,ss(.35,.75,wax)*.30);c*=mix(vec3(1.),vec3(.80,.92,.76),rub*.65);c*=mix(vec3(1.),vec3(.90,.97,.88),run*.5);r+=(wax-.5)*.30-rub*.24;
#if KIND==5
  {float ph=y*17.,to=.10*abs(sin(ph*3.1416));float l1=ss(.022,0.,abs(a-(.70-to+.03*sin(y*5.+s)))),l2=ss(.018,0.,abs(a-(.44-to+.02*sin(y*7.+s))));float pr=(l1+.6*l2)*ss(.06,.2,y)*ss(.94,.7,y)*(.3+.9*big);c=mix(c,vec3(.72,.68,.72),pr*.42);h+=pr*.35;}
#endif
#if KIND==6
  c=mix(c,vec3(.56,.17,.18)*(.6+.6*wax),clamp(ss(.925,.985,a)*(.60+.5*vn(vec2(y*4.,s)))*.95*ss(.12,.35,y)+ss(.965,1.,y)*.5,0.,1.));c=mix(c,vec3(.70,.66,.50),ss(.35,.0,y)*.5);
#endif
#if KIND==7
  {vec3 z=texture2D(tScan,vec2(x*.47+.5,clamp(y+.012*sin(t*2.),0.,1.))).rgb;float g=dot(z,vec3(.3,.6,.1));c=c*mix(vec3(1.),clamp(pow(z/vec3(.895,.90,.885),vec3(2.2)),.45,1.7),.60*uScanOn);
#if !defined(ZEBRA)&&!defined(BANDS)
  c*=1.38;
#endif
  h+=g*.8*uScanOn;c=mix(c,vec3(.80,.80,.70),dt*.35*step(1.5,t));}
#ifdef SPOTS
  {/* pale oval spots in loose cross rows, as on the soap aloe */vec2 q=vec2(x*3.1+s,y/uAsp*2.3+.22*sin(x*5.+s));vec3 v=vor(q);float d=ss(.34,.20,v.x)*step(.18,v.z)*ss(1.,.9,a)*(.75+.25*vn(q*3.));c=mix(c,vec3(1.0,.95,.86),d*.70);r+=d*.05;}
#endif
#ifdef ZEBRA
  {/* white raised ridges across the leaf */float z=y/uAsp*4.6+.10*(vn(vec2(x*4.+s,y*14.))-.5)+.05*x*x,d=ss(.58,.80,tri(z))*ss(1.02,.8,a)*(.75+.6*vn(vec2(x*7.+s,y*40.)));c=mix(c,vec3(1.25,1.10,1.25),clamp(d,0.,1.)*.95);h+=d*.5;}
#endif
#ifdef BANDS
  {/* pale marbled bands across a dark blade, and a yellow rim */float z=y/uAsp*2.6+.55*(fb(vec2(x*2.2+s*3.,y/uAsp*3.))-.5)+.10*abs(x)*sin(s*7.),b=ss(.30,.62,tri(z)+.45*(vn(vec2(x*9.+s,y/uAsp*16.))-.5));c=mix(c*vec3(.56,.60,.58),c*vec3(1.46,1.36,1.16),b);float e=ss(.80,.86,a+.03*sin(y/uAsp*4.+s));c=mix(c,vec3(1.05,.86,.42)*(.85+.2*wax),e);}
#endif
#endif
  harm(vec2(x*1.1,y/uAsp*1.1),1.-a,y,s,k*.75,0.,c,r,h);
#endif
  c*=vec3(1.+hue*.26,1.+hue*.03,1.-hue*.30);c*=vec3(1.+age*1.1,1.+age*.2,1.-age);}
void main(){vec3 c;float r,h;leaf(vU,c,r,h);if(uPass==0){c=clamp(c,0.,1.);gl_FragColor=vec4(mix(c*12.92,1.055*pow(max(c,vec3(1e-5)),vec3(1./2.4))-.055,step(.0031308,c)),1.);}else if(uPass==2)gl_FragColor=vec4(1.,clamp(r,.2,1.),0.,1.);else{vec3 c2;float r2,hx,hy;leaf(vU+vec2(uPx.x,0.),c2,r2,hx);leaf(vU+vec2(0.,uPx.y),c2,r2,hy);vec3 n=normalize(vec3((h-hx)*uNx,(h-hy)*uNy,1.));gl_FragColor=vec4(n*.5+.5,1.);}}`;
// kind: shader kind, tile width and height, half widths per length, strength of the relief across and along, other numbers
const KINDS={blade:[0,256,2048,.10,{NV:'12.',KEEL:'.55'},8,8],strap:[0,256,2048,.10,{NV:'13.',KEEL:'.30'},5,8],pinna:[0,256,1024,.10,{NV:'9.',KEEL:'.8'},10,8],heart:[1,512,1024,.7,{NV:'8.'},3.6,4.4],paddle:[2,512,1024,.32,{NV:'120.',Y0:'.47',RIB:'1.'},9,13],cane:[2,512,1024,.32,{NV:'130.',Y0:'.02',RIB:'1.'},9,13],nest:[2,512,1024,.25,{NV:'150.',Y0:'.02',RIB:'.35'},8,9],banana:[2,512,1024,.32,{NV:'150.',Y0:'.15',RIB:'1.'},9,13],frond:[3,256,512,.4,{},5,6],agave:[5,512,1024,.22,{},4.5,5],sword:[7,256,1024,.2,{},5,5],spotted:[7,256,1024,.2,{SPOTS:1},5,5],zebra:[7,256,1024,.2,{ZEBRA:1},6,6],snake:[7,256,1024,.12,{BANDS:1},3.5,4],spoon:[6,512,512,.7,{},4,4],finger:[4,256,512,.4,{},5,5],pad:[4,512,512,.8,{},6,6]};
export const skinned=k=>!!ren&&k in KINDS;
// which skin a leaf outline wears
export const skinFor=k=>k in KINDS?k:/^(heart|arrow|cordate|lily|float|monstera)$/.test(k)?'heart':/^(elliptic|ovate|obovate|round)$/.test(k)?'cane':'strap';
const made=new Map;let quad=null;
export function leafSkin(kind,scan){if(!skinned(kind))return null;const key=kind+(scan?'s':'');if(made.has(key))return made.get(key);const[K,w,H,asp,def,nx,ny]=KINDS[kind],W=w*4;
  quad??=(()=>{const s=new THREE.Scene,m=new THREE.Mesh(new THREE.PlaneGeometry(2,2),null);m.frustumCulled=false;s.add(m);return{s,m,c:new THREE.OrthographicCamera(-1,1,1,-1,0,1)}})();
  const tS=scan?new THREE.CanvasTexture(scan):null;if(tS){tS.wrapS=tS.wrapT=THREE.ClampToEdgeWrapping;tS.colorSpace=THREE.SRGBColorSpace}
  const mat=new THREE.ShaderMaterial({defines:{KIND:K,KSEED:(kind.length*3.7+kind.charCodeAt(0)*.13).toFixed(2),...def},uniforms:{uPass:{value:0},uNx:{value:nx},uNy:{value:ny*asp*2},uAsp:{value:asp},uScanOn:{value:scan?1:0},uPx:{value:new THREE.Vector2(1/W,1/H)},tScan:{value:tS}},vertexShader:'varying vec2 vU;void main(){vU=uv;gl_Position=vec4(position.xy,0.,1.);}',fragmentShader:FRAG,depthTest:false,depthWrite:false,toneMapped:false});
  const rt=new THREE.WebGLRenderTarget(W,H,{depthBuffer:false,generateMipmaps:false,minFilter:THREE.LinearFilter,magFilter:THREE.LinearFilter}),old=ren.getRenderTarget(),px=new Uint8Array(W*H*4),au=ren.autoClear,out=[];ren.autoClear=true;quad.m.material=mat;
  for(let p=0;p<3;p++){mat.uniforms.uPass.value=p;ren.setRenderTarget(rt);ren.render(quad.s,quad.c);ren.readRenderTargetPixels(rt,0,0,W,H,px);const c=document.createElement('canvas');c.width=W;c.height=H;const x=c.getContext('2d'),d=x.createImageData(W,H),r=W*4;for(let j=0;j<H;j++)d.data.set(px.subarray((H-1-j)*r,(H-j)*r),j*r);x.putImageData(d,0,0);const t=new THREE.CanvasTexture(c);if(!p)t.colorSpace=THREE.SRGBColorSpace;t.anisotropy=8;out.push(t)}
  ren.setRenderTarget(old);ren.autoClear=au;rt.dispose();mat.dispose();tS?.dispose();const o={map:out[0],normal:out[1],rough:out[2],tiles:4};made.set(key,o);return o}
// one of the four leaves on the picture
export const skinUV=(g,t)=>{const u=g.attributes.uv;for(let i=0;i<u.count;i++)u.setX(i,(Math.min(.999,Math.max(.001,u.getX(i)))+t)/4);return g};
