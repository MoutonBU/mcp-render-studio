import{SHAPER}from'./rain.js';import{SHAPEG}from'./garden.js';import{SHAPEW}from'./world.js';
// The outline of each species, as four numbers that a person can read off a photograph:
// where the crown starts (share of the height), where it is widest (share of the crown, from below), how it closes above and below.
// Above and below: 1 is a straight line to a point, 2 a half ellipse, 4 almost flat.
// Sizes, laws and crown base of trees that stand alone come from the Urban Tree Database of the US Forest Service (McPherson, van Doorn, Peper 2016, doi 10.2737/RDS-2016-0005, public domain):
// name, trees measured, trunk cm of a grown tree, height law (a, b), crown radius law (a, b), crown base, widest point by the shape the surveyors wrote down.
const U=new Map(`Acacia melanoxylon 28 69.8 3.334 0.356 0.2667 0.759 0.31 0.36|Acacia salicina 36 36.8 1.054 0.667 0.204 0.864 0.19 0.41|Acer negundo 42 57.2 3.259 0.398 0.5561 0.586 0.27 0.48|Acer palmatum 33 40.2 0.8103 0.639 0.2271 0.830 0.37 0.45|Acer platanoides 313 66.5 1.597 0.560 0.3337 0.740 0.19 0.53|Acer rubrum 293 64.5 1.584 0.578 0.3573 0.715 0.19 0.49|Acer saccharinum 342 91.7 2.04 0.527 0.4863 0.645 0.17 0.46|Acer saccharum 232 67.6 1.598 0.603 0.3481 0.733 0.18 0.49|Aesculus hippocastanum 32 71.8 1.183 0.617 0.4423 0.609 0.19 0.46|Betula pendula 65 38.1 1.705 0.630 0.4787 0.617 0.20 0.49|Brachychiton populneus 69 34 1.372 0.529 0.1577 0.851 0.22 0.36|Callistemon citrinus 30 23.5 1.016 0.573 0.405 0.591 0.42 0.44|Calophyllum inophyllum 61 72.9 1.501 0.488 0.2507 0.767 0.42 0.48|Carpinus betulus 35 36.1 2.397 0.479 0.09127 1.069 0.23 0.38|Casuarina equisetifolia 60 108 1.893 0.540 0.4351 0.580 0.22 0.48|Cedrus deodara 86 88.8 1.321 0.647 0.2744 0.763 0.15 0.33|Celtis laevigata 34 58.9 3.234 0.329 0.4418 0.657 0.21 0.47|Celtis occidentalis 204 79.9 1.489 0.606 0.3817 0.713 0.16 0.42|Celtis sinensis 88 67 1.66 0.527 0.5814 0.628 0.21 0.47|Ceratonia siliqua 30 53.3 1.203 0.507 0.3972 0.634 0.44 0.47|Cercis canadensis 31 52.2 2 0.363 1.053 0.365 0.24 0.48|Cinnamomum camphora 303 73.4 1.506 0.522 0.3182 0.735 0.30 0.44|Cordia subcordata 32 36 0.9914 0.594 0.23 0.781 0.38 0.48|Cornus florida 65 32.5 2.096 0.383 0.4229 0.669 0.31 0.45|Corymbia ficifolia 31 76.8 1.369 0.485 0.3105 0.669 0.39 0.48|Cupaniopsis anacardioides 24 36.2 1.573 0.480 0.4463 0.635 0.41 0.48|Delonix regia 57 55.9 1.256 0.441 0.4303 0.629 0.46 0.48|Eriobotrya japonica 29 29 1.04 0.556 0.2975 0.745 0.33 0.48|Eucalyptus globulus 64 101 3.541 0.495 0.3027 0.734 0.34 0.46|Eucalyptus microtheca 35 56.6 1.887 0.545 0.2959 0.775 0.18 0.44|Eucalyptus sideroxylon 37 67 1.401 0.618 0.3482 0.657 0.26 0.47|Fagus sylvatica 35 60.1 1.313 0.676 0.34 0.769 0.16 0.54|Ficus benjamina 58 76.7 0.7136 0.729 0.2105 0.914 0.32 0.48|Filicium decipiens 32 40.6 1.162 0.599 0.3149 0.736 0.37 0.48|Fraxinus americana 181 50.1 1.926 0.545 0.4 0.705 0.17 0.46|Fraxinus angustifolia 60 43.4 1.457 0.574 0.2504 0.798 0.20 0.48|Fraxinus excelsior 25 27 1.852 0.487 0.2056 0.886 0.26 0.47|Fraxinus pennsylvanica 319 72.8 1.651 0.577 0.3818 0.716 0.20 0.46|Ginkgo biloba 228 48 1.344 0.631 0.2427 0.797 0.19 0.46|Gleditsia triacanthos 341 53.1 1.332 0.630 0.4323 0.710 0.20 0.46|Ilex opaca 69 31.5 0.911 0.694 0.2937 0.673 0.19 0.37|Jacaranda mimosifolia 88 38.6 1.354 0.581 0.3362 0.757 0.27 0.42|Juglans nigra 89 69.9 2.328 0.489 0.544 0.627 0.14 0.48|Juniperus virginiana 125 59.9 1.5 0.526 0.2903 0.679 0.23 0.44|Koelreuteria paniculata 53 32.5 1.504 0.492 0.373 0.683 0.27 0.48|Lagerstroemia indica 179 30.9 1.842 0.403 0.5524 0.545 0.30 0.42|Lagerstroemia speciosa 36 47.4 1.276 0.586 0.389 0.692 0.46 0.48|Liquidambar styraciflua 449 57.7 1.417 0.649 0.2394 0.802 0.18 0.46|Liriodendron tulipifera 131 61.5 1.42 0.646 0.3384 0.716 0.15 0.34|Lophostemon confertus 26 28.1 1.94 0.440 0.1161 1.031 0.43 0.48|Magnolia grandiflora 329 56.4 1.196 0.598 0.3138 0.720 0.21 0.39|Melaleuca quinquenervia 88 49.9 1.697 0.453 0.3217 0.596 0.37 0.48|Metrosideros excelsa 31 42.1 1.302 0.531 0.1953 0.847 0.38 0.47|Morus alba 70 56.7 1.79 0.502 0.8397 0.548 0.23 0.54|Olea europaea 35 47.5 0.9149 0.590 0.4249 0.584 0.25 0.47|Parkinsonia aculeata 32 38.5 1.752 0.444 0.5984 0.608 0.24 0.46|Picea pungens 95 50.2 0.7052 0.766 0.3555 0.616 0.11 0.31|Pinus brutia 36 57.4 1.59 0.506 0.3755 0.603 0.25 0.27|Pinus canariensis 65 65.3 1.128 0.718 0.1346 0.861 0.19 0.32|Pinus contorta 37 35.2 0.9089 0.661 0.2073 0.795 0.21 0.33|Pinus echinata 35 56.9 1.926 0.644 0.2001 0.801 0.24 0.42|Pinus edulis 28 28.1 0.7954 0.612 0.2492 0.709 0.17 0.30|Pinus elliottii 37 46.7 1.353 0.635 0.2036 0.822 0.42 0.48|Pinus halepensis 33 59.8 0.4881 0.842 0.2016 0.845 0.15 0.36|Pinus nigra 59 42.1 0.78 0.691 0.2658 0.729 0.12 0.36|Pinus ponderosa 59 45.2 0.5368 0.801 0.2208 0.780 0.14 0.34|Pinus radiata 33 87.1 0.6357 0.801 0.3482 0.686 0.24 0.31|Pinus strobus 69 51.3 1.133 0.705 0.296 0.750 0.19 0.42|Pinus sylvestris 59 44.7 1.046 0.589 0.1911 0.836 0.16 0.39|Pinus taeda 82 65.8 1.598 0.642 0.2417 0.789 0.20 0.42|Pinus thunbergii 25 39.2 0.1927 1.113 0.1462 0.938 0.24 0.45|Pistacia chinensis 197 30.5 1.357 0.579 0.3142 0.809 0.27 0.43|Pittosporum undulatum 65 50 1.981 0.424 0.4012 0.635 0.39 0.46|Platanus acerifolia 370 66.7 1.788 0.562 0.3666 0.744 0.21 0.45|Platanus occidentalis 146 69.3 1.781 0.589 0.343 0.760 0.15 0.46|Populus deltoides 59 99.5 3.22 0.478 0.2081 0.822 0.16 0.48|Prunus cerasifera 187 36.7 1.302 0.521 0.332 0.707 0.25 0.58|Prunus serrulata 68 49 1.289 0.489 0.4551 0.595 0.29 0.49|Pseudotsuga menziesii 35 84.8 1.092 0.741 0.4392 0.630 0.14 0.26|Pyrus calleryana 320 38.1 1.565 0.543 0.2078 0.878 0.24 0.44|Quercus alba 46 94.7 1.439 0.687 0.3317 0.753 0.19 0.46|Quercus ilex 62 56 1.006 0.671 0.3169 0.749 0.19 0.43|Quercus laurifolia 144 84.9 1.771 0.519 0.4115 0.696 0.21 0.47|Quercus macrocarpa 33 56.1 1.475 0.619 0.2076 0.887 0.16 0.39|Quercus nigra 111 82 1.966 0.537 0.5505 0.632 0.17 0.45|Quercus palustris 99 67.9 1.296 0.657 0.3455 0.742 0.24 0.45|Quercus phellos 125 76.2 1.546 0.611 0.301 0.774 0.20 0.44|Quercus rubra 322 84.6 1.582 0.606 0.3909 0.724 0.18 0.50|Robinia pseudoacacia 93 74.9 2.08 0.518 1.014 0.405 0.21 0.47|Samanea saman 61 108 1.244 0.553 0.2284 0.856 0.36 0.48|Schinus molle 34 82.4 2.29 0.385 0.6411 0.543 0.22 0.35|Schinus terebinthifolia 65 49.4 1.815 0.382 0.4182 0.626 0.35 0.44|Searsia lancea 30 38 1.865 0.362 0.4638 0.621 0.30 0.46|Sequoia sempervirens 110 99.8 1.072 0.724 0.3606 0.594 0.12 0.31|Swietenia mahagoni 53 93 0.8482 0.665 0.1992 0.801 0.33 0.48|Tabebuia heterophylla 35 54.9 1.121 0.588 0.1937 0.787 0.38 0.48|Tilia americana 170 64.8 1.326 0.637 0.2546 0.787 0.18 0.49|Tilia cordata 188 57.1 1.496 0.591 0.2518 0.791 0.20 0.49|Triadica sebifera 38 48 1.921 0.446 0.4117 0.643 0.29 0.47|Ulmus alata 32 52.5 1.777 0.621 0.4472 0.684 0.20 0.47|Ulmus americana 228 93.5 2.111 0.531 0.3817 0.722 0.25 0.47|Ulmus parvifolia 158 50.4 1.407 0.591 0.5325 0.696 0.23 0.45|Vachellia farnesiana 26 26 1.21 0.542 0.5003 0.598 0.36 0.44|Zelkova serrata 110 57.4 1.496 0.575 0.4253 0.718 0.21 0.48`.split('|').map(s=>{const p=s.split(' '),v=p.slice(2).map(Number);return[p[0]+' '+p[1],{n:v[0],D:v[1],ha:v[2],hb:v[3],ca:v[4],cb:v[5],b:v[6],m:v[7]}]}));
// Outlines drawn from reference descriptions and pictures of grown trees; after the outline a planted size, height x crown, and changes to the branching
const T=`Plumeria rubra:.14 .50 2.5 2.6 4.2x5.4 | trunk=.16,n=5,a0=68,a1=30,dense=.085
Persea americana:.12 .5 2.2 2.4 10x8.5
Robinia pseudoacacia:.24 .56 2 2 13x9 | trunk=.6,n=12
Handroanthus impetiginosus:.26 .58 2.1 1.9 9x8.5 | trunk=.42,n=9
Melia azedarach:.24 .66 2.4 1.8 9x10 | trunk=.32,n=7,a0=56,a1=26
Ligustrum lucidum:.12 .52 2.2 2.3 6.5x5.5 | trunk=.34,n=10
Morus alba:.18 .54 2.4 2.1 8.5x9.5 | trunk=.28,n=8
Murraya paniculata:.05 .5 2.3 2.4 3x2.6
Ixora coccinea:.03 .5 2.3 2.5 1.5x1.4
Lagerstroemia indica:.22 .66 2.2 1.8 5x4.6
Ficus carica:.06 .5 2.2 2.3 4.2x4.8 | trunk=.16,n=7,a0=54,a1=26
Schotia latifolia:.18 .5 2.3 2.2 7x7.5
Calpurnia aurea:.2 .58 2 1.9 3.8x3.2 | n=8,weep=.05
Vachellia robusta:.3 .66 2.1 1.8 10x10 | trunk=.34,n=9
Senegalia burkei:.34 .72 3 1.8 11x12 | trunk=.4,n=9
Senegalia caffra:.24 .62 2.1 1.9 7x7 | trunk=.36,n=8,weep=.06
Faidherbia albida:.2 .6 2.2 2 15x17 | trunk=.34,n=9
Albizia adianthifolia:.52 .86 4.6 1.5 12x15 | trunk=.5,n=7
Albizia julibrissin:.34 .78 3.4 1.6 7x9 | trunk=.32,n=6
Spathodea campanulata:.24 .5 2 2.1 13x9 | trunk=.7,n=14
Fraxinus velutina:.2 .52 2.1 2.1 11x9
Carya illinoinensis:.18 .56 2.1 1.9 18x15 | trunk=.66,n=16
Schefflera actinophylla:.24 .62 2.0 2.4 7x5.5 | trunk=.45,fork=.9,main=4,a0=62,a1=24,sub=3,lobes=17,lobe=.22,gap=1.5,airy=.9,dense=.10,clump=.2
Ceiba speciosa:.3 .6 2.2 1.9 13x11 | trunk=.62,n=11
Olinia ventosa:.2 .54 2.1 2.1 11x8
Rothmannia globosa:.16 .5 1.9 2 5.5x3.4
Mimusops zeyheri:.16 .52 2.4 2.2 9x9
Ficus lyrata:.24 .58 2.1 2 8x6.5
Magnolia soulangeana:.12 .54 2.1 1.9 5x5 | trunk=.22,n=8
Morus nigra:.18 .52 2.5 2.2 7x8 | trunk=.26,n=8
Croton gratissimus:.26 .62 1.9 1.8 5.5x4 | trunk=.6,n=10
Paulownia tomentosa:.24 .56 2.2 2 11x10 | trunk=.44,n=9
Catalpa bignonioides:.2 .52 2.3 2.1 10x10.5 | trunk=.4,n=9
Berchemia zeyheri:.22 .56 2.2 2 7x6.5
Leucosidea sericea:.08 .56 2 1.9 3.6x3.4 | wob=.3
Sideroxylon inerme:.08 .48 2.9 2.5 7x10 | airy=.16,clump=.22,wob=.36,n=6,trunk=.22
Olea europaea:.16 .5 2.3 2.3
Olea:.15 .5 2.3 2.2
Olea capensis:.15 .5 2.3 2.2 10x8
Podocarpus:.1 .36 1.5 2.5 | trunk=.9,n=24,a0=74,a1=40
Podocarpus latifolius:.14 .46 2 2.3 10x9 | trunk=.42,fork=.55,main=5,clump=.5,wob=.3,airy=.4
Podocarpus henkelii:.06 .3 1.35 2.9 | trunk=.93,n=28,a0=84,a1=44
Afrocarpus falcatus:.16 .5 2.1 2.3 16x11.5
Harpephyllum caffrum:.15 .50 2.6 2.9 12x12 | airy=.12,clump=.55,trunk=.40,n=11,a0=60,a1=22,bend=.6,squash=1.3,up=.34,lobes=78,lobe=.165
Ekebergia capensis:.18 .52 2.7 2.6 12x11.5 | airy=.18
Trichilia emetica:.14 .48 2.4 2.9 12x12
Trichilia:.14 .47 2.4 2.9
Celtis africana:.2 .52 2.3 2.2 12x12 | trunk=.42,n=12,a0=62,a1=28
Celtis:.2 .5 2.2 2.2
Searsia lancea:.16 .48 2.4 2.8 | weep=.2,trunk=.28,n=9,bend=-.1
Searsia pendulina:.15 .48 2.3 3 | weep=.34,trunk=.3,n=9,bend=-.15
Searsia lucida,Searsia glauca,Searsia crenata:.01 .46 2.3 3.2
Searsia:.1 .48 2.3 2.7
Virgilia oroboides,Virgilia:.12 .42 2.1 2.6 9x8 | airy=.14,clump=.4
Kiggelaria:.15 .5 2.2 2.3
Cunonia:.14 .44 1.9 2.3
Rapanea melanophloeos:.12 .45 1.7 2.3 8x5
Curtisia dentata,Curtisia:.14 .4 1.6 2.4 9x5.5
Ilex mitis:.15 .45 1.8 2.3 12x8.5
Halleria:.05 .52 2.3 2.5
Dais:.2 .6 2.7 2 | trunk=.34,n=8,a0=54,a1=24
Calodendrum capense,Calodendrum:.2 .5 2.5 2.4 8x8 | trunk=.42,n=11
Erythrina caffra:.2 .54 2.6 2.1 11x12.5 | trunk=.28,fork=.65,main=6,wob=.36,clump=.4
Erythrina lysistemon:.22 .56 2.4 2 8x8.5 | trunk=.28,fork=.65,main=5,wob=.36,clump=.45,airy=.6
Erythrina:.22 .56 2.6 2
Vachellia karroo:.16 .54 2.3 1.9 6.5x7.6 | trunk=.3,fork=.5,main=5,airy=.8,clump=.55,lay=.5,wob=.34,dense=.66
Vachellia xanthophloea:.40 .60 2.9 2.2 14x13 | trunk=.36,fork=.5,n=5,main=4,sub=5,airy=.8,clump=.8,lay=.95,dense=.72,wob=.3,a0=60,a1=30
Vachellia tortilis:.78 .4 2.4 4 5.5x10 | trunk=.3,fork=.8,main=6,airy=.8,clump=.55,lay=1,dense=.7,wob=.3,hem=.03
Vachellia erioloba:.24 .54 2.6 2.1 | bend=-.15
Vachellia sieberiana:.6 .42 2.5 3 | trunk=.3,fork=.7,main=6,airy=.75,clump=.4,lay=1,dense=.8,wob=.3,hem=.08
Vachellia:.3 .6 2.7 1.7
Senegalia galpinii:.2 .54 2.4 2
Senegalia:.3 .62 2.8 1.7
Albizia:.36 .68 3.2 1.5
Acacia:.18 .46 2.1 2.2
Combretum erythrophyllum:.12 .52 2.4 2.5
Combretum:.16 .52 2.2 2.2
Searsia lancea:.2 .45 2.1 2.3 6x6.6 | trunk=.28,fork=.7,main=5,airy=.75,clump=.7,weep=.16,dense=.68,wob=.36
Schotia:.12 .5 2.4 2.7
Bolusanthus:.2 .42 1.6 2.5
Tarchonanthus camphoratus,Tarchonanthus:.06 .52 2.1 2.5 5x4.5
Brachylaena:.06 .45 1.9 2.6
Buddleja saligna:.06 .48 2.1 2.8 | weep=.1
Buddleja:.02 .5 2.1 2.2
Dodonaea:.02 .48 2.1 2.7
Syzygium cordatum:.18 .5 2.5 2.5
Syzygium paniculatum:.06 .38 1.7 2.9 9x5.5
Syzygium:.12 .46 2.1 2.5
Leucadendron argenteum:.16 .40 1.8 2.3 7x4.4 | trunk=.7,n=13,a0=46,a1=26,airy=.22,clump=.5
Leucadendron:.02 .56 2.3 2.2
Leucospermum conocarpodendron:.1 .5 2.8 2.8
Leucospermum cordifolium:.02 .38 2.1 2.6 1.3x1.8
Leucospermum:.02 .42 2.5 3.2
Protea nitida:.24 .56 2.3 1.9
Protea cynaroides:.01 .55 2.2 2
Protea:.02 .5 2.3 2.4
Portulacaria:.01 .42 2.1 2.6 2.2x2.6 | clump=.5,airy=.5,wob=.4
Aloidendron dichotomum:.44 .5 2.7 2.1 5x4.5
Aloidendron:.42 .52 2.6 2.1
Carissa:.01 .38 2.1 2.7 1.8x2.3
Tecoma:.01 .5 2.2 2.4
Tecomaria:.01 .42 1.95 2.1 2.3x2.8 | airy=.6,clump=.3
Plumbago:.01 .4 1.9 2.1 1.7x2.5 | airy=.5,weep=.08
Cussonia:.52 .5 2.5 2.4 | trunk=.62,n=7,a0=50,a1=20,lobes=9,lobe=.42,gap=1.3,limbs=4,pads=3,pad=1.5
Dombeya:.2 .52 2.3 2.2
Ziziphus:.18 .5 2.3 2.4 | bend=-.35
Pappea:.15 .52 2.5 2.5
Peltophorum:.22 .55 2.6 2.1 | trunk=.32,n=8,a0=62,a1=32
Ficus natalensis,Ficus lutea:.14 .48 2.5 2.7 | trunk=.24,fork=.6,main=6,clump=.2,wob=.34
Ficus sur,Ficus sycomorus:.16 .5 2.5 2.4
Ficus benjamina:.14 .48 2.7 3.1
Ficus elastica:.1 .48 2.5 2.8
Ficus:.14 .49 2.6 2.7
Mimusops:.1 .5 2.5 2.7
Apodytes:.14 .48 2.2 2.4
Nuxia:.15 .48 2.1 2.3
Ptaeroxylon:.18 .42 1.6 2.3
Rothmannia,Heteropyxis:.17 .44 1.9 2.3
Pittosporum:.12 .48 2.2 2.5
Euclea,Gymnosporia,Maytenus,Morella,Cassine:.02 .46 2.15 2.5
Salix mucronata:.12 .5 2.1 2.5 | weep=.14
Salix babylonica:.36 .32 1.9 2.2 10.5x11.5 | trunk=.4,fork=.85,main=6,weep=.62,clump=.4,wob=.3,wild=.5
Salix:.12 .48 2.1 2.4
Kigelia:.18 .5 2.4 2.4
Adansonia:.42 .42 2 2.3 | trunk=.62,fork=1.1,main=8,eq=.8,a0=80,a1=30,wob=.42,clump=.25,sway=.012
Diospyros:.15 .48 2.3 2.5
Brabejum:.04 .5 2.3 2.7
Quercus robur:.13 .42 2.3 2.3 16x20 | thru=.85
Quercus palustris:.12 .24 1.32 2.8 | trunk=.92,n=30,a0=100,a1=46,bend=.05,lobes=70,lobe=.17
Quercus phellos:.16 .34 1.7 2.5
Quercus ilex:.14 .5 2.5 2.6
Quercus suber:.2 .5 2.4 2.3 10x10
Quercus:.18 .46 2.2 2.3
Platanus:.2 .46 2.1 2.4
Jacaranda:.24 .52 2.3 1.9 | trunk=.28,fork=.75,main=5,wob=.4,clump=.55,lay=.5
Tipuana:.24 .58 2.9 2.1
Schinus molle:.1 .48 2.3 3.4 | weep=.34
Schinus terebinthifolia:.16 .5 2.4 2.6 | weep=.03
Liquidambar:.16 .3 1.3 2.7 | trunk=.95,n=34,a0=72,a1=38,dome=.03
Populus nigra:.1 .46 1.9 2.4
Populus simonii:.15 .42 1.6 2.3
Populus:.16 .48 2 2.2
Betula pendula:.14 .36 1.35 2.2 | clump=.5,airy=.82,dome=.06,weep=.14
Betula:.14 .36 1.35 2.2 | clump=.45,airy=.8,dome=.2
Liquidambar styraciflua:.13 .34 2.1 2.7 15x9.5 | trunk=.88,n=26,a0=78,a1=30,airy=.08,clump=.35
Platanus acerifolia:.18 .46 2.2 2.8 17x15 | trunk=.55,fork=.9,main=5,a0=72,a1=26,airy=.16,clump=.4
Delonix regia:.30 .48 2.7 2.7 8.5x13.5 | trunk=.30,fork=.9,main=6,a0=84,a1=34,lay=.9,airy=.4,clump=.5
Acer palmatum:.15 .48 2.4 2.8 4.5x5.8 | trunk=.16,fork=.8,main=6,lay=1,airy=.3,clump=.75,wob=.32
Acer:.17 .46 2.2 2.3
Fraxinus:.18 .48 2.2 2.2
Ulmus parvifolia:.2 .58 2.5 1.9
Ulmus:.2 .6 2.4 1.7
Zelkova:.2 .64 2.4 1.55
Cinnamomum:.16 .44 2.1 2.2 15x18 | clump=.45,lay=.55,airy=.55
Magnolia grandiflora:.07 .34 1.45 2.7 11x8.5 | trunk=.9,n=24,a0=74,a1=40,dome=.13,clump=.2
Magnolia:.1 .5 2.2 2.3
Lagerstroemia:.22 .64 2.4 1.55 | trunk=.12,n=6,a0=32,a1=14
Prunus cerasifera:.2 .56 2.4 2
Prunus serrulata:.22 .64 2.5 1.6 | trunk=.24,n=7,a0=48,a1=26
Prunus:.18 .52 2.3 2.2
Citrus:.12 .5 2.5 2.6
Eriobotrya:.18 .52 2.5 2.5 | trunk=.3,n=8,a0=58,a1=26
Mangifera:.12 .46 2.5 2.9 | airy=.16,clump=.22,dense=1.35
Persea:.14 .48 2.2 2.5
Eucalyptus globulus:.34 .55 1.9 1.8
Eucalyptus camaldulensis:.18 .50 2.3 2.7 22x21 | trunk=.32,fork=.7,main=5,a0=78,a1=32,airy=.8,clump=.9,dense=.8,wild=1.4,wob=.4,weep=.06
Eucalyptus cladocalyx:.46 .66 2.7 1.5 24x13 | trunk=.5,n=7,a0=36,a1=18,lobes=20,lobe=.24,gap=1.4,squash=.6
Eucalyptus:.3 .57 2.2 1.8
Corymbia ficifolia:.22 .52 2.5 2.4
Corymbia:.34 .58 2.3 1.8
Callistemon viminalis:.14 .5 2.3 2.9 5.5x4.8 | weep=.32
Callistemon:.12 .5 2.2 2.5
Melaleuca:.18 .45 1.8 2.4
Metrosideros:.12 .5 2.6 2.6 | trunk=.16,n=7,a0=48,a1=22
Pinus pinea:.6 .34 2.2 5 14x13 | trunk=.62,fork=1,main=8,eq=.8,a0=56,a1=36,hem=.05,clump=.4
Pinus pinaster:.42 .4 1.9 2.4 18x9
Pinus radiata:.16 .24 1.45 2.8
Pinus halepensis:.24 .5 2.2 2.2
Pinus canariensis:.12 .16 1.12 2.8
Pinus sylvestris:.32 .5 2.2 2.1
Pinus brutia:.2 .4 1.9 2.3
Pinus:.12 .16 1.15 2.8
Cupressus sempervirens:.02 .36 1.45 4
Cupressus macrocarpa:.08 .3 1.7 2.9
Cupressus:.05 .22 1.3 3.2
Juniperus:.02 .3 1.5 3.2
Thuja,Chamaecyparis,Cupressocyparis:.02 .14 1.2 3.5
Casuarina:.18 .38 1.55 2.4
Allocasuarina:.18 .46 1.9 2.3
Araucaria heterophylla:.05 .05 1.02 3.5 22x9.5
Araucaria araucana:.12 .2 1.5 2.6
Araucaria:.06 .1 1.1 3.2 
Cedrus deodara:.06 .08 1.08 3.4 20x12 | n=74,a0=92,a1=64,bend=-.3,rag=.7
Cedrus atlantica:.07 .13 1.2 3.2 18x11 | n=48
Cedrus libani:.14 .5 3.2 3 18x18
Picea,Abies,Pseudotsuga:.03 .06 1.02 3.4
Tsuga:.04 .1 1.15 3.2
Larix:.08 .1 1.1 3
Taxodium,Metasequoia:.07 .12 1.12 3.2 | n=105
Sequoia,Sequoiadendron:.08 .12 1.15 3.2
Taxus:.02 .4 1.9 3
Delonix:.44 .45 2.5 3 9x12.5 | trunk=.3,fork=.6,main=5,lay=.8,clump=.45,wob=.36,hem=.1
Bauhinia variegata:.18 .54 2.3 2.1 7x7.5
Bauhinia:.2 .52 2.4 2.3
Brachychiton acerifolius:.16 .32 1.5 2.5 13x6 | trunk=.92,n=22,a0=70,a1=40
Brachychiton:.2 .42 1.8 2.4
Grevillea robusta:.16 .35 1.5 2.4 | trunk=.92,n=24,a0=70,a1=42
Morus:.18 .5 2.4 2.5
Melia:.24 .58 2.6 2
Ceratonia:.16 .5 2.5 2.7
Gleditsia:.22 .56 2.3 1.9
Robinia:.24 .52 2 2
Pyrus calleryana:.16 .36 1.7 2.5
Ginkgo:.18 .42 1.6 2.1
Tilia:.14 .35 1.6 2.7
Carpinus:.14 .42 1.8 2.4
Fagus:.12 .42 2.1 2.8
Alnus glutinosa:.14 .38 1.6 2.4 15x8.5
Camellia japonica:.05 .44 2.2 2.4 3.2x2.5
Alnus:.14 .36 1.5 2.4
Koelreuteria:.22 .54 2.4 2.1
Pistacia:.2 .54 2.4 2.1
Cercis siliquastrum:.14 .54 2.3 2 7.5x8
Cercis:.16 .54 2.3 2.1
Parkinsonia:.22 .56 2.4 2
Plumeria:.26 .5 2.2 1.8 4x4.6 | trunk=.2,fork=.9,main=5,eq=1,dense=.028,wob=.4,wild=.4,skin=.9
Nerium:.01 .62 2.2 1.55 3x3 | a0=34,a1=10,airy=.4
Hibiscus:.02 .48 2.1 2.3
Buxus:.01 .4 2.1 2.5 | full=1,wob=.2
Aesculus:.14 .42 2.2 2.8
Liriodendron:.15 .4 1.7 2.5
Lophostemon:.2 .48 2.1 2.5
Rosa,Salvia:.01 .56 2.4 2.1
Lavandula:.01 .34 2.05 2.8 | full=1,a0=44,a1=8
Salvia rosmarinus:.01 .42 2.1 2.4 | full=1,a0=40,a1=8,airy=.45
Rosmarinus officinalis:.01 .42 2.1 2.4 | full=1,a0=40,a1=8,airy=.45
Westringia,Coleonema,Metalasia,Phylica,Erica:.01 .46 2.1 2.2 | full=1`;
const S=new Map;for(const r of(T+'\n'+SHAPER+'\n'+SHAPEG+'\n'+SHAPEW).split('\n')){const i=r.indexOf(':'),[a,f]=r.slice(i+1).split('|'),w=a.trim().split(/\s+/),e={b:+w[0],m:+w[1],u:+w[2],l:+w[3]};if(w[4]){const[h,c]=w[4].split('x').map(Number);e.H=h;e.W=c}if(f)e.arch=Object.fromEntries(f.trim().split(',').map(s=>{const[k,v]=s.split('=');return[k,+v]}));for(const n of r.slice(0,i).split(','))S.set(n.trim(),e)}
// by crown kind, for every other plant
export const SILD={round:[.14,.48,2.2,2.3],spread:[.18,.48,2.6,2.6],oval:[.12,.42,1.9,2.3],vase:[.2,.64,2.4,1.55],column:[.04,.45,2.6,3.4],cone:[.05,.1,1.08,3],open:[.34,.57,2.3,1.8],weep:[.08,.47,2.4,3.1],flat:[.42,.66,3.3,1.6],bush:[.01,.42,2.1,2.5]};
export const silK=k=>{const d=SILD[k]||SILD.round;return{b:d[0],m:d[1],u:d[2],l:d[3]}};
export const measured=n=>U.get(n)||null;
// How the wood of a plant is built. rad: a short stout stem that sends out limbs in every direction, from level to upright, the way oaks, figs and coral trees
// stand in the open; the first number is where the stem ends, as a share of the height. The second number is how crooked the wood is: 0 straight, 1 like an oak.
const WAY=new Map(`Quercus robur .42 .95|Quercus ilex .40 1|Quercus suber .42 1.15|Quercus palustris 0 .45|Quercus phellos 0 .5|Quercus .44 .85|Olea .36 1.2|Ficus benjamina .36 .7|Ficus carica 0 1.1|Ficus lyrata 0 .7|Ficus .38 .85|Cinnamomum .42 .85|Erythrina .37 1|Vachellia karroo .42 1.1|Vachellia erioloba .42 1.15|Vachellia nilotica .40 1.1|Vachellia robusta .44 .9|Vachellia xanthophloea 0 .75|Vachellia 0 1|Senegalia 0 1|Schotia .36 1|Kigelia .42 .9|Mangifera .38 .7|Ceratonia .32 1.1|Castanea .44 .8|Juglans .42 .8|Celtis .44 .8|Platanus .52 .9|Aesculus .55 .6|Sclerocarya .46 .95|Trichilia .40 .8|Ekebergia .42 .8|Harpephyllum .42 .7|Syzygium cordatum .40 1|Acer palmatum 0 1.1|Acer pseudoplatanus .46 .6|Acer campestre .42 .8|Peltophorum .42 .8|Morus .34 1|Arbutus .30 1.25|Sideroxylon .32 1.15|Calodendrum .42 .7|Combretum .36 1|Tipuana 0 .85|Colophospermum .40 1|Berchemia .42 .9|Pappea .34 1.1|Samanea .40 .9|Persea .40 .8|Albizia 0 .9|Delonix 0 .9|Betula 0 .4|Fagus 0 .5|Populus 0 .35|Eucalyptus 0 .7|Corymbia 0 .7|Jacaranda 0 .9|Salix 0 .7|Tilia 0 .5|Liriodendron 0 .4|Liquidambar 0 .4|Zelkova 0 .55|Ulmus 0 .7|Fraxinus 0 .55|Pinus pinea 0 .9|Pinus 0 .5|Adansonia 0 .8|Cussonia 0 .8|Dombeya 0 1.1|Ziziphus 0 1.1|Prunus 0 .8|Malus 0 1.1|Punica 0 1|Robinia 0 1.1|Gleditsia 0 .8|Aloidendron 0 .5|Dracaena 0 .4`.split('|').map(r=>{const m=/^(.*) (\S+) (\S+)$/.exec(r);return[m[1],{t:+m[2],k:+m[3]}]}));
// how ridged and how knotted the wood is, 0 to 1. What is not listed is a little of both.
const SKIN=new Map(`Carpinus 1 .1|Ficus .85 .4|Ficus benjamina .45 .1|Erythrina .15 .75|Olea .85 .8|Sideroxylon .45 .6|Vachellia .35 .3|Vachellia erioloba .5 .5|Senegalia .4 .3|Quercus .25 .4|Quercus suber .15 .5|Platanus .15 .5|Punica .7 .5|Buddleja .6 .3|Taxus .95 .3|Juniperus .8 .4|Cupressus .5 .15|Lagerstroemia .75 .15|Robinia .55 .3|Betula .05 .25|Fagus .08 .12|Eucalyptus .10 .22|Corymbia .10 .25|Jacaranda .15 .2|Populus .12 .3|Salix .35 .45|Podocarpus .5 .15|Afrocarpus .55 .15|Adansonia .32 .35|Citrus .5 .2|Schotia .4 .5|Celtis .3 .25|Tilia .2 .5|Aesculus .3 .5|Juglans .3 .35|Morus .3 .6|Combretum .4 .5|Ziziphus .4 .4|Metrosideros .5 .4|Arbutus .6 .4|Acer palmatum .2 .15|Acer .2 .3|Magnolia .15 .2|Plumeria .05 .3|Delonix .3 .3|Tipuana .3 .35|Syzygium .4 .3|Euclea .6 .4|Dovyalis .6 .3|Calodendrum .35 .2|Harpephyllum .3 .3|Pinus .06 .35|Araucaria .02 .1|Liquidambar .1 .2|Aloidendron .3 .1|Cussonia .15 .4`.split('|').map(r=>{const m=/^(.*) (\S+) (\S+)$/.exec(r);return[m[1],{flu:+m[2],kno:+m[3]}]}));
export const wayOf=n=>{const g=n.split(' ')[0],w=WAY.get(n)||WAY.get(g),k=SKIN.get(n)||SKIN.get(g);return w||k?{...(w?{crook:w.k}:{}),...(k||{}),...(g==='Adansonia'?{hold:.08}:{}),...(w?.t?{rad:1,trunk:w.t,wild:1.12,lop:.6}:{})}:null};
// the outline for a plant; `own` tells whether the species or its genus is in the table
export const silOf=(n,kind)=>{const s=S.get(n),g=S.get(n.split(' ')[0]),u=U.get(n),e=s||g;const w=wayOf(n);if(e)return{...e,...(w?{arch:{...w,...e.arch,...(w.rad&&!e.arch?.rad?{trunk:w.trunk}:{})}}:{}),H:s?.H,W:s?.W,own:s?2:1};const d=silK(kind);if(w)d.arch=w;if(u)d.m=/cone|column/.test(kind)?d.m:u.m;return{...d,own:u?1:0}};
// half width at t, the height within the crown from 0 to 1; the widest point is 1
export const silW=(s,t)=>{if(t<=0||t>=1)return 0;const x=t>s.m?(t-s.m)/(1-s.m):(s.m-t)/s.m,p=t>s.m?s.u:s.l;return Math.pow(Math.max(0,1-Math.pow(x,p)),1/p)};
