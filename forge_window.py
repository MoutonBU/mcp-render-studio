"""MOT Forge: the 3D workspace of MOT Studio Render.
3ds Max style menus, toolbar, four views and command panel, with a Houdini style shelf and node network, in one window.
Blender is only the hidden engine (stage 2); this window never shows Blender's own interface."""
import math
import os
import sys

import numpy as np
from PySide6.QtCore import Qt, QPointF, QRectF, Signal
from PySide6.QtGui import QAction, QColor, QIcon, QPainter, QPen, QBrush, QPolygonF, QPixmap, QFont, QActionGroup
from PySide6.QtWidgets import (QMenuBar, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton, QToolButton, QTabBar, QTabWidget, QStackedWidget,
                               QSlider, QDoubleSpinBox, QLineEdit, QColorDialog, QFrame, QSplitter, QStatusBar, QScrollArea, QGraphicsView, QGraphicsScene,
                               QGraphicsRectItem, QGraphicsPathItem, QGraphicsSimpleTextItem, QButtonGroup, QSizePolicy, QMessageBox)
from PySide6.QtGui import QPainterPath

import look

GOLD = "#d9c27a"
QSS = """
QMainWindow, QWidget#forge { background:#23262b; }
QWidget { color:#cfd3d9; font-size:12px; }
QMenuBar { background:#202328; color:#b9bec6; padding:0 6px; }
QMenuBar::item { padding:4px 9px; border-radius:3px; background:transparent; }
QMenuBar::item:selected { background:#3a3e46; color:#fff; }
QMenu { background:#2a2d33; color:#dfe3e8; border:1px solid #15171a; padding:4px; }
QMenu::item { padding:5px 22px 5px 12px; border-radius:3px; }
QMenu::item:selected { background:#3a3e46; }
QMenu::separator { height:1px; background:#3c4048; margin:4px 6px; }
QFrame#tool, QFrame#shelfbar { background:#2a2d33; border:0; }
QFrame#shelfbar { background:#202328; }
QToolButton { background:transparent; border:0; border-radius:4px; padding:4px 6px; color:#c4c9d1; }
QToolButton:hover { background:#3a3e46; }
QToolButton:checked { background:%(g)s; color:#1b1710; }
QPushButton { background:#3a3e46; border:0; border-radius:4px; padding:6px 8px; color:#dfe3e8; text-align:left; }
QPushButton:hover { background:#464b55; }
QPushButton:disabled { color:#6b7179; background:#30333a; }
QPushButton#primary { background:%(g)s; color:#1b1710; text-align:center; font-weight:600; }
QPushButton#primary:hover { background:#e6d28d; }
QTabBar#shelftabs::tab { padding:5px 13px; background:transparent; color:#98a0ab; border-top-left-radius:4px; border-top-right-radius:4px; }
QTabBar#shelftabs::tab:selected { background:#2f333a; color:#fff; }
QTabBar#cmdtabs::tab { padding:7px 0; background:#202328; color:#98a0ab; min-width:56px; }
QTabBar#cmdtabs::tab:selected { background:#2a2d33; color:%(g)s; border-bottom:2px solid %(g)s; }
QLabel#hint { background:#33372e; color:#e3dcc0; border-radius:5px; padding:7px 8px; }
QLabel#ttl { color:#98a0ab; font-size:11px; }
QLineEdit, QDoubleSpinBox { background:#363a42; border:1px solid #2c3037; border-radius:3px; padding:3px 5px; color:#eceef0; }
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button { width:0; }
QSlider::groove:horizontal { height:6px; background:#15171a; border-radius:3px; }
QSlider::handle:horizontal { width:6px; margin:-4px 0; background:%(g)s; border-radius:2px; }
QStatusBar { background:#181a1e; color:#98a0ab; }
QTabWidget::pane { border:0; border-top:2px solid #0f1013; }
QTabWidget > QTabBar::tab { padding:4px 12px; background:#2a2d33; color:#98a0ab; border:0; }
QTabWidget > QTabBar::tab:selected { background:#3a3e46; color:#fff; }
QTabWidget > QTabBar { background:#2a2d33; }
QScrollArea { border:0; }
""" % {"g": GOLD}


def logo_path():
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (here, getattr(sys, "_MEIPASS", here), os.getcwd()):
        p = os.path.join(base, "mot_logo.png")
        if os.path.exists(p):
            return p
    return ""


# ---------------------------------------------------------------- the scene: plain meshes, so the shell works without Blender
def _box():
    v = np.array([[x, y, z] for z in (0, 1) for y in (-.5, .5) for x in (-.5, .5)], float)
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    return v, f


def _grid(n=1):
    v = np.array([(-.5, -.5, 0), (.5, -.5, 0), (.5, .5, 0), (-.5, .5, 0)], float)
    return v, [(0, 1, 2, 3)]


def _sphere(nu=18, nv=12):
    v = [(0, 0, -.5)]
    for j in range(1, nv):
        a = math.pi * j / nv
        for i in range(nu):
            b = 2 * math.pi * i / nu
            v.append((.5 * math.sin(a) * math.cos(b), .5 * math.sin(a) * math.sin(b), -.5 * math.cos(a)))
    v.append((0, 0, .5))
    f = []
    for i in range(nu):
        f.append((0, 1 + (i + 1) % nu, 1 + i))
    for j in range(nv - 2):
        for i in range(nu):
            a = 1 + j * nu + i
            b = 1 + j * nu + (i + 1) % nu
            f.append((a, b, b + nu, a + nu))
    last = len(v) - 1
    for i in range(nu):
        f.append((last, last - nu + i, last - nu + (i + 1) % nu))
    return np.array(v, float), f


def _cyl(top=.5, n=24):
    v = []
    for z, r in ((0, .5), (1, top)):
        for i in range(n):
            b = 2 * math.pi * i / n
            v.append((r * math.cos(b), r * math.sin(b), z))
    v += [(0, 0, 0), (0, 0, 1)]
    f = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    f += [(2 * n, (i + 1) % n, i) for i in range(n)]
    if top > 0.001:
        f += [(2 * n + 1, n + i, n + (i + 1) % n) for i in range(n)]
    return np.array(v, float), f


def _torus(nu=24, nv=12, R=.35, r=.15):
    v = [((R + r * math.cos(2 * math.pi * j / nv)) * math.cos(2 * math.pi * i / nu), (R + r * math.cos(2 * math.pi * j / nv)) * math.sin(2 * math.pi * i / nu),
          r * math.sin(2 * math.pi * j / nv)) for i in range(nu) for j in range(nv)]
    f = [(i * nv + j, ((i + 1) % nu) * nv + j, ((i + 1) % nu) * nv + (j + 1) % nv, i * nv + (j + 1) % nv) for i in range(nu) for j in range(nv)]
    return np.array(v, float), f


PRIMS = {"Box": _box, "Sphere": _sphere, "Cylinder": lambda: _cyl(.5), "Cone": lambda: _cyl(0.0), "Torus": _torus, "Plane": _grid}
COLORS = ["#8aa0b8", "#b8a98a", "#9bb88a", "#b88a9b", "#8ab8b0", "#b8b08a"]


class Obj:
    def __init__(self, kind, name):
        self.kind, self.name = kind, name
        v, f = PRIMS[kind]()
        self.v, self.f = np.asarray(v, float), f
        self.pos = np.zeros(3)
        self.rot = 0.0
        self.size = np.array([2.0, 2.0, 2.0])
        self.color = QColor(COLORS[hash(name) % len(COLORS)])
        self.visible = True

    def world(self):
        c, s = math.cos(math.radians(self.rot)), math.sin(math.radians(self.rot))
        R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        return (self.v * self.size) @ R.T + self.pos


class Scene:
    def __init__(self):
        self.objs, self.sel = [], None
        self.count = {}

    def add(self, kind):
        self.count[kind] = self.count.get(kind, 0) + 1
        o = Obj(kind, "%s_%02d" % (kind, self.count[kind]))
        if kind == "Plane":
            o.size = np.array([8.0, 8.0, 1.0])
        if kind == "Sphere":
            o.pos[2] = 1.0
        self.objs.append(o)
        self.sel = o
        return o

    def remove(self, o):
        if o in self.objs:
            self.objs.remove(o)
        if self.sel is o:
            self.sel = self.objs[-1] if self.objs else None


# ---------------------------------------------------------------- one view: perspective, top, front or left
class ForgeView(QWidget):
    changed = Signal()
    picked = Signal(object)

    def __init__(self, scene, kind, tool_of):
        super().__init__()
        self.sc, self.kind, self.tool_of = scene, kind, tool_of
        self.az, self.el = 35.0, 28.0
        self.dist = 22.0
        self.ctr = np.array([0.0, 0.0, 0.5])
        self.zoom = 22.0                      # ortho: pixels per metre
        self.shade = kind == "Perspective"
        self.setMinimumSize(120, 90)
        self.setMouseTracking(True)
        self._drag = None
        self.active = False

    # view maths: returns screen xy and depth for world points
    def project(self, P):
        w, h = self.width(), self.height()
        P = np.asarray(P, float) - self.ctr
        if self.kind == "Perspective":
            a, e = math.radians(self.az), math.radians(self.el)
            ca, sa, ce, se = math.cos(a), math.sin(a), math.cos(e), math.sin(e)
            x = P[:, 0] * ca + P[:, 1] * sa
            y = -P[:, 0] * sa + P[:, 1] * ca
            z = P[:, 2]
            yy = y * ce + z * se                # depth axis (away from the eye)
            zz = -y * se + z * ce
            d = self.dist + yy
            d = np.maximum(d, 0.2)
            f = min(w, h) * 1.15
            return np.stack([w / 2 + x / d * f, h / 2 - zz / d * f], 1), d
        if self.kind == "Top":
            x, y, z, dep = P[:, 0], P[:, 1], P[:, 2], -P[:, 2]
        elif self.kind == "Front":
            x, y, z, dep = P[:, 0], P[:, 2], P[:, 1], P[:, 1]
        else:                                    # Left
            x, y, z, dep = -P[:, 1], P[:, 2], P[:, 0], P[:, 0]
        return np.stack([w / 2 + x * self.zoom, h / 2 - y * self.zoom], 1), dep

    def unit_move(self, dx, dy):
        """world movement for a screen drag"""
        if self.kind == "Perspective":
            k = self.dist / (min(self.width(), self.height()) * 1.15)
            a = math.radians(self.az)
            right = np.array([math.cos(a), -math.sin(a), 0.0])
            fwd = np.array([math.sin(a), math.cos(a), 0.0])
            return right * dx * k - fwd * dy * k
        k = 1.0 / self.zoom
        if self.kind == "Top":
            return np.array([dx * k, -dy * k, 0.0])
        if self.kind == "Front":
            return np.array([dx * k, 0.0, -dy * k])
        return np.array([0.0, -dx * k, -dy * k])

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#3b3f46"))
        self._grid(p)
        faces = []
        for o in self.sc.objs:
            if not o.visible:
                continue
            W = o.world()
            S, D = self.project(W)
            for fi in o.f:
                idx = list(fi)
                n = np.cross(W[idx[1]] - W[idx[0]], W[idx[2]] - W[idx[0]])
                nl = np.linalg.norm(n)
                n = n / nl if nl else n
                faces.append((float(D[idx].mean()), o, S[idx], n))
        faces.sort(key=lambda t: -t[0])
        light = np.array([.4, -.5, .75])
        light /= np.linalg.norm(light)
        for _d, o, pts, n in faces:
            sel = o is self.sc.sel
            poly = QPolygonF([QPointF(*q) for q in pts])
            if self.shade:
                k = 0.45 + 0.55 * abs(float(n @ light))
                c = QColor(o.color)
                c = QColor(min(255, int(c.red() * k)), min(255, int(c.green() * k)), min(255, int(c.blue() * k)))
                p.setBrush(QBrush(c))
                p.setPen(QPen(QColor(GOLD) if sel else c.darker(140), 1.2 if sel else 0.6))
            else:
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(QColor(GOLD) if sel else QColor("#9aa86f"), 1.2 if sel else 0.8))
            p.drawPolygon(poly)
        p.setPen(QColor("#cfd3d9"))
        f = QFont(p.font())
        f.setPointSizeF(8.5)
        p.setFont(f)
        p.drawText(8, 16, "[+] [%s] [%s]" % (self.kind, "Shaded" if self.shade else "Wireframe"))
        if self.active:
            p.setPen(QPen(QColor(GOLD), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(self.rect().adjusted(1, 1, -1, -1))
        p.end()

    def _grid(self, p):
        n = 10
        L = []
        for i in range(-n, n + 1):
            L.append(((i, -n, 0), (i, n, 0), i == 0))
            L.append(((-n, i, 0), (n, i, 0), i == 0))
        a = np.array([l[0] for l in L], float)
        b = np.array([l[1] for l in L], float)
        if self.kind == "Front":                 # a floor line only
            L = [((-n, 0, 0), (n, 0, 0), True)]
            a, b = np.array([L[0][0]], float), np.array([L[0][1]], float)
        elif self.kind == "Left":
            L = [((0, -n, 0), (0, n, 0), True)]
            a, b = np.array([L[0][0]], float), np.array([L[0][1]], float)
        A, _ = self.project(a)
        B, _ = self.project(b)
        for i, l in enumerate(L):
            p.setPen(QPen(QColor("#6a6f78") if l[2] else QColor("#4a4f57"), 1))
            p.drawLine(QPointF(*A[i]), QPointF(*B[i]))

    # picking: nearest face under the cursor, front-most
    def pick(self, pos):
        best, bd = None, 1e9
        pt = QPointF(pos)
        for o in self.sc.objs:
            if not o.visible:
                continue
            W = o.world()
            S, D = self.project(W)
            for fi in o.f:
                idx = list(fi)
                if QPolygonF([QPointF(*q) for q in S[idx]]).containsPoint(pt, Qt.FillRule.OddEvenFill):
                    d = float(D[idx].mean())
                    if d < bd:
                        best, bd = o, d
        return best

    def mousePressEvent(self, e):
        self.setFocus()
        self.picked.emit(self)
        self._drag = (e.position(), e.button())
        if e.button() == Qt.MouseButton.LeftButton:
            o = self.pick(e.position())
            self.sc.sel = o
            self.changed.emit()

    def mouseMoveEvent(self, e):
        if not self._drag:
            return
        p0, btn = self._drag
        d = e.position() - p0
        self._drag = (e.position(), btn)
        if btn == Qt.MouseButton.RightButton and self.kind == "Perspective":
            self.az -= d.x() * 0.5
            self.el = max(-85, min(85, self.el + d.y() * 0.5))
        elif btn == Qt.MouseButton.MiddleButton:
            self.ctr -= self.unit_move(d.x(), d.y())
        elif btn == Qt.MouseButton.LeftButton and self.sc.sel is not None and self.tool_of() == "move":
            self.sc.sel.pos += self.unit_move(d.x(), d.y())
        elif btn == Qt.MouseButton.LeftButton and self.sc.sel is not None and self.tool_of() == "rotate":
            self.sc.sel.rot += d.x() * 0.6
        elif btn == Qt.MouseButton.LeftButton and self.sc.sel is not None and self.tool_of() == "scale":
            self.sc.sel.size = np.maximum(0.05, self.sc.sel.size * (1 + d.x() * 0.01))
        self.changed.emit()

    def mouseReleaseEvent(self, _e):
        self._drag = None

    def wheelEvent(self, e):
        k = 0.9 if e.angleDelta().y() > 0 else 1.1
        if self.kind == "Perspective":
            self.dist = max(2.0, min(200.0, self.dist * k))
        else:
            self.zoom = max(3.0, min(400.0, self.zoom / k))
        self.update()


# ---------------------------------------------------------------- the node network (Houdini style): objects as nodes
class Network(QGraphicsView):
    def __init__(self, scene):
        super().__init__()
        self.sc = scene
        self.g = QGraphicsScene(self)
        self.setScene(self.g)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setBackgroundBrush(QColor("#1c1e22"))
        self.setFrameShape(QFrame.Shape.NoFrame)

    def rebuild(self):
        self.g.clear()
        if not self.sc.objs:
            t = self.g.addSimpleText("Empty. Add a shape from the Create tab and it appears here as a node.")
            t.setBrush(QColor("#6f7681"))
            return
        for i, o in enumerate(self.sc.objs):
            x, y = 20 + (i % 5) * 150, 20 + (i // 5) * 50
            r = QGraphicsRectItem(x, y, 130, 28)
            r.setBrush(QColor(GOLD) if o is self.sc.sel else QColor("#4a5b78"))
            r.setPen(QPen(QColor("#fff") if o is self.sc.sel else QColor("#6f86ab"), 1.4))
            self.g.addItem(r)
            t = QGraphicsSimpleTextItem(o.name, r)
            t.setBrush(QColor("#1b1710") if o is self.sc.sel else QColor("#e9ecef"))
            t.setPos(x + 10, y + 6)


# ---------------------------------------------------------------- the window
class ForgeWindow(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("MOT Forge")
        lp = logo_path()
        if lp:
            self.setWindowIcon(QIcon(lp))
        self.resize(1360, 860)
        self.setStyleSheet(QSS)
        self.sc = Scene()
        self.tool = "select"
        self.simple = bool(look.SETTINGS.get("forge_simple", True))
        self._build()
        self.refresh()

    # ---- building the window
    def _build(self):
        root = QWidget()
        root.setObjectName("forge")
        self.setCentralWidget(root)
        lay = QVBoxLayout(root)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        lay.addWidget(self._titlebar())
        self._mbar = QMenuBar()
        lay.addWidget(self._mbar)
        self._menus()
        lay.addWidget(self._toolbar())
        lay.addWidget(self._shelf())
        main = QSplitter(Qt.Orientation.Horizontal)
        main.setHandleWidth(2)
        left = QSplitter(Qt.Orientation.Vertical)
        left.setHandleWidth(2)
        self.views = [ForgeView(self.sc, k, lambda: self.tool) for k in ("Perspective", "Top", "Front", "Left")]
        for v in self.views:
            v.changed.connect(self.refresh)
            v.picked.connect(self._activate)
        self.grid_host = QWidget()
        self.vgrid = QGridLayout(self.grid_host)
        self.vgrid.setContentsMargins(2, 2, 2, 2)
        self.vgrid.setSpacing(2)
        self.grid_host.setStyleSheet("background:#0f1013;")
        left.addWidget(self.grid_host)
        self.bottom = QTabWidget()
        self.net = Network(self.sc)
        self.bottom.addTab(self.net, look.make_icon("layers", "#cfd3d9", 14), "Network")
        self.bottom.addTab(self._placeholder("Spreadsheet: every point and face of the selected shape, as a table. Comes in the next step."), "Spreadsheet")
        self.bottom.addTab(self._placeholder("USD Stage: the tree of everything inside your USD files. Comes with the USD step."), "USD Stage")
        left.addWidget(self.bottom)
        left.setStretchFactor(0, 4)
        left.setStretchFactor(1, 1)
        left.setSizes([560, 190])
        main.addWidget(left)
        main.addWidget(self._command_panel())
        main.setStretchFactor(0, 1)
        main.setSizes([1090, 270])
        lay.addWidget(main, 1)
        lay.addWidget(self._timeline())
        sb = QStatusBar()
        self.setStatusBar(sb)
        self.st_sel, self.st_xyz = QLabel("Nothing selected"), QLabel("")
        sb.addWidget(self.st_sel, 1)
        sb.addPermanentWidget(self.st_xyz)
        sb.addPermanentWidget(QLabel("Grid 1 m"))
        self.engine_lab = QLabel("Engine: not started")
        sb.addPermanentWidget(self.engine_lab)
        self.set_layout("quad")
        self._activate(self.views[0])

    def _placeholder(self, text):
        w = QLabel(text)
        w.setAlignment(Qt.AlignmentFlag.AlignCenter)
        w.setStyleSheet("color:#6f7681; background:#1c1e22;")
        return w

    def _titlebar(self):
        f = QFrame()
        f.setStyleSheet("background:#181a1e;")
        f.setFixedHeight(36)
        h = QHBoxLayout(f)
        h.setContentsMargins(10, 0, 10, 0)
        lg = QLabel()
        lp = logo_path()
        if lp:
            pm = QPixmap(lp).scaledToHeight(26, Qt.TransformationMode.SmoothTransformation)
            lg.setPixmap(pm)
        h.addWidget(lg)
        t = QLabel("MOT Forge")
        t.setStyleSheet("color:#fff; font-size:14px; font-weight:600;")
        h.addWidget(t)
        s = QLabel("part of MOT Studio Render")
        s.setStyleSheet("color:#6f7681;")
        h.addWidget(s)
        h.addStretch(1)
        self.mode_btn = QPushButton()
        self.mode_btn.setCheckable(True)
        self.mode_btn.setChecked(self.simple)
        self.mode_btn.setToolTip("Simple mode shows hints and big plain buttons. Switch it off for the full tool set.")
        self.mode_btn.clicked.connect(self.set_simple)
        self._mode_text()
        h.addWidget(self.mode_btn)
        return f

    def _mode_text(self):
        self.mode_btn.setText("Simple mode: on" if self.simple else "Simple mode: off")

    def set_simple(self, on):
        self.simple = bool(on)
        look.SETTINGS["forge_simple"] = self.simple
        try:
            import mot_studio_render
            mot_studio_render.save_settings()
        except Exception:
            pass
        self._mode_text()
        self.hint.setVisible(self.simple)

    def _menus(self):
        mb = self._mbar
        def add(menu, items):
            m = mb.addMenu(menu)
            for it in items:
                if it is None:
                    m.addSeparator()
                else:
                    a = m.addAction(it[0], it[1])
                    if len(it) > 2:
                        a.setShortcut(it[2])
            return m
        add("&File", [("New scene", self.new_scene, "Ctrl+N"), ("Open model...", self._soon("Opening models"), "Ctrl+O"), ("Save scene...", self._soon("Saving"), "Ctrl+S"), None,
                      ("Import USD...", self._soon("USD import")), ("Export USD...", self._soon("USD export")), None, ("Close", self.close)])
        add("&Edit", [("Delete", self.delete_sel, "Del"), ("Duplicate", self.duplicate_sel, "Ctrl+D"), None, ("Select none", self.select_none, "Ctrl+Shift+A")])
        add("&Tools", [("Move", lambda: self.set_tool("move"), "W"), ("Rotate", lambda: self.set_tool("rotate"), "E"), ("Scale", lambda: self.set_tool("scale"), "R"), ("Select", lambda: self.set_tool("select"), "Q")])
        add("&Group", [("Group selected", self._soon("Groups"))])
        add("&Views", [("Four views", lambda: self.set_layout("quad")), ("Perspective only", lambda: self.set_layout("one")), None, ("Reset views", self.reset_views, "Home")])
        cm = add("&Create", [(k, (lambda kk=k: self.add_shape(kk))) for k in PRIMS])
        add("&Modifiers", [("Taper, Bend, Twist, Array and more", self._soon("Modifiers"))])
        add("&Procedural", [("Scatter, Copy to points, PolyExtrude and more", self._soon("Procedural nodes"))])
        add("&USD", [("USD library", self._soon("The USD library"))])
        add("&Rendering", [("Render picture", self._soon("Rendering")), ("Send to Room viewer", self._soon("Send to Room viewer"))])
        add("&Help", [("How to start", self.show_help)])

    def _soon(self, what):
        def f():
            QMessageBox.information(self, "MOT Forge", what + " comes in the next step of MOT Forge.")
        return f

    def show_help(self):
        QMessageBox.information(self, "MOT Forge", "1. Pick a shape on the right (Create) and it appears in the views.\n2. Click a shape to select it, then use Move, Rotate or Scale on the toolbar and drag.\n"
                                "3. Right-drag in the Perspective view to turn, middle-drag to slide, wheel to zoom.\n4. The Modify tab changes size, position and colour.")

    def _toolbar(self):
        f = QFrame()
        f.setObjectName("tool")
        f.setFixedHeight(36)
        h = QHBoxLayout(f)
        h.setContentsMargins(8, 2, 8, 2)
        h.setSpacing(2)
        self.tool_btns = {}
        grp = QButtonGroup(self)
        for key, ic, tip in (("select", "target", "Select (Q): click a shape"), ("move", "orientation", "Move (W): drag the selected shape"),
                             ("rotate", "refresh", "Rotate (E): drag sideways to turn the selected shape"), ("scale", "expand", "Scale (R): drag sideways to make it bigger or smaller")):
            b = QToolButton()
            b.setIcon(look.make_icon(ic, "#c4c9d1", 18))
            b.setText(" " + key.capitalize())
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            b.setCheckable(True)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=0, k=key: self.set_tool(k))
            grp.addButton(b)
            self.tool_btns[key] = b
            h.addWidget(b)
        self.tool_btns["select"].setChecked(True)
        h.addSpacing(12)
        for txt, ic, fn, tip in (("Duplicate", "copy", self.duplicate_sel, "Make a copy (Ctrl+D)"), ("Delete", "trash", self.delete_sel, "Delete the selected shape (Del)")):
            b = QToolButton()
            b.setIcon(look.make_icon(ic, "#c4c9d1", 18))
            b.setText(" " + txt)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            h.addWidget(b)
        h.addSpacing(12)
        b = QToolButton()
        b.setIcon(look.make_icon("grid", "#c4c9d1", 18))
        b.setText(" Four views")
        b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        b.setCheckable(True)
        b.setChecked(True)
        b.setToolTip("Switch between four views and one big view")
        b.clicked.connect(lambda on: self.set_layout("quad" if on else "one"))
        self.quad_btn = b
        h.addWidget(b)
        h.addStretch(1)
        r = QPushButton("Render")
        r.setObjectName("primary")
        r.setIcon(look.make_icon("play", "#1b1710", 16))
        r.setToolTip("Rendering comes in a later step")
        r.clicked.connect(self._soon("Rendering"))
        h.addWidget(r)
        return f

    def _shelf(self):
        f = QFrame()
        f.setObjectName("shelfbar")
        h = QHBoxLayout(f)
        h.setContentsMargins(8, 4, 8, 0)
        h.setSpacing(0)
        tb = QTabBar()
        tb.setObjectName("shelftabs")
        tb.setDrawBase(False)
        for t in ("Modeling", "Procedural", "Scatter", "USD", "Lights", "Materials"):
            tb.addTab(t)
        self.shelf_stack = QStackedWidget()
        self.shelf_stack.setFixedHeight(34)
        shapes = QWidget()
        sh = QHBoxLayout(shapes)
        sh.setContentsMargins(10, 0, 0, 2)
        sh.setSpacing(4)
        for k, ic in (("Box", "cube"), ("Sphere", "globe"), ("Cylinder", "layers"), ("Plane", "floor"), ("Torus", "compass"), ("Cone", "roof")):
            b = QPushButton(k)
            b.setIcon(look.make_icon(ic, "#dfe3e8", 14))
            b.clicked.connect(lambda _=0, kk=k: self.add_shape(kk))
            sh.addWidget(b)
        sh.addStretch(1)
        self.shelf_stack.addWidget(shapes)
        for t in ("Procedural nodes", "Scatter", "USD assets", "Lights", "Materials"):
            l = QLabel("   %s come in the next steps of MOT Forge." % t)
            l.setStyleSheet("color:#6f7681;")
            self.shelf_stack.addWidget(l)
        tb.currentChanged.connect(self.shelf_stack.setCurrentIndex)
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(tb)
        h.addLayout(col)
        h.addWidget(self.shelf_stack, 1)
        return f

    def _command_panel(self):
        host = QWidget()
        host.setStyleSheet("background:#2a2d33;")
        host.setMinimumWidth(250)
        v = QVBoxLayout(host)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        self.cmd_tabs = QTabBar()
        self.cmd_tabs.setObjectName("cmdtabs")
        self.cmd_tabs.setExpanding(True)
        self.cmd_tabs.setDrawBase(False)
        for t, ic in (("Create", "add"), ("Modify", "sliders"), ("Nodes", "layers"), ("USD", "cube")):
            self.cmd_tabs.addTab(look.make_icon(ic, "#98a0ab", 16), t)
        v.addWidget(self.cmd_tabs)
        self.hint = QLabel("Start here: 1. Click a shape below.  2. Click it in the view.  3. Press Move on the toolbar and drag it.")
        self.hint.setObjectName("hint")
        self.hint.setWordWrap(True)
        self.hint.setVisible(self.simple)
        hw = QWidget()
        hl = QVBoxLayout(hw)
        hl.setContentsMargins(8, 8, 8, 0)
        hl.addWidget(self.hint)
        v.addWidget(hw)
        self.cmd_stack = QStackedWidget()
        v.addWidget(self.cmd_stack, 1)
        # Create
        c = QWidget()
        cl = QVBoxLayout(c)
        cl.setContentsMargins(8, 4, 8, 8)
        lab = QLabel("Shapes")
        lab.setObjectName("ttl")
        cl.addWidget(lab)
        g = QGridLayout()
        g.setSpacing(4)
        for i, (k, ic) in enumerate((("Box", "cube"), ("Sphere", "globe"), ("Cylinder", "layers"), ("Cone", "roof"), ("Torus", "compass"), ("Plane", "floor"))):
            b = QPushButton(k)
            b.setIcon(look.make_icon(ic, "#dfe3e8", 16))
            b.setMinimumHeight(30)
            b.clicked.connect(lambda _=0, kk=k: self.add_shape(kk))
            g.addWidget(b, i // 2, i % 2)
        cl.addLayout(g)
        lab = QLabel("Lights and cameras")
        lab.setObjectName("ttl")
        cl.addWidget(lab)
        g = QGridLayout()
        g.setSpacing(4)
        for i, (k, ic) in enumerate((("Sun", "sun"), ("Light", "star"), ("Camera", "camera"), ("Spot", "target"))):
            b = QPushButton(k)
            b.setIcon(look.make_icon(ic, "#6b7179", 16))
            b.setEnabled(False)
            b.setToolTip("Comes in the next step")
            g.addWidget(b, i // 2, i % 2)
        cl.addLayout(g)
        cl.addStretch(1)
        self.cmd_stack.addWidget(c)
        # Modify
        m = QWidget()
        ml = QVBoxLayout(m)
        ml.setContentsMargins(8, 4, 8, 8)
        self.m_name = QLineEdit()
        self.m_name.editingFinished.connect(self._rename)
        ml.addWidget(self.m_name)
        self.spins = {}
        for lab_, key in (("Position X", "px"), ("Position Y", "py"), ("Position Z", "pz"), ("Turn (degrees)", "rot"), ("Width", "sx"), ("Depth", "sy"), ("Height", "sz")):
            r = QHBoxLayout()
            l = QLabel(lab_)
            l.setObjectName("ttl")
            s = QDoubleSpinBox()
            s.setRange(-10000, 10000)
            s.setDecimals(2)
            s.setSingleStep(0.1)
            s.valueChanged.connect(lambda val, k=key: self._set_prop(k, val))
            self.spins[key] = s
            r.addWidget(l, 1)
            r.addWidget(s, 1)
            ml.addLayout(r)
        cb = QPushButton("Colour...")
        cb.clicked.connect(self._pick_color)
        ml.addWidget(cb)
        self.m_empty = QLabel("Select a shape to change it.")
        self.m_empty.setObjectName("ttl")
        ml.addWidget(self.m_empty)
        ml.addStretch(1)
        self.m_widget = m
        self.cmd_stack.addWidget(m)
        for t in ("Nodes: Scatter, Copy to points, PolyExtrude, Subdivide, Mountain, Array and more. Needs the engine (next step).", "USD: save your shapes as USD assets and place them back, with a reload when the file changes. Needs the engine (next step)."):
            l = QLabel(t)
            l.setWordWrap(True)
            l.setAlignment(Qt.AlignmentFlag.AlignTop)
            l.setStyleSheet("color:#6f7681; padding:10px;")
            self.cmd_stack.addWidget(l)
        self.cmd_tabs.currentChanged.connect(self._cmd_changed)
        return host

    def _cmd_changed(self, i):
        self.cmd_stack.setCurrentIndex(i)
        self.hint.setText(("Start here: 1. Click a shape below.  2. Click it in the view.  3. Press Move on the toolbar and drag it.",
                           "Change the selected shape here: where it sits, how big it is, its colour.",
                           "Nodes build shapes by rules, like scattering shrubs. Coming in the next step.",
                           "USD assets are reusable models you save once and place many times. Coming in the next step.")[i])

    def _timeline(self):
        f = QFrame()
        f.setStyleSheet("background:#202328;")
        f.setFixedHeight(28)
        h = QHBoxLayout(f)
        h.setContentsMargins(10, 0, 10, 0)
        h.addWidget(QLabel("Time"))
        s = QSlider(Qt.Orientation.Horizontal)
        s.setRange(0, 100)
        s.setValue(0)
        s.setToolTip("The timeline is for animation, which comes later")
        h.addWidget(s, 1)
        self.t_lab = QLabel("0 / 100")
        s.valueChanged.connect(lambda v: self.t_lab.setText("%d / 100" % v))
        h.addWidget(self.t_lab)
        return f

    # ---- behaviour
    def _activate(self, view):
        for v in self.views:
            v.active = v is view
            v.update()

    def set_tool(self, k):
        self.tool = k
        self.tool_btns[k].setChecked(True)
        self.statusBar().showMessage({"select": "Select: click a shape", "move": "Move: drag the selected shape", "rotate": "Rotate: drag sideways", "scale": "Scale: drag sideways"}[k], 3000)

    def set_layout(self, mode):
        for v in self.views:
            self.vgrid.removeWidget(v)
            v.hide()
        if mode == "quad":
            for i, v in enumerate(self.views):
                self.vgrid.addWidget(v, i // 2, i % 2)
                v.show()
        else:
            self.vgrid.addWidget(self.views[0], 0, 0)
            self.views[0].show()
        self.quad_btn.setChecked(mode == "quad")

    def reset_views(self):
        for v in self.views:
            v.az, v.el, v.dist, v.zoom = 35.0, 28.0, 22.0, 22.0
            v.ctr = np.array([0.0, 0.0, 0.5])
            v.update()

    def add_shape(self, kind):
        self.sc.add(kind)
        self.refresh()
        self.statusBar().showMessage("%s added. Click it in a view, then use Move on the toolbar." % kind, 4000)

    def new_scene(self):
        self.sc.objs.clear()
        self.sc.sel = None
        self.sc.count.clear()
        self.refresh()

    def delete_sel(self):
        if self.sc.sel is not None:
            self.sc.remove(self.sc.sel)
            self.refresh()

    def duplicate_sel(self):
        o = self.sc.sel
        if o is None:
            return
        self.sc.count[o.kind] = self.sc.count.get(o.kind, 0) + 1
        n = Obj(o.kind, "%s_%02d" % (o.kind, self.sc.count[o.kind]))
        n.pos, n.rot, n.size, n.color = o.pos + np.array([1.0, 1.0, 0.0]), o.rot, o.size.copy(), QColor(o.color)
        self.sc.objs.append(n)
        self.sc.sel = n
        self.refresh()

    def select_none(self):
        self.sc.sel = None
        self.refresh()

    def _rename(self):
        if self.sc.sel is not None and self.m_name.text().strip():
            self.sc.sel.name = self.m_name.text().strip()
            self.refresh()

    def _set_prop(self, k, val):
        o = self.sc.sel
        if o is None or self._syncing:
            return
        if k in ("px", "py", "pz"):
            o.pos["xyz".index(k[1])] = val
        elif k == "rot":
            o.rot = val
        else:
            o.size["xyz".index(k[1])] = max(0.01, val)
        for v in self.views:
            v.update()
        self.net.rebuild()
        self._status()

    def _pick_color(self):
        o = self.sc.sel
        if o is None:
            return
        c = QColorDialog.getColor(o.color, self, "Colour")
        if c.isValid():
            o.color = c
            self.refresh()

    _syncing = False

    def _status(self):
        o = self.sc.sel
        if o is None:
            self.st_sel.setText("Nothing selected" if self.sc.objs else "Empty scene: add a shape from the Create tab")
            self.st_xyz.setText("")
        else:
            self.st_sel.setText("%s selected" % o.name)
            self.st_xyz.setText("X %.2f   Y %.2f   Z %.2f" % tuple(o.pos))

    def refresh(self):
        o = self.sc.sel
        self._syncing = True
        try:
            self.m_name.setText(o.name if o else "")
            self.m_name.setEnabled(o is not None)
            vals = {"px": o.pos[0], "py": o.pos[1], "pz": o.pos[2], "rot": o.rot, "sx": o.size[0], "sy": o.size[1], "sz": o.size[2]} if o else {}
            for k, s in self.spins.items():
                s.setEnabled(o is not None)
                s.setValue(float(vals.get(k, 0.0)))
            self.m_empty.setVisible(o is None)
        finally:
            self._syncing = False
        for v in self.views:
            v.update()
        self.net.rebuild()
        self._status()


_WIN = []


def open_forge(parent=None):
    """open (or raise) the MOT Forge window"""
    if _WIN and _WIN[0].isVisible():
        _WIN[0].raise_()
        _WIN[0].activateWindow()
        return _WIN[0]
    w = ForgeWindow(parent)
    w.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
    w.destroyed.connect(lambda *_: _WIN.clear())
    _WIN[:] = [w]
    w.show()
    return w
