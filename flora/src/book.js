import{BOOKR}from'./rain.js';import{BOOKG}from'./garden.js';import{BOOKW}from'./world.js';
// Leaf, bark and season of the plants people use most, one line each. Reference values from general plant knowledge; sizes are of a full-grown leaf, stalk included.
// name: outline, length x width in mm, arrangement (s spiral, o opposite, a two rows, w whorled), e evergreen d drops s drops some, bark, bark colour, leaf colour
// h: hanging / in level sheets / bunched at the twig ends.  y: leaf layers.
// p6:90x22:lanceolate:t:c.3 = feathered, 6 pairs of leaflets of 90 x 22 mm, one at the tip, sickle bend .3
// b17x18:9x3 = twice feathered, 17 pairs of side stalks with 18 pairs of leaflets of 9 x 3 mm
// f3:100x11:lanceolate = 3 leaflets from one point.  l5:.6:1 = 5 lobes cut .6 deep, toothed
const T=`Harpephyllum caffrum: pinnate 270x160 s e blocks #6b6157 #4b8036 h:.2/0/.9 p6:88x22:lanceolate:t:c.4
Ekebergia capensis: pinnate 270x170 s s blocks #7d7466 #3f6b2a h:.35/0/.7 p5:92x40:ovate:t:c.12
Trichilia emetica: pinnate 290x220 s e smooth #6d655c #3f6c2a h:.3/0/.7 p4:112x50:obovate:t
Trichilia dregeana: pinnate 360x240 s e smooth #75706a #3a6b2b h:.3/0/.7 p4:145x55:obovate:t
Schotia brachypetala: pinnate 170x105 s s blocks #7a6a5b #47712f h:.3/.2/.3 p5:55x33:obovate:n
Schotia afra: pinnate 62x30 s e grey #857b6d #4d7038 h:.05/0/.3 p8:15x8:elliptic:n
Schotia latifolia: pinnate 130x85 s e blocks #8a8072 #47702f h:.15/0/.3 p4:45x25:elliptic:n
Bolusanthus speciosus: pinnate 260x135 s d furrow #4f463c #5a8a46 h:.6/0/.4 p6:72x16:lanceolate:t:c.35
Virgilia oroboides: pinnate 160x48 s e smooth #8c8475 #658c4a h:.2/.2/.2 p9:25x7:elliptic:t
Virgilia divaricata: pinnate 140x46 s e smooth #8c8475 #5f8447 h:.2/.2/.2 p7:24x9:elliptic:t
Calpurnia aurea: pinnate 180x52 s s smooth #7d776a #648b48 h:.3/.1/.3 p9:27x13:elliptic:t
Kigelia africana: pinnate 370x270 w d smooth #8f897a #44692b h:.3/0/.6 p4:135x72:elliptic:t
Ptaeroxylon obliquum: pinnate 130x72 o d scale #9b958a #4a7434 h:.15/0/.3 p5:38x16:ovate:n:c.15
Cunonia capensis: pinnate 220x175 o e scale #5f564d #3f6c2b h:.15/0/.4 p4:92x26:serrate:t
Sclerocarya birrea: pinnate 250x100 s d blocks #8f8578 #5a7f3c h:.25/0/1 y:2.6 p6:45x26:elliptic:t
Melia azedarach: bipinnate 330x260 s d furrow #6f6258 #46762c h:.3/0/.8 y:3.4 b4x3:48x19:serrate
Peltophorum africanum: bipinnate 140x105 s s furrow #6a6055 #6f8c50 h:.3/.2/.3 b6x14:7.5x2.4
Peltophorum pterocarpum: bipinnate 320x210 s s smooth #8d8678 #47752f h:.3/.3/.5 b9x14:17x7
Jacaranda mimosifolia: bipinnate 350x190 o d blocks #57473b #6a9447 h:.25/.3/.5 y:4.5 b17x18:10x3.4:jac
Delonix regia: bipinnate 400x210 s d smooth #9b9484 #4d7a34 h:.15/.8/.5 b16x25:9x3.6
Gleditsia triacanthos: pinnate 165x62 s d scale #6f665b #739846 h:.25/.4/.2 p12:29x10:elliptic:n
Robinia pseudoacacia: pinnate 210x88 s d oak #6e6152 #6a9148 h:.3/.3/.2 p8:42x21:elliptic:t
Vachellia karroo: bipinnate 42x38 s s furrow #4b4037 #587c38 b3x11:4.6x1.4 y:7
Vachellia xanthophloea: bipinnate 52x40 s d fever #b5b368 #789447 b5x13:5.5x1.8
Vachellia tortilis: bipinnate 25x17 s d furrow #4f453b #6a8a42 b7x14:2x.8
Vachellia erioloba: bipinnate 60x52 s s furrow #57503f #71865a b4x12:9x3
Vachellia sieberiana: bipinnate 90x42 s d peel #c4a86c #5f8040 b18x28:4.5x1.2
Vachellia robusta: bipinnate 85x62 s d furrow #453b33 #47722f b5x14:10x3.4
Vachellia nilotica: bipinnate 55x40 s s furrow #43392f #5a7f3c b6x18:4.5x1.4
Senegalia galpinii: bipinnate 100x62 s d furrow #b39a63 #5f863c b10x24:7.5x2
Senegalia nigrescens: bipinnate 75x64 s d furrow #4a4238 #6b8f4c b3x1:23x18:round
Senegalia burkei: bipinnate 75x55 s d peel #a8905f #5b8040 b6x9:9x5
Senegalia caffra: bipinnate 150x80 s d furrow #5f5548 #6c9142 h:.5/.2/.3 b18x28:5.5x1.4
Faidherbia albida: bipinnate 80x50 s d furrow #7d7566 #7f9c70 h:.3/.1/.3 b6x14:9x3
Dichrostachys cinerea: bipinnate 75x45 s d furrow #6f665a #5f8344 b10x18:5x1.4
Albizia adianthifolia: bipinnate 260x190 s d scale #857a6b #47752f h:.08/.9/.5 b7x10:17x9
Albizia julibrissin: bipinnate 300x180 s d smooth #8b8573 #5a8237 h:.08/.9/.5 b9x24:12x3.4
Leucaena leucocephala: bipinnate 200x130 s e smooth #8a8071 #5f8447 b7x15:13x3.4
Tipuana tipu: pinnate 230x92 s s furrow #6d6458 #5c8638 h:.3/.4/.4 p9:42x18:elliptic:t
Cassia fistula: pinnate 360x240 s d smooth #8d8374 #47762c h:.4/0/.5 p5:125x62:ovate:n
Spathodea campanulata: pinnate 390x210 o e smooth #8a8274 #3a672b h:.3/0/.6 p6:105x52:elliptic:t
Grevillea robusta: pinnate 230x140 s e furrow #77705f #5e7b41 h:.3/0/.6 p11:76x13:lanceolate:t
Schinus molle: pinnate 220x85 s e furrow #6b5a4a #6f9145 h:.85/0/0 p14:46x5:lanceolate:t:c.1
Schinus terebinthifolia: pinnate 135x92 s e furrow #75695c #3f6c2a h:.2/0/.3 y:4.2 p3:50x22:elliptic:t
Fraxinus angustifolia: pinnate 200x120 o d oak #8a8375 #4c7a34 h:.3/0/.5 p5:66x13:lanceolate:t
Fraxinus excelsior: pinnate 260x160 o d oak #8f897c #4c7a32 h:.3/0/.6 p5:85x27:serrate:t
Fraxinus americana: pinnate 260x200 o d oak #8a8375 #4a7830 h:.3/0/.5 p3:110x46:ovate:t
Fraxinus pennsylvanica: pinnate 240x190 o d oak #837b6d #4f7d32 h:.3/0/.5 p3:105x36:elliptic:t
Fraxinus velutina: pinnate 150x115 o d oak #837b6d #5d8440 h:.3/0/.5 p2:62x26:elliptic:t
Fraxinus ornus: pinnate 220x150 o d smooth #8f8b82 #4c7a32 h:.3/0/.5 p3:80x32:ovate:t
Melianthus major: pinnate 400x290 s e smooth #7c8a5c #7f9a84 h:.2/0/.7 p5:150x42:serrate:t
Koelreuteria paniculata: pinnate 330x150 s d furrow #7d6d5d #4f7f32 h:.35/0/.7 p6:72x36:serrate:t
Pistacia chinensis: pinnate 240x155 s d blocks #6f665b #47762d h:.35/0/.6 p6:80x21:lanceolate:n:c.2
Toona ciliata: pinnate 400x240 s d scale #7a6d5f #47762d h:.5/0/.9 p7:125x40:lanceolate:n
Ailanthus altissima: pinnate 400x200 s d smooth #8a857b #47762c h:.45/0/.9 p11:105x33:lanceolate:t
Juglans regia: pinnate 310x250 s d furrow #9b958a #5f8a3a h:.35/0/.6 p3:125x62:elliptic:t
Carya illinoinensis: pinnate 390x230 s d scale #8d8375 #4f7d30 h:.55/0/.5 p6:125x34:lanceolate:t:c.4
Acer campestre: maple 78x85 o d maplebark #7b746a #4d7530 h:.25/.1/.4 l5:.42:0
Nandina domestica: bipinnate 270x220 s e fibre #8a7d68 #55823a h:.25/0/.9 y:3.6 b4x2:52x15:lanceolate
Acer negundo: pinnate 190x175 o d furrow #7b746a #679644 h:.35/0/.3 p2:88x46:serrate:t
Ceratonia siliqua: pinnate 170x112 s e scale #75695b #3a6229 h:.1/0/.3 y:4.8 p4:54x38:round:n
Litchi chinensis: pinnate 210x190 s e smooth #857d70 #336127 h:.3/0/.5 y:5.5 p3:112x32:lanceolate:n
Handroanthus impetiginosus: palmate 210x190 o d scale #7a6f60 #4f7d32 h:.2/0/.6 f5:115x46:elliptic
Murraya paniculata: pinnate 105x82 s e smooth #b0a68f #2f5e25 h:.1/0/.2 y:5.5 p3:46x22:obovate:t
Tecoma capensis: pinnate 130x78 o e smooth #8b8068 #3f7029 h:.15/0/.1 p4:36x23:serrate:t
Tecoma stans: pinnate 200x150 o e smooth #8f8670 #5b8f3a h:.25/0/.2 p3:85x24:serrate:t
Podranea ricasoliana: pinnate 200x105 o e smooth #8b8068 #47772d h:.25/0/.2 p4:52x26:serrate:t
Rosa chinensis: pinnate 112x80 s s smooth #6f7a4a #47702f h:.2/0/.1 y:3 p2:35x19:serrate:t
Wisteria sinensis: pinnate 270x130 s d smooth #8a8070 #68943f h:.6/0/.3 p6:68x25:ovate:t
Erythrina lysistemon: palmate 200x182 s d grey #948c7b #55803a h:.35/0/.6 y:2.8 f3:111x97:ovate
Erythrina caffra: palmate 205x184 s d grey #948c7b #55803a h:.35/0/.6 y:3 f3:112x97:ovate
Erythrina crista-galli: palmate 190x150 s d furrow #7a6d5e #588a3a h:.3/0/.4 f3:95x48:elliptic
Searsia lancea: palmate 140x112 s e blocks #54483d #6e8748 h:.55/0/.1 y:4.4 f3:104x11:lanceolate
Searsia pendulina: palmate 72x56 s e blocks #6a5e52 #5b853a h:.75/0/.1 f3:50x9:lanceolate
Searsia crenata: palmate 27x28 s e grey #6f655a #55762f h:.05/0/.2 y:5 f3:22x11:obovate
Searsia glauca: palmate 33x36 s e grey #5f554a #58764b h:.05/0/.2 y:4.4 f3:24x16:obovate
Searsia lucida: palmate 58x56 s e grey #5f554a #46702d h:.05/0/.2 y:4.4 f3:44x18:obovate
Searsia laevigata: palmate 75x68 s e grey #665b4f #47702f h:.15/0/.2 f3:52x20:obovate
Searsia chirindensis: palmate 140x120 s s blocks #6a5d50 #4a7a2e h:.3/0/.3 f3:95x38:ovate
Searsia angustifolia: palmate 95x78 s e grey #665b4f #6f8562 h:.2/0/.1 f3:72x9:lanceolate
Vepris lanceolata: palmate 135x130 s e smooth #8f8c82 #46762c h:.15/0/.3 y:5 f3:92x29:lanceolate
Cussonia spicata: palmate 400x390 s e furrow #8d8373 #5f7f52 h:.3/0/1 f8:190x58:lobed
Cussonia paniculata: palmate 400x390 s e furrow #877c6a #7f9584 h:.25/0/1 f8:195x52:lobed
Adansonia digitata: palmate 220x210 s d smooth #a5988c #557b33 h:.15/0/.85 f5:115x46:elliptic
Aesculus hippocastanum: palmate 290x280 o d scale #79705f #46732b h:.35/0/.85 f7:170x66:obovate
Schefflera actinophylla: palmate 400x400 s e ring #9a9284 #3f702a h:.4/0/1 y:3 f12:205x50:elliptic
Schefflera arboricola: palmate 210x190 s e smooth #9a9580 #37672a h:.25/0/.6 y:4.6 f8:105x38:obovate
Vitex agnus-castus: palmate 140x140 o d fibre #8a7d6d #6d8a5c h:.2/0/.2 y:3.4 f5:92x15:lanceolate
Ceiba speciosa: palmate 220x210 s d smooth #8f9a78 #4f7f32 h:.25/0/.6 f6:115x32:serrate
Colophospermum mopane: palmate 78x92 a s furrow #5f554a #6b8b45 h:.4/0/.2 f2:72x36:ovate
Acer palmatum: maple 72x78 o d smooth #77705f #628c3a h:.2/.5/.1 l7:.68:1
Acer platanoides: maple 130x145 o d furrow #7b746a #4d7530 h:.3/.1/.4
Acer pseudoplatanus: maple 140x150 o d maplebark #8d857a #47702e h:.3/.1/.4 l5:.45:1
Acer saccharinum: maple 125x120 o d maplebark #8d877c #5d8745 h:.4/0/.3 l5:.66:1
Acer rubrum: maple 95x92 o d scale #89847b #517c36 h:.3/0/.4 l3:.36:1
Liquidambar styraciflua: maple 115x135 s d furrow #776e62 #639443 h:.35/0/.4 l5:.62:.4
Platanus acerifolia: maple 185x205 a d plane #b3ac93 #649044 h:.3/.2/.3 l5:.42:.7
Platanus occidentalis: maple 175x200 a d plane #b3ac93 #58803a h:.3/.2/.3 l5:.28:.7
Populus alba: maple 78x68 s d birch #cfcdc2 #6f8f55 h:.4/0/.2 l5:.28:0
Ficus carica: maple 185x175 s d smooth #a8a399 #4f7a35 h:.2/0/.6 y:3.6 l5:.44:0
Brachychiton acerifolius: maple 200x200 s s furrow #7f8068 #46782d h:.35/0/.7 l5:.6:0
Brachychiton discolor: maple 155x160 s d furrow #7f7a68 #5c8040 h:.35/0/.6 l5:.3:0
Vitis vinifera: maple 135x135 s d fibre #6f5a48 #5a8a38 h:.35/0/0 l5:.34:.8
Fatsia japonica: maple 330x330 s e ring #97907c #2f6427 h:.3/0/1 y:4 l8:.6:0
Liriodendron tulipifera: maple 130x135 s d furrow #857d70 #568636 h:.4/0/.2 l4:.36:0
Bauhinia variegata: maple 95x105 a s smooth #8a8274 #5d8a42 h:.25/.4/.1 l2:.3:0
Bauhinia galpinii: maple 45x60 a s smooth #857a68 #5d8a42 h:.15/.4/.1 l2:.12:0
Podocarpus henkelii: lanceolate 135x9 s e fibre #9c8b70 #41702c h:.8/0/.6
Podocarpus latifolius: lanceolate 90x12 s e fibre #8b7d6b #4b7638 h:.10/0/.7 y:5
Celtis africana: serrate 65x33 a d hackberry #a5a196 #568034 h:.3/.7/0
Celtis sinensis: serrate 72x42 a d hackberry #9a968a #47752c h:.3/.7/0
Celtis australis: serrate 100x40 a d hackberry #97938a #5a7f42 h:.4/.6/0
Buddleja saligna: lanceolate 80x10 o e grey #8a7a63 #5a7446 h:.3/0/.2
Buddleja salviifolia: lanceolate 95x22 o e fibre #857663 #6b8262 h:.4/0/.2
Kiggelaria africana: elliptic 85x38 s e smooth #a39e92 #5b7a49 h:.2/0/.3
Halleria lucida: ovate 68x36 o e grey #98907f #4a7a2e h:.5/0/.1
Rapanea melanophloeos: elliptic 98x30 s e scale #7a736b #3f652f h:.2/0/.75
Ilex mitis: elliptic 82x27 s e smooth #b3afa3 #427030 h:.25/0/.2
Olinia ventosa: elliptic 45x21 o e scale #a8977c #3f6d2c h:.15/0/.1
Nuxia floribunda: elliptic 112x42 w e fibre #a59c8b #5a823f h:.35/0/.4
Rothmannia capensis: elliptic 100x38 o e scale #8a8175 #3d682a h:.15/0/.5
Rothmannia globosa: elliptic 85x28 o s scale #7a7064 #4c7a34 h:.15/0/.4
Cassine peragua: round 50x40 o e grey #8a6e4e #4f7234 h:.05/0/.1
Pittosporum viridiflorum: obovate 78x27 s e grey #8f897d #417029 h:.12/0/.8
Pittosporum tobira: obovate 76x30 s e smooth #857d6d #39692a h:.05/0/.85 y:5
Pittosporum tenuifolium: elliptic 45x20 s e smooth #55504a #6f9258 h:.1/0/.1
Pittosporum undulatum: elliptic 120x40 s e smooth #8c867b #3d6d29 h:.2/0/.7
Dovyalis caffra: obovate 46x23 s e grey #8a8275 #467a2b h:.05/0/.3 y:4.6
Diospyros whyteana: ovate 42x19 a e smooth #5c564e #2f5f22 h:.1/.5/0 y:7.5
Diospyros lycioides: obovate 55x18 s s grey #6b6358 #6c8a55 h:.1/0/.5
Diospyros kaki: elliptic 135x78 a d blocks #77695c #47782b h:.4/.2/.1
Euclea racemosa: obovate 46x25 o e grey #7f786d #446a2d h:.02/0/.1 y:5
Euclea undulata: obovate 32x13 o e grey #6e675d #5a7538 h:.02/0/.3 y:4.6
Brabejum stellatifolium: lanceolate 145x27 w e smooth #8d887c #47702f h:.2/0/.3
Brachylaena discolor: elliptic 95x32 s e furrow #7f7769 #48702f h:.1/0/.3
Tarchonanthus camphoratus: lanceolate 105x20 s e grey #857a6a #738a6c h:.12/0/.1
Dodonaea viscosa: lanceolate 80x13 s e grey #857c6e #679040 h:.15/0/.1 y:4
Grewia occidentalis: serrate 48x26 a s grey #857d72 #55843a h:.15/.5/0
Carissa macrocarpa: round 46x37 o e smooth #7f8462 #335f28 h:0/0/.1 y:4.6
Carissa bispinosa: ovate 35x23 o e smooth #7f8462 #316425 h:0/0/.1 y:5
Coprosma repens: elliptic 58x36 o e smooth #857d6d #3a7526 h:.05/0/.1 y:5
Plumbago auriculata: obovate 46x17 s s smooth #8a8a5c #7a9f4d h:.15/0/.2 y:3.6
Polygala myrtifolia: elliptic 36x11 s e smooth #857a68 #5f7f45 h:.05/0/.1 y:4
Gymnosporia buxifolia: obovate 42x20 s e grey #6f665a #55783a h:.05/0/.5
Protea repens: lanceolate 105x11 s e smooth #7b675a #5a7a48 h:0/0/.6
Protea cynaroides: round 165x120 s e smooth #8f4a3c #4f7440 h:0/0/.7
Protea neriifolia: lanceolate 145x26 s e smooth #7b675a #5f8245 h:0/0/.6
Protea nitida: elliptic 135x45 s e furrow #b5afa2 #8ba192 h:0/0/.8
Protea caffra: elliptic 165x32 s e scale #3f3a35 #70906a h:.05/0/.9
Protea eximia: ovate 85x52 s e smooth #7b675a #7f9a80 h:0/0/.5
Leucospermum conocarpodendron: obovate 92x36 s e grey #6f665a #869a78 h:0/0/.6 y:4
Leucospermum cordifolium: ovate 68x30 s e smooth #8a6a55 #64864c h:0/0/.4
Leucadendron argenteum: lanceolate 140x20 s e smooth #9a948b #9db4b2 h:0/0/.6 y:5
Dais cotinifolia: obovate 70x40 o d smooth #8d8374 #5a8a48 h:.15/0/.4
Heteropyxis natalensis: lanceolate 95x31 s s peel #d2c9b8 #467a2c h:.35/0/.2
Pappea capensis: elliptic 105x42 s s smooth #a8a297 #5e7c44 h:.15/0/.95
Mimusops caffra: obovate 57x33 s e furrow #5f574c #4e7044 h:.05/0/.7
Mimusops zeyheri: elliptic 85x34 s e furrow #5f574c #3f6c2a h:.15/0/.5
Syzygium cordatum: round 72x50 o e scale #6f655a #467047 h:.02/0/.8
Syzygium guineense: elliptic 105x36 o e scale #8d8374 #437130 h:.3/0/.4
Syzygium paniculatum: elliptic 62x21 o e scale #8a7565 #3b6c29 h:.15/0/.1 y:5.5
Syzygium australe: elliptic 58x22 o e scale #8a7565 #3b6c29 h:.15/0/.1 y:5.5
Ficus sur: serrate 155x88 s s smooth #b0ab9f #467529 h:.3/0/.5
Ficus natalensis: obovate 68x34 s e smooth #a39d91 #37632a h:.1/0/.4
Ficus lutea: elliptic 310x135 s e smooth #968f83 #3b6f2a h:.25/0/.9
Ficus sycomorus: ovate 95x78 s s smooth #c4aa72 #55803c h:.2/0/.5
Ficus elastica: elliptic 240x105 s e smooth #a09a8c #2b5a22 h:.35/0/.7
Ficus microcarpa: elliptic 66x38 s e smooth #a5a094 #2f6524 h:.1/0/.4 y:6.5
Ficus benjamina: ovate 85x38 a e smooth #a5a094 #37702a h:.85/0/0
Ficus rubiginosa: elliptic 95x50 s e smooth #8f897c #35622a h:.15/0/.5 y:6
Ficus lyrata: obovate 350x220 s e scale #7a7062 #3f7029 h:.3/0/.8 y:4
Cinnamomum camphora: arc 85x42 s e camphor #8d7c6b #4d7a31 h:.35/0/.3
Persea americana: elliptic 185x82 s e furrow #7a6e60 #3b692b h:.5/0/.6 y:5
Mangifera indica: lanceolate 210x48 s e scale #665c51 #335f27 h:.65/0/.9 y:5.5
Eriobotrya japonica: serrate 215x70 s e grey #857d72 #355c28 h:.15/0/.95 y:5
Magnolia grandiflora: elliptic 185x82 s e smooth #8a877d #35622c h:.08/0/.7
Magnolia soulangeana: obovate 145x82 s d smooth #a5a196 #568636 h:.2/0/.3
Punica granatum: lanceolate 58x17 o d grey #8d8270 #5b8a33 h:.15/0/.4 y:4
Morus alba: heart 115x88 a d furrow #97805f #568c30 h:.35/.3/0
Morus nigra: heart 135x112 a d furrow #85664a #3f6f2a h:.35/.3/0
Lagerstroemia indica: elliptic 55x30 o d peel #c0a98e #4a7a2e h:.05/0/.1
Cercis siliquastrum: heart 85x98 a d scale #5a5047 #658c50 h:.3/.4/0
Prunus cerasifera: elliptic 55x32 s d cherry #7b6858 #5b8238 h:.2/.1/.2
Prunus serrulata: serrate 110x55 s d cherry #7b6858 #568434 h:.4/.2/.2
Prunus persica: lanceolate 135x32 s d cherry #7b6858 #568434 h:.6/0/.2
Prunus dulcis: lanceolate 95x24 s d blocks #5a4f45 #658a48 h:.4/0/.3
Prunus armeniaca: round 72x64 s d blocks #6b5648 #4f8030 h:.4/0/.3
Prunus africana: serrate 105x40 s e furrow #4a4038 #37662a h:.4/0/.2 y:5
Malus domestica: serrate 82x52 s d blocks #857a6c #52803a h:.2/0/.4
Pyrus calleryana: serrate 68x54 s d blocks #6f675d #3d702a h:.3/0/.4
Quercus robur: lobed 105x62 s d oak #8a8276 #476527 h:.06/0/.7
Quercus palustris: maple 128x100 s d oak #857d71 #47752c h:.15/0/.4 q3:.74:1
Quercus rubra: maple 180x120 s d oak #857d71 #47722c h:.15/0/.5 q4:.46:1
Quercus coccinea: maple 140x105 s d oak #857d71 #47752c h:.15/0/.4 q3:.68:1
Quercus ilex: elliptic 58x25 s e oak #6a6157 #3f5f2f h:.06/0/.5 y:6
Quercus suber: ovate 48x27 s e oak #8a7a68 #4c6136 h:.06/0/.5
Quercus nigra: obovate 85x38 s s oak #77706a #47702c h:.1/0/.6
Fagus sylvatica: beech 82x50 a d smooth #96978c #4e7a2c h:.12/.9/0
Tilia cordata: heart 68x62 a d furrow #767066 #4d7c33 h:.4/.6/0
Alnus glutinosa: beech 78x68 a d scale #6b655b #3a6a28 h:.12/.3/.1
Betula pendula: serrate 52x36 a d birch #e4e2dc #5f8436 h:.6/.1/0
Populus nigra: heart 72x74 s d oak #7a7267 #55802f h:.4/0/.2
Populus deltoides: heart 100x98 s d oak #857d71 #5a8a34 h:.5/0/.3
Populus simonii: ovate 88x46 s d oak #a09a8c #5a8a34 h:.4/0/.2
Salix mucronata: lanceolate 100x16 s s willow #847568 #6b9142 h:.6/0/0
Salix babylonica: lanceolate 125x13 s d willow #847568 #90ad4c h:1/0/0 y:3.2
Ulmus parvifolia: serrate 42x20 a s zelkova #9a846e #3f6d2a h:.25/.8/0
Zelkova serrata: serrate 75x32 a d zelkova #9a846e #4c7330 h:.2/.85/0
Combretum erythrophyllum: elliptic 85x34 o d peel #b3a488 #5a7d38 h:.35/0/.2
Combretum caffrum: lanceolate 72x18 o d blocks #a89d88 #5a7d38 h:.55/0/.2
Terminalia sericea: obovate 95x28 s d furrow #7a6c58 #8a9d80 h:.1/.3/.95
Dombeya rotundifolia: heart 105x100 s d furrow #4a4139 #66803f h:.2/0/.3 y:3.8
Ziziphus mucronata: arc 58x44 a d blocks #6f675a #4a7e2a h:.3/.6/0
Olea europaea: lanceolate 60x13 o e furrow #8b857a #6c7c55 h:.1/0/0
Olea capensis: elliptic 90x34 o e grey #77716a #446c2f h:.15/0/.1
Curtisia dentata: serrate 85x46 o e blocks #5a5048 #355e27 h:.3/0/.1
Calodendrum capense: elliptic 145x74 o s smooth #9a9388 #477530 h:.25/0/.3
Apodytes dimidiata: elliptic 60x32 s e smooth #98938a #457530 h:.1/0/.1
Croton gratissimus: lanceolate 110x28 s s grey #857d70 #587a3d h:.75/0/.5
Nerium oleander: lanceolate 145x21 w e smooth #8a8673 #4f7440 h:.1/0/.2
Hibiscus rosa-sinensis: serrate 88x60 s e smooth #8f8878 #3a742a h:.3/0/.1 y:4.6
Hibiscus tiliaceus: heart 135x130 s e smooth #8a8377 #46772e h:.4/0/.3
Ixora coccinea: elliptic 85x42 o e smooth #7a6a58 #39692a h:.1/0/.1 y:5
Camellia japonica: serrate 90x46 a e smooth #a59c8d #295420 h:.15/0/.2 y:5
Gardenia jasminoides: elliptic 85x36 w e smooth #98917f #285a20 h:.05/0/.3 y:5
Hydrangea macrophylla: serrate 155x100 o d fibre #a08c70 #558a36 h:.3/0/.4 y:4
Rhaphiolepis indica: elliptic 62x26 s e smooth #857c6e #37612b h:.05/0/.8 y:5
Photinia fraseri: serrate 110x45 s e grey #7a6f62 #3f6e2b h:.1/0/.2 y:5
Viburnum tinus: ovate 75x37 o e smooth #7a6f60 #315a25 h:.15/0/.1 y:5.5
Abelia grandiflora: ovate 36x19 o e fibre #97836a #3f702b h:.15/0/.1 y:4.4
Ligustrum lucidum: ovate 105x52 o e grey #8f8b82 #33672a h:.25/0/.1 y:5.5
Ligustrum japonicum: ovate 68x38 o e smooth #8f8b82 #316327 h:.1/0/.1 y:5.5
Metrosideros excelsa: elliptic 68x36 o e fibre #8a8073 #4c6a46 h:.05/0/.3 y:5
Plumeria rubra: elliptic 290x88 s d smooth #aaa599 #47693a h:.25/0/1 y:2
Bougainvillea glabra: ovate 72x46 s e smooth #857b66 #4c8030 h:.3/0/0 y:4
Laurus nobilis: elliptic 90x32 s e smooth #7a776a #3f662c h:.1/0/.1 y:5.5
Arbutus unedo: serrate 88x30 s e fibre #8f5c42 #3f6e2b h:.1/0/.5 y:5
Acca sellowiana: elliptic 56x31 o e grey #a08a70 #55745a h:.05/0/.1 y:4.6
Psidium guajava: elliptic 112x52 o e peel #b8936f #5c8640 h:.3/0/.1
Citrus limon: elliptic 105x52 s e smooth #7a7565 #4a7a2a h:.15/0/.1
Tibouchina urvilleana: arc 115x46 o e fibre #857464 #47733a h:.3/0/.2 y:4.2
Duranta erecta: ovate 48x27 o e smooth #98907c #4f8a30 h:.3/0/0 y:4.4
Lantana camara: serrate 72x46 o s smooth #8f8468 #568038 h:.15/0/0 y:3.8
Syringa vulgaris: heart 92x64 o d grey #857b6e #4a7a34 h:.25/0/.1
Macadamia integrifolia: obovate 205x38 w e smooth #9a8f82 #37672a h:.35/0/.4 y:5.5
Lagunaria patersonia: ovate 85x33 s e scale #857d72 #66804f h:.1/0/.1
Paulownia tomentosa: heart 280x250 o d smooth #98938a #5f8c44 h:.4/0/.3 y:3.2
Catalpa bignonioides: heart 240x190 w d scale #8d8375 #6a9a40 h:.45/0/.4 y:3.4
Corymbia ficifolia: ovate 120x42 s e gumrough #75695b #3a642a h:.25/0/.6
Corymbia citriodora: lanceolate 165x19 s e smooth #ddd5c8 #668a45 h:.9/0/.4
Eucalyptus camaldulensis: lanceolate 165x25 s e peel #c6bda9 #6f8166 h:.95/0/.3 y:3
Eucalyptus cladocalyx: lanceolate 130x25 s e bluegum #c9b594 #4f7440 h:.6/0/.7
Eucalyptus globulus: lanceolate 240x34 s e bluegum #bdb3a0 #56784a h:.95/0/.4
Eucalyptus grandis: lanceolate 145x28 s e peel #d2ccc0 #4f7a3a h:.8/0/.3
Eucalyptus sideroxylon: lanceolate 115x16 s e furrow #3f3630 #7b8d76 h:.9/0/.3
Acacia melanoxylon: lanceolate 105x17 s e furrow #5f564c #4f6f3f h:.25/0/.1 y:5
Acacia saligna: lanceolate 170x14 s e smooth #857a6b #5f8347 h:.7/0/.1
Acacia cyclops: lanceolate 72x10 s e smooth #857a6b #5c7f3a h:.05/0/.1 y:4.6
Callistemon viminalis: lanceolate 62x6 s e furrow #73695b #557d44 h:.6/0/.4
Melaleuca quinquenervia: lanceolate 82x16 s e birch #d5ccb9 #5b7746 h:.35/0/.2
Coleonema album: needle 13x1.1 s e smooth #857a68 #6f9244 h:0/0/0 y:9
Coleonema pulchellum: needle 7x.9 s e smooth #857a68 #86a447 h:0/0/0 y:9
Metalasia muricata: needle 10x1.6 s e smooth #857a6d #6b8360 h:0/0/.2
Eriocephalus africanus: needle 15x1.5 o e fibre #857a6d #a5b09c h:0/0/.3
Helichrysum petiolare: round 26x23 s e smooth #b5b3a0 #8a9c88 h:.05/0/0
Osteospermum moniliferum: serrate 52x28 s e smooth #857a68 #5c8740 h:.05/0/.3
Leonotis leonurus: lanceolate 85x14 o s smooth #8a8a5c #648544 h:.2/0/0
Salvia africana-lutea: obovate 32x20 o e smooth #8f8878 #7d8f78 h:.05/0/.2
Portulacaria afra: round 15x12 o e smooth #8a5a46 #82ab50 h:.05/0/.1
Berchemia zeyheri: elliptic 35x22 o s smooth #a8a090 #568a44 h:.2/.2/0
Leucosidea sericea: pinnate 85x55 s e fibre #8a6f55 #6d8a4e h:.05/0/.8 y:4 p3:30x15:serrate:t
Mackaya bella: elliptic 105x40 o e smooth #9a9480 #2f6325 h:.25/0/.1 y:4
Rhamnus prinoides: serrate 78x36 s e grey #7a7468 #2f6424 h:.15/0/0 y:4.6
Freylinia tropica: ovate 24x9 o e smooth #8f8470 #5b8038 h:.05/0/0
Felicia amelloides: elliptic 30x11 o e smooth #857a68 #5f8648 h:0/0/0
Myrsine africana: round 14x10 s e smooth #857a6d #39682a h:.02/0/0 y:5`;
const A={s:'spiral',o:'decussate',a:'distichous',w:'whorled'},B=new Map;
for(const r of(T.trim()+'\n'+BOOKR+'\n'+BOOKG+'\n'+BOOKW).split('\n')){const i=r.indexOf(':'),v=r.slice(i+1).trim().split(/\s+/);if(v.length<7)continue;const[L,W]=v[1].split('x').map(Number),o={leaf:v[0],L,W,arr:A[v[2]],phen:v[3],bark:v[4],barkCol:v[5],leafCol:v[6].toLowerCase(),cm:null};
  for(const t of v.slice(7)){const k=t[0],q=t.slice(t[1]===':'?2:1).split(':');if(k==='h')o.hab=q[0].split('/').map(Number);else if(k==='y')o.lai=+q[0];else if(k==='l'||k==='q')o.cm={k,n:+q[0],d:+q[1],t:+q[2]};else{const[l,w]=q[1].split('x').map(Number),c=q.find(e=>/^c[\d.]+$/.test(e));o.cm={k,...(q.includes('jac')?{pic:'jac'}:{}),n:0,m:0,l:+(l/L).toFixed(4),w:+(w/l).toFixed(4),s:q[2]&&!/^[tn]$|^jac$|^c[\d.]/.test(q[2])?q[2]:'elliptic',t:q.includes('t')?1:0,c:c?+c.slice(1):0};[o.cm.n,o.cm.m]=k==='b'?q[0].split('x').map(Number):[+q[0],0];/* the feathers of a double leaf stand clear of each other */if(k==='b'&&!o.cm.pic&&o.cm.s!=='round')o.cm.l=+Math.min(o.cm.l,.40/o.cm.n).toFixed(4)}}
  B.set(r.slice(0,i),o)}
export const bookOf=n=>B.get(n)||null,bookNames=()=>[...B.keys()];
// a plain set of leaflets for a compound outline that somebody picks by hand
export const CM0={pinnate:{k:'p',n:7,m:0,l:.3,w:.3,s:'lanceolate',t:1,c:0},bipinnate:{k:'b',n:10,m:16,l:.045,w:.35,s:'elliptic',t:0,c:0},palmate:{k:'f',n:5,m:0,l:.72,w:.36,s:'obovate',t:1,c:0},maple:null};
// what the numbers of a leaf may be, for files that come from outside
const KIND={pinnate:'p',bipinnate:'b',palmate:'f',maple:'l'},SHAPES=['elliptic','lanceolate','ovate','obovate','round','serrate','lobed','heart'],num=(v,a,b,d)=>Number.isFinite(+v)?Math.min(b,Math.max(a,+v)):d;
export const okCm=(shape,c)=>{const k=KIND[shape];if(!k||!c||c.k!==k&&!(k==='l'&&c.k==='q'))return null;return k==='l'?{k:c.k,n:Math.round(num(c.n,2,9,5)),d:num(c.d,.05,.85,.4),t:num(c.t,0,1,.5)}:{k,...(c.pic==='jac'?{pic:'jac'}:{}),n:Math.round(num(c.n,1,k==='f'?14:30,5)),m:Math.round(num(c.m,0,40,k==='b'?12:0)),l:num(c.l,.01,1,.3),w:num(c.w,.04,1.2,.3),s:SHAPES.includes(c.s)?c.s:'elliptic',t:c.t?1:0,c:num(c.c,0,1.2,0)}};
// a species without its own line borrows the build of the leaf from its genus; its own measured size stays
const EVEN=/^(Erythrina|Searsia|Fraxinus|Vachellia|Senegalia|Albizia|Schotia|Virgilia|Trichilia|Cussonia|Adansonia|Aesculus|Schefflera|Vitex|Juglans|Carya|Robinia|Gleditsia|Jacaranda|Delonix|Peltophorum|Cassia|Tipuana|Toona|Rosa|Wisteria|Tecoma|Handroanthus|Kigelia|Spathodea|Ceiba|Melia|Sclerocarya|Murraya|Ceratonia|Podranea|Pistacia|Koelreuteria|Ailanthus|Calpurnia|Bolusanthus|Melianthus|Leucosidea|Dichrostachys|Faidherbia|Leucaena|Vepris|Schinus|Cunonia|Ekebergia|Harpephyllum|Ptaeroxylon|Bauhinia|Platanus|Liquidambar|Vitis|Fatsia|Liriodendron)$/,GEN=new Map;for(const[n,o]of B){const g=n.split(' ')[0];if(EVEN.test(g)&&!GEN.has(g))GEN.set(g,o)}
const TWICE=/^(Acacia|Vachellia|Senegalia|Albizia|Archidendron|Archidendropsis|Prosopis|Leucaena|Dichrostachys|Calliandra|Mimosa|Pararchidendron|Elephantorrhiza|Newtonia|Parkia|Caesalpinia|Libidibia|Delonix|Samanea|Enterolobium)$/;
// flora records give the leaflet for a compound leaf, so the whole leaf is built up from it
export function fromGenus(o,look){const g=o.name.split(' ')[0],b=GEN.get(g),r=o.lw&&o.ll?o.lw/o.ll:0;if(b?.cm&&!/[lq]/.test(b.cm.k)&&!B.has(o.name)){const c=b.cm,L0=b.L*c.l,leaflet=o.ll&&!o.lsrc&&o.ll<Math.max(L0*2.2,24),k=leaflet?Math.min(1.6,Math.max(.5,o.ll/L0)):1;return{leaf:b.leaf,L:b.L*k,W:b.W*k,arr:b.arr,phen:o.phen||b.phen,cm:{...c,w:leaflet&&r?Math.min(.95,Math.max(.06,r)):c.w}}}
  if(b?.cm&&b.leaf==='maple'&&!B.has(o.name)){const L=o.ll||b.L;return{leaf:'maple',L,W:o.lw||L*1.05,arr:b.arr,phen:o.phen||b.phen,cm:b.cm}}
  if(!o.comp||!o.ll||B.has(o.name)||o.lsrc)return null;if(g==='Acacia'&&o.ll>=15)return{leaf:'lanceolate',L:o.ll,W:o.lw||o.ll*.12,arr:o.arr,phen:o.phen,cm:null};/* flat leaf stalks, not leaflets */const w=r||.36;
  if(TWICE.test(g)||look==='bipinnate'&&o.ll<30){const L=Math.min(330,Math.max(40,o.ll*13));return{leaf:'bipinnate',L,W:L*.6,arr:o.arr,phen:o.phen,cm:{k:'b',n:o.ll<9?9:7,m:o.ll<9?18:11,l:+(o.ll/L).toFixed(4),w:Math.min(.8,w),s:'elliptic',t:0,c:0}}}
  if(o.ll>165)return null;const s={lanceolate:'lanceolate',falcate:'lanceolate',linear:'lanceolate',ovate:'ovate',obovate:'obovate',oblanceolate:'obovate',orbicular:'round'}[o.shape]||'elliptic';
  if(look==='palmate')return{leaf:'palmate',L:Math.min(400,o.ll*1.42),W:Math.min(400,o.ll*1.3),arr:o.arr,phen:o.phen,cm:{k:'f',n:5,m:0,l:.72,w,s,t:1,c:0}};
  const L=Math.min(400,o.ll*(o.ll<40?3.6:o.ll<90?3:2.6));return{leaf:'pinnate',L,W:Math.min(L*.9,o.ll*1.85),arr:o.arr,phen:o.phen,cm:{k:'p',n:o.ll<40?7:o.ll<90?5:4,m:0,l:+Math.min(.45,o.ll/L).toFixed(4),w,s,t:1,c:0}}}
