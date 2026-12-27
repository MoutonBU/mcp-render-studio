// Gives the picture of a broad leaf the depth that a flat scan loses: the veins stand out from the blade, the blade swells between them,
// and the wax is worn in some places, so that light never lies evenly over it.
import{n1,n2}from'./live.js';
const ss=(a,b,x)=>{const t=Math.min(1,Math.max(0,(x-a)/(b-a)));return t*t*(3-2*t)},fr=x=>x-Math.floor(x);
// side veins: how many on each side, how steep they rise (0 square to the midrib, 1 at 45 degrees), how far they bend up, strength
const NET={elliptic:[9,.55,.5,1],ovate:[8,.6,.7,1],obovate:[8,.7,.5,.9],round:[6,.75,.8,1],lanceolate:[13,.8,.8,.75],milkwood:[13,.35,.35,.6]};
// a mean over a square window that only counts the pixels of the leaf
function blur(v,m,W,H,r){const t=new Float32Array(W*H),n=new Float32Array(W*H),o=new Float32Array(W*H);for(let j=0;j<H;j++){let s=0,c=0;const J=j*W;for(let i=-r;i<W;i++){const a=i+r,b=i-r-1;if(a<W&&m[J+a]){s+=v[J+a];c++}if(b>=0&&m[J+b]){s-=v[J+b];c--}if(i>=0){t[J+i]=s;n[J+i]=c}}}
  for(let i=0;i<W;i++){let s=0,c=0;for(let j=-r;j<H;j++){const a=j+r,b=j-r-1;if(a<H){s+=t[a*W+i];c+=n[a*W+i]}if(b>=0){s-=t[b*W+i];c-=n[b*W+i]}if(j>=0)o[j*W+i]=c>0?s/c:0}}return o}
// p: colours, q: alpha, both 0 to 255 for the whole picture; h: relief, changed in place. Returns the roughness of every pixel, 0 to 255
export function veined({p,q,h,W,H,w,hh,four,kind,wax=.5,comp}){const rough=new Uint8ClampedArray(W*H).fill(235),K0=comp?1.7:/maple|arc|oak/.test(kind)?1.7:2.1,net0=comp?null:NET[kind],T=four?4:1,gl=ss(.55,.85,wax);
  for(let t=0;t<T;t++){/* the fourth scan of the untoothed leaves has clear veins of its own; the others only their colour */const net=t===3?null:net0,K=net?.45:K0;const ox=(t&1)*w,oy=(t>1?1:0)*hh,N=w*hh,Y=new Float32Array(N),m=new Uint8Array(N),L=new Int32Array(hh).fill(-1),R=new Int32Array(hh);let sum=0,c=0;const M=[0,0,0];
    for(let j=0;j<hh;j++)for(let i=0;i<w;i++){const a=((oy+j)*W+ox+i)*4,k=j*w+i;if(q[a+3]>90){m[k]=1;const y=p[a]*.3+p[a+1]*.6+p[a+2]*.1;Y[k]=y;sum+=y;c++;M[0]+=p[a];M[1]+=p[a+1];M[2]+=p[a+2];if(L[j]<0)L[j]=i;R[j]=i}}
    if(!c)continue;const Ym=sum/c,B=blur(Y,m,w,hh,Math.max(3,Math.round(w*(comp?.02:.045)))),sd=t*17.3+w*.01;let hw=0,j0=hh,j1=0;for(let j=0;j<hh;j++)if(L[j]>=0){const e=(R[j]-L[j])/2;hw=Math.max(hw,e);if(e>w*.05){j0=Math.min(j0,j);j1=Math.max(j1,j)}}
    const len=Math.max(1,j1-j0),[nv,st,bn,str]=net||[0,0,0,0];
    for(let j=0;j<hh;j++){if(L[j]<0)continue;const cx=(L[j]+R[j])/2,e=Math.max(1,(R[j]-L[j])/2),v=(j1-j)/len;for(let i=L[j];i<=R[j];i++){const k=j*w+i;if(!m[k])continue;const a=(oy+j)*W+ox+i,y=Y[k],D=y-B[k];const dark=net?ss(16,44,-(y-Ym)):0;if(net){/* the shine that was in the scan goes, spots and holes stay */const f=.82*(1-dark);for(let e=0;e<3;e++)p[a*4+e]+=(M[e]/sum*y-p[a*4+e])*f}let g=net?(Ym+(B[k]-Ym)*.16+D*K)*(1-dark)+y*dark:Ym+(B[k]-Ym)*.55+D*K,r=1,G=1,b=1,z=0,ro=0;const X=(i-cx)/hw,ax=Math.abs(X),u=(i-cx)/e,au=Math.abs(u),s=X<0?0:.5;
      const big=n2(i/w*3+sd,j/hh*5,3),mid=n2(i/w*11+sd,j/hh*22*hh/w/2,7),gr=n2(i*.21,j*.21,11);
      if(net){/* how far along the row of side veins this point lies */const wb=.10*n1(v*9+s*7+sd,2)+.05*mid,f=(v*len/hw-ax*st-ax*ax*bn*.5)*nv*hw/len+s+wb,q0=fr(f),d=Math.abs(q0-.5)*2,cell=Math.floor(f),taper=(1-.55*au)*ss(1,.86,au),W1=.075+.05*(1-au),sv=ss(1-W1,1-W1*.3,d)*taper,mr=ss(.055*(1.15-.75*v),.012,ax)*(1-.35*v),
          /* small veins run like rungs from one side vein to the next, and a fine net fills the rest */ q1=fr(ax*nv*1.5+.35*Math.sin(q0*6.28+cell)+cell*.37+.25*n2(i*.03,j*.03,5)),tv=ss(.80,.97,Math.abs(q1-.5)*2)*(1-sv)*.8,e1=Math.abs(n2(i*.085+cell,j*.085,21)),fv=ss(.10,0,e1)*.5,puff=Math.pow(Math.sin(Math.PI*Math.min(1,Math.max(0,1-Math.abs(d)))*.5),.6);
        const S=str*(1-.45*gl),vv=Math.min(1,mr*1.0+sv*.62*S+tv*.20*S+fv*.12*S);g*=1+.055*(puff-.5)*(1-mr);r+=vv*.50;G+=vv*.46;b+=vv*.20;z+=puff*.22*S+(mr*-.55-sv*.30*S-tv*.10*S-fv*.05*S);ro+=vv*22}
      else if(!comp){/* scanned veins: what is paler than its surroundings is a vein */ro+=Math.max(0,D)*1.4}
      const mot=1+.06*big+.055*mid+.028*gr;let x=g/Math.max(1,y)*mot;x=Math.min(1.75,Math.max(.42,x));/* the hue shifts with it: thin places yellower, thick ones bluer */const hu=.020*big+.016*mid;p[a*4]=Math.min(255,p[a*4]*x*r*(1+hu));p[a*4+1]=Math.min(255,p[a*4+1]*x*G);p[a*4+2]=Math.min(255,p[a*4+2]*x*b*(1-hu*1.2));
      h[a]=h[a]*(net?1.3:2.1)+z*1.1+.10*mid+.05*gr;
      /* fingerprints of rain and dust in the wax */const wr=n2(i/w*5+sd+9,j/hh*9,31),ru=n2(i/w*26+sd,j/hh*9,33);rough[a]=Math.min(255,Math.max(120,206+ro+30*wr+13*ru+9*gr+Math.max(0,-D-14)*1.6))}}}
  return rough}
