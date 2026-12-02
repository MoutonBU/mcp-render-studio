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
        color = "#2a2e34"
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


LOGO_B64 = "iVBORw0KGgoAAAANSUhEUgAAAaQAAAFWCAYAAAAmFuknAAAlh0lEQVR42u2debikdXmm7/er6oU+1TRLa1RQBJdoFEF2BGVxiwOiuEGCmRhEo0EQnEwEFVciZhzZxBWMjhoVV1A0BgWCgtDdAiaZbF5ONhOjQRHsPg3dXVXv/PF9RX8egT59Tp1T231fFxdgi43fqaqnnt/7/J6XzHx9Zu4OkJmRmQ1EREQWm8z8fmb+a2aelJlR/WdFZhY+HRERWUxBWpdbuTEzf7P2aw2FSUREFkuQbs3MbmZurgnTlZl54AxhCp+WiIgstCBlZnZqf2RmbsnMD2fmXrX/blNhEhGRxRCkHu3aX9+Vme/MzAd7lCciIostSFkd49WF6T8y88zM3MmjPBERWUxBuj9h+ufMPD8zH+dRnoiILKYg3Z8wTWfmBb07TL24uE9UREQWWpDqwrSl9ve3Z+abMnOVbklERBZTkO5PmP4xMw92viQiInNhPkdsATSBBNrAY4FrM/PczFwdEZ2ISKuIRERkoR3STOr//A8z87WZuYMdeSIistiCdF/Bh7/NzJPqoQeDDyIiQp+P7LifY7xGdYzXAX4D+GRmfjsznxUR3YjoerFWREQWWpBmClO3EqbDgb/IzC9m5n7VfKlr8EFERBZakOr/+41KlLrA8cCaqiPvUbXgg1FxEREFaVFoVL9XhzKZ9wrg1qoj70ER0TaRJyKiIC0m9fnSjsDZlTCdnpnLI6JjIk9EREFaLOrBhzawO3ARsC4zfysishImE3kiIgrSoglTs+aYngh8KjO/ZSJPRERBYoCOqZfIeyplIu9Lmbm/iTwREQVpEP8u9UTe84GbMvNDmblnvYpIYRIRUZBY5ETeEuCVwG125ImIKEiDFKbefGkV8Ebge72OPBN5IiIKEgNM5O0GXAiszcwTTeSJiChIw5DI+3Rm/mVmPsNEnoiIgjTIRF4XOAL4RtWRV0/kWUUkIjIiJERCoxhhIe0FH5KyI+/mKpG3V72KSGESERlqMSoCMqAz6sdbjco19TryXgnckplvz8xdTeSJiAy1GDWjPO0imTp1XOYt9UTeTsA5lFHx0+zIExEZPldUOaN20np80roGikvGKQAwczngw4GLsSNPRGToXFFAN5k6HVgLcTTkyB/ZzUaYeh1512fm003kiYgMzBVF5Yoel7S+AcVFQAuywwiHGubSkfc04JuZ+fnM3NeOPBGRRUvQ1WdFpwFrIJ4B2a7MQwNGL/bNPDvyEnhhdbH2g1Uiz621IiILI0aNKkHXTlY+BVprobgY2LFyRc3KPDApgsR9JPKWAL9PuRzwHVUiz621IiJ9vFcU0ElYmkz9MeQNEAdUQnSvKxrli7EL0ZH3pkqYXpOZy0zkiYj0515RsvJQaN0ExRuqX+3UzAEKEvfZkfcI4L2UR3knmMgTEZn7rChhh2TqXMjrIfarZkVxX65IQbr/jrwnAZ+pEnl25ImIbPesqHU4tG6A4o3l52t2q89Zxq3LbjETed+oEnlPtiNPRGSbs6Il5ayIma5o1jqjIG07kXdzZr4/Mx9pR56IyK+4ok6VoFtTzYqK7XFFChLblchbCryaMvjwNjvyRERXRLMUotbqZOWlwI0QT65c0Zy1RUGafSJvZ+DN2JEnIrqidrLyOGAtcApkztUVKUj0pSNvTWa+xESeiEzWrGjVTsnUpcCVwJ5VlDv6oSd+gM5dmJ4EXJ6Z12bm0SbyRGT8Z0U7PBc6t0JxSuWIutuKcitIi7u19ijgGhN5IjKGZaiVK1q5azL1QWh+uXJF7dqiVBQkhm5r7Qspj/E+YCJPRMZkRUQnaT0Pcg0Uv19zRU0W6ENV6GtH3qsoE3lvzcydTeSJyGguzlv1yKR1JcQVwKOqWVHfXZGCtDiJvLdQJvJOtSNPREZkVlQtzlt5MnTXQRy3ELMiBYmBBB/2AC6h3Fpb78gz+CAiw+aKOsmyvZKVXwI+Arl6MVyRgrT4VUR7U3bkXZuZR81YDujPQESGYJ146xRorgGe/0ArIhQkRr6KqJ7IuzYzP5uZ+7i1VkQGnKBrJ8v3SFZeAXEpxOptrYhQkMYvkfdiylUXvY68jok8EVnkWVGnnBU1bwOeNyhXpCAxVB15t1UdebuYyBORxZkVrdg/aX0d+Aiw8yBdkYI0XIm8nSg78m7NzFdn5lITeSKyELMiIJPW2VDcCPHsYXBFChJDubV2D+D9lJdrX2xHnoj0yRVFOStasQ9M3QDxTmDZsLgiBWm4t9buC3w2M6+zI09E+uCKImmdBcUaKJ5S1f4MjStSkEajI+9Iyo68mYk8O/JEZLau6MkwdR3EeTVX1BwmV6QgMXKJvDWZ+d7MfIQdeSKyjcV5XaCRtN5QzoqKpw2zK1KQGLlE3jLgNZSJvLeYyBOR+1+ct2LfyhX9MbBDbXFejMK3cRmdRN4uwFspE3l/YCJPRFe0dUXEriuT1vlQ3ATF4TVXNDKf8woSI9uR9z7Ko7wXmsgTmfTFeVPPhE03QZwJLB/2WZGCNJ4defsCn8/Mb2bmkTMSec6XRMZ7VtRJaCWtCyGuhnjCsN0rUpCYyI68pwPXzUjkpYk8kXGeFU0dDSvXQry2/KXsDtu9IgXJRN7azLzERJ7I2LqiqaR1ARTXAI+vZkUxDp/nChJj2ZF3KmUi75zM3MlEnsg4uaLWGogzSkeUC7ZOXEGSfify3l4Jkx15IiOdoFvxkKT1MYhvVrOi9mIuzlOQhD4l8h5J2ZG3NjNf5NZakZFL0J0AxW0Qv1v96li5IgVpMhN5+wCfy8xrMvMIlwOKjIQr+iQUnwEeMk6zIgUJE3nVH0cDf5mZn87MvV0OKDKUruhEKNZCnFSLcjeZgA8rmcxE3onAuloiT2ESGew68U6yw8OS1p9B8Wng4cO4IkJBEhawI+9U4HuZ+WYTeSKDXCc+dQI01kH8djUnGtkLrgqSzCeRtzPwNsqOvN/PzKaJPJHFWifeelzlij4DPKyWoItJPMYRTORRbq3dE/ggv9qRZyJPpM+L8wK6ydRrgZsrVzQxsyIFSWaztbaXyNuPsiPvmqojz0SeSP9cUbtyRVdDcSGwatJmRQqSzDWRd11mfiYzn2hHnkhfXNFpwDqIZ456GaqCJINI5J1QJfIuyszd7cgTmcs68ZW/nrT+AoqLgZauSEES5pzIWw6cTpnIOyczdzaRJzIrV5TJ1Gsg10A8a1TWiStIMgqJvF0pO/JuzcxXZeaSWiLP15MoRJXQVLOixyetr0PxXrbOipq6IgVJ6HtH3geAmzPz+CqRZ/BBrP0pV0QsTabeUSXonu2sSEGSxenI2w/4YmZenZmHGnyQSZ0Vba39WXkItL4DxZuAHZ0VKUiy+Im8ZwLfzsxLM/Oh9eCDj0omYHFeN2F56YryWxD7OytSkGSwibwGcAplIu/0zFxu44NMxuK81mHQuqFyRUtqKyJ0RQqSMJjgA5SND7sBF1XCdGKt8aEw+CBjtk58STUrun6GK/J1riDJENCsBR+eCHw6M/8yM4+OiK7BBxkfV7TykHKdePGm8guZrkhBEkYg+HAEcI2NDzIermjlrknr3ZA3QDy5ckV+nipIMiLBh202PvioZERc0XMh10H8Yfn6Ht914gqSMEGND7dl5hszc8eI6AAoTDK894pW7ZRMfRj4MrDnJKwTV5BkUhof2sBq4NxKmF6emYXBBxnOdeIrjoXOLVC8onJEuiIFSRivVRe94MNewGXAdzLzmBnBB1+fMsB14jvukkx9ABpfKV+n9y7O83WpIMmYBx8OBq7KzK9k5sHuYJIBlqF2kpXHQXcNFK/SFSlIMrmND8dWbulPM/MxJvJkcRfnLd+jmhVdCTy6qv3RFSlIMsGNDwXwe5SN4u/MzAeZyJMFnBVVi/NW/h4sWTdjVuTrTUESbHzoAC3g7EqYTsvMZVYRSf9nRcv2TFZ+AfhTyAc5K1KQRB4okbc7cDHlHaaXWEUk/ZsVtV4OzbXAC2orIpwVKUgibCuRtzdweWZeZxWRzHNW9Ihk5RchLoNY7YoIBUlkrom8IymriC7PzL0NPsh2uKJqVtS8DTjexXkKkki/qoheAqytqoh2qwcfFCapuaLY6oqmqlkRu+iKFCQRFrCK6OxeFZGJPOm5ovKvp84sZ0XFC1ycpyCJLHTw4UHAO4FbqiqihsEHXVEy9SSY+jYU5wO/VrkiV0QoSCIsRvDh0WytIjrWKqJJdkWt10OsheIwXZGCJDLI4MNBwFeqKqIDrSKaJFe0Yl+Yug7iXcAyXZGCJDJMVUQ3ZeZlmfloE3ljuzivCxRJ6ywoboTiCF2RgiQyjFVEDeDllPMlq4jGcnHein0qV3QesMJ14gqSCEMcfOgAO1JWEd2WmadbRTQOi/NolbOi4mYonlpzRX62KUgiDPN8qZfI2w24iPIO04trVUQGH0Zqcd7UM6B1UzUrWu6sSEESGeVE3pOAz2bmNZl5pMGHkZgV9VzRBRDfgHiisyIFSWRcEnld4Gjgusz8jFVEwz4rmjoKptZAnFH+krMiBUlk/IIPCZxA2Sh+UWbubvBhqGZFK5LWeyCuheI3KlcUfoYpSCKMcRXRMsoqolsz86zMbEVEB0BhGtis6EhorYF4Xelo03XiCpLIxFURnVcJ08sys7CKaLFd0a4rk9b/hrimNitycZ6CJMKkBh8eA3yUsoroGKuIFs0VvQQ23QTxP8qfia5IQRIx+NCrIjoYuCozr8rMg0zkLZQrmvq1pPUJKC4HnlBFuZ0VKUgich9VRMdUbunSzNzLRF6/XVGsg3hpJURdo9wKkohsu4roFMr50rmZudpE3nxc0YqHJq1PVq7o4bXFeX4+TRYdf+AibHfwgUqYVgFvpKwiOi0zl1tFNOsVETVXVKyDOKmaE3nBdSJfEnQgGgqSyPwTebsDF1NWEb3EKqJZLc57cM0V7VZL0HnsOWGuqPyZRwO6a32ziNC3RN7ewOVVFdHTDD786uK8gEymXgpxa+WKerMiE3ST54rapRBxN+TrYfowBUlkYaqIrs/MT2XmEyc5+FC5oqJ0RSt/PWn9BRSfqFyRs6LJdkVN6F4P3acEG/6XMyQRFrSK6LeY4CqimivqJlOvgVwH8SzLUJ0VQd5euaKjgo3fuzdtmZm3Ak+uvtkpUCL9/SbY+9D9KXA+cElErO9VEfVqicbNFVGGFjJZ+VjIiyGeXX4e/dIzkYl7LwTQ/RIsOTO481+z/A+i2virAImwOMGH1cA7ge9m5u9mZoxjFdEvz4pafwC5thIjXdHEu6L4CXByMP2CSox6acuu95BEGEjw4bHAx4AbM/M541JFlJXQlLOi1uOS1tcg3gescnGeCTrgC7DloGD9R+tpS7wYKzIUVUSHAl/LzK+MchXRjMV5S8tZEWsgnlMJka5osmdFP4PO7wXrXxTc82/VrKgb1fmtgiTCUFURHQvclJmXZeajaom8oRemKj1XLc5beTC0boDivcCOtQSdrmiyaNfuFX0JOk8ONn4soVG9XjpWB/Vf/dPHIH1M5BXAy4FbMvMdmblLXZiGeVaUsCyZehvktyAOdFY0sVRfsKIJ+VPg5eWs6J4f9hx0fVakINHXo5feMjcR+lxF9CbKKqJTM3PZsFURVd90q7aFlYdWrujNwFLXiU+0KyogCsiPQvugYP2f1lxR23LVhXFGAP8B/NeMDxKRfiXyOsAjgEsYoiqi+qwIaCRTb4f8NsQBNVfk58nEuiL+CTrHBBtODjb9c684dzauSEGa+8MHuIHy3tZHa/X4XbbzwYs8QPChJ0xPoqwiujYzjxxU8KG2IqI3K1oDxTnlv6uuSFfU/RA09g82fi2hOZtZ0X2+zjJDQdp+lkfEjyLiZOAw4Jv3cUNfpJ9VREcB11VVRL+xWFVEv7wigiXVrOgGiP10Rboi4AfA84LpVwV33Vm9Vtoxhy/n1SVxm4jn8gOpLjMujYibI+KZwAnA39VSRR7jCQtURfTdzDw/Mx+2kFVEMxbnPQNa365mRQ3vFemKoPtBKA4O1n+5NleckyvKzKI3K1WQ5vL1NaIL9G7ZR0R8FjgA+CPgdudLQv/nS70vOjsAZ1IGH87KzJW9+qF+CNMvu6KdVyVTH4LiGxAH19aJm6CbXFf0/4Bjg+lXB7+4ozYryrm6ouoY+sXApxWkeQpT7xtqRNwdEe8G9gPeX32bcL4kC1VF9GDgPMqttS+rfcuccxVR9S23ckUrjoEtt0DxynJOlK4TZ2LbFnqu6FJoHBCs/2ofXFGjer3umpkfAD4LPEFB6o8w9aK5zYj494g4leomvvMlWeAqokdTBmxuyMzfrFURFXMRo2TVzsnU+6FxFfCo2uI8PysmMsQVDcjvA88Npl9ZmxXN1xV1MvM4YA3wqur1vNEX2dzj3zNFKSOiXVP/70bEMcDxwF/Vjl3aCpMsUBXRn2fmlZl5QHWsvD3t3JFMPQE6a6B4deWIXJw3uYvzivLP3bfD9D7B+qv66IpWZ+alwJXllx42V6/nQkGam4V9ILeU9aOTiLgCOBg4A/jP2jDY+ZKwAFVExwHfycyvZuZvznK2VNX/5x4Qj4HcrCuaWFdULc7LWyEOD6bfEnBPH13R84G1wCm112zTe0iLM1/qVj+MTRFxEeV86QJgk/MlWeAqov8G7FZzU7N51W5m6906mUxX1IHuubDh4GD9mupeUb9c0UeALwF7bk3s/bIGKUiLO1/6cUS8DjgI+KLzJWFhgg+9Y7wtczgG9DNhcl3RLRBPC6bPobx71rtXNF9X9ALgFuDk+3JFCtLii1J9vtSMiL+OiBcCxwDfdb4kCzRf8p6QzMYVbYHuO2DD4cH672QlFn1wRQ/OzI8CX6Csw9pmQEZBGoww9eZLX6McRp8K/Mj5koiweIvzmpDrKlf05mpWVPTJFb0IWAe8bFuuSEEarvlSOyLeT9mPdz7Ol0RkwRfn8YtqVnR4sP7mWoKuO09X9JDM/Djwudm6IgVpOOdL/xUR/4NyvnSF8yURWZh14vl14JBg+pyAzX1M0L2EMkH3O9Xvt93XBhSk4ZovNar50vGUm0RvsR9PRPowK2oAd0L3NcGG5wQb/r4Ps6JeO8hDM/OTwOXAw6vPqsZc9EVBYs5rKBZCmOr3l75KOV96DeUOpvpaAhGR7ZkVXQ1xcDD9vqqvcLsW580Qo2atg+63KGdFJ1WfjfPaFqwgDYkg3c98aUtEvI/y/tLF97GWQETkgWZFG6B7WrDh2cH671dLFnMes6KiOtF5WGb+GfApyvtuvVlRzPcynTAS86XXAkcAX50xX1KYROS+ZkVXQxwQTF+SUPTRFZ1EeV3lt2uuqNmv290yOvOlb0XEscBzgBtr57QGH0R0RT1XdBd0z6hc0T9Wrqg7R1dU1FzR7pn5GeCTwENrrSDRz7oRGQ1h6lSrq4uI+DrwVOC/A//gxVoRJn1xXs8VfYoyQXdRH1xRozZC+B3KWdEJtS/AjYXov5IROsbrzZeqv/8EsD/wOuDfZ1ysVZhExt8V9Rbn/Qi6JwYbTgo2/EMV5Z6PK+rdK3pEZn4O+DjwkFqCLhaqkFFGU5h6iwE3RsQFlBdrzwXuNCouwqTMiorSFXUPCKYvr8pQi5jje7+aFXUrMfpdyntFL1pIV6QgjWfw4acRcQ5lIu9DtY21RsVFxnNW9MOtrmjjf9bKUOc7K9ojMz8PfAz4tYV2RQrSeBe3/nNEvIpyB9MXjIqLMI6zok9CHli5ojkvzpvhirqZeTLlrOiFi+WKFKT5bYptM/zFrY2IuDUiXgQ8HbjWqLgIo3z3sVPNin5cuaLfCaZ/Ms/an7oremRmfhH4CPCgxXRFCtICrDAfsuLWeuPDtRHxdODFwPeMioswarOiYmuCLvddAFd0CuW9ouMH4YoUJCarUTwzIyI+T3mM9wfAv8wIPihMIsPnirrVrOj/Que55axo+ifVvaJ+uKJHZeaVwKXAroNyRQrS5CbyNkfEBygTeecAPzWRJ8IQzoqiOmLPC2DqkGDjVTVX1O6DK3oFsAY4btCuSEGa7EReIyLujIhzgX2Bi4C7TeSJDIUrynJW1P17yKODDa8LfjI9n1nRW0pXFBHRvifzMZ3Mq4APD4srUpBsfOgJ039ExBnAgZQliSbyRBjUrCiqGp68EFoHBtPXVfeK5jwrui6z+bbSFWU789VLYE0BxwyTK1KQFKaZwvS3EXESZR3R103kiQxiVpR/C/msYMOZNVfUno8rOiqi/aY77tj79k7n6ga8v4Cdh80VKUhyXzuYGhFxQ0Q8B3gu5fmyiTwRFnJxHkVpgPJ82HBoMP2Nvrmit741/nzjxv95ysqVa1YXxTOH1RXVafq6GK/Y91wTeb0ETvX3V2Xm1yjLW88GHsvWO1hD+c1KhNGKcjeqWdHfQZ4eTF9Tfbg05hFaKICMiPbr77hjn5NbrQsfu2TJkb/8ew43OqS5vZjGPipe/fXHKMtb/wj4seWtIn1bJ353OSuaPiiYvqYfrigqV/ShDRvOesWOO95UiVGnO+SuSIck20zk1ernNwDvzsyPA2dQ3mPacZS+dYkMmSv6FuQZwcbb+umK/mrTpr1XFcV7H9FsHhG133OUXIcOSWZb3vqTiDi7ckwfqYmRUXGR2bmieyDPgukjg423zdcV1e4V5V3t9usev3Tpd/Yoxag9Sq5IQZL5lLf+ICJOAQ4FrjQqLrLNFRFN6N4I3UOCDX9SqVQx1wRd1u4V/c2mTfv8tN2+fsdG4z1LoFX9ns1iROe8CpLMtbx1XUQ8H3g28K0ZUfH0iYkrIqIBbIJ8QzB9eLDxr6ran4w5fnmru6J25ut+fenSG3dtNJ5W2xY90kfoCpLMt7z16og4AjgR+Bs78kRX1FsRwY3QfUqw4byEmOc68XtdUWY+MTOvacB7lsBUzxWNQ/pVQZJ+lbdeDhwEnA78UGGSCXZFGyHPhvVHBhtvnY8rqh2V965m/CHlHcGjR+FekYIkgyxvvSci3ktZ3vo24A7LW2XCXNEV0D0s2PAuoDNfV1Q7Kn8ScA3wbmDFMLctKEgsetWHPHB5688i4q2VMF0CbDKRJ+PtivJnkKcE648PNn4vqys1850VVUd1fwTcBBzFmMyKFCQvxi52R14zIv4tIk6jPMq73ESejK8rah8UbPhItSKiLwm6zNwXuA74k5orao5zU4qCJIuRyPvriDgROBL4puWtMh73iuJ24OTSFW36p9qKiLnOihrVrCgy8yzgO8DTxt0VKUgyqETe9RHxTMpVyd+tlbe2DT4II7E47957RVfClgOD9R9NKCpX1JnnrKiTmftRXqM4D9hhElyRgiSDTuRdARwCvAL4Qe0NpzDJEDujaELeUc6Kpp8f3POvVYKuO98EXWY2M/ONwI3AYZPkihQkGYZEXiciLqOsInoD8F8zyltFGK4gU34Z2vvPnBX1IUG3P3A9cC6wfNJckYIkw5TI+0VEnEeZyHsPsKH2rVBhkmEQowLyX4INzws2/Uvlijp9cEVLMvMcylnRUybVFSlIMoyJvB9FxB9Wjun/VB8EJvJkWLi7D20LjZorOpByVvR2YOkkuyIFSYa1vLUREd+PiJdRnqN/1USeDMtnZR/aFjqZuTQz3wLcQDlHnXhXpCDRl3tIbk1d2HXqN0fEscAx1ZGG69Rl5Jjhig4Bvg28VVekILnCfDSj4l+LiMOAlwJ/V6tLMZEnwy5GRc0VvY0yuHCQrkhBkhGOild//2fAAcCZwI9M5MmQi1FUr99DK4f/5soVdXVFCpKMxzr1uyPiQmBf4J3AXbWOPJGhOqbLzBdSHtHtX3NFfuYqSDJm69Rvj4g3Vo7p4x6lCsPVqNxzP4+rvjBt0hUpSDLeibwlEfED4Jzah4CiJAsUsSvm8tra5KxIQZIJECagk5kFsJNPRBbBIc1FkEJXpCDJBAUfDDXIYtBpFEmoLQoSxr5FZLCzo3ZzSYcI7Y6C5II+ERnsd9AtS5e2q/WvapKCJCIykL6ghGTTsqVtwo9LBUlEZGCUhmjTsqUdZ0gKkogIgz6y26wgKUgyeTfcfQrCEIYa7l62vOv0aOFp+ghkGHq/gOjVBIkMG9OtlqtPdEgyQfX83cx8aWZe2GtK9unIcNzyCH6+86qeIOmTFCQZR1dUiVEnM1dn5oeBTwCP9o0vQ/MBWd06/Nnq1TokPLJj9HsW5X5cUYey/uf5wPnAntWz3egTkmH73v7z1TunV+J1SHgxdqxd0WXAlyoxuqe2rlyEIeqo4o6dd4FUkXRIMq6u6ALgkTXH6WtRhnOG1Ghy16pVkB6O6JBknFzRrpl5aeWKHkm5tExXJEMuSA02rliuQ9Ihia5IZAiwNkhBkpG+V1T0ZkXAu4CXV7/c9nUno8bSLZsNfipIMuKu6HmVK9pTVyQj22WXSdHuqEcKkuiKRAb+4qbRNdCgIMmouqLzgb2qiHz4OpNRzzWEgqQg4T2kUXZFHcCyVBkLRWp0Os6QFCRXmI9o2wKKkYzTO77wDpKCJEPvinYF/sRZkYy7IhUdl5crSOK9IpFhCDV0dEgKkgyrK3oXcIquSCaFcoYkCpJ4r0iEwd5DarbbhhoUJPFekcjgQw3Ndls9UpBEVyQyBLHvtkd2CpKxb12RyBC85Zsdj+wUJLwYqysSGTxLtmxWjxQk8V6RyOBZtmmLD0FBkgG3Lfj6ECFZsnmz/khBEu8ViTDQ1DdZHdmJgiS2LYgMii5QAEs3t3VICpKYoBMZPEs365AUJDFBJzIEOENSkMR9RSIMfogES7eYslOQGNpj5XFwRYqRyGxTdpt0SAoSXozVFYkwBDOkLeGCTgVJ3OIqMnhB0iEpSOK9IpFhYElbQVKQZC6zogvxXpFIfz8ot3gPaTEofASj64p6YpSZu2bmpcAVlRi1q5+tP1+RPnxALm23w+mRDkm8VyQy4G0zwZLNmxukiqQguQ/JtgWRAbPDPZuacxAkj/kUpAVnw5C4ovOBvXRFIgtHN4mCYOk99yyh26XYvi+kUz5BBWmhXFEOiSs6DxN0IizeDClYunlLk8zt/RDQISlIC3I8F4N4cTkrEmFINsZuKZwhKUjDIkbeKxKZ6E+DrolVBWnA0RoTdCLi/QkFSVekKxIRBUlXpCsSEVGQJtgVmaATEQVJIRq4KzquckXeKxIRBcnjuaFwRe4rEhEFSVc0FG0LipGIKEi6IhN0IiIK0ni7oiIiuiboRCYOq4PwvtfM/rkYpDOKiG5m7lLbV7Sn+4pEJoJ7fAQ6pIEez9WdUfmn3B/4nK5IhMkpCc9cAjxVpzTZDimHQYx6zzYiEjioEqPNuiIRxn6Tc3VEv6J679s8NEs2QaNwVrTgTFfOyASdyOTQYevuNGvCZ/PAut2icFbEYgw2/YYkgqEGuX8aRZFNZ0UiIsLg50dZeDwnIiLD4CibCpGIiAyaX4zYDGlUxciBpggT2Zfpe387+HGnUzQVIhYjbSMikydIXR/D7NlpBEINhhZERCaAHSO6TV2RiIgw+Iz8UDokXZGICBN3xjlUKTtdkYjIhPLzzKEINYy7EBlqEJk8uhhq2C5u73ajUIyMfYuI7/1B85ABpuw8nhMREQadsjO0ICIiDDJlpysSEZGBp+wm2RV5jizie18YfMpukl1RmrITYZJTdr732b6UXVMhEhERhiBlVyhGIiLCGKbsJmFW5LmwiAj9T9kVuiIRERmHlJ1ChNVBIuI+pPlyxzxTdl5wZdZpG0VbxI2x8gDc3m7PaYV5Kkbih42I9JOHNpvbFWrweE7E94AIg07Z6YhERGTBaMyi7VtXNH8KH4GI7315YNqzaGpQiObPnT5LkckgIjIzgzJd+wtnjmxX7LswHbLgg++fKEgik+WMIiKBn/ooZs/youg0nRVp20Wqt7/vfd/7A2MZdIraN3nFSIxvTzSx2Wcgg1bwJR4pifFtnwPEIQq1DFqQHuabU0QgH+4zEM84RcQjO5n4F6CCJCIeYcpQGCQFSTCoICIe2Yn4LV9EFCQREVGQREREFCQREVGQRIRFnKPdgUEPUZBEZAjo+ghEQRIREVGQRGSOdsqjPVGQRGTwbNxhhdVBoiCJyOC5a+edNhLeKxYFSUQGzC92XLG5zOd5cicKkogMhCMA2LJsedvmJVGQRIQhSDWoRqIgicgguR6A1sbpJaTHdaIgiciA2enOO5eX8yONkihIIjJAVmyYXm6eQRQkERk4Sze3mz4FUZBEZPAfBmn1nShIIoLbdkUUJBERUZBEREQUJBERUZBEREQUJBERUZBEREQUJBERUZBEREQUJBERUZBEREQUJBERUZBEsE9NRBQkYdQXaYuIgiQyBM7oIZlZgKviRBQkkcEK0m5AMyK6menxnYiCJDIw2j4CEQVJxFCDiChIIhUdDDaIKEgiIiIKkoiIKEgiIiIKkoiIiIIkIiIKkoiIiIIkIiIKkoiIiIIkIiIKkoiIiIIkuD9JRBQkkQVlirKQNS1mFVGQRBhgK/heOiURBUlkGHCzrIiCJCIioiAJ7kMSEQVJBI/gRERBEhERBUlERGShaPoI8AhqPJ5x+qx/5XmIjJwgdas/vFjINhsBunN8ozukn/0zyjncRwqg4ev3Xhq157K9P4NO9YfPcuszSYjOHL8Y9D43fJ6z+HxsAivw6G42LK3+vGQOH5g+X2Z9fLyc7U/lban+3PAx3vtMGtv/RShXQNHwOf6KuAO5ag7/7PLqde37f5ajoyawBlg1JA4pF/mWf9ZqZ2b+2n29yZvAv8/y37X36z8EXlY99FzA/z854hU6Wb35fxQRXYCIuN/nFXHvN9argb11+L/yLKP3Wq09q218Q41PQ/49dLt+iM58lvnzOXyOXQZ8Dtjoa3NWz+zW/w+v6lM8mBzjpQAAAABJRU5ErkJggg=="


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
    p.setBrush(QColor(20, 20, 24))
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
QGroupBox#xaGroup { background: #1f2125; border: 1px solid #454b53; border-left: 3px solid #d8132b; border-radius: 12px;
    margin-top: 16px; padding-top: 14px; }
QGroupBox#xaGroup::title { subcontrol-origin: margin; subcontrol-position: top left; left: 14px;
    padding: 2px 12px; background: #d8132b; border-radius: 8px; font-weight: 700; font-size: 13px; color: white; }
QLabel#xaSub { color: #b0b6be; }

QTabWidget::pane { border: none; background: transparent; top: 6px; }
QTabBar { background: transparent; }
QTabBar::tab { background: transparent; border: 1px solid transparent; border-radius: 9px;
    padding: 8px 20px; margin: 0 6px 4px 0; color: #b0b6be; font-weight: 500; }
QTabBar::tab:hover { background: #262a2f; color: #eceef0; }
QTabBar::tab:selected { background: #262a2f; border: 1px solid #3a3f46; color: #ffffff; font-weight: 700;
    border-bottom: 2px solid #d8132b; }

QPushButton { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #2a2e34, stop:1 #262a2f); border: 1px solid #3a3f46; border-radius: 9px; padding: 7px 16px;
    font-weight: 500; }
QPushButton:hover { background: #30353b; border: 1px solid #d8132b; }
QPushButton:pressed { background: #1b1e22; }
QPushButton:disabled { color: #858b94; background: #1f2125; }
QPushButton[accent="true"] { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 #ee1d36, stop:1 #d8132b); border: 1px solid #d8132b; color: #ffffff;
    font-weight: 700; padding: 10px 22px; font-size: 14px; }
QPushButton[accent="true"]:hover { background: #ee1d36; border: 1px solid #ee1d36; }
QPushButton[flag="true"] { background: #4a3a1c; border: 1px solid #c8932f; color: #ffd98a; }

QTableWidget { background: #1b1d21; alternate-background-color: #1f2125; gridline-color: transparent;
    border: 1px solid #34383e; border-radius: 12px; selection-background-color: transparent;
    selection-color: white; }
QTableWidget::item { padding: 6px 10px; border-bottom: 1px solid #2a2e34; }
QTableWidget::item:selected { background: transparent; color: white; }
QHeaderView { background: transparent; }
QHeaderView::section { background: #1f2125; color: #b8bec6; border: none; border-bottom: 2px solid #d8132b;
    padding: 11px 8px; font-weight: 600; font-size: 12px; }
QHeaderView::section:vertical { border-bottom: 1px solid #2a2e34; padding: 6px; font-weight: 500; color: #8a9099; }
QTableCornerButton::section { background: #1f2125; border: none; }

QLineEdit, QPlainTextEdit, QTextEdit, QDoubleSpinBox, QSpinBox { background: #121316; border: 1px solid #4a5058;
    border-radius: 10px; padding: 5px 11px; selection-background-color: #d8132b; }
QLineEdit:focus, QPlainTextEdit:focus, QDoubleSpinBox:focus, QSpinBox:focus { border: 1px solid #d8132b; }
QAbstractSpinBox { padding-right: 20px; }
QAbstractSpinBox::up-button { subcontrol-origin: border; subcontrol-position: top right; width: 18px; border: none; background: transparent; margin-top: 2px; }
QAbstractSpinBox::down-button { subcontrol-origin: border; subcontrol-position: bottom right; width: 18px; border: none; background: transparent; margin-bottom: 2px; }
QAbstractSpinBox::up-arrow { image: url(@UP@); width: 9px; height: 9px; }
QAbstractSpinBox::down-arrow { image: url(@DOWN@); width: 9px; height: 9px; }
QTableWidget QLineEdit, QTableWidget QSpinBox, QTableWidget QDoubleSpinBox { border-radius: 5px; background: #121316; color: #eceef0; padding: 0px 6px; min-height: 26px; }
QComboBox { background: #262a2f; border: 1px solid #3a3f46; border-radius: 9px; padding: 5px 14px; }
QComboBox:hover { background: #30353b; border: 1px solid #4a5058; }
QComboBox:focus { border: 1px solid #d8132b; }
QComboBox::drop-down { border: none; width: 24px; }
QComboBox QAbstractItemView { background: #1f2125; border: 1px solid #3a3f46; border-radius: 8px; padding: 4px;
    selection-background-color: #d8132b; }

QCheckBox { background: transparent; spacing: 9px; }
QCheckBox::indicator { width: 19px; height: 19px; border-radius: 6px; border: 1px solid #4a5058; background: #1b1d21; }
QCheckBox::indicator:hover { border: 1px solid #8a9099; }
QCheckBox::indicator:checked { background: #d8132b; border: 1px solid #d8132b; image: url(@TICK@); }
QCheckBox::indicator:checked:hover { background: #ff4056; border: 1px solid #ff4056; }
QRadioButton { background: transparent; spacing: 9px; }
QRadioButton::indicator { width: 19px; height: 19px; border-radius: 10px; border: 1px solid #4a5058; background: #1b1d21; }
QRadioButton::indicator:hover { border: 1px solid #8a9099; }
QRadioButton::indicator:checked { border: 6px solid #d8132b; background: #121316; }
QSlider::groove:horizontal { height: 6px; border-radius: 3px; background: #34383e; }
QSlider::sub-page:horizontal { background: #d8132b; border-radius: 3px; }
QSlider::handle:horizontal { background: #eceef0; border: 2px solid #d8132b; width: 14px; height: 14px; margin: -6px 0; border-radius: 9px; }
QProgressBar { border: none; border-radius: 6px; background: #262a2f; text-align: center; min-height: 12px; }
QProgressBar::chunk { background: #d8132b; border-radius: 6px; }

QMenuBar { background: #121316; color: #eceef0; padding: 3px 8px; border-bottom: 1px solid #2a2e34; }
QMenuBar::item { background: transparent; padding: 6px 14px; border-radius: 7px; }
QMenuBar::item:selected { background: #262a2f; }
QMenu { background: #1f2125; border: 1px solid #3a3f46; border-radius: 10px; padding: 6px; }
QMenu::item { padding: 8px 26px; border-radius: 7px; }
QMenu::item:selected { background: #d8132b; }
QMenu::separator { height: 1px; background: #34383e; margin: 6px 10px; }

QStatusBar { background: #121316; color: #ff8f9c; border-top: 1px solid #2a2e34; }
QToolTip { background: #1f2125; color: #eceef0; border: 1px solid #4a5058; border-radius: 7px; padding: 6px 8px; }
QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
QSpinBox { min-width: 70px; }
QTableWidget QPushButton:focus { border: 1px solid #d8132b; }
QTableWidget QPushButton { padding: 2px 12px; border-radius: 8px; text-align: left; font-weight: 500; }
QTableWidget QComboBox { padding: 2px 12px; border-radius: 8px; min-height: 22px; }
QTableWidget QCheckBox { margin-left: 14px; }
QScrollBar:vertical { background: transparent; width: 12px; margin: 3px; }
QScrollBar::handle:vertical { background: #3a3f46; border-radius: 5px; min-height: 34px; }
QScrollBar::handle:vertical:hover { background: #565c64; }
QScrollBar:horizontal { background: transparent; height: 12px; margin: 3px; }
QScrollBar::handle:horizontal { background: #3a3f46; border-radius: 5px; min-width: 34px; }
QScrollBar::handle:horizontal:hover { background: #565c64; }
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
              ("#262a2f", "#e9ebee"), ("#2a2e34", "#e1e4e8"), ("#30353b", "#d9dde2"), ("#1b1e22", "#cfd4da"),
              ("#34383e", "#d0d4da"), ("#3a3f46", "#c3c9d0"), ("#4a5058", "#a9b0b8"), ("#565c64", "#98a0a9"),
              ("#6b7179", "#8f969e"), ("#8a9099", "#6b727b"), ("#9aa0a8", "#5c636b"), ("#eceef0", "#1c1f23"),
              ("#4a3a1c", "#fff0d2"), ("#ffd98a", "#7a4f00"), ("#c8932f", "#d9a441"), ("#ff8f9c", "#c4161c"),
              ("#17171b", "#e9ebee"), ("#1f1f24", "#dde0e4"), ("#26262c", "#c3c9d0"),
              ("#e8e8ec", "#1c1f23"), ("#3fbf6b", "#1b7f3b"), ("#5fd38a", "#1b7f3b"), ("#ff7b8b", "#c4161c"),
              ("#b8bec6", "#4a525c"), ("#9aa0a6", "#5c636b"), ("#ff6b6b", "#c4161c"), ("#ffb454", "#a85f00"), ("#e0a030", "#a86800"),
              ("#5ecb8a", "#1b7f3b"), ("#ff9a9a", "#c4161c"), ("#b0b6be", "#59616b"), ("#c4cad2", "#59616b"), ("#aab0b8", "#59616b"),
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
                  light="#3a3f46", mid="#2a2e34", dk="#0f1012", link="#ff6b7d")
             if dark else
             dict(win="#f3f4f6", text="#1c1f24", base="#ffffff", alt="#f6f7f9", btn="#ffffff", tip="#ffffff", mute="#8a8f98",
                  light="#ffffff", mid="#c9ccd2", dk="#9aa0a8", link="#b0102a"))
        pal = QPalette()
        R = QPalette.ColorRole
        for role, key in ((R.Window, "win"), (R.WindowText, "text"), (R.Base, "base"), (R.AlternateBase, "alt"), (R.Text, "text"),
                          (R.Button, "btn"), (R.ButtonText, "text"), (R.ToolTipBase, "tip"), (R.ToolTipText, "text"), (R.PlaceholderText, "mute"),
                          (R.Light, "light"), (R.Midlight, "light"), (R.Mid, "mid"), (R.Dark, "dk"), (R.Shadow, "dk"), (R.Link, "link"),
                          (R.BrightText, "text")):
            pal.setColor(role, QColor(c[key]))
        pal.setColor(R.Highlight, QColor("#d8132b"))
        pal.setColor(R.HighlightedText, QColor("#ffffff"))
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
