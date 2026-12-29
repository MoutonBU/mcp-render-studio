// What tells one species from the next at a glance, apart from shape: the back of the leaf, the colour of new shoots, old leaves before they fall, wax on the blade, and thorns.
import*as THREE from'three';export{field}from'./noise.js';
const C=h=>new THREE.Color(h).toArray(),tab=s=>{const m=new Map;for(const r of s.trim().split('\n')){const[a,b]=r.split(':');for(const n of a.split(','))m.set(n.trim(),b.trim().split(' '))}return m},get=(m,l)=>{const w=l.split(' ');return m.get(w[0]+' '+w[1])||m.get(w[0])};
// colour of the leaf back, and how far it hides the green
const UNDER=tab(`Olea europaea:#b4b9a0 .8
Olea capensis,Olea woodiana:#8f9c62 .5
Musa,Ensete:#7f9a70 .34
Miconia calvescens:#4a1a3c .72
Strelitzia,Ravenala,Heliconia,Phenakospermum:#7f9a70 .3
Populus alba,Tilia tomentosa,Banksia integrifolia,Banksia marginata:#dfe2d8 .9
Populus canescens:#c3c8b6 .75
Populus:#a3b184 .55
Buddleja salviifolia,Buddleja glomerata,Buddleja loricata:#a6ab92 .75
Buddleja saligna:#b4baa8 .75
Buddleja:#b4baa2 .75
Helichrysum,Salvia africana-lutea:#a3ad98 .5
Tarchonanthus,Brachylaena discolor,Brachylaena:#b3b9a7 .75
Leucadendron argenteum,Elaeagnus,Pyrus salicifolia:#c9d0c6 .8
Magnolia grandiflora:#7d6f50 .36
Magnolia:#a3b07e .5
Quercus ilex,Quercus suber:#a3ab8e .7
Quercus robur,Quercus:#8ea26c .5
Grevillea robusta,Grevillea banksii:#adb6a2 .7
Metrosideros excelsa,Acca,Feijoa,Artemisia:#b4bba8 .75
Croton gratissimus,Croton:#bcc0ad .75
Ficus rubiginosa,Chrysophyllum:#836a4c .6
Cinnamomum:#a7b996 .6
Curtisia:#9aa678 .55
Kiggelaria,Dombeya,Nuxia:#9ba97c .55
Acacia,Vachellia,Senegalia:#86975c .3
Eucalyptus,Corymbia,Callistemon,Melaleuca:#8f9f72 .25
Eriobotrya,Pomaderris:#a39a74 .6
Lantana:#9ba679 .5
Salix,Trema:#a9b893 .6
Rhododendron:#97a06a .5
Celtis,Ulmus,Zelkova:#93a765 .45
Combretum,Terminalia:#9aac70 .5
Ficus:#93a660 .5
Platanus,Acer:#a1b277 .5
Betula,Fagus,Alnus,Carpinus,Tilia,Corylus:#93a763 .45
Sideroxylon:#7f9256 .45
Coccoloba,Mimusops,Manilkara:#a3ab7c .55`);
// new shoots that are not simply a lighter green
const FLUSH=tab(`Photinia,Syzygium paniculatum,Syzygium australe:#8e4022 .9
Syzygium:#8f5a2c .45
Eucalyptus,Corymbia,Angophora:#8b8440 .25
Helichrysum,Salvia africana-lutea,Artemisia,Eriocephalus:#93a18a .3
Metalasia:#8c9f70 .25
Tarchonanthus,Brachylaena:#93a386 .3
Buddleja:#8fa07c .3
Cinnamomum:#9c5a34 .25
Mangifera:#8f5138 .14
Brachystegia:#a5361f .35
Harpephyllum:#98ad3c .85
Trichilia:#8f9c3a .5
Ekebergia:#8f7a34 .5
Callistemon,Melaleuca:#9c7a5a .35
Euclea,Diospyros,Maytenus,Gymnosporia:#8f8a3e .4
Rapanea,Myrsine,Olinia:#8c5a38 .35
Agathis:#a7b06a .5
Podocarpus,Afrocarpus:#93a85a .28
Ficus:#93a64a .45
Rosa,Nandina:#8b3a26 .7
Acer palmatum:#9a7a34 .35
Quercus robur:#8a9a42 .3
Searsia,Rhus:#93763a .45
Sideroxylon:#8c8a45 .35
Magnolia:#8f9a4c .4
Leucospermum,Leucadendron,Protea:#a4685a .45
Combretum:#a39a48 .4
Terminalia:#a39a48 .15
Schefflera:#8f9a42 .45
Camellia:#8a9a44 .4
Jacaranda:#7a8a3a .3`);
// single old leaves that turn before they drop: colour, and how many in a hundred
const OLD=tab(`Harpephyllum:#a02214 .45
Ekebergia:#b0341a .8
Cinnamomum:#a8421c 1
Sideroxylon:#8c2a14 .5
Eucalyptus,Corymbia:#a4582a 1.2
Trichilia,Ficus,Syzygium,Magnolia,Citrus:#b99a24 .5
Searsia,Rhus:#a8481e .35
Olea:#b0a03a .3
Coccoloba:#a4381c 1`);
// how waxy the upper face is: 0 felt, 1 polished
const WAX=tab(`Zantedeschia:.62
Philodendron,Alocasia,Xanthosoma,Colocasia,Thaumatophyllum:.46
Caladium:.34
Anthurium,Spathiphyllum,Clivia,Ravenala,Heliconia,Nymphaea,Ligustrum,Viburnum,Aucuba,Fatsia,Kalanchoe,Crassula:.8
Jacaranda,Vachellia,Senegalia,Delonix,Peltophorum,Albizia,Tipuana,Gleditsia,Robinia,Acer,Platanus,Fraxinus,Melia,Bolusanthus:.32
Monstera,Strelitzia:.7
Hibiscus,Canna,Musa,Ensete,Hydrangea,Agapanthus,Bougainvillea,Phormium,Dietes,Calathea:.64
Ficus,Magnolia,Citrus,Camellia,Coprosma,Trichilia,Harpephyllum,Cryptocarya,Ilex,Coccoloba,Schefflera,Clusia,Mangifera,Xymalos,Prunus laurocerasus,Prunus africana,Hedera,Rothmannia,Gardenia,Carissa,Apodytes,Pittosporum,Griselinia:.85
Sideroxylon,Syzygium,Mimusops,Manilkara,Elaeodendron,Cassine,Euclea,Diospyros,Ekebergia,Photinia,Rhododendron,Buxus,Halleria,Quercus suber,Quercus ilex,Podocarpus,Afrocarpus,Searsia lucida,Searsia,Olinia,Curtisia,Rapanea,Ilex mitis,Cunonia:.68
Buddleja,Tarchonanthus,Brachylaena,Leucadendron argenteum,Kiggelaria,Celtis,Ulmus,Artemisia,Lavandula,Salvia,Helichrysum,Dombeya,Ficus carica,Trema,Tilia,Vitis,Dodonaea angustifolia:.2`);
// thorns: kind and length in mm. pair: straight pairs; hook: small hooked pairs; odd: one straight, one hooked; one: single; fork: forked
const THORN=tab(`Vachellia xanthophloea:pair 60
Vachellia karroo,Vachellia robusta:pair 70
Vachellia sieberiana,Vachellia nilotica,Vachellia gerrardii:pair 75
Vachellia tortilis,Vachellia erioloba,Vachellia haematoxylon:pair 50
Vachellia:pair 55
Senegalia:hook 7
Ziziphus:odd 18
Dovyalis,Dichrostachys,Balanites:one 45
Gymnosporia,Maytenus heterophylla,Lycium,Azima:one 35
Carissa:fork 32
Citrus,Poncirus:one 20
Crataegus,Pyracantha,Flacourtia:one 22
Bougainvillea:one 17
Gleditsia:one 70
Robinia,Parkinsonia,Prosopis:pair 15
Scutia,Rubus,Caesalpinia,Capparis,Zanthoxylum,Erythrina,Rosa:hook 7`);
// crown width over height of grown trees that stand alone, for species whose measured trees stood in woods or streets
const OPEN=tab(`Quercus robur,Quercus ilex,Quercus nigra,Quercus rubra:.92
Quercus palustris,Quercus phellos:.62
Quercus suber:1
Quercus,Castanea,Juglans,Morus:.88
Fagus sylvatica,Tilia,Carpinus,Fraxinus,Acer:.72
Acer palmatum:1.1
Platanus,Zelkova,Celtis:.84
Ulmus:.8
Ekebergia,Trichilia,Kigelia,Syzygium cordatum:.88
Harpephyllum:.95
Cinnamomum camphora,Tipuana,Ceratonia:1.08
Schinus,Salix babylonica,Combretum erythrophyllum,Melia:.98
Searsia lancea,Searsia pendulina,Vachellia karroo,Olea europaea:1
Afrocarpus,Aesculus,Gleditsia:.72
Vachellia sieberiana,Vachellia tortilis,Vachellia erioloba:1.25
Vachellia xanthophloea:.85
Erythrina,Delonix:1.15
Jacaranda:1.05
Liquidambar,Betula,Magnolia grandiflora,Alnus:.55
Robinia,Populus deltoides,Podocarpus:.62`);
// The leaves at the end of a shoot are the last to open. How much lighter they are than the full-grown ones behind them, and how much of the full size is still missing at the
// very end: [lighter, smaller], 0 to 1. Trees that go on growing all summer (birch, poplar, thorn tree) show it most; those that open one set of leaves in spring (oak, ash, chestnut) least
const TIPS=tab(`Betula,Alnus:.55 .55
Populus,Salix:.55 .52
Ulmus,Celtis,Zelkova,Trema:.52 .50
Platanus:.55 .62
Liquidambar,Liriodendron:.52 .50
Quercus ilex,Quercus suber:.50 .35
Quercus,Castanea:.38 .28
Fagus,Carpinus,Corylus:.42 .34
Fraxinus,Aesculus,Juglans,Carya:.28 .20
Acer palmatum:.45 .30
Acer:.45 .45
Tilia:.45 .38
Robinia,Gleditsia,Tipuana,Peltophorum,Schotia,Cassia,Senna:.36 .48
Vachellia,Senegalia,Acacia,Albizia,Faidherbia:.34 .48
Jacaranda,Delonix,Caesalpinia,Melia:.26 .45
Eucalyptus,Corymbia,Angophora:.42 .35
Callistemon,Melaleuca,Leptospermum:.55 .35
Syzygium,Photinia,Eugenia:.62 .42
Mangifera,Theobroma,Artocarpus,Schefflera,Ficus elastica:.20 .16
Cinnamomum,Persea,Litchi,Brachystegia,Syncarpia:.45 .28
Ficus benjamina,Ficus microcarpa:.55 .38
Ficus:.45 .32
Olea,Phillyrea:.35 .48
Buxus,Ligustrum,Duranta,Murraya,Myrtus,Abelia:.70 .42
Citrus:.62 .38
Magnolia,Camellia:.40 .30
Rosa,Hydrangea,Hibiscus:.50 .50
Podocarpus,Afrocarpus,Taxus:.60 .38
Picea,Abies,Tsuga,Pseudotsuga:.60 .40
Pinus,Cedrus,Larix:.38 .35
Juniperus,Cupressus,Thuja,Chamaecyparis,Cupressocyparis,Hesperocyparis:.45 .22
Harpephyllum,Trichilia,Ekebergia,Kigelia:.60 .35
Mimusops,Sideroxylon,Manilkara,Milletia:.42 .35
Adansonia,Bombax,Ceiba,Erythrina,Spathodea:.40 .38
Searsia,Schinus,Pistacia:.48 .45`);
export const openW=l=>+(get(OPEN,l||'')||[0])[0];
// everything for one plant; `kind` is its leaf, `tree` whether it is a tree or shrub
export function toneOf(latin,decid,kind,tree){const l=latin||'',u=get(UNDER,l),f=get(FLUSH,l),o=get(OLD,l),w=get(WAX,l),t=get(THORN,l),nd=kind==='needle';return{under:u?C(u[0]):null,ua:u?+u[1]:nd?.12:.42,flush:f?C(f[0]):null,fresh:f?+f[1]:nd?.35:.45,old:C(o?.[0]||(decid?'#b59a2c':'#a88f2e')),olds:!tree||nd?0:o?+o[1]/100:decid?.0015:.003,wax:w?+w[0]:nd?.45:.5,tip:(p=>p?[+p[0],+p[1]]:nd?[.42,.30]:decid?[.48,.45]:[.46,.38])(get(TIPS,l)),thorn:t?{kind:t[0],mm:+t[1]}:null}}
// the colour of one leaf from where it grows. c is changed in place: [r,g,b] in light values.
// li: light it gets, tip: 1 at the end of its shoot, bush and twig: random fields for the bough and the twig, sp: how strongly the season makes new leaves
export function tint(c,t,{li,tip,bush,twig,R,sp,vary}){const gr=Math.min(.8,Math.max(0,(c[2]/Math.max(.001,c[1])-.52)*6)),c0=gr?[...c]:null;/* felted grey leaves stay grey, also when new */const s=Math.min(1,Math.max(0,li*1.25)),y=(bush-.5)*.9+(twig-.5)*.5,v=(1+(bush-.5)*.30+(twig-.5)*.34)*(.90+.16*s)*(1+(R()-.5)*vary);
  c[0]*=v*(1+y*.26)*(.91+.13*s);c[1]*=v*(1+y*.06)*(.96+.07*s);c[2]*=v*(1-y*.28)*(1.12-.20*s);
  // new leaves stand at the ends of shoots in the light, a few shoots at a time
  const n=Math.max(0,Math.min(1,(twig*.7+bush*.45+s*.35-1.17+sp*.80)*2.2))*Math.max(0,(tip-.35)/.65);if(n>0){const k=n*t.fresh,m=t.flush||[c[0]*1.55+.010,c[1]*1.36+.010,c[2]*.95];for(let i=0;i<3;i++)c[i]+=(m[i]*(t.flush?.75+.5*R():1)-c[i])*Math.min(.92,k*(t.flush?1.15:1.35))}
  if(gr)for(let i=0;i<3;i++)c[i]+=(c0[i]*(.8+.4*s)-c[i])*gr;
  return c}

// 0 along the shoot, rising to 1 at its end
export const endOf=u=>{const x=Math.min(1,Math.max(0,(u-.38)/.62));return x*x*(1.6-.6*x)};
// how much lighter: the colour of a full-grown leaf times this. flush: the colour of new leaves where it is not simply a lighter green
export function tipMul(l,flush,col){const g=[3.7,2.95,1.45];return[0,1,2].map(i=>{let m=g[i];if(flush&&col){const q=Math.min(2.8,Math.max(.4,flush[i]/Math.max(.004,col[i])));m=m*.25+q*.75}return 1+(m-1)*l})}
// colours the end of a leafy shoot that is one piece: y runs along it, `len` is its length
export function tipTint(g,len,m){if(!g||!m)return g;const p=g.attributes.position,c=g.attributes.color,o=new Float32Array(p.count*3);for(let i=0;i<p.count;i++){const k=endOf(p.getY(i)/len);for(let j=0;j<3;j++)o[i*3+j]=(c?c.array[i*3+j]:1)*(1+(m[j]-1)*k)}g.setAttribute('color',new THREE.BufferAttribute(o,3));return g}
