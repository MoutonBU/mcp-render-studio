// How far and how fast every piece of wood gives in the wind, by its own thickness and length; used alike by the live view, the wind exports and storms.
// A limb is a beam held at its foot. The leaves it carries grow with the area of its wood, so its bend grows with the square of its slenderness (length over thickness) and falls with the stiffness of the wood.
// Its own swing is that of a beam: as thickness over length squared, slowed by the side shoots and leaves it carries; the factor puts whole branches at about 1 swing a second, as filmed in a wind tunnel on a young tree (Tadrist et al. 2018), and thin twigs at several.
const cl=(v,a,b)=>v<a?a:v>b?b:v;
export const turnOf=(len,r,E=8.4,leafy=true)=>cl(.08*Math.pow(len/(2*Math.max(.0008,r))/50,2)*8.4/E,.010,.26)*(leafy?1:.4);
export const swingOf=(len,r,stiff=1,leafy=true)=>cl(230*cl(stiff,.7,1.5)*2*r/(len*len)*(leafy?1:1.3),.3,7);
// for every bone: how often it swings (Hz) and how much it turns at 8 m/s (radians). The thin outer part of a limb takes more of the bend than its thick foot
export function lawsOf(B,{D,R=0,bio,leafy=true,f0}){const b=B.bones,E=bio?.E??8.4,stiff=bio?.stiff??1,st=cl(stiff,.75,1.35),out=[];for(let i=0;i<b.length;){const e=b[i];if(e.trunk){out.push({f:f0,soft:.012*(.5+e.at)*cl(B.H/D/26,.1,1.15)/st});i++;continue}
    const n=e.n,w=[];let s=0;for(let k=0;k<n;k++){const q=b[i+k],v=Math.pow(1-(k+.35)/n,2)/Math.pow(cl(q.r/Math.max(1e-4,e.r),.3,1),4);w.push(v);s+=v}
    /* a second stem from the ground is a trunk of its own, not a branch */const own=e.p[1]<B.H*.06&&e.e[1]-e.p[1]>.6*Math.hypot(e.e[0]-e.p[0],e.e[2]-e.p[2]),t=turnOf(e.len,e.r,E,leafy)*(own?.35:1),f=cl(swingOf(e.len,e.r,stiff,leafy),f0*.85,7);for(let k=0;k<n;k++)out.push({f,soft:t*cl(w[k]/s,.08,.8)});i+=n}
  return out}
// the shoots that are too fine for bones: for every node of the wood how far it is carried out of place at 8 m/s, and how often it swings, for the shoot itself and for the twig on it
export function fineOf(T,B,{bio,leafy=true}){const n=T.n,{X,Y,Z,par}=T,o=new Float32Array(n*4),E=bio?.E??8.4,stiff=bio?.stiff??1,lev=new Uint8Array(n);
  for(const a of B.order){if(a.k||a.from<0)continue;const q=a.from,L=lev[q]=B.axes[B.ax[q]].k?0:lev[q],r=Math.max(.0008,a.r),t=turnOf(a.len,r,E,leafy)*a.len*.55,f=swingOf(a.len,r,stiff,leafy)*(.92+.16*((a.id*.61803)%1));let s=0,p=q;for(const i of a.n){s+=Math.hypot(X[i]-X[p],Y[i]-Y[p],Z[i]-Z[p]);p=i;const v=t*Math.pow(cl(s/a.len,0,1),1.6);lev[i]=Math.min(2,L+1);for(let k=0;k<4;k++)o[i*4+k]=o[q*4+k];if(L<2){o[i*4+L*2]=v;o[i*4+L*2+1]=f}}}
  return o}
