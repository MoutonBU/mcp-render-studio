// Plants of the rest of the world: northern forests, the Mediterranean, deserts, mangroves, the tropics, Australia, meadows, fields and flower beds.
// Heights, crowns, stems and leaves are of grown plants that stand by themselves, from general botanical knowledge and floras.
// place | name | common name | family | kind | height x width in m | stem in cm | how it is built
export const GROUPS_W=[['n','Northern forests and parks'],['m','Mediterranean'],['d','Deserts and dry country'],['t','Tropics of Asia, Africa and America'],['k','Mangroves and coast'],['o','Australia and New Zealand'],['f','Flower beds and meadows'],['u','Ground covers and low plants'],['h','Fields, wild grasses and bamboo'],['w','Water plants']];
const T=`n|Pinus sylvestris|Scots pine|Pinaceae|tree|20x9|55
n|Pinus strobus|Eastern white pine|Pinaceae|tree|24x11|70
n|Pinus ponderosa|Ponderosa pine|Pinaceae|tree|28x9|85
n|Pinus patula|Mexican weeping pine|Pinaceae|tree|22x9|50
n|Pseudotsuga menziesii|Douglas fir|Pinaceae|tree|32x10|90
n|Tsuga heterophylla|Western hemlock|Pinaceae|tree|28x9|70
n|Larix decidua|European larch|Pinaceae|tree|24x9|60
n|Abies nordmanniana|Nordmann fir|Pinaceae|tree|20x7|50
n|Picea pungens|Blue spruce|Pinaceae|tree|15x5.5|40
n|Sequoiadendron giganteum|Giant sequoia|Cupressaceae|tree|40x13|300
n|Metasequoia glyptostroboides|Dawn redwood|Cupressaceae|tree|24x8|75
n|Cryptomeria japonica|Japanese cedar|Cupressaceae|tree|22x7|70
n|Chamaecyparis lawsoniana|Lawson cypress|Cupressaceae|tree|18x5|50
n|Juniperus communis|Common juniper|Cupressaceae|shrub|3.4x1.6|8
n|Juniperus virginiana|Eastern red cedar|Cupressaceae|tree|11x4.5|35
n|Taxus baccata|English yew|Taxaceae|tree|11x10|75
n|Ginkgo biloba|Maidenhair tree|Ginkgoaceae|tree|18x10|60
n|Betula papyrifera|Paper birch|Betulaceae|tree|17x9|32
n|Populus tremuloides|Quaking aspen|Salicaceae|tree|15x6.5|28
n|Acer saccharum|Sugar maple|Sapindaceae|tree|21x15|65
n|Quercus alba|White oak|Fagaceae|tree|21x23|90
n|Quercus petraea|Sessile oak|Fagaceae|tree|24x19|90
n|Fagus grandifolia|American beech|Fagaceae|tree|21x16|65
n|Carpinus betulus|Hornbeam|Betulaceae|tree|16x13|50
n|Corylus avellana|Hazel|Betulaceae|shrub|5x5|9
n|Sorbus aucuparia|Rowan|Rosaceae|tree|9x6|24
n|Crataegus monogyna|Hawthorn|Rosaceae|tree|6.5x6|24
n|Salix alba|White willow|Salicaceae|tree|20x15|85
n|Ulmus americana|American elm|Ulmaceae|tree|24x20|90
n|Ulmus glabra|Wych elm|Ulmaceae|tree|24x18|85
n|Castanea sativa|Sweet chestnut|Fagaceae|tree|22x18|110
n|Prunus avium|Wild cherry|Rosaceae|tree|15x10|45
n|Cornus florida|Flowering dogwood|Cornaceae|tree|7x7.5|18
n|Cornus kousa|Kousa dogwood|Cornaceae|tree|6x5.5|15
n|Ilex aquifolium|Holly|Aquifoliaceae|tree|9x5.5|28
n|Sambucus nigra|Elder|Adoxaceae|shrub|5x4.6|14
n|Calluna vulgaris|Heather|Ericaceae|shrub|.5x.6|1
n|Ulex europaeus|Gorse|Fabaceae|shrub|1.8x1.9|3
n|Cytisus scoparius|Common broom|Fabaceae|shrub|1.8x1.7|2.6
n|Rhododendron ponticum|Rhododendron|Ericaceae|shrub|3.6x4.2|9
n|Hamamelis virginiana|Witch hazel|Hamamelidaceae|shrub|4x4.2|7
n|Vaccinium myrtillus|Bilberry|Ericaceae|shrub|.4x.55|.5
n|Rubus fruticosus|Bramble|Rosaceae|shrub|1.5x2.8|1.4
n|Rosa canina|Dog rose|Rosaceae|shrub|2.4x2.6|2
n|Buddleja davidii|Butterfly bush|Scrophulariaceae|shrub|3x3|6
n|Berberis thunbergii|Japanese barberry|Berberidaceae|shrub|1.4x1.6|1.6
n|Spiraea japonica|Japanese spirea|Rosaceae|shrub|1.1x1.4|1
n|Viburnum opulus|Guelder rose|Adoxaceae|shrub|3.4x3.2|5
n|Magnolia stellata|Star magnolia|Magnoliaceae|shrub|2.8x3.2|6
n|Hibiscus syriacus|Rose of Sharon|Malvaceae|shrub|2.7x1.9|5
n|Paeonia suffruticosa|Tree peony|Paeoniaceae|shrub|1.3x1.4|2.5
m|Pinus halepensis|Aleppo pine|Pinaceae|tree|14x11|50
m|Pinus pinaster|Maritime pine|Pinaceae|tree|20x10|60
m|Pistacia lentiscus|Mastic|Anacardiaceae|shrub|2.4x3|7
m|Myrtus communis|Myrtle|Myrtaceae|shrub|2.4x2.2|5
m|Cistus ladanifer|Gum rockrose|Cistaceae|shrub|1.8x1.6|2.4
m|Spartium junceum|Spanish broom|Fabaceae|shrub|2.4x2.2|4
m|Euphorbia characias|Mediterranean spurge|Euphorbiaceae|shrub|1x1|1.5
m|Cupressus arizonica|Arizona cypress|Cupressaceae|tree|13x5.5|40
d|Yucca brevifolia|Joshua tree|Asparagaceae|tree|7x5.4|48
d|Prosopis glandulosa|Honey mesquite|Fabaceae|tree|7x8.5|34
d|Parkinsonia florida|Blue palo verde|Fabaceae|tree|7x7.5|30
d|Larrea tridentata|Creosote bush|Zygophyllaceae|shrub|1.8x2.2|2.4
d|Artemisia tridentata|Big sagebrush|Asteraceae|shrub|1.3x1.4|4
d|Tamarix aphylla|Athel tree|Tamaricaceae|tree|11x9|45
d|Balanites aegyptiaca|Desert date|Zygophyllaceae|tree|7x6.5|30
d|Senegalia senegal|Gum arabic tree|Fabaceae|tree|6x6.6|22
d|Boscia albitrunca|Shepherd's tree|Capparaceae|tree|5.5x5.2|34
d|Aloidendron dichotomum|Quiver tree|Asphodelaceae|tree|5x4||*
d|Atriplex nummularia|Old man saltbush|Amaranthaceae|shrub|2x2.4|5
t|Ficus benghalensis|Banyan|Moraceae|tree|20x30|200
t|Ficus religiosa|Peepal, bodhi tree|Moraceae|tree|22x20|130
t|Artocarpus heterophyllus|Jackfruit|Moraceae|tree|14x10|55
t|Artocarpus altilis|Breadfruit|Moraceae|tree|15x11|50
t|Tectona grandis|Teak|Lamiaceae|tree|25x13|65
t|Azadirachta indica|Neem|Meliaceae|tree|15x14|60
t|Tamarindus indica|Tamarind|Fabaceae|tree|18x16|100
t|Bombax ceiba|Red silk cotton|Malvaceae|tree|24x18|110
t|Shorea leprosula|Light red meranti|Dipterocarpaceae|tree|44x20|110
t|Dipterocarpus alatus|Yang|Dipterocarpaceae|tree|40x18|120
t|Durio zibethinus|Durian|Malvaceae|tree|25x13|75
t|Annona muricata|Soursop|Annonaceae|tree|6x4.4|14
t|Anacardium occidentale|Cashew|Anacardiaceae|tree|9x11|40
t|Coffea arabica|Coffee|Rubiaceae|shrub|3.2x2.4|6
t|Camellia sinensis|Tea|Theaceae|shrub|1.6x1.6|4
t|Milicia excelsa|Iroko|Moraceae|tree|36x24|150
t|Khaya senegalensis|African mahogany|Meliaceae|tree|24x20|110
t|Vitellaria paradoxa|Shea tree|Sapotaceae|tree|12x10|50
t|Parkia biglobosa|African locust bean|Fabaceae|tree|15x18|80
t|Senna siamea|Kassod tree|Fabaceae|tree|14x12|40
t|Moringa ovalifolia|Ghost tree|Moringaceae|tree|6x4.4|60
t|Codiaeum variegatum|Croton|Euphorbiaceae|shrub|1.8x1.4|2.4
t|Acalypha wilkesiana|Copperleaf|Euphorbiaceae|shrub|2x2.2|3
t|Allamanda cathartica|Golden trumpet|Apocynaceae|shrub|2.2x2.4|2.4
t|Mussaenda erythrophylla|Ashanti blood|Rubiaceae|shrub|2.4x2.2|3
t|Euphorbia pulcherrima|Poinsettia|Euphorbiaceae|shrub|2.4x2.2|4
t|Monstera adansonii|Five-hole monstera|Araceae|herb|.65x.8|
t|Thaumatophyllum xanadu|Xanadu philodendron|Araceae|herb|.8x1.1|
t|Philodendron hederaceum|Heart-leaf philodendron|Araceae|herb|.28x.5|
t|Philodendron gloriosum|Velvet philodendron|Araceae|herb|.6x.9|
t|Philodendron erubescens|Blushing philodendron|Araceae|herb|.65x.9|
t|Alocasia odora|Upright elephant ear|Araceae|herb|1.8x1.7|
t|Alocasia amazonica|African mask|Araceae|herb|.65x.8|
t|Alocasia zebrina|Zebra alocasia|Araceae|herb|1x.8|
t|Alocasia cucullata|Hooded elephant ear|Araceae|herb|.6x.6|
t|Colocasia esculenta|Taro, elephant ear|Araceae|herb|1.3x1.4|
t|Colocasia gigantea|Giant elephant ear|Araceae|herb|2.2x2.2|
t|Syngonium podophyllum|Arrowhead vine|Araceae|herb|.38x.5|
t|Anthurium clarinervium|Velvet cardboard anthurium|Araceae|herb|.45x.6|
t|Anthurium crystallinum|Crystal anthurium|Araceae|herb|.6x.8|
t|Epipremnum aureum|Pothos, devil's ivy|Araceae|herb|.3x.5|
t|Scindapsus pictus|Satin pothos|Araceae|herb|.24x.42|
t|Aglaonema commutatum|Chinese evergreen|Araceae|herb|.65x.6|
t|Aspidistra elatior|Cast-iron plant|Asparagaceae|herb|.6x.7|
t|Goeppertia orbifolia|Round-leaf calathea|Marantaceae|herb|.6x.8|
t|Goeppertia makoyana|Peacock plant|Marantaceae|herb|.5x.6|
t|Goeppertia insignis|Rattlesnake calathea|Marantaceae|herb|.6x.55|
t|Goeppertia ornata|Pin-stripe calathea|Marantaceae|herb|.5x.6|
t|Goeppertia zebrina|Zebra plant|Marantaceae|herb|.8x.8|
t|Cordyline fruticosa|Ti plant|Asparagaceae|rosette|1.9x1.2|2.6|ll=470,lw=95,lnum=24,stems=5,splay=1,leafCol=#8a3044,trunkRef=26,bark=ring,barkCol=#8d8170
t|Ananas comosus|Pineapple|Bromeliaceae|rosette|.95x1.4||ll=880,lw=48,lnum=44,leafCol=#7f9470,shape=agave,ratio=.055,low=1
t|Carica papaya|Papaya, pawpaw|Caricaceae|shrub|4.2x3|14|
t|Pandanus tectorius|Screw pine|Pandanaceae|rosette|5x5|14|ll=1300,lw=62,length=1300,ratio=.046,shape=strap,stems=11,bushy=1,lnum=40,bark=ring,barkCol=#a89c88,height=3.9,crownRef=5,splay=1,arr=spiral
t|Maranta leuconeura|Prayer plant|Marantaceae|herb|.24x.42|
t|Stromanthe thalia|Stromanthe|Marantaceae|herb|.75x.7|
t|Ctenanthe oppenheimiana|Never-never plant|Marantaceae|herb|.8x.8|
t|Tacca chantrieri|Bat flower|Dioscoreaceae|herb|.75x1|
t|Curculigo capitulata|Palm grass|Hypoxidaceae|herb|1x1.3|
t|Areca catechu|Betel palm|Arecaceae|palm|15x4|15|ll=1900,lw=900
t|Roystonea regia|Royal palm|Arecaceae|palm|20x7.6|48|ll=4100,lw=1500
t|Archontophoenix cunninghamiana|Bangalow palm|Arecaceae|palm|15x6|24
k|Rhizophora mangle|Red mangrove|Rhizophoraceae|tree|9x9|22
k|Avicennia marina|Grey mangrove|Acanthaceae|tree|7x7.5|35
k|Bruguiera gymnorhiza|Black mangrove|Rhizophoraceae|tree|11x7|28
k|Casuarina equisetifolia|Beach she-oak|Casuarinaceae|tree|17x8|40
k|Terminalia catappa|Sea almond|Combretaceae|tree|14x15|55
k|Calophyllum inophyllum|Beauty leaf|Calophyllaceae|tree|13x14|70
k|Scaevola taccada|Beach cabbage|Goodeniaceae|shrub|2.2x3|6
k|Coccoloba uvifera|Sea grape|Polygonaceae|tree|6x7|30
o|Eucalyptus regnans|Mountain ash|Myrtaceae|tree|55x18|220
o|Eucalyptus pauciflora|Snow gum|Myrtaceae|tree|10x10|55
o|Eucalyptus tereticornis|Forest red gum|Myrtaceae|tree|26x17|95
o|Banksia integrifolia|Coast banksia|Proteaceae|tree|10x7.5|40
o|Banksia serrata|Old man banksia|Proteaceae|tree|7x7|42
o|Acacia dealbata|Silver wattle|Fabaceae|tree|13x9|34
o|Acacia baileyana|Cootamundra wattle|Fabaceae|tree|6x7|20
o|Brachychiton rupestris|Queensland bottle tree|Malvaceae|tree|12x10|170
o|Brachychiton populneus|Kurrajong|Malvaceae|tree|11x7.5|50
o|Agathis australis|Kauri|Araucariaceae|tree|30x16|190
o|Araucaria araucana|Monkey puzzle|Araucariaceae|tree|17x9|65
o|Nothofagus cunninghamii|Myrtle beech|Nothofagaceae|tree|22x14|90
o|Leptospermum scoparium|Manuka|Myrtaceae|shrub|3x2.8|7
o|Lophostemon confertus|Brush box|Myrtaceae|tree|17x12|65
o|Podocarpus totara|Totara|Podocarpaceae|tree|18x10|90
f|Digitalis purpurea|Foxglove|Plantaginaceae|herb|1.3x.5|
f|Leucanthemum vulgare|Ox-eye daisy|Asteraceae|herb|.55x.45|
f|Achillea millefolium|Yarrow|Asteraceae|herb|.6x.5|
f|Verbena bonariensis|Purple top|Verbenaceae|herb|1.3x.6|
f|Lupinus polyphyllus|Garden lupin|Fabaceae|herb|1.1x.7|
f|Tagetes erecta|African marigold|Asteraceae|herb|.6x.45|
f|Centaurea cyanus|Cornflower|Asteraceae|herb|.75x.35|
f|Echinacea purpurea|Purple coneflower|Asteraceae|herb|.9x.5|
f|Rudbeckia hirta|Black-eyed Susan|Asteraceae|herb|.75x.45|
f|Papaver rhoeas|Field poppy|Papaveraceae|herb|.6x.35|
f|Dahlia pinnata|Dahlia|Asteraceae|herb|.9x.7|
f|Gladiolus dalenii|Wild gladiolus|Iridaceae|grass|1.2x.6||ll=900,lw=24
f|Hedychium gardnerianum|Kahili ginger|Zingiberaceae|herb|1.8x1.5|
u|Vinca minor|Lesser periwinkle|Apocynaceae|shrub|.16x.9|.4
u|Hypericum calycinum|St John's wort, creeping|Hypericaceae|shrub|.4x1|.6
u|Juniperus horizontalis|Creeping juniper|Cupressaceae|shrub|.35x1.9|3
u|Cotoneaster dammeri|Bearberry cotoneaster|Rosaceae|shrub|.35x1.6|1
u|Thymus serpyllum|Creeping thyme|Lamiaceae|shrub|.09x.5|.2
u|Erigeron karvinskianus|Santa Barbara daisy|Asteraceae|herb|.3x.7|
h|Triticum aestivum|Wheat|Poaceae|grass|.85x.32||ll=300,lw=13
h|Oryza sativa|Rice|Poaceae|grass|.95x.55||ll=760,lw=11
h|Ammophila arenaria|Marram grass|Poaceae|grass|.95x1||ll=820,lw=5
h|Nassella tenuissima|Mexican feather grass|Poaceae|grass|.6x.65|
h|Imperata cylindrica|Cogon grass|Poaceae|grass|.95x.6||ll=760,lw=10
h|Hyparrhenia hirta|Thatching grass|Poaceae|grass|1x.8||ll=760,lw=5
h|Panicum virgatum|Switchgrass|Poaceae|grass|1.4x1||ll=950,lw=9
h|Pennisetum alopecuroides|Swamp foxtail|Poaceae|grass|.85x1||ll=720,lw=6
h|Phyllostachys edulis|Moso bamboo|Poaceae|reed|15x4|11
h|Bambusa vulgaris|Common bamboo|Poaceae|reed|12x8|8
w|Nymphaea alba|White water lily|Nymphaeaceae|herb|.06x1.8||ll=210,lw=190
w|Schoenoplectus lacustris|Common club-rush|Cyperaceae|grass|1.8x.8||ll=1750,lw=11`;
export const WORLD=T.split('\n').map(r=>{const[bio,name,common,family,form,s,d,x]=r.split('|'),[h,w]=s.split('x').map(Number),o={bio,name,common,family,form,eh:h,ew:w,...(+d?{ed:+d}:{}),rain:'a',...(form==='palm'?{comp:1}:{}),...(/^(Pinaceae|Cupressaceae|Taxaceae|Ginkgoaceae|Araucariaceae|Podocarpaceae)$/.test(family)?{gym:1}:{})};if(x==='*'){o.as=1;return o}if(x){o.set={};for(const e of x.split(',')){const[k,v]=e.split('=');if(k==='ll'||k==='lw')o[k]=+v;else o.set[k]=isNaN(+v)?v:+v}}return o});
// leaf, bark and season: see book.js for the columns
export const BOOKW=`Pinus sylvestris: needle 55x1.6 s e pinered #a0643f #5f7f5a h:.1/0/.6 y:3
Pinus strobus: needle 95x1 s e pine #6f665c #5f8a5c h:.2/.1/.95 y:3.4
Pinus ponderosa: needle 190x1.5 s e pinered #a86a42 #6d8a44 h:.2/0/.9 y:3
Pinus patula: needle 230x1 s e pine #7d5a44 #7a9c48 h:1/0/.95 y:3.6
Pinus halepensis: needle 90x1 s e pine #8a7566 #7f9f4a h:.1/0/.6 y:2.6
Pinus pinaster: needle 180x2 s e pinered #7a5344 #6f8f3e h:.15/0/.8 y:3
Pseudotsuga menziesii: needle 27x1.4 s e furrow #6d5f50 #4f6f3c h:.15/.4/0 y:6
Tsuga heterophylla: needle 15x1.6 a e furrow #75604f #4f7038 h:.35/.7/0 y:6
Larix decidua: needle 30x1 s d pine #85705c #7f9f4c h:.35/.1/.8 y:3.2
Abies nordmanniana: needle 27x2.2 a e grey #7f7a72 #3f6236 h:.05/.5/0 y:8
Picea pungens: needle 24x1.6 s e scale #857a70 #6f8c8e h:.05/.2/0 y:7
Sequoiadendron giganteum: needle 9x1.8 s e redwood #9a5a3c #5f7f52 h:.1/.1/.5 y:7
Metasequoia glyptostroboides: needle 16x1.6 o d redwood #8f6650 #7fa04a h:.2/.8/0 y:4.4
Cryptomeria japonica: needle 12x1.8 s e redwood #85563f #55753c h:.2/.1/.3 y:6.4
Chamaecyparis lawsoniana: needle 15x2.4 o e redwood #7f5d49 #5a7f55 h:.5/.7/0 y:8
Juniperus communis: needle 12x1.4 w e fibre #7f6552 #7f9a80 h:.05/0/0 y:7
Juniperus virginiana: needle 10x1.8 o e fibre #8a6a54 #5f7a48 h:.05/0/0 y:8
Juniperus horizontalis: needle 7x1.6 o e fibre #8a6a54 #7f9a90 h:0/.2/0 y:7
Cupressus arizonica: needle 11x2 o e peel #8a5e4a #8aa098 h:.05/0/0 y:7
Taxus baccata: needle 25x2.4 a e peel #7d5745 #2f5228 h:.15/.5/0 y:8
Ginkgo biloba: fan 60x80 s d furrow #83796a #7fa844 h:.25/0/.7 y:4.4
Betula papyrifera: serrate 80x52 s d birch #ece6dc #5f8a3a h:.35/0/.1 y:4
Populus tremuloides: round 48x46 s d birch #c9cdb4 #6f9a48 h:.8/0/.1 y:3.4
Acer saccharum: maple 120x130 o d maplebark #857d72 #4f7a30 h:.3/0/.3 y:5.6 l5:.5:.2
Quercus alba: lobed 165x95 s d oak #9a9388 #5a8038 h:.15/0/.5 y:4.6
Quercus petraea: lobed 110x68 s d oak #7f776b #507530 h:.1/0/.4 y:5
Fagus grandifolia: serrate 100x52 a d smooth #a8a59c #4f7a30 h:.15/.5/.1 y:6
Carpinus betulus: serrate 82x46 a d smooth #918e84 #4f7c30 h:.15/.45/.1 y:6
Corylus avellana: serrate 95x78 s d smooth #8f7a5c #5c8538 h:.15/.3/.1 y:4.4
Sorbus aucuparia: pinnate 175x100 s d smooth #96918a #5a8038 h:.2/.1/.3 y:3.6 p7:48x16:serrate:t
Crataegus monogyna: lobed 42x38 s d scale #7f7264 #4f7a30 h:.05/0/.2 y:4.4
Salix alba: lanceolate 82x13 s d willow #857b6c #94ab90 h:.5/0/.1 y:4
Ulmus americana: serrate 110x58 a d hackberry #857c70 #4f7a30 h:.4/.4/.1 y:4.8
Ulmus glabra: serrate 120x72 a d hackberry #7f776c #4c762e h:.2/.4/.1 y:5.4
Castanea sativa: serrate 195x65 s d oak #857a6a #4f7d2e h:.3/.1/.4 y:4.8
Prunus avium: serrate 110x58 s d cherry #7a5247 #50782e h:.5/0/.3 y:4.2
Cornus florida: ovate 105x62 o d blocks #7d7468 #5a8038 h:.25/.3/.2 y:4
Cornus kousa: ovate 85x46 o d plane #a89a80 #568036 h:.2/.4/.2 y:4.2
Ilex aquifolium: serrate 66x38 s e smooth #96948a #274d20 h:.1/0/.1 y:6.4
Sambucus nigra: pinnate 220x170 o d furrow #96876e #527a30 h:.2/.1/.2 y:4 p2:90x42:serrate:t
Calluna vulgaris: needle 4x1.4 o e fibre #7a6a5a #5f7a48 h:0/0/0 y:4
Ulex europaeus: needle 20x1.8 s e fibre #7a705a #4f7436 h:0/0/0 y:4.6
Cytisus scoparius: obovate 11x4.5 s d smooth #5f7f3a #5f8a3c h:.1/0/0 y:2.2
Rhododendron ponticum: elliptic 150x46 s e peel #85705a #3f632a h:.1/0/.8 y:4.6
Hamamelis virginiana: serrate 105x75 a d smooth #8f8478 #5f853c h:.1/.3/.1 y:3.8
Vaccinium myrtillus: serrate 22x14 a d smooth #6f8f44 #689240 h:0/.1/0 y:3.2
Rubus fruticosus: palmate 115x110 s s smooth #7a4f46 #4f7830 h:.1/0/.1 y:3.6 f5:58x38:serrate
Rosa canina: pinnate 95x68 s d smooth #6f8044 #5a8038 h:.1/0/.1 y:3 p3:30x19:serrate:t
Buddleja davidii: lanceolate 185x46 o s fibre #96846c #6f9068 h:.35/0/.1 y:3.2
Berberis thunbergii: obovate 21x10 s d fibre #7f5d44 #6f9440 h:0/0/.4 y:4
Spiraea japonica: serrate 72x28 s d smooth #85603f #64893c h:.05/0/.1 y:4
Viburnum opulus: maple 85x88 o d smooth #968a78 #568036 h:.15/0/.1 y:4 l3:.4:.3
Magnolia stellata: obovate 88x36 s d smooth #a09a90 #608540 h:.1/0/.2 y:3.4
Hibiscus syriacus: lobed 72x52 s d smooth #948b80 #568036 h:.1/0/.1 y:4
Paeonia suffruticosa: palmate 230x210 s d fibre #8f7a62 #5f8648 h:.1/0/.5 y:2.6 f3:125x72:lobed
Pistacia lentiscus: pinnate 72x46 s e scale #857a6c #456a2e h:.05/0/.2 y:5 p5:26x10:elliptic:n
Myrtus communis: ovate 36x15 o e peel #96745c #456c2c h:.05/0/.1 y:5
Cistus ladanifer: lanceolate 82x15 o e peel #7a5847 #5a7c44 h:.05/0/.3 y:3.2
Spartium junceum: needle 24x3 s s smooth #5d7f3c #5f8a40 h:0/0/0 y:1.2
Euphorbia characias: lanceolate 98x11 s e smooth #8f9a6a #7f9f84 h:.05/0/.6 y:4
Yucca brevifolia: lanceolate 330x26 s e fibre #7f7058 #7f9368 h:0/0/1 y:5
Prosopis glandulosa: bipinnate 135x95 s d furrow #6b5c4c #7a9a4a h:.55/0/.2 y:2 b1x12:36x3.4
Parkinsonia florida: bipinnate 34x26 s d smooth #8fa35a #8fae6c h:.1/0/0 y:1.1 b1x3:7x4
Larrea tridentata: elliptic 11x7 o e ring #6a625a #6f8a3c h:0/0/0 y:2
Artemisia tridentata: obovate 24x7 s e fibre #857868 #a3b09c h:0/0/.3 y:3
Tamarix aphylla: needle 9x1 s e furrow #85766a #8fa58c h:.4/0/0 y:3.4
Balanites aegyptiaca: ovate 38x26 s e furrow #857a68 #7a945a h:.1/0/0 y:2.2
Senegalia senegal: bipinnate 48x34 s d peel #a89c7f #7f9f58 h:.05/0/.1 y:1.8 b4x12:5x1.4
Boscia albitrunca: lanceolate 40x9 s e smooth #cfc8b8 #7d9468 h:.05/0/.5 y:4.4
Atriplex nummularia: round 32x26 s e fibre #968a78 #a8b5a5 h:0/0/.1 y:3.4
Ficus benghalensis: elliptic 185x125 s e smooth #96918a #4f7830 h:.15/0/.5 y:5.6
Ficus religiosa: heart 160x115 s s smooth #96908a #5f8a3a h:.85/0/.3 y:4
Artocarpus heterophyllus: obovate 170x85 s e grey #85786c #3f6a26 h:.1/0/.6 y:6
Artocarpus altilis: lobed 480x330 s e smooth #96897a #4a7a2c h:.25/0/.9 y:3.6
Tectona grandis: elliptic 420x240 o d fibre #96836a #5f853c h:.3/.1/.3 y:3.4
Azadirachta indica: pinnate 290x140 s e blocks #7a6e62 #5a8534 h:.35/.1/.6 y:4 p6:62x20:serrate:n:c.4
Tamarindus indica: pinnate 105x38 s e blocks #7a7066 #5f8540 h:.2/.1/.1 y:4 p13:20x7:elliptic:n
Bombax ceiba: palmate 330x320 s d grey #a09a90 #5a8038 h:.3/0/.8 y:2.6 f6:150x50:elliptic
Shorea leprosula: ovate 105x55 a e furrow #8a7a68 #4c7430 h:.1/.4/.2 y:4.6
Dipterocarpus alatus: ovate 185x105 s e grey #a89c8c #4c7430 h:.15/.1/.5 y:4.2
Durio zibethinus: elliptic 150x48 a e plates #7d6a5a #5a7a3c h:.8/.4/0 y:5.4
Annona muricata: obovate 140x58 a e smooth #85786c #42702a h:.3/.4/0 y:4.4
Anacardium occidentale: obovate 150x92 s e grey #8a7f74 #5a8538 h:.05/0/.7 y:4.4
Coffea arabica: elliptic 150x58 o e grey #a0907c #305c22 h:.35/.6/0 y:4.6
Camellia sinensis: serrate 82x32 s e smooth #96897a #3f6b28 h:.05/0/.2 y:6
Milicia excelsa: elliptic 170x92 a s smooth #85786c #4f7830 h:.2/.3/.2 y:4.2
Khaya senegalensis: pinnate 260x170 s e scale #7f766c #45702e h:.2/0/.8 y:4.4 p4:105x42:elliptic:n
Vitellaria paradoxa: elliptic 225x55 s d blocks #655b50 #64853e h:.25/0/.9 y:3.2
Parkia biglobosa: bipinnate 330x240 s s blocks #7a6e62 #527d34 h:.25/.2/.4 y:3 b14x46:13x3
Senna siamea: pinnate 290x120 s e smooth #857a6e #4c762e h:.2/.1/.3 y:4.6 p10:62x20:elliptic:n
Moringa ovalifolia: bipinnate 330x230 s d smooth #cfc6b4 #7f9f58 h:.3/0/.6 y:2 b5x7:26x15
Codiaeum variegatum: elliptic 205x52 s e smooth #96897a #a88a2c h:.3/0/.5 y:4
Acalypha wilkesiana: serrate 165x105 s e smooth #857a6a #9a4a3c h:.4/0/.2 y:4
Allamanda cathartica: elliptic 115x38 w e smooth #8a8a62 #45752a h:.1/0/.1 y:4
Mussaenda erythrophylla: elliptic 130x80 o e smooth #857a68 #568238 h:.15/0/.1 y:3.6
Euphorbia pulcherrima: ovate 155x92 s s smooth #96897a #4c762e h:.2/0/.6 y:3
Rhizophora mangle: elliptic 115x55 o e grey #857a6e #4f7d30 h:.1/0/.9 y:4.4
Avicennia marina: elliptic 72x30 o e smooth #a39d8c #7f9a68 h:.05/0/.2 y:4.4
Bruguiera gymnorhiza: elliptic 135x60 o e blocks #6f655a #3f6c28 h:.15/0/.9 y:4.4
Casuarina equisetifolia: needle 190x.9 s e fibre #857868 #7a9068 h:.9/0/0 y:2
Terminalia catappa: obovate 255x145 s d grey #857c70 #5a8a34 h:.1/.2/.9 y:3.6
Calophyllum inophyllum: elliptic 155x82 o e blocks #6f665c #2f5c22 h:.1/0/.3 y:5.6
Scaevola taccada: obovate 185x75 s e smooth #a89f84 #6fa038 h:.05/0/.9 y:4.2
Coccoloba uvifera: round 165x180 a e plane #a3937f #52803c h:.05/.1/.1 y:4.4
Eucalyptus regnans: lanceolate 125x27 s e bluegum #b5ac98 #5c7d46 h:.9/0/.3 y:3
Eucalyptus pauciflora: lanceolate 110x26 s e bluegum #cbc3b2 #6f8c5c h:.75/0/.3 y:2.8
Eucalyptus tereticornis: lanceolate 150x26 s e bluegum #b3a995 #648552 h:.9/0/.3 y:2.8
Banksia integrifolia: obovate 125x24 w e blocks #85786a #5c7f42 h:.05/0/.7 y:3.6
Banksia serrata: serrate 135x25 s e gumrough #75685a #58793a h:.05/0/.8 y:3.2
Acacia dealbata: bipinnate 125x72 s e smooth #8f9a88 #88a08a h:.3/.2/.1 y:3.4 b15x32:4x.8
Acacia baileyana: bipinnate 38x34 s e smooth #96897a #9ab0ac h:.1/.1/.1 y:4 b4x18:6x1.3
Brachychiton rupestris: lanceolate 95x12 s e furrow #7f7868 #5f8538 h:.4/0/.3 y:4
Brachychiton populneus: ovate 78x36 s e furrow #857c6c #4c7a2c h:.9/0/.2 y:4.6
Agathis australis: elliptic 34x11 o e plane #a59c8c #5a7d3a h:.05/0/.5 y:4.4
Araucaria araucana: lanceolate 52x24 s e ring #7f776c #355a26 h:0/0/0 y:8
Nothofagus cunninghamii: round 13x11 s e scale #7a6f64 #3f6a2c h:.05/.4/0 y:6
Leptospermum scoparium: needle 11x2.6 s e peel #8a7462 #5a7a42 h:0/0/0 y:4
Lophostemon confertus: elliptic 130x42 w e peel #a0705a #427029 h:.15/0/1 y:4.8
Podocarpus totara: needle 20x3 s e fibre #8a6350 #647a3c h:.1/0/.1 y:6
Digitalis purpurea: ovate 175x72 s e smooth #7a8a50 #6a8f48 h:.15/0/.5 y:3.4
Leucanthemum vulgare: obovate 58x16 s e smooth #6f8a48 #5f8640 h:0/0/.3 y:2.4
Achillea millefolium: bipinnate 95x26 s e smooth #7f8f58 #6f8f56 h:0/0/.3 y:2.8 b14x9:4x.9
Verbena bonariensis: lanceolate 88x15 o e smooth #5f8040 #5a8040 h:.05/0/0 y:1.4
Lupinus polyphyllus: palmate 150x150 s e smooth #6f8f4c #5f8f48 h:.05/0/.5 y:3 f11:72x13:lanceolate
Tagetes erecta: pinnate 105x58 o e smooth #6f8a44 #4f8038 h:0/0/.1 y:3.4 p6:30x7:serrate:t
Centaurea cyanus: needle 78x4.5 s e smooth #8fa07a #7f9a7a h:0/0/.1 y:1.8
Echinacea purpurea: lanceolate 130x38 s e smooth #6f7f48 #57803a h:.1/0/.3 y:2.4
Rudbeckia hirta: lanceolate 92x24 s e smooth #7f8a54 #648a44 h:.05/0/.3 y:2.6
Papaver rhoeas: lobed 105x44 s e smooth #7f9a5c #6a9450 h:.05/0/.5 y:1.8
Dahlia pinnata: pinnate 210x150 o e smooth #6f8048 #4a7a34 h:.05/0/.1 y:3.4 p2:85x46:serrate:t
Erigeron karvinskianus: obovate 24x7 s e smooth #7f8a58 #6a8c48 h:0/0/.2 y:2.4
Vinca minor: elliptic 36x17 o e smooth #7f9a5c #37662a h:0/.3/0 y:4
Hypericum calycinum: ovate 78x36 o e smooth #8f6a4c #4f7f38 h:.05/.4/0 y:4
Cotoneaster dammeri: elliptic 25x13 a e smooth #7a6250 #3c6628 h:0/.5/0 y:4
Thymus serpyllum: elliptic 7x3 o e smooth #8f6a5a #5a8040 h:0/0/0 y:4`;
// the outline of the crown: see shape.js for the columns
export const SHAPEW=`Pinus sylvestris:.42 .62 2.6 1.7 20x9.5 | trunk=.8,fork=.35,n=20,a0=88,a1=36,airy=.62,clump=.85,wob=.3,wild=.7
Pinus strobus:.18 .22 1.15 3 24x11 | trunk=.97,n=30,a0=92,a1=48,tier=.75,rag=.34,lay=.9,clump=.5,airy=.7,dense=.75
Pinus ponderosa:.32 .34 1.3 2.8 28x9 | trunk=.96,n=34,a0=100,a1=40,tier=.5,rag=.30,clump=.75,airy=.7,dense=.7
Pinus patula:.20 .24 1.2 2.9 22x9.5 | trunk=.95,n=30,a0=84,a1=40,tier=.6,rag=.32,clump=.5,airy=.65,dense=.8
Pinus halepensis:.32 .56 2.5 2 14x11.5 | trunk=.5,fork=.6,n=18,a0=72,a1=26,clump=.75,airy=.65,wob=.35
Pinus pinaster:.42 .52 2.2 1.9 20x10.5 | trunk=.85,n=26,a0=80,a1=35,clump=.75,airy=.55
Tsuga heterophylla:.05 .14 1.36 2.7 28x9.8 | plane=0,rag=.42
Larix decidua:.10 .14 1.40 2.7 24x9.5 | plane=0,rag=.55
Cryptomeria japonica:.12 .20 1.5 3 22x7.4 | n=80,a0=90,a1=50,clump=.5
Chamaecyparis lawsoniana:.02 .18 1.5 3.2 18x5.4 | n=96,a0=72,a1=42
Juniperus communis:.0 .36 2.1 3 3.4x1.5 | full=1,a0=26,a1=8
Juniperus virginiana:.03 .30 1.8 3 11x4.6 | n=84,a0=50,a1=24
Taxus baccata:.04 .42 2.1 2.9 11x10.5 | trunk=.16,fork=.8,main=6,a0=76,a1=28,airy=.15,clump=.4
Ginkgo biloba:.18 .44 1.7 2.1 18x10.5 | trunk=.85,n=22,a0=62,a1=24,airy=.5,wob=.2
Betula papyrifera:.26 .44 1.9 2.4 17x9 | trunk=.85,n=30,a0=58,a1=26,airy=.55
Populus tremuloides:.36 .42 1.9 2.4 15x6.8 | trunk=.92,n=28,a0=62,a1=36,airy=.5
Acer saccharum:.18 .42 1.9 2.6 21x15.5 | trunk=.34,fork=.7,main=6,a0=58,a1=18,airy=.25,clump=.4
Quercus alba:.18 .48 2.4 2.7 21x24 | trunk=.24,fork=.9,main=6,a0=86,a1=28,airy=.4,clump=.55
Quercus petraea:.24 .48 2.3 2.7 24x19.5 | trunk=.42,fork=.8,main=6,a0=72,a1=24,airy=.35,clump=.55
Fagus grandifolia:.12 .42 2 2.8 21x16.5 | trunk=.4,fork=.7,main=6,a0=76,a1=22,airy=.2,lay=.5
Carpinus betulus:.12 .46 2.1 2.6 16x13.5 | trunk=.28,fork=.8,main=7,a0=66,a1=18,airy=.2
Corylus avellana:.01 .62 2.3 1.6 5x5.4 | a0=34,a1=8,airy=.35
Sorbus aucuparia:.24 .5 2.1 2.2 9x6.2 | trunk=.5,fork=.6,n=16,a0=56,a1=20,airy=.45
Crataegus monogyna:.14 .52 2.4 2.5 6.5x6.4 | trunk=.24,fork=.85,main=6,a0=74,a1=26,airy=.25,clump=.45,wob=.4
Salix alba:.18 .48 2.1 2.4 20x15.5 | trunk=.3,fork=.8,main=5,a0=56,a1=16,airy=.45
Ulmus americana:.32 .74 2.7 1.35 24x21 | trunk=.3,fork=1,main=5,a0=46,a1=14,airy=.4,lay=.4
Ulmus glabra:.2 .56 2.4 2.1 24x18.5 | trunk=.3,fork=.9,main=5,a0=62,a1=20,airy=.3
Castanea sativa:.16 .46 2.2 2.6 22x18.5 | trunk=.34,fork=.8,main=6,a0=76,a1=26,airy=.3,clump=.5
Prunus avium:.24 .46 2 2.3 15x10.5 | trunk=.8,n=24,a0=66,a1=28,airy=.4
Cornus florida:.2 .54 2.7 2.5 7x7.8 | trunk=.28,fork=.8,main=5,a0=84,a1=40,lay=.85,airy=.35
Cornus kousa:.14 .54 2.4 2.1 6x5.8 | trunk=.24,fork=.8,main=6,a0=62,a1=26,lay=.75,airy=.3
Ilex aquifolium:.05 .24 1.5 2.8 9x5.4 | trunk=.9,n=44,a0=78,a1=38,airy=.1
Sambucus nigra:.02 .56 2.4 2 5x5 | a0=44,a1=14,airy=.35
Rhododendron ponticum:.01 .46 2.2 2.6 3.6x4.4 | airy=.2
Hamamelis virginiana:.03 .62 2.4 1.7 4x4.6 | a0=52,a1=18,lay=.5
Rubus fruticosus:.0 .4 2.3 2.8 1.5x3 | a0=62,a1=26,wild=1
Rosa canina:.0 .54 2.3 2 2.4x2.8 | a0=52,a1=14,wild=1
Buddleja davidii:.01 .62 2.2 1.6 3x3.2 | a0=42,a1=10
Calluna vulgaris,Ulex europaeus,Vaccinium myrtillus,Berberis thunbergii,Spiraea japonica,Larrea tridentata,Artemisia tridentata,Atriplex nummularia:.0 .5 2.2 2.2 | full=1
Vinca minor,Hypericum calycinum,Cotoneaster dammeri,Thymus serpyllum,Juniperus horizontalis:.0 .3 2.8 3.4 | full=1,a0=80,a1=46
Cytisus scoparius,Spartium junceum:.0 .66 2.4 1.6 | full=1,a0=34,a1=6
Pistacia lentiscus,Myrtus communis:.0 .42 2.2 2.7 | airy=.1
Cupressus arizonica:.03 .22 1.5 3 13x5.6 | n=84,a0=52,a1=26
Yucca brevifolia:.32 .62 2.6 1.8 7x5.6 | trunk=.40,fork=1,main=4,eq=1,a0=62,a1=22,sub=3,lobes=26,lobe=.26,gap=1.3,dense=.075,wob=.4,skin=.9
Prosopis glandulosa:.14 .56 2.5 2.2 7x9 | trunk=.16,fork=.85,main=5,a0=70,a1=26,airy=.55,wob=.4
Parkinsonia florida:.12 .56 2.4 2.1 7x8 | trunk=.16,fork=.85,main=5,a0=64,a1=22,airy=.65,wob=.3
Tamarix aphylla:.08 .5 2.3 2.5 11x9.5 | trunk=.2,fork=.85,main=6,a0=62,a1=22,airy=.45
Balanites aegyptiaca:.26 .54 2.3 2.3 7x6.8 | trunk=.4,fork=.7,main=5,airy=.5,wob=.4,wild=1
Senegalia senegal:.24 .7 3 1.6 6x7 | trunk=.26,fork=.9,main=5,a0=70,a1=34,airy=.55,lay=.6
Boscia albitrunca:.30 .56 2.9 3.4 5.5x5.4 | trunk=.42,fork=.8,main=6,a0=78,a1=30,airy=.1,clump=.3
Ficus benghalensis:.18 .5 2.7 3 20x31 | trunk=.2,fork=.9,main=8,a0=88,a1=34,airy=.25,clump=.5
Ficus religiosa:.18 .5 2.4 2.6 22x21 | trunk=.24,fork=.9,main=7,a0=78,a1=24,airy=.35,clump=.5
Artocarpus heterophyllus:.22 .42 1.9 2.7 14x10.4 | trunk=.5,fork=.6,main=6,airy=.12,clump=.35
Artocarpus altilis:.28 .48 2.1 2.4 15x11.5 | trunk=.6,n=16,a0=66,a1=28,airy=.45,clump=.6
Tectona grandis:.36 .52 2.1 2.2 25x13.5 | trunk=.7,fork=.5,n=20,a0=62,a1=26,airy=.4,clump=.5
Azadirachta indica:.22 .5 2.4 2.5 15x14.5 | trunk=.3,fork=.9,main=6,a0=72,a1=24,airy=.25,clump=.5
Tamarindus indica:.18 .48 2.5 2.8 18x17 | trunk=.24,fork=.9,main=6,a0=78,a1=26,airy=.25,clump=.55
Bombax ceiba:.32 .52 2.4 2.1 24x18.5 | trunk=.85,n=20,a0=88,a1=52,lay=.9,airy=.6,clump=.6
Shorea leprosula:.60 .64 2.8 1.7 44x21 | trunk=.62,fork=.9,main=6,a0=66,a1=24,airy=.4,clump=.75
Dipterocarpus alatus:.62 .58 2.4 1.8 40x18 | trunk=.68,fork=.8,main=6,a0=64,a1=24,airy=.4,clump=.7
Durio zibethinus:.26 .32 1.6 2.6 25x13 | trunk=.93,n=40,a0=92,a1=50,airy=.35
Annona muricata:.14 .4 1.9 2.5 6x4.6 | trunk=.7,n=20,airy=.3
Anacardium occidentale:.08 .46 2.6 2.9 9x11.8 | trunk=.12,fork=.9,main=7,a0=88,a1=36,airy=.2,clump=.4
Coffea arabica:.01 .36 1.8 2.7 3.2x2.5 | trunk=.95,n=34,a0=88,a1=52,lay=.7
Milicia excelsa:.52 .6 2.7 1.9 36x25 | trunk=.56,fork=.9,main=6,a0=70,a1=26,airy=.35,clump=.65
Khaya senegalensis:.26 .5 2.5 2.7 24x21 | trunk=.32,fork=.9,main=6,a0=74,a1=24,airy=.2,clump=.5
Vitellaria paradoxa:.26 .5 2.3 2.5 12x10.5 | trunk=.32,fork=.85,main=6,airy=.35,clump=.7,wob=.35
Parkia biglobosa:.24 .54 2.8 2.4 15x19 | trunk=.28,fork=.9,main=6,a0=84,a1=30,airy=.4,lay=.6
Senna siamea:.2 .48 2.4 2.5 14x12.5 | trunk=.3,fork=.85,main=5,airy=.25
Moringa ovalifolia:.42 .62 2.4 1.7 6x4.6 | trunk=.46,fork=1,main=5,a0=48,a1=16,airy=.7
Rhizophora mangle:.24 .5 2.5 2.5 9x9.4 | trunk=.3,fork=.85,main=6,a0=74,airy=.25,clump=.5
Avicennia marina:.14 .52 2.5 2.4 7x8 | trunk=.18,fork=.9,main=5,a0=68,airy=.25,clump=.45,wob=.35
Bruguiera gymnorhiza:.24 .44 2 2.4 11x7.4 | trunk=.7,n=20,airy=.25,clump=.5
Casuarina equisetifolia:.2 .4 1.7 2.4 17x8.4 | trunk=.9,n=36,a0=62,a1=30,airy=.7,clump=.4
Terminalia catappa:.2 .5 2.7 2.4 14x16 | trunk=.95,n=20,a0=92,a1=66,lay=1,airy=.5
Calophyllum inophyllum:.12 .48 2.5 2.8 13x14.6 | trunk=.18,fork=.9,main=6,a0=82,a1=30,airy=.12,clump=.4
Scaevola taccada:.0 .48 2.5 2.7 2.2x3.2 | airy=.12
Coccoloba uvifera:.06 .5 2.5 2.5 6x7.4 | trunk=.1,fork=.85,main=6,airy=.3,clump=.5,wob=.35
Eucalyptus regnans:.55 .56 1.9 1.8 55x18 | trunk=.93,n=26,a0=62,a1=30,airy=.65,clump=.8
Eucalyptus pauciflora:.24 .6 2.6 1.9 10x11 | trunk=.2,fork=.9,main=5,a0=64,a1=24,airy=.6,clump=.8,wob=.45,wild=1.1
Eucalyptus tereticornis:.36 .58 2.3 1.9 26x17.5 | trunk=.5,fork=.7,main=5,a0=58,a1=22,airy=.6,clump=.8
Banksia integrifolia:.18 .5 2.2 2.3 10x8 | trunk=.34,fork=.8,main=5,airy=.45,clump=.6,wob=.35
Banksia serrata:.18 .54 2.4 2.1 7x7.4 | trunk=.24,fork=.9,main=5,airy=.5,clump=.65,wob=.5,wild=1.1
Acacia dealbata:.18 .48 2 2.3 13x9.4 | trunk=.6,n=22,a0=58,a1=24,airy=.45
Acacia baileyana:.08 .5 2.5 2.5 6x7.4 | trunk=.14,fork=.85,main=6,airy=.3,clump=.4
Brachychiton rupestris:.4 .48 2.3 2.6 12x10.4 | trunk=.44,fork=.9,main=7,a0=70,a1=24,airy=.15,clump=.4,skin=.6
Brachychiton populneus:.22 .42 1.9 2.7 11x7.6 | trunk=.5,fork=.7,main=6,airy=.12,clump=.35
Agathis australis:.42 .58 2.4 1.9 30x17 | trunk=.5,fork=1,main=8,a0=62,a1=18,airy=.4,clump=.65
Araucaria araucana:.42 .54 1.7 2.4 17x9.6 | trunk=.97,n=24,a0=98,a1=48,tier=1.0,rag=.12,airy=.85,clump=.1,dense=.75
Nothofagus cunninghamii:.2 .46 2.2 2.5 22x14.5 | trunk=.4,fork=.8,main=6,airy=.25,lay=.6,clump=.5
Lophostemon confertus:.24 .46 2.1 2.6 17x12.5 | trunk=.36,fork=.8,main=6,airy=.15,clump=.4
Podocarpus totara:.18 .44 2 2.7 18x10.4 | trunk=.6,n=26,airy=.2,clump=.45`;
// flowers: kind | size in mm | colours | how many | how far they stand out | how they are held | flat across the twig
export const FLOWERW=`Digitalis|spike|520|c265a8 e2a8d0 f4e4f0|1|1.0|up|1
Leucanthemum|daisy|46|fbfaf6 fbfaf6 f0c02a|.2|.7|up|1
Achillea|corymb|78|f6f3ea f4eee4 d8c890|.4|.62|up|1
Verbena bonariensis|corymb|42|9a62c0 b07cd0 6a3a90|.5|.8|up|1
Lupinus|spike|300|5f62c0 b49ada f0eaf4|.8|.7|up|1
Tagetes|double|62|f28a16 f6a626 d86a10|.3|.35|up|1
Centaurea|vygie|42|3f5cd0 5474e0 3a2a78|.3|.55|up|1
Echinacea|daisy|92|d678a8 dc8cb6 a8481c|.24|.7|up|1
Rudbeckia|daisy|76|f4b820 f4b820 3a2016|.28|.6|up|1
Papaver|tulip|72|d8281c dc3420 241a18|.22|.75|up|1
Dahlia|double|105|c8285a d84a78 f0c050|.18|.5|up|1
Hedychium|raceme|300|f4c83c f6d668 d8401c|.12|.35|up|1
Anthurium clarinervium|cyl|90|8f9a55 a3ad68 b8b878|3|1.1|up|0
Anthurium crystallinum|cyl|100|8f9a55 a3ad68 b8b878|3|1.1|up|0
Ananas|cyl|190|b8842c c89a3c 8a7a2c|1|.62|up|1
Cornus|bract|92|fbf7ec f6efe0 a8b060|.5|0|up|0
Sorbus|corymb|105|faf6ea faf6ea e8dca0|.3|0|up|0
Sambucus|corymb|170|faf5e2 f8f2dc e8dca0|.26|0|up|1
Tilia|corymb|60|f2ecc4 f0e8b8 e0d088|.3|0|hang|0
Castanea|spike|170|f0eac0 ece2ac e0d48c|.3|0|out|0
Hamamelis|star|30|f0c832 f0d050 8a3a2a|.5|0|out|1
Ulex|pea|38|f4c61c f6d040 e0a010|.6|0|up|1
Cytisus|pea|60|f4c61c f6d040 e0a010|.7|0|out|1
Spartium|pea|110|f4c61c f6d040 e0a010|.5|0|up|1
Cistus|hibis|78|fbf8f2 fbf8f2 6a1c34|.14|0|up|1
Myrtus|stamens|26|fbf8f0 fbf8f0 e8d8a0|.4|0|out|1
Rubus|corymb|52|f6e4ea fbf4f4 d0c8a0|.22|0|up|1
Spiraea|corymb|72|d86a98 e48cb0 f0d0dc|.5|0|up|1
Hypericum|hibis|70|f4c41c f4c830 e09a10|.16|0|up|1
Rosa canina|hibis|46|f2c4d2 f8dfe6 f0d060|.2|0|out|1
Hibiscus syriacus|hibis|92|a884cc b898d8 8a1c4a|.18|0|out|1
Paeonia|double|170|e884a8 f0a8c4 f0d060|.12|0|up|1
Leptospermum|star|17|f8f0ee f4dce2 8a3a4a|.5|0|out|0
Allamanda|trumpets|105|f6cc1c f6d438 d89a18|.2|0|up|1
Mussaenda|bract|110|c8201c d4302a f0d8a0|.3|0|up|1
Euphorbia pulcherrima|bract|215|cc1e24 d4282a e0c040|.6|0|up|1
Euphorbia characias|umbel|170|c8d060 d4dc74 6a5a2a|.6|.1|up|1
Bombax|tulip|125|d8401c e05a2a f0c0a0|.18|0|up|0
Parkinsonia|corymb|45|f4d028 f6d83c e09a18|.8|0|out|0
Senna|panicle|230|f4cc24 f6d43c c89a18|.3|0|up|1
Durio|panicle|90|f6eed8 f4e8c8 d8c088|.1|0|hang|0
Coffea|star|34|fcfaf4 fcfaf4 e8dca0|.4|0|out|0
Calophyllum|corymb|75|fcfaf2 fcfaf2 e8b830|.12|0|out|0
Scaevola|star|24|f8f6f0 f0eaf4 d8c8a0|.12|0|out|1
Codiaeum|spike|90|f2eccc eee6bc d8cc90|.06|0|out|1
Acalypha|spike|110|b04038 b84c40 8a2c28|.12|0|hang|1
Banksia integrifolia|cyl|100|e6dc9c d6ca7c b0a05c|.004|0|up|1
Banksia serrata|cyl|130|c8c4b0 b8b094 8a7a5a|.004|0|up|1
Thymus|corymb|14|c878c0 d494cc 8a4a8a|.6|0|up|1
Vinca|star|30|6a72c8 7c84d4 f0f0f8|.12|0|up|1
Erigeron|daisy|20|faf4f4 eec8d4 f0c42a|.4|.3|up|1
Larrea|star|20|f4d020 f4d020 d8a818|.2|0|out|1
Tamarix|spike|70|e8b4c4 f0c8d4 d890a8|.4|0|up|0
Yucca brevifolia|panicle|420|f2f0d8 ece8c8 d8d4a0|.35|0|up|0
Triticum|wheat|98|cfae62 d8bc78 b89850|62|1.02|up|1
Oryza|seed|210|d8bf78 ceb468 b89c58|34|1.0|up|1
Ammophila|ear|170|d8c890 cfbd84 c0ab70|18|1.05|up|1
Nassella|silk|230|dccfa8 e6dbb8 c8b888|70|.95|up|1
Panicum|seed|330|b89a74 a8866a 9a7a5c|45|1.1|up|1
Schoenoplectus|scales|48|7a5434 8f6a44 6a4628|70|1|up|1
Nymphaea alba|vygie|135|fdfcf8 fdfcf8 f0c62c|.022|.6|up|1`;
