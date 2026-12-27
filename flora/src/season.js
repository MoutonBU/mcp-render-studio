// The season handle: a ball beside the plant. Leaves near it change first and the change runs on from there, as autumn starts at the top or on the sunny side of a real crown.
// Every leaf works out for itself how far it has turned, from its distance to the ball, from the light it gets and from its own small lead or delay. Nothing is grown again, so it follows the hand.
export const SH0={on:0,kind:'autumn',x:.0,y:1.02,z:.0,r:.62,amt:.75,sun:.35,rnd:.45,drop:.35,c1:'',c2:''};
export const KINDS=[['autumn','Autumn'],['spring','New leaves'],['dry','Drying out'],['bare','Falling off'],['bloom','Flowers']];
const C=s=>{const n=parseInt(s.slice(1),16),f=v=>{v/=255;return v<=.04045?v/12.92:((v+.055)/1.055)**2.4};return[f(n>>16),f(n>>8&255),f(n&255)]};
const T=`#dc9a2c #ad2a1c:Acer,Liquidambar,Cotinus,Rhus,Nyssa,Parthenocissus,Prunus,Euonymus,Nandina,Pyrus,Cornus,Lagerstroemia,Quercus rubra,Quercus palustris,Quercus coccinea,Combretum erythrophyllum,Searsia,Triadica,Sapium,Vitis
#dcbc34 #c98f22:Betula,Populus,Ginkgo,Celtis,Fraxinus,Ulmus,Tilia,Larix,Salix,Robinia,Gleditsia,Vachellia,Senegalia,Jacaranda,Morus,Carya,Zelkova,Melia,Magnolia,Punica,Schizolobium,Erythrina
#cda036 #8b5426:Quercus,Platanus,Fagus,Aesculus,Castanea,Juglans,Combretum,Terminalia,Adansonia,Ficus carica,Tectona
#c98a3c #9a5a2c:Taxodium,Metasequoia`.split('\n').map(l=>{const[a,b]=l.split(':');return[a.split(' '),new Set(b.split(','))]});
// the two colours a species turns, first and last
export function turnOf(latin,decid){const g=(latin||'').split(' ')[0];for(const[c,s]of T)if(s.has(latin))return c;for(const[c,s]of T)if(s.has(g))return c;return decid?['#d2a830','#b2642a']:['#bda93c','#96713a']}
const ss=(a,b,x)=>{const t=Math.min(1,Math.max(0,(x-a)/(b-a)));return t*t*(3-2*t)};
// o: list of {m: instance matrices, c: instance colours, l: light in the crown (two per leaf) or null, n, kind: 'leaf'|'flower'}. Colours and matrices are changed in place, always starting from the untouched copies m0 and c0
export function paint(list,s,{H,W,col,turn,flush,seed=1}){if(turn)turn=turn.slice();const S=[s.x*W,s.y*H,s.z*W],D=Math.max(H,W)*Math.max(.05,s.r),L=col||[.1,.2,.05],lum=v=>v[0]*.3+v[1]*.6+v[2]*.1,k=s.kind,A=C(s.c1||(k==='dry'?'#b3a064':k==='spring'?'#a4c653':turn[0])),B=C(s.c2||(k==='dry'?'#8d6f46':k==='spring'?'#c3d873':turn[1])),dead=C('#7a5a38'),cap=lum(L)*2.6+.04,fac=t=>{const q=Math.min(1,cap/Math.max(1e-4,lum(t)));const y=lum(t),r=t.map((v,i)=>Math.max(.0,y+(v-y)*1.22));r[2]*=.6;return r.map((v,i)=>Math.min(30,v*q/Math.max(.004,L[i])))},fa=fac(A),fb=fac(B),fd=fac(dead),fs=flush?fac(flush):fb;
  for(const e of list){const{m,c,m0,c0,l,n}=e,mc=e.mc||[1,1,1],Ly=lum(L);m.set(m0);if(c)c.set(c0);if(!s.on||s.amt<=0&&k!=='bloom')continue;const fl=e.kind==='flower';if(fl!==(k==='bloom'))continue;
    for(let i=0;i<n;i++){const o=i*16,x=m0[o+12],y=m0[o+13],z=m0[o+14],h=((Math.imul(i*7+seed*131+e.id*977,2654435761)>>>0)/4294967296),q=1-Math.hypot(x-S[0],y-S[1],z-S[2])/D,
        /* whole twigs run ahead or stay behind, and every leaf a little on its own */w=W*.10+.02,p=.5+.27*(Math.sin(x/w*1.3+seed)*Math.sin(y/w*1.1+2)+Math.sin(z/w*1.4+4)*Math.sin((x+y)/w*.7)),li=l?l[i*2]:.5;
      let t=q*(1.25+.35*s.amt)-(1-s.amt)*.95+s.rnd*((p-.5)*.55+(h-.5)*.5)+s.sun*(li-.5)*.75;if(q<0)t+=q*.8;t=Math.min(1,Math.max(0,t));
      if(fl){if(t<.32+.25*h)for(let j=0;j<11;j++)m[o+j]=m0[o+j]*1e-5;continue}if(t<=0)continue;let f=0;
      const h2=(h*7.31)%1;if(k==='bare'){if(t>.12+.75*h2)f=1}else if(k!=='spring'&&t>.62&&(t-.62)/.38*s.drop*1.35>h2)f=1;if(f){for(let j=0;j<11;j++)m[o+j]=m0[o+j]*1e-5;continue}
      if(!c||k==='bare')continue;const j=i*3,a=ss(.02,.42,t),b=k==='spring'?ss(.45,1,t):ss(.42+.16*(h2-.5),.80,t),d=k==='spring'?0:ss(.84,1.05,t+(h2-.5)*.18);const y0=c0[j]/mc[0]*L[0]*.3+c0[j+1]/mc[1]*L[1]*.6+c0[j+2]/mc[2]*L[2]*.1,g=(y0/Math.max(1e-4,lum(L)))*(.86+.30*h2);for(let u=0;u<3;u++){let v=1*(1-b)*fa[u]+b*(k==='spring'?(h2<.5?fs[u]:fb[u]):fb[u]);v=v*(1-d)+fd[u]*.8*d;c[j+u]=c0[j+u]*(1-a)+g*v*a*mc[u]}
      if(k==='spring'){const z0=1-.62*b;for(let u=0;u<11;u++)m[o+u]=m0[o+u]*z0}else if(k==='dry'){const z0=1-.22*b;for(let u=0;u<3;u++)m[o+u]=m0[o+u]*(1-.45*b);for(let u=4;u<11;u++)m[o+u]=m0[o+u]*z0}}}
}
// the mean of the leaf colours, channel by channel: what stands for the plain colour of the plant
export const meanOf=c=>{if(!c)return null;const n=c.length/3,s=Math.max(1,Math.floor(n/3000)),m=[0,0,0];let k=0;for(let i=0;i<n;i+=s){m[0]+=c[i*3];m[1]+=c[i*3+1];m[2]+=c[i*3+2];k++}return m.map(v=>Math.max(1e-3,v/k))};
// instances that have fallen off are left out of files
export const live=(m,n)=>{let k=0;for(let i=0;i<n;i++)if(Math.abs(m[i*16+4])+Math.abs(m[i*16+5])+Math.abs(m[i*16+6])>2e-6)k++;return k===n?null:k};
