## 1.1.064

MOT Flora and MOT Studio Render work together again, now as two programs.
- "To MOT Forge" and "To the Workspace" in MOT Flora bring the plant or picture here. If this program is closed, they wait and arrive when you open it.
- MOT Flora can follow the scene of MOT Forge: every change you make here appears there.
- This needs the newest MOT Flora.

## 1.1.063

Tidy model lists, in the Image Generator, the Video Generator and the Film Studio.
- Models stand under their maker, newest first, with short names and the largest size (and longest clip) on the right.
- Older, special and double models are folded away. "Show all models" at the bottom brings them back. Your saved cards keep the model they had.
- The same model from OpenRouter and Comfy is one line now. It runs on OpenRouter first, and on Comfy for what OpenRouter does not take.
- Wan 2.7 and HappyHorse are one line each, for words alone, a start picture or references. Wan 2.7, Wan 3.0 and HappyHorse were sending the start picture in a way Comfy refuses; that is fixed, and Wan 3.0 takes an end frame and references.

Kling 4.5 Preview: reference to video.
- Connect up to 9 pictures and choose References. Type @ in the prompt to name a picture. A picture you do not name is still sent along as a reference.
- Kling takes a start / end frame or reference pictures, not both. Reference clips still need Kling 4.0.
- The 480p draft and its 1080p final work with references too, at the same price per second.

## 1.1.062

Newest AI models, checked against the live lists of OpenRouter and Comfy on 1 January 2027.
- New pictures: Nano Banana 3 (up to 8K), Nano Banana 2.1, Nano Banana 2 Lite, Qwen Image 3.5, 3.0 Pro and 3.0, Kling Image 4.0, Grok Imagine Image 2.0.
- New video: Seedance 2.6 and 2.6 Flash, MiniMax H3 in the cloud, Grok Imagine Video 1.5 Lite, PixVerse V7 and V6 Max, FLUX 3 Max, H3 Max.
- 4K added for Veo 3.1, Veo 3.1 Fast, Kling 3.0, Seedance 2.0 and LTX 2.5 Fast; 1080p for Grok Imagine Video 1.5.
- Writing assistant: Claude Sonnet 5.6 and Opus 5.6, GPT-6.2 and 6.3, and Gemini 3.8 Flash can be picked. The defaults stay as they were.

Prices corrected.
- The price of a picture on OpenRouter now follows the size you choose and the pictures you send along. It used to show the cheapest size for every size.
- Models that charge per token (Nano Banana, GPT Image, MiniMax H3 Image) now show a price. Where the price cannot be known before, the card shows what the last run cost.
- FLUX 3.1 Video, Muse Video 2 and Gemini Omni now show a price. A start picture is no longer counted as a paid reference on MiniMax H3.
- Kling 4.0, 4.0 Flash and 4.5: the prices shown when Comfy gives no quote now follow Comfy's published list.

Also fixed.
- GPT Image 2.5 and 2.6, FLUX 3, Muse Image, MiniMax H3 Image and others left out your reference pictures on Comfy.
- FLUX 3.1 Image with reference pictures stopped with an error on Comfy.
- LTX 2.5 made 1080p whatever size you chose.
- A size, or loose reference pictures, that OpenRouter does not take for a video model now goes to Comfy when you have a Comfy key.

## 1.1.061

MOT Flora is no longer part of MOT Studio Render. It is a program of its own now.
- The MOT Flora tab and the Tree modeller entry under Capture & media are gone.
- The installer is smaller, because the plant library and the web engine that only Flora used are no longer in it.
- The plants you saved are not touched: they stay in the MOT_Studio_Render folder, under flora.

## 1.1.060

Crash fixed: MOT Flora opened the last plant again at every start. A very heavy scene (a 28 m fig, two trees, detail 2) asked the graphics card for 120 million triangles in every picture, and the program could stop, start again and stop again.
- The live view now keeps to what a card can draw. Exports and final pictures keep every leaf.
- If the program did not close normally, the next start shows your plant with fewer leaves; after several stops it starts with a new plant, and Undo brings yours back.
- program_crash.log in the MOT_Studio_Render folder now says where the program stood if it ever stops by itself.

MOT Flora, plant from a photo: the program now looks at its own result through the camera of the photo and corrects it.
- Trees: more of the visible branches, crowns that fill the outline up to the top, as many leaves as it takes, light and colour from the photo cell by cell.
- Palms: every frond gets its own direction, bend and length from the photo. Aloes: every leaf its own direction.
- Hedges and bushes behind the tree are no longer taken for leaves.
- A photo tree that is saved and opened again keeps all its branches (only the first 40 were kept).

## 1.1.059

MOT Flora, plant from a photo:
- A new way to find the trunk, made on real photos: everything that does not look like what stands beside it at the same height. The full width, the lean and the foot are right on patchy bark, in half sun and in front of dark trees.
- A trunk no longer turns thin where it goes in among the leaves; it thins out little by little, and forks low down in the photo are kept.
- The light tops of the leaf clumps and the dark hollows between them stand where they stand in the photo.
- Branches that run from one crossing to the next are found too.
- The bark is compared with the photo and corrected, as the leaves already were.

## 1.1.058

MOT Flora, plant from a photo, more accurate:
- Both edges of the trunk are followed one by one, so a trunk that is half in the sun and half in shade gets its full width, with its own foot.
- Limbs in front of dark trees are now found: the program learns the colour of this tree's own wood from the photo. Treelines, lawns and trees behind are no longer taken for branches.
- No more pinched trunks at the fork, false stubs, hooks or sawn-off limbs.
- The leaves get the colour of the photo: the program compares its own picture with the photo and corrects the difference. The bark takes the tone of the photo too.
- No leaves outside the outline of the photo, and none hanging in front of the bare trunk.
- Palms, aloes, grasses and big-leaved plants: trees behind are cut away better, and the search for the right shape goes further.

## 1.1.057

MOT Flora, plant from a photo, made again for accuracy:
- Two photos of the same tree can be used: one with leaves for the outline, the gaps, the leaves and the colour, and one without leaves for the trunk and every branch that shows, with its thickness. One photo is enough.
- What is measured stays as measured: the lean and thickness of the trunk, the place and the bends of the limbs. Seen from where the photo was taken, each branch stands where it stands in the photo.
- The trunk is found at several widths and the clearest one is used, also when it is pale or half in the sun. A second stem from the same foot is taken over.
- Any plant, not only trees: palms, grasses, aloes, ferns and big-leaved plants are looked up in the plant list, with their own leaves, and their height, spread, droop and number of leaves are fitted to the photo.
- Flowers in the photo switch the flowers of the species on.
- New: Draw limb, to add a branch that was missed; Erase takes one away. Stand where the photo was taken, and a slider that lays the photo over the tree.

## 1.1.056

MOT Flora, tree from a photo:
- The crown now grows with the same rules as every other tree here, inside the outline of the photo, and leaves the sky gaps open. The heavy, knobbly limbs are gone.
- The trunk keeps its lean and thickness, also when one side stands in the sun. Clear main limbs are taken over.
- Better cut-out when other trees stand behind. A light strip of ground under the crown no longer counts as leaves.
- Leaf colour is read from the lit, green parts of the photo.

## 1.1.055

MOT Flora:
- Tree from a photo: the cut-out step is new. It finds the trunk first and then the crown, so the hills and trees behind stay out. The new tree takes over the outline, the trunk line and thickness, the main limbs that show, and the gaps. Limbs that the photo does not show are grown towards the leaf masses at a natural angle, and taper to their tips.
- Simple screen: the tabs and view buttons used most stay in sight, the others wait behind More. Long panels fold. From a photo is at the top. One click for Dry, Raining, After rain, Snow, Dusty or Drought.
- USD with wind: Houdini no longer draws the bones as white wedges over the plant.
- African trees: new outlines for fever tree, white milkwood, silver tree and Cape ash, silver leaves on the silver tree, and long hanging fruit on the sausage tree.
- Mended: the word Growing could stay in view after a tree was grown from a photo.

## 1.1.054

MOT Flora:
- Lighter scenes: leaves, flowers, ferns and mushrooms that are far from the eye are drawn with fewer triangles, by themselves. An oak at normal distance needs about a tenth of the triangles for its leaves. Exports and the path tracer keep everything.
- New: Export Alembic, under Weather, for Houdini, Maya and Cinema 4D. The wood moves as points, the leaves ride on their limbs. Colour pictures are in the pack.
- Snow has weight: limbs sink under it, thin and long ones most. It shows in pictures and exports.
- New: Rain. It falls in the view, drops hit the leaves and make them dip, the crown gets heavy and sinks, drops fall from the tips, and the limbs come up again when it stops. Press Wind to see it move. In the wind exports the limbs and leaves move with the rain; the falling drops are not in the files.
- Trees and shrubs with large leaves have fewer and thicker twigs, as in nature, with their leaves at the ends. The bare thickets low in the crown are gone (velvet tree, rose of Venezuela, cacao, fiddle-leaf fig and others).
- Thick lianas lean, swing and loop, and reach the ground. The bird's nest fern has its brown heart with rolled-up young fronds.
- Mended: palms lost their fronds in a gale; now only a few go in a storm or a hurricane. Snow could stay behind after it was switched off.

## 1.1.053

MOT Flora: tree sway from measured trees.
- Pines, spruces, firs and other conifers sway by the rules found on 602 measured conifers, and pines have their own slower one.
- The stiffness of green wood is the measured one for 13 species, among them Scots pine, Norway spruce, Douglas-fir, lime, red oak, red maple and sugar maple.
- The flamboyant sways as measured trees do, and trees with wide umbrella crowns sway slower.
- With the wind on, stop the mouse on the wind button to read whether the sway of this plant was measured or worked out.

## 1.1.052

MOT Flora: wind for every kind of plant, and leaves that flutter in the exports.
- Mended: limbs could swing too fast and too far in the wind, because each piece of a limb amplified the one before it. No limb tip outruns the wind any more, in the view and in the exports.
- Palms: the trunk, every frond and the leaflets move by themselves.
- Grasses, reeds, ferns and big leaves: every blade bows from its foot and swings at the beat of its own length. Grass follows field measurements: about once a second at 1 m, slower when taller.
- Up to eight trees standing next to the plant now have limbs of their own that move, in the view and in the USD wind export.
- Leaves in USD and GLB wind exports now flutter by themselves, by leaf kind and with the gusts.
- Mended: in the USD wind export a piece of bark could still stretch between two limbs.

## 1.1.051

MOT Flora: the wind by thickness of wood and by kind of leaf.
- Every main limb now moves by itself, by its own length, thickness and wood. A thick bough hardly bends and swings slowly. A long thin branch bends far. Twigs quiver fast.
- A side branch rides on the branch that carries it, as in a real tree.
- Leaves move by their kind: poplar leaves tremble on flat stalks, willow and gum leaves stream with the wind, feathered leaves swing on their rib, stiff leaves stay calm until it blows, needles only shiver, and soft broad leaves roll up in strong wind.
- Stop the mouse on the Wind button to read how the leaves of this plant move.
- Breeze, storm and hurricane exports use the same thickness rules. Leaves in an export move with their twig, without their own flutter.
- Mended: where two limbs run close together, a piece of bark could stretch from one to the other in the wind. This is also mended in the exports.
- Grasses, palms and the neighbouring trees keep the earlier wind.

## 1.1.050
- MOT Flora, growing: a new growth simulation that follows how each kind of plant lives. Its own number of years and growth curve, bursts of growth, young crowns that are shed as the crown rises, limbs that settle under their weight, wood that thickens with age, palms that first build a crown and then a stem, bamboo culms that shoot up in one season, tufts that widen from the rim.
- MOT Flora, growing: the years now come from measured trees where there are any, of the species or its genus: 14 487 street and park trees of the USDA Urban Tree Database, savanna saplings in Hluhluwe-iMfolozi, camelthorns in the Kalahari, South African pine plantations and UK yield tables. The bar's tooltip names the source, or says it is an estimate.
- MOT Flora, growing: young shoots and settling limbs stop at walls. Trees growing together each grow at their own age, keep out of each other's crown and lose their low branches sooner. They also grow in the exported film.
- MOT Flora, growing: seedlings carry a few small leaves.
- MOT Flora, growing: choose the whole life, the first five years, or one year of the full-grown plant with leaf-out, autumn colour and bare branches. The bar shows the year, the height and the stage.
- MOT Flora, wind: a new wind simulation. Trunk and limbs are springs that answer gusts passing through the crown, by the size, wood and leaves of the kind. The same goes into the wind exports and storms.
- MOT Flora, roots: several root systems on one tree, each with its own settings. Props grow out of the long level limbs that need them and join them; vines climb props, stilts and planks.
- MOT Flora, roots: the upper edge of a root foot no longer stands off from the trunk.

## 1.1.049
- MOT Flora: ferns, mushrooms, shelf fungi and vines on the trees have much finer close-up detail: ribs, veins and spores on ferns, hairy stalks, fibres, gills and nibbled edges on mushrooms, knots, clinging roots and tendrils on vines.
- Vines have more leaf shapes, with young bright and old yellowing leaves among them.
- The root flare now blends into the trunk without a visible edge.
- Trees with much growth on them draw fewer of the finest pieces from far away, for speed. Exports always hold everything.

## 1.1.048

MOT Flora
- Light through the leaves: a slider for every plant, in the view, the path tracer and the USD export.
- Life on the tree, one click: Bare, A little, Old tree or Rainforest. It sets moss, ferns, bromeliads, orchids and vines together, to the size of the tree.
- Vines all over the tree now have kinds: heart-leaf philodendron, golden pothos, Swiss cheese vine, arrowhead, satin pothos, blushing philodendron, thick lianas, or a rainforest mix. Each has its true leaves.
- Ferns, bromeliads and orchids hold up close by: finer shapes, veins, teeth along the rim, and light through the leaves. No two are the same green.
- New life for the bark and the crown: oyster, honey and porcelain mushrooms, pink rainforest cups, wood ears, lion's mane, bonnets, scarlet bracket; cushion moss, leafy and cup lichen, creeping fern; mistletoe cactus, orchid cactus, button vine, tassel fern, ant plant, nest anthurium, pitcher plant; termite, woven and twig nests. All have a kind to choose and a number.
- Hanging moss has fine strands, curls and natural noise, with a slider from combed to wild.
- Banana: taller, with a new leaf skin, fibres on the stem and leaves that grow out of their sheaths.
- The big trees of the tropics have their deep, cool green instead of olive, and the mango its dense dome.
- Moss and vine leaves stay light on screen, also on the largest trees; exports keep every strand.
- The stalks of Monstera, philodendron, elephant ear and their kin leave the stem in a smooth sheath.

## 1.1.047

MOT Flora
- The foot of every trunk flows into its roots, without a ring round the stem. A second or third trunk stands on roots of its own.
- Plants that live on the tree sit on the real bark and are far finer: bromeliads, ferns, staghorn, bird's nest ferns.
- Hanging moss: five kinds, up to 4,000 beards on a tree, longer and fuller.
- Vines and ivy lie against the bark, with whole stems, and every leaf hangs on its own stalk.
- Tropical plants: the banana leaf grows out of its sheath, Monstera has its broad heart shape, and mango, breadfruit, umbrella tree, trumpet tree, rubber fig and cocoa have their real colours and crowns.
- USD export: moss, ferns and other small plants keep their colours in Houdini. The export is two to three times faster, and the geometry is a binary file that opens faster.
- New tick box at the USD export: leaves as cards with alpha.

## 1.1.046

MOT Flora
- Leaves have a softer sheen on every plant, less like varnish.
- Nandina without white glare, sunflower with smooth leaves.
- Rubber hedge has its real pencil-thick green sticks. Jade plant is jade green. Arctotis is grey-green.
- Rain tree and elephant ear tree have a fuller, flatter dome, and the Brazil nut a wide open one.

## 1.1.045

MOT Flora
- Wind in real metres per second: breeze, fresh wind, gale, storm and hurricane. Limbs break when the wind is more than their wood can carry. What is torn off disappears; the splintered stubs and limbs that still hang stay on the plant.
- Export it as USD for Houdini and Blender (skeleton for the wood, instances for the leaves) or as GLB, or look at it in the view first.
- Tree from a photo: the outline of the crown follows the photo, and so do the trunk and the limbs that can be seen. You can say which kind of tree it is.
- Rainforest trees each have a crown of their own. Better caladium, peacock plant and Arctotis.

## 1.1.044

MOT Flora, Megascans from Fab
- Live link: click Export in Fab in the Epic Games Launcher and the leaves, bark or models appear in MOT Flora. Leaves are cut out and meshed, bark goes on the wood, and plants can grow on rocks and logs. Set Export Target to Custom (socket port), port 31337, once.
- Every plant has buttons to its own scans in the Megascans library, and one for bark.
- Scanned leaves bend, hang and tear like the real leaf of that plant. The green direction of a normal map is read from the height map.
- Zips and folders of Megascans can be opened too, or picked up from the Downloads folder.

MOT Flora, tropical plants
- 40 plants of the tropical floor have leaves of their own: monstera, philodendron, alocasia, taro, caladium, anthurium, calathea, maranta, dieffenbachia, aglaonema and more, each with its true outline, slits, veins, pattern, stalk and height.
- Corrected after a pass through the whole library: white, ponderosa and patula pine, monkey puzzle, Joshua tree, Cecropia, ginger lily and the way calatheas hold their leaves. Ti plant and pineapple are in the library.
- New: papaya with its fruit, screw pine on stilt roots, and climbers that trail such as pothos.
- Palm fronds grow out of the stem in one sweep, with brown cloth on a coconut and a smooth green shaft on a royal palm.

MOT Flora, all plants
- Conifers are built needle by needle: pines carry brushes of 2, 3 or 5 needles, firs and yews flat rows, spruces round shoots, cedars and larches rosettes, cypress and thuja sprays of scales.
- Every leaf, blade and frond of palms, cycads, grasses, bulbs and big-leaf plants has its own tone, yellows with age from the tip, and some tips are dry.
- Greens, stalks and stems are warmer, nearer to photographs. Grey and silver plants stay grey. Low shrubs are no longer all pale at the tips.
- Tree ferns have finer fronds. All 553 pictures in the library are new.

## 1.1.043

MOT Flora, tropical plants
- Banana, Ethiopian banana, strelitzia, traveller's palm and heliconia have new leaves, each built by itself: a channelled stalk, a midrib that tapers, side veins, and tears along those veins with strips that hang by their own weight. Old leaves hang dead round the stem, and the next leaf stands rolled up in the middle.
- Every big leaf grows out of the stem: its foot is a sheath that wraps the stem and turns out into the stalk without a break. A banana stem is made of these sheaths.

MOT Flora, roots
- Trunk and roots are one skin. Every tree widens into its roots at the ground, and planks such as those of a kapok melt into the stem.

MOT Flora, Extras for the species
- The menu shows what really lives on that tree, and says why: bromeliads only on American trees, ivy only where it grows, nothing on bark that peels off. One tick shows everything again.
- Hanging moss and beard lichen, with number and length. Rainforest giants come with some moss, bromeliads, orchids and ferns.

MOT Flora, plants
- Douglas fir, Nordmann fir, blue spruce, hemlock, larch and sequoia have layers of branches again. Wheat has ears with beards, marram grass straight ears.

## 1.1.042

MOT Flora, the flashing
- Blocks of the window went missing for one picture while a big plant was turned or stood still: white in older versions, dark in 1.1.041. The graphics card now finishes every picture before the window is put together.
- On a plain background the shadow on the ground came and went from picture to picture. It stays now.
- While you move, a plant keeps at least six in ten of its leaves, and the flowers go down with them. Before, white flowers and sky shone through and the plant flashed bright.
- When nothing changes, nothing is drawn again, so the card rests.

MOT Flora, the view
- On a plain background too you now look up through the ground and see the whole plant from below, with the light through its leaves.
- The shadow of a wide crown is no longer cut off straight.
- Text in the menus no longer turns blue when you drag over it.

MOT Flora on both graphics cards
- With two graphics cards, the second one helps by itself. MOT Flora starts a second, hidden copy on it that collects light for the Real light picture. The button Both graphics cards, next to the quality, turns it off and on.
- The noise remover works on the second card, so the first stays free for the view.
- The second card gets its memory back after five quiet minutes. If it cannot start, the picture is made on one card as before, and the program says why.

MOT Flora, Test and make pictures
- Under Export: MOT Flora grows every plant of a list, draws it from far and from close by, and checks it. With two cards they share the list. You can keep working in the other tabs. The pictures and a report are kept in MOT_Studio_Render, flora, pictures.

## 1.1.041

MOT Flora, no more flashing
- The window no longer goes white for a moment while you turn or zoom.
- No white and black dots in the grass and the leaves while the view moves.
- Trees keep their whole crown while you move. On a slow card some lost the leaves in the top half.
- Zooming asks much less of the graphics card. If the card is reset, MOT Flora starts again by itself with your last plant.
- A second tree in a group has the same light in its crown as the first, and follows the season.

MOT Flora, new tools
- Draw a vine, on the step Extras: click from place to place on the trunk, a branch, a second tree, the ground or your own model. It hangs between them by its own length, or lies on the bark. Monkey rope, leafy creeper, ivy, hanging curtain, wisteria, bougainvillea and Spanish moss. Drag the white dots to move a place.
- Which way the leaves face, on the step Leaves: turn to the sky, face outward, turned on the stalk, hang, angle and curl. Each one can happen more at the top or low down on the tree, along the limb, the branch or the twig, or by your own curve. Vine leaves can turn to the sky too.
- Not like in nature: MOT Flora measures every tree, also one that you build yourself, and says in plain words what could not stand in nature, with a button that corrects it.
- Generation on every node: how many limbs, branches, twigs, leaves, flowers and fruit.
- Focus: work on one trunk, limb or twig alone. Button Focus, key F or double click. Esc leaves it.
- Hollows, burls, saw cuts, torn bark and long cracks are groups with their own node. One setting works on the whole group, first and last height included, and each one can be dragged.
- You can turn the view until you look at the plant from below, through the ground.

MOT Flora, plants
- 153 plants from around the world: northern forests, Mediterranean, deserts, mangroves with stilt roots and pegs, tropics, Australia and New Zealand, flower beds, ground covers, fields, bamboo and water plants. All are under Around the world.
- Ferns, orchids, bromeliads, shelf fungi and ivy on the tree are modelled anew and grow where they do in nature.
- Thorn tree flowers are small balls in clusters. Pears, figs, cypress cones, winged seeds and pods have better shapes. Flowers and fruit are finer close by and lighter when there are thousands.
- Growing a tree from nodes no longer tears the bark.

## 1.1.040

MOT Flora
- Growing a tree from your own trunk model no longer stops with "Could not build this tree" when the model or the bark has a plain colour instead of a picture.
- A trunk model with several materials keeps the picture and colour of each one, in the view and in the exports.

## 1.1.039

MOT Flora, its own look
- MOT Flora now wears the MOT mark: graphite, lime, square docked panels and flat value bars, in line with the Graphite look of the rest of the program.

MOT Flora, build your own plant from nodes
- Step Plant, "Build a new plant from nodes": start with only a trunk, or with a ready chain for a broadleaf tree, a conifer or a shrub.
- Press the + on a node to grow limbs, branches, twigs with leaves, your own model or roots on it. Drag a node onto another one to move it there. Copy, paste, duplicate and delete with the keyboard.
- All shape settings of the trunk, wood and leaves are real ones: metres, millimetres, degrees, or a percentage of a real size. Wood settings also have a random plus or minus in the same unit and a curve along the parent that shows the real values.
- New random for one node or for the whole plant. A node that you add to a tree from the library now also works in metres, millimetres and degrees.

MOT Flora, shape and leaves
- Young leaves at the ends of the branches are lighter and smaller, set by species: birch, poplar and thorn trees show it most, oak and ash least, lilly pilly with copper tips. On the step Leaves: "Lighter", "Smaller" and "Shoots in full flush".
- Heavy limbs come out of the trunk without a step or an edge, on every tree.
- Saplings in the growth film have leaves and side shoots right up to the tip.

MOT Flora, new tools
- Click a branch on the step Shape or Branches. Drag its tip for length and direction, its middle to bend it, the square at its foot for thickness. For this branch only, or for all like it.
- "Copy it round the tree": one branch becomes the pattern for the others. Change the first one and all copies follow.
- Time line: growing, season, wind and time of day, each with its own curve. The leaves inside, between and outside start and finish at their own time. Goes out as pictures or as one animated USD with growth and colour. The wind is not in the USD.
- Turning leaves roll up, shrink and hang.
- Throw it on, on the step Extras: moss, lichen, snow, small ferns or dead leaves. They stick to the side you are looking from and hold on in the cracks. It also works on your own model.
- Wounds on the step Bark: old and fresh saw cuts, hollows, torn bark, long cracks and burls, with a callus that grows over them. Click to place, drag to move, or by chance.
- Grow from a scanned trunk, on the step Bark: use the scanned stump that comes with the program, or your own scan as GLB, OBJ or FBX. The grown bark takes over its outline and colour.
- Colour check: a colour chart with a grey and a mirror ball next to the plant, the bare colours without light, and how bright leaves and bark are against real ones.

Stump scan: Tree Stump 01 by Rob Tuytel, Poly Haven, CC0. Typeface: Barlow, SIL Open Font License.

## 1.1.038

MOT Flora, real leaves
- 46 sets of leaves photographed from life, worn by more than a hundred genera: citrus, milkwoods, mango, litchi, guava, coffee, figs, magnolia, mulberry, hibiscus, rose, willow, plane, beech, alder, elm, bushwillow, oleander, frangipani, num-num, bougainvillea and many more. A plant without photographs of its own takes the leaf of its nearest look-alike.
- On the step Leaves you can pick any of these leaves yourself, or go back to a drawn shape.
- Three new barks from photographs: blue gum, flaking maple and Washingtonia palm.

MOT Flora, nothing is perfect
- Leaves with tunnels of leaf miners, burnt rims, tears, bites and holes, and here and there one that is folded shut or crumpled. One slider: "Spots, bites, tears and folds".
- On the step Bark: lichen in round grey, white and yellow crusts, long dark water stains, and a green film where it is damp.
- On the step Season: mud that the rain throws up against the lowest leaves and the foot of the trunk.
- All of it shows in the live view and in Real light, and goes along into the exported files.

MOT Flora, from close by
- Leaves have a real thickness at their edge.
- Fine hairs on plants that have them, buds in the leaf corners, scars where leaves have fallen, and pores on the twigs. Twigs and thin branches become properly round. This is made only near the camera, so large trees stay fast. What is there when you export goes along.
- Side twigs of oak, beech and others with level sprays no longer lie in stiff parallel rows.

Leaf photographs: Folio by S. Pudaruth (doi.org/10.24432/C5TW3F), A Database of Leaf Images by S. S. Chouhan and others (doi.org/10.17632/hb74ynkjcn.1) and Medicinal Leaf Dataset by Roopashree S and others (doi.org/10.17632/nnytj2v3n5.1), all CC BY 4.0 and edited for MOT Flora, and ambientCG (CC0).

## 1.1.037

MOT Flora, every plant in the library checked against photos of the real one
- Tree ferns carry broad, lacy fronds on a bare stalk in a flat umbrella, over a trunk that does not flare. The common, forest, Cooper's and soft tree fern each have their own crown. The mountain hard fern has its short trunk.
- Small ferns: palmiet fern with wide leathery side leaves, holly fern with broad sickle-shaped ones, golden polypody with its few long lobes coming up one by one, wavy hart's tongue, airy king fern and royal fern, western sword fern, and fresher greens.
- Cycads hold their leaflets in a stiff flat row. Tongaland cycad, cardboard cycad and Eastern Cape blue cycad no longer look like shrubs, and the blue ones are blue.
- Palms: queen palm, peach palm, royal palm and oil palm have leaflets in several rows, like a brush. Bismarck palm is full and silver, windmill palm has its fibre trunk, and the closed spears are slimmer.
- Delicious monster, philodendron, elephant ear, taro, caladium and anthurium hang their leaves from the end of the stalk and show the face, with broader leaves. Peace lily and anthurium have their own flower.
- Giant reed, common reed, sugar cane, wild cane, maize and sunflower are leafy and full. Bamboo has bare canes below its crown. Horsetail restio has its rings of branchlets.
- Century plant is blue-grey, coral aloe pinkish grey, Cape watsonia pink, tree aloe dark green, rubber hedge full of green pencils.
- New sliders: leaflets in several rows (palms), rings of branchlets (reeds).

MOT Flora, joints
- Every leaf, frond, palm rib and twig has a smooth, bell-shaped foot. It swells out of the wood it stands on, draws in to the stalk, and runs out thin under the blade. Leaves of maize and reeds are wrapped round the cane.

MOT Flora, season and weather (step Season)
- Season handle: a ball to drag in the view. Leaves near it turn first, through the colours of the species, and then fall. Also fresh leaves, drying out, falling off and flowers that open. Start it from the top, the sunny side, one side, below or everywhere, and set how far it has gone, how far it reaches and whether leaves in the light go first.
- Weather: wet, drops on the leaves, snow, dust and thirst. Snow and drops are real shapes, so they go along into every export.
- Wind by hand: drag an arrow on the ground for direction and strength. Gusts run through the crown, and branches next to each other swing together.

MOT Flora, ground (step Roots)
- Paving with slabs, bricks, cobbles or large concrete. Roots push it up slab by slab, and slabs that are lifted too sharply break. Weeds grow in the joints.
- A bed of bark chips, wood chips, gravel or bare soil, and fallen leaves.

MOT Flora, time
- "Watch it grow" plays the plant from seedling to full size, smoothly. Stop anywhere and keep that size.
- Export the growth as one USD with a time line for Houdini and Blender, or as a row of pictures.
- See the plant at 1, 5, 10 and 20 years next to a person, take one, or export all of them. The heights are an estimate from how fast its kind grows.

## 1.1.036

MOT Flora, fronds that behave like real ones
- Every frond carries its own weight. One that stands up hardly bends, one that points outward bends far, stiff at the foot and soft at the tip, and low ones lie down on the ground. This holds for ferns, tree ferns, palms, cycads, bananas, wild bananas and long soft leaves such as clivia and agapanthus.
- Side leaves hang from the rib, left and right are never the same, and the frond turns a little on its rib. The leaflets of a palm stand square at the foot and point forward at the tip.
- Young ferns come up rolled, palms carry closed spears in the heart, and old fronds shrivel, brown and hang.
- The wind runs from the foot of the frond out to the tip, each frond in its own time, and the side leaves tremble on it.
- New sliders on the step Leaves, "How the fronds hang": bend under their own weight, side leaves hang, both halves raised, left and right differ, young ones still rolled up; for palms also where the lowest and the top fronds point, and the dead skirt.
- 22 new plants, many of them South African: common and forest tree fern, mountain hard fern, palmiet fern, southern hard fern, wood fern, lady fern, ostrich fern, royal fern, shield ferns, Boston fern, hart's tongue, delta maidenhair, and seven cycads: Modjadji, Natal giant, Wood's, Suurberg, Eastern Cape blue, white-haired and poor man's cycad. The page Ferns shows them all.

MOT Flora, plants
- Leaves no longer look like cut paper. They have the shine of real leaves, a round section with a soft channel at the midrib in place of a sharp fold, a calmer edge, and colours that were set under full daylight. White petals keep their shading.
- Fronds are rebuilt after photos. Side leaves stand in even rows, sword ferns have many narrow fronds that arch to the ground, tree ferns have lacy fronds two metres and longer on a thicker stem, leatherleaf and maidenhair have their own leaflets.
- Big leaves no longer sit in round pompons at the ends of the twigs. Plane, maple, oak and others carry a few leaves on each shoot, well apart, and every shoot ends in leaves.
- Clivia, agapanthus, daylily, crinum, hen-and-chickens and other strap-leaved plants grow as fans whose older leaves arch over to the ground, in place of a vase.
- Grasses arch over as real tussocks do. Silver grass has its open silky fan.
- New flower heads: lavender in rings, wild dagga in tiers, silver grass.
- Rose, rosemary, lavender and silver tree have their right leaves. The candelabra tree has a dome of forked, corky limbs. Cacti are no longer perfectly even.

MOT Flora, faster
- Trunks and branches are made on all cores of the processor while the view stays free. An oak froze the screen for most of its building time before; now only the last part does.
- While you turn the view, the shadow is not drawn again for every picture, and a slow graphics card draws fewer leaves that are a little larger. As soon as the view stands still every leaf is back.
- Twigs and thin branches use far fewer triangles in the view. Files for other programs keep their full detail.

MOT Flora, new
- My plants: press "Keep this plant" on the step Plant, and it stands there with its picture for next time.
- Export for Houdini: the USD file carries MaterialX on every part, one leaf material for the whole plant, and a .mtlx file beside it. Reference it in Solaris and render with Karma.
- One GLB can have a limit, "at most so many thousand triangles", for ArchiCAD, Twinmotion and other programs that get slow.

MOT Forge
- MaterialX: put a material from a .mtlx file on any shape, and open USD files from Houdini, Maya and MOT Flora with their MaterialX look.
- Export whole scene as USD (Houdini, Maya). Every surface carries MaterialX, and plants that were only placed go in as their own file, so the scene stays light.
- Renders with the graphics card when there is an NVIDIA RTX, AMD or Intel card that can do it, and with the processor when not. Choose it in the render box.
- Plants from MOT Flora show and render with their leaves and flowers. Before, only the wood came in.
- When a render was ready, its picture did not open. Fixed.

## 1.1.035

- Leaves no longer look like flat plastic. Every leaf, on trees, shrubs, ferns and small plants, has its own curl, twist and fold, small bumps in the surface and an uneven rim, and no two neighbours are the same. Two new sliders set how strong that is: "Small bumps in the leaf" and "Uneven rim".
- Leaves have real veins, a swollen blade between them, dry tips, spots, and a shine that is worn in places. The painted-in gloss of the old leaf pictures is gone. Light that comes through a leaf shows its veins.
- Ferns, grasses, palms, aloes, bananas and other big leaves have their own surface, painted at high sharpness, four different leaves for each kind. The side leaves of a fern lift, twist and curl one by one.
- Aloes were washed out and flat. They are fixed, the soap aloe has its pale spots, haworthia its white ridges, and mother-in-law's tongue its dark bands and yellow edge.
- Greens on ferns, palms, aloes and strappy plants were too blue and are natural now.
- Fir, spruce, cedar, redwood and Norfolk pine end in a slender point in place of a blunt top, and the Norfolk pine shows clear layers.
- Petals have veins, folds and a soft edge. New flower heads: lily (daylily, madonna lily) and canna, and a looser, silkier pampas plume.
- Water lily pads lie flat on the water. The stems of houseleek, pig's ear and yucca are no longer black.
- New group in the plant list: "Garden and veld", 179 plants with pictures in eight parts: trees, conifers and yellowwoods, palms, cycads and wild bananas, shrubs, flowers and bulbs, aloes and succulents, grasses, reeds and lawn, and water plants. 115 of them were missing from the list or stood in it with the wrong size or form, among them leadwood, apple-leaf, umzimbeet, quinine tree, Breede River yellowwood, lala palm, Kosi palm, golden cane, Bismarck palm, Mediterranean fan palm, Karoo cycad, traveller's palm, ponytail palm, dragon tree, star jasmine, blue-and-white daisy bush, clivia, wild garlic, red-hot poker, papyrus and rush-leaved strelitzia.
- Conifers have real shapes. They were thin shelves on a pole; now the boughs hang and carry full plumes with an uneven edge: Himalayan cedar, Atlas cedar, spruce, silver fir, redwood, swamp cypress, Norfolk pine, hoop pine and white cedar. Wollemi pine grew as a leafy tree and is a conifer now.
- Reeds, giant reed, sugar cane and maize stand as canes with leaves along the stem, in place of a tuft of grass. Couch, buffalo and kikuyu grow as lawn.
- Tree houseleek, pig's ear, echeveria and jade plant have thick, fleshy leaves, and stand in rosettes where the real plant does. Gasteria and haworthia have thick leaves too.
- Water plants grow as they do in a pond: water lilies and pondweed lie flat on the water, lotus leaves are round and stand on a stalk, arrowhead, water plantain and pickerel weed stand on long stalks.
- Gingers grow as leafy canes, prickly pears and their relatives as pads, and three cycads that the records call shrubs grow as cycads.
- Heaths, renosterbos and other shrubs with very small leaves show every small leaf, in place of tufts that were far too coarse.
- The text box knows every plant on the picture pages by the name on its card, and more Afrikaans names: "lalapalm", "drakeboom", "papkuil", "fluitjiesriet", "waterlelie", "blombos", "mielie".
- Clumping palms put up young shoots at the foot, with a slider for how many. New kinds of frond on the step "Leaves": papyrus mop, umbrella of leaves and bare rush.
- Twelve rainforest plants were set next to better photos and corrected: red angelim, tonka bean, piquia, mata-mata, cupiuba, acariquara, chambira, murumuru, ivory palm, irapay palm, Amazon zamia and guarana.
- Sword fern, leatherleaf, bracken, bird's nest and soft tree fern were set next to photos and corrected.
- Ferns are real ferns now. Before, every ground fern in the list stood on a stem like a small palm. They now grow whole fronds from the ground, in the kinds that exist: sword, lace, bracken, two kinds of maidenhair, bird's nest and water clover, in a tuft or creeping, with old brown fronds underneath. That covers all 301 ferns in the list. Tree ferns carry wide, lacy fronds and a skirt of dead ones.
- New group in the plant list: "Ferns", with sword fern, leatherleaf fern, maidenhair, bird's nest, bracken, king fern and soft tree fern. On the step "Leaves" you pick the kind of frond, how many side leaves, how long the bare stalk is and whether it creeps. You can also type "bracken" or "bird's nest fern".
- Agaves and aloes have thick leaves with a hollow upper side, sharp edges, teeth and a needle at the tip, in place of a folded sheet of paper.
- Sour fig and vygies are mats of fleshy three-sided leaves on creeping shoots, with an uneven edge that runs out over the ground, and flowers with many thin petals.
- Limbs leave the trunk in the direction they grow in. The bent-pipe elbows at the foot of many limbs are gone.
- The Amazon giants have full, clumped crowns with a level underside, as photos show, in place of a feather duster. Virola, balsa, cacao, giant fig, yellow ipe and others are wider, and the yellow ipe stands in flower.
- New shapes after photos: tipuana, London plane, Japanese maple, sweet gum, flamboyant, fever tree, river red gum, frangipani, tree aloe, wild plum, keurboom, banana, wild banana, agapanthus and Panama hat plant. Angel wings and dumb cane have their painted leaves.
- Trees with feather or hand-shaped leaves (jacaranda, tipuana, keurboom, wild plum, mahogany and others) lost about half their leaves when a plain-leaved plant was shown just before. Fixed: a tree now always looks the same.
- No more balls in the wood far out on a long limb. Knots there were sized for the trunk.
- Trunks under a wide crown get the light that comes in from the side, so they are no longer nearly black. Hollows in a trunk have a round bottom and are no longer a black line.
- Trees and shrubs grow their wood in a new way. Next to real photos of the same trees, the branches were wrong: rows of upright shoots standing on level limbs. Now every shoot runs back to the trunk along the shortest way and thin wood joins thick wood on the way, so limbs fan out from the fork and side branches point outwards, as on a real tree in winter. Every tree and shrub uses it, and a big tree also grows faster.
- Umbrella thorn, fever tree and other layered trees carry their leaves on flat sprays. Weeping willow and pepper tree arch over first and then hang.
- New group in the plant list: "Rainforest", 86 plants of the Amazon in five layers. Giants above the canopy (kapok, red angelim, Brazil nut, tonka bean, mahogany and others), canopy trees (rubber, ucuuba, cannonball tree, balsa, rain tree, yellow ipe and others), trees under the canopy (trumpet trees, cacao, cupuacu, annatto, Inga and others), palms (acai, walking palm, moriche, babassu, chambira, peach palm and others) and the forest floor (heliconias, calatheas, philodendrons, gingers, bromeliads, ferns, giant bamboo and others). Their outlines were set next to photos of the real plants where a photo of the whole plant could be found; sizes and leaves come from general botanical knowledge.
- New step "Roots": planks like a kapok tree, stilts like a walking palm, roots over the ground like an old fig, and props from the limbs like a banyan. Pick one and it starts at a size that suits the tree; then set how many, how high, how far and how thick.
- New under "Extras": bromeliads, ferns, orchids and shelf fungi that live on the tree. They sit where they would really hold: on level limbs, in forks and on the old trunk.
- New under "Extras": fruit that grows straight from the trunk. Cacao pods, cannonballs with their flowers, jabuticaba berries and figs.
- New under "Shape": "Leaves give each other room". Where two leaves would lie in the same place, only one stays.
- Palms can have a smooth green sheath below the crown, a belly in the stem, wedge-shaped leaflets and leaflets that hang like a curtain.
- You can also type "plank roots", "stilt roots", "prop roots", "with bromeliads", "orchids", "mushrooms" or the name of a rainforest plant such as "kapok" or "cacao".
- The lawn in the picture no longer shows streaks behind very tall trees.
- New step "Curves", in the place of "Angles": say what happens and where. Pick a part (whole tree, trunk, limbs, branches, small branches, twigs or leaves), pick what should happen (gravity, angle, length, thickness, zigzag, curl, twist, how many), set how much, and draw where it counts: on the tree from the ground to the top, on the branch it stands on, along the branch itself, and for leaves also on the twig and along the leaf.
- Curves follow the parent, the parent's parent and so on: a small branch can listen to its place on the branch, to where that branch stands on the limb and to where that limb stands on the trunk, each with a curve of its own. Curves work together where they all say so, or, with a tick, wherever one of them does. A place is measured from the first branch to the last, so a bare trunk does not use up half the curve, or over the whole length.
- Gravity follows real weight: long, thin, leafy wood hangs more and thick wood hardly moves, worked out from the weight and the thickness of every branch. Untick it and all bend alike.
- Every curve lies on a little drawing of the tree or the branch, gold where it counts and green where it goes the other way. The first curve also stands next to the plant in the picture and can be pulled there, and light lines on the plant show the new shape at once.
- Ready places in plain words ("Only the tip", "More to the top", "Most in the middle"), ten whole examples such as "Low limbs hang, top ones rise", a slider for how different one branch is from the next, copy to other layers, exact numbers for every dot, and a list of everything that is set on the plant with a cross to take it away.
- Palms, grasses, aloes and other plants without branches have curves too: from the outside to the middle, and along the frond or leaf.
- You can also type "only the tips hang", "low branches hang", "top branches rise", "no branches low down" or "leaves only at the ends". The sketch of the angles is still there, at the bottom of the step.
- New step "Branches": the shape of the wood, for the trunk, limbs, branches, small branches and twigs apart. Zigzag, the distance between the corners, soft bows or straight pieces between them, bends, how long a branch keeps its thickness, swellings, flattened wood, ridges with a twist, knots and scars, and a swollen collar where a branch starts. Drag the dots in the drawing, use the sliders, or draw the zigzag and the thickness as a curve from foot to tip. Six ready starts, from a smooth young beech to a winding old olive.
- Bark relief: the photographed bark now really moves the surface of the trunk, limbs and branches, in millimetres, with every crack where the picture has it. Set how far under "Detail". Bark no longer stretches over ridges and root flares. Exports carry the same relief.
- New step "Detail": segments round and along the wood for the trunk, limbs, branches, small branches and twigs apart, a tick per layer for welded or not, a tick per layer for bark relief, and how wide a weld runs out. Triangles are added only where the surface is rough, cracked or sculpted, finest low down where people stand, up to a limit you set. Four ready qualities from Draft to Film, the number of triangles per layer, and a button that shows the mesh.
- Thin twigs are no longer welded unless you tick it, which halves the triangles of a big tree.
- New step "Sculpt": nine brushes for the trunk and the limbs. Pull out, push in, smooth, ridge, crack, slice flat, drag, knot and tree hole. Strokes pile up, Shift smooths, Ctrl turns a brush round, and beside the wood the mouse still turns the view.
- Every plant has its own natural setting for this, so no branch is a perfect tube any more: olive and fig are ridged, coral tree and olive are knotted, beech and birch are nearly smooth.
- You can also type "more zigzag", "less zigzag", "knobbly", "ridged" or "thicker limbs". "Less" now works in front of every word.
- Leaves are a fifth smaller, as the middle leaf of a real crown is, and olive green as measured in photos of sunlit trees, no longer lime. More sky shows through the crowns.
- Bark has dark rain tracks, dirt in every crease and less glare, so pale trunks no longer look like plastic.
- Pines carry their needles in tufts with sky between them.
- New wood, leaves and light for all trees and shrubs. Next to full-size photos of real trees ours still looked drawn, for four reasons: limbs like smooth hoses, pale wood in the shade, crowns closed like a hedge, and leaves standing up in brushes. All four are changed.
- Wood: oaks, figs, coral trees, sweet thorn, milkwood, olive and other spreading trees now have a short stout trunk that sends out limbs all round, from level to upright. Branches make corners where others leave and where a bud died. Hooks, loops and lone whips are gone, and heavy limbs flow out of the trunk instead of sitting on it.
- Leaves turn level to the sky, in layers and heaps along the limbs, with sky between them. No two shoots are the same green.
- Bark on rough trees has deep dark cracks, wood inside the crown is dark, and dry bark is a warm grey-brown.
- Flowers have softer colours, some fresh and some fading, and those inside the bush are in its shade.
- Old conifers are uneven, with thin sides and boughs that lag behind.
- English oak is a grown tree in the open, 16 m high and 20 m wide.
- New sliders under Shape: "Crooked branches" and "Limbs on the trunk". You can also type "crooked" or "krom".
- Arum lily, delicious monster and the other plants with big leaves now have leaves on a real round stalk, with the blade hanging from its end. The arum leaf has its two lobes at the stalk, and the delicious monster leaf is really cut between the side veins, with small holes along the midrib. Leaves of every age fill the clump.
- River red gum has wider, grey-green, hanging leaves that no longer look like needles from far away.
- Num-num has round glossy leaves and white star flowers.
- Baobab: the trunk runs up into the limbs without a shoulder. All thick trunks narrow gently where their limbs leave.
- Real yellowwood is a broad, rounded tree with strap leaves, and sweetgum lost its stray low limb.
- New leaf shapes to choose from: arum lily, heart on a long stalk, delicious monster.

## 1.1.034

- All 68 plants on the pick page were put next to photos of the real plant, about 28 photos of each, and the ones that differed were corrected.
- Trees: fever tree with several yellow-green limbs from low down and level layers of leaves. Umbrella thorn with a thin flat roof and open limbs under it. Weeping willow as a dome with leafy curtains of uneven length. Baobab with a domed crown on stout limbs. Frangipani with few thick branches and its leaves only at the ends. Karee airy and hanging. Japanese maple in layers. Stone pine without stray low limbs. Flamboyant, coral tree, jacaranda, sweet thorn, river red gum, real yellowwood, Natal fig, magnolia, birch, sweetgum and cypress reshaped.
- Palms and cycads: a full round head on the Canary palm, dead leaves hanging under the crown of the cotton palm, a leaning coconut palm with hanging leaflets, rough stems and stiff leaves on cycads, and lacy fronds on tree ferns. New sliders: lowest fronds, top fronds, arch over, dead fronds, lean, swollen foot, leaflets hang or stand.
- Shrubs are round, arching or upright by kind and no longer square. King protea, pincushion, rosemary, lavender and oleander have new flowers or a new habit.
- Krantz aloe is a round bush of many heads. Agave has broad leaves, sour fig has fat three-sided leaves, and banana and arum lily have leaves of the right shape.
- Grasses arch over with thin stems, and plumes are soft. Agapanthus, wild iris and flax have strap leaves that bend.
- New slider "Level layers" under Shape, and you can type "in layers".

## 1.1.033

- New tree shapes in MOT Flora, checked against laser scans of 40 real street trees. A limb now holds its line and turns up to the light, as the scanned limbs do, where ours were too crooked and hung too low. Outlines are as ragged as on the real trees, tops are a few leaders of unequal height and one side of a crown runs further than the other.
- Baobab, tree aloe, quiver tree and cabbage trees carry their crowns on thick bare limbs. The tree aloe has leaves of its true length.
- Say what you want: type "a young olive, taller, more open", "8 m high and 7 m wide" or "maak dit herfs", in English or Afrikaans. "Undo" goes back.
- Nine to pick from: MOT Flora grows nine plants of the same kind next to each other and you click the best one.
- Handles on the plant: pull the top for height, the side for width and the foot for the trunk.
- Size by place, as curves: branches that get shorter towards the tip of the branch that carries them, for limbs, branches, side shoots and twigs, and leaves that get smaller towards the end of a twig, a branch or the top of the tree. One slider in Simple, a curve for each level in All controls.
- Angles and gravity, a new step on the left. Pick a layer: whole tree, trunk, limbs, branches, small branches, twigs or leaves. Each has its own curve for the angle it grows out at and its own curve for gravity, from foot to tip. Drag the branches in the small drawing, use the two sliders, or open the curves. The same panel is in All controls.
- Branches no longer all leave the stem at one angle. They are steep at the top and flatter further down, and on spruce, Douglas fir, pin oak, horse chestnut, giant sequoia, swamp cypress and others that grow that way the lowest ones hang. Deodar cedar and hemlock hang at the tips, Lebanon cedar stays level, Atlas cedar rises, and glossy abelia, spiraea, cotoneaster and butterfly bush arch over. The ends of limbs turn up as on 799 limbs of scanned street trees.
- Serbian spruce added.
- New shape sliders: main limbs, leaves in clumps, weight on the limbs, uneven sides and storm damage, with broken limbs and new shoots under the break.
- A tree grows away from your building: import the model, press "Stand the plant here" and click the ground. No limb goes through a wall or a roof. It can be switched off under Scene.
- Export, "Moving in the wind": a GLB with bones in the limbs and a loop without a jump, for Blender, Houdini and Unreal. Leaves ride on their branches and do not flutter by themselves.
- New pictures of the trees and shrubs to pick from.

## 1.1.032

- MOT Flora has a new interface of its own, made to be easy. **Simple** shows eight steps on the left: Plant, Size, Shape, Leaves, Bark, Season, Extras and Scene. Each has only the settings that matter most, in plain words, with pictures to pick from: 68 plants, ten crowns, fifteen leaves and all the barks. A search box finds the other 21 000 plants. **All controls** brings back every setting, with a map of the parts of the plant under the view.
- Bark no longer repeats. Every patch reads its own place in the scan, with weather and lichen over it, in the view, in Real light and in the exported textures.
- Vines hang from the branches and climb the trunk, with leaves or as bare ropes: Extras, Vines on the tree.
- Leaves in the deep shade inside a crown can drop, as on a real tree: Shape, Leaves in the shade inside.
- Prune now cuts branches off, or makes them smaller or bigger, along the line you draw.
- Autumn runs from the first yellow leaf to a bare tree with one slider.
- Plain grey or white behind the plant, for a clean look at shape and colour.
- Export is now sorted by program. New: OBJ with textures and a DXF plan symbol for ArchiCAD, SketchUp, 3ds Max and Rhino, and cut-out pictures with no background: this view, front, side and from above, with their true width in the file name.
- Grasses grow in tufts of tillers with old straw between the green and a colour for each kind. Restios, hydrangea, king protea, rosemary, banana and low ground covers were redone, and blue fescue was added.
- MOT Flora has a new view. Plants stand in a photographed park near Pretoria instead of on a plain green lawn, with the measured light of that park, its clouds and trees around them and real blades of grass at their feet.
- Light as outside: as soon as you stop moving, the view gathers light from the sun and the whole sky, pass by pass, with a shadow for each piece of sky. After a few seconds shade is soft, crowns have depth and leaves glow against the sun. It starts again when you turn the view or change something.
- Colours keep the tone of a photo instead of the hard contrast of a game. The path tracer stands in the same park and shows the same colours.
- New tree shapes, checked against photos of real trees. A tree now stands on a few heavy limbs that fork low and keep dividing, each with its own mass of leaves and dark gaps between, instead of many equal branches from one point. Limbs are crooked, crowns have a ragged edge, and dead stubs stay behind where shaded branches fell off. Trees with one straight stem, like pin oak, birch and yellowwood, keep it to the top.
- Leaves sit on long shoots that run out to the light, so a crown has a ragged edge instead of round balls of leaves. Feathered leaves of thorn trees are drawn at their true size and in full number, with the small feathers clear of each other. The sweet thorn was matched to a photo of a real one: it forks at the ground and its crown hangs low.
- Shrubs come up as many stems from the ground and are leafy to the foot.
- Stems are no longer perfectly round: they have hollows, swellings and uneven root ridges. Trees with a wide crown get a stem thick enough to carry it, and young birch branches are dark instead of white.
- "Crown, how it grows" has two new sliders: where the stem forks, and how long the clear limb between forks is.
- Bark keeps its relief round the forks and is no longer too pale. Date palms and jelly palms have the diamond scars of their old leaves, and palm trunks no longer swell at the foot.
- Leaves of all plants are equally bright under the same light. Palm fronds and pine needles were too bright.
- The wind now waits until you press Wind, and the grey figure is off until you press Person.
- "Send the picture to the workspace" gathers light first.

## 1.1.031

- More real plants in MOT Flora. Light: the shaded side of a crown is no longer black, sunlight glows through the leaves, leaves shine by species, and soft shade lies on the ground under the tree.
- Shapes: every tree and shrub grows inside its own outline: where the crown starts, where it is widest, and how it closes above and below. Umbrella thorn, stone pine, Norfolk pine, sugar gum, coral tree, pin oak and the rest each have their own. The outline can be read and changed under Tree: "Where the crown starts", "Widest at", "Top" and "Underside", and the crown profile curve shows it.
- Trees shape themselves: every broad-leaved tree and shrub is grown year by year. Buds in the light get the wood, shaded branches die and drop off, limbs run long and clean and fork at their ends, and the leaves sit on the youngest shoots. No two seeds give the same tree, and height, crown width and trunk still match the record. Generation, "Crown, how it grows" sets how open the crown is, how much shaded wood it drops and how uneven its outline is.
- Real scanned leaves: elm, beech, oak, pin oak, red oak, maple, dogwood, lilac, laurel, glossy currant and jacaranda leaves cut from free scans, twice as sharp as before, with the true relief of their veins. Smooth-edged leaves of every outline are drawn out from them, so the veins stay real.
- Greens as measured: leaf colours now follow real scanned leaves and the foliage patch of the photographers' colour chart. They are softer and more olive, no longer blue-green.
- Leaves lie as on scanned trees: the feathered leaves of jacaranda and thorn trees are level plates that arch over at the end, and other leaves turn more to the sky.
- Real bark from scans: cracked jacaranda bark, grey stringy bark of wild currants, and quiver tree bark. Wood has stains and algae on the shaded side and takes the green light under the leaves.
- Branches and limbs no longer curl back on themselves. Quiver trees gain their heads with age, and their leaves come from a scan. All scans are CC0, from ambientCG and Poly Haven.
- Leaves by species: about 275 of the most used plants have their own leaf in full size, with the right number and shape of leaflets. Karee and coral tree have three, wild plum six sickle-shaped pairs and one at the tip, sweet thorn fine double feathers, cabbage tree a hand of lobed fingers, liquidambar a star, pin oak its deep pointed lobes. Their bark, leaf colour and whether they lose their leaves in winter were corrected too. Many other plants with compound leaves are built up from their recorded leaflet size. Leaflets, side stalks, lobes and curve can be changed under "The whole plant".
- Leaves with a smooth edge no longer have teeth, hanging leaves turn their green face outwards, limbs no longer bend like pipes, and hanging twigs are straighter.
- 51 more plants, mostly South African and garden plants: ana tree, flat-crown, red ivory, hard pear, lavender croton, pride-of-De Kaap, river bells, dogwood, pecan, silk floss tree, gardenia, photinia, umbrella tree and more. Sizes are reference estimates.
- Sizes of 104 species now come from 10,502 trees that stand alone in parks and streets, measured one by one by the US Forest Service (Urban Tree Database, public domain), instead of trees measured in woods. Others have a reference size, marked so in the Species tab.
- 47 plants added, mostly South African: Henkel's yellowwood, forest mahogany, wild peach, butterspoon tree, weeping boer-bean, false olive, sneezewood, cabbage tree, Natal fig, coastal red milkwood, Cape willow, tree aloe, mountain aloe and more. Sizes are reference estimates.
- Leaf colour: every boughful differs a little, leaves in the sun are lighter than those in the shade, new shoots have the colour of the species (red on lilly pilly, bronze on oak), and the backs are paler, such as silver on olive and rust brown on magnolia. Four different leaves for each species, some with spots, burnt tips, bites and holes. Set it with "Spots, bites and holes" and "New shoots".
- Crowns: uneven outlines, gaps where the sky shows, and shoots that run ahead. Height, crown width and trunk still match the record.
- Twigs bend instead of breaking at sharp corners, end in buds, and young wood is browner than old bark. Thorn trees have their thorns: long white pairs on sweet thorn and fever tree, hooks on Senegalia, one straight and one hooked on buffalo thorn. "Thorns" sets their length.
- Fine-leaved trees such as jacaranda, sweet thorn and pepper tree have separate small leaflets, and stay fine from far off instead of turning into broad leaves.
- New Scene tab in MOT Flora: bring in a model and grow on it. It reads GLB, FBX, OBJ, STL, PLY, USD, USDZ, Alembic and BLEND at true size, up to 12 million triangles. Copies scattered in Houdini or Blender come in as real objects.
- Live link: a file from Houdini, Blender or Maya is followed, so every save there shows in MOT Flora. "Live link to MOT Forge" does the same with the open Forge scene. What grows on the model is made again on the new shape.
- Moss, dry moss and lichen, grass tufts, fallen leaves, small ferns, any plant from the library and your own meshes can be strewn over the model. Set how much is covered, and steer it by slope, height, shade, cracks, compass side and patches, or paint it on and rub it out by hand.
- Climbers that cling: ivy, Boston ivy, creeping fig, star jasmine, wisteria, bougainvillea, climbing rose, dead stems and strangler fig roots. They feel their way over the surface, bridge joints, turn corners, fan out and hang off edges. Click where they must start, or let them choose.
- Something to climb on without a model: brick wall, garden wall, pergola, rose arch, picket fence, trellis, column and boulder. Moss, ferns and climbers can also grow on the trunk and boughs of the plant itself.
- Exports go back to the place of the source file, so they fit straight over the scene in Houdini. The model can be left out of the export.
- Real fruit instead of round berries: pine, spruce, cedar and cypress cones, acorns, thorn tree pods, gum nuts, winged seeds, apples, citrus, figs, dates, coconuts, bananas and more, matched to the species.
- Bark stays sharp when you stand against the trunk. New: fallen leaves under the plant, dead leaves on it, and dead, broken twigs.
- Clipped plants: hedge, ball, dome, cone, column, cube, ball on a stem, spiral, three balls and cloud pruning, with your own sizes. Pots in six shapes.
- 18 cacti and tree euphorbias with ribs and spines, among them the candelabra tree, saguaro, golden barrel, San Pedro and Hoodia. Their sizes are estimates. Monstera leaves have slots and holes.
- Age slider: the same plant from seedling to record height, with the trunk and crown that belong to that height.
- Up to 20 different plants of one species exported together as USD, with one file that holds them all as variants.
- Send a plant or a grown-over model straight to MOT Forge, or a picture of it to the Workspace.
- The path tracer does several light passes in each frame on a strong graphics card.
- Fixed: MOT Forge could not import GLB files, and plants without a leaf colour of their own changed colour when they were opened again.

## 1.1.030

- New Generation tab in MOT Flora: set how many trunks, boughs, branches, small branches, twigs, leaves and surface roots the plant has, or leave any of them on Auto. The numbers beside each level are counted off the finished plant. Palms, aloes, grasses and reeds have their own levels, such as fronds and leaflets.
- Leaf shape: fold, curl, cup, roll, twist and wave the leaves themselves, with ready-made shapes and a preview of one leaf. Banana and wild banana leaves can be torn by wind.
- Leaf map maker: load the colour, normal, roughness and other maps of a leaf sheet, click the leaves you want, and each is cut out of all the maps together, turned stem down and given a mesh that follows its outline. Put them on the plant or save them as PNG, OBJ and GLB.
- Real flower heads for more than 130 kinds of plants, among them proteas, pincushions, agapanthus, lavender, hydrangea, aloes, bougainvillea, jacaranda, wattle and pampas grass. Shape, colours, size and number can be changed. Other plants follow their family and the flower colour on record.
- Grasses arch, bamboo grows as canes, wild date palms and krantz aloes grow in clumps, and arum lilies, prickly pears, cannas and sour figs have their own way of growing.
- The thin white lines round leaves are gone. They came from the page showing through the soft edges.
- Every tree and bush in MOT Flora has a new crown. Leaf masses are set out inside the outline of the species, limbs are carried to each of them, and branches fork through them towards free space. Conifers grow yearly tiers with flat side sprays, willows hang real shoots. This also counts for trees from a photo.
- Leaves and bark deep in the crown are shaded by how much sky they see, so crowns have depth. Trunks have the thickness that belongs to the crown they carry.
- Denoiser for the path tracer: NVIDIA OptiX from your display driver (535 or newer), or a built-in one for other cards. A clean picture shows after a few light passes.
- Bananas and strelitzias grow as clumps, and aloes, agapanthus and grasses have their recorded size.
- MOT Flora trees grow in the pattern of their species: spruce and fir in flat tiers on one trunk, oak with heavy sideways boughs, beech and maple around a long stem, gum tall and clear, elm as a vase, willow arching over, thorn trees with early forks and a flat top, shrubs with many stems from the ground.
- Real photographed bark at its true size, real leaves and a real lawn, from Poly Haven and ambientCG (both CC0). Nine new bark kinds, among them fever tree, plane, willow, cherry and redwood.
- Trees stand in a real place with real light: the sky, horizon and lawn of Green Point Park in Cape Town, seen from the sunny north side.
- Leaves are drawn at their true size, light passes through them, crowns are fuller, and every species has its own outline.
- USD export for VFX (Houdini, Blender, Maya, Unreal): every leaf or needle shoot as an instance of real geometry, bark and leaf textures, light passing through the leaves in Karma, and no baked shade.
- Close-up level: single real leaves and needles instead of picture cards, up to 700,000 leaves on screen.
- Palms, tree ferns, aloes, grasses, agapanthus, bananas and strelitzias have veined leaves with a midrib, dry tips and proper leaf stalks. Aloes carry their skirt of dry leaves and quiver trees their rosettes.
- Bark and its relief are sharper (1024 pixels), crowns are fuller, and leaves face many ways as real ones do.
- Path trace button: a true light simulation of the tree with its bark, leaf and lawn materials, sun and sky. Draft, Good and Final quality, and Save picture. It starts again by itself when the view or a material changes.
- 41 plants added that the open records lacked, such as tipuana, Cape chestnut, keurboom, river bushwillow, white karee, buffalo thorn, paperbark thorn, quiver tree, cedar of Lebanon, swamp cypress, Cotton palm, cycads, lavender and thatching reed. Their sizes are reference estimates and are marked so.
- Leaves hang, lie in level sheets or bunch at the twig ends as the species does. Weeping trees are measured again after their branches hang.
- Trees whose records came from saplings now grow to a mature size.
- Fan palms, cycads, reeds and grasses are redrawn, and the false dark lower half on tall trees is gone.
- Tree sizes match the field records: typical difference 0.0% on height and crown width and 0.6% on trunk in a test of 49 trees.

## 1.1.029

- Fix the blank MOT Flora tab. Windows could not draw it in the same window as the Workspace canvas; it now has its own drawing window fitted over the tab.
- Trees branch and fill out more naturally: a branching habit per crown shape, uneven crowns instead of smooth domes, and denser leaves.
- MOT Flora plants look like their species: nine bark patterns with their own colours, leaves with real outlines and veins (oak, maple, birch, ginkgo, thorn tree, needles and more), and ten crown shapes.
- Plants grow as open-ground trees by default, as wide as the widest tenth of the measured trees. Choose Forest in the Plants window for narrow forest trees.
- Fuller crowns, softer light through the leaves, and leaves that no longer thin out with distance. Exported models carry the new leaf and bark textures.

## 1.1.028

- MOT Flora is now its own tab next to Forge and 360°. It runs inside the program on the graphics card, works offline and no longer opens a web browser. Install the full Windows package; the quick update does not contain its drawing engine.
- Plants: 21,124 trees, shrubs, grasses, palms, aloes, ferns and restios to search and grow. Every value says whether it was measured, taken from flora records, a family rule or an estimate. Data: Tallo (Jucker et al. 2022) and AusTraits 8, both CC BY 4.0, processed for this program.
- Generation modes for leaves, added branches and meshes: classic, proportional, absolute, phyllotaxy, interval, bifurcation, flood and parent, with 14 leaf arrangements.
- First and Last boundaries for every generator, with marks on the tree.
- Spine controls per layer, with a green parent curve and a blue profile curve. Forces: gravity, direction, summer and winter wind, and flat layers.
- Cluster: up to 20 trees grow together and compete for light.
- Bend gizmo in Freehand: click a branch, then drag the handles.
- Tree from photo follows the gaps inside the crown as well as the outline, and searches faster. Naming the species can use the AI key saved in the program, only when ticked.

## 1.1.027

- MOT Flora is rebuilt. Open it from Capture & media. It now grows trees by simulated light competition, starting with a white milkwood checked against published measurements.
- Generator, Node and Freehand modes: shape the whole tree, move single branches with handles, or draw, bend, trim, sculpt and paint by hand.
- Add branches, twigs, leaves, roots or your own meshes from a zoomable generator graph.
- Your own materials, material sets, meshes, masks, displacements and plain-English rules, with four seasons.
- Grow a tree to match the outline of a photo. Naming the species with Claude works only in the claude.ai version.
- Export one GLB model with a DXF plan symbol, or a set of LOD models with Unreal import steps.
- This replaces the earlier MOT Flora and its five preset trees. Install the full Windows package.

## 1.1.026

- Simple mode uses one workspace toolbar. Choose Simple from the layout picker on existing projects. Home restores the full navigation.

## 1.1.025

- Fix a startup crash in 1.1.024 by connecting the workspace status display after its timer is created. Add a workspace startup test to the Windows build.

## 1.1.024

- New workspaces start in Simple mode. Use Advanced on generation cards and More on the toolbar to reach extra settings.
- Tidy arranges workflows or selected cards. Selecting cards dims unrelated wires.
- Save linked scenes or pack supported media and camera data for transfer from Project options.
- Check Angle and Check 360° prepare local coverage previews and masks. Object Lock prioritises outlined regions in calibrated Match Angle references.
- Auto lens estimates horizontal field of view in Photo Match and 360 Studio.
- Open MOT Flora from Capture & media for procedural tree modelling in a WebGL browser. Export static GLB meshes, PNG previews and editable settings.
- Install the full Windows package for the bundled Flora modeller.

## 1.1.023

- MOT 360 Studio: if a run stops or fails, press generate again to continue it. Finished views are not paid for again. You can still start a fresh run.
- MOT 360 Studio: cleaner seams. Fine detail now changes over within a few degrees between views, so far fewer lines show twice, while light and colour still blend smoothly.
- Precision Edit: an empty or too small selection is now refused before anything is paid.
- Workspace: a saved connection that could not be restored no longer blocks a card after you connect it again. Production has a new "Remove broken connections" button.

## 1.1.022

- Precision Edit: brush and subject selections blend with a soft edge again. The blend stays inside the selection, so nothing outside it changes.
- Precision Edit: if a returned picture cannot be applied, it is now kept as a separate "not applied" file, and the card says where.
- Projects: if a workspace and its backup are both damaged, they are set aside and saving works again.

## 1.1.021

- Workspace: new layouts, a Tools sidebar, a Properties panel, command search, saved views and a detachable viewer.
- Quick actions under a selected card, a version gallery, full-screen compare, model search and collapsible groups.
- Precision Edit: change only a painted or selected area of a picture.
- Production: project recovery, input checks, a queue and diagnostics.
- Shot comparison, project continuity notes, finish samples and approval history.
- Audio: optional picture references, and video dubbing and translation with Seed Audio 1.5.

## 1.1.020

- MOT 360 Studio V2 adds IFC Geometry Lock for Room and Site cameras. Scan six directions, review reference coverage and compare AI takes against depth edges before stitching.
- Generate and approve one direction at a time. Previous approvals stay active until replaced. Cloud checks and image generation use credits.
- Faster Archicad IFC imports, cached geometry diagnostics and dual GPU depth capture on supported NVIDIA systems.

## 1.1.019

- Open MOT 360 Studio from Home or right-click a Workspace image to create a 360° experience. Use a photo or a Room or Site viewer camera with CAD depth maps and Scene Memory V2.
- Stitch six overlapping cloud images locally with dual GPU support. Inspect the panorama and export a single interactive HTML file.
- Open How to · Tutorial for seven guided cards and a free interactive practice room with sample HTML export. Real generations and new memory scans use cloud credits.

## 1.1.018

- Open Scene Memory V2 on Interior or Exterior New Angle cards to add approved views, preview positions and drag markers before generation.
- Reuse visible surface depth, object crops, materials and lighting across camera changes. CAD alignment tries structural edges and different lenses, with dual NVIDIA GPU matching when available. Estimated positions may need adjustment.
- Optional accuracy reports flag differences. Enable Check and fix for a correcting pass. New reference scans, reports and redraws use cloud credits.

## 1.1.017

- Draw a camera direction on your approved render for Interior, Exterior and Detail Shot. Move, slide, turn or orbit before generating.
- New Angle connects the camera guide and matching depth to Scene Memory. Import a CAD screenshot for estimated depth or capture a model view from Room or Site viewer.
- Updated the illustrated guides and fixed camera switches that could leave a previous view or depth connected.

## 1.1.016

- MOT Scene Memory reuses an inventory of visible objects from your approved render across interior, exterior and detail shots. The first scan uses cloud vision credits.
- Open Scene Lock or Lock on to review remembered objects. Studio projects positions when camera and depth data allow and uses nearby landmarks when alignment is uncertain.
- Right-click an image and choose How to use Scene Memory for five illustrated guides covering new views, attachment points, CAD alignment and camera moves.

## 1.1.015

- Right-click a finished image and choose Detail shot. Draw a box around the subject, adjust the camera and review the projected guide before generating. The complete original and the new depth map stay connected.
- Choose New angle for interior or exterior views. Open Scene Lock on the generator or Match Angle card to pin objects to surfaces and reuse their positions across cameras.
- Imported images use estimated depth when camera data is unavailable. Start with small moves and inspect uncovered areas. AI placement can vary.

## 1.1.014

- Right-click an image in Workspace and choose Create depth map. Studio adds a separate grayscale image beside the original. White represents nearer surfaces and black represents farther surfaces.
- Connect the map and the original to an image generator that accepts multiple references. Studio identifies the depth map in the prompt.
- Processing runs locally after the model downloads. Depth from a CAD screenshot is an estimate and cannot provide precise measurements.

## 1.1.013

- H3 Generation V2 adjusts the second stage using motion measured in the first pass and detail and motion scores from selected drafts when available.
- Director's Cut keeps the existing sampling step count and dual-GPU routing. Automatic finishing uses video alone for V2 shots.
- Restart Studio and its local engine to load the new refinement node. Other engines without the node continue with standard dual-stage generation.
- Fine repeating patterns can still ripple in the opening frames.

## 1.1.012

- Director's Cut can record a screen region directly to a motion reference. Workspace can capture video and screenshots.
- Dual-stage MiniMax H3 adapts to repeating lines on single-image shots with the 4-step LightX2V adapter and default 3D upscaler. H3 uses the image as guidance during generation. Inspect the opening frame for ripples.
- MOT Surface Lock follows stable details in Fusion and Ultra. Take ranking checks for a grid in the sky.
- Open Audio and 3D Model from Home or Workspace. Generate audio from Director's Cut and review cloud cost estimates before submitting.
- Faster project switching, safer audio playback and background task shutdown, and a skippable animated splash.

## 1.1.011

- Fusion V7 and Ultra V2 can stabilise moving surface textures. Overlapping local tracks reduce crawling detail on stone, foliage and fabric. Architecture enables this by default. Clear Stabilise surface texture if fine detail looks too soft.
- Windows setup has new MOT Studio artwork, dark controls and refreshed welcome and finish screens. Silent updates still run without showing the wizard.

## 1.1.010

- Ultra V2 combines local SeedVR2 restoration with Fusion V7. It checks predicted textures against the source video and can use a matching original image.
- Choose Turbo, Balanced or Master for SeedVR2 processing up to 480p, 720p or 1080p. The final output size is controlled separately.
- Eligible clips use both NVIDIA GPUs. Ultra keeps workers ready for three minutes and can reuse cached two-second preview sections when you change the reference image or finishing settings.

## 1.1.009

- Fusion V7 uses aligned frames and an optional original image to recover texture. On compatible NVIDIA GPUs, upscaling uses subpixel motion to reconstruct detail up to 4K. Larger exports use a final resize.
- Fusion can distribute frames across two GPUs and overlap encoding with motion analysis. Local edge limits help prevent halos.
- Director's Cut refreshes H3 references for final renders, flags soft takes and recommends a take using sampled detail, motion and reference matches. All takes and seeds remain available.
- Inspect the original and enhanced video together with zoom, a draggable comparison and looping previews.

## 1.1.008

- MOT Enhance can use both NVIDIA GPUs. Pro and Ultra process sections in parallel with the built-in engine and keep workers ready for 75 seconds. Fast can decode on one card and encode on the other. Filters and motion alignment still use the CPU.

- In Pro and Ultra, the Architecture preset now aligns adjacent frames before blending detail. With preservation enabled, Ultra blends overlapping sections at matching frame numbers and both modes retain source colour.

- Studio now supports H3 geometry and material guidance using an optional detail crop. These controls cannot guarantee exact preservation.
- MOT Enhance now offers local Real-ESRGAN and SeedVR2 restoration up to 1080p. Larger exports use Lanczos resizing. Missing weights download on first use.

## 1.1.007

- Studio offers full-quality H3 takes before review. Quick draft playback uses sharper scaling and skips a redundant encode for standalone takes.

- Studio includes Seed Hunt, fixed and random seeds, playback and seed reuse for individual takes.
- MOT Enhance can preview two seconds, append an enhanced copy of a selected trim or automatically finish joined H3 outputs. Local filtering and resizing support up to 8K. Frame rate conversion drops or repeats frames.

## 1.1.006

- Removed the Topaz integration throughout Studio. Older projects using retired engines load with Balanced timeline detail or Smooth video upscaling.
- Windows installation shortcuts use a dedicated lime MOT icon.

## 1.1.005

- Experimental offline Starlight controls in Director’s Cut use the installed local engine. Requires a disconnected PC, installed models and a cached licence. Offline rendering still needs verification. No external editor or cloud fallback.

- Added optional local Topaz Proteus 4 at 2× with a two-second preview. Requires Topaz Video, installed Proteus weights and NVIDIA encoding.
- Softer sage controls, dark selection backgrounds and higher-contrast labels. The lime MOT mark stays unchanged.

## 1.1.004

- New Graphite splash, Windows app identity and matching taskbar and shortcut icons. The installer is required for startup and shortcut changes.
- Updated timeline controls, account indicators, dialogs, media previews and selection colours.
- Render shows a preflight estimate. Workspace totals separate Comfy credits and OpenRouter dollars, include batch sizes and flag missing rates. Comfy ranges use the upper amount for budgeting.
- OpenRouter video estimates use matching resolution, audio, duration and supported token rates. Estimates are indicative. Reference footage, provider fallback and final usage can change the amount charged.

## 1.1.003

- Fixed a background job cleanup error that could leave video and image cards busy after completion. Cloud image progress now distinguishes uploading, waiting for Comfy and receiving the result.
- Director’s Cut defaults to Balanced for new projects. Fast, Balanced and Ultra Detail use a draft, Sharp LMS latent upscaling and one, two or three refinement steps respectively. H3 rounds dimensions to its 32-pixel grid. Previously saved projects keep their settings.
- Review a draft and choose Finish take to generate the final with the same seed and camera prompt. Chained extensions render finals directly.

## 1.1.002

- Graphite brings dark panels, lime controls and the new lime MOT mark and white wordmark across the suite. Classic gold remains available.
- Director’s Cut now combines media, the player, shot controls and an editable sequence. Advanced tools use the same timeline.
- Inspect footage at source size and preview sharpening without altering the clip. Paused previews now scale to the viewer up to 1920 pixels wide.

## 1.1.001
- Site viewer: load a location, open Aerial environment and register a north-up image by marking the site centre and entering its full width in metres. Adjust relief and neighbouring heights, trace missing roofs, and optionally add OpenStreetMap roads and shrubs. Registration is saved per workspace and location. Reopen and apply to restore it.
- Frame the final camera and open Drone approach. Scrub the path, export a local 24 fps MP4, or send two keyframes to a video card. Local renders are 3D previews. Review source credits before sharing.

## 1.1.000
- Open Film Studio from Director’s Cut or Studio on a video card. Turn a brief and reference filenames into an editable storyboard with the configured writer. Select completed shots to export an MP4 in table order, optionally with a soundtrack. Export mutes source audio.
- 1.0.506: shared geometry, finish and lighting directions for pending shots. These guide generation and cannot guarantee geometry.
- 1.0.505: serial Comfy render queue, saved per workspace. Resume reconnects to submitted jobs. An interrupted submission without an ID requires manual review.
- 1.0.504: alternate takes, side-by-side comparison, Comfy quotes and an estimated queue budget. Other cards and writing charges are separate.
- 1.0.503: camera moves and model-aware motion prompts. Apply to card copies the text only.

## 1.0.502
- Kling 4.5 Preview: choose a new 480p draft in card history and press Final to convert that take to 1080p. The same Comfy account is required within 14 days. Conversion is billed at the 1080p rate. Earlier versions did not save draft IDs, so older clips need a new draft.
- To start a fresh take with edited settings, use Generate video.

## 1.0.501
- Comfy video cards now accept start and end frames for Kling 4.5 Preview and Kling 4.0. Kling 4.0 Flash accepts a start frame only.
- In References mode, Kling 4.0 and Flash accept up to 10 images and 5 videos. Audio files are unsupported.

## 1.0.500
- Video models: every model's request is read again (new format version), and for each model the fields we do not use yet are saved with the model list (cloud_models.json, "unmapped"). Kling 4.5 Preview shows only a prompt, because its way of taking start / end frames, reference videos and audio is not one the reader knows; this lists exactly what it offers so it can be wired in.

## 1.0.499
- Video card: the model drop-down is now in groups, one heading per company (ByteDance, Kuaishou, Google...) with its models under it, and "On this computer" for local models. Headings cannot be picked.
- Clip length: models that take a range now offer every whole second (1, 2, 3, 4...), not every second one. Local models: Wan / LTX 1 to 10 s, MiniMax H3 3 to 15 s. Models that only accept fixed lengths (for example Kling 5 or 10 s, Veo 4, 6 or 8 s) keep those, because the cloud refuses anything else.

## 1.0.498
- Video: **Draft** and **Final** buttons on the video card. Draft runs the card at the lowest resolution the model offers (480p where it has it), to test a prompt cheaply; Final runs the same prompt and pictures at the best resolution up to 1080p ("pro" for Kling's std / pro). Works for every cloud video model.
- Kling 4.5 Preview prices: OpenRouter has no Kling models, so Kling runs on Comfy only. Kling has not published an API price and Comfy's list has no 4.5 row yet. Until Comfy quotes it live (the card already asks), the card shows an estimate from third-party figures (0.014 dollars a second at 480p, 0.072 at 1080p = about 2.95 and 15.19 credits a second) marked "unconfirmed estimate".
- Kling 4.5 appears in the model list on its own once Comfy offers it; its own 480p draft mode is not used yet because Comfy's request format for it is not published.

## 1.0.497
- Match Angle (Room), Mark new view: marks that name furniture (bed, sofa...) were ignored, because the prompt still said nothing may be added to picture 1. The marks now come with an explicit override: picture 1 is an empty room, each marked object MUST be drawn, whole and clearly visible, at the marked place, with its design and colours from the reference and the object sheet.

## 1.0.496
- Match Angle (Room): what the 3D shot shows behind a glass door or window (roof beams, steps, floor slab: a covered patio) is now treated as real architecture. The prompt says to draw that covered space through the clear glass, with the same beams, steps and proportions, finished like the reference, and never a plain garden, sky or white glow. Glass panes also get the same instruction in the glass notes.

## 1.0.495
- Room viewer, IFC: colours now come from ArchiCAD's own surfaces. An IFC only carries one flat fallback colour per material (hence red-brown beams and white walls), not ArchiCAD's surface colours or textures. The viewer now looks each material up by name in archicad_surfaces.json (in the MOT Studio Render folder, read from the open ArchiCAD project: 382 surfaces) and uses ArchiCAD's surface colour. Materials without a match keep the IFC colour. IFC models are re-read once (new cache).
- Pictures of the textures (timber grain, plaster) are not in an IFC. For those, save from ArchiCAD 3D window as Wavefront OBJ (File > Save As > .obj): the viewer already loads its textures.

## 1.0.494
- Video Timeline: new action **Fix faces**. Connect a clear, front-on picture of the face it should be, pick the clip, press Generate. The face is tracked through the clip (SAM 3), cut out, redrawn by MiniMax H3 reference-to-video with the FaceSwap LoRA (the person from your picture, with the clip's own expression, lip movement and head turns) and pasted back with a soft edge. The rest of the clip and its sound stay as they were. Runs on this computer: no credits. Clips are done in parts of up to 121 frames.
- Our own ComfyUI nodes for it (mot_nodes/mot_face.py): MOT Face Crop, MOT Face Paste Back, MOT Mask to Video Latent. No other node packs are needed.
- Needs on this computer: the FaceSwap LoRA, the SAM 3.1 checkpoint, the H3 video and audio VAEs, an H3 reference model and an H3 reference speed LoRA. If one is missing, the card says which.
- First version: not yet tested on a real clip on your computer. Try a short clip first.

## 1.0.493
- Match Angle (Room), all models (made for Nano Banana Pro 3, which copied the grey shot): the prompt now says every colour of the 3D shot is a placeholder (dark cupboards, brown panels, teal surfaces), takes finishes from the reference, and says a pale blue-green surface is glass, never a painted wall, with the wine room and racks showing inside it.

## 1.0.492
- Match Angle (Room): new button "Mark new view". Open the new grey room shot, draw a box or pin where something must be (for example the wine room with its racks, in the glass cubicle) and write what it is. The AI is told the exact place in the new picture (across / down in %) and draws it there with the reference photo's materials. The marks are never drawn into the picture.

## 1.0.491
- Room viewer: new button "Go to the photo's camera". It puts the viewer exactly where the reference photo was taken (found automatically). A shot from there gives a clean projection; walk a little at a time from there to your new angle. Your last shot was 6.5 m away and turned 110 degrees from the photo, so the projection smeared and the AI got little of the wine room.

## 1.0.490
- Match Angle (Room): found why no projection was made on your last runs. The Room viewer only looked at its own "reference" list, which was empty, and ignored the reference photo set on the Match Angle card, so it never tried to place the photo. It now uses the card's reference when the list has none.

## 1.0.489
- Match Angle (Room): the projection was missing on your latest runs. The new automatic search for a reference photo's camera gave up on your big model (too slow, and it never reached a match), so no projection was made and the AI had only the grey 3D shot and the photo: wine room, cupboard colours and details came out wrong. Now it first compares the photo with ALL your earlier shot cameras (not just the last nine) on a lighter copy of the model (a few seconds), and takes the best one when it is clearly better than the rest (on your files the photo's camera scored 0.34, the next best 0.18). The slow search from scratch is only a last resort, with a stricter match.
- Object sheet (wine room, cupboards, basin, tap): when the object finder fails it now tries again the lighter way, and the reason is written to the log (it failed silently on every run since last night).

## 1.0.488
- Flip: the mark editor has a new flip button (next to Move in the small box above a selection). It mirrors the object left to right; on its own it flips in place, with Move it moves, with the corner handles it scales, with the round handle it turns. The cut-out collage and the prompt use it.
- Match Angle (Room) "Mark reference": moved, scaled, turned and flipped objects on the reference are now read too. Each becomes a line in the prompt: the object, where it was in the reference, where it goes (how far, which way), its new size, turn and flip, and that the new view must show it in the matching new place.
- The mark editor now shows the object itself, cut out, at its new place with its new size, turn and mirror (a see-through preview inside the ghost box), so you see what the model is asked for. A turn is a turn in the picture (flat); for an armchair that must face another way, also write that in the box (for example: turn it to face the window).
- Apply from the mark editor on a picture card now makes a Mark & Edit card next to it (or reuses the one already connected) and runs the edit there. The Mark & Edit card has a new "Edit this result" button: it carries on from its own last result, you mark the next move, scale, turn, flip or change and press Apply edits again, round after round. "Back to the original" returns to the connected picture.

## 1.0.487
- Match Angle (Room): "Mark reference" button. Opens the reference photo in the mark editor (click an object with SAM 3, box, pin) and you write what it is or what must stay (for example: this is the glass wine room, keep the racks). Hover over the button to see the reference with its marks. New angle reads every mark: each becomes a line in the prompt with where it is in the reference. The reference itself stays clean (no marks drawn on it). Marks are saved with the card.

## 1.0.486
- Match Angle (Room): glass. The new shot shows glass (a wine-room wall, windows, doors) only as a pale blue-green tint, and the AI took it for fog or a coloured wall and left the glass out. The prompt now lists every glass pane in the view (from the shot's glass pass): where it is, how big, how near, says the tint is only a marker, and asks for real clear glass with its frame and reflections and everything the reference shows behind it (racks, bottles) seen through it.

## 1.0.485
- Match Angle (Room): when the Room viewer is closed, New angle no longer silently re-uses the last shot (the same angle again). It says so and tells you to keep the viewer open: the live shot is only taken from the viewer while it is open.

## 1.0.484  (Match Angle v2)
- Match Angle (Room) finds the camera of every reference photo by itself: no Lock, no overlay, no earlier shots needed. It draws the 3D room small from many cameras, compares each with the photo's structure, and walks the best ones (position, height, turn, tilt, lens) until the room lines up. About a minute for each new photo the first time (up to 45 s per photo); the result is remembered for that photo.
- This works for the main reference and for every extra photo connected to the card. A photo that cannot be placed is used for its look only; Room shot and depth decide the angle.
- An old wrong Lock is checked and replaced.

## 1.0.483
- Match Angle (Room): more than one reference photo. Connect extra photos of the room (the lounge, another corner) to the card as well as the main reference. Each one's camera is found (from its saved Lock or by matching your earlier shots), it is moved to the new camera, and it fills the grey gaps of the projection. If an extra photo's camera cannot be found, it is used for its look only (the status says how to line it up and Lock it).
- The new-angle prompt now says sinks, taps, glass wine rooms, stairs and doors shown by the projection must appear at that place, and grey gaps are completed from the other references.
- The projection picture is cleaned: small pinholes and cracks (grey specks) are filled from their neighbours; big unseen areas stay grey.
- No double credits: a run is only repeated on Comfy when OpenRouter refused BEFORE making anything (no key, no credit, unknown model, refused, busy). After a timeout, lost connection, "no picture" or a half-made video it is never sent again.

## 1.0.482
- Match Angle (Room): the program now finds the camera a reference photo was taken from by itself. On every New angle it draws the 3D room small from the claimed camera and from your earlier shots, compares each with the photo (edges), and uses the one that matches. If none match, the photo is used for its look only. A wrong "Lock camera" can no longer make the new angle come out as the photo.

## 1.0.481
- Match Angle (Room): fixed "new angle gives the reference back". A photo from outside the program (e.g. from Downloads) was "locked" to whatever camera was current, so the program believed it was taken from there and moved it to the new camera by nothing. Now a photo's camera counts only if the program made the picture itself or you lined it up under the photo overlay and then pressed Lock. Otherwise the photo is used for the look only and the new angle comes from the 3D shot. Old wrong locks are ignored.
- Lock camera to the photo now asks you to tick the overlay and line up first.

## 1.0.480
- Match Angle (Room): when the Room viewer's camera is exactly where the reference picture was taken, New angle now says so and waits (the new shot would be the same angle). Press New angle again within 90 seconds to make it anyway.

## 1.0.479
- Every picture on the canvas now has a "DoF / FX" button (shown on hover next to Draw and SAM 3): it opens the Depth of Field / Lens FX card for that picture, with Glass marking.
- Edits sent to an Image Generator from the markup window now keep the picture's own resolution (the size tier nearest to it) instead of the card's default 2K.

## 1.0.478
- The moved box now has dotted lines from the corners of the old place to the corners of the new one, like in the reference video.
- Scale and turn: the corners of the selected box scale it (the object is told to become that much smaller or bigger), the round handle above it turns it (snaps to 15 degrees; the object is told to turn the same way). The rough collage sent to the AI follows the same size and turn. The "Moved" button on the right resets all three.
- Any selected object (a chair, a plant) can also just get a text, for example "change the colour to ...", with or without moving it.

## 1.0.477
- New card "Depth of Field / Lens FX" for any picture you put on the canvas (a photo, a render, a Room shot): no AI, no credits. Connect the picture (or right-click it > Depth of field / Lens FX for this picture...), press DoF, and the depth is worked out from the picture itself; choose the lens, click where the focus should be, add Lens FX (bloom, glare, flare). The sharp picture stays in the card's history next to the blurred one.
- Glass: press Glass... and click the windows and glass doors. The blur then looks through them (what is behind the glass decides the blur), the Glass slider sets how much the pane itself counts, and Frost softens what is seen through it.

## 1.0.476
- Fixed: Match Angle (Room) did not take on the new angle. With a live Room shot the shot and its depth map were refreshed on Run, but the "Room projection" (the reference laid onto the room) stayed from an earlier shot, so it showed the old angle and the model copied that (card showed Room shot 66 with Room projection 64). The projection is now remade for every new shot (or disconnected when none can be made), and a projection or depth map that belongs to an older shot is left out of the run with a message. This holds for every image model, since the wrong picture was being sent to all of them.

## 1.0.475
- Image and video cards: with no OpenRouter key (or OpenRouter out of credit), a model that only exists on OpenRouter now switches by itself to the same model, or the nearest one, on your Comfy credits and says so in the card ("No OpenRouter key: using ... on your Comfy credits instead"). Models both services have already did this. When there is no matching Comfy model (for example HappyWan), the card says so plainly and names what to pick.

## 1.0.474
- New Move tool in Mark & Edit (and when you mark a picture on the canvas): click an object (the whole of it is selected), or drag a box round it, then drag it to where it should go. A cyan dashed box shows the new place. Several objects can move at once, each with its own extra text ("change to concrete finishes"). Apply sends the marked picture plus a rough collage showing every object at its new place, and the AI redraws the picture with the gap filled in behind it and correct perspective, shadows and reflections.
- The selections look like frosted glass with rounded edges (white outline, soft fill, corner handles, a dark "Move Selected area" label), and the moved object shows as a second glass box at its new place.
- A small box floats under the selected area: type what to change, press + to attach reference pictures (several allowed, shown as thumbnails; with no text the AI is told to replace it with what the pictures show), the arrow means done, the bin removes it. The button at the bottom reads "Apply N changes".
- Drag a selected area (or its glass box) with any tool and it is taken as a move, no need to switch tool first.
- Video cards: new "Move objects" button. One picture connected: mark and drag the objects, and the motion ("the table glides to the left...") is written into the prompt with the camera locked. Two pictures connected (before and after the move): the clip glides the objects from one picture to the other.

## 1.0.473
- Fixed: pressing New angle (Room angle card) no longer freezes the program. With a live shot connected, the full size shot, depth map and glass pass were drawn on the main window's own thread, which could take a minute or more on a big model. They are now drawn in the background (the card's status shows it), and the run starts by itself when they are ready.

## 1.0.472
- **Graphics card viewport.** The Perspective view is now drawn by your graphics card: smooth, filled shapes, even with thousands of scattered copies. If a computer cannot do it, Forge quietly draws the old way. Views > Use the graphics card turns it off.
- **Live preview** (button on the toolbar, or F10). The Perspective view turns into a real path-traced picture of your scene, with materials, lights and shadows. It starts rough and gets cleaner in steps while you wait, and restarts when you change the scene or move the view. It runs in its own engine, so editing never waits for it.

## 1.0.471
- **Import models, for example from ArchiCAD.** File > Import model reads OBJ, FBX, glTF (GLB), STL, PLY and USD. In ArchiCAD use File > Save As (or Publish) and choose OBJ, FBX or glTF. A model saved in millimetres is brought to metres by itself. If an OBJ lies on its side, switch "Model is saved upright on" in Modify. The surfaces and colours that came with the model are kept in the render until you pick a material.
- **Materials.** Every shape has a material for the render: Matte, Glossy, Metal, Glass or Glow, with Roughness, Metallic, Glass and Glow settings, and an optional picture (wood, concrete, brick) wrapped round the shape. Saved with the scene.

## 1.0.470
- **Wire nodes together by dragging.** A node that needs another shape (Scatter, Copy to Points, Boolean) has an orange input dot at the top right. Drag from the bottom dot of any shape to that dot to connect them; click the dot to unplug. The wire is drawn between them. The shape list in Modify stays in step.

## 1.0.469
- **Edit Poly** (3ds Max style). Modifiers > Edit Poly, then choose Point, Edge or Face. Click in a view to pick (Shift adds), then Extrude, Inset, Bevel, Subdivide, Flip, Weld, Scale, Move or Delete (the Delete key works too). With the Move tool, drag a picked selection straight in the view.
- Every step is kept in the Edit Poly node, so you can Undo last, Clear, switch the node off with Bypass, or put modifiers after it. Saved with the scene.
- The command panel is wider and its buttons are easier to read.

## 1.0.468
- **Houdini style nodes in the Network.** Every shape and every modifier is a node with a cube, a flag strip and a halo. Move the pointer over a node and a wheel of flags opens: **Display / Render** (eye, blue), **Template** (pink; click again for a selectable template), **Bypass** (yellow), **Information** and **Freeze (lock)**.
- The display flag moves along the chain: click it on an earlier node to see and render the shape as it was at that step. Click it on the node that already has it to hide the shape.
- Template shapes show as a ghost and are not rendered. Frozen nodes and shapes cannot be changed. Bypassed nodes are skipped.
- Nodes are in columns, one per shape, pan with a drag and zoom with the wheel.

## 1.0.467
- **The 3D engine updates itself.** The suite's Update (and Forge: Help > Update the 3D engine) looks for a newer engine once a day, downloads it, runs it through a test of every modifier and node, and only switches to it when all pass. If anything fails, the current engine stays. No new installer needed.
- **New modifiers appear by themselves.** Forge asks the engine which modifiers it has and lists any beyond the hand-made ones under Modifiers > More modifiers, with their settings. Added: Screw, Wireframe, Shrinkwrap, Build, Corrective Smooth, Laplacian Smooth.
- Fixed: the Edge Split modifier did not work.
- Help > Licences in Forge.

## 1.0.466
- **MOT Forge (stage 2): the 3D engine is built in.** It comes inside the installer and runs hidden in the background, so there is nothing to download or install. Needs the full installer (a bigger download, about 450 MB).
- **Modifier List** (Max style): Bend, Taper, Twist, Stretch, Noise, Push, Shell, TurboSmooth, Symmetry, Array, Chamfer, Relax, Optimize, Spherify, Cylindrify, Wave, Boolean, Edge Split, Weld, Triangulate, Remesh. Each has its own settings, a stack you can reorder, switch off or remove.
- **Procedural nodes** (Houdini style): Scatter, Copy to Points, PolyExtrude, Subdivide, Mountain, Array, Transform, Blast by Normal. The Network tab shows every shape as a chain of nodes.
- **USD:** make an asset from any shape, keep a library folder, place assets, import and export USD, and reload a USD shape when its file changes on disk.
- **Lights and cameras:** Sun, Light, Spot, Camera. **Render:** a finished picture by path tracing (Draft, Good, Final), saved in the Gallery folder. Save and open scenes (.motf). Spreadsheet and USD Stage tabs.

## 1.0.465
- **MOT Studio suite:** the Home page now has two tabs at the top: **MOT Studio AI** (Workspace, Render, Models, Cloud, Director's Cut, Gallery, as before) and **MOT Forge** (the 3D program). Click MOT Forge and its window opens; the "Open MOT Forge" button opens it again. The program is now called MOT Studio in its title bar and banner.

## 1.0.464
- **MOT Forge (stage 1):** the 3D workspace now has its own MOT window, not the 3D engine's. 3ds Max style menus, toolbar, four views and Create / Modify panel, with a Houdini style shelf and node network, and the MOT logo. Add shapes (box, sphere, cylinder, cone, torus, plane), click to select, Move / Rotate / Scale by dragging, change size, position and colour in Modify. Simple mode (on by default) shows hints for beginners.
- Open it from the + menu on the canvas ("MOT Forge (3D)...") or from the Room viewer. Nodes, USD, lights and rendering come in the next steps; the 3D engine will run hidden as the engine.

## 1.0.463

- NEW (work in progress): **Studio 3D**, a the 3D engine add-on called MOT Fusion that mixes 3ds Max and Houdini in one simple panel. Start it from the Room viewer (Model section > Studio 3D) or the + menu. It needs the 3D engine 4.2 or newer (free, blender.org); the program finds it, or asks for blender.exe once.
  - Create: Max style primitives, lights and camera.
  - Modify: a Max style Modifier List (Bend, Taper, Twist, Noise, Shell, TurboSmooth, Symmetry, Array, Chamfer, FFD, Boolean and more) with the stack and its settings in one place.
  - Procedural: Houdini style nodes you stack like a network: Scatter, Copy to Points, PolyExtrude, Subdivide, Mountain, Array, Transform, Resample, Blast by Normal. Each shows its settings by name.
  - USD: a library folder, Make asset from the selection, Place, and Reload when a USD changed on disk (so edits made in another USD program come back).
  - Press Q in the 3D view for the Fusion pie menu.
- The Room viewer now opens USD, USDZ and .blend files (a hidden the 3D engine converts them).

## 1.0.462

- Icons on the controls inside the cards: the image generator (Generate, Write prompt, Detail 2x, Web search, Cut out, Upscale, Depth of field, Lens effects...), the video generator, the video upscaler, Match angle (room / exterior) and Match angle (Reference, Swap, Room viewer, Lock camera, Object sheet, Check and fix...), Mark & edit and more.
- New switch "Icons only on cards" (in the + menu and the card right-click menu): the words move into the tooltip and only the icon shows, for a calmer, smaller card. Off by default; the words stay for Generate, Depth of field and Lens effects because they change while you work.

## 1.0.461

- A new set of clear line icons for every card and generator (upscalers, camera angles, variations, crop, adjust, expand, remove background, neural enhancer, video timeline, mark and edit, area upscale, video frame, redo region, prompt agent, site and room viewer, match angle, text, list, note, capture, upload and more). Each card now has its own icon: no two share one any more.
- The icon also shows in front of each card's name on the canvas.
- Next: icon buttons with tooltips for the controls inside the cards.

## 1.0.460

- Room viewer: crisper, cleaner look. Each section is now a card with its own icon and a fold-out chevron; buttons carry icons (open, floor, overview, reset, box, save, pin, take shot); gold primary buttons for Open model and Take shot; even spacing and field heights. Same tools, same names.

## 1.0.459

- Room viewer: tidier, friendlier layout. The picture now has the whole left side; the controls sit in one panel on the right in folding sections (Model, Walk and lens, Camera, What to show, Match the reference photo, Views and output). Take shot is a big button that stays in reach at the bottom of the panel. The "make a model from a picture" tools are tucked into their own section. Nothing was removed or renamed.

## 1.0.458
- Room viewer (and every Match angle view that uses it): fixed the flashing and shimmering while you walk or look around an IFC model. Found by going through your screen recording frame by frame: walls flipped between white and grey, dashed seams ran down flat walls and a stippled dark streak jumped around beside near walls. Three causes: (1) IFC layers that lie exactly on top of each other (a wall and its finish) fought for the same pixels, and the winner changed with every step; they now always rank the same way. (2) The soft corner shadow (ambient occlusion) let a far wall behind a near edge cast a dark halo that shimmered; it now only darkens real creases and corners. (3) Depth precision: the camera's near plane is 10 cm instead of 5 cm and the model is sent to the graphics card relative to its own middle, so an IFC far from the origin keeps its detail.

## 1.0.457
- Room viewer: the camera now works like V-Ray's Physical Camera. New "Camera" row under the lens: Film (sensor width, 36 mm full frame by default; with the focal length it sets the field of view, shown beside it as degrees across and down), Shift H and Shift V (lens shift as a fraction of the film width: raise the frame without tilting, so walls stay parallel), Distortion (barrel when positive, pincushion when negative), Vignetting (cos^4 light fall-off towards the corners) and Straight verticals (the camera stays level when you look up or down and the film shifts instead). Wide lenses such as 12 mm keep their natural perspective stretching at the edges; distortion and vignetting are added on top when you ask for them. Reset camera puts everything back.
- It applies everywhere the viewer draws: the live view (graphics card and processor), the shot, its depth map and glass pass, the live card, the reference projection and the yellow section box outline. A lens with nothing set renders exactly as before. While the lens is shifted or bent the "fused room" option is skipped. The shot's .cam.json now also records the lens settings.

## 1.0.456
- Depth pass from a picture is now much more accurate, down to single blades of grass and leaves. It uses the larger Depth Anything V2 model (about 390 MB, fetched once; the small one is the fallback), reads the picture in overlapping tiles at the model's full resolution (3 x 3 = 2x detail), fits every tile to the whole-picture pass so distances agree, then snaps the depth to the picture's own edges at full size. It is saved with a 16-bit copy (no banding) and the blur reads that copy untouched, without the coarse smoothing used for viewer depth maps. If the larger model or tiling fails, the plain pass is used instead.

## 1.0.455
- Match angle card: new Interior / Exterior switch. Exterior keeps the same method (the new shot is locked, the depth map orders near and far, the reference gives the look) but with outdoor wording and a much fuller inventory: wall, roof and glazing materials at true scale, every tree, shrub, lawn and bed (kind, height, spread, colour), paving and edging, boundaries, vehicles, neighbours, hills, sea, horizon, sky, sun direction, shadow length, reflections in glass with the interior faintly seen through it, haze with distance, and the rule that anything behind the camera or outside the frame is left out. The shot plan, object sheet, check-and-fix pass and the Seedream short prompt all follow the switch, and the viewer button opens the Site viewer in Exterior.
- Depth of field: "Make the depth pass from this picture" on the DoF window. It works out a z-depth pass (white near, black far) from any finished picture on this computer, shows it on the canvas as "Depth pass (z)", and lets you click the spot that should be sharp on the picture itself (for example the far hills) and re-blur without a new generation. A depth map connected from the Room or Site viewer still wins, and it is the one that sees through glass exactly.
- Fixed: clicking the sky or the far black part of a depth map to focus there blurred that very spot (the click was read as the far distance, the blur treated black as farther). The two now agree.

## 1.0.454
- Fixed Upscale clip stopping with "'NestedTensor' object has no attribute 'dim'" when the 2D latent upscaler is used. The clip's picture and sound travel together in the model; the 2D upscaler tried to enlarge that bundle as if it were only a picture. It now enlarges the picture part, resizes the matching mask part and passes the sound through untouched. (The engine restarts once after the update to load the changed node.)

## 1.0.453
- The Director's Cut now has its own project folders along the top, separate from the Workspace ones (its own list in projects_director.json): a new Workspace project no longer appears in the Director's Cut and the other way round. Each folder has its own inputs, notes and timeline. Your existing Director's Cut stays in the first folder, "Main project". Right-click a folder chip to rename or remove it (the file stays on disk). "Save a copy" is Workspace only again.

## 1.0.452
- Fixed "Something went wrong: cannot access free variable 'sig'" when pressing Upscale clip on the timeline (any run that was not the Crisp ComfyUI refiner). The sigma, fraction and sampler settings were shadowed inside the job; they now use the values set up before it.

## 1.0.451
- "Matching the enlarged picture to the source" is about 5 times faster. It was slow because two of its blend steps were calculated one formula at a time for every pixel of every frame; they now use the video engine's built-in blends (the same maths), and the edge map is made at half size (it is blurred anyway). Same picture: on a test clip the result differs from the old one by 54 dB PSNR (not visible).

## 1.0.450
- Fixed a price-quote error ("object of type NoneType has no len()") that was logged many times a day: the quote job read a variable that had already changed by the time it ran.

## 1.0.449
- Photo match: zoom with the mouse wheel. On the plan (right) the wheel always zooms; on the photo (left) it zooms with Match points, Stand corners, Lasso and Hide a part, and with Ctrl + wheel for the other tools (Move the model and Move the camera keep their wheel). Zoom goes to the spot under the mouse, up to 16 times. Hold the middle mouse button to drag the zoomed picture, press Home to see everything again.

## 1.0.448
- Photo match, Match points: placed points can be fine-tuned. Drag a blue point on the photo (or an orange one on the plan) and the camera follows live while you drag; the picked point is ringed in white. With a point picked, the arrow keys move it one pixel (Shift = a quarter pixel). A magnifier in the corner of the photo shows the spot close up with the model over the photo. Right click a point to remove that pair.

## 1.0.447
- Photo match, Match points: the yellow stand corners are hidden unless the "4 stand corners" tool is in use (they were mixing with the Match points and the camera they solve assumes a 20 x 30 m rectangle). A banner on the photo says what to click next: the spot on the plan, then the same spot on the photo, up to 4 pairs.

## 1.0.446
- Timeline zoom slider under the buttons: slide left and the whole timeline squeezes into view, right for big clips; the playhead stays where it is on screen. "Fit all" fits everything in one click. Ctrl+wheel moves the slider too. The ruler shows minutes when zoomed far out.
- Pick many clips: Ctrl or Shift + click adds or removes one, drag a box on empty space round several, Ctrl+A or "Pick all" picks every clip, Esc picks none. Delete (or "Delete picked (n)") removes them all in one go, Ctrl+Z brings them back. Dragging one of the picked clips moves them all together.
- "Insert at playhead...": adds clips exactly where the playhead is; a clip under the playhead is cut in two and everything after it on that track moves along to make room.

## 1.0.445
- Director's Cut now has the same project folders as the Workspace, along the top (folder chips, + for a new project, right-click to rename or remove). Each project has its own Director's Cut: its own inputs, notes and timeline. Click a chip and the page switches to that project and stays in the Director's Cut. The chips are shared with the Workspace, so a project is one job in both places.
- Your existing Director's Cut stays with the first project, nothing moves. "Save a copy" on the Workspace copies the Director's Cut too.

## 1.0.444
- Photo match: the side panel is now three steps: 1 photo and model, 2 line it up, 3 cut to the stand. The panel scrolls; the exact camera and model numbers are tucked behind one button.
- Cutting is one gesture: "Cut round it (lasso)", click round the house and its own ground, then double click (or Enter) and it cuts at once. Choose "keep what is inside" (cut-out, like Photoshop) or "hide what is inside". Right click or Backspace removes the last point, Esc drops the outline, Ctrl+Z undoes the cut.
- "1 click: hide the terrain mesh" for the contour ground.
- Move the model with the keyboard: arrows nudge (Shift fine, Ctrl big), Q / E turn, PageUp / PageDown raise. The arrows follow the photo's view direction.

## 1.0.443
- Photo match, Blend: the written request now describes what you did by hand in Photoshop: only the house AND its CAD platform (lawn, driveway, paving) are re-rendered as real materials, in the photo's own low sun with shadows on the bush, edges of the platform blended into the land; everything outside stays identical. The original photo is kept outside the house and platform with a slightly tighter soft edge.
- Photo match: for that cut-out, do not hide the ground mesh: draw the Lasso round the stand and press "Hide outside lasso". The house and the ground inside the outline stay.

## 1.0.442
- Photo match now draws on the GRAPHICS CARD (OpenGL, off screen) when there is one: a tick box "Graphics card" in the Look section, on by default, with a note beside it saying which card and how long a picture took. The picture and the depth (for clicking points, hiding parts and cutting) come from the card; the model stays on the card and only the camera changes, so a big IFC moves smoothly. If the card cannot do it, or it failed on the last start, the processor is used automatically (a safety flag is kept while the first picture is drawn, so a driver crash switches the card off for the next start instead of repeating).
- IFC reading made stronger. An IFC where the fast reader stopped early (only one wall came through) is now read element by element, and an element that fails (often a wall with a window cut out of it) is tried again without cutting the openings. If some elements still cannot be read, the model's info line says "Only X of Y elements could be read" with the first reason, and the run log lists the problems. A model that was only read in part is no longer kept in the cache, and old cached IFCs are read again once.

## 1.0.441
- Photo match: for a model that has its own ground (terrain with contours, the stand boundary) there is now a way to place it on the photo exactly: tool "Match points". A top view (plan) of the whole model opens beside the photo. Click a spot on the plan (a stand corner, a road edge), then the same spot on the photo; four pairs or more work out the camera (position, direction, height and lens). The model is then in its real place, so the building sits exactly where it is in your IFC.
  - "Hide the ground mesh" hides the terrain (the biggest connected piece of the model) so only the building shows; "Hide a part" hides whatever you click; "Show all parts" brings everything back.
  - To cut the building to the stand: draw round the yellow boundary with the Lasso and press Hide outside lasso.
- Photo match: FIXED a memory fault that could crash the whole program (and gave wrong colours) when the model was drawn. This is very likely the crash on opening the IFC.

## 1.0.440
- Photo match: fixed a crash when opening the IFC / 3D model. The model is now drawn in the program's main thread (before it was drawn in a background thread, which can bring down the whole program on some machines), and a bad value can no longer reach the ground grid. If anything still goes wrong the steps are written to the run log ("PHOTO MATCH: ...") and a crash report goes to photo_match_crash.log in the MOT_Studio_Render folder.

## 1.0.439
- Photo match: new "Blend into the photo (AI makes the house real)" button. It saves the picture, puts it on the canvas and makes an Image Generator card next to it with the picture connected, a prompt written (keep the house exactly, match the light and shadows, remove any outline) and a Seedream model chosen when there is one. Press Generate: one request.
  - The result keeps your original photo exactly everywhere except round the house (its shape grown a little so its shadows and the ground it touches can change), with a soft edge. The AI's own picture stays in the card's history (arrows); the one with your photo kept is shown.
  - Photo match also saves the house mask next to the picture (name_house.png).

## 1.0.438
- NEW Photo match: lay your 3D model (IFC, GLB, OBJ...) over a photo of the site (a Google Earth screenshot, a drone or street photo) and line it up like a perspective match. Open it from the Go to menu ("Open Photo match"), or right-click a picture on the canvas.
  - Click the four corners of the stand (or any ground rectangle you know the size of), type its width and depth, and the camera (position, direction, height and lens) is worked out for you. Drag a corner to correct it. Or set the camera by eye with the boxes, the Move camera tool and the ground grid.
  - Move model: drag it along the ground, wheel turns it, Shift + wheel raises it. It starts in the middle of the stand.
  - Cut: Erase brush (left hides, right brings back), Lasso (hide inside or outside), "Keep only inside the stand", Undo.
  - Save: the picture with the model on the photo, the model alone with a see-through background, and the settings; Save and send puts it on the canvas.

## 1.0.437
- Lens FX no longer burns out bright surfaces (sunlit duvet, white linen) when Depth of field and Lens FX are on. Bloom and glare now come mostly from real compact lights (lamps, window glints); big lit surfaces glow only a little, and surfaces that are already bright take little added glow so they keep their texture.

## 1.0.436
- NEW "Fused room" mode in the Room viewer (its own tick box next to Depth map, OFF by default: with it off, Take shot works exactly as before). It needs the first frame locked (a reference photo and a moved camera) and the 3D model (IFC) loaded.
  - Fills the gaps: the places the photo never saw but the model has a surface for (the floor behind the bed, the wall behind a lamp, the ceiling) are no longer flat grey in the projection: the wall and floor simply continue, coloured from the nearest photo pixels and softened. What the model has nothing for (outside, sky) stays grey.
  - Fused depth map: for walls, floor, ceiling and door the model's exact depth is used wherever it agrees with the photo's own depth (straight edges, no stretching, no holes); where they disagree (furniture the model does not have, or has wrong) the photo's depth is used. The depth map keeps the same near / far scale as before. With glass in the view the depth map of a fused shot has no glass mixed in.
  - The status line says how much of the view was filled from the model.

## 1.0.435
- NEW "Whole room" tick in Picture to 3D object (TRELLIS). Normally TRELLIS cuts out the foreground (the bed set) and builds only that, which is why you got the bed and nightstand without the room. With "Whole room" ticked the background removal and the crop are skipped and the whole picture goes in (on a square dark canvas), so the walls, vanity wall, painting and bed are built together. A room is a hard job for an object generator, so the detail is softer than for one piece of furniture: set "Largest size" to the room's real length (4 to 6 m). It only applies to the built-in TRELLIS.2 workflow, not to a custom workflow you chose.

## 1.0.434
- FIXED Auto-mark putting pins in the wrong places (the painting on the floor). The picture model gives each object's box as top, left, bottom, right, and Auto-mark read it as left, top, right, bottom, so every object was looked up in the wrong spot of the reference. It now asks for and reads the boxes the way the model gives them (as the exterior Match Angle does). Two of the same object (two lamps, two bedside tables) both get a pin (Lamp, Lamp 2). A pin on an object that is cut off by the frame now sits inside the frame, not on its edge. Tested on your shot 54: mirror, chair, both lamps, both bedside tables, painting and bed all land on the right objects.
- Press Auto-mark again on the same shot: the earlier automatic pins are replaced (a new reading is made once).

## 1.0.433
- Auto-mark now puts the pins where the objects really are. Before, the objects were read from the grey projection and the pins landed on the wrong spots. Now the objects are found on your finished reference (one small request, remembered), each one is cut out with SAM like the Select tool does, and every pixel of the cut-out is moved to the new camera through the same camera move that made the projection, nearest surface winning, so an object hidden behind the bed stays hidden and one that is out of the new view gets no pin. Each pin sits deep inside the visible part of its object.
- Take shot now also saves an object map next to the projection (room_map_NNN.npz). Shots taken before this update have no map: press Take shot again (first frame locked), then Auto-mark the new shot.

## 1.0.432
- NEW "Auto-mark" button on a Room shot card (next to Draw and SAM 3, shown when you hover the card). One press reads the moved reference that was made with the shot and puts a named pin (Mirror, Vanity, Chair, Plant, Lamp, Painting...) on the grey shot where each object lands in the new view, so you no longer place them by hand. Your own marks are kept; pressing it again replaces only the automatic pins. It uses one small picture-reading request, remembered for that projection (a second press costs nothing). Move or delete any pin in the Draw / SAM 3 window. It needs a shot with a moved reference (a locked reference photo and a camera that has moved).

## 1.0.431
- Match Angle (Room) goes back to the request of 1.0.425, the one that produced your good result (v83: vanity, mirror, plant, chair, painting, pillows and lamps all kept). The later changes to the request (object sheet from the sharp reference, skipped planning call, projection as the picture to edit) are removed. Soft highlights and the DoF / Lens FX presets stay.

## 1.0.430
- First/last frame with Seedream (Lock camera + Object sheet ticked): the Room projection is now the picture Seedream edits, with the object sheet beside it. Before, the grey Room shot was the base, and because its CAD furniture differs from your finished render, Seedream followed the grey model and dropped the painting, mirror, vanity, chair, plant and ornaments. Now every object stays where the projection puts it; Seedream only sharpens what the camera move smeared and fills the grey gaps.

## 1.0.429
- Match Angle (Room): one paid request less. With Lock camera, Object sheet and Seedream, the extra "planning what the new view shows" request (it uploaded the shot, depth and reference pictures to a text model) is skipped, because the short Seedream request never used its answer. The room description and object sheet are still made once and remembered, so later runs of the same reference cost nothing extra.

## 1.0.428
- Match Angle (Room): the object sheet is cut from the sharp picture, not the copy with depth of field or lens effects baked in, so small objects and ornaments keep their detail.

## 1.0.427
- Presets for Depth of field and Lens FX. Both dialogs have a Preset list on top: built-in looks (interior gentle/shallow, portrait wide open, cat's eye vintage, cinema anamorphic, macro; soft bloom, window glare, starburst, lens flare, dusty vintage) plus your own. "Save as..." stores the current settings under a name (marked with a star), "Delete" removes one of yours. A preset holds the look only, never the focus spot or a picture file.

## 1.0.426
- Depth of field: no more clipped highlights. Bright spots on linen, pillows and lamps were boosted too hard and cut off to flat white when blurred. The boost is gentler and the brightest values now roll off softly instead of clipping. The Highlights slider still works the same way, just less harsh.

## 1.0.425
- Match Angle (Room) with Seedream: the vanity, chair, mirror and plant no longer disappear. The short Seedream request used to send only the Room shot and an object sheet that held just the labelled objects (the bed), so anything else in the reference was dropped. It now also sends the Room projection and the object sheet lists every significant object of the reference.

## 1.0.424
- Room viewer: Z-depth range. New "Fixed Z-depth" tick box with Near and Far (metres) next to Depth map: white = near distance, black = far distance, like V-Ray's Z-depth min/max. Off = automatic (the boxes show what was chosen). The live depth card uses the same range. The range is saved with the depth map, so the depth of field reads the right metres.

## 1.0.423
- The Room depth card is live too: when you move the camera in the Room viewer, the depth map on the Match Angle card follows together with the live shot (with glass layers and the same grey scale as the final map).

## 1.0.422
- Room shot and depth map: glass behind glass now shows. A balustrade or handrail seen through a window used to be hidden by the window's glass; up to four glass layers are now drawn, far to near, in both the shot and the depth map (glass keeps its own grey by opacity).

## 1.0.421
- Fix: the Take shot button made the files but put no cards on the canvas (since 1.0.412): the button's click was read as a request to update a live card. Take shot works again: new Match Angle card, shot, depth map and projection.

## 1.0.420
- Take shot: if putting the shot on the canvas fails, the Room viewer now says what went wrong on its bottom line (and keeps the details in place_error.log next to the shots), instead of failing silently.

## 1.0.419
- Fix: Take shot failed ("The shot failed", no cards on the canvas) in 1.0.418 because of a slip in the new sharp-reference lookup. Take shot, the depth map and the moved reference all work again.

## 1.0.418
- The reference moved to the new camera now uses the SHARP picture, not the copy with depth of field and Lens FX baked in (the baked blur was being carried into the next frame).

## 1.0.417
- Crash fix (Take shot with a locked reference): the picture bytes were read after their owner was freed, which closed the program (and gave a black projection). Fixed; the moved reference now matches the first frame exactly when the camera has not moved.
- The graphics card path for the blur is now OFF by default (it crashed the program hard on one machine, and a driver fault cannot be caught). It only runs if the environment variable MOT_GPU=1 is set.

## 1.0.416
- First frame to last frame: when a Room shot is locked to a finished picture (Lock camera to the photo), that picture is now moved to the new camera using the picture's OWN depth, so chairs, plants and sofas land where they really stand (before, it went through the CAD boxes and furniture was stretched). What the first frame could not see stays flat grey for the model to fill in. If the picture's depth does not agree with the model it falls back to the old way.
- Graphics card: the blur and Lens FX work use the graphics card (OpenCL) when it is faster than the processor. A quick race at first use decides; otherwise the processor is used.
- Fixed the flashing on the card while moving Depth of field or Lens FX settings: only the picture is swapped now, with no reload or fade-in.

## 1.0.415
- Depth of field: 12 f-stops now (f/1.2, 1.4, 1.8, 2, 2.8, 3.5, 4, 5.6, 8, 11, 16, 22) plus Macro. The blur size follows the f-number smoothly; the old f/8, f/4, f/2.8 and f/1.8 look the same as before.
- New "Cat's eye" slider in the DoF window (optical vignetting like V-Ray): towards the corners the lens barrel cuts the opening, so out-of-focus highlights become lemon shapes pointing at the centre. Works live and after generation.

## 1.0.414
- Room shot now draws glass and glass balustrades (tinted over what is behind them), like the Room viewer shows them. Before, see-through surfaces were left out of the shot.
- The Room depth map gives glass its own grey value, mixed in by how see-through it is (like V-Ray's Z-depth with refraction/opacity), and glass is only counted where it is not hidden behind a wall. The depth of field keeps reading a glass-free copy plus its own glass pass, so the Glass slider still works.
- Depth of field is now ALWAYS made after the picture, from the depth map. The prompt never asks the model for blur any more (before, a card without a connected depth map still asked for it).
- Take a new Room shot to get the glass (older shots stay as they were).

## 1.0.413
- Lens FX now reads the depth map too. The lights are found in the sharp picture and spread by the same blur circle as the depth of field, so out-of-focus lights keep their glow (soft and weak rays) while lights in focus give crisp rays. New tick box "Follow the depth map" on the Lens FX Main tab.

## 1.0.412
- NEW Live Room shot. The "Room shot" card on the canvas now follows the Room viewer's camera: move, turn or change the lens in the viewer and the card's picture updates a moment later (a small live preview). Double click the card to open the Room viewer at that camera, move it again, and when you like the view just press Run on the Match Angle (Room) card: the full size shot and its depth map (and glass pass) are drawn from the viewer's camera right then, in the same two cards, so nothing new piles up on the canvas. If the live view has changed but the viewer is closed, Run stops and tells you to open it first (so no credits go on an old view). Cards from shots taken before this build are not live: take one new shot with Take shot and that card is live from then on.

## 1.0.411
- NEW Glass in the depth of field. The Room viewer now also saves a glass pass with each shot (room_glass_NNN.png: where the see-through surfaces are and their own depth). Two new DoF sliders use it: Glass (0 = look straight through windows, what is behind decides the blur, as before; 100 = glass counts as a solid surface, like a plain Z-depth; default 35, so glass slightly obscures) and Frost (frosted or dirty glass: everything seen through it is softened by a fixed amount). Focusing on a window itself now works too. Shots taken before this build have no glass pass: take the shot again.

## 1.0.410
- NEW LIVE preview: while the Depth of field or Lens FX window is open, every change you make (lens, blades, focus spot, bloom, glare, scratches...) is worked out in the background and shown on the card itself, about a second after you stop moving the control. Nothing is added to the history until Apply; Cancel puts the card back as it was.
- CHANGED Depth of field and Lens FX are always made AFTER the picture exists, never asked of the model (the prompt only asks for everything sharp). Depth of field also works with no depth map connected (the picture's own depth is used). Apply now runs the new settings on your latest picture straight away, with no new generation and no credits.

## 1.0.409
- FIX Depth of field now checks that the Room viewer's depth map belongs to the picture. If the model drew a different view than the shot (wider, shifted), the blur used to land on the wrong things; now the depth is estimated from the picture itself, scaled to the shot's near and far, and the focus spot is taken from where you clicked on the picture.
- FIX Depth of field and Lens FX are applied again to pictures made with the Fit button (broken in 1.0.406-1.0.408).

## 1.0.408
- CHANGED Lens FX glare is now made the way V-Ray does it: the lens opening is built as a picture (blades, occlusion, grating, scratches, dust, an optional obstacle picture) and its diffraction pattern is the glare. Rays now come from the blade count (even = that many rays, odd = twice as many), and scratches and dust break the rays up for real. Small bright lights make rays; big lit surfaces only bloom.
- NEW Lens FX tabs: Main, Aperture (blades, rotation, streak blur, colour fringes, peripheral grating with density/length/zoom/slope/strength, occlusion with percent/symmetric/rotation/arc), Scratches (pattern random/stripes/square/hex, streaks, density, length, slope and width variance, zoom, rotation, symmetric), Dust (pattern random/square/hex, density, radius variance, jitter, zoom, rotation), Images (obstacle picture with zoom/rotation/strength, filter picture from V-Ray's Lens Effects Generator, random pattern).
- NEW Depth of field: Bokeh image button, a picture of the lens opening used as the shape of every out-of-focus highlight.

## 1.0.407
- NEW Lens FX button (next to Camera and Fit), made after V-Ray's LensFX: BLOOM (soft glow round bright light), GLARE (rays from the aperture blades, one per blade edge, with Streak blur, Lens scratches and Lens dust) and LENS FLARE (ghost images of the lights across the frame). Controls: Opacity, Intensity, Threshold, Size (% of the diagonal), Bloom/Glare mix, Rotation, Tint (cold or warm), Blades, Pattern. Live preview on your latest picture. It is added after the depth of field to every new picture, as its own picture in the history (the sharp and the blurred ones stay). Nothing in the picture moves.
- NEW Depth of field gets V-Ray's two bokeh controls: Centre bias (above 0 a brighter rim, below 0 a brighter middle) and Anisotropy (stretches the highlights sideways or up and down, like an anamorphic lens). The old Rim slider is now Centre bias.

## 1.0.406
- FIX Depth of field no longer blows out the whites or leaves a pattern: the highlight boost now only touches small bright points (lamps, glints), not walls and bedding; the blur is blended smoothly between circle sizes, so the bands and grid on the near bedding are gone; the depth map is kept in full precision. The blade shape of the bokeh is unchanged.

## 1.0.405
- NEW Fit button (next to Camera) on Match Angle (Room) and the Image Generator: lines the finished picture up with the Room viewer shot by eye. The shot shows faintly over the picture with its outlines in red; zoom and slide until the furniture sits where the shot has it, then Apply. Only size and position change, nothing is redrawn. The fitted copy is added to the history (depth of field is applied to it when on).

## 1.0.404
- FIXED the camera drift feedback: the card used to add its own earlier results as extra reference pictures for the next run. A wide result then pulled the next shot wider, and so on. Earlier results are no longer sent automatically (use "Use result as reference" when you want a first-frame / last-frame match).

## 1.0.403
- Camera angle: your own history shows the first runs (v39 to v43) kept the close, cropped view of Room shot 7 and the drift started with the update that made the object sheet and prompt work for any kind of room. Everything that update added to the prompt is now removed: the "any kind of space ... the 3D shot only gives the layout" paragraph, the extra "object sheet shows ..." line, and the any-space wording of the room inventory. The prompt is the one of the run that held the angle, plus the cropping rule.

## 1.0.402
- FIXED: the model squeezed the whole bed into the frame. The prompt now says cropping is intended: whatever runs off the edge of the new shot (bed, end table, walls) must run off the edge of the result in the same way, never shrunk, moved or zoomed out to fit a whole object in. The object sheet text says the same.

## 1.0.401
- Back to the version of Match Angle (Room) that held the camera angle: the original prompt ("locked layout", not "repaint"), the original object sheet text, and the sheet holds only the objects you labelled on the new shot (plus the bed), not every object in the room. The short depth-of-field line is back as it was. (If you label nothing, the sheet still lists every significant object.)

## 1.0.400
- NEW "Object sheet" tick on Match Angle (Room): untick it to send no object sheet (one assistant request fewer, firmer camera angle).
- NEW "Two steps" tick on Match Angle (Room), OFF by default (one request is the normal way). Step 1 makes the picture from the new shot, its depth map and your reference WITHOUT the object sheet, only to get the camera angle right (this is how it held the angle before the object sheet was added). Step 2 edits that picture: it swaps in the real objects from the sheet and changes nothing else, so the framing stays as step 1 made it. Uses 2 requests; depth-of-field blur is added to the final picture only. Untick for one request.

## 1.0.399
- A card that still showed the short Seedream preset text from 1.0.396 in its prompt box is rebuilt with the normal brief, instead of sending the old short text with all the pictures.

## 1.0.398
- NEW Camera button on Match Angle (Room) and the Image Generator, next to DoF, outside the prompt. Choose the lens (12 to 135 mm); the Room viewer takes the shot again from the same spot and direction with that lens, with a new depth map, and sends it to the card. The lens is never written into the prompt: the AI model is given a picture that already has that perspective. The 3D model must be open in the Room viewer.

## 1.0.397
- Back to the way Match Angle (Room) worked well before depth of field: the shot, its depth map, the object sheet and your reference photo are sent, with the full brief. Seedream gets the full brief again.
- Removed the "camera lens look" paragraph that depth of field added to the prompt (it described wide lenses and made the model redraw the framing). With depth of field on, the model is only told to keep everything sharp and unchanged; the blur is added afterwards from the depth map.
- "Lock camera" is now OFF by default (it is an option, not the normal way).

## 1.0.396
- Seedream now gets a SHORT edit instruction instead of the long brief, and only two pictures: the new shot and the object sheet (no depth map, no reference photo). Seedream follows a short "edit picture 1, keep the composition exactly" far better than a long description, which it treated as a new picture and zoomed out. Other models keep the full brief. If you type or edit the prompt yourself, your wording is used as it stands.

## 1.0.395
- NEW real lens blur for depth of field, replacing the simple blur. Every out-of-focus point is spread into the shape of the aperture, so bright lights, window glare and reflections turn into proper blade-shaped bokeh discs. Nearer things cover what is behind them and sharp objects get no dark halo.
- Depth of field window has aperture settings: number of blades (or round), roundness, turn, highlight bloom, and rim brightness, with a small picture of the shape.
- Glass and windows: the Room viewer's depth map already leaves glass out, so the view outside a window is blurred by its real distance.
- The model is still asked for a fully sharp picture; the blur is added afterwards from the depth map, so the camera angle cannot change.

## 1.0.394
- NEW: "Lock camera" tick on Match Angle (Room), on by default. The finished reference photo is no longer sent to the image model (its wide framing was pulling the new shot back and zooming it out). The model gets only the Room shot, its depth map, the object sheet and the written room inventory, so the camera and distance stay exactly as the Room viewer made them. Untick it to send the reference photo again.

## 1.0.393
- FIXED: after the 1.0.391 update the workspace opened with every card disconnected and some cards missing. Cause: a name clash between the new picture marks and an older feature that also stores marks on picture cards made the workspace stop loading halfway. Fixed, and the workspace now loads defensively: one card that cannot be rebuilt can never take the wires and the other cards with it; it is kept exactly as it was saved and written back with the workspace.
- Check and fix is now OFF by default (it sends a second request and uses extra credits). Tick it on a Match Angle (Room) card only when you want it. Image Generators never run it.
- The prompt states that the Room shot camera is final: no widening, no stepping back. Depth of field stays a blur applied afterwards from the depth map, so it cannot change the angle.

## 1.0.391
- Generate straight from the markup windows. Both the SAM 3 window (select objects) and the Draw window now have an AI model list and a Generate button. Press it and the marked picture is sent to an Image Generator (the one the picture is already connected to, or a new one made next to it, already connected) with that model, and it starts generating. No wiring or setup needed.

## 1.0.390
- Selection model download identifies itself to the server (some networks refuse an unnamed download) and, if it still fails, the message in the markup window now says exactly why and which two files to place where. A failure of instant select is shown in full above the picture instead of cut off.

## 1.0.389
- The new angle now stays on the Room shot's camera. The room prompt starts by telling the model to repaint picture 1 like tracing paper: every wall corner, floor line, opening and piece of furniture at the same place, size and framing, with the reference only supplying looks (it is a different camera position; never copy its framing).
- Check and fix now also checks the angle. If the made picture's camera, framing or object placement differs from the Room shot (camera too far back, bed in the wrong place), the correcting pass repaints the Room shot again with the exact camera, taking only the looks from the first result, the reference and the object sheet.

## 1.0.388
- Select in the markup window made reliable and quick: the selection is worked out at screen size in the background (large pictures no longer freeze the window while hovering or clicking), clicks are never ignored while another selection is still working, a failed click now says why in the line above the picture, and the pin and region marks are saved the moment you click.

## 1.0.387
- Depth of field no longer wrecks the shot when the focus is on the far end of the depth map: the blur now has a soft ceiling, so near objects are softened but keep their shape, and the prompt says the camera angle, framing and layout of the Room shot must stay exactly as drawn.
- Camera lens: the Room viewer lens list now runs 12, 14, 16, 18, 24, 28, 35, 50, 85, 135 mm. The lens of the shot you took is saved with it and told to the picture model with its character: 12-14 mm stretched edges and exaggerated depth (almost fisheye), 16-18 very wide, 24 wide interior, 35 natural, 50 normal, 85-135 compressed telephoto look. It also scales the depth of field: a long lens blurs more, a wide lens keeps more in focus.

## 1.0.386
- Picture cards now show two buttons when you hover them: Draw (the normal pens, text and stamps) and SAM 3 (select objects).
- Selecting an object is now instant. When the SAM 3 window opens, a small selection model (about 45 MB, downloaded once, runs inside the program, no engine to start) reads the picture in about a second. Then, as you move over the picture, the object under the pointer lights up; click to select it. Mouse wheel switches between a small part, a bigger piece and the whole object; Shift+click adds to the last selection. If you type a word in the box, the slower SAM 3 engine is used instead, as before.

## 1.0.385
- Robust object transfer for ANY space (bedroom, kitchen, basement, garage, office, shop...). The assistant now finds every significant object in the reference (furniture, appliances, fixtures, lamps, rugs, plants, art, vehicles, tools), not only labelled ones, and sends them as an object sheet. The prompt says every object in the new view must be drawn exactly as on the sheet, and that the CAD stand-in shapes of the 3D shot keep only position, size and direction. The status line lists what was found.
- New "Check and fix" tick on Match Angle (Room) (on by default): after the picture is made, the assistant compares it with the reference. If something is missing, a different design, or has the wrong colour or folds (for example the bed), one correcting pass redraws just those objects from the reference. A second picture is only made when something is wrong.

## 1.0.384
- Depth of field no longer copies the outlines of the depth map. The depth map now only says where the focus is and how far things are in broad terms; it is smoothed and reshaped to follow the edges of the finished picture, so the blur has no box-shaped zones around the CAD furniture and goes soft gradually.

## 1.0.383
- How to: an (i) button on the canvas toolbar opens step-by-step cards inside the program: which node to use and what to press (new angle, keep the whole room the same, first and last frame for video, change one thing, depth of field, match the reference camera, mark up any picture).
- First and last frame stay the same. A picture made from a Room viewer shot now remembers the camera it was shot from. Press Use result as reference on the first frame, move the camera, take the new shot and press New angle: the first frame is painted onto the room from the new camera automatically (nothing to line up by hand) and the prompt says every fold, cushion, plant leaf and lamp must stay exactly as it is.

## 1.0.382
- Mark up on a plain picture now has SAM 3. Hover a picture card and press Mark up (or right-click > Mark up this picture): click an object (floor, chair, duvet, lamp) and SAM 3 selects all of it, then circle, draw, or type what to change, pick a preset or a replacement photo per mark. No generator needs to be connected first.
- Connect that picture to an Image Generator and press Generate: it receives the clean original, the marked copy with numbered tinted areas, any replacement photos and the numbered instructions, and edits only the marked objects. The marks are saved with the workspace; right-click > Restore removes them. The old pens/text/stamps window is still in the right-click menu (Draw on this picture).
- The ArchiCAD/IFC bed is always replaced by the real bed from the main reference, labelled or not: the bed is cut from the reference onto the object sheet, and the prompt says the CAD bed only gives position, footprint and direction while its headboard, base, mattress, bedding and folds come from the reference.

## 1.0.381
- Bed (and every labelled object) now comes over from the reference. The assistant finds each object named on your Room shot labels (bed, lamp, end table, chair, vanity, mirror, painting, plant) in the reference, cuts it out and sends an OBJECT SHEET of captioned crops as an extra picture. The prompt says the plain blocks in the 3D shot are only placeholders, so the real bed (headboard, mattress, white linen, folds) is drawn at the labelled spot.
- Depth of field now really works. With DoF on and a depth map connected, the picture is made sharp and a true lens blur is added afterwards from the depth map: sharp at the focus spot you clicked, softer the further a surface is in front of or behind it (f/8 gentle to f/1.8 strong). The blurred copy is added to the card's history next to the sharp one. Without a depth map it falls back to asking the model.

## 1.0.380
- Room viewer: Match reference photo. Tick it to see your finished render faintly over the 3D view, walk the camera and set the lens until the room lines up with the photo, then press Lock camera to the photo (remembered per reference).
- Every shot after that also makes a "Room projection": the reference photo painted onto the 3D room as seen from the new camera, so the bed and its linen, painting, mirror, vanity, plant and curtains land exactly where they really stand, with their true colours. It joins the Match Angle (Room) card as an extra picture; the prompt tells the model to redraw those objects properly at those places and fill the grey gaps in the room's style.
- Room shot and projection pictures now remember their roles after the workspace is saved and reopened.

## 1.0.379
- Image Generator with a Room viewer shot connected and an empty prompt: Generate now uses the room method automatically (written inventory of the reference with positions, shot plan, depth map, earlier views). Before, it sent just two pictures with no instructions, so the bed, painting, mirror and vanity were guessed.
- Labels you put on the Room shot (lamp, bed, end table...) are explained to the model: each names the object that stands at that spot, drawn from the reference.

## 1.0.378
- Match Angle (Room): the main run button on the card is now "New angle" (the preset). It writes the full room prompt into the box and makes the shot. No separate button to hunt for.

## 1.0.377
- Depth of field: a new DoF button on the Image Generator and the Match Angle (Room) card. Pick the lens (f/8 gentle down to f/1.8 very shallow, or everything sharp), then click the depth map where the focus should sit. The Room viewer now also saves the depth map's near and far distance, so the click turns into metres. The model is told to blur everything nearer and farther in proportion to the depth map; on the Image Generator the sentence goes into the prompt box where you can see and edit it.

## 1.0.376
- Match Angle (Room): the "New angle" preset button is back on the card. One click writes the full room prompt into the prompt box (you can read and edit it) and makes the shot. The run button is now "Make shot".

## 1.0.375
- Mark the picture: new Select tool. Click the floor, a chair, the duvet, a lamp or a curtain and SAM 3 outlines the whole object (shown as a red tint with a number). Leave the box empty and the assistant names what you clicked; type a word (for example "duvet") when you want a specific thing. Picks only the piece you clicked, so clicking one armchair does not grab the other.
- New Circle and freehand Draw tools next to Pin, Arrow and Box.
- Every mark has quick actions: change colour (colour picker, gives the hex), change material, replace with the reference picture (a different lamp, chair or photo), replace with a described one, remove, lighter, darker, cleaner and newer, or keep and fix the light.
- The Edit tick is now on the Match Angle (Room) card too.

## 1.0.374
- Room views of every kind: wide, turned round to the opposite side, or a close-up of one object (lamp, armchair, table, linen). The shot plan names the kind, and for close-ups pulls the exact material, weave and folds from the reference; the opposite side uses the inventory and earlier views.
- One room, one photographer: every view keeps the same light, colour temperature, exposure and object designs.

## 1.0.373
- Room consistency: before painting, the assistant now plans each new view from the 3D shot: where the camera stands, what is really in frame, what must be left out (furniture of the reference that is behind the camera is no longer drawn), and how to finish surfaces the reference never showed. The plan is remembered per shot.
- Earlier views of the same room are kept as a library (up to the last two are sent along), so details invented for the other sides carry into later views and the whole room stays one place.
- The "New angle" button on the Image Generator now uses this room-aware method automatically when a Room viewer shot is connected.

## 1.0.372
- Match Angle (Room): the run button is now "New angle" - one click, no prompt needed. Parts of the room the reference never showed are completed sensibly in the same style.
- New "Use result as reference" button for first and last frames: make a shot, press it, move the camera in the Room viewer, run again. The second frame copies folds, cushions and curtains from the first, so a video model between them has nothing to drift.

## 1.0.371
- Room viewer now shows the IFC's own colours (no tinting), with only a gentle sun shading to separate faces.
- Glass and other see-through IFC materials are drawn transparent in the viewer; screenshots and depth maps skip them so they do not block the room.
- Ambient occlusion on the GPU view: soft shadows in corners and where objects meet walls and floors.
- Edges smoothed (4x anti-aliasing). Textures: not carried through yet (ArchiCAD IFC has none; glTF/OBJ next).

## 1.0.370
- New card: Match Angle (Room), made for interiors. Match Angle (the garden / exterior one) is unchanged; this one has none of the plant tools (no Plan first, planting boxes, SAM 3, site guide, planner). Three pictures go to the image model in a fixed order, and the card shows which is which: 1 = the new shot (layout locked to it), 2 = its depth map, 3 = your finished reference render. Pick the reference inside the card ("Reference...") or connect it; a Room viewer shot is always read as the new shot and its depth map is picked up automatically. "Read the reference first" (on by default) writes down every piece of furniture and its fine detail (linen folds, cushions, curtain drape) so it stays identical in the new view; it is remembered per reference. The prompt tells the model to copy all furniture, fabrics, folds, materials, light and the view outside from the reference, only turned to the new camera. Several references can be connected.
- The Room viewer now sends its shots to a Match Angle (Room) card (a new one is made when you pick "A new Match Angle (Room) card"). Older Match Angle cards still work and can still be picked.
- To prepare a video first and last frame with identical details: make view A and view B each with Match Angle (Room) from the same reference render, then connect both to the Video Generator and press Move.

## 1.0.369
- Room viewer graphics card drawing fixed. The first version stopped on a drawing error on the first frame and quietly fell back to the jagged processor view; it is now tested on a real OpenGL context. It is on by default, smoothed (4x anti-aliasing) and no more jagged lines. The "Graphics card" tick box stays only as an escape hatch (and tells you why if it ever has to fall back).

## 1.0.368
- Edit further: the Image Generator and the Video Generator have an "Edit" tick box. With it on, double-click the result to open the markup editor (pins, boxes, brushes): point at the couch, write "change the colour to #8a7f6a", and a Mark & Edit card is made next to it, connected, with your marks ready; press Apply edits. On a video it uses the last frame. The same is in the right-click menu of any picture card ("Edit this picture further (markup)..."), which also covers the pictures in Director's Cut.
- Video Generator "Move" button: first and last frame in one click. Picture 1 = first view, picture 2 = the same room from the moved camera. It sets "start and end frame", writes the prompt that keeps furniture, curtains and bed folds identical and only moves the camera, and makes the clip.

## 1.0.367
- New angle preset: the Image Generator and the Video Generator now have a "New angle" button next to the prompt builder. Connect picture 1 (the finished, approved look of the room) and picture 2 (the marked-up view from the new camera position, with beds, chairs, curtains labelled), press the button, and it fills in the full prompt (keep picture 2's camera, dress it with picture 1's materials, furniture, light and view, put every labelled object where its marker is, no markers or people in the result), sets the keep-out list and starts the run. In the Video Generator it also switches to "pictures as references" and describes a slow, steady move starting on the new view. Anything you already typed is kept as "Extra instructions".

## 1.0.366
- Cheapest route, automatically: with both an OpenRouter key and a Comfy key saved, every picture and video run compares OpenRouter's price with Comfy's quote at that moment and goes to the lower one. The cost on the card is the price of the route that will be used ("on OpenRouter" or "on ComfyUI"). If either price is unknown, OpenRouter is used first as before, and Comfy is still the fallback if OpenRouter fails. Switch it off with the new tick box under Cloud account.

## 1.0.365
- Room viewer on the graphics card: the live view is now drawn by the GPU (OpenGL), so a big IFC turns and walks smoothly. If the card or driver cannot do it, it switches itself back to the processor view; there is also a "Graphics card" tick box under the view to switch it by hand.
- Houdini-style navigation: hold Alt, then left-drag = orbit round the model, middle-drag = pan, right-drag = zoom (dolly). Without Alt: drag = look, wheel = forward/back (faster when far away), WASD = walk, H = whole model.
- Workspace is much quicker: card shadows are drawn once and kept, smoothing is switched off while you zoom, pan or drag and comes back when you stop, and the workspace is drawn on the graphics card. Opening a workspace is now about 8x faster: big pictures are shrunk once and the small copy is kept (the first open still reads the originals).
- Switching folders and pages is quicker: no more fade between pages, the header and sidebar icons are not rebuilt on every switch, and a folder switch redraws once at the end.
- Costs: with OpenRouter, the estimate now uses OpenRouter's own price list (per second for video at the chosen resolution, per picture for picture models; Nano Banana style models are priced by tokens so they show an approximate figure). The card shows "$0.70 on OpenRouter" or "... on ComfyUI" so you can see where the run goes.
- Model lists: hover any model to see where it runs (OpenRouter first with ComfyUI as backup, OpenRouter only, or ComfyUI only).

## 1.0.364
- Video now goes through OpenRouter first too. With an OpenRouter key saved, Seedance 2.5 / 2.5 Flash / 2.0 / Fast / Mini, Veo 3.1 / Fast / Lite and Grok Imagine Video (and 1.5) are made by OpenRouter (start and end pictures, length, size, shape, sound and seed are sent as far as each model takes them; the clip is polled until finished and downloaded). If OpenRouter turns one down (not billed) and a Comfy key is saved, the same clip is made on Comfy.
- OpenRouter-only video models are added to the video model list, marked "(OpenRouter)", once the key is saved: HappyWan and HappyWan Prime, HappyHorse 1.0 / 1.1, Wan 3.0 and Wan 3.0 Prime, Hailuo 2.3 / 3 / 3 Max, Gemini Omni, FLUX 3 Video, Runway Gen-4.5, Grok Imagine Video 1.5 Lite, HeyGen Video, Mischief and more (edit, upscale and talking-avatar models that need a video or sound clip are left out). A model that takes no loose reference pictures uses your first reference as its start picture.
- Upscaling, background removal and the assistant now go through OpenRouter first as well: the AI upscaler (Nano Banana Pro at 2K or 4K, told to change nothing, brought to exactly the size you chose), remove background (a picture model that can make transparent pictures, told to keep the subject pixel-exact), the cloud assistant (Gemini through OpenRouter) and the Nano Banana "enlarge" option. Quality differs from the Comfy tools (Freepik, Bria), so check the result; untick "Use OpenRouter first" to use those instead.
- Automatic fallback: whatever OpenRouter does not have or refuses (Kling, Wan 2.6 / 2.7, LTX, PixVerse, Pika, Runway Gen-4 Turbo, Seedance 1.0, editable layers (SVG), search grounding, SwitchX, 3D partner nodes), or has no credit for, is done on your Comfy key automatically, with a line in the card's status saying so. With only an OpenRouter key those cards say plainly that they need Comfy. Prices of OpenRouter runs are on your OpenRouter activity page (no estimate on the card).

## 1.0.363
- Workspace folders: along the top of the Workspace page there is now a row of folder chips, one per saved workspace. Click a chip to go into that workspace (the one you leave is saved first), "+" starts a new empty one, "Save a copy" keeps what you have as a new workspace so you can carry on here and come back to it later, and right-click a chip to rename it or take it off the list (its file stays on your computer). Each workspace keeps its own cards and its own credit total (these are the same as Projects).
- Header: the Comfy credit badge now says "Comfy" in front, like the OpenRouter one.

## 1.0.362
- Room viewer: "Cut to a box". With a whole house loaded, tick it and press "Box round me" (stand in the room first), then adjust the six numbers (x, y and height in metres). Everything outside the box is gone, walls that run through it are cut exactly at its sides, and the box is drawn as yellow edges. Much faster to move in and to aim, and shots only contain the box.
- IFC models open much faster: the elements are read on all processor cores at once, and the finished triangles are kept on this computer (a cache named by the file's date and size), so the same model opens instantly the next time. (The IFC geometry kernel cannot use the graphics card.)
- "Picture to 3D object" now works with nothing to set up: TRELLIS.2 is built into the engine's ComfyUI, and the program carries the ready workflow (background removal, shape, PBR texture, remesh, UV, baked maps, GLB). The model files (about 9 GB) go in the engine's models folder once; it runs offline on your graphics card. Choosing your own workflow still works.
- Header: an OpenRouter credit badge sits to the left of the Comfy credit badge ("OpenRouter · $x left"; if the key has no credit figure it shows what it has spent).
- New OpenRouter key. Cloud account now has an OpenRouter section above the Comfy one: paste the key, Save, Test key (it tells you the credit left). With an OpenRouter key saved the program uses OpenRouter first for everything it has: the picture models (Nano Banana, Seedream 5.5 / 5.0 / 4.5, FLUX 2 and 3.1, GPT Image 2, Grok Imagine, Recraft) and the writing assistant (Claude, ChatGPT, Gemini, one key). The same picture cards and model lists are used, nothing to relearn; the picture is asked from OpenRouter with the size, shape, seed, reference pictures and see-through background the model supports.
- Automatic fallback to your Comfy key for what only Comfy has: video, upscalers, remove background, layered SVG, the Nano Banana upscale task, web search grounding and the 3D partner nodes. If OpenRouter turns one picture down (not billed), the same run goes to Comfy when a Comfy key is saved. With only an OpenRouter key, Comfy-only cards say so in plain words ("Add your Comfy API key under Cloud account").
- OpenRouter-only picture models (for example Qwen Image) are added to the model lists, marked "(OpenRouter)", once the key is saved.
- "Use OpenRouter first" tick box: untick it to spend Comfy credits for everything like before. Prices for OpenRouter runs are on your OpenRouter activity page (the card shows no estimate for them). The header shows "Cloud: ready" with either key.

## 1.0.361
- New Room viewer: walk round inside a 3D model of a room and take a shot that Match Angle paints with the look of your finished picture. Open it from the Go menu ("Open the Room viewer") or right-click a Match Angle card. Open the model (IFC straight from ArchiCAD, glTF/GLB, OBJ, 3DS, STL, PLY), then move: drag = look round, W A S D = walk (Shift faster), Q / E = down / up, wheel = forward / back, right-drag = slide. Pick the lens in mm (14-18 very wide, 24 normal interior, 35-50 close-up), the eye height and the picture size; "Stand on the floor" drops the camera to the floor under it, "Overview" lifts it above the model (tick "Hide roof and ceilings" to look into the rooms), "Save this view" keeps a camera spot for later. Choose your finished render under "Reference picture" and the Match Angle card under "Send to", then "Take shot": the plain view (and a depth map of the same camera) goes on the canvas and is connected, so the furniture and wall positions come from the model and the look from your picture. The viewer has its own z-buffer renderer (clean corners and correct order indoors, no graphics card needed). No collision: you can walk through walls.
- No 3D model? In the Room viewer press "Block-out from picture...": the writing assistant (a cloud one reads rooms best) looks at your finished picture and writes the room as a plain layout (room size, windows and doors, every piece of furniture with its position, size and facing, and where the photo was taken from). The layout is shown as text so you can correct any size or position, then "Build the room" makes walls with the openings, floor, ceiling and boxes for the furniture (beds, sofas and chairs get a back), puts the camera where the photo was taken, and you walk round it and take shots like with any model. Positions are only as good as the assistant's estimate from one picture, so check the text.
- Picture to 3D, in the Room viewer: press "Picture to 3D..." and your finished picture becomes a 3D relief. A depth model (Depth Anything V2 small, about 100 MB, fetched the first time, runs on this computer, on the graphics card when it can) estimates the distance of every pixel; each pixel becomes a point seen from the camera that took the picture, coloured from the picture, and surfaces that would stretch across a big jump in depth are cut so furniture edges do not smear into the wall. You start where the picture was taken and can turn, step forward, shift sideways, go lower or higher. A picture does not know metres, so you give the lens, the distance to the far wall, the nearest distance and the camera height (the dialog explains each). It only knows what the picture shows: small moves work well, the far side of the room is empty. Take shots as usual; the colours are the picture's own, not shaded. The installer now carries numpy and ONNX Runtime (numpy had been left out, which Show changes and Distant faces also need).
- Picture to 3D object (TRELLIS.2 / Hunyuan3D), in the Room viewer: "Picture to 3D object (TRELLIS)..." sends your picture through a 3D generator that runs in the engine and opens the textured object it makes (baked colours read back, scaled to the size you give). Best for one piece of furniture or decor, not a whole room. Choice for the RTX 4090: TRELLIS.2 (about 9 to 24 GB of graphics memory, faster); Hunyuan3D 2.1 textures slightly better but its textured pipeline wants about 29 GB. The generator's nodes are community ComfyUI packs, so they are installed once in the engine by you (the dialog lists the steps): build Load Image -> TRELLIS image to 3D -> Save GLB, type {{image}} as the image name, Save (API Format), and pick that file in the dialog; it is remembered and every later run is one button. Opening a GLB/glTF in the Room viewer now also reads its textures.
- Reading IFC now works in the Site viewer too (it used to ask for OBJ).

## 1.0.360
- New B-roll shots tool. Connect a finished room picture to an Image Generator card (Seedream 5.0 Pro, Nano Banana or any picture model), right-click the card > "B-roll shots from the connected picture...". A window opens with ready shots (close-up of the side table, over the bed to the seating, straight across the bed to the fireplace, low angle, wide from the corner, curtains and light). "Suggest shots from this picture" lets the assistant look at your picture and write shots that use the real furniture in it. Tick the shots you want (double-click a line to change it, or add your own) and press "Make the ticked shots": one picture per shot, each made with the reference attached and a strict brief that keeps the architecture, furniture, materials, colours and light exactly as in the reference and only moves the camera. Before the first shot the assistant also reads the room's FIXED FLOOR PLAN from the picture (which wall each piece stands against, left or right of what, facing which way, how far apart) and writes it into every shot, so furniture keeps its place; the plan is kept on the card (hover the status line to read it) and reused for later shots of the same picture.
- Fix: Edit steps at 4K/8K finished with a 2K picture; the last pass now enlarges to the size you chose.

## 1.0.359
- HappyWan Prompt Engine built in. Pick HappyWan or HappyWan Prime in the Video Generator and just type what you want ("move the camera in slowly, a woman walks in"): behind the scenes the writing assistant turns it into the full HappyWan multi-shot prompt (CAST & WORLD, AUDIO, Style, CONTINUITY LOCKS, SHOTS). No switch to tick. A cloud writer (Claude, ChatGPT, Gemini or Comfy credits, set under Models > Voice and assistant) reads the whole engine and gives the best result; a local writer reads a short version. The program itself builds the fixed parts word for word (AUDIO line, Style line, section order, time stamps that always fill the clip length) and keeps the prompt under 7,500 characters. Connected pictures are shown to the writer and tagged @[Image N]. A prompt you already wrote in the format is sent as it is. The prompt used is in the tooltip of the prompt box. If the writer fails, your words are sent as typed. The Seedance models are not changed.

## 1.0.358
- Image Generator, Nano Banana: (a) Edit steps: with "Keep editing this picture" on, write one instruction per line in the prompt and the card runs them in turn, each on the picture the step before made (the video's ten-edit test). At 4K/8K the steps run at 2K and one last pass enlarges the finished picture. (b) Right-click a picture with more than one result > "Show what the last edit changed (pink)": changed pixels painted pink with the share of the picture that changed.
- From the Nano Banana 3 tutorial video: (1) Editing at 4K or 8K wears the picture down, because every edit re-renders and re-upscales the whole image and fine texture breaks up after about six edits. With "Keep editing this picture" on, the card now edits at 2K and says so; tick "Upscale" for the final 4K/8K. (2) "Pick" button next to the exact colours box (colour dialog, adds the hex code). (3) Three new styles for reference photos: Character sheet, Location sheet, Product sheet (what the video feeds to the video generator as references). Font plus hex colour in one prompt, one picture with many instructions at once, and a changes-only edit were already covered. Four "Translate text to ..." styles (Afrikaans, English, German, French): the video turns the shop sign into Turkish while the rest of the picture stays put. The video's drag-to-move tool only exists in Google Flow, not in the API.
- Nano Banana models: new "Web search" tick (the model looks things up on Google Search before it draws: real buildings, products, places) and up to 14 pictures can be sent as references (was 10). Together with transparent background, layered SVG, exact hex colours, 8K, 1:8 to 8:1 shapes, styles and keep-editing, that covers what Comfy documents for the Nano Banana models.
- Nano Banana 3, from Google's launch list: "Font" box (restyle text by naming a font), "Cut out" tick (the subject pulled out on a see-through background) and "Upscale" tick (the connected picture enlarged to 4K or 8K with the model's upscale task). Isolating one object or keeping the rest unchanged works by drawing on the picture with the markup tools, as before. Google has not published the field names for these, so the font and cut-out go in as prompt text; the upscale uses Comfy's documented task name and may need adjusting after the first run.

## 1.0.357
- MOT Enhancer can now use Visual Enhancer's tools too. New tick "Upscale with Visual Enhancer (RTX / DLSS) instead" in the Enhancer panel: the enlarge then uses the engine set under "Visual Enhancer: upscaler" (RTX Super Resolution, DLSS or the AI models). Neural rendering also runs first when it is ticked. Frame generation (RIFE/FILM), sharpen and grain stay ours. (RTX Super Resolution, neural rendering and the other Visual Enhancer steps were already there under the "RTX Super Resolution (VE)" choice in the list.)

## 1.0.356
- MOT Enhancer: our own enhancer in the Video Upscaler, with no third-party program. Last choice in the list. It uses this program's own engine and ffmpeg: AI upscale with an ESRGAN picture model (the "AI strength" slider mixes it with a plain enlarge: 100 = all AI), frame generation with ComfyUI's own RIFE or FILM models (2x to 8x, done in pieces that share a frame so there is no seam; the model files are fetched by themselves the first time), then your size, sharpening (AMD CAS or unsharp mask) and film grain. All the sliders in the Enhancer panel beside the card work with it, and the live preview follows size, sharpen and grain. Visual Enhancer stays as its own choice for DLSS, RTX and its neural rendering, which are NVIDIA's and cannot be rebuilt.

## 1.0.355
- Image Generator, Nano Banana models: three more rows of control. "Style" list: ready-made looks (photoreal golden hour, twilight, bright interior, clean white model, line drawing, watercolour, magazine) added to the prompt, and "Save the prompt as a style..." keeps your own. "Keep editing this picture": the picture on show is sent along as the one to edit, so each run changes only what you describe (step by step edits, like a chat). If a Nano Banana model refuses the 8K size, the run is repeated at 4K and the card says so. Spot edits by drawing on the picture work as before: draw on it with the markup tools and connect it.

## 1.0.354
- Image Generator, Nano Banana models (2.1, Pro 3, 3): the options your Comfy key documents for them are now in the card. "Transparent" asks for a PNG with a see-through background. A new "Layers (SVG)" tick (with a picture connected) uses the model's layer task: the picture is split into editable layers and a layered SVG is saved next to the result (a picture of it shows on the card). A new "Exact colours" box takes hex colours (#1F4E3D #E8DCC4) that the model matches exactly; they are added to the prompt. Nano Banana 3 also gets the 8K size and shapes from 1:8 to 8:1. These extra rows only appear when a Nano Banana model is chosen.

## 1.0.353
- Nano Banana models now show up in the image Generator. Your Comfy key lists Google's Nano Banana 2.1 and Nano Banana Pro 3, but the program was hiding both because it could not read their request form. They are now driven like the other Gemini picture models and appear as "Nano Banana 2.1 (cloud)" and "Nano Banana Pro 3 (cloud)". Nano Banana 3 appears under the same rule ("Nano Banana 3 (cloud)", with the 8K size) the moment Comfy adds it to your key's list; at the time of writing the list on your computer did not have it yet.

## 1.0.352
- Fix: "Preview with Visual Enhancer" failed with "--codec, --container and --quality are video options". Visual Enhancer refuses those options on a single picture; the preview frame now goes without them.
- The Enhancer controls beside the Video Upscaler no longer cut off their numbers on the right (shorter labels, drop-downs shrink to the panel).

## 1.0.351
- Nano Banana 3 (Google, released 8 December 2026): the image Generator now offers its extra size, 8K, in the size list when the model lists it (1K and 2K are made natively, 4K and 8K are upscaled), takes any shape from 1:8 to 8:1 (a very tall or very wide picture is no longer forced to the nearest ordinary shape), and uses transparent backgrounds when the model offers them. The Angles card prefers it as its default picture model when it is available. The models list is read from your Comfy key, so Nano Banana 3 appears after "Refresh models" as soon as Comfy lists it. Layers / SVG output of the model is not used yet.

## 1.0.350
- Prompt boxes: an @name that holds dots, such as @Seedream5.0_Pro_image_edit_00047, is now marked in blue as ONE whole word (it used to stop at the first dot), and the @ list keeps working while you type a name with dots. The whole name is what gets swapped for "picture 1" / <Picture 1> in the prompt that is sent.

## 1.0.349
- Typing @ in a prompt box (image Generator, Video Generator, Director's cut) now opens a list of everything connected to the card: pictures (blue), videos (green) and sounds (amber), with a small thumbnail where there is one. Keep typing to narrow the list, use the arrow keys and Enter or Tab (or click) to put the name in; Esc closes it. Names that match a connected item are shown in blue in the box, a name that matches nothing is shown in orange so you can see it will not be used. The "@" button next to the card now lists videos and sounds as well.

## 1.0.348
- Video Upscaler: the Visual Enhancer controls now sit in a panel docked to the right of the card (the "Controls" button hides or shows it), and the picture in the card's player follows them live. A frame of the connected clip (at 1 s) is shown with your size, sharpen and film grain settings a moment after you move any slider or change the size or upscaler. "Show original" holds the untouched frame to compare. "Preview with Visual Enhancer" also runs neural rendering and the upscaler on that one frame (a few seconds). Frame generation and the full upscale still happen when you press Upscale. The settings are saved with the card.

## 1.0.347
- Director's cut: stepped latent upscaling with MiniMax H3. New "steps" box next to the size (also in Upscale options): 1 = one jump to the full size (as before), 2 or 3 = the size grows in smaller jumps inside the H3 latent space (with the 3D, 2D or sharpness-tuned upscaler you picked), with a light redraw of the detail after each jump, then the usual final refine. Sharper fine detail on big sizes, slower. Steppe itself only supports Wan, Qwen-Image and Krea latents, not H3, so this is the H3 version of the same idea. Saved with the card. With Detail: crisp (the Open-H3 refiner) the steps are not used: the refiner already redraws from sigma 0.91 at the final size.

## 1.0.346
- Video Upscaler: new "Enhancer settings..." window with the Visual Enhancer tools. Upscaler engine (RTX Super Resolution to an exact size, DLSS with its modes, AI models VisionNext / RazorNext / ResolveNext with a detail slider / PeakMagnetar / OptiPulsar), neural rendering over the picture (style, strength 0-2, model preset), sharpen (AMD CAS or unsharp mask, amount slider), film grain (amount, size, colour, seed, animated) and frame generation (multiplier or target fps, DLSS / FSR 3 / Glide). The size comes from the card's size box. Neural rendering, upscale and frame generation run through your Visual Enhancer; if it refuses a setting the plain 2x pass is used and the card says so. Sharpen and grain are done by the program's own ffmpeg, so they work with every upscaler, Topaz included.
- "Send to Topaz Video": new last choice in the Video Upscaler list and in the Director's cut (Upscale options > Detail). The clip is copied to Videos / MOT Studio Render / To Topaz, shown in Explorer, and Topaz Video opens on it. Choose Starlight Precise 2.5 there and press Export (this Topaz Video gives no command line for it).

## 1.0.345
- Topaz Video is also an upscaler choice in the Video Upscaler node (fourth entry in the list, next to Smooth, Sharpen and RTX). Press "Topaz command..." on the card and paste the FFmpeg command from Topaz Video (Ctrl+Shift+E there), then choose Topaz Video and press Upscale. The size and model come from the pasted command, so the size box is ignored. The same command is used by the Director's cut.

## 1.0.344
- Topaz Video as an upscaler in the Director's cut: Upscale options > Detail > "Topaz Video: use my Topaz install". In Topaz Video set up the model you want (Starlight, Proteus...) on a short clip, press Ctrl+Shift+E, copy the FFmpeg command and paste it in the new "Topaz command" box. The program swaps in the clip you are upscaling and runs it with Topaz's own ffmpeg (found in the usual install folders, or set "topaz_ffmpeg" in settings.json), then your Finish settings run on the result. No MiniMax model is needed for this. Not every Starlight model can be called from the command line; if Topaz refuses, the program says so and shows the clip in its folder so you can open it in Topaz.

## 1.0.343
- Negative prompt box (what to keep out) in the Video Generator, the image Generator and the Director's cut "Make new footage". Type things you do not want (people, cars, text, watermark, blur, warped lines). Models with a real negative input (Wan, LTX, Qwen-Image and similar) get it there. MiniMax H3 (fast turbo runs without a negative input) and the cloud models (Seedream and others) get it written into the prompt as "Avoid showing: ..." / "Avoid: ...". It is saved with the card.
- Prompt boxes: every card with a prompt box has an "Enlarge" button that opens the text in a large window (live word and character count). In the Director's cut the words box now starts taller and has Taller / Shorter buttons next to the drag handle.

## 1.0.342
- Crisp (Open-H3 refiner) results get a banding fix: after the refiner, a light debanding filter plus a little fine grain (dither) is applied, which breaks up the contour steps that can show in skies, walls and shadows. Works with Tela and ComfyUI. To turn it off, set "crisp_deband" to false in settings.json.

## 1.0.341
- Seed hunt drafts now look different from each other. A new seed alone changes little when the clip is held to reference pictures, so each extra draft (2nd, 3rd...) also gets a different camera move in its MiniMax prompt: Arc Shot, Pull Out, Pan Left, faster Push In, Pan Right, Tilt Up; every second extra draft also asks for clearer natural motion (leaves, water, clouds, shadows). The 1st draft is the prompt exactly as written. The seeds are also spread much further apart. Applies to MiniMax H3 clips in the Director's cut. To turn the camera variation off, set "seed_hunt_vary" to false in settings.json.

## 1.0.340
- AnyFlow 2 four-step mode, in ComfyUI (Tela off) and in Tela: Models page, tick "AnyFlow 2 four-step mode", and run "Get extra H3 LoRAs" once. Video Generator and Director's cut clips made from reference images then use the AnyFlow LoRA at 1.0 with 4 steps (euler / simple, guidance 1.0); other speed LoRAs are removed for that clip. In ComfyUI the LoRA is added to the workflow; in Tela it runs Tela's AnyFlow preset on the INT8 Singularity model (one-shot, no kept-loaded model). First-frame, text-only and edit clips are unchanged. Tela stays off unless you tick it.
- Claude (Anthropic) now defaults to the cheapest model, Haiku 5.5; Sonnet 5.5 and Opus 5.5 stay in the model box. A key you saved before keeps its chosen model.
- Local clips use a Claude/ChatGPT/Gemini writer when you picked one with your own key (billed by that company). Only the Comfy credits writer is swapped for local Gemma.

## 1.0.339
- The local writer (Gemma) now writes MiniMax prompts as reliably as the cloud one. You type plain words; the program builds the strict MiniMax H3 layout (integrated_multimodal_description, subject_definitions, overall_soundscape, non_diegetic_music, labels, timestamps) itself, and the writer supplies the creative parts. For a local writer: (1) it gets a worked example of a correct answer, (2) if its answer lacks the fields or is too short it is asked once more with a stricter instruction, (3) camera words in the camera sentences are corrected to MiniMax's own names ("dollies in slowly toward the house" becomes "performs a Push In at slow speed toward the house"; orbit becomes Arc Shot; pull back becomes Pull Out). The cloud writer path is unchanged.

## 1.0.338
- Credits were being used for local clips: your writing assistant was set to the cloud one (Comfy, Claude Sonnet 5.5), and the Video Generator and Director's cut asked it to write the MiniMax prompt for every clip ("Asking Comfy..." in the log). Clips made on this computer now use your local writer instead (Gemma 12B, 4B or 1B, whichever is installed; if none is, the app offers to install one). The cloud writer is still used for image prompts. To keep the cloud writer for local clips, set "cloud_writer_local_too" to true in settings.json.

## 1.0.337
- Crisp through Tela also uses the small refiner file when Fast is ticked in Upscale options (same as the ComfyUI path). Tela runs the 4-bit model with the turbo and refiner LoRAs, 3 steps from sigma 0.909.

## 1.0.336
- Faster crisp upscale: with Detail crisp and the Fast box ticked in Upscale options, ComfyUI uses the small Open-H3 refiner file (155 MB, rank 16) instead of the 5.9 GB one, and skips the close-up pictures and extra texture steps (what Fast already does). Loading is much quicker; the detail is a little less. Untick Fast for the full refiner. The small file is part of Get extra H3 LoRAs.

## 1.0.335
- Upscale: the message that stays on the card when it is done now says what made the clip, for example "Made with ComfyUI and the NVIDIA Open-H3 refiner (crisp, 3 steps)." The "Crisp:" line during the run scrolled past too fast to see.

## 1.0.334
- Tela upscale stopped with "inpaint: canvas has 49 frames, 56 needed": H3 only takes 17n+5 frames (22, 39, 56...). Now any Tela job with a canvas (upscale, crisp, face fix, edits) repeats the last frame to reach the next valid count and cuts the result back to your length.
- When Tela stops, the card now shows Tela's own "tela: ..." message instead of the last lines of its status table.

## 1.0.333
- Crisp upscale (Open-H3 refiner) now also works with Tela switched off: ComfyUI loads the refiner LoRA at strength 1.0 on top of your H3 model and refines the enlarged clip in 3 Euler steps from sigma 0.909 (the ComfyUI recipe from NVIDIA's release). Same download (Get extra H3 LoRAs); the app copies the LoRA into ComfyUI's loras folder. Not tested on real hardware. Needs a ComfyUI with the H3 latent upscaler (the app's Upscale already uses it).

## 1.0.332
- Upscale: new Detail level "crisp" using NVIDIA's Open-H3-Regenerate-2K refiner through Tela. It follows NVIDIA's recipe from the ComfyUI write-up: the enlarged clip is re-noised to sigma 0.909 and redrawn in 3 Euler steps with the refiner LoRA (strength 1.0) beside the turbo LoRA, no CFG. The refiner LoRA (Kijai's rank-384 conversion, 5.9 GB) comes with "Get extra H3 LoRAs" (now about 13 GB). If the refiner file is missing or Tela refuses it, the normal Tela refine runs and the card says so. Not tested on real hardware yet.
- Not built in (need ComfyUI custom nodes or details that are not published): the X2 Detail VAE (needs the node pack ComfyUI-MiniMaxH3_LatentUpscaler and a 5.2 GB VAE) and the LMS sharpness LoRA (its caption, strength and steps are not on its page).

## 1.0.331
- Director's cut seed hunt: the strip now shows the takes that are not ready yet ("Take 2 being made...") so it is clear that all drafts are coming (your log showed take 2 of 2 arriving 70 s after take 1; it was never missing, just not shown yet).
- Sol-H3-VAE for ComfyUI: new tick box and "Get Sol-H3-VAE (about 2 GB)" button on the Models page. When ticked and the file is here, H3 clips in the Video Generator and the Director's cut are decoded with it (decoding is several times faster); the picture encoder is unchanged. Needs a ComfyUI that supports Sol-H3-VAE; if it cannot load it, untick the box. Tela keeps its own decoder.
- Note: your settings.json showed Tela switched off (tela_on and tela_serve false), which is why 15:25 and 15:31 used ComfyUI. Tick Tela again on the Models page.

## 1.0.330
- Why 1080p Tela clips took 9+ minutes: Tela made the whole 8 s clip at 1920x1088 (about 5 times the pixels of a 960x544 clip, and the cost grows faster than the pixels). Now, like the ComfyUI path, 1080p and up is made at 540p and then enlarged (the card says so); choose Best quality to make it at full size. Video Generator only for now.

## 1.0.329
- tela_last.log is now written while Tela runs (command first, then every Tela line with its seconds), so a long clip can be looked at before it ends.

## 1.0.328
- Fix: the fast Tela setting used a wrong name (dit=int4), so Tela stopped at once and ComfyUI made the clip. It is now dit=w4a4, the name Tela accepts (w4a4, w4a8, int8...).

## 1.0.327
- Long Tela clips (over about 6 seconds) now render in overlapping time windows (--window-frames 141 --window-overlap 39 --window-rope local, from Tela's own long-clip example). Tela says this keeps memory flat and is faster than one block. Those clips use the one-shot Tela command, not the server.

## 1.0.326
- Tela is now faster: (1) Tela's server mode keeps the model loaded between clips, so only the first clip pays the loading time (Video Generator, Director's cut, Dual stage: every clip made from pictures). It frees the graphics memory after 10 minutes unused, before ComfyUI takes over, and when the app closes. If the server cannot do a clip, the normal one-shot Tela runs it. (2) The fastest Tela setting (W4A4) is now the default; tick "best quality (W4A8)" on the Models page for finals. Both are tick boxes in the Tela section. Timing of each server clip is saved in tela_serve_last.json, and tela_serve.log has the server output.
- Clips that continue/join/edit/upscale (canvas and mask) still run as one-shot Tela.

## 1.0.325
- Director's cut with Tela stopped with ":fold LoRAs cannot be applied" when a Turbo 4-step LoRA was on the card (fixed in 1.0.322 by running card LoRAs as a branch; your copy was still on older code). Also: a LoRA with "4step" or "8step" in its name now sets Tela's steps to 4 or 8 by itself, so the 6-step schedule is not used with it.

## 1.0.324
- Tela clips: the card now shows what Tela is doing (loading, sampling...) and tela_last.log is saved after every clip (not only failures), with the seconds at each step, so we can see where the time goes. Your log showed Tela running fine since 14:04 (no errors); clips took 1 to 3.5 minutes.

## 1.0.323
- New button on the Models page (Tela section): "Get extra H3 LoRAs" (about 7 GB): AnyFlow 2.0 4-step (reference and text clips), Turbo 4-step (start-frame and reference clips) and the Turbo v4 4-step LoRA. They work with Singularity v1.3 / v2 and the fused turbo model, are saved for both Tela and ComfyUI, and show up in the LoRA lists. Use only one speed LoRA at a time; the fused turbo model already has one inside.
- "Fix distant faces" (Upscale options) was already in since 1.0.316.

## 1.0.322
- Tela: LoRAs you pick on the card now run as a separate branch when Tela uses its INT4 model (Tela's rule for INT4), and are folded in on INT8.

## 1.0.321
- Tela stopped with "lora pika_h3_flex_ref2va_v1_bf16.safetensors not found": that LoRA is in the program's own models folder, and Tela can read only one other folder (your D: ComfyUI folder). Now any LoRA Tela needs (its own, or one you chose on the card) is copied once into Tela's folder from your other model folders, and "Get Tela models" downloads the Pika LoRA too. Your earlier log also showed everything else loading fine (the INT4 model, the text encoder, VAEs).

## 1.0.320
- When Tela stops, the card now shows the real error line (not a harmless model line), and the whole Tela output and command are saved to tela_last.log in your MOT_Studio_Render folder.

## 1.0.319
- Tela was skipped whenever the card showed any LoRA or a step count ("Tela skipped (extra LoRAs or steps from the card)"). Now the LoRAs and the steps on the card are passed on to Tela (--lora name:strength, --steps), in the Video Generator, Video Timeline, Upscale clip and Edit part of a clip. A LoRA Tela already uses (the Pika or turbo LoRA) is not added twice, and when you set the steps yourself Tela's built-in step schedule is dropped. Tela is still skipped for camera-from-video clips.

## 1.0.318
- "Check Tela on this computer" now also says which models folder Tela reads besides its own, and whether Tela's own folder has all its files, so a "models: not found" can be traced.

## 1.0.317
- Tela now looks at ALL your model folders (the program's own, and the ones from Models > My models, such as D:\\ComfyUI_windows_portable) and reads from the one that has the most of the files it wants (the Qwen3-VL 32B text encoder, the MiniMax H3 video and audio VAEs, your Singularity model, the Pika LoRA). Tela can only read one folder besides its own, so before this it could pick the wrong one. If you have no Tela INT4 files, it starts with your own INT8 Singularity model and the Pika LoRA (the settings from Tela's default preset) instead of failing on the model it names.

## 1.0.316
- New: "Fix distant faces" (Upscale clip, in the options window and on the card). In wide shots a far-away face is only 60 to 100 pixels tall and comes out soft or wrong. With the Tela engine on, the program finds the small faces in the clip (a small face finder, downloaded once, about 0.2 MB), follows each one through the clip (up to 4), and uses Tela's own "face fix" to re-draw only that small area at high detail and blend it back, with the clip's sound and the rest of the picture untouched. It runs after the upscale and before Finish. Off by default. Faces taller than about 16% of the picture are left alone, they already have detail. New in the build: OpenCV (face finder), which makes the installer about 50 MB bigger. Needs the Tela engine and its models (Models page); not tested on a real clip yet.

## 1.0.315
- Get Tela models: the 8-step turbo LoRA was renamed on Hugging Face (the "768p" is gone from its name), so that one file failed with "Download failed (404)". The new name is used. Files already downloaded are kept; pressing the button again fetches only what is missing.

## 1.0.314
- Tela models: a new button "Get Tela models (about 41 GB)" on the Models page (Tela section). Tela cannot use the ComfyUI text encoder and VAEs you have, so this downloads its own set into your user folder (.tela\\models): the INT4 Reference and First/Last-frame models (11.8 GB each), the 14.7 GB text encoder, the video and audio VAEs and the 8-step turbo LoRA. It carries on where it stopped, and your ComfyUI files are not touched. When these files are there, Tela is started with the settings from its own examples (INT4 model, Pika LoRA for reference clips, 8-step turbo for start-frame and text clips, Spark attention). The Tela line on the Models page says whether its model files are all here.

## 1.0.313
- The Video Generator card now says which engine makes the clip, as its first line: "Engine: Tela", or "Engine: ComfyUI (...)" with the reason (Tela off, installed but not ticked, or ticked but not installed). Tela's own progress then shows as "Tela: making the clip...". The ComfyUI preview-decoder step no longer runs when Tela is used.

## 1.0.312
- Tela now reads the models this program downloads: it was looking in the ComfyUI folder, but your models are in MOT_Studio_Render\\comfy_models (or the folders added under My models). Tela is pointed at the folder that holds your MiniMax H3 files. ffmpeg and ffprobe are now found (checked on your PC).

## 1.0.311
- Tela fixes from your check: Tela needs ffmpeg AND ffprobe on its PATH and said both were missing. "Check Tela on this computer" (and ticking the box) now downloads a full ffmpeg build once into the Tela folder and Tela is started with it. Tela also now looks in your ComfyUI models folder for the H3 files (it said "models: not found"). The check window now shows the short list of problems, with the full report under "Show Details".

## 1.0.310
- Tela engine (optional, Models page) now covers nearly everything that makes or changes H3 video, not just new clips:
  - Video Timeline: clips that continue from, join or fill between other clips (the old frames are kept, the new ones made, using Tela's canvas and mask), pinned pictures, draft clips and dual stage (a quick small clip first, then the same clip made again at full size from it).
  - Upscale clip: the enlarged clip is re-made from itself with part of the noise, using your reference pictures, and the Finish settings run after it.
  - Video editor: painted-area edits and whole-clip restyle (the clip is the canvas, your painted mask says where to redraw).
  - Edit part of a clip: each window with a painted or clip mask.
  Still on ComfyUI: edits that need to find a subject by words (SAM), restyle from an approved season frame, tiled Upscale with the 2D upscaler, anything with extra LoRAs or step changes on the card, and camera-from-video clips. These are new, untested on a real card, and not identical to the ComfyUI versions (for example the dual stage and the upscale are a different method), so compare. Any Tela failure falls back to ComfyUI with a note.

## 1.0.309
- Tela engine: when Tela makes a Video Timeline clip, ComfyUI is no longer started at all (it used to start first and show "Starting the engine" and "queued in ComfyUI", and take graphics memory for nothing). If Tela fails, ComfyUI is started then and makes the clip.

## 1.0.308
- Tela engine: draft clips in the Video Timeline now also go through Tela (the same clip at a smaller size). "Make full quality" on such a draft goes through Tela too, so the draft and the full clip match as long as the Tela box stays ticked. Dual stage, clips that continue from or join other clips, and pins still use ComfyUI.

## 1.0.307
- Tela engine (optional, Models page) now also makes NEW clips from the Video Timeline card (a clip with no neighbouring clips to continue from, full quality, no extra LoRAs or steps), with text, pictures, videos and sound as references. Clips that continue from, join or fill between other clips, draft and dual-stage clips, pins, Upscale and the video editor steps still use ComfyUI, because Tela has no matching way to do those yet. Any Tela failure falls back to ComfyUI.

## 1.0.306
- New, optional, experimental: the Tela engine for MiniMax H3 clips (Models page, under the engine: "Use the Tela engine"). Tela (by Sfumato AI, Apache 2.0) is one native program that runs H3 without ComfyUI or Python. Its makers report it is about 1.8 times faster than ComfyUI and can run on a 6 GB card (their figures, not measured here yet). Ticking the box downloads it (about 1 GB, from GitHub) and "Check Tela on this computer" runs its own check. Video Generator clips (text, picture, start picture and references with video and sound) then go through Tela. It is OFF by default. Camera-from-video clips, clips with extra LoRAs or step changes from the card, Upscale and the refine steps still use ComfyUI, and if Tela fails for any reason the clip is made in ComfyUI instead, with a note in the card. It needs an NVIDIA RTX 30, 40 or 50 series card and the same H3 model files in your ComfyUI models folder. Not yet tested on a real graphics card: please try one clip and compare.

## 1.0.305
- Talking in videos sounds less robotic: the MiniMax H3 prompt writer now directs the acting for every speaking person. Each line gets how it is delivered (the feeling under it, pace, volume, where the voice catches, breaks or trails off), a voice of its own for each person, and the body acting at the same moment (a breath before the line, eyes dropping, a swallow, a late smile, a held pause). Your own words are still kept exactly; only the delivery is added.

## 1.0.304
- Sound when playing videos in the cards (Video Generator, Director's cut, Video Timeline, the viewer window): the player now follows the computer's CURRENT speakers. It used to pick the sound device once, when the program started, so after the default changed (headphones or Bluetooth connected, an HDMI screen switched on or off, another program taking over the sound) every clip played in silence until the program was restarted. The device is now looked up again every time a clip starts and whenever Windows changes its devices, and the sound is un-muted. If the computer has no sound device at all, the card says so. Check that the mute button on the card is not pressed and the volume is up.

## 1.0.303
- Source matching (the "matched" clip) no longer swaps the coarse picture across strong edges. It used to take the soft picture from the source and the fine detail from the enlarged clip everywhere, so where a person's or a roof's edge sat a pixel or two differently in the two clips a pale ring appeared, and it changed from frame to frame (the flickering halo). Near strong edges the enlarged clip is now kept as it is; flat areas (sky, walls) are matched as before.
- The matched clip no longer loses its last frames (it was cut to the length of the sound, 138 frames instead of 141).

## 1.0.302
- Fixed the flickering halo round the person and the building after a Finish or Upscale with a "Texture" choice (the stronger one for plastic-looking skin, and the steady-noise one). Measured on your clip: the flat sky shimmered about 13 times more than the preview did (0.09 before, 1.19 after), because the fine film grain changed on every frame, and the wide, strong sharpening drew a pale ring along the edges. The grain is now the same on every frame (the shimmer in the sky drops to about 0.03) and the sharpening is narrower and gentler. The texture on skin and surfaces stays.

## 1.0.301
- Video Timeline: if reference pictures, videos or audio are connected but the chosen model cannot take references, the run now stops with a clear message instead of quietly ignoring them. The status line also says how many references are being sent.

## 1.0.300
- Seed hunt: takes now really appear in the takes tab as each one finishes. In 1.0.297 the hand-over from the background job to the window was set up on the wrong thread, so nothing showed until the whole hunt was done. Fixed and tested across threads.

## 1.0.299
- Video Timeline: the card now has an audio input, so a voice sample (mp3, wav, m4a, ogg ...) can be connected to it like the pictures and videos. Before, the card had no audio pin and an audio node could not be hooked up. Use the name in the prompt (for example @My_voice) or leave it out; the prompt now says the audio is the speaker's voice.

## 1.0.298
- MiniMax H3 prompt: a connected audio file is now written into the prompt as the voice sample of the speaker: "<Audio 1> is the voice-timbre reference for the speaker (S1)", and the spoken line reads "...says using the voice timbre referenced from <Audio 1>: <d>...</d>". The prompt assistant is also told that the audio is the voice, not music. (Audio only shows up when an audio node with a file is connected to the card.)

## 1.0.297
- Seed hunt: each take now appears in the takes tab (under Generate) the moment it is made, and the first one is shown at the top. You can click and play the ready takes while the rest are still being made. Add to timeline waits until all takes are done.
- Sound: a silent clip next to the take (the clip before or after it) no longer removes the sound from the whole joined preview or final clip. Silent pieces now get a silent track.

## 1.0.296
- Earlier takes: Delete batch works. Picking a batch from the list used to reset the list to its top line, so Delete batch found nothing picked. The list now stays on the batch you opened.
- New "Manage earlier takes" window: every remembered seed hunt in one list (date, your words, takes left). Pick one or several (Ctrl or Shift, or Select all), then Open (or double click) or Delete. Delete shows how many video files and how many MB only those batches use and lets you delete the list entries and the files, or the entries only.

## 1.0.295
- Fixed "input tensor must fit into 32-bit index math" for real: the failing step was the soft edge of the person mask, which was blurred at the full 2K size for the whole 328 frame clip in one piece. The mask is now grown and softened at the small size SAM 3 looked at, and MOT Studio's own node enlarges it a few frames at a time on the graphics card. This also saves a lot of memory and time. The engine restarts once to load the changed node.

## 1.0.294
- Upscale: new "Person detail (SAM 3)" setting (60 percent by default, in the Upscale options). SAM 3 finds every person and follows them through the clip, and only inside them skin, hair and clothes get their fine texture back (local contrast and a fine grain), against the plastic, mushy look. The rest of the picture is not touched. 0 = off. The engine restarts once to load the changed node.
- This is the first step of the Person pass. The next step (each person enlarged on their own with a reference picture you choose for them) is not built yet.

## 1.0.293
- HappyWan and HappyWan Prime now show a real price: seconds x the maker's list rate (HappyWan 0.05 / 0.10 / 0.20 dollars per second at 480p / 720p / 1080p, Prime 0.068 / 0.14 / 0.28; sound included), instead of the Router's 0.40 to 9.40 dollar range. A 10 second 1080p HappyWan clip shows about 2 dollars (422 credits). Reference clips you add are billed by their length too and are not in this figure; the real credits used are still remembered after each run.

## 1.0.292
- Fixed "input tensor must fit into 32-bit index math" on Upscale: the final light sharpening used ComfyUI's own sharpen node, which handles the whole clip in one piece and breaks on long clips at 2K and above (328 frames at 2304 x 1312). The sharpening now runs inside MOT Studio's own node, a few frames at a time on the graphics card. The engine restarts once to load it.

## 1.0.291
- Texture is now in the Upscale options too ("Texture / flicker"), and there is a stronger choice for plastic-looking people and mushy surfaces: it steadies the noise over time, lifts local contrast (pores, stone, fabric) and lays a fine film grain on top. It is the same setting as in Finish, applied as the last pass of the upscale.
- Take buttons are clearer: while a hunt is waiting they read Take 1, Take 2...; once one is added the clip on the timeline reads "On the timeline" and the rest "Other take 1, 2...". (After you add Take 2 it used to be renamed "Take 1 (in use)" and the old Take 1 became "Take 2", which looked like the wrong take was added.)

## 1.0.290
- Add to timeline now says which take it added ("Take 3 added") and, for a small draft, that it is drawn again at full size with the same seed, so details can differ from the draft you watched.

## 1.0.289
- Video Timeline: when a project loads, the Earlier takes list (your earlier seed hunts) and the take buttons now show straight away instead of staying empty until the next change. A hunt whose take files were partly deleted now keeps the takes that still exist.
- New Delete take button: delete the chosen take from every list, and from the disk as well if you say yes (asks first; a file the timeline still plays is never deleted). Take 1 on the timeline is protected: pick another take, or use Remove.

## 1.0.288
- Upscale is crisper: the 2D upscaler now runs at sharpness 5 of 6 (was 3), for much crisper stone, plants and edges. Use it with the reference photos on and Match the source detail ticked.

## 1.0.287
- New Finish choice "Texture: steady noise, keep detail, add fine film grain" (next to Flicker, on the Video Timeline card and the video editor). For MiniMax H3 clips that look too smooth with noise dancing around: it calms the noise over time only (no blur across the frame), restores a little edge crispness, then adds one fine film grain so the picture looks natural, not waxy.

## 1.0.286
- HappyWan and HappyWan Prime now work with the Video Generator's picture modes: start frame, start + end frame, and references (up to 10 pictures, 3 clips, 3 sounds), sent the way Comfy expects (one media list). Start/end frames and references cannot be mixed in one request, so any reference makes it a reference run and the start picture joins the reference pictures. Reference clips are sent as a temporary link kept in your own Comfy cloud account.

## 1.0.285
- Fixed "Prompt outputs failed validation" on Upscale and on Finish: the sharper 2D upscaler file was never downloaded because the downloader did not know MOT Studio's own upscale node. It now fetches the file automatically (about 0.4 GB) the first time, then runs.

## 1.0.284
- HappyWan prices: Comfy publishes no fixed per-second rate for HappyWan (the Router bills the output clip and any input clip at their own rates), so the Router's own quote is the source. When that quote is a wide range (0.40 to 9.40 dollars on a reference-video run) the card now shows both ends and the workflow total counts the top end instead of the cheapest, so it never under-states. After the first real run the exact credits used are remembered and used from then on.

## 1.0.283

- **Upscale: back to what worked, the whole clip in one piece with all your reference photos.** The best upscale so far (v55) took the original clip in one piece and showed the refine every reference photo plus the face and material close-ups, so it could match the faces, the car and the roof to your photos. Later I took the whole photos away (to stop invented people) and the faces, the car and the shirt logo got worse. They are back for the whole-picture upscale. The invented people came from the pieces (tiles), so only pieces keep the restriction (material close-ups only).
- **No tiles unless the picture is really big.** Automatic now makes pieces only above 3072 pixels wide or tall, so a 2304 wide clip is upscaled in one piece (you can still pick tiles by hand).
- **Face close-ups are on by default again**, and every upscale is told to keep everything exactly as in the source clip and add nothing.

## 1.0.282

- **Upscale: the shirt logo and the fine detail on people are back.** The firm hold I added in 1.0.280 smoothed people (the chest logo disappeared, the shirt turned into a smooth blob with a V-shaped patch, jacket edges went jagged). It is removed again. The speed-up from 1.0.281 (the matching runs on the graphics card) stays.
- **Face close-ups are off by default.** In the last upscale the boy on the balcony was drawn as the older man: every person in the clip is pulled towards the face close-ups. Tick "Face close-ups" only when the clip shows just that one person. Cards that had it ticked keep their setting, so untick it on those.

## 1.0.281

- **Upscale: much quicker.** Found the slow part. After the model finished refining, my own matching steps (the colour anchor, holding people to the original, the halo clean-up) were being calculated on the computer's processor instead of the graphics card, because the engine keeps the pictures between two steps in ordinary memory. A test of the same maths on a processor took about 12 s per frame, which fits the ~3 minutes of silence you saw after "step 2 of 2". The maths now runs on the graphics card, in small batches. Nothing about the result changes. The first upscale after this update restarts the engine once.

## 1.0.280

- **Upscale: people keep their own face.** In the last upscale the man came back with different hair and no moustache: the refine redrew his face, and the matching deliberately lets large differences through (to avoid ghost outlines). Deep inside a person (away from the outline) the original is now held firmly at the scale of the face, hair and moustache, while fine detail still comes from the refine, so he stays himself. Nothing changes outside the person.
- **Fast keeps the face close-ups.** Without them the refine draws a different face. Fast now only skips the material close-ups, the tiles and uses the lightest refine.

## 1.0.279

- **Upscale: the log now says where the time went.** After every upscale (and every tile) it writes one line, for example "Time per stage: VAEDecode 130s, SamplerCustomAdvanced 78s ...", so we can see exactly which part of the engine's work is slow on your machine instead of guessing.

## 1.0.278

- **Upscale: the pale arch behind a person on a wall is taken out.** The halo clean-up now also uses the people mask: around every person it looks further out (about 5 percent of the picture width) and removes the extra brightening on calm wall or sky compared with the same surface further away, never by more than a small amount.

## 1.0.277

- **Upscale: no more invented people.** Comparing your clip with its upscale showed a boy walking on the path and a see-through figure by the car that were not in the original: the refine was shown whole reference photos with people in them and placed those people into the scene. The refine now sees only close-ups, never a whole reference photo: a piece (tile) gets the material close-ups only, a whole picture also gets the face close-ups, and every upscale is told not to add any person, face or object that is not in the source clip.

## 1.0.276

- **Upscale options: a Fast switch.** One tick skips the face and material close-up pictures, the tiles and uses the lightest refine, which cuts the time a lot (your 2304 wide clip took about 4 minutes per piece, two pieces) for a little less detail. Off by default, so the best quality stays the default. Your choice is remembered per card.

## 1.0.275

- **Upscale: the soft glow around edges is taken out.** The pale band in the sky along a roof line and the light rim hugging outlines were already in the clip you upscaled (they show even in the small draft), and the upscale kept them faithfully. A new clean-up step now compares each calm area next to an edge (sky, plain wall) with the same kind of area further away and removes only the extra brightening, gently and never by more than a small amount, so shading, clouds and detail stay. It runs on every upscale and takes a fraction of a second per frame. The first upscale after this update restarts the engine once to pick up the changed node.

## 1.0.274

- **Upscale in pieces: no more see-through extra people at the seam.** A piece that held no person could be told to draw faces and invent one, which showed up as a faint second person on the balcony where two pieces meet. Each piece now works without the face close-ups (the whole picture still uses them) and is told not to add any person, face or object that is not in the source.

## 1.0.273

- **Live previews while a clip forms, for seed hunts, every video and the upscale.** The right preview decoder (madebyollin's TAEH3, 22.7 MB, fetched once and checked against its fingerprint) replaces the older file that this engine could not read and that had been turned off, so you see the clip taking shape step by step instead of nothing or coloured noise. The first time, the engine restarts once to pick it up.
- **A new look for the preview.** A gold-edged frame with a soft vignette, a LIVE badge, a glowing progress bar, what it is doing (Take 2, Enlarging and refining, Piece 2 of 4 ...) and Step 4 of 8 with the percentage. New pictures fade in smoothly.

## 1.0.272

- **Upscale: the last faint ghost ring around people is gone.** The matching now ignores differences between the refined picture and the original sooner, and is stricter still around people, so a faint outline of the original can no longer show on the wall behind them.

## 1.0.271

- **Fixed: ghost of the original behind people.** When the refine drew a person a little differently (for example the head lower), the original's version showed through as a faint second head. The source matching now only corrects small tone and colour drift, and leaves places where the two pictures show different things alone, so no ghost can appear.

## 1.0.270

- **Fixed: dark halos and ghosting around edges** (roofs, walls and people against the sky). The step that keeps large tones true to your original pulled colour across strong edges when the refined picture and the original differ a little there. It is now edge-aware: it fixes the large flat areas and never reaches across an edge. The matching inside the model now only holds overall colour and brightness, with no spatial pull, and the sharpening is lighter.

## 1.0.269

- **Upscale: cleaner edges around people.** Checking your last clip showed stair-stepped edges around the person. The latent source matching now only holds large shapes and tone (it no longer pulls at the model's smallest grid), the person mask has a much softer, wider edge, and the crisp sharpening is a little lighter.

## 1.0.268

- **Tiled upscale.** A big picture is upscaled in overlapping pieces, each one a full upscale (faces, materials, source matching), and the pieces are blended back with soft seams. Every part gets the model's full detail and it needs less memory. Pick it under Upscale options, Tiles: automatic (only when the result is bigger than about 1600 pixels), off, or a fixed grid (2 x 1, 1 x 2, 2 x 2, 3 x 2, 3 x 3). It is slower, because every piece is a full upscale.

## 1.0.267

- **Fixed: people looked pasted on** (hard edge, over-sharpened, different quality from the rest). Hold people still no longer pastes the old picture over them. Inside a person the source matching now simply follows the original clip more closely, with a soft change at the edges, so they match the rest of the picture and cannot morph.
- **Material close-ups.** The upscale also finds the roof, stone walls and timber in your reference pictures and sends close-ups of them as extra references, like the face close-ups, so the real textures are copied (Upscale options, on by default).

## 1.0.266

- **Upscale: Source matching now works inside the model (full installer: one new engine node).** At every refine step the model's clean-picture estimate gets the large-scale structure and the per-channel colour and brightness of your original clip put back, in the model's own latent space, while the fine detail is still drawn by the model. The same Source matching slider controls it. If the engine ever cannot apply it, the upscale carries on without it and says so in the engine log.

## 1.0.265

- **Upscale: Source matching.** A new slider (Upscale options, default 70 percent) keeps the upscale true to your original clip: its shapes, colours and brightness stay, only fine detail comes from the refine, with a light sharpening so the result stays crisp, not mushy. Higher is truer, 0 is off.
- **Fixed: face close-ups were skipped** on computers without numpy. They are now found with no extra packages.

## 1.0.264

- **Fixed: wavy blotches on fine textures in upscales (full installer: one new engine node).** On a corrugated roof, brick or railings, the refine was drawing wavy patterns that are not in your clip. The upscale now keeps the large shapes, colours and brightness from your original clip and takes only the fine detail from the refine. Faithful holds the most, Maximum the least. The new node (MOT Anchor Low Frequencies) is copied into the engine by the program itself the first time you upscale.

## 1.0.263

- **The upscale detects your model and sets itself up for it.** The refine now takes the end of the model's OWN noise schedule (the same for Fused Turbo, a Turbo Fusion LoRA, another turbo LoRA or a full-step model), with the plain sampler for turbo models. Faithful, Balanced and Maximum take a quarter, half or three quarters of it. The card says which model it detected, when you press Upscale clip and in the Upscale options panel.

## 1.0.262

- **Fixed: blotchy upscales.** A turbo model (like Fused Turbo) only knows its own noise levels, and the upscale refine used other ones with a noisy sampler, which drew blotches into roofs, walls and railings and changed faces. With a turbo model the refine now uses the model's own levels and its plain sampler. Faithful, Balanced and Maximum are now 1, 2 and 3 steps of them. Models without turbo keep the 6 step refine.

## 1.0.261

Full installer (new files timeline_faces.py and timeline_upscale_panel.py).

- **Hold people still** (Upscale clip): people were morphing and drifting while walking. ComfyUI's own SAM 3 now finds every person in the original clip, and inside them the picture stays the original, enlarged and sharpened, so they move exactly as filmed. Set how much (0 to 100 percent, default 70). The rest of the picture is refined as before.
- **Face close-ups**: the faces in your reference pictures are found and cut out, and the close-ups are sent as extra references, so faces match your photos much more closely.
- **Upscale options** button: size, detail, upscaler, hold people still, face close-ups and a switch for each reference picture, in one panel.
- **Try 2 seconds first**: upscales only the first two seconds and shows it at the top, without changing your clip, so you can judge faces and settings before the whole clip.

## 1.0.260

- **The player at the top of the Video Timeline shows only the clip you picked.** The 9/9, 8/9 arrows through earlier results are gone. The top shows the clip you click on the timeline or in the list, the take you click under Generate, or the clip that was just made.

## 1.0.259

- **Detail setting for Upscale clip**: faithful (only sharpens), balanced (default) or maximum (the most detail and the closest faces to your reference pictures, a little more change from the original, slower). It sits next to the size box.

## 1.0.258

- **Upscale clip always starts from the original small clip.** An upscaled clip remembers the clip it came from. Upscaling it again (for example at another size) goes back to that original, not to the already enlarged file, and the new version replaces the old one on the timeline.

## 1.0.257

- **Upscale clip tells you what it uses**: while it works, the card says how many reference pictures it is using (and their names), or that no pictures are connected. Pictures the words do not name are now listed as references too, the same as in Generate.

## 1.0.256

- **Upscale size**: next to Upscale clip there is now a size box. Type any value from 1.1 to 4 (1.2, 1.5, 2 ...). A smaller size is faster and leaves the computer free.
- **Both graphics cards**: ComfyUI on Windows shows itself only the first card unless told otherwise, so the second card was never used, whatever the setting said. The engine now starts with both cards visible when the computer has two NVIDIA cards and "Use both graphics cards" (Models page) is on, which it is by default. The text encoder and the VAE (picture and sound) then work on the second card, so the first keeps its memory for the video model. It takes effect when the engine next starts.

## 1.0.255

- **Delete batch** (Video Timeline): pick an earlier batch in the Earlier takes list and press Delete batch. It asks whether the video files of that batch go from the disk too. Files used on your timeline or in other batches are never deleted.

## 1.0.254

- **Seed hunt and takes now work like the obvpm Timeline.** When the drafts are ready, the first take is on show at the top at once, and clicking a take shows it there and plays it. The other takes of a hunt stay on the clip after you add one, so you can swap between them later, also after the full quality remake. A draft take you swap in is marked (draft) and is made again at full quality with its own seed, so a small draft never ends up on the timeline as the final clip.

## 1.0.253

- **Fixed: drafts and dual stage clips had almost no sound.** The sound went through the enlarge and refine pass, which flattened it. It is now taken straight from the first stage, so draft takes and dual stage clips have the same sound as a direct clip.

## 1.0.252

- **Fixed: the seed hunt made nothing.** The take history added in 1.0.250 clashed with the card's own list of results, so once the card had made anything, the takes could not be shown. Seed hunt with 2, 3 or 4 seeds works again, and the history of earlier takes is kept apart from your results.

## 1.0.251

Full installer (new file timeline_help.py).

- **How to** button in the Video Timeline bar: a step by step guide inside the program for sharp footage (dual stage), Upscale clip, Finish, the upscaler choices, take history, Free space and what to do when something looks wrong.

## 1.0.250

Full installer (new file timeline_history.py).

- **Take history** (Video Timeline): every seed hunt is remembered with its seeds, words and settings. Under Generate, the new **Earlier takes** list brings an old batch back: pick another take of it, play it, Add to timeline and carry on. It is saved with the project, a few hundred bytes per batch.
- **Free space** button: turns the video files of takes you are not using into small proxies (about 50 times smaller). The seed and words stay, so adding a shrunk take to the timeline makes it again at full quality with the same seed. Clips on your timeline are never touched, and it asks first.

## 1.0.249

- **Fixed the grid pattern in dual-stage footage.** The first stage used to stop halfway through its steps and the half-finished, still noisy picture was enlarged by the latent upscaler, which only knows clean pictures; it printed a lattice of 16 pixel cells over the whole clip (worst with 4-step turbo models). Dual stage now runs the whole first stage small, enlarges the clean result, then refines it at the full size. Takes made before this update show the grid: make them again.

## 1.0.248

Full installer (new folder mot_nodes).

- The 2D H3 latent upscaler is now **MOT Studio's own node** (`mot_nodes`, one file, inference only). It reads the network layout from the weights, so every 2D checkpoint loads. Tested against the reference network with random weights across all layouts (multi-scale and single temporal, learned and plain upsampling, sharpness steps, large kernels, chunked and whole clip): outputs are identical.
- The 2D upscaler no longer needs the LBH-123 pack: the program copies its own node folder into the engine the first time. The 3D and Sharp (LMS) upscalers were already core-only.
- The program's own features (generate, dual stage, Upscale, seed hunt, Director) need no third-party node pack. The bundled obvpm packs are only copied in when you open the obvpm Timeline in the browser.

## 1.0.247

- **Upscale clip** button right in the timeline bar: click a clip on the timeline, press it, and that clip is upscaled in the model (sharp upscaler, references for faces, sound kept). No need to change the action box; it switches back afterwards.
- Smoother canvas: the window glow behind the cards is drawn once per window size instead of on every scroll and drag step (about 40 percent faster repaints).

## 1.0.246

- New default upscaler **Sharp (LMS)**: a sharpness-tuned H3 latent upscaler (h3_upscaler_lms_v0.1, downloaded automatically the first time). Pick 3D or 2D in the Upscaler box to switch back. Used by dual stage and the Upscale action.
- Upscale action is now a proper refine engine: encode clip, H3 latent upscale, then a 6-step er_sde refine at full size with the clip's own sound kept.
- Faces and detail: your connected reference pictures are fed to the refine pass at the full size and the prompt is told to keep faces like them, so crisp faces come back.

## 1.0.245

Full installer (new module).

- Video Timeline: new **Upscale** action. Pick any finished clip, press Generate: the clip is encoded into MiniMax H3's latent space, enlarged 2x by the H3 latent upscaler (3D or 2D, per your Upscaler choice), refined at the new size with a partial-noise pass so picture and motion stay as made, and decoded. The clip's own sound is kept, so audio stays in sync. Your Finish settings (enlarge, flicker, match source detail) run after, and the result replaces the clip on the timeline.

## 1.0.244
- **Dual stage now works in every action and in the seed hunt.** The Quality box has four choices: Direct; Draft small then direct; **Dual stage**; and **Draft small, then dual stage**. With a dual stage choice, whatever is made for real (Extend, Bridge, Loop, Prepend, Generate, and the Remake when you press Add to timeline) runs the first half of the steps at half size, enlarges inside the model, and finishes at your chosen size. Source matching and your Finish enlargement then run on it.
- **Seed hunt uses "Draft small, then dual stage".** Previews are quick half-size drafts; Add to timeline makes the picked seed again with dual stage at the full size, then the final passes (Finish and Flicker).
- **New 1080p size** in the resolution box (made at 540p, enlarged to 1080p inside the model). Heavy on the graphics card: try 720p first. 1080p was also being read as 720p for clips taken from the row; fixed.
- Same install: no new modules.

## 1.0.243
- **Director's Cut is now a proper window with no workspace.** The left side has plain input boxes: Pictures (up to 9, with thumbnails, Add, Paste, drop files in), Videos, Audio (up to 3) and Notes for extra words. The Video Timeline card is on the right. Pick "Generate: a new clip from your references", add what you want, press Generate. What you add is kept between visits. The Workspace itself is unchanged.
- **Source matching for the enlarge (Finish).** New switch "Match the source detail" in step 4, on by default. After a clip is enlarged to 1080p or 4K (smooth, RTX or the AI picture model), the shapes, layout, colour and light are taken from the clip before the enlarging and only the fine detail from the enlarger, so it sharpens without redrawing what you made (a map stays the same map). Works after a draft or dual stage take is made again at full quality.
- Same install: one new file (director.py), so use the full installer.

## 1.0.242
- **Live preview while a take is made.** The big picture at the top of the Video Timeline card now shows the engine's live preview (the taeh3 decoder, downloaded once, small) with a step counter and a gold progress line, instead of sitting empty.
- **Cleaner seed hunt drafts.** The new default draft is "small and clean": every sampling step runs at half size, so the take keeps the picture and follows the prompt to the end. The old dual stage (half the steps small, then enlarged inside the model) is still there as "Draft: dual stage", but it was the one that went to a grid pattern and faded. Add to timeline still makes the picked seed again at full size.
- **Camera moves are followed.** The prompt writer now treats "move toward, dolly in, trucking in" as a slow Push In (Truck means sideways in MiniMax), builds the shot around it from the first frame to the last, and tells the model the building does not change.
- **Pick the sound separately.** Each take has its own sound; a Sound menu next to Play lets you add the picture of one take with the sound of another (it is put on the full-quality picture after the remake).
- **Model, LoRA and quality are back in step 1**, between Seed hunt and Generate, for every action including Generate a new clip.
- Same install: no new modules.

## 1.0.241
- The MiniMax prompt writing in the Video Timeline is now fully automatic: no switch to find. Type simply and Generate does the rest (the writing assistant is offered for download once if it is missing).
- Same install: no new modules.

## 1.0.240
- **Type something simple, the MiniMax H3 prompt writer does the rest.** The Video Timeline card now has a "Write my words in MiniMax format" switch (on by default) under the prompt box. Your plain words (misspelled is fine) are turned into the full MiniMax H3 prompt: style, shots, camera moves, sound, music and the picture / video / audio references. If the new footage continues a clip (Extend, Bridge, Loop, Prepend) it adds the "video opens already in progress" opening, so the join does not show. The writer looks at your connected pictures, so the prompt is about what is really in them. Seed hunt takes share the one prompt, and Remake reuses it. A prompt you already wrote in MiniMax format is sent as it is. Needs the writing assistant (Models > Voice and assistant).
- Same install: no new modules.

## 1.0.239
- **New home tile and sidebar button: Director's Cut.** The Video Timeline in a room of its own. It opens with the card ready and zoomed to a readable size; connect or drop in your pictures, say what happens, switch Seed hunt on, press Generate, then pick a take and cut it on the timeline. It has its own saved canvas, so you can still add a Video Timeline card in the Workspace as before.
- Same install: no new modules.

## 1.0.238
- **Seed hunt takes show up right under Generate.** Click a take to watch it in the big picture at the top of the card; Add to timeline and Dismiss sit next to the thumbnails. The separate "Pick the best take" step is gone: the card is now 1 Make new footage, 2 Your clips, 3 Timeline, 4 Finish.
- **Playing the timeline now uses the program's own player** (the one the card's top viewer uses), with sound, pause/resume, the playhead following, and seeking by moving the playhead. It works even where Qt's media part is missing.
- Same install: no new modules.

## 1.0.237
- **You set the length of the new footage.** A Length box in step 1 (2 to 14 seconds, in half seconds) replaces Short / Medium / Long. It starts at a sensible value for the action (Extend and Prepend 5 s, Bridge and Loop 3.5 s, Generate 8 s) and the card says what you will get, rounded to what MiniMax H3 can make (about 0.7 s steps, 362 frames at most). Extend and Prepend add the length on top of the clip they continue. It is saved with the card, and Remake keeps the length a take was made at.
- Same install: no new modules.

## 1.0.236
- Video Timeline card: Make new footage is now step 1 at the top, with Seed hunt and Generate. Then 2 Your clips, 3 Timeline, 4 Pick the best take, 5 Finish.
- Same install: no new modules.

## 1.0.235
- **The Video Timeline card is laid out in numbered steps** so a new user can follow it top to bottom: 1 Your clips, 2 Timeline, 3 Make new footage, 4 Pick the best take, 5 Finish. Rarely used settings (anchor, quality, upscaler, pins, presets, LoRAs, fades, model) are folded under More options.
- **Seed hunt is now a switch.** Press Seed hunt and it turns gold (ON), choose 2, 3 or 4 seeds, and Generate makes that many quick drafts that wait in step 4. Switched off, Generate makes one version and puts it straight in the row. The Takes box under More options stays in step with it.
- **No clips yet?** Generate makes a new clip from your connected pictures by itself, whichever action was chosen.
- **The timeline plays.** Press Play (or Space) and the whole timeline plays in the card with sound, in a bigger preview. The first time, and after any change, a small quick copy is made first. The playhead follows the picture, and moving it seeks. If this computer cannot play it in the card, the program's full-size viewer opens instead.
- Same install: no new modules.

## 1.0.234
- **Your pictures to a finished clip, in the card.** Connect up to 9 pictures to the Video Timeline card, say what happens, choose 2, 3 or 4 seeds next to Hunt seeds, and press Hunt seeds. With an empty row it makes new clips from your pictures by itself. Pick the best take, press Add to timeline, and it is made again at full quality with the same seed and finished.
- The Takes strip says how many pictures are connected and what to call them (@name). Pictures you do not mention in the description are still used as references. A 10th picture is ignored with a note, because MiniMax H3 takes 9.
- Same install: no new modules.

## 1.0.233
- **Seed hunt works like the original Result Preview.** Hunt seeds (or Takes set above 1) no longer drops the first take into the row. The 4 takes wait in the Takes strip, and each one has a preview that plays it joined to the clips next to it.
- **Add to timeline** is the button for the take you like. It puts it on the timeline and then runs the final passes by itself: a draft is made again at full quality with the same seed, then Finish (1080p / 4K) and Flicker run. Dismiss throws a take out (the file stays on disk).
- Fixed: after a full-quality remake the timeline showed the clip twice.
- Same install: no new modules.

## 1.0.232
- Takes strip tidy-up: no leftover hint text drawn over the clip list, the strip uses the app's dark background, and the Seed hunt hint in the card now points at the Takes strip.
- Same install: no new modules.

## 1.0.231
- **Seed hunt, like the original Timeline.** A new Takes strip sits under the timeline in the card. Press Hunt seeds and it makes 4 quick drafts of the action you chose (Extend, Bridge, Loop, Prepend or Generate). Every take shows as a picture. Pick one and press Play to watch it full size, Use this take to put it in the row and on the timeline, Full quality to remake that exact take with the same seed, or Dismiss to throw it out.
- **Green seams.** Where a made clip joins its neighbour seamlessly (Extend, Prepend, Bridge) the strip shows a green edge. Moving the clip turns it into a plain cut and the green goes away.
- Swapping a take replaces the clip on the timeline instead of adding a second one.
- Extend, Prepend and the 4-draft hunt were run end to end against a stand-in engine with real ffmpeg joins. They have not been run on a real MiniMax H3 render yet.
- Same install: no new modules.

## 1.0.230

The timeline in the Video Timeline card now works more like the original obvpm Timeline.
- Right-click a clip on the timeline: Extend after this clip, Prepend before it, Bridge to the next clip, Loop back to the first. It picks that clip in the list, sets the action and starts it (say what happens in the prompt box first; if it is empty you are told).
- New takes appear on the timeline where they belong, next to the clip they come from, and push the later clips along: an extend or bridge goes after its clip and dissolves into it over the shared frames, a prepend goes before the clip it leads into, Edit part replaces the clip it edited. Nothing else on the timeline is moved or lost.
- Space plays the picture from the playhead (about four frames a second) and pauses again. A sideways wheel, or Shift + wheel, moves the playhead; Ctrl + wheel zooms.
- Still different from the original: no green seam links between clips, no pin row, no take preview with add/dismiss, and no full-quality playback (Space steps through frames).

## 1.0.229

- FLUX 3.1 Image (new cloud picture model, Black Forest Labs, released 3 December): in the model list as "FLUX 3.1 Image (cloud)", through your Comfy key like the other cloud models (no extra key). Quality mode, sizes from 1K up to 4K (about 16 MP), up to 10 reference pictures, so it works in the Image Generator, Match Angle, Fill the surroundings and every other card that takes a cloud model. Price is shown as usual before you run. Not added: the model's own mask edit (Redo Region already pastes the kept part back, pixel for pixel) and Fast mode.

## 1.0.228

Video part of the obvpm Timeline post, built into the Video Timeline card: edit only part of a clip, long edits in windows, and a multi-track timeline editor. Needs the full installer (new modules: timeline_editor, node_timeline_edit).
- Edit part (new action on the Video Timeline card): redo only a named or painted area of the picked clip. Name it (SAM 3 finds it and follows it through every frame), paint it on the first frame, or use a mask clip (white = redo). "Keep it" turns it round (keep the area, redo the rest). Say what the area becomes and press Make it. The rest of the clip stays as it was (the kept part is pasted back); the clip's own sound is kept. The original file stays on disk.
- Crop: with "Crop" on, only a crop around the area (with the % room you set) goes to MiniMax H3, so the area is made at full detail, and the result is laid back into the whole clip through soft edges.
- Long edits in windows: a clip longer than the window (3 to 15 s, default 8 s) is edited in windows. Each window starts from the last frames of the one before (MiniMax H3 clip anchors), and the windows are dissolved together, so a 30 s edit stays one continuous piece.
- Timeline editor (built into the card, no extra window; the card is wide so the timeline and the options sit in rows): several video and audio tracks, layered (V1 at the bottom). Drag clips to move them, drag their edges to trim, S splits at the playhead, Delete removes, snap to neighbours, zoom with Ctrl+wheel, a preview of the frame under the playhead. Each clip has fade in, fade out and volume; a clip on a higher track with a fade cross-fades over the one below. Each track has Ref (a reference track: its clips become the card's reference videos for Extend, Bridge and Generate, and are not in the render), Mask (a mask track: its clip is used by Edit part) and Mute. "Render the video" joins everything into one video (picture layered, sound mixed) and puts it in the row.
- Easier to use: plain labels ("Zoom in on it", "Redo the rest instead", "Long clips: pieces of 8 s"), a 3-step hint on the card, "Paint it instead" shows "Painted: change..." with a Clear paint button, and friendlier messages when something is missing. The timeline sits inside the card itself (nothing opens in another window): + Video, + Audio, Add clip, Split, Undo (Ctrl+Z, 40 steps), From the row, a small preview of the frame at the playhead, fade and volume boxes for the picked clip, Duplicate (Ctrl+D), a right-click menu on a clip, and hints when you hover Ref, Mask and Mute. "Render the timeline into the row" joins it into one video.
- Not tested on a real render: Edit part and the windows were tested with a stand-in engine and real ffmpeg. The first real run will show whether SAM 3 words and the crop room need tuning.

## 1.0.227

Ideas from the obvpm Timeline "What's New" post, built into the program itself (no extra node packs): crop to the area, a brush, upscale options and fades.
- Redo Region, crop to the area: the card now has "Crop to the area" (on by default) and a "% room" box. The model is sent only the part round the area, at full resolution (a small plant, lamp or sofa gets all of the model's detail), and the fixed part is pasted back into the whole picture at the place it came from, so everything outside the area stays identical. It is cheaper and sharper for small areas, and ignored when the area is most of the picture. A depth map connected to the card is cut at the same place so it still lines up. All the fixes in Match Angle (plants, furniture, surroundings) use it automatically.
- Redo Region, paint the area: "Paint the area..." opens a brush and an eraser on the picture (left-drag paints, right-drag erases, the wheel changes the brush size, Undo and Clear). It starts from your box or from SAM 3's outline (it runs SAM 3 first when you typed words), so you can correct what SAM 3 missed or got wrong. The painted outline is used instead of the box and SAM 3, needs no SAM 3 at run time, and is saved with the project.
- Image Upscaler and Area Upscale: a Preset drop-down (Fast 2x, Balanced 4x, Clean 4x with noise removed, Maximum 8x), "Match source" (after the upscale the colours and brightness are matched back to the source picture, so a flatter, darker or tinted result goes back to the source's look) and "Skin smoothing" (off, light, medium: SAM 3 outlines the skin of people and only that is softened a little, so the upscale does not show every pore and wrinkle). Both extras are free.
- Video Timeline, fades: pick a clip in the row and set a fade in, a fade out and a cross fade into it from the clip before (picture and sound together). They are saved on the clip and applied when the row is joined.

Needs the full installer, not a quick code update (new modules node_brush, node_upscale_plus and node_timeline_plus).

## 1.0.226

Match Angle for interiors, and a one-step fill for the surroundings.
- Interior set for Match Angle: next to "SAM 3 plants" there is a new drop-down, Garden plants or Interior furniture. With Interior, SAM 3 outlines the chairs and sofas, tables and desks, lamps and pendant lights, curtains and blinds, the rug, the cabinets, shelves and kitchen units, and the wall art, mirrors and screens of the finished room, numbers every group (C, D, P, K, R, U, A), and the plan becomes exactly those pieces. The exact-furniture sheet is built the same way as the plant sheet and goes in as the last picture, so each piece is drawn as the one in the finished room. The planner is told it is an interior: seats and tables stand on the floor, pendants hang from the ceiling, curtains hang from their top, wall art follows the wall.
- The check against the plan and the fixes work for furniture too (a missing sofa, a lamp much too small, an extra table), and the depth check leaves hanging and wall-fixed pieces where they are. Pick the set on the card; it is saved with the project.
- Fill the surroundings: right-click a Match angle card or any picture > "Fill the surroundings (neighbours, plot, street)...". Choose the neighbouring buildings (the grey blocks), the empty plot, the street, or all three one after the other, and type the style of the area if you like. A Redo Region card is made for you: SAM 3 outlines that part by name (free, on this computer), only that outline is redrawn, and the rest of the picture stays identical. The card's depth map is sent along so each building keeps the footprint, height and scale of its block, and a connected site picture gives the local look.
- Redo Region with a named part now also sends connected extra pictures (a depth map, a site picture) to the model.

Needs the full installer, not a quick code update (new modules node_sets and node_context).

## 1.0.225

Match Angle, planting boxes: three checks that catch mistakes by measuring, not guessing.
- Depth check of the boxes (needs the Site viewer's depth map on the card): after the planner places its boxes, the program reads the depth map under each box. A box standing on empty sky is moved down to the ground; a box that a nearer wall, pillar or building covers is set to hidden. The status line says what changed ("Depth check: 2 boxes moved down to the ground; 1 hidden behind a nearer surface"), and each changed item's note says so too.
- Check the result against the plan (free, runs on this computer): after a Match Angle picture is made with SAM 3 plants on, SAM 3 outlines the trees, shrubs and planters in the picture and compares them with the plan. It reports: an item missing ("B1 planter is missing in the picture"), much smaller or much bigger than its box, and an extra plant that is in no box. The status line gives the count; right-click the card > "Check the result against the plan..." opens the list (it also runs the check if it has not run).
- Fix the problems: tick what to redraw and press "Fix the ticked ones". One Redo Region card is made per problem, chained one after the other, each redrawing only its own box with exactly the plant from the plant sheet (or, for an extra plant, removing it and continuing the ground). Everything else in the picture stays identical.
- Fix: "Fix one planted item of this result..." used the box corners in the wrong order, so its region was wrong. Corrected.

Needs the full installer, not a quick code update.

## 1.0.224

Match Angle, Compare before / after: the "before" is now the new angle you captured (the site view, the second picture), not the finished reference from the Image Generator. It follows Swap: if you swap which picture is the new angle, the compare does too. Other cards compare as before.

Needs the full installer, not a quick code update.

## 1.0.223

Match Angle, planting boxes: planters, depth for the planner, and fixing one plant.
- SAM 3 now also finds planters and flower beds (orange on the tinted picture, B1, B2 ... on the plant sheet and in the plan). Before, a curved stone planter with plants was not a SAM group, so the planner could leave it out as hidden. A planter box is drawn as exactly the bed of its B tile: same shape, stone edging, soil and plants.
- The planner now also gets the depth map of the new view (when the Site viewer made one): the bottom of each box sits on the ground at the depth the map shows, size follows distance, and anything hidden behind a nearer wall or pillar is set to hidden.
- New right-click entry on a Match Angle card with a finished plan: "Fix one planted item of this result...". Pick an item from the plan; a Redo Region card is made with that item's box and the plant sheet connected, set to redraw only that box with exactly the plant from the sheet. Everything outside the box stays identical.
- The plant sheet is laid out to be as sharp as possible inside 2048 px (1.0.222).

Needs the full installer, not a quick code update.

## 1.0.222

Match Angle, SAM 3 plants: a sharper plant sheet.
- The sheet is now laid out to use the full 2048 px the image model receives (pictures sent to it are capped at 2048 px, so a bigger sheet would have been shrunk again). The number of columns is chosen to give the biggest tiles: with eight plants each tile is about 640 px, up from 420.
- A plant is only ever shrunk to fit its tile, never enlarged, so its pixels stay exactly those of the finished view.

Needs the full installer, not a quick code update.

## 1.0.221

Match Angle, SAM 3 plants: the planting plan now matches what SAM 3 found.
- With SAM 3 plants on, the plan's trees, shrubs, hedges and lawn are exactly the SAM 3 groups: one item per group (T1 tree, S2 shrubs, L1 lawn ...), each with the note "from T1" and a box for where that group stands in the new view. The planner no longer uses the scene memory's own plant lines for them.
- If the planner leaves a group out, it is added to the plan as a hidden item ("the planner did not place it: show it and draw its box"), so nothing from the finished view is lost silently.
- Old plans made before this (from the scene memory) are not reused: the cached plan now depends on the SAM 3 result.

Needs the full installer, not a quick code update.

## 1.0.220

Match Angle, SAM 3 plants: the lawn comes from the finished view too.
- The two biggest lawn areas are cut out of the finished view onto the plant sheet (labelled L1, L2), next to the trees and shrubs.
- The image model is told to cover every lawn or grass area of the plan with exactly that grass: same green, blade length, density, mowing pattern and patchiness.

Needs the full installer, not a quick code update.

## 1.0.219

Match Angle, SAM 3 plants: the plants in the new view now come from the finished view.
- SAM 3 cuts every tree and shrub group out of the finished view (its own pixels, nothing redrawn) and lays them on a plant sheet, each with its label (T1, S1 ...). The sheet appears as a picture below the card, next to the tinted one.
- The sheet goes to the image model as the last picture, with the rule: wherever the plan has a tree, shrub or hedge, draw exactly the plant the item's note names (same species, leaf shape, colour, trunk, density), scaled to its box; never invent a different species.
- The planner is asked to write in each tree or shrub item's note which group it comes from ("from T2").

Needs the full installer, not a quick code update.

## 1.0.218

Match Angle: choose the planner.
- New dropdown on the card: Gemini 3.5 Flash (cheap, fast; the default as before), Gemini 3.1 Pro (more accurate boxes, about 3 to 5 credits a call) or Claude Sonnet 5.5 (careful, about 4 credits a call).
- It sets the assistant that reads the pictures and plans where everything goes, and the "Check the boxes with the assistant" button. It does not change the model that draws the final picture.
- The choice is saved with the card.

Needs the full installer, not a quick code update.

## 1.0.217

Match Angle, SAM 3 plants: more accurate boxes.
- Every plant group SAM 3 finds in the finished view (each tree, each patch of shrubs, the lawn) is now numbered on the tinted picture (T1, S1, L1 ...).
- The assistant also gets a measured inventory in words: for each group, where it is, how wide and tall it is, and how much of the picture it covers. It is told the plan must contain a matching item for every group (or say it is out of frame in the new angle), with the same kind and a similar real-world size and count, and must not invent or drop plants.

Needs the full installer, not a quick code update.

## 1.0.216

Fix: SAM 3 never ran (1.0.213 to 1.0.215). The program's own Python has no numpy, so the SAM 3 step stopped before it started and the run carried on silently. It now uses only Qt drawing (tint, soft edge), no extra packages.
- If SAM 3 fails for any other reason in Match Angle, the card now says why ("SAM 3 did not run: ...") and the plan carries on without it.

Needs the full installer, not a quick code update.

## 1.0.215

You can now see what SAM 3 found:
- Match Angle (SAM 3 plants): the tinted picture (green trees, yellow shrubs, blue lawn) is placed as a picture node below the card, and the status line lists what was found. It is not wired in, so it changes nothing; open it to check the outlines.
- Redo Region (named part): the card shows the found area tinted red on the picture.

Needs the full installer, not a quick code update.

## 1.0.214

Match Angle, Planting boxes method: new "SAM 3 plants" tick (needs Planting boxes on):
- SAM 3 (on this computer's own ComfyUI, no credits) cuts the exact outlines of the trees, shrubs and hedges, and lawn in the finished view. The assistant that plans the boxes gets that tinted copy as an extra last picture (green trees, yellow shrubs, blue lawn) and is told to take the true size, shape and count of each plant group from it, so the boxes start from the real plants instead of a guess.
- A kind that is not in the picture is skipped. If SAM 3 or its file is not available, the plan carries on without it and says so.
- The outlines are remembered per finished view, so a rerun does not run SAM 3 again; a plan made with SAM 3 is cached separately from one made without.

Needs the full installer, not a quick code update.

## 1.0.213

SAM 3 on single pictures (new, runs on this computer's own ComfyUI with the SAM 3 file the video editor already uses; no cloud credits):
- Redo Region has a new line, "Or name it and SAM 3 outlines it". Type what to redo (the lawn, the trees, the car) instead of drawing a box. SAM 3 cuts round the exact outline, the edit model is shown that area tinted red, and only that outline is pasted back onto the untouched original with a soft edge. Leave the line empty to use the box as before.
- The outline is remembered for the same picture and words, so pressing Redo again does not run SAM 3 twice. If SAM 3 finds nothing, it says so and suggests another word.
- New module node_sam.py (`sam_mask`) that other cards can use to outline anything by name.

Needs the full installer, not a quick code update.

## 1.0.212

Match Angle, Planting boxes method:
- The planting plan is now editable before the picture is made. Drag a box to move it, drag its corners to resize it, drag on empty ground to add a box, press Delete (or Show or hide) to remove one, rename it or change its type in the list. Press "Back to the first plan" to undo your changes. Your corrections are saved for that view, so a rerun uses them instead of asking the assistant again.
- New "Check the boxes with the assistant" button: the vision model looks at every box again against the new view and the reference and corrects the ones that are wrong (a small extra cost, only when you press it).
- The first plan itself is more careful: the boxes method now sends bigger pictures (1600 px instead of 1024) and asks the model to think normally instead of at low effort, which costs a little more per plan.
- Nothing is spent on the picture until you press Make the picture, as before.

Needs the full installer, not a quick code update.

## 1.0.211

- Redo Region: re-draw only a boxed part of a picture and keep the rest exactly as it was. Right-click a picture and choose "Redo a region of this picture...", draw a box, and say what should change (or leave it empty to redo that part with fresh detail). The model is shown the picture and a copy with a red box and told to change only the box; the program then pastes only the boxed part (with a soft edge) onto your original, so every pixel outside the box stays identical whatever the model does. The project's style lock, when on, keeps the new part in the same look. Also in the Add menu as "Redo region". Each run costs one picture edit.

Needs the full installer, not a quick code update.

## 1.0.210

- Time-of-day set: right-click a picture and choose "Time-of-day set". Tick sunrise, morning, midday, golden hour, dusk or night. One Image Generator card is made for each, wired to that picture, with a tested prompt that changes only the light and sky and keeps the building, camera and landscaping. Make the cards only, or make them and run them one after another.
- Style lock: right-click an approved picture and choose "Lock this picture's look for the project". The cloud assistant describes its photographic treatment (grade, contrast, lens feel, how materials and sky are rendered) once. You can edit the text. While the lock is on, that look is added to every picture the project makes, including Match Angle, so the whole set matches. An explicit time of day or weather in a prompt still wins. Switch it on or off from the right-click menu or Ctrl+K; the project button at the bottom right shows "look locked". Each project has its own lock.

Needs the full installer, not a quick code update.

## 1.0.209

Projects:
- Each job is now a project with its own workspace and its own credit total (File > Projects..., Ctrl+K > Projects..., or the "Project:" button at the bottom right of the window). Your current workspace is the "Main project", so nothing moves. Switching saves the one you are leaving and opens the other. Pictures stay where they are.

Before / after slider (it was already there; now it is easier to find and does more):
- New Compare button on the Workspace toolbar. Select two pictures, or one result that has its source connected.
- Swap sides, show one picture at a time, divider left-right or up-down, wheel zoom with right-drag pan, double-click to reset, arrow keys to move the divider.
- Save the comparison as a picture at full size, with the divider and labels.

Client pack:
- New: several views in one PDF (right-click a picture, or Ctrl+K). Tick the views, edit the captions, pick 1, 2 or 4 to a page, optional cover page with the MOT Studio logo, project name, client and date, optional DRAFT or FOR APPROVAL watermark. The single before / after client sheet is still there.

Cost quotes:
- Cost quotes for picture cards now send stand-in pictures of the same size as the real ones instead of 64 px ones. A tiny stand-in could make the Comfy Router quote a huge range (the odd "0.2-767 cr").
- Every quote is also written to estimate_log.jsonl in the data folder (card, model, range), so an odd one can be traced.

Needs the full installer, not a quick code update.

## 1.0.208

Look and feel (all in the Look menu, next to the header logo):
- Workspace background: dots (original), fine lines, blueprint or plain.
- Wires: curved (original), straight or right-angled with rounded corners.
- Spacing and corners: Compact, Comfortable or Roomy. This scales page margins, button padding and card corner radius together.
- Soft chime when a job finishes (a lower tone if it failed). Off until you switch it on.

Workspace:
- Running cards breathe: the border pulses in the accent colour, and the wire feeding a running card glows while light dashes flow along it.
- Colour tags: right-click a card, Colour tag, then pick gold, blue, green, violet, red or teal. The card gets a coloured dot and header line, and the tag is saved with the workspace.
- Tidy button in the toolbar: lines cards up in columns by how they are connected and slides them there. Tall columns wrap beside themselves.
- New cards fade in instead of snapping into place.
- Toolbar icons are now distinct and consistent: separate icons for snap, fit, tidy and delete.
- Every interface icon snaps to one of four sizes (16, 20, 24, 32).

Header:
- File, Models and Help now sit in the header; the Windows menu strip is gone. The window keeps its normal title bar so snapping and resizing work.
- Fixed the logo title being cut off ("MOT STUDIO RENDER").

Needs the full installer, not a quick code update.

## 1.0.207

- Match Angle now reads the markups on the new view (for example a red box labelled "Clear view fence" on a Site view). When the new picture carries markup strokes, one extra vision step transcribes every label and says where it is and what it asks for. Those notes go into the placing step and into the final prompt as instructions, with a rule not to draw the markup lines or text in the result. The notes are cached per picture, so a rerun costs nothing extra.
- Pictures without markups are not read, so plain runs cost the same as before.

## 1.0.206

- Empty Workspace now shows a "Start your first workflow" card: Add pictures, Make a picture from text, a ready Match another angle example, and the Site viewer. The shortcut line stays at the bottom.
- The status bar names each stage of a running job (reading, sending to the cloud, saving...) with a running clock. Hover it for the list of stages and how long each took. Stop still works.
- Pages now fade in briefly when you switch (about 0.16 s); the workspace itself is not slowed down.
- One spacing scale (16 px margins, 16 px gaps) across Home and the older pages.
- Header: shorter "New models" button (the tooltip still says Check for new AI cloud models), and a new "Go to... Ctrl+K" menu to jump to a page or open the Site viewer.
- Needs the full installer, not a quick code update.

## 1.0.205

- **Colours and button shape are separate choices.** The Look button's menu now has three sections: Colours (Studio Dark, Studio Light, Midnight Blue, Graphite Violet, Deep Forest, Ember Red), Buttons (Soft, Glassy pills, Flat with underline, Square and technical, Raised 3D keys, Outline ghost) and Text size (Normal, Larger, Largest). Mix any colour with any button shape; all of it is remembered.
- **Sidebar and status bar.** A slim sidebar on the left (Home, Workspace, Render, Models, Gallery, Account) shows where you are. A status bar at the bottom shows the page, the job that is running (for example "Image Generator #1: Sending to the cloud..."), the whole-workflow cost and the cloud status.
- **Workspace.** A minimap in the corner shows every card and the part you are looking at (click or drag to jump). The line above each card is coloured by its kind (picture work gold, text violet, video green). Wires light up when you hover them, and depth maps have their own grey wire.
- **Toasts instead of pop-up boxes.** Small messages fade in and out by themselves for things like "Models are up to date", "You have the latest version" and the "Select two pictures" hints.
- **Readable in every look.** I checked text and button contrast in all six colour looks; Graphite Violet's accent was too dark under button text and is now lighter.

## 1.0.204

- **Four new looks.** The Dark / Light button at the top left is now a Look menu with six choices: Studio Dark (black and gold), Studio Light, and four new ones: **Midnight Blue**, **Graphite Violet**, **Deep Forest** and **Ember Red**. Each one recolours the whole program (menus, buttons, cards, the canvas background and glow, the selected-tool highlight) and is remembered next time you open the app. Each look also has its own **button and field design**: Studio is soft rounded, Midnight Blue is glassy pills, Graphite Violet is flat with a coloured underline, Deep Forest is square and technical with a side bar on hover, and Ember Red is raised 3D keys that press down.

## 1.0.203

- **"Check new AI models" button next to Sign out.** One click asks the Comfy cloud which picture and video models your key can use now, adds any new ones to every model list in the tool, and tells you which ones are new (or that nothing is new). It also still checks by itself when the app starts.

## 1.0.202

- **The logo is always in the middle of the screen.** It now floats over the exact centre of the header, so the buttons beside it (credits, Admin, Sign out, downloads) can no longer push it sideways.
- **Mouse wheel zoom works again on the canvas.** When the canvas was zoomed right out (or in) to its limit, the wheel got stuck there. It now always zooms back, zooms toward the mouse, and also works with touchpads and wheels that report fine steps. The same fix is in the Site viewer's 3D view and map.
- **Site viewer redesigned in steps.** The side panel is now six numbered cards in the same style as the rest of the app: 1 Find the place, 2 Add your building, 3 Place the building, 4 Set the view, 5 Neighbours and background, 6 Capture and generate. Labels sit above long fields, the panel is wider and never scrolls sideways, so no text is cut off.

## 1.0.201

- **Check the planting.** Right-click the new picture (any picture on the canvas that is not the finished view) and choose "Check the planting against the finished view". It lists every tree, shrub, hedge, bed, path and prop that the finished view has but the new picture lost, shrank or moved, and "Put the fix into the Match angle text" adds ready-made instructions to the card.
- **Quick option on Match angle.** Ticking Quick skips the two reading steps (the finished view's memory and the written plan for this angle) and sends the pictures and the site, depth and your own rules straight to the image model: about a minute faster and cheaper, with less guidance about where each plant goes.
- **Sensible price estimates.** A quote like "about 0.2-767.4 cr" is no longer shown: a range that wide now falls back to the price list or your last run, or shows "from X cr, the exact price shows after the run".

## 1.0.200

- **Send to image generator (Site viewer).** A new button captures the view with its depth map and site guide and sets up, on the canvas, an Assistant (it writes the prompt from them, with the layout, depth and site rules and the site facts) wired into an Image Generator set to Seedream 5.0 Pro, with all the pictures connected. Nothing is spent until you press Run on the generator.
- **Season change on a first frame now offers 1 or 4 Seedream pictures**, not only 2. (Match Angle itself always makes one picture; the "Variation 1 of 2" line was from that video step.)

## 1.0.199

- **A stuck cloud picture no longer hangs for minutes.** If the cloud does not answer within about 3 minutes, the job is sent again with the same job key, so it is never charged twice, and the status line says so. Before, the app waited silently for up to 10 minutes.

## 1.0.198

- **Depth map is remembered and labelled.** A depth map on the canvas now says "DEPTH MAP" instead of "SITE CONTEXT", and it is saved with the project, so after reopening it is still used as the depth map and not read as an aerial picture.

## 1.0.197

- **Depth map for Match Angle.** Every Site view capture now also makes a matching depth map (near is white, far is black, sky black, hills dark grey) from the same camera, adds it to the canvas as "Site depth N" and connects it to the Match angle card (a newer one replaces the older). Match Angle sends it as picture 2 with a rule that nearer surfaces hide everything behind them: a wall in front of the house stays solid, and nothing is drawn through it or around it.
- **Your own words are a firm instruction.** The optional text on Match Angle (for example "the Swartberg mountains in the background") is now sent as an explicit requirement that overrides the reference, drawn inside the outline and position the Site view fixes.

## 1.0.196

- **Detailed neighbours in the local style.** The neighbouring buildings now have textured walls (plaster or brick) and roofs (corrugated sheet, tile or slate, chosen by the regional style, or read from the AI style notes). The 40 nearest (within 90 m) get the full detail: window frames with mullions, sills and lintels, shutters where the style has them, door frames, a plinth, eaves boards, a ridge cap and chimneys. Further away they keep simpler windows and roofs, so the viewport stays quick (a whole street renders in about half a second, and faster while you orbit).

## 1.0.195

- **Match Angle keeps the Site view's background.** For a Site view the skyline is now measured from the picture itself (where the sky ends at each step across the frame) and given to the AI as a fixed rule: the same ridge shapes, heights and positions, including the lighter distant ranges, with no taller or different peaks and none copied from the reference. The reference's look board also leaves out the strip that holds its mountains.

## 1.0.194

- **Official stand boundaries.** The Site map now reads the Surveyor General's registered erven (the data CapeFarmMapper shows) and draws every erf around the spot as a purple dashed outline with its number. When you show the map for a spot, the erf that holds it is marked as the stand automatically, with its exact surveyed corners and area. The new "Official stand" tool picks any other erf. Western Cape only for now; elsewhere you draw the stand as before.
- **Neighbours no longer buried.** When your own terrain model is higher than the map ground, the neighbouring buildings are lifted onto it instead of hiding underneath.
- **Far mountains with depth.** The horizon is now built from several distance bands (near ridges to ranges up to 45 km away). They are painted far to near, each hazier and lighter than the one in front, so the 3D view and its captures have real depth. Loading a site takes a little longer the first time while the far terrain downloads.

## 1.0.193

- **Match Angle, Site view: smaller look-board patches.** The reference now goes in as 18 small patches (a sixth of the picture wide) instead of 9 large ones, so the AI can no longer rebuild the reference's composition from them. Materials, colours and planting still come through; the Site view decides the layout and the background hills.

## 1.0.192

- **Numbered picture slots.** On Match Angle, Image Generator and Video Generator the picture inputs now carry numbers 1, 2, 3, 4. Delete the picture in slot 2 and wire a new one to that port, or drop a new picture onto an occupied port, and it takes that slot's place. Slots are saved with the project.
- **Match Angle follows the Site view.** When the new angle is a Site view, the reference picture is no longer sent whole (the AI copied its layout). It is sent as a shuffled look board of patches, so you get materials, colours and style while the Site view decides the layout, mountains and background.

## 1.0.191

Site viewer and Match angle: exact stand cut, real-looking neighbours, and the site view now leads.

- **Exact cut along the stand**: "Cut a hole in the map ground inside the stand" now trims the ground exactly along the corners you marked (any shape, including L-shaped stands), not along the grid. When a stand is marked and you open your own terrain, it cuts along the stand by itself.
- **Neighbours as real buildings**: the grey blocks now get pitched or hipped roofs, windows and doors, in a chosen style: South African, Mediterranean, Northern European, flat-roofed modern, or plain blocks. Roof shape and colour mapped in OpenStreetMap are used when present.
- **Read this area's style (AI)**: reads the place name and the mapped buildings and asks the AI what the houses around there usually look like (roofs, walls, windows, doors), then applies that to the neighbours.
- **How-to tour**: an illustrated step-by-step pop-up opens the first time the Site viewer starts (7 steps from place to Match angle). The button "How to use the Site viewer" at the top of the side panel brings it back.
- **Match angle follows the site view**: when the new angle is a Site viewer capture, the prompt now says picture 1 is the authority for layout and camera, that the blocks are real neighbouring buildings to be finished at exactly those places and sizes, and that the reference is only for materials, planting, sky and light. The neighbour style is sent along with the site guide.

## 1.0.190

Site viewer: graphics card mode. This one needs the full installer (new Qt graphics parts).

- New checkbox **Use the graphics card (faster)** in the Site viewer. The 3D view is then drawn by your GPU: big models and textures stay smooth while you orbit and drag the gizmo, edges are smoothed, and Capture is drawn by the card too.
- Safe by design: if the card or its driver cannot do it, the viewer goes back to the normal view by itself and says so. If the program ever crashes while starting the card, it will not switch it on by itself next time.
- Your choice is remembered between sessions.

## 1.0.189

Site viewer: your model now looks like your model, and you can move it with a gizmo.

- **True to ArchiCAD**: OBJ models keep their materials and texture pictures (put the .mtl and the textures next to the .obj, as ArchiCAD saves them). The default "ArchiCAD look" shows them on a plain white sky with soft light, like the 3D window they came from. "Natural sky and ground" is still there.
- **Move gizmo**: select the model and drag the red arrow (east-west), green arrow (north-south), blue arrow (up-down), the yellow square (along the ground) or the ring (turn it). The number fields follow along.
- **Cut a hole in the map ground**: tick "Cut a hole in the map ground under it" (or inside the stand) and the OpenStreetMap ground is removed there, so your own ground shows.
- **Your own terrain**: "Open your own terrain..." brings in a ground model (for example from ArchiCAD). Export it from the same project as the building and the two keep their relative position. You can open several models and pick which one to move.
- The building is no longer cut off below the map ground (that removed its own paving and grass). It is now an option: "Hide the part of a building below the map ground".
- Real hills and mountains start switched off, so the ArchiCAD look stays clean.

## 1.0.188
- New: Site map in the Site viewer, to mark the stand before the 3D site is built. Type where the stand is (a town name is enough to start) and press "Show the map": you get a top-down plan with the ground shaded, contour lines, roads, buildings and water.
- Mark the exact spot, or draw the stand (erf) boundary by clicking its corners (click the first corner again, or double-click, to finish; right-click removes the last corner; drag a corner to adjust). The side lengths and area are shown as you go, so you can check them against the title deed or survey. Click "Street side" and then the side that faces the street.
- "Place the building on this stand" builds the 3D site around the stand, puts the building in the middle of it, turns it to face the street side, and outlines the boundary in red on the ground. Buildings the map shows on the stand (the old house) are left out of the neighbours, in the viewer and in the site guide.
- The stand and the street side are remembered for next time. Open map data has no stand boundaries, so you draw it; roads and buildings come from OpenStreetMap and may be missing in small towns.
- Not yet tested with the live map services.

## 1.0.187
- Fix: the Site viewer could not open ("No module named numpy"): the installed program does not include numpy. The viewer is rewritten to work without it, so it opens on the current installer.
- The viewer now reads the formats ArchiCAD saves: Wavefront OBJ (with its colours) and 3D Studio (.3ds), plus glTF/GLB, STL and PLY. In ArchiCAD: 3D window > File > Save as > Wavefront (.obj). IFC files cannot be read here (the message says what to save instead).
- "Model's up direction" picker for OBJ files that lie on their side. The part of a model pushed below the ground is cut off at ground level.
- Very heavy models show as a simple box while you drag, and in full when you let go.
- Not yet tested with a real ArchiCAD OBJ or the live map services; tested with generated files of each format.

## 1.0.186
- Fix: the Site viewer window did not open. One of its fields was named "size", which hid the window's own size and broke it on opening.
- If the Site viewer cannot open, a message now shows the reason (it is also written to the run log) instead of nothing happening.

## 1.0.185
- New: Site viewer. Add it from the node list (right-click empty canvas > Site viewer) or the Match angle card's right-click menu. Open a 3D model (IFC from ArchiCAD, or GLB / OBJ / STL / PLY exported from 3ds Max or Houdini), type where it stands, and it is placed on the real terrain with the neighbouring buildings (from OpenStreetMap) and the real hills on the horizon.
- Place the model: turn it to true north, move it east / north / up / down, "Drop onto ground" or sink it into the slope. Orbit with the mouse (drag), move with Shift+drag, zoom with the wheel, "Eye level view" for a person's-eye camera.
- "Capture view to the canvas" saves the view as a picture node (wire it into Match angle as the new angle). "Capture view + site guide" also makes the matching site guide from that exact camera and connects it to the Match angle card, so the mountains and neighbours line up.
- It draws with plain shading on any computer (no graphics card needed). It is a placement and framing tool; the AI render makes the final look. Units are guessed (millimetre models are scaled to metres); use Scale if it still looks wrong.
- Not yet tested with real ArchiCAD / 3ds Max files or the live map services. FBX / 3ds files are not read directly: export glTF (GLB) or OBJ. The site guide assumes a level camera for the neighbours when the view is tilted.
- New packages: trimesh, ifcopenshell (already in requirements.txt).

## 1.0.184
- Fix: the Site guide stopped with "Expecting value: line 1 column 1" when the OpenStreetMap building service answered with an empty or error page (it is often busy). It now tries three servers, twice, and if none answers it still makes the guide with the mountains and tells Match Angle the neighbours are unknown (so it does not invent them). Press Make again later to add the neighbours.

## 1.0.183
- New: "Check this picture against the site guide" (right-click a finished picture). It compares the render with the newest site guide on the canvas and lists only what is wrong: a mountain missing or in the wrong place, a neighbour missing or the wrong size, anything the site does not have. Each problem comes with a one-line fix you can paste into the Match Angle card's extra text before running again.
- It costs one vision call (the finished picture plus the guide). It only appears once a site guide exists. Tested with simulated answers, not yet with the live model.

## 1.0.182
- New: "Site..." button on the Match Angle card (also in its right-click menu). Give it where the building stands (coordinates, a Google Maps link or a place name), the compass direction the camera faces and the field of view. It works out the real hills and mountains (from open terrain data, up to 30 km away) and the neighbouring buildings (from OpenStreetMap, with heights) for that exact angle.
- It adds a grey site guide picture next to the card and connects it as Site context. Match Angle also gets the exact facts as text (for example "summit 8 km away, 73% across the frame, 7 degrees above the horizon"), so mountains and neighbours land where they really are. The building you are designing is left out of the neighbours.
- Make one guide per camera angle: pressing Make again replaces the old guide on that card.
- The guide only fetches open data (AWS Terrain Tiles, OpenStreetMap, Nominatim place search); results are cached on your PC. It needs an internet connection. Not tested against the live services yet, only with simulated data. Neighbour heights are estimated where the map has none, and unmapped areas show no neighbours.
- Credits shown on the guide: terrain from Mapzen / AWS Terrain Tiles; buildings (c) OpenStreetMap contributors (ODbL). Please keep them if you share the picture.

## 1.0.181
- New: Site context for Match Angle, so the surroundings are true to the real location. Right-click any picture > "Use as Site context" (an aerial or satellite view, a terrain or 3D map capture, a street view, any picture of the real surroundings; a small SITE CONTEXT tag marks it) and wire it into the Match Angle card as a third picture.
- Match Angle reads the site picture(s) once, with the finished view, and writes a Site memory: where the building sits, every neighbouring building, road, boundary and big tree group (kind, size, distance, direction), and the terrain, hills, mountains and skyline. It is saved and reused for every new angle, and the prompt says which real neighbours and which part of the skyline fall inside each new angle. Nothing that is listed as outside the frame is drawn, and no extra hills or buildings are invented.
- The site picture is read, not pasted: it is not sent to the image model and is never mistaken for the finished view or the new angle.
- Please make sure you are allowed to use the site picture you drop in (Google Earth imagery, for example, has its own terms; open or licensed sources are safest).

## 1.0.180
- Match Angle always sends the finished view to the image model in the normal method. Cards saved by earlier builds could have "Reference picture" switched off, which left the model with only a written description and made it invent materials such as the rock wall. That setting now only applies together with Planting boxes; with boxes off, the two extra tick boxes are greyed out and the finished view is always included.
- Old cards that had it unticked are corrected the first time they load.

## 1.0.179
- Match Angle now maps materials, not just colours. The capture's textures are treated as placeholders: for every stone, brick, render, timber, roof and paving surface, the comparison step names what it is in the finished view and describes that texture precisely (type, colour, coursing, block size, joints, finish), and the prompt tells the model to rebuild it with the reference's real material at real scale instead of tinting the capture's texture. Applies to the written and the planting-boxes methods.
- The scene memory gains a MATERIALS section. Memories saved earlier are still used (the comparison step lists materials itself); right-click the card > Show / edit the scene memory > Forget it to rewrite yours with the materials list.

## 1.0.178
- Match Angle has the planting-boxes option back, as a tick box on the card (off by default). Ticked, the program senses every tree, bush and plant on your new capture, draws a numbered box for each where it falls from the new angle, and the image model fills the boxes. "Plan first" then lets you look at the plan and approve it before the picture is made; "Reference picture" turns the finished view's picture on or off.
- The default method is unchanged (written scene memory, locked layout, same planting density).
- All the box-method wording is now general (buildings, interiors, landscapes, sets, VFX environments) and asks for the same richness and density as the reference.

## 1.0.177
- Match Angle remembers the finished view again. The first time, it writes a numbered scene memory of every tree, plant, shrub group, path, wall, prop and so on (kind, size, fullness, density and position against the scene's fixed landmarks) and saves it. Every later new angle from the same finished view reuses it, so the planting stays the same, costs one fewer call and stays consistent between angles.
- Right-click the Match Angle card > Show / edit the scene memory: correct it by hand (add a missing tree, fix a species) or Forget it so it is rewritten next time.
- The memory wording is general, so it works for buildings, interiors, landscapes, sets and VFX environments.

## 1.0.176
- Match Angle keeps the landscaping rich: the prompt now requires the same planting density, count, size and fullness as the reference (nothing thinned or tidied), and the comparison step lists every tree and planting group individually with counts and density.

## 1.0.175
- Match Angle wording made fully general: it now works for any scene (buildings, interiors, landscapes, sets, VFX environments), not just houses. The capture is still a locked layout, and everything that dresses the scene (plants, ground, water, rocks, props, furniture, vehicles, characters, effects, sky or backdrop) is carried over to the same places seen from the new angle, in the reference's rendering style.

## 1.0.174
- Match Angle: stricter instruction to treat your capture as a locked layout (every wall, roof plane, gable, window and box beside the house keeps its outline, size and position; only the grey model surfaces are replaced with the reference's real materials).
- Tip: for the best geometry, set the card's model to Nano Banana Pro or Gemini 3.1 Flash Image; Seedream tends to reshape the building.

## 1.0.173
- Match Angle goes back to its very first version (1.0.162): one comparison call, the original prompt, Nano Banana Pro first, no scene memory, no planting boxes, no plan-first step. This is a fresh start to compare against; the later versions stay in the project history.

## 1.0.172
- Match Angle is back to the 1.0.163 recipe, the build that worked best: Nano Banana Pro first in the default model order (then Gemini 3.1 Flash Image, Seedream 5.5, Seedream 5.0 Pro, FLUX.2 Max), the original prompt wording, and the pictures sent at full size to the vision step.
- Your saved model choice on a card is still respected; change it on the card if you want a cheaper model.

## 1.0.171
- Match Angle (written method) looks at the pictures more closely again: the vision step now gets pictures up to 1800 px and the model's normal thinking, as in 1.0.163, instead of the shrunk, low-thinking version added in 1.0.165 to save credits. The planting-boxes method keeps the cheaper settings.
- The prompt now opens with a firm rule that the environment must not be invented: ground, lawn, paving, walls, every plant, neighbouring land, hills and sky are copied from the finished view, and anywhere both views show the same part of the site it must look identical.
- If an older scene memory or description was made with the cheaper settings, right-click the card > Show / edit the scene memory > Forget it, so both are rewritten.

## 1.0.170
- Match Angle goes back to the method that worked in 1.0.163: your new capture and the finished view go to the image model together, with a written description of where every plant goes in the new angle (made from the saved scene memory). The planting-plan boxes are now an optional switch, "Planting boxes", off by default.
- The description is remembered for the same capture, so a repeat costs no vision credits. The vision steps keep the cost savings from 1.0.165 (smaller pictures, low thinking).

## 1.0.169
- Match Angle: "Reference picture" is back ON by default (the finished view goes to the image model as a picture again, as in earlier versions, which gave better matches). Switch it off for the cheaper words-only mode. Cards that already saved a choice keep it.

## 1.0.168
- Seedream 5.0 Flash added to the cloud model list (Image Generator and Match Angle). Comfy lists it at a flat price at every size, the cheapest of the Seedream models.

## 1.0.167
- New Match Angle cards start at size 1K instead of 2K. On Seedream 5.0 Pro, 2K costs about twice 1K (the reason a run cost 19 credits). Change the size on a card any time; existing cards keep their saved size.

## 1.0.166
- Match Angle fixed: the image model was copying the finished view's camera angle and ignoring your new capture. Now only your new capture (with the planting plan drawn on it) goes to the image model, and the finished view is described in words from the scene memory. That follows the new angle strictly and halves the picture price (the old run sent two pictures; the estimate was about 19 cr, now about 9.5 on Seedream 5.0 Pro) and is faster. The old behaviour is a switch: Reference picture.
- Match Angle card now has the same Aspect ratio and Size controls as the Image Generator, saved with the card. Default model is Seedream 5.0 Pro.
- Sizes 0.5K, 1.5K and 3K added next to 1K, 2K and 4K for the Image Generator and Match Angle, offered up to what each model can do. Models without an exact setting for a size are asked for the next size up and the picture is brought down to the chosen size.
- If the plan can't be read, the fallback also sends only your capture.

## 1.0.165
- Match Angle costs less. Measured on your log, each vision step cost about 2.3 credits and the picture about 9 to 11. Now: pictures sent to the vision step are shrunk to 1024 px, it thinks at Low, and the first run for a new finished view is ONE call instead of two (the memory is written in the same call as the plan). A repeat on the same capture costs no vision credits.
- New "Plan first" switch on the card (on by default): it shows you the planting plan and waits. The picture's credits are only spent when you press Make the picture; Cancel spends nothing more.
- The Run button tooltip notes the small extra for the planning step.

## 1.0.164
- Match Angle now pinpoints every plant on your new house-only capture. Using the saved scene memory and the finished view, a vision model decides where each tree, bush, hedge, lawn, path and paving item stands in the new angle (anchored to the house's corners, walls and the ground in perspective) and draws a numbered planting plan onto the capture. The image model is told to put each item inside its box and never draw the boxes. Nothing to place in ArchiCAD.
- Right-click the card: "Show where it placed everything" shows the plan used; "Place everything again" makes a fresh one. The plan is remembered for the same capture, so re-running with another seed costs no extra comparison step.
- If the plan can't be read, it falls back to a written description, and then to the plain two-picture method.

## 1.0.163
- Start-up splash now shows the new gold MOT logo (it still had the old one), has rounded corners, and stays about 1.8 seconds longer.
- Cloud account page: new buttons "Open my Comfy account (add credits)" and "Get or manage API keys" that open platform.comfy.org in your browser.

## 1.0.162
- New card: Match Angle. Connect the finished view and a new ArchiCAD capture from another camera position, press Match angle. The plants, trees, lawn, paving, materials and light of the finished view are carried onto the new angle, in the same places around the house. Nothing to set up in ArchiCAD.
- It works in two automatic steps: a vision model compares both pictures and works out where each planted element sits relative to the house and where it now falls; then the image model builds the new angle from the capture with the finished view beside it. If the comparison step fails, it still runs from the pictures alone.
- The generated view counts as the reference and the captured one as the new angle, whatever order you connect them (Swap reverses them). Extra reference views can be added.
- Scene memory: the first time a finished view is used, the program writes down every plant, tree, path and surface, anchored to fixed parts of the house, and keeps it. Every later angle (even in later sessions) is built from that same saved list, so all views agree with each other. Right-click the card: Show / edit the scene memory to correct it.
- Defaults to Nano Banana Pro. Found under "Add node" as Match angle, and in the "..." menu under Starter looks and Sample boards.

## 1.0.161
- Guided start on first launch: Comfy key check, getting a picture in, and a one-click sample board. Help menu now has Guided start, What's new, Keyboard shortcuts and Send a report.
- What's new window opens once after an update.
- Starter looks (evening exterior, interior in daylight, aerial, three options, clean up and enlarge) and sample boards, from the "..." menu. New groups are placed in free space.
- Compact view (titles and pictures only); saved board sizes are never affected.
- Result stars: S to star, X to reject, "Only show starred results" filter, and "Use this result as a new picture card".
- Press ? for the shortcut sheet. Every control now has a tooltip; the Run button shows the estimated cost.
- Cards ease in and pulse once when a run finishes.
- Plain-language errors for Visual Enhancer, the Comfy cloud and unexpected faults; right-click the status line for Copy details or Send a report (cleaned run log, no keys, no pictures).
- Optional anonymous usage counts, off by default, stored locally and included in reports only if switched on.
- Client sheet can carry your logo and a tiled watermark. Neural Enhancer Controls window follows the light theme.
- Not possible: rolling back an update from inside the program.

## 1.0.160

- Fix: the local ComfyUI engine could keep running after MOT Studio Render was closed, holding gigabytes of memory and the graphics card, which slowed ArchiCAD, AutoCAD and everything else. Now:
  - The engine is tied to the program (a Windows job object), so it ends with the program however the program ends: closed, crashed or killed from Task Manager. Closing also stops its helper processes, not just the first one.
  - If an engine from an earlier run is still alive when the program starts, it is stopped (only if it is still the same program that was recorded, so nothing else is ever touched).
  - An idle engine uses almost nothing: one minute after a local run finishes it drops its models and gives the graphics card back, and after three minutes it is stopped altogether (no memory, no graphics card, no processor). It starts again by itself the moment you run something local. The program also wakes up less often while nothing is running. Both times are set under the "..." button, where there is also **Free the graphics card now**.
- Cloud runs are not affected: they never use the engine.

## 1.0.159

- Fix: **Custom pipeline** still failed with "Run VE_CLI.exe COMMAND --help for usage". Visual Enhancer refuses the style and strength options when Neural Rendering is switched off in the settings, and the program sent them anyway. Custom pipeline now takes everything from the settings file, so any mix of sections works.
- When Visual Enhancer refuses a job, the card now shows what it said (up to three lines) instead of only its "see --help" line.

## 1.0.158

- Fix: **Custom pipeline** (and the fine Neural Rendering sliders) failed straight away because Visual Enhancer rejected the settings file. The program now writes it in Visual Enhancer's own preset format (read from the installed version), with each setting in the type it expects. Style, intensity, DLSS mode and RTX scale still go as plain command-line options.
- The five newest sliders (NR colour strength, tone preservation, face / skin protection, grain preservation, mask feather) are not in the installed Visual Enhancer 27.6. They are sent in its mask group only when you move them, and may have no effect until Visual Enhancer adds them.
- The empty text-size strip above the mode list on cards without a prompt box (Neural Enhancer and others) is gone.
- The run log (last_run.log) now keeps the whole reason when a run fails instead of cutting it short.

## 1.0.157

- **Neural Enhancer controls.** A new **Controls...** button on the card opens a window with the same sections as Visual Enhancer, each with its own switch and sliders: Scaling (filter and factor), DLSS Neural Rendering (style Default / Natural / Cinematic, intensity, passes, local tone, local structure, skin structure, automatic mask, NR colour strength, tone preservation, face / skin protection, grain preservation, mask feather), DLSS Super Resolution (mode and model preset), RTX Super Resolution (quality and scale), Coloring, Sharpening and Grain. Double-click a slider's name to reset it; Reset all puts everything back.
- New modes in the list for pictures and clips: **Custom pipeline** (runs every switched-on section in order), **DLSS Super Resolution** and **RTX Super Resolution**. Switching on a second section in Controls picks Custom pipeline for you.
- Style and intensity travel as Visual Enhancer command-line options. The finer sliders travel in a preset file; if your Visual Enhancer version does not accept that file, the card repeats the run with the main controls only and says so. The newest sliders (colour strength, tone preservation, face protection, grain preservation, feather) only act if your Visual Enhancer version has them.
- **Assistant card:** a **Style** list (photoreal daylight, twilight, interior, aerial, overcast) and **1 to 4 variations**. Variations come out one prompt per line, so a generator after it makes one picture each.
- **Credits:** a run that costs more than your limit (10 credits to start) asks first; set it under the "..." button. The corner shows this session's total and this project's running total.
- **Safety copies:** the workspace is copied once a minute (the last 12 kept). "..." > Restore an earlier copy brings one back, and keeps what was on the board so nothing is lost.
- **Saved chains:** select cards, right-click > Save selected as a chain, load it later from "..." into any project.
- **Batch run:** right-click a picture card > Batch run, pick many pictures, and everything after it runs once for each.
- **Compare slider** (right-click a result or select two pictures), **Quality check** (the AI looks for changed shapes, warped windows, odd plants and gives a verdict), and a **Client sheet** (before / after page with title and caption, saved as PDF or picture).
- **Health light** (bottom left of the canvas): green when the key, the cloud and the disk are fine; click it for a self-check. "..." > Self-check does the same.
- Fix: the Video Editor card no longer overflows at the bottom.

## 1.0.156

- Fix: the **Assistant card cut its answer off** in the middle of a sentence. The model's own thinking used up the small answer limit. The limit is now much larger, and if a model ever uses it all on thinking the card says so and suggests Low.
- Fix: with the instruction box empty, the Assistant now writes a **finished render prompt** (no "here is a prompt for..." introduction, no tool names) from the connected picture and text. It also reads the notes drawn with the mark-up tool and treats red or green marks as instructions, not as part of the design. Typing only a request, with nothing connected, works too.
- The Assistant card now has a **model choice** (Claude Sonnet 5.5, Sonnet 5, ChatGPT GPT-6 Sol or Luna, Gemini 3.5 Flash or 3.1 Pro) and **Thinking: Low, Medium or High**, all through your Comfy key and credits. New cards start on Claude Sonnet 5.5, Medium; cards saved earlier keep Gemini 3.5 Flash.

## 1.0.155

- The picture cards and the video cards are back to their earlier layout: the controls sit under the picture again (not floating over it), with the normal Generate button. The round + and thumbnails row, the stack under the card and the arrows at the top are gone with it.
- Kept from the last few releases: one input port per connection, rounded gold corner marks, controls clipped to the card, the Neural enhancer, and the cloud writing assistants.

## 1.0.154

- **One Neural enhancer card for pictures and videos.** Connect a picture and it gives a picture; connect a video and it gives a video. The choices follow what is connected: Neural rendering (DLSS 5) and Ray reconstruction for both, Upscale (VisionNext or SharpNext) for pictures, Upscale (RTX Super Resolution) and Smooth motion for videos. Cards saved with the earlier two Neural enhancer cards still open.
- **No more finding Visual Enhancer.** The first time you press Enhance, the program asks once and fetches Visual Enhancer itself from its author's Releases page (about 0.8 GB), unpacks it in its own folder and uses it from then on. The Find button is gone from this card; the Video Upscaler's RTX choice uses the same copy.
- Visual Enhancer is not packed inside the installer: its license asks for the author's written permission before anyone redistributes or repackages it, so each computer fetches its own copy.

## 1.0.153

- New writing-assistant choice **Comfy credits**: Claude, ChatGPT or Gemini through the Comfy key you already use for the cloud picture and video models, paid with Comfy credits. No separate Anthropic, OpenAI or Google account is needed. Pick the model by its Comfy name (Claude Sonnet 5.5 is the default; Sonnet 5, GPT-6 Sol, GPT-6 Luna and Gemini 3.5 / 3.1 Pro are listed, and any other Comfy model name can be typed in).
- **Thinking: Low, Medium or High** for every cloud assistant (Comfy, Claude, ChatGPT, Gemini). Medium is the default on Comfy. If a model refuses the setting, the question is asked again without it, so it never gets stuck.
- The credits a question used are shown on the card, like the cloud picture models.
- Your own Claude, OpenAI and Gemini keys still work as before (Models > Voice and assistant).

## 1.0.152

- New look for the picture cards (Image Generator, Image Upscaler, Camera Angles, Expand, Variations, Remove Background, Neural Enhancer): the picture fills the whole card and the controls float over its lower part on a soft dark fade, with flat rounded controls and a round white run button (the words are in its tooltip).
- The Image Generator has a round + at the top of the controls and small copies of the connected pictures next to it. The + adds pictures and connects them for you.
- A card you have not resized takes the shape of its picture, so it fills the card. Earlier results show as a stack peeking out under the card, and the arrows to browse them moved to the top of the picture.
- The Video Generator and the other cards keep their old layout for now.

## 1.0.151

- New cards **Neural enhancer** (for a picture) and **Neural enhancer (video)** (for a clip). Put one after an image or video generator, an upload or a capture. They run NVIDIA DLSS 5 neural rendering, ray reconstruction and upscaling on this computer through Visual Enhancer (github.com/Merserk/dlss5-visual-enhancer), which you download yourself; it is not bundled.
- Pictures: Neural rendering, Ray reconstruction, Upscale with VisionNext (clean) or SharpNext (sharp detail), at 1x to 8x. Videos: Neural rendering, Ray reconstruction, RTX Super Resolution, and Smooth motion (more frames per second, RTX 40 or 50 cards).
- Press "Find Visual Enhancer..." on the card once if the program does not find VE_CLI.exe by itself (it looks in Desktop, Downloads and Documents). The result is a new picture or clip that you can connect onward. Free: it runs on your own card.
- The Video Upscaler keeps its RTX Super Resolution choice as before.

## 1.0.150

- Input ports grow with your connections: one picture shows one picture port, a second picture gets its own second port, a third its own, and the same for text, video and audio. Ports close up again when a wire is removed. The old number badge is gone.
- The little gold corner marks now follow the card's rounded corners, and they stay visible on top of the controls (the bottom ones used to hide behind them).
- Controls can no longer stick out of a card: the control area is clipped to the card's rounded outline, and a card never gets narrower than its controls need (the Video Upscaler and Timeline cards were too narrow before).

## 1.0.149

- Cloud writing assistants: pick Claude, ChatGPT (OpenAI) or Gemini in Models > Voice and assistant, next to the local assistants. The local assistant stays the free, private default.
- Paste your key once and press Save key. It is stored encrypted for your Windows user and is only sent to the company you chose. Test sends one tiny request to check the key and the model name; the model name can be changed when a newer one comes out.
- Every place that uses the assistant (Prompt Agent, Assistant card, voice-to-prompt, the video prompt writer, picture reading) uses your choice. Cloud models read pictures too.
- A cloud assistant sends your words, and pictures when a card sends them, to that company and costs a little per use. The settings say so next to the choice.
- Problems are explained plainly: wrong key, no credit, busy, no internet, unknown model name.

# MCP Render Studio - release notes

Current version: 1.0.94

## 1.0.148

- **Capture an area of the screen:** a new viewfinder button on the left bar (also in the add-node list as **Capture area**, and **Ctrl+Alt+A** from any program, including while ArchiCAD is in front). The screen freezes, you drag the part you want (move it and pull its handles afterwards), or choose a **shape** (16:9, 3:2, 4:3, 1:1, 9:16, 3:4, 21:9) and type the **width and height in pixels**. Enter captures, F takes the whole screen, arrow keys nudge (Shift = 10 px), Esc cancels. The size shows live while you drag. The result appears as a picture card, ready for Mark up.
- The eye button still grabs the ArchiCAD window; its tooltip now says so.

## 1.0.147

- **Mark up a picture for FLUX and Seedream:** every picture card now shows a **Mark up** button when you hover or select it (also right-click > Mark up). The new drawing window has Pen, Highlighter, Line, Arrow, Box, Circle, Text, Eraser and Move, 10 colours plus any colour, a brush **radius** slider with a ring on the picture that shows the exact size, a "Solid" slider for see-through marks and "Fill shapes".
- **Stamps:** place a pointer labelled Person, Car, Tree, Dog, Bicycle, Furniture, Plant, Light, Door, Window or your own words ("woman with a pram") to say "a person here, a car there".
- **Text:** choose the font, size, bold and italic, optionally on a coloured label. Notes can be moved, restyled after placing and deleted.
- **The model is told what you meant:** each note and stamp is sent in the prompt with where it sits ("Person (lower left); Car (lower right)"), with the instruction to follow the marks and not draw them. This now works for every model, including FLUX 3 from-picture and Seedream, not only the Render page.
- **Livelier add-node list:** every node has its own colour gradient tile with a larger white icon; the selected row gets a gold marker.

## 1.0.146

Look, feel and small details:

- **Quiet progress bar:** a thin gold line along the status text fills as a step counter advances (a soft light sweeps when there is no number). The words stay short: stage, time and time left. Finished runs ease out instead of stopping dead.
- **Plain messages:** technical errors (connection refused, out of memory, timeouts, 401/402/429/5xx, missing or locked files) become one clear sentence saying what to do. The original text is in the tooltip.
- **Gentle motion:** new cards and new results fade in.
- **Helpful empty cards:** a dotted outline, a small picture, a short hint and a **Try an example** button that fills the prompt.
- **Video Generator card:** options grouped under small headings (Clip, Preview sound, Model options). The panel is now exactly as tall as its rows need. Six other cards (Camera angles, Assistant, Expand, Remove background, Variations, Prompt agent) and the Timeline had option rows that did not fit their panel; they now grow so nothing is squeezed.
- **While it works:** the live preview is smoother and has a progress line along the bottom. A sound and a pop-up tell you when a run that took 45 s or more is ready (only while the program is not in front).
- **Viewers:** double-click a picture for the full-size viewer (Fit / 100%, left / right keys flip between the result and the pictures that went into it). Videos get **Compare with the connected video** with a before / after divider (right-click).
- **Gallery:** clips show a small play badge, and resting the mouse on one plays a few frames. Double-click plays it large.
- **File names:** results are saved as "FLUX Klein 2026-12-04 v03.png" and "Video 2026-12-04 v03.mp4" (what made it, the day, a version that counts up) instead of long numbers.
- **Shortcuts:** Ctrl+Enter runs the card you are in (also inside the prompt box), Esc stops, Ctrl+D duplicates, Ctrl+Z undoes. Shown in tooltips.
- **Per card:** right-click > Reset this card to its start settings. A new card starts with the options you used last on that kind of card.
- **Dialogs:** message and input boxes got a gold default button, a bold message line, a softer detail line and more room, in both dark and light themes.
- **Sharper:** pictures on cards keep up to 1280 px (was 720), icons are drawn for your screen's scale.

## 1.0.145

- **Time left:** while a clip is made on this computer, the status line now says "about 2 min 10 s left" next to the step counter (worked out from how long the steps are taking).
- **Tidier Video Generator card:** the MiniMax choices (write my words in MiniMax format, camera from a video) come first. Steps and LoRAs fold away behind **More options +** (it says how many LoRAs are on), so a new user sees fewer boxes.
- **Full size video viewer:** double-click a clip (or right-click > Open full size) to play it in a large window with sound, a scrub bar, space to play / pause and the left / right keys to jump a second. If Qt cannot play the file, your computer's own player opens instead.

## 1.0.144

- Fix: the MiniMax prompt writer made up a scene (a man in a room) that had nothing to do with your picture. It now **looks at the connected pictures** (up to two, shrunk to small JPEGs): it describes what is really in them (building, materials, people, light), writes the subject lines from that, and only adds the movement and camera you asked for. Gemma 3 4B / 12B and Gemma 4 can see; the first time, the small picture-reader file (a few hundred MB) is fetched next to the model. Models that cannot see (Qwen, Gemma 1B) are told not to invent a subject.

## 1.0.143

- **Gemma 4 12B** added to the writing assistant list (7.1 GB, same size as Gemma 3 12B) and recommended for cards with 16 GB or more. It needs the newer llama.cpp engine that 1.0.142 downloads.

## 1.0.142

- Fix: the **writing assistant** download stopped with "No Windows build was found in the latest llama.cpp release". llama.cpp marks all its builds as pre-releases, so GitHub's "latest" now points at an empty tag. The program now looks through the newest releases for the first one that has the Windows programs, and on NVIDIA cards takes the CUDA 12 build (it runs on every current driver).

## 1.0.141

- **Video Editor on hold.** The card is taken out of the Add menu and search, and old Video Editor cards in saved workspaces are skipped when the workspace opens (your finished clips stay on disk). Its code stays in the program because the Video Timeline card is built on it. We pick it up again another day.
- **MiniMax H3 prompt writer** in the Video Generator (models on this computer that use MiniMax H3): tick **Write my words in MiniMax format** (on by default) and type plain words. The writing assistant writes the style, the shots, the camera moves (official names), the sound and the music, and the program builds the strict parts around them itself: Text to Video, Image to Video (the connected picture is the first frame) or Full Reference Mode (labelled subjects, videos and audio, with the retention lines). A prompt you already wrote in that format is sent untouched. Hover the prompt box after a run to see what was sent. If the assistant is not installed, your words are put into the format as they are.
- **Camera from a video:** tick **Camera from the connected video (same length)**, connect the old animation and the new still picture (for example the snowy version). The new clip starts exactly on the picture, follows the camera movement of the old video, and is as long as it (up to 15 s). Nothing else from the old video (season, colours, people) is used. Type what should happen in the scene (snow falling, a person walking) or leave it empty.

## 1.0.140

- Video Editor, restyle with an approved picture: the camera jiggled and the people did not move like in your clip, because the model invented the motion from outlines only (measured: the camera shake was 7x your original's and the whole view drifted). New **Motion** choice, on by default: **keep the original's** starts the engine from your clip itself (70% redrawn, also in the fast draft), so the camera move and what the people do carry over, with the approved picture still setting the first frame and the look. **Motion: new** is the old way.

## 1.0.139

- Fix, restyle (fast draft): the new clip came out a few percent **narrower** than your original (832x512 against 1920x1088), so the house looked squeezed. The original proportions are now put back before the finish.
- Every run now writes its steps to **last_run.log** (next to engine.log in the MOT_Studio_Render folder). If a run seems to hang, the last line says where it stood.
- Fix: **Finish: AI picture model** did nothing and quietly used the smooth upscaler. It asked a picture library (cv2) that the program does not carry for the clip's size and length; it now reads them with the program's own ffmpeg. The Real-ESRGAN model is then fetched on first use.

## 1.0.138

- Fix, the engine hanging: when a run got stuck inside the engine (no error, the log just stops after a model loads), pressing Stop or starting again only piled more jobs behind the stuck one (the log showed a dozen "got prompt" lines and nothing running). **Stop now empties the whole queue**, and if the stuck job does not leave within 15 seconds the engine this program started is stopped, so the next press starts a fresh engine on its own.

## 1.0.137

- Video Editor, "Choose the new season": a **Change** slider-style retry. After you look at the choices, **Try again, stronger** repaints with a higher change, with no need to redo the settings.
- New season presets: **heavy snow, rain, night** (short plain instructions the model follows).
- New optional **keep exact** mask: paint what must stay pixel for pixel (the building) and the new season is painted around it.
- After a restyle, a **fidelity check** tells you in plain words whether the layout of the building held (edge match to the original).
- Video Timeline: **Anchor** choice, including a last-frame anchor (the next piece starts from the last frame only).
- New **Finish: AI picture model** (1080p / 4K): enlarges the clip with an ESRGAN-type model in small pieces (16 frames at a time to keep memory low), then puts the sound back. It uses the Real-ESRGAN x4plus model (about 67 MB), fetched once through the same file helper as the other models. If the model cannot run, the smooth upscaler is used and you are told.
- New **Upscaler: 3D / 2D** choice for the fast draft and the Timeline dual stage. 2D is the newer H3 latent upscaler by the same author (any size 1.1x to 4x, sharper). Its node comes inside the program (the bundled pack) and is added to the engine the first time, with one engine restart.

## 1.0.136

- Video Editor, "Choose the new season": every picture (your original and the new ones) now has a **Full size** button under it. It opens the picture at its real size in a viewer with **Fit to window / 100%**, and the **left and right keys** (or the Previous / Next buttons) flip between your original and the new pictures in the same place, so you can compare details.

## 1.0.135

- Video Editor, restyle from a frame: the FLUX Klein picture for "heavy snow" still came out exactly like the original. Starting from the picture and pointing the same picture at the model as a reference made it copy the picture. The **Change** setting now works like this: **strong** runs the model's own edit (nothing but the reference, the prompt wins; use this for snow, rain or night), **medium** starts from your picture and repaints 85%, **light** 65%. The instruction sent to the model is also shorter and plainer (long lists of rules made the model change nothing).

## 1.0.134

- Video Editor, restyle from a frame: a request like heavy snow gave pictures identical to the original, because the instruction told the picture model to change nothing but recolour. The instruction now asks for the change to be strong and visible on the ground, roofs, pergola, walls, plants, trees, sky and light, while the camera, framing and every building, tree and person stay in place. How much FLUX Klein repaints (Change setting): light 55%, medium 72%, strong 88%.

## 1.0.133

- Video Editor, restyle from a frame: **FLUX Klein no longer redraws the whole picture.** It now starts from your own frame and repaints only part of it, so every tree, window and wall stays where it is and only the season, light and colours change. How much it repaints follows the **Change** setting: light 45%, medium 60% (default), strong 80%.
- New first choice **Choice: 1 from FLUX Klein** (now the default for new cards): one picture instead of four. The four-picture and Seedream choices are still in the list. Cards saved before keep what they had.

## 1.0.132

- **The obvpm Timeline for MiniMax H3, as a copy inside the program.** The seven node packs it needs (comfyui-obvpm-timeline, comfyui-obvpm, KJNodes, the H3 latent upscaler, the H3 Turbo loader, Spectrum, rgthree) and your six workflow files now come with the installer, so nothing is downloaded. The Video Timeline card has a new button, **Open the full obvpm Timeline (the workflow itself, browser)**: it copies them into the engine's custom_nodes folder and workflow list (only what is missing or newer), restarts the engine when needed, and opens ComfyUI in your browser, where you press W and open `...-012-pro`. It runs the real workflow with its own timeline editor, pins, context windows, saved latents, seed hunt, turbo and Spectrum.
- The packs keep their own licences (GPL-3.0, MIT, Apache-2.0) and are copied unchanged; see `obvpm_pack/README.txt`. The program's own simple Timeline card stays for quick jobs.
- Needs your MiniMax H3 models (`minimax_h3_ref2va_pruned_int8_convrot`, the text encoder, the VAE, the taeh3 preview file and the latent upscaler) in the engine's model folders.

## 1.0.131

- Video Timeline card: **Quality: dual stage** now works like the obvpm Timeline workflow's "dual stage": the first half of the sampling steps run at half the size (composition and motion), the H3 latent upscaler enlarges the result inside the model, and the second half of the steps finish it at full size, carrying on from the enlarged latent with no new noise. Your anchored clips and pins are set again at the full size for the second half. No step is wasted, and it follows whatever steps and scheduler the model uses (8 steps with a turbo LoRA, about 20 without).

## 1.0.130

- Video Timeline card: **Finish** (1080p or 4K, smooth or RTX through Visual Enhancer) and **Flicker** (calm soft or strong) are now on the card too, applied to the finished video after it is joined.

## 1.0.129

- Video Timeline card: **LoRAs and steps**, the same as the Video Generator. **+ Add LoRA** (up to 6, each with a strength), **Find my LoRAs...** and a **Steps** box (auto by default). A newly picked MiniMax H3 model brings its suggested LoRAs (the speed LoRA) onto the card, ready to change. They are added for this card only, not inside the model, and are saved with the card.

## 1.0.128

- Video Timeline card can now **make video from references**, like the obvpm workflow:
  - New action **Generate**: a new clip from your prompt plus references, with the shape (16:9, 9:16, 1:1, 4:3, 3:4, 21:9) and size you choose. The result is added to the row.
  - Up to **9 reference pictures** (connect picture cards), up to **3 reference videos** (mark a clip with the **Ref** button; its look, motion and sound guide the footage, and it is not part of the finished video) and up to **3 audio references** (connect audio cards). In the prompt, call them @picturename, @ref1, @ref2, @audioname.
  - The references go into every action, so Extend, Bridge, Loop and Prepend keep the same people and look.
  - Works with any MiniMax H3 reference model you pick in the model list.

## 1.0.127

- **Video Timeline card, built in (nothing extra to download).** Put clips in a row, then:
  - **Extend, Bridge, Loop, Prepend** make new footage that joins your clips with no visible cut (MiniMax H3 clip anchors, dissolve over shared frames, sound crossfaded). **Join only** puts the clips together.
  - **Trim** and **Split** edit a clip in the row.
  - **Chain** (Extend): keeps going, each piece starting from the end of the one before, for a long take.
  - **Pins**: pictures that must appear at a chosen second inside the new footage.
  - **Takes**: makes 2 to 4 versions with different seeds; **Next take** swaps one in.
  - **Seed hunt**: set Takes to 4 and Quality to draft, press Next take until one looks right, then choose action **Remake** to make that exact take (same seed, same anchors, same pins) again at full quality.
  - **Presets**: save and load length, size, quality, takes and chain under a name.
  - **Quality: draft + latent upscale**: the new footage is made at half size and enlarged inside the model (about 3x faster), then refined at full size with your clip frames anchored again.
- Not copied from the obvpm workflow (they need its own add-ons): saved per-clip latents, context windows, its context-window scheduler and its browser timeline editor.

## 1.0.126

- Video Editor (this computer): new setting **Flicker** (leave as made / calm soft / calm strong). It smooths leaves, grass and other fine detail that crawl or flicker from frame to frame, by smoothing over time and not across the picture, so sharpness stays. It runs before the Finish enlargement. Try soft first; strong can leave a faint trail behind fast movement.

## 1.0.125

- Video Editor (restyle from an approved frame, this computer): new setting **Pieces**. "Automatic" is as before (pieces of about 6.6 s, dissolved together). "None, the whole clip in one go" makes the clip in one pass with no joins at all, so nothing can shift or shimmer where pieces meet. It needs enough memory for the whole clip: try 480p or the fast draft first, and go back to automatic if the card runs out of memory.

## 1.0.124

- New card: **Video Timeline**. Put clips in a row, then make new footage that joins them without a visible cut, all in one place:
  - **Extend**: the picked clip carries on in a new scene you describe (about 3, 5 or 7 s).
  - **Bridge**: new footage that leads from the picked clip into the next one (about 2, 3.5 or 6 s).
  - **Loop**: new footage that leads the last clip back into the first, so the finished video repeats without a cut.
  - **Join only**: the clips one after the other.
  After every step the whole row is exported as one video (with the sound crossfaded), and you can keep extending or bridging.
- How the joins work: MiniMax H3's own clip anchors. The last 22 frames of the clip before are anchored at the start of the new footage (and for a bridge the first 22 frames of the clip after at its end), so the new footage begins and ends inside frames that already exist and the two are dissolved over those shared frames. No extra ComfyUI add-ons are needed.
- This is a first version inspired by the obvpm Timeline workflow. It does not save or reuse the model's internal latents the way that workflow does, so joins are made from pictures, not latents; there is also no trimming, splitting or one-pass upscale yet. Use the Finish setting on the Video Editor (or the Video Upscaler card) to enlarge the result.

## 1.0.123

- Long clips (10 to 15 s) now dissolve from one part into the next instead of cutting. The parts share 12 frames (half a second): the next part starts 12 frames before the earlier one ends, from the picture at that point, and the two are cross-dissolved over those frames. This hides the small shift in vines and detail as well as the light step that 1.0.122 fixes. Tested the join on stand-ins: 243 frames in, 243 out, a smooth ramp over the 12 frames. Each later part is made 12 frames longer, a few seconds more per part.

## 1.0.122

- Fixed the jump in the middle of long clips. Where the parts of a 10 to 15 s clip meet, the new part was drawn again and came out a little darker and shifted in colour (on your 10 s clip: a step of about 6.5 brightness levels in one frame, twice the normal frame-to-frame change). The first picture of each later part is now matched to the last picture of the part before it (light and colour per channel), and the correction fades out over one second. On your clip the step drops from 7.2 to 4.2, which is about normal movement between two frames.

## 1.0.121

- Fast Restyle is now called a draft, and it refines more gently: checked frame by frame against the original, a fast 10 s clip lost the two people, the pool and some plants, while the normal mode keeps them. The refine now starts lower (2 steps instead of 3) so less is redrawn. Use "Speed: normal" for the closest copy of your clip and fast for quick looks. Fast took about 2.5 minutes for the 10 s clip in two parts.

## 1.0.120

- Fixed: every MiniMax job stopping after about 20 seconds with "'NoneType' object has no attribute 'show_progress_bar'". An old live-preview file (taeh3.safetensors) that the current engine cannot read crashed the first step. The program now turns that file off by itself (renames it to .disabled; the preview then uses plain colours), says so, and the next press works. It also no longer downloads the file again once it has been turned off.

## 1.0.119

- Fast mode for Restyle (new "Speed" setting on the Video Editor card, off by default): MiniMax makes the clip at exactly half the size, enlarges it inside its own latent space with the H3 latent upscaler, then refines it at full size with your approved frame anchored again. About a quarter of the work of making it at full size. The upscaler (about 0.7 GB) downloads the first time you use it.
- The upscaler used is LBH-123's 3D model, the one its author rates highest at exactly 2x, so fast mode always enlarges by exactly 2x (the final size sits on a grid of 64 for this).
- The "Finish" setting (1.0.118) can then take the clip to 1080p or 4K.

## 1.0.118

- Finish at 4K: the Video Editor card has a new "Finish" setting (as made, 1080p, 4K, smooth or RTX). Make the clip small and fast (480p or 720p), then enlarge it at the end in seconds instead of making the clip itself at high resolution. The Video Upscaler card gets the same RTX choice.
- RTX Super Resolution uses Visual Enhancer (github.com/Merserk/dlss5-visual-enhancer), which you download yourself; it is not bundled. Press "Find Visual Enhancer..." on the Video Upscaler card once to point at VE_CLI.exe (the app also looks in Desktop, Downloads and Documents). It needs an NVIDIA RTX card.
- If Visual Enhancer is missing, fails, or your driver is too old, the clip is still finished with the built-in smooth upscaler and the card says so.
- The final size is always exact (even width and height), and your original sound is kept.

## 1.0.117

- Long clips (10 to 15 s) in Restyle: the clip is now made in pieces of about 6.6 s. Each piece starts from the last picture of the one before (so the new season carries on without drifting back), follows its own part of your clip's edges, and the pieces are joined into one clip with your original sound. Before, a 10 s clip at 720p was one huge job that did not finish in 19 minutes (too much for the graphics card's memory). The card shows "Part 2 of 3" while it works, and the time estimate counts the parts.

## 1.0.116

- Restyle clip made from an approved frame: the frame is now used only as the anchored first frame, no longer ALSO as a large reference picture (a 2656x1472 Seedream frame was being fed to the model as an extra reference, which made that run about 4 times slower than the others: 397 s against 105 s for the same 6.6 s clip at 720p).
- The Video Editor card now shows a time estimate for the clip before you run it (for example "about 6 min for 10 s at 720p, from your last run"), worked out from your own previous runs of the same kind, with a hint to try 480p first when it would take more than 10 minutes. It learns from every run.

## 1.0.115

- Restyle mode: a Season presets menu (late autumn, winter with heavy snow, winter dry and cold, spring, summer, golden hour, night). Pick one and the prompt is filled with a tested description for that season; edit it afterwards if you like.

## 1.0.114

- Restyle season preview now gives you choices: 4 variations from FLUX Klein (free, on this computer), 2 from Seedream 5.5 (cloud), or 2 + 2 side by side. They open in one window next to your original frame; click the one that kept your layout and has the look you want. If one variation fails the others still show.
- A step line on the card (1 Preview > 2 Approved > 3 Make the clip) and a small thumbnail of the approved frame, so you always see which look the clip will use.

## 1.0.113

- Restyle season preview: the instruction to the picture model is now a strict edit (do not add, remove or move anything; no new trees, buildings or objects, also in the distance; only recolour what is already there). FLUX Klein was inventing extra trees in the background.
- New menu next to the preview button: preview with FLUX Klein on this computer (free) or with Seedream 5.5 in the cloud (needs your Comfy API key, a few cents per picture). Seedream follows "change only this" instructions more closely. Either way, the approved frame drives the clip as before.

## 1.0.112

- Restyle with an approved preview frame: the clip is now built FROM that frame. The preview becomes the first frame of the MiniMax video (anchored in the model), and the clip's own edges carry its layout and camera motion through the rest. Before, the preview was only a loose reference next to your original (green) footage, so the clip stayed summery even when the preview was a perfect snow scene. In this mode the building is no longer pasted back from the original, so the house keeps the snow too.

## 1.0.111

- Video Editor, Restyle: new button "Preview the new season on one frame...". It changes the season on the first frame only (about 20 s) with your picture-edit model (FLUX Klein from picture), which keeps the layout far better than a video model, and shows it in a window. Press "Use this for the whole clip" and the clip is then made to match that frame (it leads the reference pictures, with your footage, the edges and the kept building as before). Discard it to try another prompt. The preview is saved in your pictures folder and remembered on the card.

## 1.0.110

- Restyle: SAM 3 now tracks up to 12 objects (was 4) and the default keep list is building, wall, person, child, table, chair, pool, so the people, the patio furniture and the pool stay as filmed. Before, the boy and the table and chairs were replaced.

## 1.0.109

- Restyle mode holds the whole scene, not just the main house: every line of your clip (side wings, curved walls, roofs, plants) now steers MiniMax as well, so structures are no longer moved, removed or invented. The kept area defaults to building, wall and person, so people stay as filmed too. Before, only the main block was kept, and the left wing, curved wall and the boy were replaced.

## 1.0.108

- Restyle mode now holds the building: SAM 3 finds it (or whatever you type in the box), MiniMax is told to keep it, and the original building is pasted back pixel for pixel over the restyled scene. The garden, trees, sky and distance get the new season. The Change menu is gentler (light 0.35, medium 0.5, strong 0.65). Before, the whole house could be redrawn (new roof, windows, chimneys).
- Video Editor: up to four reference pictures (as in SwitchX). In Restyle mode, connect pictures that show the look you want (a winter garden, dead leaves) and they are used as the reference for the new season; the program tells MiniMax to keep the layout, camera and objects and take only the season, weather and light from the pictures. Your own words are added after that.

## 1.0.107

- New Video Editor mode on this computer: "Restyle: change the environment, keep the layout (snow, rain, night)". MiniMax H3 now starts from your own footage and redraws only part of it, instead of starting from blank noise, so the layout, plants, colours and motion carry over and the prompt (snow on the garden and trees, rain, night) is painted into them. No mask needed. Choose how much changes with the Change light / medium / strong menu. The clip's sound is kept.

## 1.0.106

- Video Editor: the kept area is pasted back a few pixels smaller and with a soft edge. Before, a bright outline of the old sky showed around the roof and edges, and the join looked cut out.

## 1.0.105

- Video Editor, No-mask mode on this computer: with the subject box empty, only the sky (and the light) is redrawn now, and the building, trees, garden and ground stay exactly as filmed. Before, only the building was protected, so the garden and trees were repainted too. Type names in the box (e.g. building, trees) to keep just those and redraw the rest.
- The kept area is now pasted back from your original clip, pixel for pixel, with a hair of overlap so no halo shows. Applies to No-mask, Keep-what-I-paint and Change-only-what-I-paint. Whole frame still redraws everything on purpose.

## 1.0.104

- Fixed: the Video Editor showed and saved your original clip as the result, so the edit looked like it did nothing. ComfyUI lists the clip you send in alongside the finished video, and the program picked the wrong one. It now takes only the finished video. This also affects the LTX matte, which would have returned the original clip too.

## 1.0.103

- Video Editor: every result opens in a before / after view on the card. Your original is on the left, the edit on the right, with a divider you drag across the picture and a thin bar at the bottom to scrub through the clip. Both play together. The Before / after button turns it on or off, and the play button pauses it.
- Video Editor: the first mode is now called "No mask: keep the subject exactly, change the environment". Type what to keep (default: building, person), say "winter" in the prompt, and everything else stays as filmed.

## 1.0.102

- Video Editor: Whole frame keeps more of the clip's structure (denser edge guide), so facades, windows and roofs hold their shape better when the weather or light changes.
- Video Editor: Auto with an empty subject box now keeps "building, person" (it was just "person"), which suits architectural clips. Type your own subject to change it.

## 1.0.101

- Video Editor: real progress while it edits. The card shows "step 3 of 8, about 2:10 left" with a bar, read live from ComfyUI, instead of only a clock.

## 1.0.100

- Video Editor on this computer: "Whole frame: redraw everything (relight, restyle)" now works with MiniMax H3. The clip's edges steer a full redraw, so the motion and layout stay while the look changes (sunny to snowy, day to night). It needs only the mask-edit patch (2.3 GB, downloads by itself once), not SAM 3.

## 1.0.99

- Video Editor: while it works, the card shows what it is doing in a big box over the picture: the step, a progress bar with the percentage for model downloads, and the time so far. You no longer have to find the small status line.

## 1.0.98

- Video Editor (this computer) is much faster. SAM 3 now tracks on a small copy of the clip and checks for the subject every 6 frames instead of every frame, then scales the mask back up. New size choices 540p and 480p (draft): about 2.5x quicker than 720p at 480p, so try a draft first and then the full size.

## 1.0.97

- Video Editor: choose which MiniMax H3 model edits the clip on this computer (the list shows the reference models you have installed; Automatic uses the first one).
- Video Editor: the card now shows what a run costs. Free on this computer; for SwitchX the estimate from the Comfy price list (30.17 credits per 30 frames at 720p, 90.52 at 1080p), and what the run really used afterwards.

## 1.0.96

- Video Editor (this computer), Auto mode: new "Matte from" choice. SAM 3 (fast, hard edge) or LTX Alpha Gen from Lightricks (soft edges on hair, glass and motion blur). Alpha Gen runs with ComfyUI's own LTX nodes, no extra node pack, in pieces of about 5 s at reduced size so it fits a 24 GB card. First use downloads about 40 GB (the LTX-2.5 distilled model, its text encoder and VAEs, and the Alpha Gen LoRA, which needs your Hugging Face sign-in and the LTX licence).

## 1.0.95

- Fixed: adding the Video Editor card to the workspace crashed the program as soon as you clicked it. The card now takes clicks, double-clicks, dragging and click-to-play safely.
- Auto mode on this computer uses SAM 3 (built into ComfyUI) to find and follow the subject, no LTX needed.

## 1.0.94
- Video generator cards: the prompt box can be made taller (drag the bar under it, double-click resets) and its text bigger or smaller (A- / A+, or Ctrl + mouse wheel in the box). Before, a video card forgot its box height when you reopened the project; now it is saved, along with the text size.
- Video cards (generator and editor) have a mute button and a volume slider under the options. They change what you hear when you play the clip in the card; the video file itself keeps its sound.
- Draw on a picture: right-click a picture card > "Draw on this picture...". Pen, highlighter, arrow, box and text note, in 8 colours (or any other), with size, undo and clear. The marked-up picture replaces the card's picture, and models connected after it are told to follow the marks (not to draw them). "Remove my drawing" brings the original back.
- New Video Editor card (like Beeble SwitchX): connect a video, write what the setting should become (sunny to rainy, day to snowy, new background) and press Edit video. A connected picture is used as a look to copy. Two engines. (1) MiniMax H3 on this computer, free: ComfyUI's own H3 mask-edit nodes (Fun ControlNet) keep the clip wherever the mask says keep and rebuild the rest from your prompt; the clip's own sound is kept. Needs the "MiniMax H3 - reference to video" model; the 2.3 GB mask-edit file downloads by itself. Modes: Keep what I paint, or Change only what I paint (paint the mask on the first frame; it is the same on every frame, so it suits a steady camera), or Auto: type the subject to keep (default "person") and SAM 3, which is built into ComfyUI (1.6 GB, downloads by itself), finds it and follows it through the clip; or connect a second video that is a matte (white = keep). 5 to 15 s clips, 720p or 1080p. Untested on a real run. (2) Beeble SwitchX through the Comfy cloud (credits): Auto finds and tracks the main subject by itself. Beeble's site confirms white = keep. Limits: 240 frames, 720p or 1080p.

## 1.0.93
- Gallery: right-click a picture for Edit in the Render tab, Show in Windows, Move to folder and Delete. Pick several with Ctrl or Shift click (or Select all / Ctrl+A) and press Delete or right-click. Deleting sends pictures to the Windows Recycle Bin, after asking.
- Gallery folders: New folder, rename, open, and a back button. Drag pictures onto a folder to put them in it (or drop them on the back button to take them out), or use Move to folder. Folders are real folders inside Pictures\MOT Studio Render. The gallery now shows all pictures of a folder (newest 400), not only the last 60.
- Edit from the gallery: double-click a picture (or right-click > Edit in the Render tab). It opens in the Render tab with the red mask brush ready: paint the part to change, write what it should become, press Generate. Only the painted part changes: models that have no mask input of their own (FLUX, MOSS, Z-Image, Qwen...) redraw the picture, and the program then blends the new picture back over your original only where you painted, with a soft edge, so the rest stays exactly as it was.
- Detail pass: tick "Detail 2x" on the generator card (or "Detail pass" in the Render tab) for local picture models. The first result is enlarged 2x and the same model redraws it lightly (denoise 0.35) to add fine texture. Untested on a real render: if the second pass changes the picture too much or looks soft, tell me and I will tune the strength. If it fails, the first picture is kept.
- New local model for editing pictures: Qwen-Image-Edit 2511 (fp8 and int8, Apache 2.0, about 30 GB). Takes your picture as the reference, with Steps / CFG / Low-Medium-High on the card and a prompt style of its own. Heavy: on a 24 GB card it shows a tight (!) mark and runs slower.
- Local image models in the Render tab now work at about 1 megapixel in the picture's own shape (before, a big screenshot was sent at its full size).

## 1.0.92
- The whole FLUX 3 Image Klein family is on the Models page: fast (distilled) and Base, each in INT8, bf16 and NVFP4. All take your picture as the reference and share one text encoder and VAE, so only the model file is extra.
- Green check marks on the model list: a green tick means the model fits your graphics card, "!" is tight, a red cross does not fit (for example NVFP4 needs an RTX 50-series card). Hover for the reason. With two cards, one model still runs on one card; the second takes the text encoder and VAE.
- Steps, CFG and quality presets on the generator card: when you pick a FLUX 3 from-picture model, Low / Medium / High presets plus Steps and CFG boxes appear next to the "Write prompt" tick. Changing a box yourself switches the preset to Custom. Your choice is saved with the card.
- "Write prompt for model" tick is now called "Write prompt" (same function) to make room.

## 1.0.91
- Gated models (FLUX 3 Image Klein) are now easy to download: when a model's maker asks for the licence to be accepted, the program shows a short three-step window (open licence page, open token page, paste the token), checks it, tells you in plain words what is still missing, and remembers the token (encrypted) so it is a one-time job.

## 1.0.90
- FLUX 3 Image Klein (INT8) on the Models page: a local model that takes your ArchiCAD picture as the reference and makes a realistic photograph of it (8 GB card, about 11 GB download). It is a gated model, so the program walks you through a one-time free Hugging Face sign-in: a button opens the licence page, a second opens the token page, you paste the token once and it is checked and saved encrypted. Nothing to type in a command window. The writing assistant has a prompt style for it.
- New one-click local image models on the Models page: FLUX.2 klein 4B (4 steps), Z-Image-Turbo (bf16 and int8) and Qwen-Image 2512 (fp8). All Apache 2.0, commercial use allowed. They use the same ratio, size and seed controls as MOSS Image, and the writing assistant knows their prompt styles. FLUX.2 klein also comes as a "from your picture" version that uses your connected screenshot as the reference (MOSS Image, Z-Image-Turbo and Qwen-Image 2512 are text only: they cannot read a picture). Z-Image and FLUX.2 klein share one text encoder, so it is only downloaded once.

## 1.0.89
- The prompt box can be made taller: drag the small handle under it (double-click resets). The card grows with it and remembers the height.
- "Write prompt for model": with a local image model, your short idea (typed, spoken or from a connected text or LLM node) is rewritten by the writing assistant into the form that model understands best (MOSS, FLUX, Qwen-Image, Z-Image, SDXL/SD 3.5 each have their own style). Your own text stays in the box; the prompt used is shown when you hover the prompt box. Untick to send your text as it is.

## 1.0.88
- Image Generator cards with a local (offline) model now have a shape list (Auto, 1:1, 4:3, 3:4, 3:2, 2:3, 16:9, 9:16, 21:9), a size list (0.5K, 1K, 2K, 4K) and a Seed box. Empty seed = random, and the seed used is shown as a hint after a run so you can repeat a picture. With a set seed, a batch counts up by one for each picture. Models that take their size from your screenshot (like the SDXL one) show only the seed.

## 1.0.87
- Before a model is downloaded, the program looks on all your drives for ComfyUI models folders and for the files the model needs (text encoder, VAE, LoRAs). Anything it finds, for example in ComfyUI on your second drive, is used from there and not downloaded again. New users with nothing on disk get everything downloaded as before.

## 1.0.86
- New in Get a model: MOSS Image (int8 and bf16), a text-to-picture model that is best at text and layout. Apache 2.0, commercial use allowed. The text encoder and VAE come along and the workflow is written for you. Needs a ComfyUI newer than v0.41.3. It cannot start from a screenshot.

## 1.0.85
- Models page shows your graphics card and what it suits.
- Cards under 10 GB of video memory start the built-in engine with --lowvram, so big jobs slow down instead of crashing.
- Clear low-memory warnings before big video resolutions on small cards.

## 1.0.84
- Administrator panel: a private note per person, and an "Expires" date (30 days / 90 days / 1 year / never). When the date passes the person sees "Your access has expired" and the panel shows EXPIRED.
- Cards: small gold corner marks, a gold line above the title, and light dashes that flow along the wires into a card while it is running.

## 1.0.83
- Workspace ground is a few shades lighter with a soft warm glow at the top, darker corners, and a grid with a gold dot every 5th point. Cards now have a soft shadow, and a selected card gets a gold halo.

## 1.0.82
- Fix: the Admin button (and panel) did not show up for the administrator.

## 1.0.81
- New Administrator panel (only for the administrator): counters for Waiting / Approved / Blocked, search, filter tabs, a card per person with when they asked and when they were last seen, Approve / Deny / Revoke buttons, refreshes by itself. The header button shows how many people are waiting, and the panel opens by itself at start when someone is.

## 1.0.80
- Run two copies at the same time with different accounts: start the second one with `--profile test` (its own sign-in, settings and workspace; the window title shows [test]).

## 1.0.79
- "Sign out" button in the header: signs out and reopens the program at the sign-in screen.

## 1.0.78
- "Users" button in the header (only the administrator sees it): lists everyone who asked for access, with Approve / Revoke / Deny per person.

## 1.0.77
- Nicer hover on the card buttons: a soft gold spotlight follows the mouse across the button, the edge lights up and it fades in and out. Generate glows bright gold and sinks when pressed.
- Sign-in with admin approval. Same accounts as the MCP Practice Suite (one email and password). A new person creates an account and the administrator gets an email with Approve / Deny links; until then they see a waiting screen that opens the program by itself once approved. Signed-in PCs go straight in and work offline for 14 days.

## 1.0.76
- Buttons and boxes on the Workspace cards light up under the mouse again, safely this time: a gold edge with a warm fill (the gold Generate button turns light gold), and they sink a little when pressed. Dropdowns, number boxes and the prompt field get a gold edge too.

## 1.0.75
- Really fixed the buttons on Workspace cards (Generate, Mic, the prompt builder...) vanishing or jumping when the mouse comes over them: the soft glow every button gets on mouse-over does not work inside the canvas, so buttons on the cards no longer get it. Everywhere else the glow stays, now in gold instead of red.

## 1.0.74
- Fixed buttons on the cards (Generate, Mic, the prompt builder and others) vanishing or jumping to another spot on the canvas when the mouse moves over them. This happened on scaled Windows screens; the cards no longer repaint single buttons on mouse-over (a button still lights up while pressed, and tooltips still show).

## 1.0.73
- Every generator card (video, picture, upscale, assistant...) shows a time tab at the top, next to the cost: while it works "2 min 15 s so far", counting every second, and afterwards "took 2 min 15 s" for the result on show. Each result in the history keeps its own time, also after closing the program.

## 1.0.72
- Videos play inside the card on every computer: when Qt's media part is missing or cannot play a file, the program's own player (ffmpeg, with sound) takes over instead of the computer's player. Click to play / pause, click the gold line to jump.
- Fixed the Video Generator panel spilling past the card and flickering (the Generate and Mic buttons jumping away) when model or LoRA names are long: long names are cut with ... (hover for the full name), the open list shows them in full.
- The card grows taller when LoRAs are added, so the picture keeps its size.

## 1.0.71
- The Video Generator says what the engine is doing while a clip is made on this computer: loading the video model, loading the text encoder, reading the prompt and references, making the clip (step x of y), refining at full size, turning it into frames, making the sound, saving. The time shows as minutes:seconds.
- The engine writes what it does to MOT_Studio_Render\engine.log, so a slow or failed run can be checked.

## 1.0.70
- Videos play inside the card, with sound: click the picture of a finished clip (cloud models such as Magi 2 or models on this computer) to play it right there; click again to pause, click the gold line at the bottom to jump. Reference video cards play the same way. Right-click > "Open in my video player" still opens the computer's own player.
- Live preview for models on this computer: while a clip is being made the card shows it forming, step by step ("Live preview - step 3 of 8"), up to 720 pixels. MiniMax H3 uses its own small preview decoder (taeh3, 23 MB, downloaded once); other models show a rougher colour preview.
- Full installer (adds the media and live-preview parts).

## 1.0.69
- LightX2V Turbo Fusion is now the speed LoRA for every MiniMax H3 reference model, Singularity included: new downloads get it, and models you already saved (with the older 4-step turbo) now put Turbo Fusion 8-step on the card instead when you choose them. It is downloaded by itself on the first video if it is not there yet (lite build, 0.8 GB; the pruned build for pruned models).

## 1.0.68
- MiniMax H3 Turbo Fusion support, set up by itself:
  - LightX2V Turbo Fusion LoRA (turbo, Pika Flex and Turbo v4 in one LoRA, 4 or 8 steps): now the speed LoRA for "MiniMax H3 reference" downloads and for your own H3 reference models (the lite build matched to pruned or full models). The card reads its step count from the file and uses euler with the right schedule.
  - MiniMax H3 Fused Turbo (MATLOWAI, one 21 GB file with the turbo baked in): new in "Get a video model". No speed LoRA is put on the card; Fast 4 steps, Balanced 6, Best 25, with the sampler its makers use.
  - The Video Generator adjusts to whatever is chosen: a fused turbo model, the Turbo Fusion LoRA, another turbo LoRA, or no speed LoRA.

## 1.0.67
- Models > "Where files are saved": shows where downloaded models, your own LoRA folders and finished pictures and videos are. "Change download folder..." picks a new place (for example another drive) and offers to move the models already downloaded there. "Open download folder" opens it.
- Your existing LoRAs: "Add a LoRA folder..." (on the Models page) or "Find my LoRAs..." (on the Video Generator card) - point at your ComfyUI folder, its models folder or the loras folder. All those LoRAs, sub folders included, then show in every LoRA list on the card, and the engine uses them where they are (nothing is copied).

## 1.0.66
- Downloads run in the background: the program stays fully usable while a model downloads. "Hide (keeps downloading)" or closing the download window only hides it; a gold button at the top shows the progress (percent, speed, time left) and opens the window again. Several downloads wait their turn and run one after another. When a model is ready a message says so and it appears in the Video Generator.
- Closing the program during a download asks first; the download carries on from the same point next time.

## 1.0.65
- New download window: every file on its own line (file, what it is, size, its own progress bar, state), overall progress with GB done, speed in MB/s, time left and the number of connections. Pause, Resume and Cancel; a paused or cancelled download carries on where it stopped, also after closing the program.
- 32, 64 (the new default) or 128 connections, chosen in the download window.
- You choose where the models are saved: "Get a video model" shows "Saving to" with a Change... button (pick a drive with plenty of space). Without a choice they go to MOT_Studio_Render\comfy_models in your user folder. "Open folder" in the download window opens it.

## 1.0.64
- LoRAs live on the Video Generator card, not inside the model: models from "Get a video model" and "My own video model" are saved without any LoRA. On the card (models on this computer) press "+ Add LoRA" for up to 6 LoRAs, each with its own strength and an x to take it off. When you choose a model, its speed LoRA is put on the card for you, ready to change or remove. Your LoRAs are saved with the card.
- Quality follows what is on the card: with a speed LoRA, Fast and Balanced use its few steps (MiniMax H3 8 / 12, Wan and LTX 4 / 8 without guidance); Best leaves speed LoRAs out and keeps your other LoRAs. Older saved models that still have a LoRA inside show it on the card instead.
- For Wan 2.2 14B pairs pick the HIGH file; the LOW file goes on the second model by itself.

## 1.0.63
- "Get a video model" sets up everything for you: pick for example MiniMax H3 Singularity v2, and it downloads the model, the text encoder, both VAEs, the speed LoRA its maker recommends, the H3 latent upscaler (for fast 1080p), and the best extra LoRAs for it, which are ticked already ("Included"). Nothing to search for. More LoRAs that go well with it are listed underneath to tick if you like.
- New in the list: Turbo v4 for MiniMax H3 start frame (larryvrh's turbo LoRA, the community's favourite at 8 steps).

## 1.0.62
- MiniMax H3: sparse attention is back on Fast and Balanced (with the steadier 8 / 12 steps, euler and beta from 1.0.61). Best stays without it. It can still be switched off per model under "My own video model" > Speed-ups.

## 1.0.61
- Less flicker with MiniMax H3: Fast now uses 8 steps (was 4) with the euler sampler and the beta scheduler, the setting the H3 community uses with the turbo LoRA for clean motion; sparse attention is no longer used on H3 (it costs steadiness between frames). Balanced 12 steps, Best 30 steps without the turbo LoRA.

## 1.0.60
- Downloads use up to 32 connections at once (each fetches its own 16 MB pieces), like a download manager: models, text encoders, VAEs, LoRAs, the engine and the voice / writing models. In a test, a 242 MB file took 2.2 s instead of 13.7 s. A stopped or cancelled download carries on where it stopped, also across restarts.

## 1.0.59
- Much faster 1080p with MiniMax H3 (Fast and Balanced): the clip is made at 540p (about a quarter of the work), enlarged inside the model's own latent space with a trained H3 latent upscaler (LBH-123-AI, 3D v1, 0.7 GB, downloads by itself), then 3 short refine steps at full 1080p bring the detail back. The sound passes through unchanged. Best still renders 1080p in full.

## 1.0.58
- Two graphics cards: with two or more NVIDIA cards the program's local video models put the text encoder and the VAEs on the second card, so the first card keeps all its memory for the video model (no swapping, faster, longer clips fit). With guidance above 1 (Best on Wan and LTX) each step is also shared between the cards. Switch it off under Models > Built-in engine.

## 1.0.57
- MiniMax H3 clips up to 15 seconds (5, 6, 8, 10, 12, 15 s), the length the model is trained for (362 frames at 15 s).
- Best quality on Wan and LTX now uses EasyCache: steps whose result hardly changes are reused, about 1.5 to 2 times faster with hardly any visible difference. MiniMax H3 Best keeps every step for full quality.

## 1.0.56
- The Video Generator reads what a model on this computer can take. MiniMax H3 reference to video takes up to 9 pictures, 3 videos (with their own sound) and 3 audio clips: connect them and all of them are sent. Videos are made 24 frames per second and at most 15 seconds, as the model wants. @names in the prompt become the model's own tags (<Picture 1>, <Video 1>, <Audio 1>). The References tooltip shows the numbers.

## 1.0.55
- "Get a video model" now also offers MiniMax H3 (reference to video, start frame) and the MiniMax H3 Singularity v2 community fine-tune, all with sound. As always the text encoder, VAEs and speed LoRA come with the model and everything is set up by itself.
- Below the models: the LoRAs worth having for the chosen model (speed, look, detail, long clips, style), with their size and who made them. Tick the ones you want; they download with the model and appear in the Video Generator's LoRA list. Files you already have are marked.
- Wan 2.2 14B LoRA pairs (HIGH + LOW) are applied correctly: the HIGH file goes on the high-noise model and the LOW file on the low-noise model.

## 1.0.54
- Video Generator, models on this computer: a new row to pick an extra LoRA of your own (any LoRA in your model folders) with its strength, and the number of steps (Auto follows the quality choice). Both are saved with the card.

## 1.0.53
- Quality choice on the Video Generator for models on this computer: Fast (speed LoRA, sparse attention), Balanced (twice the steps, full attention, references at full size), Best (no speed LoRA, full steps and guidance, best detail, several times slower). For MiniMax H3 reference to video, Best also uses the beta scheduler that ComfyUI's H3 template recommends.
- Local video models can now also make 1080p and 10 second clips.

## 1.0.52
- Fixed "Value not in list - lora_name: H3/..." for models, LoRAs, VAEs and text encoders in sub folders. Before a job is sent, every file name is written exactly the way ComfyUI lists it (Windows uses \ in sub folders), and a file that sits in another sub folder is found by its name.

## 1.0.51
- Speed-ups switched on by themselves for local models:
  - The engine starts with fp16 accumulation, Comfy Kitchen INT8 attention (NVIDIA and AMD) and the Comfy Kitchen Triton kernels when Triton is present. If the engine will not start with one of them, it starts again with fewer, so it always runs.
  - The program's own video models (Wan, LTX, MiniMax H3, and your own video models) get sparse attention (sol-attn, needs no special training): much faster on long clips.
  - "My own video model" has a Speed-ups box to switch sparse attention off for one model.
- The int8 / fp8 / nvfp4 model files run on Comfy Kitchen's fast kernels automatically.

## 1.0.50
- MiniMax H3 runs on your own card, including fine-tunes such as Singularity: "My own video model" recognises it and offers two kinds, MiniMax H3 (start frame) and MiniMax H3 (reference to video). The text encoder (Qwen3-VL), video VAE, audio VAE and turbo speed LoRA (4 or 8 steps) are found in your folders or downloaded from Comfy-Org/MiniMax-H3. The video comes with sound made by the model itself. Built from ComfyUI's own MiniMax H3 templates.
- The engine needs a recent ComfyUI for MiniMax H3; the built-in engine is recent. Your own older ComfyUI may need updating.

## 1.0.49
- Reference to video is recognised for more cloud models: MiniMax H3 / Hailuo and other models that name their reference picture, video or audio lists in their own way now get References in the Video Generator. All cloud models are read again once after this update.
- A copy of each cloud model's settings is kept in MOT_Studio_Render\model_settings, so a model that still misses something can be checked.

## 1.0.48
- Models > My models > "My own video model...": pick any base model file (also ones with your own names). The kind is recognised, or you choose it (Wan 2.1, Wan 2.2 5B, Wan 2.2 14B, LTX-Video). Text encoder, VAE, vision encoder, the second 14B model and speed LoRAs are filled in by themselves, and you can change any of them. Add up to three of your own LoRAs with strength, and set steps, guidance and frames per second. Save it under your own name; it appears in the Video Generator. Open it again from "Start from" to change it, or delete it. Missing standard files download by themselves.

## 1.0.47
- Models > My models > "Add my video model...": pick just your video model file (Wan 2.1, Wan 2.2 5B or 14B, LTX-Video). The program recognises which kind it is, finds the text encoder, VAE, vision encoder, the other half of a Wan 2.2 14B pair and the speed LoRAs in your folders, and downloads whatever is missing. It shows per file whether it is in your folder or downloads by itself.

## 1.0.46
- The engine (and your own ComfyUI, when the program starts it) no longer opens a web browser. It runs hidden; everything happens inside the program.

## 1.0.45
- When a local video model runs, the program checks the files its workflow needs (text encoder, VAE, vision encoder, LoRAs) and downloads any that are missing by itself, into your own models folder (for example ComfyUI-Shared\models) or the engine's own folder. Nothing to download by hand.

## 1.0.44
- Built-in engine: Models > Built-in engine > Install the engine (one-time download of about 2 GB). Local image and video models now run on the program's own private engine, with no ComfyUI of your own to install, open or set up. It starts by itself when a local model runs and stops when you close the program. "Get a video model" installs the engine first when it is missing. If you already set a ComfyUI folder yourself, that is still used until you install the engine.

## 1.0.43
- After a video is made with Sound ticked, the program checks the file. If it has no sound track, the status says so and whether the program asked the cloud for sound or the model has no sound setting, so it is clear where it went wrong.

## 1.0.42
- Picture links are now automatic and need no setup. For models that only take pictures as web links (Magi 2 reference to video), the program uploads the full-size picture to your own Comfy cloud account, asks Comfy for the file's temporary link, and gives the model that link. No FTP and no third party. If that is not possible, it falls back to the small shrunk picture. The FTP settings from 1.0.41 are removed.

## 1.0.41
- Picture links: Cloud account > Picture links. Enter an FTP folder on your own web space (server, user, password, folder, and its web address) and press Save and test. For models that only take pictures as web links (Magi 2 reference to video), the program uploads the full-size picture there while the video is made, gives the model the link, and deletes the file straight afterwards. Without it, pictures are shrunk to fit as before.

## 1.0.40
- Magi 2 reference to video: when the cloud says a picture field has a text limit ("maximum string length is 8192"), the program now shrinks the pictures to fit and tries again by itself. This works even when the model list was saved before the limit was known.

## 1.0.39
- Picture-to-video models that only have a start-picture slot (Magi 2 image to video) now get the connected picture as the start picture, even when the mode says References. This fixes "property image is missing".

## 1.0.38
- Magi 2 reference to video is back in the Video Generator. Its picture fields only take very short text, so the program shrinks each reference picture to a small JPEG that fits. The result follows the reference loosely; if the cloud still refuses, the message now says why.

## 1.0.37
- Cloud refusals (422) now say which setting was wrong in plain words ("generate_audio: Extra inputs are not permitted") instead of a long dump. When the cloud says a model does not take a setting (for example Sound on Magi 2), the program leaves it out, tries again by itself, and remembers it for the next run.

## 1.0.36
- Node colours are back, in soft earthy tones that sit with the gold: Image sand, Video sage, Text lavender-grey, Audio dusty blue, Utilities gold. They show in the right-click add-node menu and on the wires and ports.
- The Cloud "ready" button and the balance are gold instead of green.

## 1.0.35
- Full installer for the MOT Studio Render rename (includes everything from 1.0.32 to 1.0.34).

## 1.0.34
- Your own company logos: put a picture named after the company (Google.png, OpenAI.png, Black Forest Labs.png, ByteDance.png...) in the folder MOT_Studio_Render\brand_logos in your user folder, and it replaces the gold letter badge in every model list after a restart.

## 1.0.33
- All icons are now gold to match the MOT logo: home tiles, Workspace menus and tools, and the wire and port colours.
- Every model in the model lists (Image Generator, Video Generator, Render page) has a small gold badge for the company behind it (ByteDance, Google, OpenAI, Black Forest Labs, Kling, Runway, Alibaba, and more; models on this computer get a PC badge). Hover a badge for the company name. These are our own letter badges in the logo's style, not the companies' own logos.

## 1.0.32
- The program is now MOT Studio Render: new name, the MOT logo as program icon, taskbar icon, desktop shortcut, start-up card and installer, and a gold and black look. Your settings, API key, workflows and workspace are carried over automatically on the first start.
- The installer is MOT_Studio_Render_Setup. The GitHub project is now MoutonBU/mot-studio-render.

## 1.0.31
- Models > My models > "Get a video model (one click)": pick Wan 2.2 (5B or 14B), Wan 2.1 1.3B or LTX-Video. The program downloads the model with its text encoder, VAE, vision encoder and speed LoRAs, sets everything up and adds it to the Video Generator. Files you already have in your own folders are not downloaded again. A stopped download carries on where it left off.
- Wan 2.2 14B runs in fast 4-step mode (lightning LoRAs) instead of 20 steps.
- ComfyUI is started with fp16 acceleration on NVIDIA cards (and without it if it will not start).

## 1.0.30
- Live credit balance at the top of the window (credits and dollars left on your Comfy account). It refreshes when the program starts, after every run, and once a minute; click it to refresh. It turns amber under $1.
- Voice: a Mic button on the Image, Video and Mark & Edit generators. Click, speak, click again, and the words are typed into the prompt. Whisper runs inside the program (Low, Medium or High accuracy, 60 MB / 190 MB / 574 MB), downloaded once when you first use it. English and Afrikaans are recognised automatically.
- Writing assistant: Gemma 3 (1B, 4B, 12B) or Qwen3 (1.7B, 4B, 8B) runs on this computer. Say or type a few words and it writes a proper image, video or edit prompt. It is in the prompt builder (star button: "Tell the assistant what you want"), after the Mic (spoken words become a finished prompt), and as a new "Prompt agent" node that feeds the generator after it. Models page > Voice and writing assistant: choose the size and download; the program suggests one for your graphics card.
- The Video Generator now has the prompt builder and Mic too.
- Magi 2 reference to video was refused by the cloud because it only accepts pictures as web links. It is now removed from the list, and any other model that answers the same way is removed automatically the first time it does.

## 1.0.29
Local video models (the ones you keep in ComfyUI) in the Video Generator:
- Models > My models > "Build a video model...": pick the files you already have (diffusion model, text encoder, VAE, CLIP vision or checkpoint) for Wan 2.1, Wan 2.2 (5B, or 14B with high and low noise models) or LTX-Video, and the program makes the workflow for picture to video and text to video. The workflows were checked against a real ComfyUI.
- Those models appear in the Video Generator's model list, under the cloud models. Shape, length and quality (480p / 720p) work as usual, the price shows as free (this computer), and ComfyUI is started for you.
- Any other video workflow you saved from ComfyUI with Save (API format) (HunyuanVideo, Mochi, your own) works the same way when imported: it needs a Save Video node, and can use {{prompt}}, {{image}}, {{seed}}, {{width}}, {{height}}, {{frames}} and {{fps}} in its values.
- Animated pictures (webp, gif) from a workflow are turned into mp4 clips.

## 1.0.28
- Models page: new block "My models". Add the folder where your models already are (your ComfyUI portable folder, or a shared models folder) and the program lists every checkpoint, video and diffusion model, LoRA, VAE and text encoder in it, with sizes and what family it looks like (Wan, LTX, HunyuanVideo, FLUX, SDXL...). Nothing is copied.
- When this program starts ComfyUI it now tells ComfyUI to read those folders too (extra model paths), and it also finds ComfyUI installs that use a "standalone-env" folder.
- "Add my checkpoints as picture models" makes a ready-made screenshot-to-picture model for each checkpoint (they appear as "My model - ..." in the Render page and the Workspace).
- "Import my saved ComfyUI workflows" brings in the workflows saved in your ComfyUI folder that are in API format, and tells you which others need Save (API format) once. Video models need such a workflow each.

## 1.0.27
Ideas taken from VizMaker, built into the Workspace:
- Mark & Edit node: connect a picture, press Mark..., then place pins, arrows or boxes on the objects and type what should happen to each one ("replace with oak", "remove", "darker"). Each mark can have its own reference picture. One run sends the original, a copy with numbered markers and the references to the edit model, and you get the edited picture back.
- ArchiCAD window capture: the eye button now brings ArchiCAD to the front and grabs only its window (not the whole screen). New hotkey Ctrl+Alt+R works from anywhere in Windows, also while ArchiCAD is in front: the picture appears in the Workspace and you hear a beep. If ArchiCAD is not found, the whole screen is used.
- Prompt builder (the star button on the Image Generator and Mark & Edit): choose space, light, weather, style, camera, mood and landscape; ready-made presets (realistic render, time of day, materials, landscape, interior); and a RAL colour list (about 50 common colours) to say "Window frames in RAL 7016".
- Area Upscale node: select a part of a picture and upscale only that part (2x, 4x, 8x).
- Video Frame node: takes the last (or first) frame of a video. Connect it into a Video Generator as the first frame to continue a clip, then join the clips with the Video Combiner.
- New nodes are in the add menu and the Spotlight list with their own icons.

## 1.0.26
- Resize any node: drag the handle (three diagonal lines) at its bottom right corner. Works on every node (generators, video, text, pictures, media). Sizes are saved with the workspace.
- Snap to grid: nodes and sizes snap to the dots of the canvas. Button on the left bar, or press G to switch it off and on.
- Transparent mode in the Image Generator for Seedream 5.5 (and Seedream 5.0 Pro / Flash, GPT Image, and any other cloud model whose schema offers a transparent background). The switch appears only on models that support it, and the picture comes back as a PNG with see-through background.
- Models page: new portal "Find offline models". Search Hugging Face for image and video models (Wan, HunyuanVideo, LTX-Video, MiniMax H3, FLUX, Qwen-Image and more), sort by downloads / trending / likes / newest, see each model's files with their sizes (and whether they fit your graphics card), and download one straight into your ComfyUI models folder with a progress bar.

## 1.0.25
Tested against the live Comfy cloud with your key (quotes only, nothing was generated, no credits used):
- Seedance 2.5 / Flash: a start or end picture no longer sends a ratio (the cloud refused it).
- Kling: quality names fixed (std / pro / 4k) and the sound switch follows each model's own on/off setting.
- Models whose schema demands more fields (for example PixVerse quality) now get them filled in automatically.
- Models that only accept web addresses for pictures (Pika) and a few not served yet are hidden instead of failing.
- Picture models found through your key now offer the sizes and shapes their own schema lists; a shape list that contained "auto" no longer crashes.
- Magi 2: text / image to video are quoted exactly by Comfy (16.88 cr per second); reference to video uses ComfyUI's list (24.14 per second, 724.2 for 30 s).
- Found 357 models on your key: 62 picture and 56 video models usable in the program.

## 1.0.24
- Cloud account: your saved Comfy API key now shows in the key box (as dots) with a Show / Hide button, so you can read and copy it.

## 1.0.23
- Undo / redo in the Workspace: Ctrl+Z and Ctrl+Y (or Ctrl+Shift+Z). Covers adding, deleting, moving, connecting and cutting nodes and text edits. Pictures already made stay on their node.
- Whole-workflow price: the top right shows the total credits of everything the Run button will start (and how many generators have no price yet). Run workflow asks for a yes with that total first.
- Capture screen: a new button (eye) on the left bar, also in the node list. This window steps aside for a second, the screen is grabbed (put ArchiCAD on screen first) and it lands on the canvas as a picture node. Use a Crop node to trim it.

## 1.0.22
- Colours now match the MCP Practice Suite exactly (its dark grey for windows, cards, buttons, inputs and borders), in the program, the workspace, the splash and the icon. The black of 1.0.21 was too dark.

## 1.0.21
- Black theme like the MCP Practice Suite: the whole program, the workspace canvas and cards, the splash screen and its animation, and the program icon (desktop and taskbar) now sit on black instead of dark grey. Pastel green stays as the accent.

## 1.0.20
- Fixed: the Workspace crashed when opened (a new picture-shape setting clashed with a built-in name). 1.0.19 has this fault, use 1.0.20.

## 1.0.19
- Fixed: the buttons and drop-downs of a node could stick out past the edge of the card (long model names pushed them). They now stay inside; the Video Generator card is a little wider.
- Darker workspace so pictures stand out: near-black canvas, slightly lighter cards.
- Image Generator settings like Magnific: shape (Auto, 1:1, 16:9 ...), size (1K, 2K, 4K, as far as the chosen model goes) and a Transparent switch for models that can make a see-through picture (GPT Image). The price quote follows these settings.
- The start-up splash now stays about 3 seconds so its animation finishes.

## 1.0.18
- Add-node list like Magnific: right-click an empty spot on the canvas (or press Space) and a list opens with a coloured icon tile, the node name and its kind (Image, Video, Text, Audio, Utilities). The + menu has the same icons.
- Knife: press Y, drag across connections to cut them, press Y or Esc to put it away.

## 1.0.17
- Prices now follow ComfyUI's own published price list whenever Comfy's quote service cannot price a model: Magi 2 (24.14 credits per second, so 724.2 credits for 30 s, same as ComfyUI shows), Kling 4.0 / 3, Veo 3.1 / Fast / Lite by resolution and sound. The node shows "(ComfyUI price list)"; real credits used are still shown after each run.

## 1.0.16
- Node inputs like Magnific: round ports on the left edge for text (T), pictures, video and audio. Each port takes only its own kind (a wire dropped on the wrong port is refused), a number shows how many wires are connected, and models that do not take videos or sound grey those ports out. Connecting a video, a sound or more than two pictures to the Video Generator switches it to References mode by itself.
- Prices: the quote now sends your real reference videos and sound (the price can depend on their length). When Comfy gives no quote for a model, the node says so and, after the first run, remembers the real credits per second (or per picture) and uses that for the next quotes.
- Update check: the extra look-up for the newest release now counts from the version you are running.

## 1.0.15
- Update check fixed: GitHub's release list can leave out the newest releases for a while, so the program now also asks for the latest release (and the next few version numbers) directly. Before this, a new version could be built and still not offered.

## 1.0.14
- New start-up splash: a node card pops up, the white and green logo pops inside it, a line fills below and the name fades in.

## 1.0.13
- The program now asks the Comfy Router which picture and video models your key can use and adds all of them (Models > Refresh cloud models; it also refreshes by itself in the background after start-up and after you save a key). The request format of each model is read from its own published schema, so new models such as Magi 2 (text, image and reference to video), Kling 4.0, Wan 3.0, HappyHorse, Krea, Luma Uni, Stability and many more appear without a program update. Models whose format cannot be read are left out. Models marked "prompt only" take no pictures here.
- Video lengths now follow the model (up to 30 s for Seedance 2.5, Magi 2 and Kling 4.0; lists show the model's real choices, also 4K where offered).
- Video Generator: a "Sound" switch, and a References mode that sends every connected picture (up to the model's limit, 10 for Magi 2), video and audio file. New nodes "Upload video" and "Upload audio" (or drop a video / sound file on the canvas) feed those references; a Video Generator's own clip can also be a reference.
- Not built: the round per-type input ports of Magnific (all inputs still join at the one port on the left, the type decides how they are used), reference inputs for models whose request is a list of mixed items (for example Kling 4.0 pictures: those models run from the prompt only).

## 1.0.12
- Every cloud node now shows its price in the title bar before you run it ("est. 105.50 cr | $0.50", asked from the Comfy Router for exactly the settings on the node, x N for several clips or pictures), and what the run really used afterwards ("used ..."). A running total for the session sits top right of the Workspace. Local steps (combine, upscale video, crop, adjust) say Free. Prices of image generations made from the main window are counted too.
- Many more cloud models. Pictures: Seedream 5.5 / 5.0 Pro / 4.5, FLUX.2 Pro and Max, GPT Image 2, Nano Banana Pro and Gemini 3.1 Flash Image, Grok Imagine Image, Ideogram v3, Recraft v3. Video: Seedance 2.5 / 2.5 Flash / 2.0 / 2.0 Fast / 2.0 Mini / 1.0 Pro / Pro Fast / Lite, Kling 3.0 and 2.6, Veo 3.1 / Fast / Lite, Wan 2.7 and 2.6, Grok Imagine Video (1.0 and 1.5), LTX 2.5 Fast and Pro, PixVerse V6, Pika 2.5, Runway Gen-4 Turbo. The Video Generator shows only the ratios, lengths and qualities the chosen model really offers.
- Not built: Kling 4.0 / 3.0 Turbo, Luma Ray, MiniMax Hailuo (not reachable with a key yet). The new models follow the Router's published request format but were not run with a live key here: if one answers with an error, send me the message.

## 1.0.11
- Workspace gets the Magnific video nodes: Video Generator (Seedance 2.5 / 2.0 / 2.0 Fast / 1.0 Pro / 1.0 Lite through your Comfy key; prompt with @pictures, start frame, start + end frame or reference pictures, ratio, 4-10 s, 480p-1080p, up to 10 clips per run; a video port in green), Video Combiner (clips in an order you set, joined on this computer) and Video Upscaler (on this computer: 720p to 4K, sharpen, 60 fps boost). Double-click plays a video; right-click, "Use the last frame as a picture node", chains clips.
- And the Magnific picture nodes: Crop (shapes, rotation), Adjust (8 sliders with live preview), Expand image (AI fills the new area), Remove Background (transparent cut-out, solid colour or AI replacement), Variations (grid of alternatives, split into pictures).
- Not built: Topaz and Magnific video upscale engines and Video Audio Mix (no Comfy key route), sound toggle, reference video / audio inputs, Image to SVG / 3D.

## 1.0.10
- Workspace gets the node types from Magnific Spaces: Image Upscaler (cloud, 2x to 8x), Camera Angles, Assistant (writes or describes), Sticky note. Typed ports (image purple, text blue). Run workflow, run from a node, Stop. Number of generations per run. Drag a wire onto empty canvas to search nodes that fit. Open preview, download, reset.

## 1.0.9
- Workspace works more like Magnific Spaces: Space opens a node search (Spotlight); Text nodes and List nodes (one prompt per line = one picture per line, run as a batch) feed generators; every result stays in the generator (arrows on the picture); Duplicate (Ctrl+D). Pan with the middle mouse button or the hand tool.

## 1.0.8
- Fixed: Space (and Backspace, Delete, paste) now work when typing in a generator prompt. Rounded corners on the generator panel.

## 1.0.7
- Clear message when the prompt is empty, and the full cloud error text is shown (hover or select it).

## 1.0.6
- Cloud models (Seedream 5.5) now run straight from your Comfy API key. No ComfyUI needed. Up to 10 reference pictures. The ComfyUI folder settings moved to Models, under local models.

## 1.0.5
- Fixed the ghost trails around generator nodes in the Workspace.

## 1.0.4
- New look: grey surfaces with a pastel green accent. New green logo, program icon and installer art.

## 1.0.3
- New Workspace: a node canvas. Add pictures and generators, wire pictures into a generator, use @name in the prompt, chain generators. Saved automatically.

## 1.0.2
- Faster: the window no longer waits on ComfyUI or the graphics card check, the gallery loads small thumbnails only, drawing on large screenshots is smooth.

## 1.0.1 (first installer)
- Full installer build.

## 1.0.0
- First version. Open or paste an ArchiCAD screenshot, mark it up (mask brush, pen, arrow, box, notes) and turn it into a picture with ComfyUI.
- Local models (on your graphics card) and cloud models (Seedream 5.5 through your Comfy API key).
- Same look, logo, installer and update system as the MCP Practice Suite.
