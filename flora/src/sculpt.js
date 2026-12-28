// Sculpting. Every stroke is a row of dabs on the surface; they are worked in the order in which they were made, each on what the last one left.
// raise, dig: along the surface. ridge, crack: a sharp line. knot: a boss with a hollow. hole: a tree hole with its healed lip. smooth: takes away
// what stands out, the bark as well. flat: cuts off at a plane. grab: pulls the surface along
import{woundAt}from'./wounds.js';
export const BRUSH=[['raise','Pull out'],['dig','Push in'],['smooth','Smooth'],['ridge','Ridge'],['crack','Crack'],['flat','Slice flat'],['grab','Drag'],['knot','Knot'],['hole','Tree hole']];
const sm=t=>t<0?0:t>1?1:t*t*(3-2*t);
export function dabField(L){const C=.18,G=new Map;L.forEach((e,i)=>{const r=e.r,a=e.p.map(v=>Math.floor((v-r)/C)),b=e.p.map(v=>Math.floor((v+r)/C));if((b[0]-a[0])*(b[1]-a[1])*(b[2]-a[2])>4000){(G.all??=[]).push(i);return}for(let x=a[0];x<=b[0];x++)for(let y=a[1];y<=b[1];y++)for(let z=a[2];z<=b[2];z++){const k=x+','+y+','+z,q=G.get(k);q?q.push(i):G.set(k,[i])}});const last=[NaN,NaN,NaN,null];
  const at=(x,y,z)=>{const a=Math.floor(x/C),b=Math.floor(y/C),c=Math.floor(z/C);if(a===last[0]&&b===last[1]&&c===last[2])return last[3];last[0]=a;last[1]=b;last[2]=c;let q=G.get(a+','+b+','+c)||null;if(G.all)q=q?[...new Set([...G.all,...q])].sort((m,n)=>m-n):G.all;return last[3]=q};
  // o: [along the normal, of which bark, x, y, z]; the point before anything moved, and its normal
  return(o,x,y,z,nx,ny,nz)=>{const q=at(x,y,z);if(!q)return false;let hit=false;for(const i of q){const e=L[i],p=e.p,dx=x-p[0],dy=y-p[1],dz=z-p[2],l2=(dx*dx+dy*dy+dz*dz)/(e.r*e.r);if(l2>=1)continue;hit=true;const l=Math.sqrt(l2),g=(1-l2)*(1-l2),s=e.s;
      switch(e.k){case'wound':woundAt(e,o,x,y,z,nx,ny,nz);break;case'smooth':{const w=1-Math.min(.98,s*g);o[0]*=w;o[1]*=w;break}
        case'crack':o[0]-=Math.abs(s)*(1-l)**.6;break;case'ridge':o[0]+=Math.abs(s)*(1-l)**1.35;break;
        case'knot':o[0]+=s*(l<.45?(l/.45)**2*1.1-.35:g*2.1);break;
        case'hole':{const v=(l-.62)/.16;o[0]+=s*(l<.55?-2.6*(1-(l/.55)**2)**.7:0)+s*.75*Math.exp(-v*v);if(l<.6)o[1]*=l/.6;break}
        case'flat':{const n=e.n||[nx,ny,nz],c=nx*n[0]+ny*n[1]+nz*n[2];if(c<.15)break;const h=(dx+nx*o[0])*n[0]+(dy+ny*o[0])*n[1]+(dz+nz*o[0])*n[2]+s;if(h>0){const w=sm((1-l)/.22);o[0]-=w*h/c;o[1]*=1-w}break}
        case'grab':{const v=e.v||[0,0,0];o[2]+=v[0]*g;o[3]+=v[1]*g;o[4]+=v[2]*g;break}
        default:o[0]+=s*g}}return hit}}
