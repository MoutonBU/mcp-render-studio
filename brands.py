"""A small gold badge for each company behind a model, in the same style as the MOT logo (a hexagon with a letter).
These are our own monogram badges, not the companies' trademarks."""
import look as _palette
import re

from PySide6.QtCore import QEvent, QPointF, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import QComboBox, QStyle, QStyledItemDelegate, QStyleOptionComboBox, QStylePainter

# (words that identify the company in a model name or id, badge letters, company name)
BRANDS = [
    (r"seedream|seedance|byteplus|dreamina|bytedance", "B", "ByteDance"),
    (r"flux|bfl|black.?forest", "Bf", "Black Forest Labs"),
    (r"veo|imagen|gemini|nano.?banana|vertex|google|lyria", "G", "Google"),
    (r"gpt|openai|sora|dall", "O", "OpenAI"),
    (r"grok|xai", "X", "xAI"),
    (r"ideogram", "Id", "Ideogram"),
    (r"recraft", "Rc", "Recraft"),
    (r"runway|gen-?[34]|aleph", "Rw", "Runway"),
    (r"kling|kuaishou", "K", "Kuaishou"),
    (r"luma|ray-?\d|dream.?machine", "L", "Luma"),
    (r"pika", "P", "Pika"),
    (r"minimax|hailuo|\bh3\b", "Mm", "MiniMax"),
    (r"\bwan/|wan[\s._\d-]|wan$|qwen|alibaba|tongyi|happyhorse", "A", "Alibaba"),
    (r"ltx|lightricks", "Lt", "Lightricks"),
    (r"hunyuan|tencent", "T", "Tencent"),
    (r"stability|stable|sdxl|sd3|sd_xl|sd.?1", "S", "Stability AI"),
    (r"vidu", "V", "Vidu"),
    (r"moonvalley|marey", "Mv", "Moonvalley"),
    (r"pixverse", "Px", "PixVerse"),
    (r"magi|sandbase|sand\.ai", "Sa", "Sand AI"),
    (r"hidream", "Hd", "HiDream"),
    (r"anthropic|claude", "C", "Anthropic"),
    (r"\bmeta\b|\bmuse\b", "M", "Meta"),
    (r"\bkrea\b", "Kr", "Krea"),
    (r"microsoft|\bmai\b", "Ms", "Microsoft"),
    (r"riverflow|sourceful", "Rf", "Sourceful"),
    (r"heygen", "Hg", "HeyGen"),
    (r"videorebirth|\bbach\b", "Ba", "Video Rebirth"),
    (r"pruna|p.video", "Pr", "Pruna"),
    (r"quiver|\barrow\b", "Q", "Quiver"),
    (r"\bbria\b|fibo", "Br", "Bria"),
    (r"\bmoss\b", "Ms", "MOSS"),
    (r"mochi|genmo", "Gm", "Genmo"),
    (r"cogvideo|zhipu", "Cg", "Zhipu"),
    (r"my model|^video - |local|comfyui", "PC", "This computer"),
]
_CACHE = {}


def brand_of(*texts):
    t = " ".join(str(x) for x in texts if x).lower()
    for rx, letters, name in BRANDS:
        if re.search(rx, t):
            return letters, name
    return "", "AI model"


def logo_dir():
    """Folder where you can put your own logo files, named after the company (for example Google.png, Black Forest Labs.png)."""
    import os
    try:
        import mot_studio_render as M
        d = os.path.join(M.DATA_DIR, "brand_logos")
    except Exception:
        d = os.path.join(os.path.expanduser("~"), "MOT_Studio_Render", "brand_logos")
    os.makedirs(d, exist_ok=True)
    return d


def own_logo(name, size):
    import time
    # Recheck user-installed logos periodically instead of five disk reads per row.
    now = time.monotonic()
    key = ("custom",name,size)
    old = _CACHE.get(key)
    if old and now-old[0]<5:
        return old[1]
    logo = _load_logo(name,size)
    _CACHE[key] = now,logo
    return logo


def _load_logo(name, size):
    import os
    base = os.path.join(logo_dir(), name)
    for ext in (".png", ".webp", ".jpg", ".jpeg", ".svg"):
        if os.path.exists(base + ext):
            pm = QPixmap(base + ext)
            if not pm.isNull():
                out = QPixmap(size, size)
                out.fill(Qt.GlobalColor.transparent)
                p = QPainter(out)
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                sc = pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                p.drawPixmap((size - sc.width()) // 2, (size - sc.height()) // 2, sc)
                p.end()
                return QIcon(out)
    return None


def badge(letters, size=36, name=""):
    if name:
        ic = own_logo(name, size)
        if ic is not None:
            return ic
    key = (letters, size)
    ic = _CACHE.get(key)
    if ic is not None:
        return ic
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    import math
    c, r = size / 2.0, size / 2.0 - 2
    hexa = QPolygonF([QPointF(c + r * math.sin(math.radians(a)), c - r * math.cos(math.radians(a))) for a in range(0, 360, 60)])
    p.setBrush(QColor("#1a1608"))
    p.setPen(QPen(QColor(_palette.theme_qss("#b39a55")), max(1.6, size / 18.0)))
    p.drawPolygon(hexa)
    f = QFont("Segoe UI", 1)
    f.setBold(True)
    f.setPixelSize(int(size * (0.42 if len(letters) < 2 else 0.33)))
    p.setFont(f)
    p.setPen(QColor(_palette.theme_qss("#e0cf94")))
    p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, letters or "·")
    p.end()
    ic = QIcon(pm)
    _CACHE[key] = ic
    return ic


# ------------------------------------------------------------------ tidy model lists
# The name of a model is its key everywhere (saved cards, runs, prices), so it never changes here: the list only SHOWS a shorter one.
HEADER, LABEL, TAG, EXTRA = 256 + 7, 256 + 8, 256 + 9, 256 + 10        # Qt.UserRole + 7 ...
GROUP_NAME = {"Kuaishou": "Kling", "Black Forest Labs": "FLUX", "This computer": "On this computer", "AI model": "Other"}
LABELS = {                                          # by Comfy or OpenRouter id, where the rules below do not give the name people know
    "vertexai/gemini-3-pro-image": "Nano Banana Pro", "vertexai/gemini-3.1-flash-image": "Nano Banana 2", "vertexai/gemini-2.5-flash-image": "Nano Banana",
    "google/gemini-2.5-flash-image": "Nano Banana", "xai/grok-imagine-image": "Grok Imagine Image 1.0", "xai/grok-imagine-video": "Grok Imagine Video 1.0",
    "fal/flux-3-max": "FLUX 3 Max, text to video", "fal/flux-3-max-i2v": "FLUX 3 Max, picture to video", "minimax/hailuo-3-max": "MiniMax H3 Max",
    "fal/h3-max": "MiniMax H3 Max (fal)", "fal/h3-max-turbo": "MiniMax H3 Max Turbo", "byteplus/seedream-5-0-260128": "Seedream 5.0 Lite", "runway/gen-4.5": "Runway Gen-4.5",
    "luma_2/uni-1": "Luma Uni-1", "luma_2/uni-1-max": "Luma Uni-1 Max", "luma_2/ray-3.2": "Luma Ray 3.2", "minimax/minimax-h3": "MiniMax H3", "tencent/hunyuan-image-3.5": "Hunyuan Image 3.5",
    "meta/muse-image-2": "Muse Image 2.0", "tencent/hy-image-v3.5-preview": "Hunyuan Image 3.5 Preview", "kling/kling-v3-omni": "Kling 3.0 Omni", "bria/image": "Bria Image",
    "wan/wan3.0-video": "Wan 3.0", "wan/wan3.0-video-prime": "Wan 3.0 Prime", "minimax/hailuo-3": "MiniMax H3",
}
WORDS = {"gpt": "GPT", "flux": "FLUX", "flux.2": "FLUX.2", "ltx": "LTX", "mai": "MAI", "i2v": "picture to video", "t2v": "text to video", "r2v": "references", "i2i": "picture to picture", "t2i": "text to picture",
         "happywan": "HappyWan", "happyhorse": "HappyHorse", "minimax": "MiniMax", "pixverse": "PixVerse", "p": "P", "sd3.5": "SD 3.5", "4k": "4K", "hy": "HY", "magi": "MAGI", "o1": "O1", "k3": "K3"}
# Older, special or double models: kept, but folded away until "Show all" is pressed. Anything new is always shown.
OLDER = re.compile(
    r"seedance-?1|seedance-2-0-(fast|mini)|seedream-4|seedream-5-0-(260128|lite)|kling-v2|kling-v3-omni|kling-video-o1|kling-image-o1|higgsfield/|omni-1\.1|gemini-2\.5|^pika/|"
    r"wan2\.[56]|happyhorse-1\.0|grok-imagine-(image|video)$|grok-imagine-video-1\.5-preview|hailuo-2|^fal/h3-max|flux-kontext|flux-pro-1|flux\.2-(flex|klein)|gpt-image-2\.5|gpt-5\.4|"
    r"ideogram-v3|ideogram-4-5|p-image-ideogram|recraft/recraft(v2|v3|v4$|v4_pro|v4_styles|-v3|-v4$|-v4-|-v4\.1-(utility|flash$))|vector|qwen-image-2|krea-2|muse-image(-1\.0)?$|mai-image-2\.6|"
    r"riverflow-v2(\.[56])?-|hunyuan-image-3\.5|panorama|^stability/|^moss/|^quiver/|^bria/|pixverse/v(3\.5|6)$|gen4_turbo|magi-2-|bach-1\.0-pro-|mischief|^heygen/", re.I)


def model_id(name):
    """The Comfy or OpenRouter id behind a name in a list, or '' for a workflow on this computer."""
    try:
        import cloud_client as CC
        return CC.MODELS.get(name) or (CC.VIDEO_MODELS.get(name) or {}).get("id", "")
    except Exception:
        return ""


def label_of(name, mid=""):
    """(short name, remark): 'Wan3.0 video prime (wan)' -> 'Wan 3.0 Prime'. The remark is a limit worth seeing, such as 'text only'."""
    bare = mid[len("openrouter/"):] if mid.startswith("openrouter/") else mid
    note = "text only" if "text only" in name else "needs a picture" if "needs a start picture" in name else ""
    if not mid:
        return name, note
    if bare in LABELS:
        return LABELS[bare], note
    t = re.sub(r",? ?(text only|needs a start picture)", "", re.sub(r"\s*\((cloud|OpenRouter|[\w.]+(, cloud)?)\)\s*$", "", name))
    if not re.search(r"\((cloud|OpenRouter)\)$", name) and re.search(r"\(", name) or ", cloud)" in name or mid.startswith("openrouter/"):      # a name made from an id
        t = re.sub(r"(?<=[a-z])(?=v?\d+\.\d)", " ", t)                      # Wan2.7 -> Wan 2.7
        t = re.sub(r"(?<=\d) (?=\d(\s|$))", ".", t)                           # Ideogram 4 6 -> Ideogram 4.6
        t = re.sub(r"(?i)recraftv(\d)", r"Recraft V\1", t)
        t = re.sub(r"^(?i:higgsfield) (.*)$", r"\1, Higgsfield", t)
        t = " ".join(WORDS.get(w.lower(), w if any(c.isupper() for c in w[1:]) else w[:1].upper() + w[1:]) for w in t.split())
        t = re.sub(r" (Text|Image|Reference) To Video$", lambda m: ", %s to video" % {"Image": "picture"}.get(m.group(1), m.group(1).lower()), t)
        if re.match(r"V\d", t):
            t = "PixVerse " + t
    return t.strip(), note


def _sort_key(label):
    """Newest first inside a family: Seedance 2.6, Seedance 2.6 Flash, Seedance 2.5 ..."""
    m = re.search(r"\d+(?:\.\d+)?", label)
    return (-float(m.group(0)) if m else 0.0, len(label), label)


def group_combo(combo, cloud, local, keep="", default=""):
    """Fills a model list in groups: one heading per company with its newest models first, and the workflows of this computer at the end. Headings cannot be picked."""
    groups, order = {}, []
    for nm in cloud:
        mid = model_id(nm)
        g = brand_of(nm, mid)[1]
        if g not in groups:
            groups[g] = {}
            order.append(g)
        label, note = label_of(nm, mid)
        family = re.split(r"[\s-]*V?\d", label)[0].strip().lower()
        groups[g].setdefault(family, []).append((_sort_key(label), nm, label, note, mid))
    combo.clear()

    def row(text, **data):
        combo.addItem(text, None if "head" in data or "more" in data else text)
        i = combo.count() - 1
        if "head" in data or "more" in data:
            combo.model().item(i).setFlags(Qt.ItemFlag.NoItemFlags)
            combo.setItemData(i, "header" if "head" in data else "more", HEADER)
        else:
            combo.setItemData(i, data["label"], LABEL)
            combo.setItemData(i, data["tag"], TAG)
            combo.setItemData(i, data["extra"], EXTRA)
    order.sort(key=lambda g: g == "AI model")
    folded = 0
    for g in order:
        row("\u2014 " + GROUP_NAME.get(g, g) + " \u2014", head=1)
        seen = set()
        for fam in groups[g].values():
            for _k, nm, label, note, mid in sorted(fam, key=lambda x: (x[0], x[4].startswith("openrouter/"))):
                extra = bool(OLDER.search(mid[len("openrouter/"):] if mid.startswith("openrouter/") else mid)) or label in seen
                if label in seen:
                    note = note or ("OpenRouter" if mid.startswith("openrouter/") else "Comfy")
                seen.add(label)
                folded += extra
                row(nm, label=label, tag=note or size_note(nm, mid), extra=extra)
    if local:
        row("\u2014 On this computer \u2014", head=1)
        for nm in local:
            row(nm, label=nm, tag="", extra=False)
    if folded:
        row("Show all models (%d more)" % folded, more=1)
    i = combo.findText(keep) if keep else -1
    if i < 0:
        i = combo.findText(default or (cloud or local or [""])[0])
    combo.setCurrentIndex(max(i, 0))


def size_note(name, mid):
    """What tells models apart at a glance: the largest size, and the longest clip."""
    try:
        import cloud_client as CC
        import cloud_models as CM
        sp = CC.VIDEO_MODELS.get(name)
        if sp:
            num = lambda r: float(r[:-1]) * (540 if r[-1] in "kK" else 1) if re.fullmatch(r"\d+[pkPK]", r) else 0        # noqa: E731
            top = max(sp.get("ress") or ("",), key=num)
            return " · ".join(x for x in (top.upper().replace("P", "p") if num(top) else "", "%d s" % sp["durs"][-1] if sp.get("durs") else "") if x)
        fam = CM.FAMILY.get(mid, "")
        if fam == "auto" and not (CM.IMAGE_AUTO.get(mid) or {}).get("ress"):
            return ""                                       # its schema does not say
        if fam == "or":
            import openrouter
            if not (openrouter.image_models(net=False).get(mid[len("openrouter/"):]) or {}).get("resolution"):
                return ""
        return CM.image_caps(mid)["tiers"][-1]
    except Exception:
        return ""


class _Rows(QStyledItemDelegate):
    """Draws the open list: headings as small quiet text with a line, models with their short name and a remark on the right."""

    def sizeHint(self, opt, idx):
        kind = idx.data(HEADER)
        return QSize(300, 27 if kind == "header" else 32 if kind == "more" else 30)

    def initStyleOption(self, opt, idx):
        super().initStyleOption(opt, idx)
        kind = idx.data(HEADER)
        if kind:
            opt.text = ""
            return
        tag = idx.data(TAG) or ""
        room = opt.rect.width() - 46 - (opt.fontMetrics.horizontalAdvance(tag) + 14 if tag else 0)
        opt.text = opt.fontMetrics.elidedText(idx.data(LABEL) or idx.data() or "", Qt.TextElideMode.ElideRight, max(60, room))

    def paint(self, p, opt, idx):
        kind = idx.data(HEADER)
        r = opt.rect
        light = _palette.light()
        quiet = QColor("#6c727b" if light else "#8b929b")
        p.save()
        f = QFont(opt.font)
        if kind == "header":
            f.setBold(True)
            f.setPixelSize(11)
            p.setFont(f)
            p.setPen(quiet)
            t = str(idx.data()).strip("\u2014 ").upper()
            box = r.adjusted(10, 5, -10, 0)
            p.drawText(box, Qt.AlignmentFlag.AlignVCenter, t)
            x = box.left() + p.fontMetrics().horizontalAdvance(t) + 10
            p.setPen(QColor("#d5d8dc" if light else "#30343a"))
            p.drawLine(x, box.center().y(), r.right() - 10, box.center().y())
            p.restore()
            return
        if kind == "more":
            over = self.parent().over_more
            p.setPen(QColor("#d5d8dc" if light else "#30343a"))
            p.drawLine(r.left() + 10, r.top() + 2, r.right() - 10, r.top() + 2)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor("#2f6b3c" if light else "#c4e3ae" if over else "#a7cc8d"))
            p.drawText(r.adjusted(0, 4, 0, 0), Qt.AlignmentFlag.AlignCenter, "Show fewer models" if self.parent().all_shown else str(idx.data()))
            p.restore()
            return
        p.restore()
        super().paint(p, opt, idx)
        tag = idx.data(TAG)
        if tag:
            p.save()
            p.setFont(opt.font)
            p.setPen(quiet)
            p.drawText(r.adjusted(0, 0, -12, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, tag)
            p.restore()


class ModelCombo(QComboBox):
    """The model list of a card. Its text stays the full model name (the key); what you see is the short one. Older and double models are folded away."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.all_shown = self.over_more = False
        self.setMaxVisibleItems(22)
        self.setItemDelegate(_Rows(self))
        self.view().viewport().installEventFilter(self)
        self.view().setMouseTracking(True)

    def paintEvent(self, _e):
        p = QStylePainter(self)
        opt = QStyleOptionComboBox()
        self.initStyleOption(opt)
        st = self.style()
        room = st.subControlRect(QStyle.ComplexControl.CC_ComboBox, opt, QStyle.SubControl.SC_ComboBoxEditField, self).width() - self.iconSize().width() - 8
        opt.currentText = self.fontMetrics().elidedText(self.currentData(LABEL) or self.currentText(), Qt.TextElideMode.ElideRight, max(20, room))
        p.drawComplexControl(QStyle.ComplexControl.CC_ComboBox, opt)
        p.drawControl(QStyle.ControlElement.CE_ComboBoxLabel, opt)

    def _fold(self):
        """Hides the older models, except the one that is chosen, and headings with nothing under them."""
        v, head, shown = self.view(), -1, False
        for i in range(self.count()):
            kind = self.itemData(i, HEADER)
            if kind:
                if head >= 0:
                    v.setRowHidden(head, not shown)
                head, shown = (i, False) if kind == "header" else (-1, False)
                v.setRowHidden(i, False)
                continue
            hide = bool(self.itemData(i, EXTRA)) and not self.all_shown and i != self.currentIndex()
            v.setRowHidden(i, hide)
            shown = shown or not hide
        if head >= 0:
            v.setRowHidden(head, not shown)

    def showPopup(self):
        self.over_more = False
        self._fold()
        super().showPopup()
        box, v = self.view().window(), self.view()
        rows = [v.sizeHintForRow(i) for i in range(self.count()) if not v.isRowHidden(i)]
        want = sum(rows[:self.maxVisibleItems()]) + 14                 # Qt counts the folded rows wrong, so the height is set here
        if box is not self.window() and box.height() > want:
            above = box.y() + box.height() // 2 < self.mapToGlobal(self.rect().center()).y()
            bottom = box.y() + box.height()
            box.resize(box.width(), want)
            if above:
                box.move(box.x(), bottom - want)
        i = self.model().index(self.currentIndex(), 0)
        v.scrollToTop()
        v.scrollTo(i, v.ScrollHint.EnsureVisible)

    def wheelEvent(self, e):
        e.ignore()                                                     # the wheel zooms the workspace, it never changes the model

    def _turn(self):
        self.all_shown = not self.all_shown
        bar = self.view().verticalScrollBar()
        at = bar.value()
        self.hidePopup()
        self.showPopup()
        bar.setValue(at if self.all_shown else 0)

    def eventFilter(self, ob, e):
        if ob is self.view().viewport() and e.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.MouseMove):
            i = self.view().indexAt(e.position().toPoint())
            kind = i.data(HEADER) if i.isValid() else None
            if (kind == "more") != self.over_more:
                self.over_more = kind == "more"
                ob.update()
            if kind and e.type() != QEvent.Type.MouseMove:          # a heading never picks the model the mouse passed last
                if kind == "more" and e.type() == QEvent.Type.MouseButtonRelease:
                    QTimer.singleShot(0, self._turn)
                return True
        return super().eventFilter(ob, e)


def mark_combo(combo):
    """Puts the company badge in front of every model name in a combo box."""
    try:
        import cloud_client as CC
        ids = dict(getattr(CC, "MODELS", {}))
        vids = {k: v.get("id", "") for k, v in getattr(CC, "VIDEO_MODELS", {}).items()}
    except Exception:
        ids, vids = {}, {}
    combo.setIconSize(combo.iconSize().expandedTo(combo.iconSize().__class__(18, 18)))
    for i in range(combo.count()):
        if combo.itemData(i, HEADER):
            continue
        nm = combo.itemData(i) or combo.itemText(i)
        letters, name = brand_of(nm, ids.get(nm, ""), vids.get(nm, ""))
        combo.setItemIcon(i, badge(letters, 36, name))
        try:
            note = CC.route_note(nm)
        except Exception:
            note = ""
        combo.setItemData(i, nm + "\n" + name + ("\n" + note if note else ""), Qt.ItemDataRole.ToolTipRole)
