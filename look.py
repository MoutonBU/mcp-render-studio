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


# The mark itself always retains its original gold. Only interface colours change.
GRAPHITE = {
    "#1b1a17":"#191b1f", "#24211c":"#22252a", "#e8d28a":"#d3f879", "#0e0d0c":"#101215", "#2a2518":"#344127", "#4a6a8a":"#304151",
    "#0a0a09":"#101114", "#0d0d0c":"#0d0f11", "#121110":"#141619",
    "#151412":"#191b1f", "#171510":"#101215", "#1e1c18":"#22252a",
    "#2a2721":"#303339", "#2d2a21":"#2f333b", "#3a352b":"#3b4048",
    "#4a4435":"#3c4149", "#524b3a":"#494e57", "#6f6140":"#555f63",
    "#b39a55":"#d3f879", "#cdb675":"#defb98", "#c9b36e":"#d3f879",
    "#e0cf94":"#dcf8a0", "#8f7a3e":"#a7c95b", "#1a1608":"#14170e",
    "#d9c27a":"#d3f879", "#d8c27a":"#d3f879", "#d8c488":"#bac2cd",
    "#2e2818":"#2d3823", "#3a3320":"#39472b", "#26221a":"#272d27",
    "#f3ecd5":"#eeffe0", "#9a8446":"#c4e581", "#80ddc7":"#d3f879",
    "#88dec9":"#d3f879", "#275a68":"#39472b", "#23262b":"#191b1f",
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
    return re.sub(r"#[0-9a-fA-F]{6}\b", lambda m: tint_hex(m.group(0)), qss)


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
    """The MOT logo (gold hexagon with the white M), transparent background."""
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
    return QIcon(logo_pixmap())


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
    """Write a small white check mark image for ticked boxes; returns its path."""
    from PySide6.QtGui import QPixmap
    path = os.path.join(tempfile.gettempdir(), "mcp_lv_tick.png")
    pm = QPixmap(40, 40)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(QColor(255, 255, 255), 5)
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
        pal.setColor(R.Highlight, QColor(tint_hex("#b39a55")))
        pal.setColor(R.HighlightedText, QColor(tint_hex("#1a1608")))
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
 background:#d3f879; color:#14170e; border:1px solid #d3f879; font-weight:650; padding:7px 14px; border-radius:6px; }
QPushButton[accent="true"]:hover,QPushButton#run:hover { background:#e2ff9f; color:#11150c; }
QPushButton:disabled { color:#818895; background:#1d2024; border-color:#303339; }
QPushButton:checked,QToolButton:checked { background:#344127; color:#d3f879; border-color:#586d35; }
QComboBox,QLineEdit,QSpinBox,QDoubleSpinBox,QPlainTextEdit,QTextEdit { background:#101215; border:1px solid #373c44; border-radius:6px; selection-background-color:#40532e; selection-color:white; }
QLineEdit:focus,QComboBox:focus,QPlainTextEdit:focus,QTextEdit:focus,QPushButton:focus { border-color:#a7c95b; }
QGroupBox#xaGroup { background:#191b1f; border:1px solid #303339; border-radius:8px; }
QTabBar::tab:selected { color:#d3f879; border-bottom:2px solid #d3f879; background:#22252a; }
QMenuBar,QStatusBar {background:#101114;}
QMenu::item:selected,QAbstractItemView::item:selected {background:#39472b; color:#ecffd0;}
QHeaderView::section {background:#23262b;color:#bbc2ca;border:0;padding:6px;}
QSlider::groove:horizontal {background:#41464e;height:4px;border-radius:2px;}
QSlider::sub-page:horizontal {background:#d3f879;}
QSlider::handle:horizontal {background:#d3f879;width:12px;margin:-4px 0;border-radius:6px;}
QFrame#cutPanel { background:#191b1f; border:1px solid #303339; border-radius:7px; }
QLabel#cutTitle {font-weight:650;font-size:14px;}
QLabel#cutMuted {color:#aab1bb;font-size:12px;}
QLabel#timecode {color:#d3f879;font-family:Consolas;font-size:13px;}
QPushButton#cutTool {padding:5px 9px;font-size:12px;}
QListWidget#footage {background:transparent;border:0;outline:0;}
QListWidget#footage::item {border:1px solid transparent;border-radius:5px;padding:3px;}
QListWidget#footage::item:selected {background:#344127;border-color:#d3f879;color:#d3f879;}
'''
