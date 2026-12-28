// What lives on a tree in nature. It follows from where the species grows and from its bark: no bromeliads outside America, no ivy in the rainforest, nothing on bark that peels off every year.
import{RAIN}from'./rain.js';import{WORLD}from'./world.js';
const re=s=>new RegExp('^('+s.trim().replace(/\s*\|\s*/g,'|')+')( |$)');
const PEEL=re('Eucalyptus|Corymbia|Angophora|Platanus|Betula|Psidium|Calycophyllum|Lagerstroemia|Arbutus|Bursera|Moringa|Pachypodium|Aloidendron|Dracaena|Yucca|Cussonia|Melaleuca'),
 SMOKY=re('Taxodium|Quercus virginiana|Quercus nigra|Quercus phellos|Nyssa|Magnolia grandiflora|Carya illinoinensis'),
 NEO=re('Jacaranda|Tabebuia|Handroanthus|Schinus|Tipuana|Erythrina crista-galli|Ceiba speciosa|Persea|Annona|Swietenia|Cedrela|Inga|Cecropia|Hura|Samanea|Enterolobium|Araucaria angustifolia|Plumeria|Theobroma|Bixa|Genipa|Pouteria|Hymenaea'),
 PALEO=re('Shorea|Dipterocarpus|Durio|Milicia|Khaya|Ficus|Artocarpus|Terminalia|Bombax|Litchi|Mangifera|Garcinia|Spathodea|Albizia|Trema|Macaranga|Cinnamomum|Magnolia champaca|Calophyllum|Dimocarpus|Nephelium|Syzygium|Pterocarpus|Entandrophragma|Agathis|Schefflera|Barringtonia|Kigelia'),
 AFRO=re('Podocarpus|Afrocarpus|Olea capensis|Olea|Ocotea|Rapanea|Ekebergia|Trichilia|Celtis|Harpephyllum|Curtisia|Ilex mitis|Kiggelaria|Halleria|Virgilia|Apodytes|Calodendrum|Nuxia|Vepris|Rauvolfia|Prunus africana|Xymalos|Sideroxylon|Pittosporum|Gonioma|Cunonia|Platylophus|Widdringtonia|Buddleja saligna|Cassine|Pterocelastrus|Scolopia'),
 DRY=re('Vachellia|Senegalia|Combretum|Adansonia|Boscia|Sclerocarya|Colophospermum|Burkea|Terminalia sericea|Peltophorum|Balanites|Faidherbia|Prosopis|Parkinsonia|Commiphora|Euclea|Searsia|Ziziphus|Dichrostachys|Tamarix|Acacia|Vitellaria|Parkia biglobosa|Schotia|Philenoptera|Dombeya|Erythrina|Tamarindus|Azadirachta|Senna|Delonix|Brachychiton|Casuarina|Allocasuarina|Grevillea|Hakea|Banksia|Callitris'),
 TEMP=re('Quercus|Fagus|Acer|Fraxinus|Tilia|Ulmus|Carpinus|Corylus|Castanea|Alnus|Populus|Salix|Prunus|Malus|Pyrus|Sorbus|Crataegus|Ilex|Taxus|Aesculus|Juglans|Carya|Liquidambar|Liriodendron|Robinia|Gleditsia|Ginkgo|Zelkova|Magnolia|Cornus|Laburnum|Paulownia|Catalpa|Morus|Nothofagus|Sambucus|Hamamelis|Buxus'),
 CONI=re('Pinus|Picea|Abies|Larix|Tsuga|Pseudotsuga|Cedrus|Sequoia|Sequoiadendron|Metasequoia|Cryptomeria|Chamaecyparis|Thuja|Juniperus|Cupressus|Araucaria|Sciadopitys'),
 MED=re('Quercus ilex|Quercus suber|Olea europaea|Pinus pinea|Pinus halepensis|Pinus pinaster|Cupressus|Ceratonia|Pistacia|Arbutus|Laurus|Myrtus|Cercis|Ficus carica|Punica|Citrus|Prunus dulcis|Nerium'),
 MANG=re('Rhizophora|Avicennia|Bruguiera|Sonneratia|Laguncularia|Ceriops');
const rain=new Set(RAIN.map(o=>o.name)),bio=new Map(WORLD.map(o=>[o.name,o.bio]));
const N=(why,o)=>({why,gb:0,gf:0,go:0,gm:0,gs:0,ivy:0,vine:0,rp:[],throw:[],...o});
export function livesOn(l,form){const wood=!form||form==='tree'||form==='shrub'||form==='mallee';if(!l)return null;if(!wood)return N('',{throw:form==='palm'?['moss','lichen','fern','litter']:['snow','litter']});
  const big=form!=='shrub';
  if(PEEL.test(l))return N('Its bark peels off, so hardly anything can hold on to it.',{gm:big?1:0,throw:['lichen','snow','litter']});
  if(rain.has(l)||NEO.test(l))return N('A tree of the American tropics: bromeliads, orchids, ferns and lianas live in its crown.',{gb:1,gf:1,go:1,gm:1,gs:1,vine:1,rp:['liana','creeper','curtain','moss'],throw:['moss','lichen','fern','litter']});
  if(SMOKY.test(l))return N('In the damp south of the United States this tree is hung with Spanish moss.',{gb:1,gf:1,gm:1,gs:1,vine:1,rp:['moss','creeper','ivy','wisteria'],throw:['moss','lichen','fern','litter','snow']});
  if(MED.test(l))return N('A tree of dry Mediterranean summers: ivy in the shade, and lichen on the bark.',{gm:big?1:0,ivy:1,rp:['ivy','bougain','creeper'],throw:['lichen','moss','litter']});
  if(MANG.test(l))return N('It stands in salt water: only a few ferns and orchids live high in the crown.',{gf:1,go:1,throw:['lichen','litter']});
  if(AFRO.test(l))return N('A tree of the African forest: ferns and orchids on the limbs, beard lichen where mist hangs, and monkey ropes.',{gf:1,go:1,gm:1,gs:1,vine:1,rp:['liana','creeper','curtain','moss'],throw:['moss','lichen','fern','litter']});
  if(PALEO.test(l)||bio.get(l)==='t')return N('A tree of the African and Asian tropics: ferns, orchids and lianas, but no bromeliads, which are American.',{gf:1,go:1,gm:1,vine:1,rp:['liana','creeper','curtain'],throw:['moss','lichen','fern','litter']});
  if(DRY.test(l)||bio.get(l)==='d')return N('A tree of dry country: lichen on the bark, now and then an orchid or a bracket on old wood.',{go:/^(Sclerocarya|Adansonia|Combretum|Kigelia|Colophospermum)/.test(l)?1:0,gm:big?1:0,rp:['creeper'],throw:['lichen','litter']});
  if(CONI.test(l)||bio.get(l)==='n'&&/aceae$/.test(l))return N('A conifer: beard lichen on the lower limbs, brackets on old stems.',{gm:big?1:0,gs:/^(Picea|Abies|Larix|Tsuga|Pseudotsuga|Sequoia|Araucaria)/.test(l)?1:0,ivy:1,rp:['ivy','moss'],throw:['moss','lichen','snow','litter']});
  if(TEMP.test(l)||bio.get(l)==='n')return N('A tree of cool, green country: ivy and moss on the stem, brackets, and small ferns where it is damp.',{gf:/^(Quercus|Acer|Fagus|Fraxinus|Nothofagus)/.test(l)?1:0,gm:big?1:0,ivy:1,rp:['ivy','creeper','wisteria'],throw:['moss','lichen','snow','fern','litter']});
  return N('',{gm:big?1:0,ivy:1,vine:1,rp:['ivy','creeper','curtain','bougain'],throw:['moss','lichen','litter','snow']})}
