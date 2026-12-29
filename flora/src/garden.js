// Plants that people put in gardens, streets and veld planting and that the measured records leave out.
// Sizes and leaves are of grown plants, from general botanical knowledge.
// name | common name | family | kind | height x width in m | stem in cm | how it is built
const T=`Combretum imberbe|Leadwood|Combretaceae|tree|13x15|80
Philenoptera violacea|Apple-leaf|Fabaceae|tree|12x11|55
Millettia grandis|Umzimbeet|Fabaceae|tree|10x9|38
Strychnos spinosa|Spiny monkey orange|Loganiaceae|tree|5x4.6|20
Widdringtonia nodiflora|Mountain cypress|Cupressaceae|tree|5|14
Rauvolfia caffra|Quinine tree|Apocynaceae|tree|14x12.5|58
Bridelia micrantha|Mitzeeri|Phyllanthaceae|tree|10x9.5|42
Moringa oleifera|Drumstick tree|Moringaceae|tree|8x5|26
Pterocelastrus tricuspidatus|Candlewood|Celastraceae|tree|6x5.5|28
Maurocenia frangula|Hottentot's cherry|Celastraceae|tree|3.6x3.4|14
Heeria argentea|Rockwood|Anacardiaceae|tree|3.6x4|26
Citrus sinensis|Orange|Rutaceae|tree|5x4.6|20
Ficus burtt-davyi|Veld fig|Moraceae|tree|5x6.5|30
Podocarpus elongatus|Breede River yellowwood|Podocarpaceae|tree|8x9|60
Wollemia nobilis|Wollemi pine|Araucariaceae|tree|16x5|42
Zanthoxylum capense|Small knobwood|Rutaceae|tree|6x5|22
Macaranga capensis|River macaranga|Euphorbiaceae|tree|13x9|42
Catha edulis|Bushman's tea|Celastraceae|tree|7x4|22
Galpinia transvaalica|Wild pride of India|Lythraceae|tree|6x5|24
Dracaena draco|Dragon tree|Asparagaceae|tree|5.2x6.6|85
Gardenia thunbergia|White gardenia|Rubiaceae|shrub|3.4x2.8|9
Podalyria calyptrata|Water blossom pea|Fabaceae|shrub|3.4x3|7
Barleria obtusa|Bush violet|Acanthaceae|shrub|.8x1.1|1
Scutia myrtina|Cat-thorn|Rhamnaceae|shrub|2.8x3.2|6
Putterlickia pyracantha|False spike-thorn|Celastraceae|shrub|1.8x2.1|3
Agathosma ovata|False buchu|Rutaceae|shrub|.9x1|1.4
Dicerothamnus rhinocerotis|Renosterbos|Asteraceae|shrub|1.1x1|2
Felicia filifolia|Wild aster|Asteraceae|shrub|.8x.9|1.2
Erica cerinthoides|Fire heath|Ericaceae|shrub|.55x.5|1
Philadelphus coronarius|Mock orange|Hydrangeaceae|shrub|2.4x2.2|3
Forsythia suspensa|Golden bells|Oleaceae|shrub|2.2x2.8|3
Jasminum multipartitum|Starry wild jasmine|Oleaceae|shrub|1.8x2.2|2
Trachelospermum jasminoides|Star jasmine|Apocynaceae|shrub|.55x1.4|1.2
Coleus neochilus|Lobster bush|Lamiaceae|shrub|.35x.7|.7
Pelargonium cucullatum|Hooded-leaf pelargonium|Geraniaceae|shrub|1.3x1.3|2
Dimorphotheca ecklonis|Blue-and-white daisy bush|Asteraceae|shrub|.55x.9|1
Leucadendron xanthoconus|Sickle-leaf conebush|Proteaceae|shrub|1.6x1.5|3
Protea compacta|Bot River sugarbush|Proteaceae|shrub|2.8x2|5
Protea magnifica|Queen protea|Proteaceae|shrub|1.8x2|5
Mimetes cucullatus|Common pagoda|Proteaceae|shrub|1.3x1.3|2.5
Phylica ericoides|Heath phylica|Rhamnaceae|shrub|.8x.9|1.4
Geranium incanum|Carpet geranium|Geraniaceae|shrub|.3x.7|.5
Santolina chamaecyparissus|Lavender cotton|Asteraceae|shrub|.45x.7|1
Salvia officinalis|Garden sage|Lamiaceae|shrub|.55x.7|1
Tetradenia riparia|Ginger bush|Lamiaceae|shrub|2.2x1.8|4
Elaeis guineensis|African oil palm|Arecaceae|palm|11x9.6|62|ll=5600,lw=900
Phoenix roebelenii|Pygmy date palm|Arecaceae|palm|2.4x2.2|9|ll=1250,lw=280
Howea forsteriana|Kentia palm|Arecaceae|palm|9x5.6|14|ll=3300,lw=900
Dypsis lutescens|Golden cane palm|Arecaceae|palm|5x4.4|7|ll=2100,lw=620,stems=22,lean=9,suck=.55
Trachycarpus fortunei|Windmill palm|Arecaceae|palm|7x2.8|25|ll=1500,lw=900
Livistona chinensis|Chinese fan palm|Arecaceae|palm|9x4.6|27|ll=2500,lw=1200
Raphia australis|Kosi palm|Arecaceae|palm|15x15|60|ll=9600,lw=1300
Hyphaene coriacea|Lala palm|Arecaceae|palm|4.2x4.4|19|ll=1700,lw=800,stems=5,lean=16,suck=.7,leafCol=#8c9f86
Bismarckia nobilis|Bismarck palm|Arecaceae|palm|6.5x6.6|42|ll=3400,lw=1800,leafCol=#8ea4a6
Chamaerops humilis|Mediterranean fan palm|Arecaceae|palm|1.6x2.6|14|ll=1200,lw=600,stems=9,lean=26,suck=.5
Rhapis excelsa|Lady palm|Arecaceae|palm|2.2x2|2.4|ll=1050,lw=560,stems=26,lean=8,suck=.45
Cycas circinalis|Queen sago|Cycadaceae|palm|4|22|ll=2100,lw=360
Encephalartos ferox|Tongaland cycad|Zamiaceae|palm|1.2x2.3|28|ll=1350,lw=300
Encephalartos lehmannii|Karoo cycad|Zamiaceae|palm|1.7x1.9|32|ll=1150,lw=250,leafCol=#87a199
Encephalartos transvenosus|Modjadji cycad|Zamiaceae|palm|6x4.4|44|ll=2200,lw=360
Encephalartos natalensis|Natal giant cycad|Zamiaceae|palm|3.4x4|40|ll=2100,lw=360
Encephalartos woodii|Wood's cycad|Zamiaceae|palm|5.2x5|54|ll=2300,lw=360
Encephalartos longifolius|Suurberg cycad|Zamiaceae|palm|2.9x2.9|36|ll=1600,lw=320
Encephalartos horridus|Eastern Cape blue cycad|Zamiaceae|palm|.85x1.5|26|ll=850,lw=200,leafCol=#728a94
Encephalartos friderici-guilielmi|White-haired cycad|Zamiaceae|palm|2.4x2.2|42|ll=1250,lw=260,leafCol=#6f8a70
Encephalartos villosus|Poor man's cycad|Zamiaceae|palm|1.7x3.6|26|ll=2200,lw=380
Cyathea dregei|Common tree fern|Cyatheaceae|fern|3x3.2|34
Cyathea capensis|Forest tree fern|Cyatheaceae|fern|3.2x3.1|13
Blechnum tabulare|Mountain hard fern|Blechnaceae|fern|1.25x1.7|14
Blechnum capense|Palmiet fern|Blechnaceae|fern|1.1x1.3
Blechnum australe|Southern hard fern|Blechnaceae|fern|.4x.6
Dryopteris inaequalis|Common wood fern|Dryopteridaceae|fern|.8x1.2
Dryopteris filix-mas|Male fern|Dryopteridaceae|fern|.95x1.3
Athyrium filix-femina|Lady fern|Athyriaceae|fern|.85x1.1
Matteuccia struthiopteris|Ostrich fern|Onocleaceae|fern|1.2x1.1
Osmunda regalis|Royal fern|Osmundaceae|fern|1.3x1.5
Polystichum munitum|Western sword fern|Dryopteridaceae|fern|.95x1.4
Polystichum setiferum|Soft shield fern|Dryopteridaceae|fern|.75x1.2
Nephrolepis exaltata|Boston fern|Nephrolepidaceae|fern|.6x1
Adiantum raddianum|Delta maidenhair|Pteridaceae|fern|.38x.55
Asplenium scolopendrium|Hart's tongue fern|Aspleniaceae|fern|.4x.6
Zamia furfuracea|Cardboard palm|Zamiaceae|palm|.95x1.7|12|ll=1000,lw=260
Stangeria eriopus|Natal grass cycad|Stangeriaceae|palm|.55x.9|6|ll=620,lw=230
Ravenala madagascariensis|Traveller's palm|Strelitziaceae|herb|9x7|28|ll=3800,lw=640,length=4000,ratio=.16,lnum=24,stems=1,arr=distichous,bark=ring,barkCol=#8a8672
Musa acuminata|Banana|Musaceae|rosette|4.9|40|ll=2500,lw=620,length=2750,ratio=.245,lnum=10,stems=4,shape=banana
Ensete ventricosum|Ethiopian banana|Musaceae|herb|5.2x5.6|42|ll=3000,lw=720,length=3200,ratio=.24,lnum=19,stems=1
Beaucarnea recurvata|Ponytail palm|Asparagaceae|rosette|3|72|ll=1250,lw=17,lnum=190,stems=1,shape=blade,ratio=.014,foot=1
Aloe vera|True aloe|Asphodelaceae|rosette|.62x.72||ll=540,lw=78,lnum=18,leafCol=#7f9a72
Aloe striata|Coral aloe|Asphodelaceae|rosette|.42x.8||ll=440,lw=140,lnum=20,leafCol=#b0aaa0
Aloe thraskii|Dune aloe|Asphodelaceae|rosette|3x2.2|17|ll=1300,lw=180,lnum=34
Gasteria acinacifolia|Dune gasteria|Asphodelaceae|rosette|.4x.66||ll=400,lw=84,lnum=16
Haworthiopsis attenuata|Zebra haworthia|Asphodelaceae|rosette|.13x.17||ll=100,lw=17,lnum=38
Echeveria elegans|Mexican snowball|Crassulaceae|rosette|.09x.16||ll=62,lw=31,lnum=46,leafCol=#a7bfb2
Kalanchoe thyrsiflora|Flapjack plant|Crassulaceae|rosette|.24x.44||ll=170,lw=108,lnum=14,leafCol=#9db08c
Dracaena trifasciata|Mother-in-law's tongue|Asparagaceae|rosette|.85x.42||ll=820,lw=66,lnum=17,leafCol=#6c8a5a
Agave attenuata|Fox tail agave|Asparagaceae|rosette|1.1x1.3|9|ll=650,lw=145,lnum=34,leafCol=#93aa88
Yucca filamentosa|Adam's needle|Asparagaceae|rosette|.75x1.1||ll=640,lw=32,lnum=60,low=1,stems=1
Spathiphyllum wallisii|Peace lily|Araceae|rosette|.6x.8||ll=560,lw=95,lnum=26,leafCol=#506f32,shape=paddle,ratio=.2
Leptospermum laevigatum|Coast tea tree|Myrtaceae|tree|4.2x4.8|24
Euphorbia tirucalli|Rubber hedge|Euphorbiaceae|tree|5x4|18
Nandina domestica|Heavenly bamboo|Berberidaceae|shrub|1.8x1.2|2
Crassula ovata|Jade plant|Crassulaceae|shrub|1.1x1.2|8
Pelargonium peltatum|Ivy-leaved pelargonium|Geraniaceae|shrub|.4x1.1|.8
Arctotis stoechadifolia|White arctotis|Asteraceae|shrub|.28x.9|.7
Dimorphotheca fruticosa|Rain daisy|Asteraceae|shrub|.3x1.1|.8
Salvia africana-lutea|Beach salvia|Lamiaceae|shrub|1.4x1.4|2.4
Aeonium arboreum|Tree houseleek|Crassulaceae|rosette|.75x.85|1.9|ll=105,lw=34,lnum=66,stems=12,splay=1,leafCol=#73994e
Cotyledon orbiculata|Pig's ear|Crassulaceae|rosette|.5x.6|1.5|ll=105,lw=60,lnum=14,stems=13,splay=1,leafCol=#a3b5a4
Cordyline australis|Cabbage tree|Asparagaceae|rosette|5x3.4|16|splay=1,ll=880,lw=52,lnum=95,stems=4,bark=fibre,barkCol=#8f8270
Yucca gloriosa|Spanish dagger|Asparagaceae|rosette|2.4x1.9|12|splay=1,ll=640,lw=55,lnum=80,stems=4,bark=fibre,barkCol=#85786a
Lilium candidum|Madonna lily|Liliaceae|rosette|1.2x.4|1.2|ll=150,lw=22,lnum=40,stems=3,shape=lanceolate,ratio=.15
Phragmites australis|Common reed|Poaceae|grass|2.6x1.6|1.1|splay=1,ll=480,lw=30,lnum=17,stems=52,shape=blade,ratio=.056
Arundo donax|Giant reed|Poaceae|grass|4.5x2.6|2.2|splay=1,ll=820,lw=66,lnum=26,stems=32,shape=blade,ratio=.08
Zea mays|Maize|Poaceae|grass|2.2x1.1|2.6|splay=1,ll=980,lw=104,lnum=15,stems=1,shape=blade,ratio=.105
Saccharum officinarum|Sugar cane|Poaceae|grass|3.2x2.2|3|splay=1,ll=1300,lw=56,lnum=14,stems=22,shape=blade,ratio=.04
Nymphaea nouchali|Blue water lily|Nymphaeaceae|grass|.05x1.8||ll=230,lw=210,lnum=26
Nelumbo nucifera|Sacred lotus|Nelumbonaceae|herb|1.2x1.9||ll=1100,lw=600,lnum=24
Cynodon dactylon|Couch grass, lawn|Poaceae|grass|.07x1.3||ll=60,lw=2.4,lnum=4200
Stenotaphrum secundatum|Buffalo grass, lawn|Poaceae|grass|.10x1.3||ll=80,lw=7,lnum=2400
Cenchrus clandestinus|Kikuyu, lawn|Poaceae|grass|.08x1.3||ll=75,lw=3.6,lnum=3600
Helianthus annuus|Sunflower|Asteraceae|rosette|1.9x.95|3|splay=1,ll=420,lw=300,lnum=26,stems=1,shape=heart,ratio=.78
Clivia miniata|Bush lily|Amaryllidaceae|grass|.5x.85||ll=560,lw=48
Crinum macowanii|River lily|Amaryllidaceae|grass|.8x1.3||ll=850,lw=95
Kniphofia praecox|Red-hot poker|Asphodelaceae|grass|1.1x1.4||ll=1150,lw=32
Tulbaghia violacea|Wild garlic|Amaryllidaceae|grass|.3x.38||ll=320,lw=6.5
Crocosmia aurea|Falling stars|Iridaceae|grass|.7x.5||ll=660,lw=22
Liriope muscari|Lilyturf|Asparagaceae|grass|.32x.5||ll=420,lw=11
Ophiopogon japonicus|Mondo grass|Asparagaceae|grass|.16x.32||ll=260,lw=3.5
Aristea major|Tall blue aristea|Iridaceae|grass|1.05x.9||ll=1000,lw=28
Dietes bicolor|Yellow wild iris|Iridaceae|grass|.85x1.1||ll=900,lw=9
Agapanthus africanus|Cape agapanthus|Amaryllidaceae|grass|.35x.5||ll=360,lw=17
Agapanthus inapertus|Drooping agapanthus|Amaryllidaceae|grass|.7x.8||ll=650,lw=38
Bulbine frutescens|Snake flower|Asphodelaceae|grass|.28x.5||ll=280,lw=6
Typha capensis|Bulrush|Typhaceae|grass|2.1x1.4||ll=2000,lw=20
Miscanthus sinensis|Eulalia grass|Poaceae|grass|2.3x1.7||ll=1500,lw=16
Melinis nerviglumis|Bristle-leaved red top|Poaceae|grass|.8x.6||ll=500,lw=3
Cyperus papyrus|Papyrus|Cyperaceae|fern|2.8x2.6|
Cyperus alternifolius|Umbrella sedge|Cyperaceae|fern|1.2x1.2|
Strelitzia juncea|Rush-leaved strelitzia|Strelitziaceae|fern|1.4x1.5|
Alocasia macrorrhizos|Giant taro|Araceae|herb|2.3x2.4|
Anthurium andraeanum|Flamingo flower|Araceae|herb|.5x.6|`;
export const GARDEN=T.split('\n').map(r=>{const[name,common,family,form,s,d,x]=r.split('|'),[h,w]=s.split('x').map(Number),o={name,common,family,form,eh:h,...(w?{ew:w}:{}),...(d?{ed:+d}:{}),rain:'a',...(form==='palm'?{comp:1}:{}),...(form==='fern'?{lsrc:''}:{}),...(/Widdringtonia|Wollemia|Podocarpus|Cycas|Encephalartos|Zamia|Stangeria/.test(name)?{gym:1}:{})};if(x){o.set={};for(const e of x.split(',')){const[k,v]=e.split('='),q=isNaN(+v)?v:+v;if(k==='ll'||k==='lw')o[k]=q;else o.set[k]=q}}return o});
// how the garden list is laid out for the person who picks from it
export const GROUPS_G=[['t','Trees'],['c','Conifers and yellowwoods'],['p','Palms, cycads and wild bananas'],['f','Ferns and tree ferns'],['s','Shrubs'],['b','Flowers and bulbs'],['a','Aloes, yuccas and succulents'],['g','Grasses, reeds and lawn'],['w','Water plants']];
export const groupG=o=>o.form==='fern'?'f':/^(Nymphaea|Nelumbo|Cyperus|Typha)/.test(o.name)?'w':o.form==='palm'||/^(Ravenala|Ensete)/.test(o.name)?'p':o.gym?'c':o.family==='Poaceae'?'g':/^(Asphodelaceae|Crassulaceae)$/.test(o.family)&&!/^(Kniphofia|Bulbine)/.test(o.name)||/^(Agave|Yucca|Beaucarnea|Cordyline|Dracaena|Euphorbia)/.test(o.name)?'a':o.form==='tree'?'t':o.form==='shrub'?'s':'b';
// well-known plants that were in the records already, shown on the same page
const MORE=`t:Schinus molle,Ceratonia siliqua,Erythrina caffra,Schotia brachypetala,Kigelia africana,Ziziphus mucronata,Calodendrum capense,Spathodea campanulata,Ceiba speciosa,Brachychiton acerifolius=Illawarra flame tree,Ficus elastica,Metrosideros excelsa,Corymbia ficifolia,Cinnamomum camphora,Lagerstroemia indica,Citrus limon,Aesculus hippocastanum
c:Araucaria heterophylla,Araucaria cunninghamii,Cedrus deodara=Himalayan cedar,Cedrus atlantica,Cupressus macrocarpa,Pinus radiata,Taxodium distichum,Sequoia sempervirens,Picea abies,Abies alba,Thuja occidentalis=White cedar
p:Syagrus romanzoffiana,Phoenix dactylifera,Livistona australis,Butia capitata
f:Dicksonia antarctica=Soft tree fern,Cyathea australis=Rough tree fern,Rumohra adiantiformis=Seven weeks fern,Nephrolepis cordifolia=Sword fern,Pteridium aquilinum=Bracken,Adiantum capillus-veneris=Maidenhair fern,Asplenium australasicum=Bird's nest fern,Asplenium bulbiferum=Mother fern,Cyrtomium falcatum=Holly fern,Todea barbara=King fern,Phlebodium aureum=Golden polypody,Davallia solida=Hare's foot fern,Pellaea rotundifolia=Button fern
s:Metalasia muricata=Blombos,Eriocephalus africanus=Wild rosemary,Coleonema pulchellum=Confetti bush,Leonotis leonurus,Salvia leucantha=Mexican bush sage,Felicia amelloides,Polygala myrtifolia,Osteospermum moniliferum,Hibiscus rosa-sinensis=Garden hibiscus,Tarchonanthus camphoratus,Searsia crenata,Helichrysum petiolare,Leucadendron argenteum,Leucadendron salignum,Protea repens
b:Watsonia borbonica=Cape watsonia,Chasmanthe floribunda=Cobra lily,Hemerocallis fulva=Day lily,Canna indica=Canna,Iris germanica=Bearded iris
a:Opuntia ficus-indica=Prickly pear,Aloe marlothii,Aloe maculata=Soap aloe
g:Eragrostis curvula,Cortaderia selloana,Elegia capensis=Horsetail restio,Thamnochortus insignis=Thatching reed,Bambusa balcooa=Clumping bamboo,Phyllostachys aurea=Golden bamboo`;
export const SHOW=[...GARDEN.map(o=>[o.name,groupG(o)]),...MORE.split('\n').flatMap(l=>l.slice(2).split(',').map(n=>[n.split('=')[0],l[0],n.split('=')[1]]))];
// palms and cycads: see rain.js for the columns
export const PALMG=`Elaeis guineensis|-38 82 1.05 .02 .1 .05 -.05 42|240 .15 .05||boots #4f453a
Phoenix roebelenii|-38 74 1.3 0 .05 0 0 44|90 .17 .05||boots #6b5a48
Howea forsteriana|-30 72 1.35 .02 .05 0 -.5 20|140 .22 .07||ring #7f8a68
Dypsis lutescens|2 78 1.2 .02 .1 0 -.25 8|96 .22 .055|.7 #b3a54c|ring #8f9a58
Trachycarpus fortunei|-46 82 .5 .01 .02 .14 0 40|44 .5 .052||fibre #5a4636
Livistona chinensis|-55 78 .9 0 .05 .08 0 48|58 .5 .06||ring #84796a
Raphia australis|38 88 .75 .01 .06 0 .1 19|280 .14 .035||boots #5a4a3a
Hyphaene coriacea|-48 80 .8 0 .05 .1 0 26|46 .5 .055||boots #6b5c4a
Bismarckia nobilis|-42 84 .22 0 .05 .02 0 32|54 .5 .10||ring #8a8074
Chamaerops humilis|-38 84 .4 0 .05 .1 0 26|30 .5 .05||fibre #6b5844
Rhapis excelsa|2 78 .25 0 0 0 0 10|9 .5 .055||fibre #5f5040
Cycas circinalis|-22 78 .85 .03 0 0 0 44|150 .14 .04||boots #5b4e3f
Encephalartos ferox|4 80 .6 0 0 0 .12 36|58 .14 .36 elliptic||boots #5b4e3f
Encephalartos lehmannii|20 82 .4 0 0 0 .4 54|60 .15 .13||boots #6b5c4a
Encephalartos transvenosus|-16 80 .7 .01 0 .015 .15 64|150 .11 .15||boots #5b4e3f
Encephalartos natalensis|-4 80 .6 .02 0 .02 .15 60|140 .11 .16||boots #5b4e3f
Encephalartos woodii|-24 80 .95 0 .05 .03 .05 64|140 .11 .20||boots #5b4e3f
Encephalartos longifolius|-4 80 .55 .02 0 .05 .3 56|120 .12 .14||boots #6b5c4a
Encephalartos horridus|10 80 .75 0 0 0 .35 38|46 .13 .30 elliptic||boots #6b5c4a
Encephalartos friderici-guilielmi|-2 82 .5 0 0 .02 .35 84|190 .10 .055||fibre #5b5046
Encephalartos villosus|12 82 .75 0 0 0 .1 24|130 .11 .13||boots #5b4e3f
Zamia furfuracea|4 78 .7 0 0 0 .1 32|28 .20 .44 elliptic||boots #6b5c4a
Stangeria eriopus|16 80 .9 .02 0 0 0 9|18 .30 .26 elliptic||boots #5b4e3f`;
export const BOOKG=`Rosmarinus officinalis: needle 25x2.7 o e fibre #857763 #66805f h:0/0/.1 y:7
Salvia rosmarinus: needle 25x2.7 o e fibre #857763 #66805f h:0/0/.1 y:7
Lavandula angustifolia: needle 40x4 o e fibre #857a6a #8b9c80 h:0/0/.3 y:6
Lavandula stoechas: needle 24x3 o e fibre #857a6a #8d9d84 h:0/0/.3 y:6
Lavandula dentata: needle 30x4.6 o e fibre #857a6a #87997c h:0/0/.3 y:6
Westringia fruticosa: needle 21x2.4 w e smooth #857a6a #7f9080 h:0/0/.1 y:7
Wollemia nobilis: lanceolate 62x7 a e scale #5f4a3c #5a7b35 h:.15/.9/0 y:7
Araucaria heterophylla: needle 12x1.7 s e ring #7b7369 #4b6730 h:.05/.4/.5 y:10
Thuja occidentalis: needle 15x2.6 o e fibre #805f49 #5d7c37 h:.1/.4/0 y:9
Thuja plicata: needle 17x2.8 o e fibre #7f5a45 #516f33 h:.3/.4/0 y:9
Euphorbia tirucalli: needle 120x5.4 w e smooth #75814e #7d9c52 h:0/0/.8 y:12
Nandina domestica: pinnate 300x190 s e fibre #7d705c #5a7939 h:.3/.1/.4 y:4 p4:62x20:elliptic:t
Crassula ovata: spoon 44x27 o e smooth #a89a7c #5c9a5a h:0/0/.7 y:4
Psoralea pinnata: needle 38x1.5 s e smooth #6f604c #5d7e3d h:.25/0/.3 y:4.6
Arctotis stoechadifolia: obovate 95x32 s e smooth #8f957c #72876f h:0/0/.6 y:3
Pelargonium peltatum: round 42x48 s e smooth #8f8a68 #698d4b h:.2/0/.2 y:3
Dracaena draco: lanceolate 480x34 s e smooth #a59c8e #7f9a72 h:0/0/1 y:11
Combretum imberbe: elliptic 55x24 o s blocks #a8a39a #879580 h:.2/.1/.3 y:2.6
Philenoptera violacea: pinnate 240x190 s s peel #a59c8c #7f9468 h:.2/.1/.4 y:2.8 p2:110x60:ovate:t
Millettia grandis: pinnate 230x150 s s smooth #8a7f70 #577834 h:.4/.1/.3 y:4 p6:75x24:lanceolate:t
Strychnos spinosa: elliptic 60x42 o s scale #8f8370 #618341 h:.15/0/.3 y:3
Rauvolfia caffra: lanceolate 240x55 w e blocks #b0a68f #638738 h:.4/0/.8 y:4.4
Bridelia micrantha: elliptic 120x55 s s scale #7d7264 #5b7d37 h:.25/.6/.2 y:4.4
Moringa oleifera: bipinnate 420x300 s s smooth #b5ab98 #739952 h:.35/.1/.6 y:2.4 b6x8:17x11
Pterocelastrus tricuspidatus: obovate 55x32 s e smooth #857b6c #53722f h:.1/0/.4 y:5
Maurocenia frangula: round 62x54 o e smooth #7a7164 #4b682c h:.05/0/.3 y:6.4
Heeria argentea: elliptic 78x40 s e scale #8b8274 #587648 h:.1/0/.5 y:5.6
Citrus sinensis: elliptic 105x55 s e smooth #7d7568 #517130 h:.25/0/.3 y:5.4
Ficus burtt-davyi: elliptic 62x30 s e smooth #a59f92 #567734 h:.15/0/.4 y:4.4
Zanthoxylum capense: pinnate 110x60 s s smooth #8f8779 #5f8239 h:.15/0/.6 y:3.4 p5:32x15:elliptic:t
Macaranga capensis: heart 240x190 s e smooth #9a917f #64883f h:.5/0/.8 y:3.2
Catha edulis: elliptic 80x36 o e blocks #8f867a #5a7b39 h:.5/0/.2 y:4.4
Galpinia transvaalica: elliptic 60x34 o e peel #a39788 #597a34 h:.15/.1/.2 y:4.8
Gardenia thunbergia: elliptic 125x60 w e smooth #a8a294 #567732 h:.1/0/.9 y:3
Podalyria calyptrata: elliptic 42x20 s e smooth #857b6a #7f9a74 h:.05/0/.2 y:4
Barleria obtusa: elliptic 48x25 o e smooth #7f7a58 #648843 h:.1/0/.1 y:3.4
Scutia myrtina: elliptic 38x24 o e scale #7a7062 #53732f h:.05/0/.2 y:4.4
Putterlickia pyracantha: obovate 40x18 s e smooth #857c6c #597a37 h:.05/0/.5 y:3.8
Agathosma ovata: ovate 13x8 o e smooth #857b6a #658841 h:0/0/.1 y:4
Dicerothamnus rhinocerotis: needle 6x1.2 s e fibre #7f7566 #8c9a80 h:0/0/.2 y:3.6
Felicia filifolia: needle 16x1.2 s e smooth #857b6a #6a8e4a h:0/0/.4 y:3
Erica cerinthoides: needle 13x1.6 w e smooth #7f7262 #638545 h:0/0/.1 y:3.4
Philadelphus coronarius: ovate 75x40 o d peel #a08a70 #64883d h:.2/0/.1 y:3.6
Forsythia suspensa: ovate 80x42 o d smooth #a89a6c #668a3f h:.2/0/.1 y:3
Jasminum multipartitum: ovate 34x20 o e smooth #7f8a58 #55752f h:.1/0/.1 y:4
Trachelospermum jasminoides: elliptic 60x28 o e smooth #7a6a56 #4d6c2c h:.1/0/.1 y:5
Coleus neochilus: ovate 34x24 o e smooth #8a9a6c #84a06c h:0/0/.3 y:4
Pelargonium cucullatum: round 65x72 s e smooth #8f8a68 #73995a h:.15/0/.4 y:3.4
Dimorphotheca ecklonis: obovate 62x22 s e smooth #8a8f68 #668949 h:0/0/.4 y:3.4
Leucadendron xanthoconus: lanceolate 58x7 s e smooth #857b6a #7d9a58 h:0/0/.2 y:3.8
Protea compacta: elliptic 105x42 s e smooth #857b6a #7a9868 h:0/0/.2 y:3
Protea magnifica: elliptic 150x55 s e smooth #857b6a #86a07c h:0/0/.3 y:3
Mimetes cucullatus: elliptic 42x15 s e smooth #857b6a #6b8f4e h:0/0/.2 y:4
Phylica ericoides: needle 8x1.6 s e smooth #7f7566 #6d8a56 h:0/0/.1 y:4
Geranium incanum: palmate 48x52 o e smooth #8a8f68 #7a9a62 h:.1/0/.2 y:3 f7:26x2.6:lanceolate
Santolina chamaecyparissus: needle 24x2.6 s e smooth #a5a590 #a3ae9a h:0/0/.3 y:4
Salvia officinalis: elliptic 62x22 o e smooth #9a9580 #8fa384 h:.05/0/.2 y:3.6
Tetradenia riparia: round 62x58 o s smooth #a59b86 #7a9a62 h:.2/0/.6 y:2.4`;
export const SHAPEG=`Combretum imberbe:.20 .50 2.5 2.7 13x15 | trunk=.30,fork=.85,main=5,a0=72,a1=28,airy=.5,clump=.6
Philenoptera violacea:.24 .50 2.4 2.6 12x11.5 | trunk=.34,fork=.8,main=5,a0=68,a1=26,airy=.6,clump=.65
Millettia grandis:.24 .50 2.5 2.6 10x9.5 | trunk=.30,fork=.9,main=5,a0=68,a1=24,airy=.3,clump=.45
Strychnos spinosa:.22 .52 2.3 2.4 5x4.8 | trunk=.34,fork=.7,main=5,airy=.55,clump=.5
Rauvolfia caffra:.24 .50 2.4 2.7 14x12.5 | trunk=.36,fork=.9,main=5,a0=68,a1=26,airy=.25,clump=.5
Bridelia micrantha:.22 .50 2.4 2.7 10x10 | trunk=.34,fork=.9,main=5,a0=74,a1=28,lay=.6,airy=.25
Moringa oleifera:.32 .50 2 2.3 8x5.2 | trunk=.5,fork=.7,main=4,a0=50,a1=20,airy=.85,dense=.35
Pterocelastrus tricuspidatus:.05 .48 2.4 2.7 5x5.6 | trunk=.12,fork=.8,main=6,airy=.1,clump=.35
Maurocenia frangula:.02 .46 2.3 2.8 3.4x3.8 | trunk=.07,main=7,airy=.05
Heeria argentea:.04 .48 2.4 2.7 3.6x4 | trunk=.09,fork=.8,main=7,a0=74,airy=.14,clump=.4
Citrus sinensis:.12 .48 2.3 2.8 5x4.8 | trunk=.24,fork=.9,main=5,airy=.08
Ficus burtt-davyi:.10 .50 2.6 2.8 5x7 | trunk=.12,fork=.95,main=7,a0=80,airy=.18
Podocarpus elongatus:.10 .48 2.3 2.8 8x9.5 | trunk=.14,fork=.95,main=7,a0=72,airy=.25,clump=.45
Zanthoxylum capense:.24 .48 2.2 2.6 6x5.2 | trunk=.5,airy=.4
Macaranga capensis:.32 .50 2.3 2.7 13x9.5 | trunk=.5,fork=.9,main=5,a0=66,airy=.35,clump=.55
Catha edulis:.20 .42 1.9 2.5 7x4.2 | trunk=.8,airy=.4
Galpinia transvaalica:.16 .48 2.3 2.7 6x5.4 | trunk=.24,fork=.9,main=5,airy=.2
Acacia saligna:.05 .50 2.4 2.6 5x5.6 | trunk=.14,fork=.7,main=6,a0=66,a1=28,airy=.42,clump=.5
Acacia cyclops:.01 .40 2.5 2.6 3.6x5.2 | trunk=.05,fork=.9,main=7,a0=82,a1=36,airy=.14,clump=.4
Acacia longifolia:.03 .46 2.4 2.6 4.6x5 | trunk=.09,fork=.8,main=6,a0=72,a1=30,airy=.25,clump=.45
Leptospermum laevigatum:.06 .52 2.6 2.4 4.2x5 | trunk=.12,fork=.8,main=6,a0=72,a1=32,airy=.35,clump=.55,wob=.3
Euphorbia tirucalli:.12 .55 2.4 2.2 5x4.4 | trunk=.2,fork=.8,main=6,a0=52,a1=20,airy=.5,clump=.5
Nandina domestica:.04 .62 2.4 1.9 | a0=30,a1=10
Kigelia africana:.20 .50 2.6 2.8 10x14 | trunk=.26,fork=.85,main=6,a0=80,a1=32,airy=.4,clump=.7
Schotia brachypetala:.12 .50 2.4 2.8 9x11.5 | trunk=.18,fork=.85,main=6,a0=78,a1=30,airy=.25,clump=.5
Ceiba speciosa:.24 .50 2.5 2.8 13x14.5 | trunk=.32,fork=.9,main=6,a0=76,a1=30,airy=.45,clump=.6
Brachychiton acerifolius:.20 .42 1.9 2.6 14x8 | trunk=.9,airy=.22,clump=.5
Ziziphus mucronata:.10 .50 2.5 2.7 6.5x8.4 | trunk=.18,fork=.85,main=6,a0=78,a1=30,airy=.36,clump=.5
Picea:.03 .10 1.25 2.7 22x8.6 | plane=0,rag=.25
Picea pungens:.02 .08 1.2 2.8 14x6.4 | plane=0,rag=.2
Picea abies:.02 .12 1.36 2.6 21x9.6 | plane=0,rag=.24
Abies:.03 .10 1.25 2.8 | plane=0,rag=.28
Abies alba,Abies nordmanniana:.02 .12 1.34 2.7 22x8.6 | plane=0,rag=.3
Pseudotsuga,Pseudotsuga menziesii:.05 .12 1.3 2.7 26x10 | plane=0,rag=.5
Cedrus deodara:.05 .12 1.34 2.8 20x12 | n=105,plane=0,rag=.42,g0=96,g1=78,g2=34
Cedrus atlantica:.07 .16 1.5 2.9 18x11.5 | n=74,rag=.5,spire=.5
Taxodium distichum,Metasequoia glyptostroboides,Taxodium,Metasequoia:.07 .14 1.38 2.8 20x8.4 | n=125,plane=0,rag=.42
Sequoia sempervirens,Sequoiadendron giganteum,Sequoia,Sequoiadendron:.08 .14 1.45 2.8 28x10.5 | n=84,plane=0,rag=.5
Araucaria heterophylla:.04 .14 1.36 2.8 22x10 | dense=1.2,tier=1.3,rag=.08
Araucaria cunninghamii:.10 .3 1.7 2.4 24x10 | plane=0,rag=.5,n=6
Wollemia nobilis:.03 .14 1.4 2.9 16x5 | rag=.3
Thuja occidentalis,Thuja:.01 .16 1.45 3 9x3.8
Thuja plicata:.02 .14 1.4 2.9 18x7.5
Widdringtonia nodiflora:.02 .26 1.5 3.2 5x1.8
Dracaena draco:.44 .34 2.5 5 5.2x6.6 | trunk=.30,n=9,a0=60,a1=26,sub=5,lobes=80,lobe=.2,dense=.2,wob=.12,gap=1`;
// flower heads: see flower.js for the columns
export const FLOWG=`Salvia africana-lutea|claw|34|b87830 a8602a 8a4a20|.18|0|out|1
Chasmanthe|claw|300|e8641c f08a34 e8a83c|7|1.25|up|1
Lilium|lily|190|f6f4ea c9d0a0 d8d68a|1|.2|up|1
Nymphaea|vygie|120|7f92dc a8b8ec f4d84c|.022|.6|up|1
Nelumbo|tulip|190|f0b8c8 f8dce4 f0d060|3|1.1|up|1
Phragmites|plume|240|a88a6a c0a888 a88a6a|1|.2|up|1
Helianthus annuus|daisy|400|f4b81c f0a81c 3f2412|1|.24|out|1
Zea mays|seed|340|c8b080 a89060 c8b080|1|.26|up|1
Arundo donax|plume|520|cbbf9c e2d8ba cbbf9c|1|.16|up|1
Psoralea|pea|15|6a78c8 8a98dc f0f0f8|.30|0|out|1
Erica cerinthoides|bells|60|e0481e e8602e f0b090|.35|0|up|1
Dimorphotheca|daisy|62|faf8f6 faf8f6 4a5a9c|.14|.10|up|1
Mimetes|bract|85|c8502e d87a48 e8d0b0|.35|0|up|1
Philadelphus|star|38|fbfaf4 fbfaf4 efd460|.4|0|out|1
Forsythia|star|32|f4cc2c f4cc2c e0a820|.7|0|out|0
Podalyria|pea|30|e08ab8 eab0cc f6e8ee|.35|0|out|1
Barleria obtusa|trumpets|34|8a6ac8 a088d8 f0ecf8|.25|0|up|1
Gardenia thunbergia|star|90|fbf9f0 fbf9f0 efe8c0|.12|0|out|1
Geranium incanum|hibis|28|b86ab0 c888c0 f0e0ee|.18|.06|up|1
Santolina|puff|16|f0c428 f0c428 e0a820|.25|.14|up|1
Coleus neochilus|spike|90|8a6ac0 a48cd0 6a4a9c|.3|.12|up|1
Tetradenia|panicle|200|d8c8e0 e8dcec c8b0d4|.4|0|up|0
Phylica|corymb|9|f2ecdc f2ecdc d8c8a0|.34|0|up|1
Protea magnifica|protea|150|e8a898 f4e4dc 4a2a2a|.10|0|up|1
Moringa|panicle|130|f6f0dc f6f0dc e8d890|.2|0|hang|0
Millettia|spike|180|9a5a9c b47ab4 5a2a5c|.25|0|up|0
Philenoptera|panicle|160|a888c8 c0a8d8 f0e8f4|.4|0|up|0
Tulbaghia|umbel|60|c08ac8 d0a4d8 e8d0ec|16|1.6|up|1
Crocosmia|trumpets|85|f0821c f49a30 f0c040|7|1.1|up|1
Liriope|spike|110|8a6ab4 a488c8 8a6ab4|9|1|up|1
Ophiopogon|spike|20|f0ecf4 f0ecf4 f0ecf4|0|1|up|0
Dietes bicolor|iris|58|f3e9b0 f3e9b0 5a3a20|14|1.05|up|1
Agapanthus inapertus|umbel|130|4a48a8 6462c0 a8a8e0|7|1.9|up|1
Aristea|spike|300|3a52b8 5068c8 f0d048|5|1.2|up|1
Bulbine|raceme|90|f0c428 f0d048 f0e070|10|1.5|up|1
Melinis|seed|130|c8707c d898a0 c8707c|40|1.1|up|1
Spathiphyllum|flag|120|fafaf4 fafaf4 e8e4b8|6|1.15|up|1
Anthurium|flag|120|d42820 d42820 f0d060|5|1|up|1
Gasteria|raceme|260|e08878 e8a898 a8c078|2|1.6|up|1
Haworthiopsis|raceme|120|e8e0dc e8e0dc c8a898|0|1|up|0
Echeveria|raceme|90|e8887c f0b060 e8887c|2|1.8|up|1
Kalanchoe thyrsiflora|panicle|260|f0e8a0 f0e8a0 e8d870|0|1|up|0
Aloe vera|raceme|200|f0c030 f0d060 f0c030|1|1.3|up|1
Aloe striata|corymb|115|e8603c f08a68 f0c080|2|1.6|up|1
Aloe thraskii|raceme|300|f0b020 f0c840 e87820|2|.6|up|1
Strelitzia juncea|crane|200|ef7a1a 2c3fa8 ef7a1a|4|.95|up|1
Dracaena|panicle|400|f4efe0 f0e8d0 e8e0c0|0|1|up|0
Beaucarnea|panicle|500|f4efe0 f0e8d0 e8e0c0|0|1|up|0
Cyperus papyrus|seed|100|a8783a c89a58 a8783a|0|1|up|0
Cyperus prolifer|seed|100|a8783a c89a58 a8783a|0|1|up|0
Cyperus alternifolius|seed|100|a8783a c89a58 a8783a|0|1|up|0
Cyperus involucratus|seed|100|a8783a c89a58 a8783a|0|1|up|0
Cyperus textilis|seed|100|a8783a c89a58 a8783a|0|1|up|0
Cyperus vaginatus|seed|100|a8783a c89a58 a8783a|0|1|up|0`;
export const GARDENS=GARDEN.map(o=>o.name);
