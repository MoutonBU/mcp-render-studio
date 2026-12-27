// No leaf is a smooth sheet. This gives every leaf mesh its own low swells, small bumps between the veins, an uneven rim, a bow to one side and a slight turn.
import{rng}from'./engine.js';
const H=(i,s)=>{const x=Math.sin(i*127.1+s*311.7)*43758.5453;return x-Math.floor(x)},ease=t=>t*t*t*(t*(t*6-15)+10);
// smooth noise from -1 to 1 over a line and over a sheet
export const n1=(x,s)=>{const i=Math.floor(x),f=ease(x-i);return(H(i,s)*(1-f)+H(i+1,s)*f)*2-1};
// neighbouring points fall in the same square of the grid, so its four corners are kept: the picture of a leaf asks for this millions of times
const CI=new Float64Array(1024).fill(NaN),CJ=new Float64Array(1024),CS=new Float64Array(1024),CV=new Float64Array(4096);
export const n2=(x,y,s)=>{const i=Math.floor(x),j=Math.floor(y),f=ease(x-i),g=ease(y-j),k=(Math.imul(i,73)+Math.imul(j,19)+Math.imul(s*8,37))&1023,v=k*4;if(CI[k]!==i||CJ[k]!==j||CS[k]!==s){CI[k]=i;CJ[k]=j;CS[k]=s;CV[v]=H(i+j*57.31,s);CV[v+1]=H(i+1+j*57.31,s);CV[v+2]=H(i+(j+1)*57.31,s);CV[v+3]=H(i+1+(j+1)*57.31,s)}return((CV[v]*(1-f)+CV[v+1]*f)*(1-g)+(CV[v+2]*(1-f)+CV[v+3]*f)*g)*2-1};
// bump: how strong, rim: how uneven the edge, thick: a fleshy leaf that keeps its thickness. The leaf lies along +y and looks towards +z
export function enliven(g,ratio,seed,{bump=.5,rim=.4,thick=0,from=0,bow=.035}={}){if(!(bump>0||rim>0))return g;const p=g.attributes.position,R=rng(seed*977+13),hw=ratio/2,s=1+R()*90,fy=Math.min(16,Math.max(1.6,.62/ratio)),bw=(R()-.5)*2*bow*(.5+bump),tw=(R()-.5)*.9*(.4+bump),wv=(R()-.5)*.05*bump,e=5+R()*5,B=bump*(thick?.55:1),E=thick?0:rim;
  for(let i=0;i<p.count;i++){let x=p.getX(i),y=p.getY(i),z=p.getZ(i);const v=(y-from)/(1-from);if(v<=0)continue;const u=x/hw,a=Math.min(1.1,Math.abs(u)),k=Math.min(1,v*6),sd=x<0?3.7:9.1;
    let d=B*(.30*n2(u*.75+4,v*fy*.55,s)+.15*n2(u*1.7,v*fy*1.5,s+5)+.055*n2(u*4.2,v*fy*4,s+9));if(E)d+=E*Math.pow(a,2.3)*(.56*n1(v*e*.8+sd,s+2)+.13*n1(v*e*2.2+sd,s+4));
    z+=hw*d*k+wv*Math.sin(v*5+s);if(E)x+=Math.sign(x)*hw*E*.06*Math.pow(a,3)*(n1(v*e*1.3+sd,s+7)+.35*n1(v*e*3+sd,s+8))*k;
    const t=tw*v*v*(ratio>.4?.35:.8),c=Math.cos(t),q=Math.sin(t),X=x*c-z*q*.6;z=z*1+x*q;x=X+bw*Math.pow(v,1.7);p.setXYZ(i,x,y,z)}
  g.computeVertexNormals();return g}
