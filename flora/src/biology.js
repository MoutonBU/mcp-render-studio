// How a kind of plant lives: how fast it grows and when it slows down, in how many bursts a year, how its limbs settle, when its crown lifts, how long a leaf lasts, and what the wind does to it.
// Height over the years follows the Chapman-Richards curve used in forestry. The years come from measured trees where there are any (measured.js), of the species or else of its genus. For the rest they are our estimates per genus from what is generally known of their growth.
import{measured,SOURCE}from'./measured.js';
const cl=(v,a,b)=>v<a?a:v>b?b:v,ss=x=>{x=cl(x,0,1);return x*x*(3-2*x)};
const G=s=>new RegExp('^('+s+')( |$)');
// years to near full height for a tree of the size named, shape of the curve (1.1 quick from the start, 1.9 a slow start in the shade), flushes a year (0: never stops)
const RATE=[
 [G('Ochroma|Cecropia|Trema|Macaranga|Paulownia|Leucaena|Schizolobium|Carica|Moringa|Sesbania|Musanga'),12,1.1,0],
 [G('Eucalyptus|Corymbia|Casuarina|Albizia|Gmelina|Melia|Virgilia|Acacia mearnsii|Acacia saligna|Acacia dealbata|Allocasuarina'),24,1.15,0],
 [G('Populus|Salix|Alnus|Acacia|Grevillea|Delonix|Tipuana|Jacaranda|Spathodea|Erythrina|Kiggelaria|Searsia|Buddleja|Senna|Melaleuca|Bauhinia|Senegalia|Vachellia xanthophloea|Combretum erythrophyllum'),32,1.2,2],
 [G('Betula|Robinia|Liriodendron|Platanus|Pinus radiata|Pinus patula|Pinus elliottii|Cupressus|Hesperocyparis|Metasequoia|Ceiba|Bombax|Enterolobium|Samanea|Terminalia|Celtis africana|Trichilia|Ekebergia|Harpephyllum|Rauvolfia'),42,1.25,2],
 [G('Vachellia|Faidherbia|Philenoptera|Combretum|Ficus|Mangifera|Litchi|Swietenia|Khaya|Cedrela|Pinus|Larix|Pseudotsuga|Acer|Fraxinus|Ulmus|Prunus|Liquidambar|Calodendrum|Syzygium|Brachychiton|Schotia|Peltophorum|Dombeya|Kigelia'),58,1.35,1],
 [G('Picea|Abies|Cedrus|Araucaria|Agathis|Sequoia|Sequoiadendron|Tilia|Aesculus|Castanea|Juglans|Carya|Magnolia|Celtis|Sclerocarya|Shorea|Dipterocarpus|Dipteryx|Hymenaea|Parkia|Ocotea|Podocarpus|Afrocarpus|Widdringtonia|Nothofagus'),90,1.6,1],
 [G('Quercus'),110,1.4,2],[G('Fagus|Carpinus|Ilex|Diospyros|Curtisia|Olea|Olinia|Sideroxylon|Mimusops|Colophospermum|Boscia|Spirostachys|Bertholletia|Dinizia|Manilkara|Taxodium|Tsuga'),120,1.75,1],
 [G('Taxus|Buxus|Adansonia|Juniperus'),190,1.5,1]];
// years that leaves last; 0: they fall every winter or dry season
const LEAFY=[[G('Pinus|Casuarina|Allocasuarina'),3],[G('Picea|Abies|Taxus|Araucaria|Podocarpus|Afrocarpus|Tsuga|Agathis'),6],[G('Eucalyptus|Corymbia|Olea|Ficus|Mangifera|Ilex|Quercus ilex|Quercus suber|Laurus'),1.6]];
// how the limbs settle: they leave the stem steeply when young and come down under their own growing weight, in degrees
const SAG=[[G('Populus nigra|Cupressus sempervirens|Taxus'),4],[G('Picea|Abies|Cedrus|Tsuga|Pseudotsuga|Larix|Araucaria|Metasequoia|Sequoiadendron'),38],[G('Pinus|Podocarpus|Afrocarpus'),32],[G('Vachellia|Senegalia|Delonix|Albizia|Samanea'),26],[G('Salix|Betula'),30],[G('Eucalyptus|Corymbia|Acacia'),20]];
// green wood: stiffness in GPa and weight in kg per cubic metre, round figures from wood handbooks
const WOOD=[[G('Pinus|Picea|Abies|Cedrus|Cupressus|Thuja|Tsuga|Sequoia|Araucaria|Larix|Pseudotsuga|Podocarpus|Afrocarpus'),8,850],[G('Eucalyptus|Corymbia|Casuarina'),12.5,1080],[G('Vachellia|Senegalia|Acacia|Olea|Combretum|Dipteryx|Hymenaea|Manilkara|Dinizia|Colophospermum|Sideroxylon'),13,1150],[G('Quercus|Fagus|Fraxinus|Carya|Robinia'),9.8,1020],[G('Populus|Salix|Tilia|Paulownia|Aesculus|Ceiba|Bombax|Ochroma|Erythrina|Delonix|Schizolobium|Cecropia|Adansonia'),5.6,800],[G('Acer|Platanus|Ulmus|Betula|Jacaranda|Celtis|Ficus|Magnolia|Prunus'),8.4,900]];
// leaves in the wind: how they shake, 1 is an ordinary leaf. A flat stalk makes poplar and peepal leaves tremble in a breath of air; stiff leather and needles hardly move by themselves
const FLUT=[[G('Populus|Ficus religiosa'),2.3],[G('Betula|Bauhinia|Celtis|Tilia|Moringa'),1.45],[G('Pinus|Picea|Abies|Cedrus|Cupressus|Taxus|Araucaria|Juniperus'),.25],[G('Olea|Ficus|Magnolia|Quercus ilex|Podocarpus|Afrocarpus|Sideroxylon|Mimusops|Ilex|Banksia|Protea'),.6],[G('Eucalyptus|Corymbia|Salix|Acacia'),1.2]];
const pick=(L,n)=>L.find(e=>e[0].test(n));
// How often whole trees sway, from trees that were measured: 602 conifers of eight species follow 0.0948 + 3.4317 x thickness in cm / height in m squared, and pines 2.6552 instead of 3.4317 (Moore & Maguire 2004).
// Stiffness of green wood in GPa, and the number of trees whose sway was measured (table 1 in doi 10.3390/f11090915)
const SWAYS=[['Pinus nigra',8.70,57],['Pseudotsuga menziesii',9.83,17],['Pinus contorta',6.90,40],['Picea abies',6.23,32],['Pinus resinosa',8.80,300],['Pinus sylvestris',7.33,20],['Picea sitchensis',7.53,175],['Picea glauca',7.40,6],['Tilia europaea',11.7,18],['Tilia x europaea',11.7,18],['Acer rubrum',9.6,7],['Quercus rubra',9.9,11],['Carya ovata',10.8,5],['Acer saccharum',10.7,15]];
const swayOfKind=(n,conifer)=>{const own=SWAYS.find(e=>n.replace('×','x').startsWith(e[0])),pine=/^Pinus /.test(n);return{E:own?.[1],n:own?.[2]||0,/* below 0: how much slower than our rule. The flamboyant was measured at 0.47 to 0.59 swings a second (Lee & Jim 2018) */slope:/^Delonix regia/.test(n)?-.7:conifer?pine?2.6552:3.4317:0,say:/^Delonix regia/.test(n)?'Its sway is set to measured trees of this species.':conifer?`Its sway follows ${own?own[2]+' measured trees of this species, and ':''}the rule for ${pine?'measured pines':'602 measured conifers'}.`:own?`The stiffness of its wood is measured, and the sway of ${own[2]} trees of this species was studied.`:/^(Arecaceae|Cocos|Phoenix|Washingtonia)/.test(n)?'Its sway is worked out from its size and compared with a study of coconut palms.':'Its sway is worked out from its size and wood; we know of no measurement of this species.'}};
export function bioOf(latin,form,H,{decid=false,clear=0}={}){const n=latin||'',r=pick(RATE,n),conifer=/^(Pinus|Picea|Abies|Cedrus|Larix|Tsuga|Pseudotsuga|Cupressus|Hesperocyparis|Araucaria|Agathis|Sequoia|Sequoiadendron|Metasequoia|Cryptomeria|Thuja|Taxodium|Juniperus|Chamaecyparis)/.test(n),annual=/^(Zea|Helianthus|Sorghum|Triticum|Oryza|Tagetes|Petunia|Cosmos|Zinnia|Avena|Hordeum)/.test(n),cane=/^(Bambusa|Phyllostachys|Dendrocalamus|Fargesia|Pseudosasa|Guadua|Arundo|Phragmites|Saccharum|Oxytenanthera|Thamnocalamus)/.test(n);
  let A,c,fl,kind='tree';const big=/tree|conifer|mallee/.test(form)||H>6&&form!=='palm'&&!cane;
  if(annual){A=.38;c=2.4;fl=0;kind='annual'}else if(cane){A=cl(5+H*.45,5,14);c=1.1;fl=1;kind='cane'}
  else if(form==='palm'){/* first years without a stem, then a steady climb */A=cl(6+H/(/^(Cocos|Archontophoenix|Syagrus|Washingtonia|Euterpe|Socratea|Iriartea|Roystonea|Elaeis)/.test(n)?.55:/^(Encephalartos|Cycas|Dioon|Macrozamia|Zamia)/.test(n)?.045:.26),5,90);c=1;fl=0;kind='palm'}
  else if(form==='cactus'){A=cl(12+H*7,12,90);c=1.5;fl=1;kind='cactus'}
  else if(big){const k=r?.[1]??55;A=k*cl(Math.pow(H/16,.45),.45,1.5);c=r?.[2]??1.35;fl=r?.[3]??1}
  else if(form==='shrub'){A=cl((r?r[1]*.2:9)*cl(Math.pow(H/2.5,.5),.4,1.6),2.5,28);c=1.15;fl=r?.[3]??2;kind='shrub'}
  else{A=/^(Encephalartos|Cycas|Dioon|Aloe|Agave|Yucca|Dasylirion|Xanthorrhoea|Puya)/.test(n)?cl(5+H*7,4,45):form==='grass'?cl(1.6+H*.9,1.2,5):H>2?6:3.2;c=1.2;fl=0;kind=form==='grass'?'grass':'herb'}
  let kc=kind==='palm'?.35:2.7;const mt=(big||kind==='shrub'||kind==='palm')?measured(n):null;/* measured trees: the age at which they reach this height. One that is taller than nearly all of them stood on better ground, and took as long */if(mt){const top=kind==='palm'?.80:.93,u=Math.min(top,Math.max(.12,H/mt.a)),y=-Math.log(1-Math.pow(u,1/mt.c))/mt.k;A=cl(y,3,320);c=mt.c;kc=mt.k*A}
  const z=Math.pow(1-Math.exp(-kc),c),hAt=y=>y<=0?0:y>=A?1:Math.pow(1-Math.exp(-kc*y/A),c)/z,yAt=h=>h<=0?0:h>=1?A:-A/kc*Math.log(1-Math.pow(h*z,1/c)),dec=!!decid&&kind!=='palm',leaf=dec?0:pick(LEAFY,n)?.[1]??(kind==='grass'?.4:1.2),sw=swayOfKind(n,conifer),wd0=pick(WOOD,n),wd=sw.E?[0,sw.E,wd0?.[2]??950]:wd0,
    // the share of this year's growth that is done at a moment of the year, spring is 0
    burst=q=>{if(!fl)return dec?ss(q/.62):q;const w=fl===1?[[.02,.20]]:fl===2?[[.02,.15],[.34,.47]]:[[.02,.13],[.27,.38],[.52,.63]];let s=0;for(const[a,b]of w)s+=ss((q-a)/(b-a))/w.length;return s},
    // how much of its leaves the plant carries at a moment of the year
    canopy=q=>dec?q<.02?0:q<.60?1:cl((.78-q)/.18,0,1):1;
  return{slope:kind==='tree'||kind==='shrub'?sw.slope:0,sway:sw.say,name:n,kind,A,c,fl,dec,leaf,conifer,annual,cane,hAt,yAt,burst,canopy,sag:(pick(SAG,n)?.[1]??22)*Math.PI/180,E:wd?.[1]??9,rho:wd?.[2]??950,flutter:pick(FLUT,n)?.[1]??1,
    // drag grows with less than the square of the wind, because leaves fold and roll up: soft leaves more, needles and leather less
    vogel:conifer?.75:pick(FLUT,n)?.[1]<.8?.62:.95,
    stiff:Math.sqrt((wd?.[1]??9)/(wd?.[2]??950)/(8/850)),
    // young plants are narrow against their height; the crown widens later
    widen:conifer?1.05:kind==='shrub'?1.0:1.35,
    height:y=>{/* by the year, with the pauses in it */const i=Math.floor(y),a=hAt(i),b=hAt(Math.min(A,i+1));return i+1>A?hAt(y):a+(b-a)*burst(y-i)},
    stage(y){const u=y/A;return kind==='palm'?(u<.16?'no stem yet':u<.5?'young palm':'grown palm'):kind==='tree'?(u<.03?'seedling':u<.12?'sapling':u<.35?'young tree':u<.8?'grown tree':'old tree'):u<.12?'seedling':u<.5?'young plant':'grown plant'},
    mt,say(){return`${kind==='annual'?'It lives for one season.':`About ${A<10?Math.round(A*2)/2:Math.round(A)} years to this size${mt?`, from ${mt.m?mt.m+' ':''}${mt.own?'':'related '}${SOURCE[mt.q]}`:', our estimate'}.`} ${fl===0?(kind==='palm'?'It adds leaf after leaf from one bud.':'It grows whenever it is warm and wet enough.'):fl===1?'It grows in one burst in spring.':`It grows in ${fl===2?'two':'three'} bursts a year.`} ${kind==='grass'||kind==='palm'||annual?'':dec?'It stands bare for part of the year.':`A leaf lasts about ${leaf<1?'half a year':leaf<2?'a year and a half':Math.round(leaf)+' years'}.`}`}}}

// what the leaves do in the wind, by how they are built. tw: how often a leaf twists on its stalk (Hz), on: the wind that starts it (m/s), am: how far (radians), sw: how much it nods at its foot, st: how far it turns down the wind, roll: how far it rolls up in strong wind.
// A leaf of 9 cm on a long stalk twists about 6 times a second (Tadrist et al. 2018); poplar canopies flicker 3 to 5 times a second; many broad leaves roll into a cone in strong wind, white oak leaves flutter hard instead (Vogel 1989). The other figures are our estimates.
// bl: for long blades, fronds and big leaves that bend as a whole. How often a blade of 1 m swings (Hz), how that falls with its length, how far it bends at 8 m/s (radians), and how much it twists.
// Grass: wheat and oats of 1 m swing about once a second and maize of 2.5 m 0.7 times, damping about 10 per cent (Baker et al. 2014; Joseph et al.); barley ears about 0.5 times (honami study). The others are our estimates.
const bladeWind=(n,shape,form)=>{if(form==='grass'||/^(Bambusa|Phyllostachys|Phragmites|Arundo|Typha|Cyperus|Juncus)/.test(n))return{bl:[1,.4,1.0,.35],say:'blades that bow with the gusts, about '+'once a second for a metre of length'};
  if(/^(Agave|Aloe|Aloidendron|Aloiampelos|Yucca|Furcraea|Sansevieria|Dracaena trif|Haworthia|Gasteria|Crassula|Cotyledon|Kalanchoe|Echeveria|Aeonium|Sempervivum|Puya|Dasylirion|Encephalartos|Cycas|Dioon|Zamia|Macrozamia)/.test(n))return{bl:[3.2,.5,.045,.05],say:'thick stiff leaves that hardly move'};
  if(/^(Strelitzia|Musa|Ensete|Ravenala|Heliconia)/.test(n)||/banana|paddle/.test(shape))return{bl:[.85,.5,.42,.55],say:'large blades that swing and twist slowly on a strong stalk'};
  if(/frond/.test(shape))return{bl:[1.05,.5,.40,.30],say:'fronds that nod from the foot, with side leaves that tremble'};
  if(/heart|arrow|cordate|monstera|trop/.test(shape))return{bl:[1.1,.5,.34,.60],say:'big blades that nod and turn on long stalks'};
  return{bl:[1.5,.5,.36,.30],say:'long leaves that bend from the foot'}};
export function leafWind(latin,shape='',len=.09,form='tree'){const n=latin||'',f=cl(6*Math.pow(.09/Math.max(.008,len),.8),1.4,11),is=s=>G(s).test(n);
  if(form==='palm')return{tw:cl(5*Math.pow(.5/Math.max(.1,len),.5),2.5,8),on:1.2,am:.30,sw:.16,st:.32,roll:.10,say:'leaflets that rattle on fronds, each frond with its own swing'};
  if(!/^(tree|shrub|mallee)$/.test(form)&&form!=='cactus'){const b=bladeWind(n,shape,form);return{tw:cl(b.bl[0]*2.2,1.5,7),on:1.5,am:b.bl[3]*.5,sw:0,st:.4,roll:0,...b}}
  if(shape==='needle'||/scale|awl/.test(shape)||is('Pinus|Picea|Abies|Cedrus|Cupressus|Hesperocyparis|Juniperus|Taxus|Araucaria|Casuarina|Allocasuarina|Larix|Tsuga|Pseudotsuga|Thuja|Sequoia|Sequoiadendron|Metasequoia|Taxodium|Cryptomeria|Tamarix'))return{tw:9,on:1.5,am:.05,sw:.05,st:.16,roll:0,say:'needles that hardly move by themselves'};
  if(is('Populus|Ficus religiosa'))return{tw:cl(f,3,5),on:.4,am:1.0,sw:.25,st:.6,roll:.35,say:'leaves on flat stalks that tremble in the lightest air'};
  if(/pinnate|bipinnate|fern/.test(shape)||is('Vachellia|Senegalia|Jacaranda|Delonix|Albizia|Tipuana|Peltophorum|Samanea|Schizolobium|Fraxinus|Juglans|Carya|Robinia|Gleditsia|Schinus|Melia|Khaya|Swietenia|Cedrela|Moringa|Enterolobium|Leucaena|Parkia'))return{tw:cl(f*.45,1.3,3.4),on:1.2,am:.20,sw:.30,st:.75,roll:.30,say:'feathered leaves that swing on their long rib'};
  if(is('Eucalyptus|Corymbia|Salix'))return{tw:f*.65,on:1,am:.40,sw:.42,st:.95,roll:.10,say:'narrow hanging leaves that stream with the wind'};
  if(is('Olea|Ficus|Magnolia|Quercus ilex|Quercus suber|Podocarpus|Afrocarpus|Sideroxylon|Mimusops|Ilex|Banksia|Protea|Leucadendron|Leucospermum|Laurus|Camellia|Buxus|Euclea|Diospyros|Mangifera|Syzygium|Manilkara|Garcinia|Clusia|Milkwood|Pittosporum|Nerium|Viburnum|Rhododendron|Citrus|Strelitzia|Rhizophora'))return{tw:cl(f*1.15,2,11),on:3,am:.16,sw:.12,st:.35,roll:.06,say:'stiff leathery leaves that stay calm until it blows'};
  if(is('Quercus'))return{tw:f,on:1.6,am:.60,sw:.26,st:.55,roll:.12,say:'short-stalked lobed leaves that flutter hard'};
  if(is('Betula|Tilia|Celtis|Bauhinia|Cercis|Cercidiphyllum|Morus|Pyrus'))return{tw:f,on:.8,am:.65,sw:.32,st:.75,roll:.45,say:'thin leaves on slender stalks that flutter easily'};
  return{tw:f,on:1.3,am:.45,sw:.28,st:.70,roll:len>.1?.60:.45,say:'soft broad leaves that flutter, and roll up when it blows hard'}}

// one leaf in the wind, for the exports: the same movement as in the live view. u: wind in m/s, t: seconds, ph: its own beat. Gives twist and nod in radians
function swing0(l,u,t,ph,len=1,whole=false){const T=6.28318530718,ss=(a,b,x)=>{x=cl((x-a)/(b-a),0,1);return x*x*(3-2*x)},fb=.5+.5*Math.sin(t*.9+ph*.37)*Math.sin(t*.53+ph*.21),own=.85+.3*(ph*.13-Math.floor(ph*.13));if(l.bl){const f=l.bl[0]*Math.pow(Math.max(.05,len),-l.bl[1])*own,g=Math.tanh(Math.pow(u/8,1.3));return[l.bl[3]*g*.5*Math.sin(T*f*1.6*t+ph*1.3)*fb,l.bl[2]*g*.45*(.35+.65*fb)*Math.sin(T*f*t+ph)]}
  const on=ss(l.on,l.on*2+3,u),hard=ss(9,24,u),k=whole?.15:1;return[l.am*on*fb*(1-.6*hard*Math.min(1,l.roll*2))*Math.sin(T*l.tw*own*t+ph)*k,l.sw*Math.min(1.6,Math.pow(u/8,1.2))*(.35+.65*Math.sin(T*l.tw*.42*own*t+ph*1.7)*fb)*(whole?.35:1)]}
// rain adds its own: a drop hits, the leaf dips and swings out
export function leafSwing(l,u,t,ph,len=1,whole=false){const a=swing0(l,u,t,ph,len,whole);if(!(l.rain>0))return a;const rt=.35+2.2*l.rain,c=t*rt*(.7+.6*((ph*.37)%1))+(ph*1.7)%9,n=Math.floor(c),tau=(c-n)/rt,q=x=>{const y=Math.sin(x)*4375.5;return y-Math.floor(y)},f=cl(6*Math.sqrt(.09/Math.max(.02,len)),1.2,11);if(q(n*3.1+ph)>.35+.6*l.rain)return a;return[a[0],a[1]+.45*(whole?.3:1)*(.35+.65*q(n*7.3+ph))*Math.exp(-5*tau)*Math.sin(6.2832*f*tau+.35)]}
