// What tells one species from the next at a glance, apart from shape: the back of the leaf, the colour of new shoots, old leaves before they fall, wax on the blade, and thorns.
import*as THREE from'three';export{field}from'./noise.js';
const C=h=>new THREE.Color(h).toArray(),tab=s=>{const m=new Map;for(const r of s.trim().split('\n')){const[a,b]=r.split(':');for(const n of a.split(','))m.set(n.trim(),b.trim().split(' '))}return m},get=(m,l)=>{const w=l.split(' ');return m.get(w[0]+' '+w[1])||m.get(w[0])};
// colour of the leaf back, and how far it hides the green
const UNDER=tab(`Olea europaea:#b4b9a0 .8
Olea capensis,Olea woodiana:#8f9c62 .5
Populus alba,Tilia tomentosa,Banksia integrifolia,Banksia marginata:#dfe2d8 .9
Populus canescens:#c3c8b6 .75
Populus:#a3b184 .55
Buddleja salviifolia,Buddleja glomerata,Buddleja loricata:#c9ccb8 .85
Buddleja saligna:#cfd3c4 .8
Buddleja:#c4c8b0 .8
Tarchonanthus,Brachylaena discolor,Brachylaena:#cdd1c3 .85
Leucadendron argenteum,Elaeagnus,Pyrus salicifolia:#c9d0c6 .8
Magnolia grandiflora:#7a624a .62
Magnolia:#a3b07e .5
Quercus ilex,Quercus suber:#b2b7a0 .8
Quercus robur,Quercus:#8ea26c .5
Grevillea robusta,Grevillea banksii:#c4cbbd .8
Metrosideros excelsa,Acca,Feijoa,Artemisia:#d3d5c8 .85
Croton gratissimus,Croton:#cfd0c0 .8
Ficus rubiginosa,Chrysophyllum:#836a4c .6
Cinnamomum:#a7b996 .6
Curtisia:#9aa678 .55
Kiggelaria,Dombeya,Nuxia:#9ba97c .55
Acacia,Vachellia,Senegalia:#86975c .3
Eucalyptus,Corymbia,Callistemon,Melaleuca:#8f9f72 .25
Eriobotrya,Lantana,Pomaderris:#b29b77 .7
Salix,Trema:#a9b893 .6
Rhododendron:#97a06a .5
Celtis,Ulmus,Zelkova:#93a765 .45
Combretum,Terminalia:#9aac70 .5
Ficus:#93a660 .5
Platanus,Acer:#a1b277 .5
Betula,Fagus,Alnus,Carpinus,Tilia,Corylus:#93a763 .45
Sideroxylon:#90a062 .5
Coccoloba,Mimusops,Manilkara:#a3ab7c .55`);
// new shoots that are not simply a lighter green
const FLUSH=tab(`Syzygium,Photinia:#8e4022 .9
Eucalyptus,Corymbia,Angophora:#8a4e2c .55
Cinnamomum:#9c5a34 .7
Mangifera:#8f5138 .8
Brachystegia:#a5361f .9
Harpephyllum,Trichilia,Ekebergia:#8a5f2c .55
Callistemon,Melaleuca:#a8707a .6
Euclea,Diospyros,Maytenus,Gymnosporia:#96602f .5
Rapanea,Myrsine,Olinia:#8c4a38 .6
Agathis,Podocarpus,Afrocarpus:#a7b06a .5
Ficus:#a2924e .5
Rosa,Nandina,Acer palmatum:#8b3a26 .7
Quercus robur:#a07f3e .45
Searsia,Rhus:#93763a .45
Sideroxylon:#8a6530 .5
Magnolia:#9a8b52 .5
Leucospermum,Leucadendron,Protea:#a4685a .45
Combretum,Terminalia:#a39a48 .5
Schefflera,Camellia:#8f6a38 .45
Jacaranda:#7a8a3a .3`);
// single old leaves that turn before they drop: colour, and how many in a hundred
const OLD=tab(`Harpephyllum:#a51f10 .6
Ekebergia:#b0341a .8
Cinnamomum:#a8421c 1
Sideroxylon:#8c2a14 .5
Eucalyptus,Corymbia:#a4582a 1.2
Trichilia,Ficus,Syzygium,Magnolia,Citrus:#b99a24 .5
Searsia,Rhus:#ad4a1e .6
Olea:#b0a03a .3
Coccoloba:#a4381c 1`);
// how waxy the upper face is: 0 felt, 1 polished
const WAX=tab(`Ficus,Magnolia,Citrus,Camellia,Coprosma,Trichilia,Harpephyllum,Cryptocarya,Ilex,Monstera,Strelitzia,Coccoloba,Schefflera,Clusia,Mangifera,Xymalos,Prunus laurocerasus,Prunus africana,Hedera,Rothmannia,Gardenia,Carissa,Apodytes,Pittosporum,Griselinia:.85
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
export const openW=l=>+(get(OPEN,l||'')||[0])[0];
// everything for one plant; `kind` is its leaf, `tree` whether it is a tree or shrub
export function toneOf(latin,decid,kind,tree){const l=latin||'',u=get(UNDER,l),f=get(FLUSH,l),o=get(OLD,l),w=get(WAX,l),t=get(THORN,l),nd=kind==='needle';return{under:u?C(u[0]):null,ua:u?+u[1]:nd?.12:.42,flush:f?C(f[0]):null,fresh:f?+f[1]:nd?.35:.45,old:C(o?.[0]||(decid?'#b59a2c':'#a88f2e')),olds:!tree||nd?0:o?+o[1]/100:decid?.0015:.003,wax:w?+w[0]:nd?.45:.5,thorn:t?{kind:t[0],mm:+t[1]}:null}}
// the colour of one leaf from where it grows. c is changed in place: [r,g,b] in light values.
// li: light it gets, tip: 1 at the end of its shoot, bush and twig: random fields for the bough and the twig, sp: how strongly the season makes new leaves
export function tint(c,t,{li,tip,bush,twig,R,sp,vary}){const s=Math.min(1,Math.max(0,li*1.25)),y=(bush-.5)*.9+(twig-.5)*.5,v=(1+(bush-.5)*.30+(twig-.5)*.34)*(.90+.16*s)*(1+(R()-.5)*vary);
  c[0]*=v*(1+y*.34)*(.91+.13*s);c[1]*=v*(1+y*.08)*(.96+.07*s);c[2]*=v*(1-y*.34)*(1.12-.20*s);
  // new leaves stand at the ends of shoots in the light, a few shoots at a time
  const n=Math.max(0,Math.min(1,(twig*.7+bush*.45+s*.35-1.05+sp*.75)*2.2))*Math.max(0,(tip-.35)/.65);if(n>0){const k=n*t.fresh,m=t.flush||[c[0]*1.75+.012,c[1]*1.5+.012,c[2]*.95];for(let i=0;i<3;i++)c[i]+=(m[i]*(t.flush?.75+.5*R():1)-c[i])*Math.min(.92,k*(t.flush?1.15:1.35))}
  return c}
