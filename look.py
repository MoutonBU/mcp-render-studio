"""The program's look: the gold and black look with the MOT logo."""
import os
import re
import tempfile

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen

import ui_theme as _UT

# one spacing scale for the whole program (px), and one icon scale
SPACING = (4, 8, 12, 16, 24, 36)
ICON_SIZES = (16, 20, 24)
SETTINGS = {}          # set by the program: "mode" is "dark" or "light"


def light():
    return SETTINGS.get("mode", "dark") == "light"


# ---- looks: the dark look recoloured. Each look turns the warm greys into a tinted dark and the gold accent into its own accent colour.
THEMES = {"": ("Graphite", None),
          "gold": ("Classic Gold", None),
          "light": ("Studio Light", None),
          "midnight": ("Midnight Blue", dict(bg_h=218, bg_s=0.36, acc_h=198)),
          "violet": ("Graphite Violet", dict(bg_h=262, bg_s=0.26, acc_h=272, acc_l=0.12)),
          "forest": ("Deep Forest", dict(bg_h=150, bg_s=0.28, acc_h=146)),
          "ember": ("Ember Red", dict(bg_h=6, bg_s=0.30, acc_h=14))}
_TINT_CACHE = {}


def theme():
    t = SETTINGS.get("theme", "")
    return t if t in THEMES and t not in ("", "light") else ""


def look_key():
    return "light" if light() else theme()


# The mark itself always stays lime. Only interface colours change.
GRAPHITE = {
    "#4a4332":"#40454d", "#2a261c":"#283029", "#24211a":"#22252a", "#27241c":"#24272c",
    "#211f1a":"#1c1e22", "#181610":"#141619", "#201d16":"#191b1f", "#11100c":"#101215",
    "#5a5238":"#505661", "#9b968a":"#9ca3ad", "#1b1710":"#14170e", "#e3dcc0":"#edeef1",
    "#bba15a":"#a7cc8d", "#c8ad62":"#a7cc8d", "#d0b86c":"#a7cc8d", "#dabb68":"#a7cc8d",
    "#1b1a17":"#191b1f", "#24211c":"#22252a", "#e8d28a":"#a7cc8d", "#0e0d0c":"#101215", "#2a2518":"#293f32", "#4a6a8a":"#304151",
    "#0a0a09":"#101114", "#0d0d0c":"#0d0f11", "#121110":"#141619",
    "#151412":"#191b1f", "#171510":"#101215", "#1e1c18":"#22252a",
    "#2a2721":"#303339", "#2d2a21":"#2f333b", "#3a352b":"#3b4048",
    "#4a4435":"#3c4149", "#524b3a":"#494e57", "#6f6140":"#555f63",
    "#b39a55":"#a7cc8d", "#cdb675":"#badaaa", "#c9b36e":"#a7cc8d",
    "#e0cf94":"#c1deb0", "#8f7a3e":"#89b677", "#1a1608":"#14170e",
    "#d9c27a":"#a7cc8d", "#d8c27a":"#a7cc8d", "#d8c488":"#bac2cd",
    "#2e2818":"#2d3823", "#3a3320":"#304c39", "#26221a":"#272d27",
    "#f3ecd5":"#eeffe0", "#9a8446":"#c4e581", "#80ddc7":"#a7cc8d",
    "#88dec9":"#a7cc8d", "#275a68":"#304c39", "#23262b":"#191b1f",
    "#2a2d33":"#23262a", "#202328":"#141619", "#3a3e46":"#33383e",
}


def graphite():
    return not light() and not theme()


def tint_hex(hx):
    """One colour of the dark look in the chosen look: neutral dark greys take the look's tint, the gold accent takes its accent hue."""
    t = theme()
    if graphite():
        return GRAPHITE.get(hx.lower(), hx)
    if t == "gold" or light():
        return hx
    key = (t, hx.lower())
    if key in _TINT_CACHE:
        return _TINT_CACHE[key]
    import colorsys
    p = THEMES[t][1]
    try:
        r, g, b = int(hx[1:3], 16) / 255.0, int(hx[3:5], 16) / 255.0, int(hx[5:7], 16) / 255.0
    except Exception:
        return hx
    h, l, sa = colorsys.rgb_to_hls(r, g, b)
    hd = h * 360.0
    if sa < 0.24 and l < 0.80:
        h2, s2 = p["bg_h"] / 360.0, p["bg_s"] * max(0.0, 1.0 - l * 1.25)
        r, g, b = colorsys.hls_to_rgb(h2, l, min(0.6, s2))
    elif 22 <= hd <= 62 and sa >= 0.3:
        r, g, b = colorsys.hls_to_rgb(p["acc_h"] / 360.0, min(0.92, l + (p.get("acc_l", 0.0) if l > 0.4 else 0.0)), sa)
    out = "#%02x%02x%02x" % (int(round(r * 255)), int(round(g * 255)), int(round(b * 255)))
    _TINT_CACHE[key] = out
    return out


# the button and field design that goes with each look (written in the dark look's colours; they are tinted with the look)
DESIGNS = {
    "pill": """
QPushButton { background: #1e1c18; border: 1px solid #3a352b; border-radius: 17px; padding: 7px 20px; }
QPushButton:hover { background: #2a2721; border: 1px solid #b39a55; }
QPushButton:pressed { background: #0a0a09; }
QPushButton[accent="true"], QDialogButtonBox QPushButton:default { background: #b39a55; border: 1px solid #cdb675; border-radius: 17px; color: #0a0a09; }
QPushButton[accent="true"]:hover, QDialogButtonBox QPushButton:default:hover { background: #cdb675; }
QComboBox, QLineEdit, QDoubleSpinBox, QSpinBox { border-radius: 15px; padding-left: 14px; }
QGroupBox#xaGroup { border-radius: 18px; border-left: 1px solid #4a4435; }
""",
    "flat": """
QPushButton { background: #2a2721; border: none; border-bottom: 2px solid #3a352b; border-radius: 12px; padding: 8px 18px; }
QPushButton:hover { background: #3a352b; border-bottom: 2px solid #b39a55; }
QPushButton:pressed { background: #121110; border-bottom: 2px solid #121110; }
QPushButton[accent="true"], QDialogButtonBox QPushButton:default { background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 #b39a55, stop:1 #cdb675); border: none; border-bottom: 2px solid #8f7a3e; border-radius: 12px; color: #0a0a09; }
QComboBox, QLineEdit, QDoubleSpinBox, QSpinBox { border: none; border-bottom: 2px solid #524b3a; border-radius: 10px; }
QLineEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus { border: none; border-bottom: 2px solid #b39a55; }
QGroupBox#xaGroup { border: none; border-left: none; border-top: 2px solid #b39a55; border-radius: 14px; }
""",
    "square": """
QPushButton { background: #151412; border: 1px solid #524b3a; border-radius: 3px; padding: 7px 16px; }
QPushButton:hover { background: #1e1c18; border: 1px solid #b39a55; border-left: 4px solid #b39a55; }
QPushButton:pressed { background: #0a0a09; }
QPushButton[accent="true"], QDialogButtonBox QPushButton:default { background: #b39a55; border: 1px solid #b39a55; border-radius: 3px; color: #0a0a09; font-weight: 700; }
QPushButton[accent="true"]:hover, QDialogButtonBox QPushButton:default:hover { background: #cdb675; border-left: 4px solid #e0cf94; }
QComboBox, QLineEdit, QDoubleSpinBox, QSpinBox { border-radius: 3px; border: 1px solid #524b3a; }
QGroupBox#xaGroup { border-radius: 3px; border-left: 4px solid #b39a55; }
""",
    "raised": """
QPushButton { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #3a352b, stop:1 #2a2721); border: 1px solid #121110; border-bottom: 4px solid #0a0a09; border-radius: 8px; padding: 6px 18px 4px 18px; }
QPushButton:hover { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #4a4435, stop:1 #3a352b); border-bottom: 4px solid #8f7a3e; }
QPushButton:pressed { background: #1e1c18; border-bottom: 1px solid #0a0a09; padding-top: 9px; }
QPushButton[accent="true"], QDialogButtonBox QPushButton:default { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #cdb675, stop:1 #b39a55); border: 1px solid #8f7a3e; border-bottom: 4px solid #6e5c2c; border-radius: 8px; color: #1a1608; }
QComboBox, QLineEdit, QDoubleSpinBox, QSpinBox { border-radius: 8px; border: 1px solid #121110; border-bottom: 2px solid #524b3a; }
QGroupBox#xaGroup { border-radius: 10px; }
""",
}


DESIGNS["ghost"] = """
QPushButton { background: transparent; border: 1px solid #524b3a; border-radius: 9px; padding: 7px 16px; }
QPushButton:hover { background: #1e1c18; border: 1px solid #b39a55; color: #cdb675; }
QPushButton:pressed { background: #121110; }
QPushButton[accent="true"], QDialogButtonBox QPushButton:default { background: transparent; border: 2px solid #b39a55; border-radius: 9px; color: #cdb675; font-weight: 700; }
QPushButton[accent="true"]:hover, QDialogButtonBox QPushButton:default:hover { background: #b39a55; color: #0a0a09; }
QComboBox, QLineEdit, QDoubleSpinBox, QSpinBox { background: transparent; }
"""
BUTTONS = {"": "Soft (original)", "pill": "Glassy pills", "flat": "Flat with underline", "square": "Square and technical", "raised": "Raised 3D keys", "ghost": "Outline ghost"}


# ---- canvas and density choices (each a separate menu entry; stored in the program settings)
GRIDS = {"dots": "Dots (original)", "lines": "Fine lines", "blueprint": "Blueprint", "plain": "Plain"}
WIRES = {"curved": "Curved (original)", "straight": "Straight", "angled": "Right-angled"}
DENSITIES = {"compact": "Compact", "comfortable": "Comfortable", "roomy": "Roomy"}
ICON_STEPS = (16, 20, 24, 32)            # every interface icon snaps to one of these sizes


def grid_style():
    g = SETTINGS.get("grid", "dots")
    return g if g in GRIDS else "dots"


def wire_style():
    w = SETTINGS.get("wires", "curved")
    return w if w in WIRES else "curved"


def density():
    d = SETTINGS.get("density", "comfortable")
    return d if d in DENSITIES else "comfortable"


def dscale():
    return {"compact": 0.78, "comfortable": 1.0, "roomy": 1.25}[density()]


def card_radius():
    return {"compact": 8, "comfortable": 12, "roomy": 16}[density()]


def density_qss():
    return {"compact": "QPushButton { padding: 4px 12px; } QToolButton { padding: 2px; }",
            "roomy": "QPushButton { padding: 10px 26px; } QToolButton { padding: 5px; }"}.get(density(), "")


def snap_icon(size):
    if size > 32:
        return size
    return min(ICON_STEPS, key=lambda s: abs(s - size))


def button_style():
    b = SETTINGS.get("btn", "")
    return b if b in DESIGNS else ""


def design_qss():
    return DESIGNS.get(button_style(), "")


def theme_qss(qss):
    t = theme()
    if t == "gold" or light():
        return qss
    qss = re.sub(r"#[0-9a-fA-F]{6}\b", lambda m: tint_hex(m.group(0)), qss)
    if graphite():
        qss = re.sub(r"selection-background-color:\s*#a7cc8d;", "selection-background-color:#34543f;selection-color:#f5faf4;", qss)
        qss = re.sub(r"(QProgressBar::chunk\s*\{[^}]*?background(?:-color)?:\s*)#a7cc8d", r"\1#416548", qss)
    return qss


def tc(color, alpha=None):
    """A QColor of the dark look's colour, in the current look."""
    if isinstance(color, str):
        q = QColor(tint_hex(color))
    else:
        q = QColor(tint_hex("#%02x%02x%02x" % tuple(color[:3])))
        if len(color) > 3:
            q.setAlpha(color[3])
    if alpha is not None:
        q.setAlpha(alpha)
    return q


def QApplication_instance():
    from PySide6.QtWidgets import QApplication
    return QApplication.instance()


ICON_SVG = {
    "viewfinder": '<path d="M4 9V5.5A1.5 1.5 0 0 1 5.5 4H9M15 4h3.5A1.5 1.5 0 0 1 20 5.5V9M20 15v3.5a1.5 1.5 0 0 1-1.5 1.5H15M9 20H5.5A1.5 1.5 0 0 1 4 18.5V15"/><circle cx="12" cy="12" r="2.4"/>',
    "chat": '<path d="M4 4.5h16a1.5 1.5 0 0 1 1.5 1.5v9.5a1.5 1.5 0 0 1-1.5 1.5h-8.2L7 20.5V17H4a1.5 1.5 0 0 1-1.5-1.5V6A1.5 1.5 0 0 1 4 4.5z"/><path d="M7.5 9.5h9M7.5 12.5h5.5"/>',
    "home": '<path d="M3 11.5 12 4l9 7.5"/><path d="M5.5 10v10h13V10"/><path d="M10 20v-5.5h4V20"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2.5V5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/>',
    "sunset": '<path d="M3 18h18"/><path d="M7 18a5 5 0 0 1 10 0"/><path d="M12 6.5V10M4.9 11l1.8 1.8M19.1 11l-1.8 1.8M2.5 15.5h2M19.5 15.5h2"/><path d="m10 4.5 2 2 2-2"/><path d="M8 21.5h8"/>',
    "wind": '<path d="M3 8h11a3 3 0 1 0-3-3"/><path d="M3 12.5h16a3 3 0 1 1-3 3"/><path d="M3 17h7"/>',
    "bolt": '<path d="M13 2.5 5 13.5h6l-1 8 8-11h-6z"/>',
    "window": '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M12 3v18M4 12h16"/>',
    "window_open": '<path d="M12 3v18"/><path d="M12 3 4 6v12l8 3"/><path d="M12 3h6a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-6"/>',
    "door": '<path d="M6 21V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v17"/><path d="M3 21h18"/><circle cx="15" cy="12.5" r=".9" fill="currentColor"/>',
    "tree": '<path d="M12 21v-9M12 16l-3.4-2.6M12 14l3-2.4"/><path d="M8 14.5a4.3 4.3 0 0 1-1.6-8 5.8 5.8 0 0 1 11.2 0 4.3 4.3 0 0 1-1.6 8"/>',
    "film": '<rect x="3.5" y="4.5" width="17" height="15" rx="2"/><path d="M8 4.5v15M16 4.5v15M3.5 9h4.5M3.5 15h4.5M16 9h4.5M16 15h4.5"/><path d="m10.6 9.6 3.4 2.4-3.4 2.4z"/>',
    "plan": '<path d="M3.5 3.5h17v17h-17zM3.5 10h7M14 10h6.5M10.5 10v10.5M14 3.5v6.5"/><path d="M10.5 15.5h3" stroke-dasharray="1.5 1.5"/>',
    "room": '<rect x="3.5" y="3.5" width="17" height="17" rx="2"/><path d="M3.5 12h7M14 12h6.5M10.5 12v8.5"/>',
    "check_circle": '<circle cx="12" cy="12" r="9"/><path d="m8 12.3 2.8 2.8 5.5-5.6"/>',
    "x_circle": '<circle cx="12" cy="12" r="9"/><path d="m9 9 6 6M15 9l-6 6"/>',
    "results": '<path d="M4 20V4"/><path d="M4 20h16"/><rect x="7.5" y="11" width="3" height="6" rx=".6"/><rect x="12.5" y="7" width="3" height="10" rx=".6"/><rect x="17.5" y="13" width="2.5" height="4" rx=".6"/>',
    "import": '<path d="M12 3.5v11"/><path d="m7.5 10.5 4.5 4.5 4.5-4.5"/><path d="M4 20h16"/>',
    "export": '<path d="M12 15.5v-12"/><path d="m7.5 8 4.5-4.5L16.5 8"/><path d="M4 20h16"/>',
    "cube": '<path d="M12 2.5 3.5 7.2v9.6L12 21.5l8.5-4.7V7.2z"/><path d="m3.5 7.2 8.5 4.8 8.5-4.8M12 12v9.5"/>',
    "pdf": '<path d="M6 2.5h8l5 5v14H6z"/><path d="M14 2.5v5h5"/><path d="M9 13h6M9 17h6"/>',
    "compass": '<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>',
    "north": '<path d="M12 3 7 20l5-3 5 3z"/>',
    "layers": '<path d="m12 3 9 5-9 5-9-5z"/><path d="m3 12.5 9 5 9-5"/><path d="m3 17 9 5 9-5"/>',
    "building": '<path d="M5 21V4.5a1 1 0 0 1 1-1h8a1 1 0 0 1 1 1V21"/><path d="M15 9.5h3.5a.5.5 0 0 1 .5.5v11"/><path d="M3 21h18M8.5 7.5h3M8.5 11h3M8.5 14.5h3"/>',
    "add": '<path d="M12 5v14M5 12h14"/>',
    "trash": '<path d="M4 7h16M9.5 7V4h5v3M6.5 7l1 13.5h9l1-13.5M10 11v6M14 11v6"/>',
    "save": '<path d="M5 3.5h11l3.5 3.5v13.5H5z"/><path d="M8 3.5v5h7v-5M8 20.5v-7h8v7"/>',
    "folder": '<path d="M3 6.5h6l2 2.2h10V19H3z"/>',
    "file_plus": '<path d="M6 2.5h8l5 5v14H6z"/><path d="M14 2.5v5h5M12.5 11.5v6M9.5 14.5h6"/>',
    "refresh": '<path d="M20 11.5a8 8 0 1 0-2.3 5.7"/><path d="M20.5 4v7.5H13"/>',
    "edit": '<path d="m4 20 1-4.5L16.5 4a2 2 0 0 1 3 3L8 18.5z"/><path d="m14.5 6 3.5 3.5"/>',
    "clipboard": '<rect x="6" y="4.5" width="12" height="16.5" rx="2"/><path d="M9 4.5h6V3H9zM9 11h6M9 15h4"/>',
    "image": '<rect x="3.5" y="4.5" width="17" height="15" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="m4 18 5-5 3.5 3.5 3-3 4.5 4.5"/>',
    "eye": '<path d="M2.5 12s3.6-6.5 9.5-6.5 9.5 6.5 9.5 6.5-3.6 6.5-9.5 6.5S2.5 12 2.5 12z"/><circle cx="12" cy="12" r="2.8"/>',
    "play": '<path d="M7 4.5v15l12-7.5z"/>',
    "search": '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m15.5 15.5 5 5"/>',
    "wall": '<rect x="3.5" y="4" width="17" height="16" rx="1.5"/><path d="M3.5 9.3h17M3.5 14.7h17M9.5 4v5.3M15.5 9.3v5.4M9.5 14.7V20"/>',
    "roof": '<path d="M2.5 12.5 12 4l9.5 8.5"/><path d="M5.5 10.5V20h13v-9.5"/>',
    "floor": '<path d="M3 20h18"/><path d="M5 20v-3h14v3"/><path d="M8 14.5V9h8v5.5"/>',
    "thermo": '<path d="M10 14.5V5a2 2 0 0 1 4 0v9.5a4 4 0 1 1-4 0z"/><path d="M12 9v8"/>',
    "drop": '<path d="M12 3s6 6.2 6 10.5a6 6 0 0 1-12 0C6 9.2 12 3 12 3z"/>',
    "shield": '<path d="M12 3 4.5 6v5.5c0 4.7 3.1 8.2 7.5 9.5 4.4-1.3 7.5-4.8 7.5-9.5V6z"/><path d="m8.8 12.2 2.4 2.4 4-4.4"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.8v.2"/>',
    "warning": '<path d="M12 3.5 2.8 19.5h18.4z"/><path d="M12 10v4.5M12 17v.3"/>',
    "settings": '<path d="M4 7h9M17 7h3M4 17h3M11 17h9"/><circle cx="15" cy="7" r="2"/><circle cx="9" cy="17" r="2"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
    "lightvent": '<rect x="3.5" y="9" width="12" height="12" rx="1.6"/><path d="M9.5 9v12M3.5 15h12"/><circle cx="18" cy="6" r="2.6"/><path d="M18 1.5v1M18 9.5v1M22.5 6h-1M13.5 6h1M21 3l-.7.7M15.7 8.3 15 9M21 9l-.7-.7M15.7 3.7 15 3"/>',
    "copy": '<rect x="8" y="8" width="12" height="12" rx="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2"/>',
    "tag": '<path d="M3.5 12.2V4.5a1 1 0 0 1 1-1h7.7l8.3 8.3a1.4 1.4 0 0 1 0 2l-6.2 6.2a1.4 1.4 0 0 1-2 0z"/><circle cx="8.3" cy="8.3" r="1.3"/>',
    "ruler": '<path d="m3.5 16.5 13-13 4 4-13 13z"/><path d="m7 13 2 2M10 10l1.5 1.5M13 7l2 2"/>',
    "close": '<path d="M6 6l12 12M18 6 6 18"/>',
    "user": '<circle cx="12" cy="8" r="3.5"/><path d="M5 20.5c.8-4 3.6-6 7-6s6.2 2 7 6"/>',
    "pin": '<path d="M12 21s7-6.2 7-11.5a7 7 0 0 0-14 0C5 14.8 12 21 12 21z"/><circle cx="12" cy="9.5" r="2.5"/>',
    "calc": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M8.5 7.5h7"/><path d="M8.5 12h.01M12 12h.01M15.5 12h.01M8.5 16h.01M12 16h.01M15.5 16h.01" stroke-width="2.4"/>',
    "stairs": '<path d="M3 20h4v-4h4v-4h4V8h6"/><path d="M3 20h18"/>',
    "orientation": '<circle cx="12" cy="12" r="8.5"/><path d="M12 3.5v2.5M12 18v2.5M3.5 12H6M18 12h2.5"/><path d="m12 7.5 2.2 4.5H9.8z" fill="currentColor"/>',
    "glass": '<rect x="5" y="3" width="14" height="18" rx="1.5"/><path d="m9 8 6-2.5M9 13.5l6-2.5"/>',
    "leaf": '<path d="M5 19c0-8 4-13.5 14-14.5 0 9-5 14.5-12.5 14.5"/><path d="M5 19c2.5-4 5-6.5 9-8.5"/>',
    "land": '<path d="M4 8.5 11 4l9 4.5-1.5 9L11 20.5 4.5 17z"/><path d="M8 11.5h6M8 15h4" stroke-dasharray="1.6 1.6"/>',
    "mail": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3.5 7 8.5 6 8.5-6"/>',
    "board": '<rect x="3.5" y="4" width="5" height="16" rx="1.3"/><rect x="10" y="4" width="5" height="10" rx="1.3"/><rect x="16.5" y="4" width="4" height="13" rx="1.3"/>',
    "star": '<path d="m12 3.5 2.6 5.4 5.9.8-4.3 4.1 1 5.9L12 16.9l-5.2 2.8 1-5.9-4.3-4.1 5.9-.8z"/>',
}


def icon_svg(name, color="#eceef0", stroke=1.8):
    if _UT.ACTIVE[0] is not None:                       # the icons the person swapped or made finer or bolder (Appearance > Colours > Icons)
        name = _UT.ICON_ALIAS.get(name, name)
        stroke = stroke * _UT.ICON_WEIGHT[0]
    if color == "#eceef0" and light():
        color = "#2a2721"
    if graphite():
        color = tint_hex(color)
    body = ICON_SVG.get(name, ICON_SVG["info"]).replace("currentColor", color)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="%s" '
            'stroke-width="%s" stroke-linecap="round" stroke-linejoin="round">%s</svg>' % (color, stroke, body))


ICON_SVG.update({
    "upscale": '<path d="M14 4h6v6M20 4l-7 7"/><path d="M10 20H4v-6M4 20l7-7"/>',
    "vupscale": '<rect x="3" y="5.5" width="18" height="13" rx="2"/><path d="M12 15.5v-7M8.8 11.5 12 8.3l3.2 3.2"/>',
    "camera": '<path d="M4 8h3l1.5-2h7L17 8h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z"/><circle cx="12" cy="13" r="3.4"/>',
    "grid": '<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>',
    "crop": '<path d="M7 3v14h14"/><path d="M3 7h14v14"/>',
    "sliders": '<path d="M4 7h9M19 7h1M4 17h1M11 17h9"/><circle cx="16" cy="7" r="2.3"/><circle cx="8" cy="17" r="2.3"/>',
    "expand": '<rect x="8" y="8" width="8" height="8" rx="1.2"/><path d="M12 2.8v2.6M12 18.6v2.6M2.8 12h2.6M18.6 12h2.6"/><path d="m10.6 4.4 1.4-1.6 1.4 1.6M10.6 19.6l1.4 1.6 1.4-1.6M4.4 10.6 2.8 12l1.6 1.4M19.6 10.6l1.6 1.4-1.6 1.4"/>',
    "cutout": '<circle cx="12" cy="12" r="8.5" stroke-dasharray="2.6 2.4"/><circle cx="12" cy="10" r="2.4"/><path d="M7.6 17.4c.8-2.3 2.4-3.4 4.4-3.4s3.6 1.1 4.4 3.4"/>',
    "chip": '<rect x="7" y="7" width="10" height="10" rx="1.6"/><path d="M10 3.5V7M14 3.5V7M10 17v3.5M14 17v3.5M3.5 10H7M3.5 14H7M17 10h3.5M17 14h3.5"/><path d="M10.2 12h3.6"/>',
    "tracks": '<rect x="3" y="6" width="9" height="4.2" rx="1.2"/><rect x="14" y="6" width="7" height="4.2" rx="1.2"/><rect x="3" y="13.8" width="5" height="4.2" rx="1.2"/><rect x="10" y="13.8" width="11" height="4.2" rx="1.2"/>',
    "target": '<circle cx="11" cy="11" r="6.2"/><circle cx="11" cy="11" r="1.6"/><path d="M11 2.8v2.4M11 16.8v2.4M2.8 11h2.4M16.8 11h2.4"/><path d="m15.8 15.8 4.7 4.7"/>',
    "zoomin": '<circle cx="10.5" cy="10.5" r="6.5"/><path d="m20 20-4.9-4.9M10.5 7.8v5.4M7.8 10.5h5.4"/>',
    "lastframe": '<rect x="3" y="5" width="14" height="14" rx="2"/><path d="M21 8.5v7"/><path d="m8.2 9.2 4 2.8-4 2.8z"/>',
    "redo": '<rect x="3.5" y="3.5" width="17" height="17" rx="2.5" stroke-dasharray="3.2 2.6"/><path d="M15.4 10A4 4 0 1 0 15.8 13.6"/><path d="M15.8 6.9V10.2h-3.3"/>',
    "bot": '<rect x="5" y="8.5" width="14" height="11" rx="3.2"/><path d="M12 4.5v4M9.2 13.2h.01M14.8 13.2h.01M9.6 16.4h4.8"/><circle cx="12" cy="3.4" r="1"/><path d="M3 13v3M21 13v3"/>',
    "site": '<path d="M2.5 20.5h19"/><path d="M5 20.5V12l5-2.8v11.3"/><path d="M10 20.5V8.5l9 3.5v8.5"/><path d="M13 15h2.2M13 18h2.2M7 14.5h.01M7 17.5h.01"/>',
    "roomview": '<path d="M3 8 12 4l9 4v8l-9 4-9-4z"/><path d="M3 8l9 4 9-4M12 12v8"/><circle cx="12" cy="12" r="1.3"/>',
    "match": '<rect x="3" y="5.5" width="12" height="9" rx="1.6"/><rect x="9" y="9.5" width="12" height="9" rx="1.6"/>',
    "monitor": '<rect x="3" y="4" width="18" height="12.5" rx="2"/><path d="M8 20.5h8M12 16.5v4"/>',
    "combine": '<rect x="3" y="7" width="7.5" height="10" rx="1.6"/><rect x="13.5" y="7" width="7.5" height="10" rx="1.6"/><path d="M10.5 12h3"/>',
    "text": '<path d="M5 6.5V5h14v1.5M12 5v14M9 19h6"/>',
    "list": '<path d="M9 6.5h11M9 12h11M9 17.5h11"/><path d="M4.2 6.5h.01M4.2 12h.01M4.2 17.5h.01"/>',
    "note": '<path d="M5 4h14a1 1 0 0 1 1 1v9l-6 6H5a1 1 0 0 1-1-1V5a1 1 0 0 1 1-1z"/><path d="M14 20v-5a1 1 0 0 1 1-1h5"/>',
    "sound": '<path d="M4 10v4h3.5L12 18V6L7.5 10z"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/>',
    "dof": '<circle cx="9" cy="12" r="5.5"/><circle cx="9" cy="12" r="1.8"/><path d="M17.5 7.5v9M20.5 9.5v5"/>',
    "lensfx": '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="4.4"/><path d="M5.5 5.5l3 3M18.5 5.5l-3 3"/><path d="M16 4.2l.6 1.4 1.4.6-1.4.6-.6 1.4-.6-1.4-1.4-.6 1.4-.6z"/>',
    "fit": '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/><rect x="8" y="8.5" width="8" height="7" rx="1"/>',
    "film_cut": '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 4v16M17 4v16M3 9h4M3 15h4M17 9h4M17 15h4"/>',
})


_ICON_CACHE = {}


def _screen_scale():
    """How many device pixels a screen has per point (a big 4K screen at 150 % has 1.5: icons are drawn for the next whole number so they stay sharp)."""
    try:
        import math
        from PySide6.QtGui import QGuiApplication
        return max(r for r in [math.ceil(s.devicePixelRatio() - 0.01) for s in QGuiApplication.screens()] + [2])
    except Exception:
        return 2


def icon_pixmap(name, color="#eceef0", size=18, scale=2):
    size = snap_icon(size)
    scale = min(4, max(scale, _screen_scale()))
    key = (name, color, size, light(), scale)
    if key in _ICON_CACHE:
        return _ICON_CACHE[key]
    from PySide6.QtGui import QPixmap
    pm = QPixmap(size * scale, size * scale)
    pm.fill(Qt.GlobalColor.transparent)
    try:
        from PySide6.QtSvg import QSvgRenderer
        r = QSvgRenderer(icon_svg(name, color, 2.1 if size <= 20 else 1.9 if size <= 32 else 1.5).encode("utf-8"))      # one optical weight: thicker when small, finer when big
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r.render(p)
        p.end()
    except Exception:
        pass
    pm.setDevicePixelRatio(float(scale))
    _ICON_CACHE[key] = pm
    return pm


def make_icon(name, color="#eceef0", size=18):
    from PySide6.QtGui import QIcon
    ic = QIcon()
    ic.addPixmap(icon_pixmap(name, color, size), QIcon.Mode.Normal)
    ic.addPixmap(icon_pixmap(name, "#ffffff", size), QIcon.Mode.Selected)
    ic.addPixmap(icon_pixmap(name, "#6b7179", size), QIcon.Mode.Disabled)
    return ic


LOGO_B64 = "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"


_LOGO_CACHE = {}


def logo_pixmap():
    """The MOT logo (lime slashes), transparent background."""
    pm = _LOGO_CACHE.get("mot")
    if pm is None:
        import base64
        from PySide6.QtGui import QPixmap
        pm = QPixmap()
        pm.loadFromData(base64.b64decode(LOGO_B64), "PNG")
        _LOGO_CACHE["mot"] = pm
    return pm


def app_icon():
    """Window/taskbar icon: the logo itself."""
    from PySide6.QtGui import QIcon
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPixmap
    icon = QIcon()
    for size in (16, 20, 24, 32, 40, 48, 64, 128, 256):
        square = QPixmap(size,size)
        square.fill(Qt.GlobalColor.transparent)
        painter = QPainter(square)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#141619"))
        painter.drawRoundedRect(0,0,size,size,size*.21,size*.21)
        edge = round(size*.86)
        painter.drawPixmap(round(size*.09),round((size-edge*.75)/2),edge,round(edge*.75),logo_pixmap())
        painter.end()
        icon.addPixmap(square)
    return icon


STUDIO_QSS = """
* { font-family: 'Segoe UI Variable Text', 'Segoe UI', 'Inter', 'SF Pro Text', Arial; font-size: 13px;
    color: #eceef0; outline: 0; }
QMainWindow, QWidget#glassInner, QTabWidget, QStackedWidget { background: transparent; }
QDialog, QMessageBox, QProgressDialog { background: #0d0d0c; }
QLabel { background: transparent; }
QGroupBox#xaGroup { background: #151412; border: 1px solid #4a4435; border-left: 3px solid #b39a55; border-radius: 12px;
    margin-top: 16px; padding-top: 14px; }
QGroupBox#xaGroup::title { subcontrol-origin: margin; subcontrol-position: top left; left: 14px;
    padding: 2px 12px; background: #b39a55; border-radius: 8px; font-weight: 700; font-size: 13px; color: #1a1608; }
QLabel#xaSub { color: #b0b6be; }

QTabWidget::pane { border: none; background: transparent; top: 6px; }
QTabBar { background: transparent; }
QTabBar::tab { background: transparent; border: 1px solid transparent; border-radius: 9px;
    padding: 8px 20px; margin: 0 6px 4px 0; color: #b0b6be; font-weight: 500; }
QTabBar::tab:hover { background: #1e1c18; color: #eceef0; }
QTabBar::tab:selected { background: #1e1c18; border: 1px solid #3a352b; color: #ffffff; font-weight: 700;
    border-bottom: 2px solid #b39a55; }

QPushButton { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #2a2721, stop:1 #1e1c18); border: 1px solid #3a352b; border-radius: 9px; padding: 7px 16px;
    font-weight: 500; }
QPushButton:hover { background: #3a352b; border: 1px solid #b39a55; }
QPushButton:pressed { background: #121110; }
QPushButton:disabled { color: #858b94; background: #151412; }
QPushButton[accent="true"] { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #cdb675, stop:1 #b39a55); border: 1px solid #b39a55; color: #1a1608;
    font-weight: 700; padding: 10px 22px; font-size: 14px; }
QPushButton[accent="true"]:hover { background: #cdb675; border: 1px solid #cdb675; }
QPushButton[flag="true"] { background: #4a3a1c; border: 1px solid #c8932f; color: #ffd98a; }
QDialogButtonBox { padding-top: 12px; }
QDialogButtonBox QPushButton { min-width: 88px; }
QDialogButtonBox QPushButton:default { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #cdb675, stop:1 #b39a55); border: 1px solid #b39a55; color: #1a1608; font-weight: 700; }
QDialogButtonBox QPushButton:default:hover { background: #cdb675; border: 1px solid #cdb675; }
QMessageBox QLabel#qt_msgbox_label { font-size: 14px; font-weight: 600; min-width: 340px; padding: 4px 6px 2px 6px; }
QMessageBox QLabel#qt_msgbox_informativelabel { color: #b0b6be; min-width: 340px; padding: 0 6px; }
QInputDialog QLabel, QProgressDialog QLabel { padding: 2px 4px; }

QTableWidget { background: #121110; alternate-background-color: #151412; gridline-color: transparent;
    border: 1px solid #3a352b; border-radius: 12px; selection-background-color: transparent;
    selection-color: white; }
QTableWidget::item { padding: 6px 10px; border-bottom: 1px solid #2a2721; }
QTableWidget::item:selected { background: transparent; color: white; }
QHeaderView { background: transparent; }
QHeaderView::section { background: #151412; color: #b8bec6; border: none; border-bottom: 2px solid #b39a55;
    padding: 11px 8px; font-weight: 600; font-size: 12px; }
QHeaderView::section:vertical { border-bottom: 1px solid #2a2721; padding: 6px; font-weight: 500; color: #8a9099; }
QTableCornerButton::section { background: #151412; border: none; }

QLineEdit, QPlainTextEdit, QTextEdit, QDoubleSpinBox, QSpinBox { background: #0a0a09; border: 1px solid #524b3a;
    border-radius: 10px; padding: 5px 11px; selection-background-color: #b39a55; }
QLineEdit:focus, QPlainTextEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus { border: 1px solid #b39a55; }
QAbstractSpinBox { padding-right: 20px; }
QAbstractSpinBox::up-button { subcontrol-origin: border; subcontrol-position: top right; width: 18px; border: none; background: transparent; margin-top: 2px; }
QAbstractSpinBox::down-button { subcontrol-origin: border; subcontrol-position: bottom right; width: 18px; border: none; background: transparent; margin-bottom: 2px; }
QAbstractSpinBox::up-arrow { image: url(@UP@); width: 9px; height: 9px; }
QAbstractSpinBox::down-arrow { image: url(@DOWN@); width: 9px; height: 9px; }
QTableWidget QLineEdit, QTableWidget QSpinBox, QTableWidget QDoubleSpinBox { border-radius: 5px; background: #0a0a09; color: #eceef0; padding: 0px 6px; min-height: 26px; }
QComboBox { background: #1e1c18; border: 1px solid #3a352b; border-radius: 9px; padding: 5px 14px; }
QComboBox:hover { background: #3a352b; border: 1px solid #524b3a; }
QComboBox:focus { border: 1px solid #b39a55; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox QAbstractItemView { background: #151412; border: 1px solid #3a352b; border-radius: 8px; padding: 4px;
    selection-background-color: #b39a55; }

QCheckBox { background: transparent; spacing: 9px; }
QCheckBox::indicator { width: 19px; height: 19px; border-radius: 6px; border: 1px solid #524b3a; background: #121110; }
QCheckBox::indicator:hover { border: 1px solid #8a9099; }
QCheckBox::indicator:checked { background: #b39a55; border: 1px solid #b39a55; image: url(@TICK@); }
QCheckBox::indicator:checked:hover { background: #e0cf94; border: 1px solid #e0cf94; }
QRadioButton { background: transparent; spacing: 9px; }
QRadioButton::indicator { width: 19px; height: 19px; border-radius: 10px; border: 1px solid #524b3a; background: #121110; }
QRadioButton::indicator:hover { border: 1px solid #8a9099; }
QRadioButton::indicator:checked { border: 6px solid #b39a55; background: #0a0a09; }
QSlider::groove:horizontal { height: 6px; border-radius: 3px; background: #3a352b; }
QSlider::sub-page:horizontal { background: #b39a55; border-radius: 3px; }
QSlider::handle:horizontal { background: #eceef0; border: 2px solid #b39a55; width: 14px; height: 14px; margin: -6px 0; border-radius: 9px; }
QProgressBar { border: none; border-radius: 6px; background: #1e1c18; text-align: center; min-height: 12px; }
QProgressBar::chunk { background: #b39a55; border-radius: 6px; }

QMenuBar { background: #0a0a09; color: #eceef0; padding: 3px 8px; border-bottom: 1px solid #2a2721; }
QMenuBar::item { background: transparent; padding: 6px 14px; border-radius: 7px; }
QMenuBar::item:selected { background: #1e1c18; }
QMenu { background: #151412; border: 1px solid #3a352b; border-radius: 10px; padding: 6px; }
QMenu::item { padding: 8px 26px; border-radius: 7px; }
QMenu::item:selected { background: #b39a55; color: #1a1608; }
QMenu::separator { height: 1px; background: #3a352b; margin: 6px 10px; }

QStatusBar { background: #0a0a09; color: #d8c488; border-top: 1px solid #2a2721; }
QToolTip { background: #151412; color: #eceef0; border: 1px solid #524b3a; border-radius: 7px; padding: 6px 8px; }
QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
QSpinBox { min-width: 70px; }
QTableWidget QPushButton:focus { border: 1px solid #b39a55; }
QTableWidget QPushButton { padding: 2px 12px; border-radius: 8px; text-align: left; font-weight: 500; }
QTableWidget QComboBox { padding: 2px 12px; border-radius: 8px; min-height: 22px; }
QTableWidget QCheckBox { margin-left: 14px; }
QScrollBar:vertical { background: transparent; width: 12px; margin: 3px; }
QScrollBar::handle:vertical { background: #3a352b; border-radius: 5px; min-height: 34px; }
QScrollBar::handle:vertical:hover { background: #4a4435; }
QScrollBar:horizontal { background: transparent; height: 12px; margin: 3px; }
QScrollBar::handle:horizontal { background: #3a352b; border-radius: 5px; min-width: 34px; }
QScrollBar::handle:horizontal:hover { background: #4a4435; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }
"""


def _arrow_png(up):
    """a small grey chevron for the up / down buttons of number boxes; returns its path"""
    from PySide6.QtGui import QPixmap
    path = os.path.join(tempfile.gettempdir(), "mcp_lv_spin_%s.png" % ("up" if up else "down"))
    pm = QPixmap(36, 36)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(150, 156, 165), 5)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    y0, y1 = (24, 12) if up else (12, 24)
    p.drawPolyline([QPointF(8, y0), QPointF(18, y1), QPointF(28, y0)])
    p.end()
    pm.save(path, "PNG")
    return path.replace("\\", "/")


def _tick_png():
    """Write a contrasting check mark image for ticked boxes; returns its path."""
    from PySide6.QtGui import QPixmap
    path = os.path.join(tempfile.gettempdir(), "mot_graphite_tick.png" if graphite() else "mcp_lv_tick.png")
    pm = QPixmap(40, 40)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor("#14170e") if graphite() else QColor(255, 255, 255), 5)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.drawPolyline([QPointF(10, 21), QPointF(17, 28), QPointF(30, 12)])
    p.end()
    pm.save(path, "PNG")
    return path.replace("\\", "/")


_LIGHT_MAP = [("#0d0d0c", "#f1f2f4"), ("#151412", "#ffffff"), ("#121110", "#f8f9fa"), ("#0a0a09", "#ffffff"),
              ("#1e1c18", "#e9ebee"), ("#2a2721", "#e1e4e8"), ("#3a352b", "#d9dde2"), ("#121110", "#cfd4da"),
              ("#3a352b", "#d0d4da"), ("#3a352b", "#c3c9d0"), ("#524b3a", "#a9b0b8"), ("#4a4435", "#98a0a9"),
              ("#6b7179", "#8f969e"), ("#8a9099", "#6b727b"), ("#9aa0a8", "#5c636b"), ("#eceef0", "#151412"),
              ("#4a3a1c", "#fff0d2"), ("#ffd98a", "#7a4f00"), ("#c8932f", "#d9a441"), ("#d8c488", "#8f7a3e"),
              ("#121110", "#e9ebee"), ("#121110", "#dde0e4"), ("#1e1c18", "#c3c9d0"),
              ("#e8e8ec", "#151412"), ("#3fbf6b", "#1b7f3b"), ("#5fd38a", "#1b7f3b"), ("#ff7b8b", "#8f7a3e"),
              ("#b8bec6", "#4a525c"), ("#9aa0a6", "#5c636b"), ("#ff6b6b", "#8f7a3e"), ("#ffb454", "#a85f00"), ("#e0a030", "#a86800"),
              ("#5ecb8a", "#1b7f3b"), ("#ff9a9a", "#8f7a3e"), ("#b0b6be", "#524b3a"), ("#c4cad2", "#524b3a"), ("#aab0b8", "#524b3a"),
              ("#d8932f", "#b0740f"), ("#d9a21b", "#a67800"), ("#e0a020", "#a67800")]


def light_qss(qss):
    for a_, b_ in _LIGHT_MAP:
        qss = qss.replace(a_, b_)
    # white on the selected tab would vanish on the light card
    qss = re.sub(r"(QTabBar::tab:selected \{[^}]*?)color: #ffffff;", r"\1color: #111111;", qss)
    return qss


def mode_palette(app=None):
    """The colours Qt uses behind the style sheet (page backgrounds, plain labels, lists), set to the program's own light or dark look.
    Without this they follow Windows' own setting, so dark mode on a light Windows showed white pages with pale, unreadable labels."""
    try:
        from PySide6.QtGui import QPalette
        app = app or QApplication_instance()
        if app is None:
            return
        dark = not light()
        c = (dict(win="#0d0d0c", text="#eceef0", base="#121110", alt="#151412", btn="#1e1c18", tip="#24262b", mute="#858b94",
                  light="#3a352b", mid="#2a2721", dk="#0f1012", link="#ff6b7d")
             if dark else
             dict(win="#f3f4f6", text="#151412", base="#ffffff", alt="#f6f7f9", btn="#ffffff", tip="#ffffff", mute="#8a8f98",
                  light="#ffffff", mid="#c9ccd2", dk="#9aa0a8", link="#b0102a"))
        if dark:
            c = {k: tint_hex(v) for k, v in c.items()}
        pal = QPalette()
        R = QPalette.ColorRole
        for role, key in ((R.Window, "win"), (R.WindowText, "text"), (R.Base, "base"), (R.AlternateBase, "alt"), (R.Text, "text"),
                          (R.Button, "btn"), (R.ButtonText, "text"), (R.ToolTipBase, "tip"), (R.ToolTipText, "text"), (R.PlaceholderText, "mute"),
                          (R.Light, "light"), (R.Midlight, "light"), (R.Mid, "mid"), (R.Dark, "dk"), (R.Shadow, "dk"), (R.Link, "link"),
                          (R.BrightText, "text")):
            pal.setColor(role, QColor(c[key]))
        pal.setColor(R.Highlight, QColor("#34543f" if graphite() else tint_hex("#b39a55")))
        pal.setColor(R.HighlightedText, QColor("#f5faf4" if graphite() else tint_hex("#1a1608")))
        G = QPalette.ColorGroup.Disabled
        for role in (R.WindowText, R.Text, R.ButtonText):
            pal.setColor(G, role, QColor(c["mute"]))
        app.setPalette(pal)
        try:
            app.styleHints().setColorScheme(Qt.ColorScheme.Dark if dark else Qt.ColorScheme.Light)
        except Exception:
            pass
    except Exception:
        pass


GRAPHITE_QSS = '''
QMainWindow#rsMain, QWidget#studioPage { background:#101215; }
QFrame#studioHeader { background:#141619; border-bottom:1px solid #303339; }
QFrame#studioHeader QPushButton { padding:5px 10px; border-radius:6px; }
QPushButton { background:#24272c; border:1px solid #363a42; border-radius:6px; padding:6px 12px; }
QPushButton:hover { background:#30343a; border-color:#626b75; }
QPushButton:pressed { background:#101114; }
QPushButton[accent="true"], QPushButton#run, QDialogButtonBox QPushButton:default {
 background:#a7cc8d; color:#14170e; border:1px solid #a7cc8d; font-weight:650; padding:7px 14px; border-radius:6px; }
QPushButton[accent="true"]:hover,QPushButton#run:hover { background:#bdddaa; color:#11150c; }
QPushButton:disabled { color:#818895; background:#1d2024; border-color:#303339; }
QPushButton:checked,QToolButton:checked { background:#293f32; color:#a7cc8d; border-color:#416548; }
QComboBox,QLineEdit,QSpinBox,QDoubleSpinBox,QPlainTextEdit,QTextEdit { background:#101215; border:1px solid #373c44; border-radius:6px; selection-background-color:#34543f; selection-color:white; }
QLineEdit:focus,QComboBox:focus,QPlainTextEdit:focus,QTextEdit:focus,QPushButton:focus { border-color:#89b677; }
QGroupBox#xaGroup { background:#191b1f; border:1px solid #303339; border-radius:8px; }
QGroupBox#xaGroup::title { background:#24272c; color:#edeef1; padding:3px 10px; border-radius:5px; }
QToolTip { background:#22252a; color:#edeef1; border:1px solid #454951; padding:5px; }
QProgressBar { border:1px solid #303339; background:#101215; color:#edeef1; border-radius:5px; }
QProgressBar::chunk { background:#416548; border-radius:4px; }
QScrollBar::handle:vertical,QScrollBar::handle:horizontal { background:#464d58; border-radius:4px; }
QScrollBar::handle:vertical:hover,QScrollBar::handle:horizontal:hover { background:#68717d; }
QTabBar::tab:selected { color:#a7cc8d; border-bottom:2px solid #a7cc8d; background:#22252a; }
QMenuBar,QStatusBar {background:#101114;}
QMenu::item:selected,QAbstractItemView::item:selected,QTableWidget::item:selected,QListWidget::item:selected {background:#34543f; color:#f5faf4;}
QAbstractItemView,QComboBox QAbstractItemView,QTableWidget {selection-background-color:#34543f; selection-color:#f5faf4;}
QPushButton[tool]:checked,QPushButton[tool]:checked:hover {background:#34543f; border-color:#89b677; color:#f5faf4;}
QPushButton[accent="true"]:disabled,QPushButton#run:disabled {background:#303a34; border-color:#414e46; color:#b8c4bb;}
QHeaderView::section {background:#23262b;color:#bbc2ca;border:0;padding:6px;}
QSlider::groove:horizontal {background:#41464e;height:4px;border-radius:2px;}
QSlider::sub-page:horizontal {background:#a7cc8d;}
QSlider::handle:horizontal {background:#a7cc8d;width:12px;margin:-4px 0;border-radius:6px;}
QFrame#cutPanel { background:#191b1f; border:1px solid #303339; border-radius:7px; }
QLabel#cutTitle {font-weight:650;font-size:14px;}
QLabel#cutMuted {color:#aab1bb;font-size:12px;}
QLabel#timecode {color:#a7cc8d;font-family:Consolas;font-size:13px;}
QPushButton#cutTool {padding:5px 9px;font-size:12px;}
QListWidget#footage {background:transparent;border:0;outline:0;}
QListWidget#footage::item {border:1px solid transparent;border-radius:5px;padding:3px;}
QListWidget#footage::item:selected {background:#293f32;border-color:#a7cc8d;color:#a7cc8d;}
'''
