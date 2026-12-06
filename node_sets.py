"""The things SAM 3 outlines in the finished view, as a choice of SET: garden plants (trees, shrubs, planters, lawn) or interior (furniture, lights, curtains, rugs, cabinets, art).

Match Angle, the check against the plan and the fixes all ask this module what a "plant" is, so one set of rules serves both. `_SET["name"]` is the set in use (set from the card's drop-down).
Each kind is (SAM words, tint colour, tag letter, plan kind, colour name, ground?): ground kinds are areas laid on the floor or ground, not objects standing on it.
"""
import re

_SET = {"name": "plants"}

PLANTS = dict(
    key="plants", title="Garden plants",
    kinds=(("trees", (80, 220, 80), "T", "tree", "green", False),
           ("shrubs and hedges", (240, 220, 40), "S", "shrub", "yellow", False),
           ("planter or flower bed", (255, 140, 40), "B", "bed", "orange", False),
           ("lawn and grass", (60, 140, 255), "L", "lawn", "blue", True)),
    kind_enum="tree|shrub|hedge|bed|lawn|path|paving|vehicle|other",
    extra_kinds={"hedge": "S"},                       # other plan kinds that count as one of the above
    legend="T = tree, S = shrubs and hedges, B = planter or flower bed, L = lawn",
    item_word="plant", sheet_name="PLANT SHEET",
    items_rule="the plan's trees, shrubs, hedges, planters and lawn",
    sheet_rule=("PICTURE_N IS THE PLANT SHEET: the exact plants cut out of the finished render, each with a label (T = tree, S = shrubs and hedges, B = planter or flower bed, L = lawn). Wherever the plan has a tree, shrub or hedge, draw exactly the plant from the sheet "
                "that the item's note names (or, if it names none, the sheet plant of the same kind and nearest size): the same species, leaf shape, colour, trunk, density and growth habit, scaled to its box. Never invent a different species or a generic bush. Every lawn or grass area of the plan is covered with exactly the grass shown in the L tiles: the same green, blade length, density, mowing pattern and patchiness, never a different or generic lawn. "
                "Every planter or flower bed box is drawn as exactly the bed of its B tile: the same shape, stone edging, soil and plants. The sheet is a reference only: never draw its grey background, its labels or its cut-out edges."),
    prompt_note="",
    ungrounded=(),                                    # kinds whose box does not stand on the ground (they hang or are fixed up high)
    size_check=("tree", "shrub", "hedge", "bed"),
    redo_word="plant",
)

INTERIOR = dict(
    key="interior", title="Interior furniture",
    kinds=(("chairs and sofas", (80, 160, 255), "C", "seat", "blue", False),
           ("tables and desks", (255, 170, 40), "D", "table", "orange", False),
           ("lamps and pendant lights", (250, 230, 60), "P", "light", "yellow", False),
           ("curtains and blinds", (200, 90, 230), "K", "curtain", "purple", False),
           ("rug or carpet", (60, 200, 120), "R", "rug", "green", True),
           ("cabinets, shelves and kitchen units", (240, 80, 80), "U", "cabinet", "red", False),
           ("wall art, mirrors and screens", (0, 200, 210), "A", "decor", "cyan", False)),
    kind_enum="seat|table|light|curtain|rug|cabinet|decor|floor|wall|vehicle|other",
    extra_kinds={},
    legend="C = chairs and sofas, D = tables and desks, P = lamps and pendant lights, K = curtains and blinds, R = rug or carpet, U = cabinets, shelves and kitchen units, A = wall art, mirrors and screens",
    item_word="piece", sheet_name="FURNITURE SHEET",
    items_rule="the plan's furniture, lights, curtains, rugs, cabinets and wall art",
    sheet_rule=("PICTURE_N IS THE FURNITURE SHEET: the exact furniture and fittings cut out of the finished render, each with a label (C = chairs and sofas, D = tables and desks, P = lamps and pendant lights, K = curtains and blinds, R = rug or carpet, U = cabinets, shelves and kitchen units, A = wall art, mirrors and screens). "
                "Wherever the plan has one of these items, draw exactly the piece from the sheet that the item's note names (or, if it names none, the sheet piece of the same kind and nearest size): the same design, shape, material, colour, fabric, finish and proportions, scaled to its box. Never invent a different or generic piece. "
                "Every rug or carpet box is covered with exactly the rug of its R tile: the same pattern, colour, pile and edge. The sheet is a reference only: never draw its grey background, its labels or its cut-out edges."),
    prompt_note=("THIS IS AN INTERIOR. Every numbered box is a piece of furniture or a fitting of the room: seats, tables and cabinets stand on the floor with their base at the bottom edge of the box; pendant lights hang from the ceiling and lamps sit on what they stand on; curtains hang from the top of the box; "
                 "wall art and mirrors are fixed on the wall and follow its perspective; a rug box is an area of the floor to cover. The room's own walls, windows, doors, ceiling, floor and openings are exactly picture 1's and are never changed."),
    ungrounded=("light", "curtain", "decor"),
    size_check=("seat", "table", "cabinet", "light", "curtain", "decor"),
    redo_word="piece",
    sheet_max=12,
)

SETS = {"plants": PLANTS, "interior": INTERIOR}
ORDER = ("plants", "interior")


def active():
    return SETS.get(_SET["name"], PLANTS)


def set_by_index(i):
    return SETS[ORDER[max(0, min(len(ORDER) - 1, int(i)))]]


def use(key):
    _SET["name"] = key if key in SETS else "plants"
    return active()


def kinds(s=None):
    return (s or active())["kinds"]


def tag_of(words, s=None):
    for w, _rgb, tag, _k, _c, _g in kinds(s):
        if w == words:
            return tag
    return "P"


def colour_of(words, s=None):
    for w, _rgb, _t, _k, col, _g in kinds(s):
        if w == words:
            return col
    return ""


def ground_tags(s=None):
    return "".join(t for _w, _r, t, _k, _c, g in kinds(s) if g)


def ground_words(s=None):
    return tuple(w for w, _r, _t, _k, _c, g in kinds(s) if g)


def tags(s=None):
    return "".join(t for _w, _r, t, _k, _c, _g in kinds(s))


def label_re(s=None):
    return re.compile(r"\b([%s]\d+)\b" % tags(s))


def kind_sam(s=None):
    """plan kind -> SAM words"""
    s = s or active()
    d = {k: w for w, _r, _t, k, _c, _g in s["kinds"]}
    for extra, tag in s["extra_kinds"].items():
        for w, _r, t, _k, _c, _g in s["kinds"]:
            if t == tag:
                d[extra] = w
    return d


def sam_kind(s=None):
    """SAM words -> plan kind"""
    return {w: k for w, _r, _t, k, _c, _g in (s or active())["kinds"]}


def ground_kinds(s=None):
    """plan kinds that are areas (drawn dashed, not moved by the depth check)"""
    s = s or active()
    base = ("lawn", "path", "paving", "bed") if s["key"] == "plants" else ("rug", "floor", "wall")
    return base


def pin_kind_enum(text, s=None):
    """a system prompt with the plan kinds of this set"""
    return text.replace(PLANTS["kind_enum"], (s or active())["kind_enum"])


def sam_pin_note(s=None):
    s = s or active()
    head = "PLANTS" if s["key"] == "plants" else "FURNITURE"
    return ("%s: %s are EXACTLY the SAM 3 groups listed in the user text (%s): one item per group, in that order, with ids 1, 2, 3 ... "
            "for them, name = the label and the kind (for example '%s1 %s'), note = 'from %s1' plus what it is and its real size, and box_2d = where that group stands in picture 1 (hidden if out of frame). "
            "Do NOT use the memory's own lines for these things, and never add one that is not in the SAM list. After them you may add items for the other surfaces from the memory, with the next ids."
            % (head, s["items_rule"], s["legend"], s["kinds"][0][2], s["kinds"][0][3], s["kinds"][0][2]))


def pin_system(base, sam, s=None):
    """PIN_SYSTEM (or FIRST_SYSTEM) for this set; with SAM the groups of the finished view are the plan."""
    s = s or active()
    t = pin_kind_enum(base, s)
    if s["key"] == "interior":
        t = t.replace("every planted item and surface", "every piece of furniture, fitting and surface").replace("every plant, tree, hedge, shrub group, bed, lawn, path, paving, driveway, wall, fence, vehicle and outdoor item",
                                                                                                            "every chair, sofa, table, lamp, light fitting, curtain, rug, cabinet, shelf, piece of wall art, mirror, screen, appliance and decorative object")
    if sam:
        t = t.replace("Keep the same ids and order as the memory.", sam_pin_note(s)) if "Keep the same ids and order as the memory." in t else t + " " + sam_pin_note(s)
    return t


def inventory_labels(inv, s=None):
    return re.findall(r"\b([%s]\d+):" % tags(s), inv)


def reconcile_kinds(s=None):
    """tag -> (plan kind, plural word)"""
    s = s or active()
    return {t: (k, w) for w, _r, t, k, _c, _g in s["kinds"]}
