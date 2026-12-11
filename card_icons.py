"""Icons on the controls inside the cards (buttons and tick boxes). Each control gets a small line icon in front of its words; with
'Icons only on cards' (right-click menu) the words go into the tooltip and only the icon shows."""
import look
from PySide6.QtCore import QSize
from PySide6.QtWidgets import QAbstractButton

ICONS = {                       # attribute name on the card -> icon
    # image generator and friends
    "run_btn": "bolt", "transp": "glass", "auto_cb": "edit", "refine_cb": "zoomin", "layers_cb": "layers", "search_cb": "globe", "pick_btn": "pin",
    "cont_cb": "refresh", "cut_cb": "cutout", "up_cb": "upscale", "dof_btn": "dof", "lfx_btn": "lensfx",
    # video
    "sound": "sound", "add_lora_btn": "add", "find_lora_btn": "search", "more_btn": "settings", "h3fmt": "film", "camref": "camera",
    "ve_btn": "search", "tz_btn": "settings", "ve_set": "sliders", "fps": "bolt", "cmp_btn": "eye", "split": "layers", "full_btn": "expand",
    # match angle (room / exterior) and match angle
    "ref_btn": "image", "swap_btn": "refresh", "view_btn": "roomview", "edit_cb": "edit", "chain_btn": "import", "read_btn": "eye",
    "lock_cb": "pin", "sheet_cb": "clipboard", "two_cb": "layers", "fix_cb": "check_circle",
    "site_btn": "site", "plan_btn": "plan", "pic_btn": "image", "boxes_btn": "leaf", "sam_btn": "target", "quick_btn": "bolt",
    # marks, regions, painting
    "region_btn": "redo", "paint_btn": "edit", "mask_btn": "cutout", "mark_btn": "target", "area_btn": "zoomin", "snap_btn": "viewfinder",
    "prev_btn": "eye", "ctl_btn": "sliders", "hand_btn": "pin", "ask_btn": "chat",
}
KEEP_TEXT = {"dof_btn", "lfx_btn", "run_btn", "at_btn"}            # their words change while you work: the icon is added, the words stay


def icons_only():
    return bool(look.SETTINGS.get("card_icons_only", False))


def apply(node):
    """Puts the icons on one card (safe to call again, e.g. when the setting changes)."""
    only = icons_only()
    col = "#d9c27a" if not look.light() else "#8f7a3e"
    for name, ico in ICONS.items():
        w = getattr(node, name, None)
        if not isinstance(w, QAbstractButton):
            continue
        try:
            txt = w.property("rv_text")
            if txt is None:
                txt = w.text()
                w.setProperty("rv_text", txt)
            if txt and not w.toolTip():
                w.setToolTip(str(txt).replace("&", ""))
            w.setIcon(look.make_icon(ico, col, 16))
            w.setIconSize(QSize(16, 16))
            if only and name not in KEEP_TEXT:
                w.setText("")
            elif not only and w.text() == "" and txt:
                w.setText(txt)
        except RuntimeError:
            pass                                                   # the card was deleted meanwhile


def apply_all(canvas):
    for n in list(getattr(canvas, "nodes", [])):
        apply(n)


def menu_action(menu, canvas):
    a = menu.addAction("Icons only on cards")
    a.setCheckable(True)
    a.setChecked(icons_only())

    def tog(on):
        look.SETTINGS["card_icons_only"] = bool(on)
        try:
            import mot_studio_render as M
            M.save_settings()
        except Exception:
            pass
        apply_all(canvas)
    a.toggled.connect(tog)
