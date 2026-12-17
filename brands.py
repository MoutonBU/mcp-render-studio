"""A small gold badge for each company behind a model, in the same style as the MOT logo (a hexagon with a letter).
These are our own monogram badges, not the companies' trademarks."""
import look as _palette
import re

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPen, QPixmap, QPolygonF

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
    (r"minimax|hailuo", "Mm", "MiniMax"),
    (r"wan[\s._\d-]|wan$|qwen|alibaba|tongyi", "A", "Alibaba"),
    (r"ltx|lightricks", "Lt", "Lightricks"),
    (r"hunyuan|tencent", "T", "Tencent"),
    (r"stability|stable|sdxl|sd3|sd_xl|sd.?1", "S", "Stability AI"),
    (r"vidu", "V", "Vidu"),
    (r"moonvalley|marey", "Mv", "Moonvalley"),
    (r"pixverse", "Px", "PixVerse"),
    (r"magi|sandbase|sand\.ai", "Sa", "Sand AI"),
    (r"hidream", "Hd", "HiDream"),
    (r"anthropic|claude", "C", "Anthropic"),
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


def group_combo(combo, cloud, local, keep=""):
    """Fills a model combo box in groups: one heading per company (Kling, Seedance, Veo...), the models under it, and "On this computer" for local ones. Headings cannot be picked."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QFont
    groups, order = {}, []
    try:
        import cloud_client as CC
        vids = {k: v.get("id", "") for k, v in getattr(CC, "VIDEO_MODELS", {}).items()}
    except Exception:
        vids = {}
    for nm in cloud:
        g = brand_of(nm, vids.get(nm, ""))[1]
        if g not in groups:
            groups[g] = []
            order.append(g)
        groups[g].append(nm)
    combo.clear()
    first = -1

    def head(t):
        combo.addItem(t)
        i = combo.count() - 1
        it = combo.model().item(i)
        it.setFlags(Qt.ItemFlag.NoItemFlags)
        f = QFont(combo.font())
        f.setBold(True)
        it.setFont(f)
        it.setData("header", Qt.ItemDataRole.UserRole + 7)
    for g in order:
        head("\u2014 " + g + " \u2014")
        for nm in groups[g]:
            combo.addItem(nm, nm)
            if first < 0:
                first = combo.count() - 1
    if local:
        head("\u2014 On this computer \u2014")
        for nm in local:
            combo.addItem(nm, nm)
            if first < 0:
                first = combo.count() - 1
    i = combo.findData(keep) if keep else -1
    combo.setCurrentIndex(i if i >= 0 else max(first, 0))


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
        if combo.itemData(i, 256 + 7) == "header":
            continue
        nm = combo.itemData(i) or combo.itemText(i)
        letters, name = brand_of(nm, ids.get(nm, ""), vids.get(nm, ""))
        combo.setItemIcon(i, badge(letters, 36, name))
        try:
            note = CC.route_note(nm)
        except Exception:
            note = ""
        combo.setItemData(i, (name + ("\n" + note if note else "")), Qt.ItemDataRole.ToolTipRole)
