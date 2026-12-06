"""Match Angle: check the plan against the depth map, check the finished picture against the plan, and fix what is wrong.

1. depth_adjust: after the planner has placed its boxes, the depth map of the new view is read under every box. A box floating on empty sky is moved down to the ground, and a box that a
   nearer surface (wall, pillar, building) mostly covers is set to hidden. Plain Qt drawing only, no extra packages.
2. check_result: SAM 3 outlines the plants of the finished picture and they are compared with the plan: a plan item with no matching plant is MISSING, a plant far smaller or bigger than
   its box is too small or too big, and a plant that is in no box is EXTRA.
3. fix_problems: one Redo Region card per ticked problem, chained, each redrawing only its box (with the plant from the plant sheet), the rest of the picture untouched.
"""
import os

from PySide6.QtCore import QPointF, Qt, QTimer
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout

import node_sets


def _use_set(g):
    """Makes the set the card is on (garden plants or interior) the active one."""
    try:
        node_sets.use(node_sets.ORDER[max(0, g.sam_set.currentIndex())])
    except Exception:
        pass
    return node_sets.active()


# ------------------------------------------------------------------ 1. depth check
def _depth_grid(path, w=240):
    """The depth map as rows of values 0..1 (1 = nearest), on a small copy. None when it cannot be read."""
    img = QImage(path)
    if img.isNull():
        return None
    g = img.convertToFormat(QImage.Format.Format_Grayscale8).scaled(w, max(8, int(w * img.height() / float(img.width()))), Qt.AspectRatioMode.IgnoreAspectRatio, Qt.TransformationMode.SmoothTransformation)
    return [[(g.pixel(x, y) & 0xFF) / 255.0 for x in range(g.width())] for y in range(g.height())], g.width(), g.height()


def _median(v):
    v = sorted(v)
    return v[len(v) // 2] if v else 0.0


def depth_adjust(pins, depth_path):
    """pins = (camera, items, unseen); items have box = [y0, x0, y1, x1] as 0..1. Returns (pins, [notes about what changed])."""
    grid = _depth_grid(depth_path)
    if not grid:
        return pins, []
    rows, W, H = grid
    camera, items, unseen = pins
    moved, hidden = 0, 0

    def strip(y, x0, x1, half=1):
        ya, yb = max(0, min(H - 1, int(y * H) - half)), max(0, min(H - 1, int(y * H) + half))
        xa, xb = max(0, min(W - 1, int(x0 * W))), max(0, min(W - 1, int(x1 * W)))
        return _median([rows[yy][xx] for yy in range(ya, yb + 1) for xx in range(xa, xb + 1)])

    GK = node_sets.ground_kinds()
    UG = node_sets.active()["ungrounded"]
    for it in items:
        if not it.get("visible") or not it.get("box") or it.get("kind") in GK or it.get("kind") in UG:
            continue
        y0, x0, y1, x1 = it["box"]
        mx0, mx1 = x0 + (x1 - x0) * 0.2, x1 - (x1 - x0) * 0.2
        base = strip(y1, mx0, mx1)
        if base < 0.03:                                              # the foot of the box is on empty sky: look down for the ground
            for step in range(1, 21):
                yy = y1 + step * 0.01
                if yy >= 1.0:
                    break
                if strip(yy, mx0, mx1) > 0.06:
                    d = yy - y1
                    it["box"] = [y0 + d, x0, min(1.0, y1 + d), x1]
                    it["note"] = (it.get("note", "") + " [depth check: moved down %d%% to the ground]" % round(d * 100)).strip()
                    y0, y1 = it["box"][0], it["box"][2]
                    base = strip(y1, mx0, mx1)
                    moved += 1
                    break
        covered, total = 0, 0                                          # a nearer surface over most of the box: it would be hidden behind it
        for yy in range(int(y0 * H), max(int(y0 * H) + 1, int(y1 * H)), 2):
            for xx in range(int(x0 * W), max(int(x0 * W) + 1, int(x1 * W)), 2):
                if 0 <= yy < H and 0 <= xx < W:
                    total += 1
                    if rows[yy][xx] > base + 0.12:
                        covered += 1
        if total and covered / float(total) > 0.6 and base > 0.03:
            it["visible"] = False
            it["box"] = None
            it["note"] = (it.get("note", "") + " [depth check: hidden, a nearer surface covers it]").strip()
            hidden += 1
    notes = []
    if moved:
        notes.append("%d box%s moved down to the ground" % (moved, "" if moved == 1 else "es"))
    if hidden:
        notes.append("%d hidden behind a nearer surface" % hidden)
    return (camera, items, unseen), notes


# ------------------------------------------------------------------ 2. check the result against the plan
def _area(b):
    return max(0.0, b[2] - b[0]) * max(0.0, b[3] - b[1])


def _inter(a, b):
    return _area((max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])))


def compare_plan(items, found):
    """items: the plan (box = [y0, x0, y1, x1]); found: {sam words: [group dicts with box (x0, y0, x1, y1)]} from the finished picture.
    Returns a list of problems: dict(kind 'missing'|'small'|'big'|'extra', id, name, label, text, region=(x0, y0, x1, y1), item_kind)."""
    out = []
    S = node_sets.active()
    KIND_SAM, SAM_KIND = node_sets.kind_sam(S), node_sets.sam_kind(S)
    GW, TG = node_sets.ground_words(S), node_sets.tags(S)
    used = {k: set() for k in found}
    for it in items:
        if not it.get("visible") or not it.get("box") or it.get("kind") not in KIND_SAM:
            continue
        words = KIND_SAM[it["kind"]]
        y0, x0, y1, x1 = it["box"]
        bx = (x0, y0, x1, y1)
        ba = _area(bx)
        if ba <= 0:
            continue
        best, bi, bc = None, -1, -1.0
        need = 0.18 if words in GW else 0.12
        for i, gd in enumerate(found.get(words, [])):
            c = _inter(bx, gd["box"]) / ba
            inside = bx[0] <= gd["cx"] <= bx[2] and bx[1] <= gd["cy"] <= bx[3]
            if (inside or c >= need) and c > bc:                 # a plant whose middle is in the box counts, even if it is much smaller than the box
                best, bi, bc = gd, i, c
        bc = max(bc, 0.0)
        lab = (it["name"].split() or ["item"])[0] if it["name"][:1] in TG and it["name"][1:2].isdigit() else it["name"]
        if best is None:
            out.append(dict(kind="missing", id=it["id"], name=it["name"], label=lab, text="%s is missing in the picture" % it["name"], region=bx, item_kind=it["kind"], note=it.get("note", "")))
            continue
        used[words].add(bi)
        ga = _area(best["box"])
        if it["kind"] in S["size_check"]:
            if ga < 0.3 * ba:
                out.append(dict(kind="small", id=it["id"], name=it["name"], label=lab, text="%s is much smaller than planned" % it["name"], region=bx, item_kind=it["kind"], note=it.get("note", "")))
            elif ga > 2.6 * ba and _inter(bx, best["box"]) / max(ga, 1e-6) < 0.5:
                out.append(dict(kind="big", id=it["id"], name=it["name"], label=lab, text="%s is much bigger than planned" % it["name"], region=bx, item_kind=it["kind"], note=it.get("note", "")))
    plan_boxes = {w: [(it["box"][1], it["box"][0], it["box"][3], it["box"][2]) for it in items if it.get("visible") and it.get("box") and KIND_SAM.get(it.get("kind")) == w] for w in found}
    for words, gl in found.items():
        if words in GW:
            continue
        for i, gd in enumerate(gl):
            if i in used.get(words, ()) or gd["share"] < 0.012:
                continue
            ga = _area(gd["box"])
            if any(_inter(gd["box"], pb) / max(ga, 1e-6) > 0.25 for pb in plan_boxes.get(words, [])):
                continue
            out.append(dict(kind="extra", id=0, name="extra " + SAM_KIND[words], label="", text="an extra %s that is not in the plan (%d%% across, %d%% down)" % (SAM_KIND[words], round(gd["cx"] * 100), round(gd["cy"] * 100)), region=gd["box"], item_kind=SAM_KIND[words], note=""))
    return out


def check_result(c, g, auto=False):
    """Outlines the plants of the latest result with SAM 3, compares them with the plan, and shows the problems. Runs off the window thread; no credits."""
    import node_angle as A
    import node_sam
    from node_canvas import _Work
    items = getattr(g, "plan_items", None)
    hist = g.history[g.hi] if g.history and 0 <= g.hi < len(g.history) else ""
    if not items or not hist or not os.path.exists(str(hist)):
        if not auto:
            g.status.setText("Make a picture with the planting boxes first; then it can be checked against the plan.")
        return None
    if g.busy:
        return None
    folder = c.win.outputs_dir()
    S = _use_set(g)
    KS = node_sets.kind_sam(S)
    kinds = sorted({KS[it["kind"]] for it in items if it.get("visible") and it.get("box") and it.get("kind") in KS} | {w for w, _r, _t, _k, _c, gr in S["kinds"] if not gr})
    path = str(hist)

    def work(prog):
        found = {}
        for words in kinds:
            if c._stopped:
                break
            try:
                mp, _s = node_sam.sam_mask(c, path, words, prog, folder)
            except RuntimeError as ex:
                if "did not find" in str(ex):
                    found[words] = []
                    continue
                raise
            found[words] = node_sam.groups(QImage(mp))
        return found
    th = _Work(work, c)
    th.progress.connect(lambda t: g.status.setText("Checking the result: " + t))
    g.status.setText("Checking the result against the plan with SAM 3...")

    def fin(res, err):
        c._threads = [t for t in c._threads if t.isRunning()]
        if err or res is None:
            g.status.setText("The check did not run: %s" % str(err)[:160])
            return
        probs = compare_plan(items, res)
        g.check_problems = probs
        if not probs:
            g.status.setText("Checked with SAM 3: every planned plant is in the picture, and nothing extra.")
            return
        g.status.setText("Checked with SAM 3: %d problem%s. Right-click the card > Check the result against the plan." % (len(probs), "" if len(probs) == 1 else "s"))
        if not auto:
            show_problems(c, g, probs)
    th.done.connect(fin)
    th.finished.connect(th.deleteLater)
    c._threads.append(th)
    th.start()
    return th


def show_problems(c, g, probs):
    d = QDialog(c.window())
    d.setWindowTitle("Result check: what is different from the plan")
    d.resize(620, 420)
    v = QVBoxLayout(d)
    v.addWidget(QLabel("SAM 3 compared the picture with the plan. Tick what to redraw; each one is redone alone, in its own box, with the plant from the plant sheet, and the rest stays identical."))
    lst = QListWidget()
    for p in probs:
        it = QListWidgetItem(p["text"])
        it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        it.setCheckState(Qt.CheckState.Checked)
        lst.addItem(it)
    v.addWidget(lst)
    row = QHBoxLayout()
    fix = QPushButton("Fix the ticked ones")
    cl = QPushButton("Close")
    row.addStretch(1)
    row.addWidget(cl)
    row.addWidget(fix)
    v.addLayout(row)
    cl.clicked.connect(d.reject)

    def go():
        pick = [p for i, p in enumerate(probs) if lst.item(i).checkState() == Qt.CheckState.Checked]
        d.accept()
        fix_problems(c, g, pick)
    fix.clicked.connect(go)
    d.show()
    c._problem_dlg = d
    return d


# ------------------------------------------------------------------ 3. fix
def fix_prompt(p, sheet):
    lab = p.get("label", "")
    S = node_sets.active()
    has_lab = bool(lab) and lab[:1] in node_sets.tags(S) and lab[1:2].isdigit()
    if p["kind"] == "extra":
        return "Remove what is inside the red rectangle and continue the floor, ground, wall and surroundings naturally as they are around it. Draw nothing new there. Change nothing else."
    base = "Redraw %s inside the red rectangle so it matches the plan: " % p["name"]
    if has_lab and sheet:
        base += ("use exactly the plant labelled %s on the plant sheet (the last picture): the same species, leaf shape, colour, trunk and density, scaled to fill the rectangle with its base on the ground at the bottom edge. " % lab) if S["key"] == "plants" else \
            ("use exactly the piece labelled %s on the furniture sheet (the last picture): the same design, shape, material, colour and finish, scaled to fill the rectangle, standing or fixed as the room's perspective needs. " % lab)
    else:
        base += "draw it at the size of the rectangle, in the same style as the rest of the picture. "
    return base + "Change nothing else."


def fix_problems(c, g, probs):
    """One chained Redo Region card per problem (each starts from the one before), then runs them one after the other."""
    import node_region
    from PySide6.QtCore import QPointF as P
    if not probs:
        return []
    _use_set(g)
    sheet = getattr(g, "plan_sheet", "")
    sn = None
    if sheet and os.path.exists(sheet):
        have = [n for n in c.nodes if getattr(n, "path", "") == sheet]
        sn = have[0] if have else c.add_image(sheet, P(g.pos().x(), g.pos().y() + g.h + 60))
    prev, made = g, []
    for i, p in enumerate(probs):
        r = c.add_tool("redo", P(g.pos().x() + g.w + 200 + i * 40, g.pos().y() + i * 40))
        c.connect_nodes(prev, r)
        if sn is not None:
            c.connect_nodes(sn, r)
        x0, y0, x1, y1 = p["region"]
        pw, ph = (x1 - x0) * 0.12, (y1 - y0) * 0.12
        r.region = (max(0.0, x0 - pw), max(0.0, y0 - ph), min(1.0, x1 + pw), min(1.0, y1 + ph))
        r.prompt.setPlainText(fix_prompt(p, sheet))
        made.append(r)
        prev = r
    c.touch()
    c._stopped = False
    c._chain = list(made)
    g.status.setText("Fixing %d item%s, one after the other..." % (len(made), "" if len(made) == 1 else "s"))
    QTimer.singleShot(0, c._chain_next)
    return made


# ------------------------------------------------------------------ hooks
def install():
    import node_canvas as NC
    import node_angle as A
    orig = NC.NodeCanvas._finish

    def _finish(self, n, ok, text=""):
        orig(self, n, ok, text)
        try:
            if ok and getattr(n, "kind", "") == "angle" and getattr(n, "plan_items", None) and n.sam_btn.isChecked() and not self._chain:
                QTimer.singleShot(600, lambda c=self, g=n: check_result(c, g, True))
        except Exception:
            pass
    NC.NodeCanvas._finish = _finish

    def hook(c, m, it):
        if isinstance(it, A.AngleNode) and getattr(it, "plan_items", None):
            m.addAction("Check the result against the plan...", lambda n=it: _open_check(c, n))
    NC.MENU_HOOKS.append(hook)


def _open_check(c, g):
    probs = getattr(g, "check_problems", None)
    if probs:
        show_problems(c, g, probs)
    else:
        check_result(c, g, False)
