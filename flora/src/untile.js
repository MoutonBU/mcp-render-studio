// Bark, moss and other pictures cover a tree many times over. Here every patch of the surface looks up its own place in the picture, so nothing
// repeats (after Inigo Quilez, "texture repetition"). The patches follow the surface in space, so there is no seam round the stem, and where two
// meet, the raised parts of one run over into the hollows of the other.
export const NOISE3=`float un3(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);vec4 a=vec4(0.,1.,57.,58.)+dot(i,vec3(1.,57.,113.)),b=a+113.;a=fract(sin(a*.10317+1.7)*43758.5453);b=fract(sin(b*.10317+1.7)*43758.5453);vec4 c=mix(a,b,f.z);vec2 d=mix(c.xz,c.yw,f.x);return mix(d.x,d.y,f.y);}
`;
export const UNTILE=NOISE3+`vec4 unA,unB;float unF=0.,unW=0.;
/* whole numbers only, so the program works out the very same patches when it moves the surface (see relief.js) */
float uh3(ivec3 i){uvec3 q=uvec3(i);uint h=(q.x*374761393u)^(q.y*668265263u)^(q.z*1274126177u);h=(h^(h>>13))*1274126177u;h^=h>>16;return float(h>>8)*(1./16777216.);}
float ut3(vec3 p){ivec3 i=ivec3(floor(p));vec3 f=fract(p);f=f*f*(3.-2.*f);vec4 a=vec4(uh3(i),uh3(i+ivec3(1,0,0)),uh3(i+ivec3(0,1,0)),uh3(i+ivec3(1,1,0))),b=vec4(uh3(i+ivec3(0,0,1)),uh3(i+ivec3(1,0,1)),uh3(i+ivec3(0,1,1)),uh3(i+ivec3(1,1,1))),c=mix(a,b,f.z);vec2 d=mix(c.xz,c.yw,f.x);return mix(d.x,d.y,f.y);}
/* p: place on the tree in metres, tl: pictures to the metre, k: how much it is broken up */
void untile(vec3 p,float tl,float k){vec3 q=p*tl*vec3(.45,.27,.45);float n=(ut3(q)*.70+ut3(q*2.1+7.3)*.30)*12.*step(.001,k)*k,i=floor(n);unF=n-i;vec2 h=fract(vec2(.7548776662,.569840291)*(i+1.)*3.),g=fract(vec2(.7548776662,.569840291)*(i+2.)*3.);unA=vec4(h,mod(i,2.)<.5?1.:-1.,0.);unB=vec4(g,mod(i,2.)<.5?-1.:1.,0.);if(k<.001){unA=unB=vec4(0.,0.,1.,0.);unF=0.;}}
vec2 unUA(vec2 u){return vec2(u.x*unA.z,u.y)+unA.xy;}vec2 unUB(vec2 u){return vec2(u.x*unB.z,u.y)+unB.xy;}
float unMix(vec3 a,vec3 b){return smoothstep(.40,.60,unF+dot(b-a,vec3(.3,.6,.1))*1.6);}
/* weather and age on top: broad light and dark, warm and cool, and pale crusts of lichen on the ridges */
vec3 unAge(vec3 c,vec3 p,float li,float hi){float a=un3(p*vec3(1.9,.8,1.9)+3.1)*.5+un3(p*vec3(6.1,2.6,6.1))*.3+un3(p*vec3(.55,.3,.55)+9.)*.2;c*=.46+1.06*a;/* rain runs down in dark tracks, dust and sun leave pale ones */{float w=un3(p*vec3(7.5,.62,7.5)+61.)*.65+un3(p*vec3(19.,1.7,19.)+5.)*.35;c*=mix(.60,1.14,smoothstep(.30,.62,w));}c*=mix(vec3(1.07,1.,.90),vec3(.94,1.,1.07),un3(p*.9+21.));
  if(li>0.){float r=smoothstep(.50,.74,un3(p*vec3(1.4,.9,1.4)+40.)*.75+un3(p*5.+11.)*.25),s=un3(p*23.)*.6+un3(p*71.)*.4,m=smoothstep(.55,.66,s+hi*.18)*r*li;c=mix(c,vec3(.30,.33,.25)*(.75+.5*un3(p*130.)),m*.62);}return c;}
`;
// The same thing baked into one large picture for files that go to other programs: two pictures wide and four high, and it joins up on every
// side and at the middle, so it fits any stem.
const hs=(a,b,c)=>{const s=Math.sin(a*127.1+b*311.7+c*74.7)*43758.5453;return s-Math.floor(s)},sm=(a,b,x)=>{const t=Math.min(1,Math.max(0,(x-a)/(b-a)));return t*t*(3-2*t)};
export function bigBark(map,nrm,rgh,S){const W=S*2,H=S*4,px=i=>{if(!i)return null;const c=document.createElement('canvas');c.width=c.height=S;const x=c.getContext('2d',{willReadFrequently:true});x.drawImage(i,0,0,S,S);return x.getImageData(0,0,S,S).data},src=[map,nrm,rgh].map(px),out=src.map(s=>s&&new Uint8ClampedArray(W*H*4)),NU=2,NV=4;
  const n2=(u,v,mu,mv,q)=>{const i=Math.floor(u),j=Math.floor(v),f=sm(0,1,u-i),g=sm(0,1,v-j),h=(a,b)=>hs(((a%mu)+mu)%mu,((b%mv)+mv)%mv,q);return(h(i,j)*(1-f)+h(i+1,j)*f)*(1-g)+(h(i,j+1)*(1-f)+h(i+1,j+1)*f)*g};
  const row=new Float32Array(W),L=i=>(src[0][i]*.3+src[0][i+1]*.6+src[0][i+2]*.1)/255;
  for(let y=0;y<H;y++){const v=y/S,k1=n2(.5,v*NV/4,99,NV,5)*.7+n2(.5,v*NV/2,99,NV*2,8)*.3;for(let x=0;x<W;x+=4){const u=x/S,b=Math.abs(u-Math.round(u)),s=sm(.05,.22,b),k2=s>0?n2(u*NU/2,v*NV/4,NU,NV,1)*.7+n2(u*NU,v*NV/2,NU*2,NV*2,2)*.3:0;row[x/4]=(k1*(1-s)+k2*s)*10}row[W/4]=row[0];
    for(let x=0;x<W;x++){const q=x/4|0,t=(x&3)/4,k=row[q]*(1-t)+row[q+1]*t,i=Math.floor(k),f=k-i,at=n=>{const sx=hs(n,3,1)*S|0,sy=hs(n,9,2)*S|0,X=((n&1?-x:x)%S+S+sx)%S,Y=(y+sy)%S;return(Y*S+X)*4},a=at(i),b=at(i+1),w=sm(.40,.60,f+(L(b)-L(a))*1.6),o=(y*W+x)*4;
      for(let e=0;e<3;e++){const s=src[e];if(!s)continue;let r0=s[a],r1=s[b];if(e===1){if(i&1)r0=255-r0;if(!(i&1))r1=255-r1}out[e][o]=r0+(r1-r0)*w;out[e][o+1]=s[a+1]+(s[b+1]-s[a+1])*w;out[e][o+2]=s[a+2]+(s[b+2]-s[a+2])*w;out[e][o+3]=255}}}
  return out.map(d=>{if(!d)return null;const c=document.createElement('canvas');c.width=W;c.height=H;c.getContext('2d').putImageData(new ImageData(d,W,H),0,0);return c})}
