"""Mouse-over look for the buttons on the Workspace cards.

A soft gold spotlight sits under the mouse and follows it across the button, the edge lights up gold, and it all fades in and out
(about 0.15 s). Done with style sheets only: a QGraphicsEffect (glow, shadow) inside a card makes the button vanish, see button_fx."""
from PySide6.QtCore import QEasingCurve, QEvent, QObject, QVariantAnimation, QElapsedTimer
from PySide6.QtWidgets import QPushButton

import look

FADE_MS = 150


def _mix(a, b, t):
    a, b = a.lstrip("#"), b.lstrip("#")
    return "#%02x%02x%02x" % tuple(int(int(a[i:i + 2], 16) + (int(b[i:i + 2], 16) - int(a[i:i + 2], 16)) * t) for i in (0, 2, 4))


class _Fx(QObject):
    def __init__(self, btn):
        super().__init__(btn)
        self.b = btn
        self.t = 0.0
        self.x, self.y = 0.5, 0.5
        self.down = False
        self.clock = QElapsedTimer()
        self.clock.start()
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(FADE_MS)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.valueChanged.connect(self._val)
        btn.setMouseTracking(True)
        btn.installEventFilter(self)
        self.paint()

    def _val(self, v):
        self.t = float(v)
        self.paint()

    def _go(self, to):
        self.anim.stop()
        self.anim.setStartValue(self.t)
        self.anim.setEndValue(float(to))
        self.anim.start()

    def _pos(self, e):
        w, h = max(1, self.b.width()), max(1, self.b.height())
        p = e.position()
        self.x, self.y = min(1.0, max(0.0, p.x() / w)), min(1.0, max(0.0, p.y() / h))

    def eventFilter(self, o, e):
        k = e.type()
        if k == QEvent.Type.Enter:
            try:
                self._pos(e)
            except Exception:
                pass
            self._go(1.0)
        elif k == QEvent.Type.Leave:
            self.down = False
            self._go(0.0)
        elif k == QEvent.Type.MouseMove and self.t > 0:
            self._pos(e)
            if self.clock.elapsed() > 25:            # at most ~40 repaints a second
                self.clock.restart()
                self.paint()
        elif k == QEvent.Type.MouseButtonPress:
            self.down = True
            self.paint()
        elif k == QEvent.Type.MouseButtonRelease:
            self.down = False
            self.paint()
        elif k == QEvent.Type.EnabledChange:
            self.paint()
        return False

    def paint(self):
        b, t = self.b, self.t
        run = b.objectName() == "run"
        light = look.light()
        if not b.isEnabled():
            t = 0.0
        if run:
            base, edge0, edge1, tx0, tx1 = "#b39a55", "#b39a55", "#fff3c4", "#1a1608", "#120f05"
            spot, mid = "#fff6d2", _mix("#b39a55", "#e8d394", t)
        else:
            base = "#e6e8eb" if light else "#1e1c18"
            edge0 = "#c9ccd2" if light else "#2a2721"
            edge1 = "#b39a55" if light else "#e8d59b"
            tx0, tx1 = ("#151412", "#151412") if light else ("#eceef0", "#fff6dc")
            spot, mid = _mix(base, "#d9c27e" if light else "#6b5a2c", t), _mix(base, "#efe3bd" if light else "#2f2817", t)
        if self.down and t > 0:
            spot = _mix(spot, "#000000", 0.25)
            mid = _mix(mid, "#000000", 0.2)
            base_d = _mix(base, "#000000", 0.15)
        else:
            base_d = base
        pad = "padding:5px 10px 3px 10px;" if self.down else "padding:4px 10px;"
        if t <= 0.001:
            bg = "background:%s;" % base
        else:
            bg = ("background:qradialgradient(cx:%.3f,cy:%.3f,radius:0.85,fx:%.3f,fy:%.3f,"
                  "stop:0 %s,stop:0.45 %s,stop:1 %s);" % (self.x, self.y, self.x, self.y, spot, mid, base_d))
        css = ("QPushButton{%sborder:1px solid %s;border-radius:8px;%scolor:%s;%s}"
               "QPushButton:disabled{background:%s;color:#77736a;border:1px solid %s;}"
               % (bg, _mix(edge0, edge1, t), pad, _mix(tx0, tx1, t), "font-weight:700;" if run else "", base, edge0))
        if css != b.styleSheet():
            b.setStyleSheet(css)


def install(root):
    """Give every button under `root` (a card's panel) the spotlight. Safe to call again: buttons that have it are skipped."""
    for b in root.findChildren(QPushButton):
        if not b.property("_card_fx"):
            b.setProperty("_card_fx", True)
            _Fx(b)


def refresh(root):
    """After a dark / light switch."""
    for b in root.findChildren(QPushButton):
        for f in b.findChildren(_Fx):
            f.paint()
