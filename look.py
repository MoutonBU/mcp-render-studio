"""The program's look: the same colours, style sheet, logo and icons as the MCP Practice Suite (taken from it unchanged)."""
import os
import re
import tempfile

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen

import ui_theme as _UT

SETTINGS = {}          # set by the program: "mode" is "dark" or "light"


def light():
    return SETTINGS.get("mode", "dark") == "light"


def QApplication_instance():
    from PySide6.QtWidgets import QApplication
    return QApplication_instance()


ICON_SVG = {
    "chat": '<path d="M4 4.5h16a1.5 1.5 0 0 1 1.5 1.5v9.5a1.5 1.5 0 0 1-1.5 1.5h-8.2L7 20.5V17H4a1.5 1.5 0 0 1-1.5-1.5V6A1.5 1.5 0 0 1 4 4.5z"/><path d="M7.5 9.5h9M7.5 12.5h5.5"/>',
    "home": '<path d="M3 11.5 12 4l9 7.5"/><path d="M5.5 10v10h13V10"/><path d="M10 20v-5.5h4V20"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2.5V5M12 19v2.5M2.5 12H5M19 12h2.5M5.3 5.3l1.8 1.8M16.9 16.9l1.8 1.8M5.3 18.7l1.8-1.8M16.9 7.1l1.8-1.8"/>',
    "sunset": '<path d="M3 18h18"/><path d="M7 18a5 5 0 0 1 10 0"/><path d="M12 6.5V10M4.9 11l1.8 1.8M19.1 11l-1.8 1.8M2.5 15.5h2M19.5 15.5h2"/><path d="m10 4.5 2 2 2-2"/><path d="M8 21.5h8"/>',
    "wind": '<path d="M3 8h11a3 3 0 1 0-3-3"/><path d="M3 12.5h16a3 3 0 1 1-3 3"/><path d="M3 17h7"/>',
    "bolt": '<path d="M13 2.5 5 13.5h6l-1 8 8-11h-6z"/>',
    "window": '<rect x="4" y="3" width="16" height="18" rx="2"/><path d="M12 3v18M4 12h16"/>',
    "window_open": '<path d="M12 3v18"/><path d="M12 3 4 6v12l8 3"/><path d="M12 3h6a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-6"/>',
    "door": '<path d="M6 21V4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v17"/><path d="M3 21h18"/><circle cx="15" cy="12.5" r=".9" fill="currentColor"/>',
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
        color = "#34383e"
    body = ICON_SVG.get(name, ICON_SVG["info"]).replace("currentColor", color)
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="%s" '
            'stroke-width="%s" stroke-linecap="round" stroke-linejoin="round">%s</svg>' % (color, stroke, body))


_ICON_CACHE = {}


def icon_pixmap(name, color="#eceef0", size=18, scale=2):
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
    """The MCP logo mark (white + red, transparent background), made once for each of the two looks."""
    key = bool(light())
    pm = _LOGO_CACHE.get(key)
    if pm is None:
        import base64
        from PySide6.QtGui import QPixmap
        pm = QPixmap()
        pm.loadFromData(base64.b64decode(LOGO_B64), "PNG")
        if key:      # the white part of the mark would vanish on the light theme
            im_ = pm.toImage().convertToFormat(QImage.Format.Format_ARGB32)
            for yy in range(im_.height()):
                for xx in range(im_.width()):
                    c = im_.pixelColor(xx, yy)
                    if c.alpha() and c.red() > 200 and c.green() > 200 and c.blue() > 200:
                        im_.setPixelColor(xx, yy, QColor(28, 31, 35, c.alpha()))
            pm = QPixmap.fromImage(im_)
        _LOGO_CACHE[key] = pm
    return pm


def app_icon():
    """Window/taskbar icon: the logo on a dark rounded tile."""
    from PySide6.QtGui import QIcon, QPixmap
    S = 256
    pm = QPixmap(S, S)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.setBrush(QColor(22, 23, 26))
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(0, 0, S, S, 56, 56)
    lg = logo_pixmap().scaled(int(S * 0.68), int(S * 0.68), Qt.AspectRatioMode.KeepAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)
    p.drawPixmap((S - lg.width()) // 2, (S - lg.height()) // 2, lg)
    p.end()
    return QIcon(pm)


STUDIO_QSS = """
* { font-family: 'Segoe UI Variable Text', 'Segoe UI', 'Inter', 'SF Pro Text', Arial; font-size: 13px;
    color: #eceef0; outline: 0; }
QMainWindow, QWidget#glassInner, QTabWidget, QStackedWidget { background: transparent; }
QDialog, QMessageBox, QProgressDialog { background: #16171a; }
QLabel { background: transparent; }
QGroupBox#xaGroup { background: #1f2125; border: 1px solid #454b53; border-left: 3px solid #86c9a0; border-radius: 12px;
    margin-top: 16px; padding-top: 14px; }
QGroupBox#xaGroup::title { subcontrol-origin: margin; subcontrol-position: top left; left: 14px;
    padding: 2px 12px; background: #86c9a0; border-radius: 8px; font-weight: 700; font-size: 13px; color: #17261e; }
QLabel#xaSub { color: #b0b6be; }

QTabWidget::pane { border: none; background: transparent; top: 6px; }
QTabBar { background: transparent; }
QTabBar::tab { background: transparent; border: 1px solid transparent; border-radius: 9px;
    padding: 8px 20px; margin: 0 6px 4px 0; color: #b0b6be; font-weight: 500; }
QTabBar::tab:hover { background: #262a2f; color: #eceef0; }
QTabBar::tab:selected { background: #262a2f; border: 1px solid #3a3f46; color: #ffffff; font-weight: 700;
    border-bottom: 2px solid #86c9a0; }

QPushButton { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #34383e, stop:1 #262a2f); border: 1px solid #3a3f46; border-radius: 9px; padding: 7px 16px;
    font-weight: 500; }
QPushButton:hover { background: #3a3f46; border: 1px solid #86c9a0; }
QPushButton:pressed { background: #1b1d21; }
QPushButton:disabled { color: #858b94; background: #1f2125; }
QPushButton[accent="true"] { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #9bd8b3, stop:1 #86c9a0); border: 1px solid #86c9a0; color: #17261e;
    font-weight: 700; padding: 10px 22px; font-size: 14px; }
QPushButton[accent="true"]:hover { background: #9bd8b3; border: 1px solid #9bd8b3; }
QPushButton[flag="true"] { background: #4a3a1c; border: 1px solid #c8932f; color: #ffd98a; }

QTableWidget { background: #1b1d21; alternate-background-color: #1f2125; gridline-color: transparent;
    border: 1px solid #3a3f46; border-radius: 12px; selection-background-color: transparent;
    selection-color: white; }
QTableWidget::item { padding: 6px 10px; border-bottom: 1px solid #34383e; }
QTableWidget::item:selected { background: transparent; color: white; }
QHeaderView { background: transparent; }
QHeaderView::section { background: #1f2125; color: #b8bec6; border: none; border-bottom: 2px solid #86c9a0;
    padding: 11px 8px; font-weight: 600; font-size: 12px; }
QHeaderView::section:vertical { border-bottom: 1px solid #34383e; padding: 6px; font-weight: 500; color: #8a9099; }
QTableCornerButton::section { background: #1f2125; border: none; }

QLineEdit, QPlainTextEdit, QTextEdit, QDoubleSpinBox, QSpinBox { background: #121316; border: 1px solid #4a5058;
    border-radius: 10px; padding: 5px 11px; selection-background-color: #86c9a0; }
QLineEdit:focus, QPlainTextEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus { border: 1px solid #86c9a0; }
QAbstractSpinBox { padding-right: 20px; }
QAbstractSpinBox::up-button { subcontrol-origin: border; subcontrol-position: top right; width: 18px; border: none; background: transparent; margin-top: 2px; }
QAbstractSpinBox::down-button { subcontrol-origin: border; subcontrol-position: bottom right; width: 18px; border: none; background: transparent; margin-bottom: 2px; }
QAbstractSpinBox::up-arrow { image: url(@UP@); width: 9px; height: 9px; }
QAbstractSpinBox::down-arrow { image: url(@DOWN@); width: 9px; height: 9px; }
QTableWidget QLineEdit, QTableWidget QSpinBox, QTableWidget QDoubleSpinBox { border-radius: 5px; background: #121316; color: #eceef0; padding: 0px 6px; min-height: 26px; }
QComboBox { background: #262a2f; border: 1px solid #3a3f46; border-radius: 9px; padding: 5px 14px; }
QComboBox:hover { background: #3a3f46; border: 1px solid #4a5058; }
QComboBox:focus { border: 1px solid #86c9a0; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox QAbstractItemView { background: #1f2125; border: 1px solid #3a3f46; border-radius: 8px; padding: 4px;
    selection-background-color: #86c9a0; }

QCheckBox { background: transparent; spacing: 9px; }
QCheckBox::indicator { width: 19px; height: 19px; border-radius: 6px; border: 1px solid #4a5058; background: #1b1d21; }
QCheckBox::indicator:hover { border: 1px solid #8a9099; }
QCheckBox::indicator:checked { background: #86c9a0; border: 1px solid #86c9a0; image: url(@TICK@); }
QCheckBox::indicator:checked:hover { background: #b4e5c7; border: 1px solid #b4e5c7; }
QRadioButton { background: transparent; spacing: 9px; }
QRadioButton::indicator { width: 19px; height: 19px; border-radius: 10px; border: 1px solid #4a5058; background: #1b1d21; }
QRadioButton::indicator:hover { border: 1px solid #8a9099; }
QRadioButton::indicator:checked { border: 6px solid #86c9a0; background: #121316; }
QSlider::groove:horizontal { height: 6px; border-radius: 3px; background: #3a3f46; }
QSlider::sub-page:horizontal { background: #86c9a0; border-radius: 3px; }
QSlider::handle:horizontal { background: #eceef0; border: 2px solid #86c9a0; width: 14px; height: 14px; margin: -6px 0; border-radius: 9px; }
QProgressBar { border: none; border-radius: 6px; background: #262a2f; text-align: center; min-height: 12px; }
QProgressBar::chunk { background: #86c9a0; border-radius: 6px; }

QMenuBar { background: #121316; color: #eceef0; padding: 3px 8px; border-bottom: 1px solid #34383e; }
QMenuBar::item { background: transparent; padding: 6px 14px; border-radius: 7px; }
QMenuBar::item:selected { background: #262a2f; }
QMenu { background: #1f2125; border: 1px solid #3a3f46; border-radius: 10px; padding: 6px; }
QMenu::item { padding: 8px 26px; border-radius: 7px; }
QMenu::item:selected { background: #86c9a0; color: #17261e; }
QMenu::separator { height: 1px; background: #3a3f46; margin: 6px 10px; }

QStatusBar { background: #121316; color: #a9dbbd; border-top: 1px solid #34383e; }
QToolTip { background: #1f2125; color: #eceef0; border: 1px solid #4a5058; border-radius: 7px; padding: 6px 8px; }
QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
QSpinBox { min-width: 70px; }
QTableWidget QPushButton:focus { border: 1px solid #86c9a0; }
QTableWidget QPushButton { padding: 2px 12px; border-radius: 8px; text-align: left; font-weight: 500; }
QTableWidget QComboBox { padding: 2px 12px; border-radius: 8px; min-height: 22px; }
QTableWidget QCheckBox { margin-left: 14px; }
QScrollBar:vertical { background: transparent; width: 12px; margin: 3px; }
QScrollBar::handle:vertical { background: #3a3f46; border-radius: 5px; min-height: 34px; }
QScrollBar::handle:vertical:hover { background: #454b53; }
QScrollBar:horizontal { background: transparent; height: 12px; margin: 3px; }
QScrollBar::handle:horizontal { background: #3a3f46; border-radius: 5px; min-width: 34px; }
QScrollBar::handle:horizontal:hover { background: #454b53; }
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


_LIGHT_MAP = [("#16171a", "#f1f2f4"), ("#1f2125", "#ffffff"), ("#1b1d21", "#f8f9fa"), ("#121316", "#ffffff"),
              ("#262a2f", "#e9ebee"), ("#34383e", "#e1e4e8"), ("#3a3f46", "#d9dde2"), ("#1b1d21", "#cfd4da"),
              ("#3a3f46", "#d0d4da"), ("#3a3f46", "#c3c9d0"), ("#4a5058", "#a9b0b8"), ("#454b53", "#98a0a9"),
              ("#6b7179", "#8f969e"), ("#8a9099", "#6b727b"), ("#9aa0a8", "#5c636b"), ("#eceef0", "#1f2125"),
              ("#4a3a1c", "#fff0d2"), ("#ffd98a", "#7a4f00"), ("#c8932f", "#d9a441"), ("#a9dbbd", "#6fb48a"),
              ("#1b1d21", "#e9ebee"), ("#1b1d21", "#dde0e4"), ("#262a2f", "#c3c9d0"),
              ("#e8e8ec", "#1f2125"), ("#3fbf6b", "#1b7f3b"), ("#5fd38a", "#1b7f3b"), ("#ff7b8b", "#6fb48a"),
              ("#b8bec6", "#4a525c"), ("#9aa0a6", "#5c636b"), ("#ff6b6b", "#6fb48a"), ("#ffb454", "#a85f00"), ("#e0a030", "#a86800"),
              ("#5ecb8a", "#1b7f3b"), ("#ff9a9a", "#6fb48a"), ("#b0b6be", "#4a5058"), ("#c4cad2", "#4a5058"), ("#aab0b8", "#4a5058"),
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
        c = (dict(win="#16171a", text="#eceef0", base="#1b1d21", alt="#1f2125", btn="#262a2f", tip="#24262b", mute="#858b94",
                  light="#3a3f46", mid="#34383e", dk="#0f1012", link="#ff6b7d")
             if dark else
             dict(win="#f3f4f6", text="#1f2125", base="#ffffff", alt="#f6f7f9", btn="#ffffff", tip="#ffffff", mute="#8a8f98",
                  light="#ffffff", mid="#c9ccd2", dk="#9aa0a8", link="#b0102a"))
        pal = QPalette()
        R = QPalette.ColorRole
        for role, key in ((R.Window, "win"), (R.WindowText, "text"), (R.Base, "base"), (R.AlternateBase, "alt"), (R.Text, "text"),
                          (R.Button, "btn"), (R.ButtonText, "text"), (R.ToolTipBase, "tip"), (R.ToolTipText, "text"), (R.PlaceholderText, "mute"),
                          (R.Light, "light"), (R.Midlight, "light"), (R.Mid, "mid"), (R.Dark, "dk"), (R.Shadow, "dk"), (R.Link, "link"),
                          (R.BrightText, "text")):
            pal.setColor(role, QColor(c[key]))
        pal.setColor(R.Highlight, QColor("#86c9a0"))
        pal.setColor(R.HighlightedText, QColor("#17261e"))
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
