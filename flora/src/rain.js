import{PALMG}from'./garden.js';
// The rainforest of the Amazon, from the giants above the canopy down to the forest floor.
// Heights, crowns and leaves are of grown plants, from general botanical knowledge and forest surveys; the outlines are of trees as they stand in or at the edge of the forest.
// layer | name | common name | family | kind | height x width in m | stem in cm | how it is built
export const LAYERS_R=[['g','Giants above the canopy'],['c','Canopy trees'],['m','Under the canopy'],['p','Palms'],['f','Forest floor']];
const T=`g|Ceiba pentandra|Kapok tree|Malvaceae|tree|45x40|230
g|Dinizia excelsa|Red angelim|Fabaceae|tree|60x34|210
g|Bertholletia excelsa|Brazil nut tree|Lecythidaceae|tree|45x30|170
g|Hura crepitans|Sandbox tree|Euphorbiaceae|tree|32x26|130
g|Cedrelinga cateniformis|Tornillo|Fabaceae|tree|44x38|150
g|Swietenia macrophylla|Big-leaf mahogany|Meliaceae|tree|36x22|125
g|Parkia pendula|Umbrella parkia|Fabaceae|tree|36x42|125
g|Dipteryx odorata|Tonka bean tree|Fabaceae|tree|32x25|95
g|Couratari guianensis|Tauari|Lecythidaceae|tree|46x30|170
g|Hymenaea courbaril|Jatoba|Fabaceae|tree|32x32|130
g|Caryocar villosum|Piquia|Caryocaraceae|tree|38x38|190
g|Goupia glabra|Cupiuba|Goupiaceae|tree|38x28|120
g|Manilkara bidentata|Balata|Sapotaceae|tree|36x27|115
c|Hevea brasiliensis|Rubber tree|Euphorbiaceae|tree|27x16|62
c|Carapa guianensis|Andiroba|Meliaceae|tree|27x17|80
c|Virola surinamensis|Ucuuba|Myristicaceae|tree|30x21|75
c|Eschweilera coriacea|Mata-mata|Lecythidaceae|tree|26x17|65
c|Cedrela odorata|Spanish cedar|Meliaceae|tree|29x23|110
c|Handroanthus serratifolius|Yellow ipe|Bignoniaceae|tree|22x18|80
c|Couroupita guianensis|Cannonball tree|Lecythidaceae|tree|22x14|75
c|Ficus insipida|Giant fig|Moraceae|tree|28x33|160
c|Spondias mombin|Yellow mombin|Anacardiaceae|tree|19x18|75
c|Ochroma pyramidale|Balsa|Malvaceae|tree|20x18|60
c|Schizolobium parahyba|Parica|Fabaceae|tree|28x19|75
c|Minquartia guianensis|Acariquara|Coulaceae|tree|24x14|65|lumps=2
c|Samanea saman|Rain tree|Fabaceae|tree|20x34|160
c|Enterolobium cyclocarpum|Elephant ear tree|Fabaceae|tree|25x36|190
c|Calycophyllum spruceanum|Mulateiro|Rubiaceae|tree|27x14|60
c|Triplaris americana|Ant tree|Polygonaceae|tree|18x6|32
m|Cecropia peltata|Trumpet tree|Urticaceae|tree|12x10|28
m|Cecropia sciadophylla|Giant-leaved cecropia|Urticaceae|tree|17x13|36
m|Pourouma cecropiifolia|Amazon grape|Urticaceae|tree|12x11|30
m|Inga edulis|Ice-cream bean|Fabaceae|tree|13x16|45
m|Theobroma cacao|Cacao|Malvaceae|tree|5.5x6|18
m|Theobroma grandiflorum|Cupuacu|Malvaceae|tree|8x7|22
m|Genipa americana|Genipap|Rubiaceae|tree|14x8|38
m|Bixa orellana|Annatto|Bixaceae|shrub|4.5x3.8|12
m|Brownea grandiceps|Rose of Venezuela|Fabaceae|tree|7x7|24
m|Miconia calvescens|Velvet tree|Melastomataceae|tree|7x5.5|14
m|Warszewiczia coccinea|Chaconia|Rubiaceae|tree|6x5.5|15
m|Pouteria caimito|Abiu|Sapotaceae|tree|9.5x8.5|32
p|Euterpe oleracea|Acai palm|Arecaceae|palm|14x6.4|13
p|Euterpe precatoria|Forest acai|Arecaceae|palm|18x7.4|18
p|Oenocarpus bataua|Pataua palm|Arecaceae|palm|17x13|26
p|Socratea exorrhiza|Walking palm|Arecaceae|palm|15x6.4|15
p|Iriartea deltoidea|Stilt palm|Arecaceae|palm|22x9.6|30
p|Mauritia flexuosa|Moriche palm|Arecaceae|palm|20x9|46
p|Astrocaryum chambira|Chambira palm|Arecaceae|palm|18x11|34
p|Astrocaryum murumuru|Murumuru palm|Arecaceae|palm|8.5x10.5|22
p|Attalea speciosa|Babassu palm|Arecaceae|palm|16x12|38
p|Attalea maripa|Inaja palm|Arecaceae|palm|16x11|30
p|Bactris gasipaes|Peach palm|Arecaceae|palm|13x7|17
p|Phytelephas macrocarpa|Ivory palm|Arecaceae|palm|5.5x9|24
p|Manicaria saccifera|Sleeve palm|Arecaceae|palm|7x8|20
p|Geonoma maxima|Forest thatch palm|Arecaceae|palm|3.6x2.6|3.5
p|Chamaedorea pinnatifrons|Forest parlour palm|Arecaceae|palm|2.4x1.3|1.8
p|Lepidocaryum tenue|Irapay palm|Arecaceae|palm|2.6x1.8|2.6
p|Cyathea microdonta|Spiny tree fern|Cyatheaceae|fern|4.5x3.8|10
f|Palicourea tomentosa|Hot lips|Rubiaceae|shrub|1.6x1.3|2
f|Palicourea guianensis|Showy cappel|Rubiaceae|shrub|3.2x2.4|5
f|Piper aduncum|Spiked pepper|Piperaceae|shrub|4x3.8|6
f|Clidemia hirta|Soapbush|Melastomataceae|shrub|1.5x1.5|2
f|Paullinia cupana|Guarana|Sapindaceae|shrub|2.6x2.8|4
f|Heliconia rostrata|Hanging lobster claw|Heliconiaceae|herb|3x2||ll=2300,lw=520,length=2700,ratio=.165,lnum=7,stems=5,splay=.42
f|Heliconia bihai|Lobster claw|Heliconiaceae|herb|3.2x2.6||ll=2500,lw=600,length=2900,ratio=.18,lnum=7,stems=5,splay=.45
f|Heliconia psittacorum|Parrot heliconia|Heliconiaceae|herb|1.3x1||ll=1000,lw=170,length=1200,ratio=.12,lnum=6,stems=9,splay=.35
f|Calathea lutea|Cigar plant|Marantaceae|herb|3x2.4||ll=2600,lw=760,length=2750,ratio=.26,lnum=9,stems=4,splay=.42
f|Calathea crotalifera|Rattlesnake plant|Marantaceae|herb|2.2x1.9||ll=1900,lw=430,length=2050,ratio=.19,lnum=9,stems=4,splay=.45
f|Phenakospermum guyannense|Big palulu|Strelitziaceae|herb|8x7.5|20|ll=3600,lw=620,length=3700,ratio=.15,lnum=10,stems=4,bark=ring,barkCol=#8c8c74
f|Costus scaber|Spiral ginger|Costaceae|herb|1.7x1||ll=210,lw=72,lnum=17,stems=9
f|Renealmia alpinia|Mardi Gras ginger|Zingiberaceae|herb|3x1.9||ll=620,lw=105,lnum=20,stems=7
f|Dieffenbachia seguine|Dumb cane|Araceae|herb|1.4x1.1||ll=340,lw=165,lnum=10,stems=6
f|Montrichardia arborescens|Moko moko|Araceae|herb|3.4x1.2||ll=430,lw=300,length=900,ratio=.72,lnum=8,stems=16,along=.24,shape=arrow
f|Philodendron giganteum|Giant philodendron|Araceae|herb|1.7x2.2|
f|Thaumatophyllum bipinnatifidum|Tree philodendron|Araceae|herb|2.2x3|
f|Monstera deliciosa|Swiss cheese plant|Araceae|herb|1.8x2.4|
f|Caladium bicolor|Angel wings|Araceae|herb|.6x.65|
f|Xanthosoma sagittifolium|Arrowleaf elephant ear|Araceae|herb|1.8x1.9|
f|Carludovica palmata|Panama hat plant|Cyclanthaceae|palm|2.4x2.6|3
f|Zamia ulei|Amazon zamia|Zamiaceae|palm|1.5x2|5
f|Aechmea chantinii|Amazon zebra plant|Bromeliaceae|herb|.7x.9||ll=560,lw=70,length=620,ratio=.12,lnum=20,leafCol=#6f8463
f|Guzmania lingulata|Scarlet star|Bromeliaceae|herb|.38x.55||ll=330,lw=32,length=360,ratio=.095,lnum=30,leafCol=#698d3d
f|Asplenium serratum|Wild bird's-nest fern|Aspleniaceae|herb|.8x1.2||ll=880,lw=95,length=900,ratio=.12,lnum=22,leafCol=#6f9342
f|Adiantum latifolium|Broadleaf maidenhair|Pteridaceae|fern|.55x.6|
f|Guadua angustifolia|Giant thorny bamboo|Poaceae|grass|18x11|
f|Gynerium sagittatum|Wild cane|Poaceae|herb|6x3.4||ll=1700,lw=74,lnum=26,stems=40,along=.40,barkCol=#a39a5c,shape=blade,ratio=.045,length=1600`;
const LF=n=>/Oenocarpus|Attalea|Manicaria|Phytelephas/.test(n)?700:/Astrocaryum/.test(n)?640:/Mauritia/.test(n)?760:/Carludovica/.test(n)?1000:/Zamia/.test(n)?640:560;
export const RAIN=T.split('\n').map(r=>{const[layer,name,common,family,form,s,d,x]=r.split('|'),[h,w]=s.split('x').map(Number),o={layer,name,common,family,form,eh:h,ew:w,...(d?{ed:+d}:{}),rain:layer,...(form==='palm'?{ll:Math.round(w*LF(name)),lw:Math.round(w*LF(name)*.17),comp:1}:{}),...(form==='fern'?{lsrc:''}:{})};
  if(x){o.set={};for(const e of x.split(',')){const[k,v]=e.split('='),q=isNaN(+v)?v:+v;if(k==='ll'||k==='lw')o[k]=q;else o.set[k]=q}}return o});
// palms, one line each: lowest and highest frond above level, how far they arch, bow of the stem, swollen foot, dead fronds, leaflets hang or stand, fronds
// | leaflets, their length against the frond, their width against their length, outline | green sheath below the crown in m, its colour | bark, colour | belly of the stem
const PM=`Euterpe oleracea|-22 74 1.05 .05 .15 0 -1 13|128 .20 .062|1 #7f9a55|ring #8d8779
Euterpe precatoria|-26 68 1.05 .02 .15 0 -1.3 14|150 .20 .05|1.1 #8aa25a|ring #a09a8c
Oenocarpus bataua|24 85 .85 .01 .1 0 -.6 12|160 .16 .07||ring #7f776a
Socratea exorrhiza|-14 66 1.0 .02 0 0 -.2 7|38 .25 .36 wedge|1.2 #7f9b74|ring #a39c8c
Iriartea deltoidea|-14 66 1.1 .01 0 0 -.95 6|46 .23 .38 wedge|1.6 #86a19c|ring #a8a192|.55
Mauritia flexuosa|-48 82 .7 .01 .04 .06 0 22|64 .5 .05||ring #8b8375
Astrocaryum chambira|34 88 .72 .01 .06 0 -.05 16|180 .15 .05||ring #4c4236
Astrocaryum murumuru|40 88 .55 .02 .05 0 .02 14|170 .15 .055||boots #4f4538
Attalea speciosa|22 88 1.15 .01 .1 0 .12 19|300 .125 .045||ring #8a8274
Attalea maripa|4 87 1.0 .01 .08 0 -.25 17|280 .13 .04||ring #83796a
Bactris gasipaes|-35 76 1.3 .02 .03 0 -.35 18|170 .15 .055||ring #5d5244
Phytelephas macrocarpa|18 88 .62 .05 0 .05 -.05 30|160 .125 .055||boots #5b4e3f
Manicaria saccifera|26 85 .8 0 0 0 .05 14|64 .17 .19||boots #4f4437
Geonoma maxima|-8 74 1.1 .08 0 0 -.1 11|42 .30 .10||ring #8d9a63
Chamaedorea pinnatifrons|-15 66 1.15 .08 0 0 0 6|14 .40 .28||ring #6f8a4a
Lepidocaryum tenue|-6 70 .6 .1 0 0 0 14|9 .5 .04||ring #7d8458
Carludovica palmata|34 87 .30 0 0 0 0 22|26 .5 .1||ring #6f8a4a
Zamia ulei|22 82 .5 0 0 0 .2 5|13 .30 .30 elliptic||boots #5b4e3f
Areca catechu|-24 74 1.15 0 .1 0 -.25 10|96 .28 .09|.95 #7f9f52|ring #8f9a86
Archontophoenix cunninghamiana|-30 74 1.1 0 .15 0 -.2 12|140 .20 .07|.9 #7f9a55|ring #9a9486
Roystonea regia|-18 78 1.15 0 .1 0 -.4 21|240 .16 .045|1.7 #7f9a55|ring #b0aa9c|.25`;
export const palmR=new Map((PM+'\n'+PALMG).split('\n').map(r=>{const[n,a,b,c,d,e]=r.split('|'),v=a.split(' ').map(Number),w=b.split(' '),s=c?c.split(' '):[],k=d?d.split(' '):[];return[n,{pal:{lo:v[0],hi:v[1],droop:v[2],bow:v[3],foot:v[4],dead:v[5],lift:v[6]},lnum:v[7],leaflets:+w[0],pinna:+w[1],ratio:+w[2],shape:w[3]||'pinna',shaft:+s[0]||0,shaftCol:s[1]||'#7f9a55',bark:k[0]||'ring',barkCol:k[1]||'#8d8779',belly:+e||0}]}));
export const rainOf=new Map(RAIN.map(o=>[o.name,o]));
// planks, stilts and ground roots: kind, how many, how high and how far out in m, thickness in cm
const RT=`Pandanus tectorius stilt 12 .9 .75 5|Ceiba pentandra plank 7 5.5 4.6 26|Dinizia excelsa plank 5 5 2.8 34|Hura crepitans plank 5 1.2 1.4 18|Cedrelinga cateniformis plank 5 1.8 2 22|Swietenia macrophylla plank 6 2.6 2 16|Parkia pendula plank 6 2.2 2.4 14|Dipteryx odorata plank 6 2.4 1.7 13|Couratari guianensis plank 7 4.6 3.2 18|Caryocar villosum plank 5 1.6 2 26|Goupia glabra plank 5 1.8 1.6 16|Hymenaea courbaril ground 7 .5 3 26|Virola surinamensis plank 6 1.9 1.7 12|Eschweilera coriacea plank 5 1.1 .9 11|Cedrela odorata plank 5 1.8 1.5 15|Ficus insipida plank 7 2.6 3.2 18|Spondias mombin plank 4 .8 .9 13|Ochroma pyramidale plank 5 1 1 12|Schizolobium parahyba plank 5 1.3 1.1 12|Carapa guianensis plank 5 1.1 1 13|Samanea saman ground 8 .6 4 30|Enterolobium cyclocarpum plank 6 1.3 2.6 28|Cecropia peltata stilt 9 1.1 .75 8|Cecropia sciadophylla stilt 11 1.7 1.2 9|Pourouma cecropiifolia stilt 9 .9 .7 7|Socratea exorrhiza stilt 15 2.6 1.15 6|Iriartea deltoidea stilt 26 1.35 .72 5.5|Euterpe precatoria stilt 26 .45 .32 2.4|Euterpe oleracea stilt 14 .32 .26 2.2|Ficus benghalensis prop 26 1 2 30|Ficus natalensis ground 8 .7 3.4 26|Ficus macrophylla plank 9 1.6 4.4 20|Terminalia arjuna plank 5 1.2 1.4 16|Rhizophora mangle stilt 24 1.7 1.7 6|Rhizophora mucronata stilt 22 1.8 1.8 7|Bruguiera gymnorhiza plank 7 .55 .6 7|Avicennia marina peg 24 .16 3.2 .9|Taxodium distichum peg 5 .45 2.6 16|Terminalia catappa plank 5 1.1 1.1 13|Shorea leprosula plank 7 3 2.6 18|Dipterocarpus alatus plank 5 1.1 1.1 16|Durio zibethinus plank 5 1.1 .9 13|Bombax ceiba plank 6 1.8 1.7 20|Khaya senegalensis plank 5 1 1.1 18|Milicia excelsa ground 7 .5 3 24|Ficus religiosa ground 9 .6 3.4 22|Ficus elastica ground 9 .6 3.4 18`;
export const rootsOf=new Map(RT.split('|').map(r=>{const v=r.split(' '),n=v.slice(0,2).join(' '),[rk,rn,rh,rl,rt]=v.slice(2);return[n,{rk,rn:+rn,rh:+rh,rl:+rl,rt:+rt}]}));
// ---- leaves, bark and colours, in the notation of book.js
export const BOOKR=`Ceiba pentandra: palmate 260x250 s d smooth #a39e90 #648839 h:.35/0/.8 y:4.6 f7:150x40:lanceolate
Dinizia excelsa: bipinnate 190x130 s s scale #8b5a42 #668940 h:.1/.6/.4 y:6 b9x12:12x5
Bertholletia excelsa: elliptic 300x105 s s furrow #6d6054 #56762f h:.35/.2/.4 y:5.2
Hura crepitans: heart 210x130 s s smooth #8a8272 #668b3a h:.5/0/.4 y:3.8
Cedrelinga cateniformis: bipinnate 330x260 s s furrow #7b6a59 #5e8035 h:.3/.2/.4 y:6 b3x4:110x58:ovate
Swietenia macrophylla: pinnate 340x240 s s scale #78685a #57782f h:.35/0/.5 y:5.6 p5:130x46:lanceolate:n:c.25
Parkia pendula: bipinnate 260x150 s s scale #93806d #618339 h:.1/.9/.4 y:3 b18x40:7x1.7
Dipteryx odorata: pinnate 300x230 s e smooth #b5a88f #54742b h:.3/.2/.3 y:5.8 p4:140x58:elliptic:n
Couratari guianensis: elliptic 130x62 s d furrow #7d6f60 #5b7c35 h:.2/.4/.3 y:4.6
Hymenaea courbaril: palmate 105x95 s e smooth #9c978b #56772e h:.25/.2/.3 y:4.6 f2:92x40:lanceolate:c.35
Caryocar villosum: palmate 270x240 o d furrow #7f776a #5c7e32 h:.25/.3/.8 y:3.6 f3:150x88:serrate
Goupia glabra: elliptic 120x42 a e scale #857a6c #5b7d32 h:.3/.6/.2 y:4
Manilkara bidentata: obovate 190x72 s e oak #655648 #506e2b h:.1/0/1 y:4.2
Hevea brasiliensis: palmate 330x260 s d hackberry #958f82 #648838 h:.5/0/.8 y:3.8 f3:170x62:elliptic
Carapa guianensis: pinnate 620x420 s e scale #8b7f6f #506f2d h:.35/0/.9 y:4.4 p8:220x72:elliptic:n
Virola surinamensis: lanceolate 175x46 a e fibre #7e6350 #5b7d32 h:.15/1/.1 y:7
Eschweilera coriacea: elliptic 190x78 a e fibre #77695a #4f6e2b h:.2/.4/.2 y:4.8
Cedrela odorata: pinnate 480x260 s d furrow #7c6b5a #638838 h:.45/0/.8 y:3.7 p9:125x38:lanceolate:n:c.3
Handroanthus serratifolius: palmate 250x230 o d furrow #7d7363 #608337 h:.3/0/.4 y:3.4 f5:130x54:elliptic
Couroupita guianensis: obovate 230x82 s s fibre #7f7365 #5a7d2f h:.2/0/1 y:4.2
Ficus insipida: elliptic 185x62 s s smooth #b3ad9d #608432 h:.25/.1/.5 y:4.8
Spondias mombin: pinnate 330x210 s d blocks #8d8373 #658a38 h:.35/0/.7 y:3.5 p6:105x44:elliptic:t
Ochroma pyramidale: heart 380x320 s e smooth #aaa598 #5d7e3d h:.45/0/.7 y:2.6
Schizolobium parahyba: bipinnate 900x480 s d smooth #9da08c #59773d h:.2/.5/1 y:1.15 b20x17:22x8
Minquartia guianensis: elliptic 140x58 a e fibre #8a7b68 #54752d h:.2/.4/.2 y:4.8
Samanea saman: bipinnate 270x230 s s furrow #5f554a #648939 h:.1/.8/.3 y:3.6 b4x6:36x20:elliptic
Enterolobium cyclocarpum: bipinnate 270x200 s d furrow #8b8274 #668b3d h:.2/.6/.3 y:2.8 b9x24:11x3
Calycophyllum spruceanum: elliptic 140x64 o e smooth #7d5a38 #618433 h:.2/.1/.4 y:4.4
Triplaris americana: lanceolate 290x100 s e plane #a59a83 #628637 h:.4/0/.4 y:3.6
Cecropia peltata: maple 620x620 s e smooth #b4b0a3 #5c7c41 h:.3/.2/1 y:1.3 l8:.52:0
Cecropia sciadophylla: palmate 820x820 s e smooth #aaa698 #5c7c3f h:.35/.2/1 y:1.3 f13:300x70:obovate
Pourouma cecropiifolia: palmate 420x420 s e smooth #9f9a8c #668a3d h:.4/.1/.9 y:3.2 f9:200x56:obovate
Inga edulis: pinnate 330x260 s e smooth #9d978a #608433 h:.3/.3/.3 y:3.8 p5:140x62:elliptic:n
Theobroma cacao: elliptic 300x100 s e scale #6b5a4a #587a2f h:.8/.1/.4 y:5
Theobroma grandiflorum: obovate 340x110 s e scale #71604f #5c7e32 h:.7/.3/.3 y:3.2
Genipa americana: obovate 300x120 o s smooth #8f8a7e #647536 h:.2/0/1 y:3
Bixa orellana: heart 190x115 s e smooth #8a7d6c #6c923d h:.4/.1/.2 y:4
Brownea grandiceps: pinnate 480x260 s e smooth #857b6c #56782f h:.7/.1/.3 y:4 p8:150x44:lanceolate:n
Miconia calvescens: ovate 520x250 o e smooth #7f7261 #567737 h:.35/.3/.4 y:5
Warszewiczia coccinea: elliptic 340x150 o e smooth #8b8070 #5c7f34 h:.4/.1/.3 y:3
Pouteria caimito: lanceolate 180x58 s e scale #7c6d5d #57782e h:.1/0/.7 y:4
Palicourea tomentosa: elliptic 180x72 o e smooth #7d8458 #638839 h:.25/.3/.2 y:3
Palicourea guianensis: elliptic 230x105 o e smooth #83865f #5e8237 h:.3/.2/.2 y:3
Piper aduncum: lanceolate 175x62 a e smooth #8a8a66 #6c923d h:.3/.9/0 y:3
Clidemia hirta: ovate 125x72 o e smooth #7c6448 #6a903d h:.25/.2/.1 y:3.2
Paullinia cupana: pinnate 350x240 s e smooth #7b6e5c #49662a h:.45/.1/.2 y:3.4 p2:150x62:elliptic:t`;
// ---- outlines: where the crown starts, where it is widest, how it closes above and below, size, and how the limbs stand
export const SHAPER=`Ceiba pentandra:.60 .50 3 2 45x40 | trunk=.62,fork=.95,main=7,a0=86,a1=40,lay=.9,clump=.5,airy=.6,g0=92,g1=70,g2=30,sway=.012,crook=.28
Dinizia excelsa:.50 .50 2.1 2.6 60x34 | trunk=.62,fork=.95,main=6,a0=66,a1=24,lay=.12,clump=1,airy=.34,sway=.012,crook=.28
Bertholletia excelsa:.50 .46 2.3 3.1 45x30 | trunk=.64,fork=.95,main=6,a0=74,a1=24,clump=.6,airy=.3,sway=.012,crook=.28
Hura crepitans:.36 .50 2.5 2.7 32x26 | trunk=.44,fork=.95,main=5,a0=80,a1=26,airy=.45,sway=.012,crook=.28,lay=.5,clump=.6
Cedrelinga cateniformis:.46 .50 2.4 3 44x38 | trunk=.6,fork=.95,main=6,a0=80,a1=30,lay=.6,clump=.95,airy=.55,sway=.012,crook=.28
Swietenia macrophylla:.38 .46 2.2 2.8 36x22 | trunk=.54,fork=.95,main=5,a0=66,a1=20,airy=.28,clump=.55,sway=.012,crook=.28
Parkia pendula:.72 .50 3.2 3.6 36x42 | trunk=.62,fork=.98,main=9,a0=84,a1=56,lay=1,clump=.55,airy=.75,hem=.03,sway=.012,crook=.28
Dipteryx odorata:.40 .46 2.3 3 32x25 | trunk=.52,fork=.95,main=6,a0=78,a1=26,airy=.10,sway=.012,crook=.28,clump=.42
Couratari guianensis:.50 .50 2.3 2.9 46x30 | trunk=.62,fork=.95,main=6,a0=74,a1=26,lay=.5,clump=.9,airy=.55,sway=.012,crook=.28
Hymenaea courbaril:.34 .48 2.5 2.8 32x32 | trunk=.46,fork=.95,main=6,a0=80,a1=26,airy=.4,sway=.012,crook=.28,lay=.5,clump=.5
Caryocar villosum:.36 .50 2.5 2.8 38x40 | trunk=.44,fork=.95,main=7,a0=86,a1=32,airy=.5,clump=.85,sway=.012,crook=.28
Goupia glabra:.44 .48 2.3 2.8 38x28 | trunk=.58,fork=.95,main=5,a0=74,a1=24,lay=.7,airy=.28,sway=.012,crook=.28,clump=.6
Manilkara bidentata:.42 .46 2.4 2.9 36x27 | trunk=.56,fork=.95,main=5,a0=72,a1=24,lay=.6,clump=.5,airy=.28,sway=.012,crook=.28
Hevea brasiliensis:.36 .46 2.1 2.6 27x16 | trunk=.5,fork=.95,main=4,a0=56,a1=18,airy=.4,sway=.012,crook=.28,clump=.6
Carapa guianensis:.34 .44 2 2.8 27x17 | trunk=.6,fork=.95,main=4,a0=62,a1=20,airy=.25,dense=1,sway=.012,crook=.28
Virola surinamensis:.34 .30 1.6 3 30x21 | trunk=.97,n=30,a0=88,a1=62,lay=1,airy=.5,g0=90,g1=84,g2=52,sway=.012,crook=.28
Eschweilera coriacea:.34 .44 2.1 2.8 26x17 | trunk=.8,n=20,a0=66,a1=30,airy=.22,clump=.8,sway=.012,crook=.28
Cedrela odorata:.36 .48 2.3 2.8 29x23 | trunk=.5,fork=.95,main=5,a0=72,a1=22,airy=.36,clump=.65,sway=.012,crook=.28
Handroanthus serratifolius:.36 .52 2.4 2.5 22x18 | trunk=.44,fork=.95,main=4,a0=66,a1=20,airy=.55,clump=.6,sway=.012,crook=.28
Couroupita guianensis:.30 .42 2 2.8 22x14 | trunk=.82,n=20,a0=66,a1=28,airy=.35,clump=.4,sway=.012,crook=.28
Ficus insipida:.24 .50 2.6 2.9 28x33 | trunk=.36,fork=.95,main=6,a0=80,a1=26,airy=.25,sway=.012,crook=.28,clump=.5
Spondias mombin:.32 .50 2.4 2.7 19x18 | trunk=.42,fork=.95,main=5,a0=64,a1=26,airy=.36,sway=.012,crook=.28,clump=.6
Ochroma pyramidale:.30 .46 2.1 2.8 20x18 | trunk=.6,fork=.95,main=4,a0=80,a1=26,airy=.6,dense=.55,sway=.012,crook=.28,clump=.7
Schizolobium parahyba:.64 .50 2.8 2.8 28x19 | trunk=.68,fork=.98,main=6,a0=66,a1=28,airy=.8,dense=.30,lay=.5,sway=.012,crook=.28
Minquartia guianensis:.38 .44 2 2.7 24x14 | trunk=.8,n=18,a0=66,a1=30,airy=.16,clump=.45,sway=.012,crook=.28
Samanea saman:.22 .52 3 2.4 20x34 | trunk=.24,fork=.95,main=8,a0=84,a1=30,lay=.7,airy=.3,clump=.3,sway=.012,crook=.28
Enterolobium cyclocarpum:.24 .50 2.8 2.4 25x36 | trunk=.26,fork=.95,main=7,a0=84,a1=28,lay=.6,airy=.5,clump=.35,sway=.012,crook=.28
Calycophyllum spruceanum:.46 .54 2.4 2.4 27x14 | trunk=.58,fork=.95,main=4,a0=52,a1=18,airy=.5,clump=.6,sway=.012,crook=.28
Triplaris americana:.28 .44 1.8 2.3 18x6 | trunk=.95,n=26,a0=52,a1=24,airy=.4,sway=.012,crook=.28
Cecropia peltata:.34 .52 2.3 2.4 12x10 | trunk=.5,fork=.9,main=4,a0=74,a1=26,sub=3,lobes=18,lobe=.22,gap=1.5,airy=.95,dense=.03,clump=0,wob=.1,g0=78,g1=60,g2=24,t0=8,t1=6,t2=4,sway=.012,crook=.28
Cecropia sciadophylla:.44 .54 2.3 2.3 17x13 | trunk=.56,fork=.9,main=5,a0=72,a1=26,airy=.95,dense=.042,clump=0,wob=.1,g0=76,g1=58,g2=22,t0=8,t1=6,t2=4,sway=.012,crook=.28
Pourouma cecropiifolia:.26 .50 2.2 2.6 12x11 | trunk=.4,fork=.9,main=4,a0=66,a1=26,airy=.6,dense=.42,sway=.012,crook=.28
Inga edulis:.18 .54 2.8 2.2 13x16 | trunk=.18,fork=.9,main=6,a0=80,a1=28,lay=.6,airy=.45
Theobroma cacao:.12 .50 2.3 2.7 5.5x6 | trunk=.24,fork=.95,main=5,a0=70,a1=34,lay=.5,airy=.2,dense=1.1
Theobroma grandiflorum:.14 .46 2.1 2.7 8x7 | trunk=.5,fork=.6,main=3,a0=78,a1=36,lay=.9,airy=.3,dense=.95
Genipa americana:.30 .46 2 2.3 14x8 | trunk=.85,n=22,a0=70,a1=36,lay=.6,airy=.5,clump=.4
Bixa orellana:.06 .50 2.2 2.4 4.5x3.8 | trunk=.1,main=8
Brownea grandiceps:.16 .48 2.4 2.7 7x7 | trunk=.22,fork=.9,main=5,a0=80,a1=30,weep=.06,airy=.25,dense=.7
Miconia calvescens:.16 .50 2.2 2.4 7x5.5 | trunk=.4,fork=.8,main=4,a0=56,a1=20,airy=.25,dense=.7
Warszewiczia coccinea:.14 .50 2.2 2.4 6x5.5 | trunk=.24,fork=.8,main=5,a0=64,a1=26,airy=.35,dense=.6
Pouteria caimito:.12 .42 2.1 2.7 9.5x8.5 | trunk=.5,fork=.7,main=4,a0=68,a1=28,airy=.18`;
export const CROWNR=`Parkia pendula:flat|Schizolobium parahyba:open|Ceiba pentandra:spread|Dinizia excelsa:open|Samanea saman:spread|Enterolobium cyclocarpum:spread|Virola surinamensis:oval|Triplaris americana:column|Calycophyllum spruceanum:oval`;
