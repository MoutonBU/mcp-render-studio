"""MOT Forge: the 3D workspace of MOT Studio.
3ds Max style menus, toolbar, four views and command panel, with a Houdini style shelf and node network, in one window.
The modifiers, procedural nodes, USD and rendering are done by the 3D engine that runs hidden inside the program (forge_engine.py)."""
import json
import math
import os
import sys
import time

import numpy as np
from PySide6.QtCore import Qt, QPointF, QLineF, QRectF, Signal, QTimer
from PySide6.QtGui import QSurfaceFormat, QColor, QIcon, QPainter, QPen, QBrush, QPolygonF, QPixmap, QFont, QPainterPath
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtWidgets import (QMenuBar, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QPushButton, QToolButton, QTabBar, QTabWidget, QStackedWidget,
                               QSlider, QDoubleSpinBox, QSpinBox, QLineEdit, QColorDialog, QFrame, QSplitter, QStatusBar, QScrollArea, QGraphicsView, QGraphicsScene,
                               QGraphicsObject, QGraphicsSimpleTextItem, QButtonGroup, QMessageBox, QMenu, QComboBox, QCheckBox, QFileDialog, QInputDialog, QListWidget, QDialog,
                               QTableWidget, QTableWidgetItem, QProgressDialog, QAbstractItemView)

import look
import forge_scene as FS
from forge_scene import PRIMS, Obj, Scene, PR
import forge_engine
import engine_update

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
QPushButton#small { padding:2px 6px; }
QTabBar#shelftabs::tab { padding:5px 13px; background:transparent; color:#98a0ab; border-top-left-radius:4px; border-top-right-radius:4px; }
QTabBar#shelftabs::tab:selected { background:#2f333a; color:#fff; }
QTabBar#cmdtabs::tab { padding:7px 0; background:#202328; color:#98a0ab; min-width:56px; }
QTabBar#cmdtabs::tab:selected { background:#2a2d33; color:%(g)s; border-bottom:2px solid %(g)s; }
QLabel#hint { background:#33372e; color:#e3dcc0; border-radius:5px; padding:7px 8px; }
QLabel#ttl { color:#98a0ab; font-size:11px; }
QLabel#warn { color:#e0b45a; }
QFrame#mod { background:#31353c; border-radius:6px; }
QLineEdit, QDoubleSpinBox, QSpinBox, QComboBox { background:#363a42; border:1px solid #2c3037; border-radius:3px; padding:3px 5px; color:#eceef0; }
QComboBox::drop-down { border:0; width:16px; }
QComboBox QAbstractItemView { background:#2a2d33; color:#dfe3e8; selection-background-color:#3a3e46; }
QDoubleSpinBox::up-button, QDoubleSpinBox::down-button, QSpinBox::up-button, QSpinBox::down-button { width:0; }
QSlider::groove:horizontal { height:6px; background:#15171a; border-radius:3px; }
QSlider::handle:horizontal { width:6px; margin:-4px 0; background:%(g)s; border-radius:2px; }
QStatusBar { background:#181a1e; color:#98a0ab; }
QTabWidget::pane { border:0; border-top:2px solid #0f1013; }
QTabWidget > QTabBar::tab { padding:4px 12px; background:#2a2d33; color:#98a0ab; border:0; }
QTabWidget > QTabBar::tab:selected { background:#3a3e46; color:#fff; }
QTabWidget > QTabBar { background:#2a2d33; }
QScrollArea { border:0; }
QTableWidget, QListWidget { background:#1c1e22; border:0; gridline-color:#2a2d33; color:#cfd3d9; }
QHeaderView::section { background:#2a2d33; color:#98a0ab; border:0; padding:3px; }
QDialog { background:#23262b; }
""" % {"g": GOLD}


def look_data_dir():
    import fusion_bridge
    return fusion_bridge._data_dir()


def logo_path():
    here = os.path.dirname(os.path.abspath(__file__))
    for base in (here, getattr(sys, "_MEIPASS", here), os.getcwd()):
        p = os.path.join(base, "mot_logo.png")
        if os.path.exists(p):
            return p
    return ""


# ---------------------------------------------------------------- one view: perspective, top, front or left
VERT_SRC = """
attribute vec3 pos;
attribute vec3 nrm;
uniform mat4 mvp;
uniform mat3 nmat;
uniform vec3 ldir;
varying float k;
void main() {
    gl_Position = mvp * vec4(pos, 1.0);
    vec3 n = normalize(nmat * nrm);
    k = 0.45 + 0.55 * abs(dot(n, ldir));
}
"""
FRAG_SRC = """
uniform vec3 col;
varying float k;
void main() { gl_FragColor = vec4(col * k, 1.0); }
"""


def gl_available():
    """can this computer give us an OpenGL context? (checked once; the viewport falls back to the software drawing when not)"""
    try:
        from PySide6.QtGui import QOpenGLContext, QOffscreenSurface, QSurfaceFormat
        f = QSurfaceFormat()
        f.setVersion(2, 1)
        ctx = QOpenGLContext()
        ctx.setFormat(f)
        if not ctx.create():
            return False
        s = QOffscreenSurface()
        s.setFormat(ctx.format())
        s.create()
        ok = ctx.makeCurrent(s)
        ctx.doneCurrent()
        return bool(ok)
    except Exception:
        return False


class _ViewMixin:
    """everything a view does; the two classes below only differ in how they paint (software or graphics card)"""
    SHADE_LIMIT = 14000          # software drawing: triangles drawn filled, a bigger scene is drawn as lines
    LINE_LIMIT = 60000
    gl_on = False

    def _init_view(self, scene, kind, tool_of):
        self.sc, self.kind, self.tool_of = scene, kind, tool_of
        self.az, self.el, self.dist = 35.0, 28.0, 22.0
        self.ctr = np.array([0.0, 0.0, 0.5])
        self.zoom = 22.0
        self.shade = kind == "Perspective"
        self.setMinimumSize(120, 90)
        self._drag = None
        self.active = False
        self.sub_of = lambda: ("off", set(), None)    # (mode, selected numbers, the shape being edited), set by the window
        self._sub_drag = None
        self.preview_pix, self.preview_info = None, ""

    # world points (n,3) -> screen (n,2) and depth (n)
    def project(self, P):
        w, h = self.width(), self.height()
        P = np.asarray(P, float).reshape(-1, 3) - self.ctr
        if self.kind == "Perspective":
            a, e = math.radians(self.az), math.radians(self.el)
            ca, sa, ce, se = math.cos(a), math.sin(a), math.cos(e), math.sin(e)
            x = P[:, 0] * ca + P[:, 1] * sa
            y = -P[:, 0] * sa + P[:, 1] * ca
            z = P[:, 2]
            depth = y * ce - z * se
            up = y * se + z * ce
            d = np.maximum(self.dist + depth, 0.3)
            f = min(w, h) * 1.15
            return np.stack([w / 2 + x / d * f, h / 2 - up / d * f], 1), d
        if self.kind == "Top":
            x, y, dep = P[:, 0], P[:, 1], -P[:, 2]
        elif self.kind == "Front":
            x, y, dep = P[:, 0], P[:, 2], P[:, 1]
        else:
            x, y, dep = -P[:, 1], P[:, 2], P[:, 0]
        return np.stack([w / 2 + x * self.zoom, h / 2 - y * self.zoom], 1), dep

    def eye(self):
        a, e = math.radians(self.az), math.radians(self.el)
        return self.ctr + self.dist * np.array([math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e)])

    def unit_move(self, dx, dy):
        if self.kind == "Perspective":
            k = self.dist / (min(self.width(), self.height()) * 1.15)
            a = math.radians(self.az)
            right = np.array([math.cos(a), math.sin(a), 0.0])
            fwd = np.array([-math.sin(a), math.cos(a), 0.0])
            return right * dx * k - fwd * dy * k
        k = 1.0 / self.zoom
        if self.kind == "Top":
            return np.array([dx * k, -dy * k, 0.0])
        if self.kind == "Front":
            return np.array([dx * k, 0.0, -dy * k])
        return np.array([0.0, -dx * k, -dy * k])

    def _paint(self, p):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#3b3f46"))
        live = self.preview_pix is not None and self.kind == "Perspective"
        if live:
            p.drawPixmap(self.rect(), self.preview_pix)               # live preview: the picture takes the place of the shaded shapes
        else:
            self._grid(p)
        meshes = [o for o in self.sc.objs if o.is_mesh and o.visible]
        data, ghosts = [], []
        for o in meshes:
            V, T, E = o.geom()
            if len(V) == 0:
                continue
            W = o.world(V)
            S, D = self.project(W)
            (ghosts if o.template else data).append((o, W, S, D, T, E))
        filled_data, line_data, budget = [], [], (10 ** 9 if self.gl_on else self.SHADE_LIMIT)
        for d in sorted(data, key=lambda d: len(d[4])):       # software: the lightest shapes are drawn filled, a very heavy one (thousands of copies) as lines
            if self.shade and len(d[4]) <= budget:
                filled_data.append(d)
                budget -= len(d[4])
            else:
                line_data.append(d)
        filled = bool(filled_data)
        for _o, _W, S, _D, _T, E in ghosts:                  # template shapes: a pale ghost
            p.setPen(QPen(QColor("#8c95a3"), 0.8, Qt.PenStyle.DotLine))
            p.drawLines(self._lines(S, E, 12000))
        if live:
            filled_data, line_data = [], []
        if filled_data:
            if self.gl_on:
                self._gl_draw(p, filled_data)
            else:
                self._draw_filled(p, filled_data)
        if line_data:
            self._draw_lines(p, line_data)
        for o, _W, S, _D, _T, E in data + ghosts:            # the selected shape's outline in gold
            if o is self.sc.sel and len(E):
                p.setPen(QPen(look.tc(GOLD), 1.3))
                p.drawLines(self._lines(S, E, 20000))
        self._draw_sub(p, data)
        for o in self.sc.objs:
            if o.is_light and o.visible:
                self._glyph(p, o)
        f = QFont(p.font())
        f.setPointSizeF(8.5)
        p.setFont(f)
        if live:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(15, 16, 19, 200))
            p.drawRoundedRect(QRectF(4, 3, 250, 17), 4, 4)
        p.setPen(QColor("#cfd3d9"))
        p.drawText(8, 16, "[+] [%s] [Path traced, %s]" % (self.kind, self.preview_info) if live else "[+] [%s] [%s]" % (self.kind, ("Shaded (graphics card)" if self.gl_on else "Shaded") if filled else "Wireframe"))
        if self.active:
            p.setPen(QPen(look.tc(GOLD), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(self.rect().adjusted(1, 1, -1, -1))

    # ---- the graphics card
    def _gl_setup(self):
        from PySide6.QtOpenGL import QOpenGLShaderProgram, QOpenGLShader
        pr = QOpenGLShaderProgram(self)
        ok = pr.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, VERT_SRC) and pr.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, FRAG_SRC) and pr.link()
        if not ok:
            raise RuntimeError(pr.log())
        self._prog = pr
        self._gl_bufs = {}

    def _gl_matrix(self):
        """the same camera as project(), as a 4x4 matrix for the graphics card"""
        w, h = max(1, self.width()), max(1, self.height())
        a, e = math.radians(self.az), math.radians(self.el)
        ca, sa, ce, se = math.cos(a), math.sin(a), math.cos(e), math.sin(e)
        r0 = np.array([ca, sa, 0.0])
        r1 = np.array([-sa * se, ca * se, ce])
        r2 = np.array([-sa * ce, ca * ce, -se])
        f = min(w, h) * 1.15
        fx, fy = f / (w / 2.0), f / (h / 2.0)
        N, F = 0.3, 2000.0
        A, B = (F + N) / (F - N), -2 * F * N / (F - N)
        c = self.ctr
        M = np.zeros((4, 4))
        M[0, :3], M[0, 3] = fx * r0, -fx * r0 @ c
        M[1, :3], M[1, 3] = fy * r1, -fy * r1 @ c
        M[2, :3], M[2, 3] = A * r2, -A * (r2 @ c) + A * self.dist + B
        M[3, :3], M[3, 3] = r2, -(r2 @ c) + self.dist
        return M

    def _gl_buffer(self, o, V, T):
        from PySide6.QtOpenGL import QOpenGLBuffer
        tok = (id(V), len(V), len(T), getattr(o, "gl_ver", 0), tuple(o.size) if o.geo is None else 0)
        c = self._gl_bufs.get(o.name)
        if c is not None and c[0] == tok:
            return c[1], c[2]
        P = V[T].astype(np.float32)                                   # (n,3,3) corners of every triangle
        n = np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])
        ln = np.linalg.norm(n, axis=1)
        ln[ln == 0] = 1
        n = (n / ln[:, None]).astype(np.float32)
        data = np.concatenate([P.reshape(-1, 3), np.repeat(n, 3, axis=0)], axis=1).astype(np.float32)   # position + flat normal per corner
        if c is not None:
            c[1].destroy()
        buf = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
        buf.create()
        buf.bind()
        buf.allocate(data.tobytes(), data.nbytes)
        buf.release()
        self._gl_bufs[o.name] = (tok, buf, len(T) * 3)
        return buf, len(T) * 3

    def _gl_draw(self, p, items):
        from PySide6.QtGui import QOpenGLContext
        p.beginNativePainting()
        try:
            gl = QOpenGLContext.currentContext().functions()
            dpr = self.devicePixelRatioF()
            gl.glViewport(0, 0, int(self.width() * dpr), int(self.height() * dpr))
            gl.glEnable(0x0B71)                                      # depth test
            gl.glDepthFunc(0x0203)
            gl.glClear(0x00000100)                                   # clear depth
            pr = self._prog
            pr.bind()
            M = self._gl_matrix()
            Rz = lambda deg: np.array([[math.cos(math.radians(deg)), -math.sin(math.radians(deg)), 0], [math.sin(math.radians(deg)), math.cos(math.radians(deg)), 0], [0, 0, 1]])
            from PySide6.QtGui import QMatrix4x4, QMatrix3x3, QVector3D
            light = np.array([.4, -.5, .75])
            light /= np.linalg.norm(light)
            pl, nl = pr.attributeLocation("pos"), pr.attributeLocation("nrm")
            for o, _W, _S, _D, T, _E in items:
                V = o.geom()[0]
                if not len(T):
                    continue
                buf, count = self._gl_buffer(o, V, T)
                R = Rz(o.rot)
                model = np.eye(4)
                model[:3, :3], model[:3, 3] = R, o.pos
                mvp = M @ model
                pr.setUniformValue("mvp", QMatrix4x4(*[float(x) for x in mvp.flatten()]))
                pr.setUniformValue("nmat", QMatrix3x3([float(x) for x in R.flatten()]))
                pr.setUniformValue("ldir", QVector3D(*[float(x) for x in light]))
                c = o.color
                pr.setUniformValue("col", QVector3D(c.redF(), c.greenF(), c.blueF()))
                buf.bind()
                pr.enableAttributeArray(pl)
                pr.enableAttributeArray(nl)
                pr.setAttributeBuffer(pl, 0x1406, 0, 3, 24)
                pr.setAttributeBuffer(nl, 0x1406, 12, 3, 24)
                gl.glDrawArrays(0x0004, 0, count)
                pr.disableAttributeArray(pl)
                pr.disableAttributeArray(nl)
                buf.release()
            pr.release()
            gl.glDisable(0x0B71)
        finally:
            p.endNativePainting()

    def _draw_sub(self, p, data):
        mode, sel, so = self.sub_of()
        if mode == "off" or so is None or so.geo is None:
            return
        d = next((x for x in data if x[0] is so), None)
        if d is None:
            return
        _o, _W, S, _D, T, E = d
        if mode == "vertex":
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#c0c8d4"))
            for i, (x, y) in enumerate(S.tolist()):
                if i not in sel:
                    p.drawEllipse(QPointF(x, y), 2.2, 2.2)
            p.setBrush(QColor("#ff4040"))
            for i in sel:
                if i < len(S):
                    p.drawEllipse(QPointF(S[i][0], S[i][1]), 4.2, 4.2)
        elif mode == "edge":
            ids = [i for i in sel if i < len(E)]
            if ids:
                p.setPen(QPen(QColor("#ff8a1f"), 3))
                p.drawLines(self._lines(S, E[ids], 5000))
        else:
            P = so.polys
            if P is not None and len(P) == len(T) and sel:
                m = np.isin(P, list(sel))
                p.setPen(Qt.PenStyle.NoPen)
                c = QColor("#ff8a1f")
                c.setAlpha(150)
                p.setBrush(c)
                for tri in T[m]:
                    p.drawPolygon(QPolygonF([QPointF(*S[i]) for i in tri]))

    def sub_verts(self):
        """numbers of the points of the selected points, edges or faces"""
        mode, sel, so = self.sub_of()
        if so is None or so.geo is None or not sel:
            return []
        _V, T, E = so.geo
        if mode == "vertex":
            return sorted(i for i in sel if i < len(_V))
        if mode == "edge":
            return sorted({int(v) for i in sel if i < len(E) for v in E[i]})
        P = so.polys
        if P is None or len(P) != len(T):
            return []
        return sorted({int(v) for tri in T[np.isin(P, list(sel))] for v in tri})

    def pick_sub(self, pos):
        mode, _sel, so = self.sub_of()
        if so is None or so.geo is None:
            return None
        V, T, E = so.geo
        S, D = self.project(so.world(V))
        pt = np.array([pos.x(), pos.y()])
        if mode == "vertex":
            d = np.linalg.norm(S - pt, axis=1)
            i = int(d.argmin()) if len(d) else -1
            return i if i >= 0 and d[i] < 12 else None
        if mode == "edge":
            if not len(E):
                return None
            a, b = S[E[:, 0]], S[E[:, 1]]
            ab = b - a
            t = np.clip(((pt - a) * ab).sum(1) / np.maximum((ab * ab).sum(1), 1e-9), 0, 1)
            d = np.linalg.norm(a + ab * t[:, None] - pt, axis=1)
            i = int(d.argmin())
            return i if d[i] < 9 else None
        if so.polys is None or len(so.polys) != len(T):
            return None
        a, b, c = S[T[:, 0]], S[T[:, 1]], S[T[:, 2]]
        v0, v1, v2 = b - a, c - a, pt - a
        d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
        d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
        den = d00 * d11 - d01 * d01
        den[den == 0] = 1e-12
        u, v = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
        ins = (u >= -0.01) & (v >= -0.01) & (u + v <= 1.01)
        if not ins.any():
            return None
        idx = np.where(ins)[0]
        return int(so.polys[idx[D[T][idx].mean(1).argmin()]])

    @staticmethod
    def _lines(S, E, limit):
        if len(E) > limit:
            E = E[:: max(1, len(E) // limit)]
        a, b = S[E[:, 0]], S[E[:, 1]]
        return [QLineF(x0, y0, x1, y1) for (x0, y0), (x1, y1) in zip(a.tolist(), b.tolist())]

    def _draw_lines(self, p, data):
        for o, _W, S, _D, _T, E in data:
            p.setPen(QPen(QColor("#9aa86f"), 0.8))
            p.drawLines(self._lines(S, E, self.LINE_LIMIT // max(1, len(data))))

    def _draw_filled(self, p, data):
        light = np.array([.4, -.5, .75])
        light /= np.linalg.norm(light)
        items = []
        for o, W, S, D, T, E in data:
            if not len(T):
                continue
            n = np.cross(W[T[:, 1]] - W[T[:, 0]], W[T[:, 2]] - W[T[:, 0]])
            ln = np.linalg.norm(n, axis=1)
            ln[ln == 0] = 1
            k = 0.45 + 0.55 * np.abs((n / ln[:, None]) @ light)
            dep = D[T].mean(1)
            c = o.color
            base = np.array([c.red(), c.green(), c.blue()], float)
            for i in range(len(T)):
                items.append((dep[i], S[T[i]], k[i], base))
        items.sort(key=lambda t: -t[0])
        for _d, pts, k, base in items:
            col = (base * k).clip(0, 255).astype(int)
            c = QColor(int(col[0]), int(col[1]), int(col[2]))
            p.setBrush(QBrush(c))
            p.setPen(QPen(c, 0.6))
            p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in pts.tolist()]))

    def _glyph(self, p, o):
        S, _ = self.project(o.pos[None, :])
        x, y = S[0]
        sel = o is self.sc.sel
        p.setPen(QPen(look.tc(GOLD) if sel else QColor("#e3dcc0"), 1.6 if sel else 1.2))
        p.setBrush(Qt.BrushStyle.NoBrush)
        if o.kind == "Camera":
            p.drawRect(QRectF(x - 9, y - 6, 18, 12))
            p.drawLine(QPointF(x + 9, y), QPointF(x + 15, y - 5))
            p.drawLine(QPointF(x + 9, y), QPointF(x + 15, y + 5))
        else:
            p.drawEllipse(QPointF(x, y), 7, 7)
            for a in range(0, 360, 45):
                c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
                p.drawLine(QPointF(x + c * 10, y + s * 10), QPointF(x + c * 14, y + s * 14))
        if o.kind in ("Spot", "Camera") and sel:
            t = np.array([[o.params.get("tx", 0), o.params.get("ty", 0), o.params.get("tz", 0)]], float)
            T, _ = self.project(t)
            p.setPen(QPen(look.tc(GOLD), 1, Qt.PenStyle.DashLine))
            p.drawLine(QPointF(x, y), QPointF(*T[0]))

    def _grid(self, p):
        n = 10
        if self.kind in ("Perspective", "Top"):
            L = [((i, -n, 0), (i, n, 0), i == 0) for i in range(-n, n + 1)] + [((-n, i, 0), (n, i, 0), i == 0) for i in range(-n, n + 1)]
        elif self.kind == "Front":
            L = [((-n, 0, 0), (n, 0, 0), True)]
        else:
            L = [((0, -n, 0), (0, n, 0), True)]
        A, _ = self.project(np.array([l[0] for l in L], float))
        B, _ = self.project(np.array([l[1] for l in L], float))
        for i, l in enumerate(L):
            p.setPen(QPen(QColor("#6a6f78") if l[2] else QColor("#4a4f57"), 1))
            p.drawLine(QPointF(*A[i]), QPointF(*B[i]))

    def pick(self, pos):
        pt = np.array([pos.x(), pos.y()])
        best, bd = None, 1e18
        for o in self.sc.objs:
            if not o.visible or o.template == 1:
                continue
            if o.is_light:
                S, D = self.project(o.pos[None, :])
                if np.linalg.norm(S[0] - pt) < 14 and D[0] < bd:
                    best, bd = o, D[0]
                continue
            V, T, _E = o.geom()
            if len(T) == 0:
                continue
            S, D = self.project(o.world(V))
            a, b, c = S[T[:, 0]], S[T[:, 1]], S[T[:, 2]]
            v0, v1, v2 = b - a, c - a, pt - a
            d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
            d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
            den = d00 * d11 - d01 * d01
            den[den == 0] = 1e-12
            u = (d11 * d20 - d01 * d21) / den
            v = (d00 * d21 - d01 * d20) / den
            ins = (u >= -0.01) & (v >= -0.01) & (u + v <= 1.01)
            if ins.any():
                dep = D[T][ins].mean(1).min()
                if dep < bd:
                    best, bd = o, dep
        return best

    def mousePressEvent(self, e):
        self.setFocus()
        self.picked.emit(self)
        self._drag = (e.position(), e.button())
        mode, sel, so = self.sub_of()
        if e.button() == Qt.MouseButton.LeftButton and mode != "off" and so is not None and self.sc.sel is so:
            hit = self.pick_sub(e.position())
            if hit is not None and hit in sel and self.tool_of() == "move":
                self._sub_drag = np.zeros(3)                         # dragging what is already selected moves it
            else:
                self.sub_picked.emit(hit, bool(e.modifiers() & (Qt.KeyboardModifier.ShiftModifier | Qt.KeyboardModifier.ControlModifier)))
            return
        if e.button() == Qt.MouseButton.LeftButton:
            self.sc.sel = self.pick(e.position())
            self.changed.emit()

    def mouseMoveEvent(self, e):
        if not self._drag:
            return
        p0, btn = self._drag
        d = e.position() - p0
        self._drag = (e.position(), btn)
        o = self.sc.sel
        if self._sub_drag is not None and btn == Qt.MouseButton.LeftButton:
            _m, _s, so = self.sub_of()
            ids = self.sub_verts()
            if so is not None and ids:
                dw = self.unit_move(d.x(), d.y())
                self._sub_drag = self._sub_drag + dw
                c, s_ = math.cos(math.radians(so.rot)), math.sin(math.radians(so.rot))
                R = np.array([[c, -s_, 0], [s_, c, 0], [0, 0, 1]])
                so.geo[0][ids] += R.T @ dw                       # shown at once; the engine confirms when the drag ends
                so.gl_ver = getattr(so, "gl_ver", 0) + 1
                self.changed.emit()
            return
        if o is not None and o.locked and btn == Qt.MouseButton.LeftButton:
            o = None                                           # frozen: it can be selected but not moved
        t = self.tool_of()
        if btn == Qt.MouseButton.RightButton and self.kind == "Perspective":
            self.az -= d.x() * 0.5
            self.el = max(-85, min(85, self.el + d.y() * 0.5))
        elif btn == Qt.MouseButton.MiddleButton:
            self.ctr -= self.unit_move(d.x(), d.y())
        elif btn == Qt.MouseButton.LeftButton and o is not None and t == "move":
            o.pos += self.unit_move(d.x(), d.y())
        elif btn == Qt.MouseButton.LeftButton and o is not None and t == "rotate":
            o.rot += d.x() * 0.6
        elif btn == Qt.MouseButton.LeftButton and o is not None and t == "scale" and o.is_mesh:
            o.size = np.maximum(0.05, o.size * (1 + d.x() * 0.01))
        self.changed.emit()

    def mouseReleaseEvent(self, _e):
        self._drag = None
        if self._sub_drag is not None:
            d, self._sub_drag = self._sub_drag, None
            if float(np.abs(d).sum()) > 1e-9:
                self.sub_moved.emit(d)

    def wheelEvent(self, e):
        k = 0.9 if e.angleDelta().y() > 0 else 1.1
        if self.kind == "Perspective":
            self.dist = max(2.0, min(300.0, self.dist * k))
        else:
            self.zoom = max(3.0, min(400.0, self.zoom / k))
        self.update()


class ForgeViewSW(_ViewMixin, QWidget):
    changed = Signal()
    picked = Signal(object)
    sub_picked = Signal(object, bool)             # (element number or None, add to the selection)
    sub_moved = Signal(object)                    # world-space shift of the selected points, when the drag ends

    def __init__(self, scene, kind, tool_of):
        QWidget.__init__(self)
        self._init_view(scene, kind, tool_of)

    def paintEvent(self, _e):
        p = QPainter(self)
        self._paint(p)
        p.end()


class ForgeViewGL(_ViewMixin, QOpenGLWidget):
    changed = Signal()
    picked = Signal(object)
    sub_picked = Signal(object, bool)
    sub_moved = Signal(object)

    def __init__(self, scene, kind, tool_of):
        QOpenGLWidget.__init__(self)
        f = QSurfaceFormat()
        f.setVersion(2, 1)
        f.setDepthBufferSize(24)
        f.setSamples(4)
        self.setFormat(f)
        self._init_view(scene, kind, tool_of)
        self._prog = None
        self._gl_bufs = {}

    def initializeGL(self):
        try:
            self._gl_setup()
            self.gl_on = True
        except Exception as ex:
            self.gl_on = False                       # the shader would not build on this graphics card: draw by software instead
            print("MOT Forge: graphics card drawing is off:", ex)

    def paintGL(self):
        p = QPainter(self)
        self._paint(p)
        p.end()


# ---------------------------------------------------------------- the node network (Houdini style): every shape is a chain of nodes
NODE_W, NODE_H, RING_IN, RING_OUT = 158, 44, 52, 80
# (flag, hint, first angle, sweep): the wheel round a node, angles counter-clockwise from three o'clock like in Houdini
SEGMENTS = (("display", "Display / Render", 20, 60), ("template", "Template", -80, 60), ("bypass", "Bypass", 100, 60), ("info", "Information", 160, 40), ("lock", "Freeze (lock)", 200, 60))
SEG_COL = {"display": "#00b0ff", "template": "#e07be0", "bypass": "#e8c030", "info": "#9aa0a8", "lock": "#6fd0e8"}
TYPE_COL = {"edit": ("#a5603a", "#e0a070"), "shape": ("#4a6aa5", "#9b72d6"), "max": ("#4a8a5c", "#8fd0a0"), "node": ("#6a4aa5", "#c08fe0"), "auto": ("#a5774a", "#e0b080"), "light": ("#a58a3a", "#e0d080")}


def _sector(a0, sweep):
    p = QPainterPath()
    ro, ri = QRectF(-RING_OUT, -RING_OUT, 2 * RING_OUT, 2 * RING_OUT), QRectF(-RING_IN, -RING_IN, 2 * RING_IN, 2 * RING_IN)
    p.arcMoveTo(ro, a0)
    p.arcTo(ro, a0, sweep)
    p.arcTo(ri, a0 + sweep, -sweep)
    p.closeSubpath()
    return p


class HNode(QGraphicsObject):
    """one node in the network, drawn like a Houdini node: a flag strip with the node's cube, a halo, and a wheel of flags when the pointer is over it"""

    def __init__(self, net, o, idx, label, kind):
        super().__init__()
        self.net, self.o, self.idx, self.label, self.kind = net, o, idx, label, kind     # idx: -1 = the shape itself, else the index in o.mods
        self.hot, self.seg = False, None
        self.setAcceptHoverEvents(True)
        self.setZValue(1)
        t = QGraphicsSimpleTextItem(label, self)
        t.setBrush(QColor("#ffffff"))
        t.setPos(RING_OUT + 6, -9)
        self.mod = o.mods[idx] if idx >= 0 else None

    def boundingRect(self):
        return QRectF(-RING_OUT - 4, -RING_OUT - 30, 2 * RING_OUT + 8, 2 * RING_OUT + 34)

    def chip(self):
        return QRectF(-NODE_W / 2, -NODE_H / 2, NODE_W, NODE_H)

    # the second input of a node that works with another shape (Scatter, Copy to Points, Boolean...): drag a wire from the shape's bottom dot to it
    PIN_OUT, PIN_IN = QPointF(0, NODE_H / 2 + 1), QPointF(30, -NODE_H / 2 - 1)

    def pin_key(self):
        if self.mod is None:
            return None
        return next((sp["key"] for sp in self.net.win._mod_specs(self.mod) if sp["type"] == "object"), None)

    def pin_at(self, pos):
        if math.hypot(pos.x() - self.PIN_OUT.x(), pos.y() - self.PIN_OUT.y()) < 9:
            return "out"
        if self.pin_key() and math.hypot(pos.x() - self.PIN_IN.x(), pos.y() - self.PIN_IN.y()) < 9:
            return "in"
        return None

    def shape(self):
        p = QPainterPath()
        if self.hot:
            p.addEllipse(QRectF(-RING_OUT, -RING_OUT, 2 * RING_OUT, 2 * RING_OUT))
        p.addRect(self.chip())
        p.addEllipse(self.PIN_OUT, 9, 9)
        if self.pin_key():
            p.addEllipse(self.PIN_IN, 9, 9)
        return p

    # ---- flag state
    def state(self, flag):
        o, m = self.o, self.mod
        isdisp = o.disp_index() == self.idx
        if flag == "display":
            return isdisp and o.visible
        if flag == "template":
            return isdisp and o.template > 0
        if flag == "bypass":
            return o.bypass if m is None else not m.get("on", True)
        if flag == "lock":
            return o.locked if m is None else bool(m.get("lock"))
        return False

    def seg_at(self, pos):
        if self.chip().contains(pos):
            return None
        r = math.hypot(pos.x(), pos.y())
        if not (RING_IN - 6 <= r <= RING_OUT + 4):
            return None
        ang = math.degrees(math.atan2(-pos.y(), pos.x()))
        for key, _h, a0, sw in SEGMENTS:
            lo = a0 % 360
            if (ang % 360 - lo) % 360 <= sw:
                return key
        return None

    # ---- painting
    def paint(self, p, _opt, _w=None):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        o = self.o
        sel = o is self.net.win.sc.sel
        c1, c2 = TYPE_COL[self.kind]
        if not self.hot:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(c1))
            p.drawEllipse(QPointF(0, 0), 52, 52)
            p.setBrush(QColor(c2))
            p.drawEllipse(QPointF(0, 0), 38, 38)
        else:
            for key, hint, a0, sw in SEGMENTS:
                on = self.state(key)
                col = QColor(SEG_COL[key])
                fill = QColor(col)
                fill.setAlpha(120 if (on or self.seg == key) else 38)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(fill)
                path = _sector(a0, sw)
                p.drawPath(path)
                arc = QPainterPath()
                ro = QRectF(-RING_OUT, -RING_OUT, 2 * RING_OUT, 2 * RING_OUT)
                arc.arcMoveTo(ro, a0)
                arc.arcTo(ro, a0, sw)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(col if on else QColor("#767a80"), 3))
                p.drawPath(arc)
                mid = math.radians(a0 + sw / 2)
                cx, cy = math.cos(mid) * (RING_IN + RING_OUT) / 2, -math.sin(mid) * (RING_IN + RING_OUT) / 2
                self._icon(p, key, cx, cy, col if (on or self.seg == key) else QColor("#c8ccd2"))
            if self.seg:
                hint = next(h for k, h, _a, _s in SEGMENTS if k == self.seg)
                f = QFont(p.font())
                f.setPointSizeF(9)
                p.setFont(f)
                tw = p.fontMetrics().horizontalAdvance(hint) + 16
                r = QRectF(-tw / 2 - 30, -RING_OUT - 22, tw, 24)
                p.setPen(QPen(QColor("#d8d8d8"), 1))
                p.setBrush(QColor("#111111"))
                p.drawRoundedRect(r, 5, 5)
                p.setPen(QColor("#ffffff"))
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, hint)
        # the node itself
        ch = self.chip()
        p.setBrush(QColor("#d3d3d3") if not self.state("bypass") else QColor("#fff6c8"))
        p.setPen(QPen(QColor("#ffd400"), 2.4) if sel else QPen(QColor("#555555"), 1))
        p.drawRoundedRect(ch, 5, 5)
        p.setPen(QPen(QColor("#9d9d9d"), 1))
        for dx in (-NODE_W / 2 + 24, -NODE_W / 2 + 46, NODE_W / 2 - 46, NODE_W / 2 - 24):
            p.drawLine(QPointF(dx, ch.top() + 2), QPointF(dx, ch.bottom() - 2))
        left = QRectF(ch.left() + 2, ch.top() + 2, 22, NODE_H - 4)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#f1c40f") if self.state("bypass") else QColor("#e2dcbc"))
        p.drawRoundedRect(left, 3, 3)
        tpl = QRectF(ch.right() - 46, ch.top() + 2, 22, NODE_H - 4)
        p.setBrush(QColor("#e07be0") if self.state("template") else QColor("#cfcfcf"))
        p.drawRect(tpl)
        dsp = QRectF(ch.right() - 24, ch.top() + 2, 22, NODE_H - 4)
        p.setBrush(QColor("#00b0ff") if self.state("display") else QColor("#cfcfcf"))
        p.drawRoundedRect(dsp, 3, 3)
        self._cube(p, QColor(c1) if not self.state("bypass") else QColor("#b0a878"))
        if self.state("lock"):
            self._icon(p, "lock", ch.left() + 35, 0, QColor("#2aa0c0"), 6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#c9c9c9"))
        p.drawEllipse(QPointF(0, -NODE_H / 2 - 1), 5, 5)
        p.drawEllipse(self.PIN_OUT, 5, 5)
        k = self.pin_key()
        if k:
            linked = bool(self.mod["params"].get(k))
            p.setPen(QPen(QColor("#ff9a3c"), 1.6))
            p.setBrush(QColor("#ff9a3c") if linked else QColor("#1f1f1f"))
            p.drawEllipse(self.PIN_IN, 5, 5)

    def _cube(self, p, col):
        top = QPolygonF([QPointF(0, -13), QPointF(13, -6), QPointF(0, 1), QPointF(-13, -6)])
        left = QPolygonF([QPointF(-13, -6), QPointF(0, 1), QPointF(0, 15), QPointF(-13, 8)])
        right = QPolygonF([QPointF(13, -6), QPointF(0, 1), QPointF(0, 15), QPointF(13, 8)])
        p.setPen(QPen(QColor("#444444"), 1))
        for poly, k in ((top, 1.25), (left, 0.8), (right, 1.0)):
            p.setBrush(QColor(min(255, int(col.red() * k)), min(255, int(col.green() * k)), min(255, int(col.blue() * k))))
            p.drawPolygon(poly)

    def _icon(self, p, key, x, y, col, s=9):
        p.save()
        p.translate(x, y)
        pen = QPen(col, 2)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        if key == "display":                        # the eye
            e = QPainterPath()
            e.moveTo(-s, 0)
            e.quadTo(0, -s, s, 0)
            e.quadTo(0, s, -s, 0)
            p.drawPath(e)
            p.setBrush(col)
            p.drawEllipse(QPointF(0, 0), s * 0.32, s * 0.32)
        elif key == "bypass":                       # the down arrow
            p.setBrush(col)
            p.drawPolygon(QPolygonF([QPointF(-s * 0.7, -s * 0.1), QPointF(s * 0.7, -s * 0.1), QPointF(0, s * 0.8)]))
            p.drawLine(QPointF(0, -s * 0.9), QPointF(0, -s * 0.1))
        elif key == "info":
            f = QFont(p.font())
            f.setBold(True)
            f.setPointSizeF(12)
            p.setFont(f)
            p.drawText(QRectF(-s, -s, 2 * s, 2 * s), Qt.AlignmentFlag.AlignCenter, "i")
        elif key == "template":                     # the T
            p.drawLine(QPointF(-s * 0.7, -s * 0.6), QPointF(s * 0.7, -s * 0.6))
            p.drawLine(QPointF(0, -s * 0.6), QPointF(0, s * 0.8))
        else:                                       # the snowflake
            for a in (0, 60, 120):
                d = math.radians(a)
                p.drawLine(QPointF(-math.cos(d) * s * 0.8, -math.sin(d) * s * 0.8), QPointF(math.cos(d) * s * 0.8, math.sin(d) * s * 0.8))
        p.restore()

    # ---- pointer
    def hoverEnterEvent(self, e):
        self.hot = True
        self.setZValue(10)
        self.prepareGeometryChange()
        self.update()

    def hoverMoveEvent(self, e):
        s = self.seg_at(e.pos())
        if s != self.seg:
            self.seg = s
            self.update()

    def hoverLeaveEvent(self, e):
        self.hot, self.seg = False, None
        self.setZValue(1)
        self.prepareGeometryChange()
        self.update()

    def mousePressEvent(self, e):
        pin = self.pin_at(e.pos())
        if pin == "out":
            self.net.start_wire(self, e.scenePos())
            e.accept()
            return
        if pin == "in":
            self._pin_click = True
            e.accept()
            return
        s = self.seg_at(e.pos())
        if s:
            self.net.win.node_flag(self.o, self.idx, s)
        else:
            self.net.win.select(self.o)
        e.accept()

    def mouseMoveEvent(self, e):
        if self.net.wire_from is self:
            self.net.move_wire(e.scenePos())
        e.accept()

    def mouseReleaseEvent(self, e):
        if self.net.wire_from is self:
            self.net.end_wire(e.scenePos())
        elif getattr(self, "_pin_click", False):
            self._pin_click = False
            if self.pin_at(e.pos()) == "in":
                self.net.win.connect_ref(self.o, self.idx, "")                 # a click on a wired input unplugs it
        e.accept()


class Network(QGraphicsView):
    def __init__(self, win):
        super().__init__()
        self.win = win
        self.g = QGraphicsScene(self)
        self.setScene(self.g)
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setBackgroundBrush(QColor("#1f1f1f"))
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.scale(0.7, 0.7)
        self.wire_from, self.wire_item = None, None
        self.nodepos = {}

    def wheelEvent(self, e):
        k = 1.15 if e.angleDelta().y() > 0 else 1 / 1.15
        self.scale(k, k)

    # ---- wires dragged between nodes
    def start_wire(self, node, scene_pos):
        self.wire_from = node
        self.wire_item = self.g.addPath(QPainterPath(), QPen(QColor("#ff9a3c"), 2.4))
        self.wire_item.setZValue(20)
        self.move_wire(scene_pos)

    def _curve(self, a, b):
        p = QPainterPath(a)
        dy = max(30, abs(b.y() - a.y()) * 0.5)
        p.cubicTo(QPointF(a.x(), a.y() + dy), QPointF(b.x(), b.y() - dy), b)
        return p

    def move_wire(self, scene_pos):
        if self.wire_item is not None:
            self.wire_item.setPath(self._curve(self.wire_from.mapToScene(HNode.PIN_OUT), scene_pos))

    def end_wire(self, scene_pos):
        src = self.wire_from
        self.wire_from = None
        if self.wire_item is not None:
            self.g.removeItem(self.wire_item)
            self.wire_item = None
        for it in self.g.items(scene_pos):
            if isinstance(it, HNode) and it is not src and it.pin_key() and it.pin_at(it.mapFromScene(scene_pos)) == "in":
                self.win.connect_ref(it.o, it.idx, src.o.name)
                return
        self.win.statusBar().showMessage("Drop the wire on the orange input dot of a node that needs another shape (Scatter, Copy to Points, Boolean).", 6000)

    def rebuild(self):
        self.g.clear()
        self.wire_from, self.wire_item = None, None
        self.nodepos = {}
        sc = self.win.sc
        if not sc.objs:
            t = self.g.addSimpleText("Empty. Add a shape from the Create tab and it appears here as a node.")
            t.setBrush(QColor("#6f7681"))
            return
        for col, o in enumerate(sc.objs):
            x, y = col * 270, 0
            nodes = [(-1, o.name + (" (model)" if o.kind == "USD" else ""), "shape" if o.is_mesh else "light")]
            nodes += [(i, m["name"], m["type"] if m["type"] in ("max", "auto", "edit") else "node") for i, m in enumerate(o.mods)]
            prev = None
            for idx, label, kind in nodes:
                hn = HNode(self, o, idx, label, kind)
                hn.setPos(x, y)
                self.nodepos[(o.name, idx)] = QPointF(x, y)
                if prev is not None:
                    self.g.addLine(x, y - NODE_H / 2 - 1, x, prev + NODE_H / 2 + 1, QPen(QColor("#9a9a9a"), 2))
                self.g.addItem(hn)
                prev = y
                y += 100
        for o in sc.objs:                                   # the wires: from the bottom of the source shape's chain to the input it feeds
            for i, m in enumerate(o.mods):
                k = next((sp["key"] for sp in self.win._mod_specs(m) if sp["type"] == "object"), None)
                src = sc.by_name(m.get("params", {}).get(k, "")) if k else None
                if src is None or (o.name, i) not in self.nodepos:
                    continue
                last = len(src.mods) - 1
                a = self.nodepos.get((src.name, last))
                if a is None:
                    continue
                path = self._curve(QPointF(a.x(), a.y() + NODE_H / 2 + 1), QPointF(self.nodepos[(o.name, i)].x() + HNode.PIN_IN.x(), self.nodepos[(o.name, i)].y() + HNode.PIN_IN.y()))
                it = self.g.addPath(path, QPen(QColor("#ff9a3c"), 2))
                it.setZValue(0.5)
        self.g.setSceneRect(self.g.itemsBoundingRect().adjusted(-30, -30, 30, 30))


def param_row(spec, value, on_change, other_names=()):
    """one labelled editor for one modifier / node / light setting"""
    w = QWidget()
    h = QHBoxLayout(w)
    h.setContentsMargins(0, 0, 0, 0)
    h.setSpacing(6)
    lab = QLabel(spec["label"])
    lab.setObjectName("ttl")
    h.addWidget(lab, 1)
    t = spec["type"]
    lo = spec["lo"] if spec["lo"] is not None else -1e6
    hi = spec["hi"] if spec["hi"] is not None else 1e6
    if t == "float":
        s = QDoubleSpinBox()
        s.setRange(lo, hi)
        s.setDecimals(3)
        s.setSingleStep(spec.get("step") or 0.1)
        s.setValue(float(value))
        s.valueChanged.connect(lambda v: on_change(float(v)))
        h.addWidget(s, 1)
    elif t == "int":
        s = QSpinBox()
        s.setRange(int(lo), int(hi))
        s.setValue(int(value))
        s.valueChanged.connect(lambda v: on_change(int(v)))
        h.addWidget(s, 1)
    elif t == "bool":
        c = QCheckBox()
        c.setChecked(bool(value))
        c.toggled.connect(lambda v: on_change(bool(v)))
        h.addWidget(c, 1, Qt.AlignmentFlag.AlignRight)
    elif t == "enum":
        c = QComboBox()
        c.addItems(spec["items"])
        c.setCurrentText(str(value))
        c.currentTextChanged.connect(lambda v: on_change(v))
        h.addWidget(c, 1)
    elif t == "object":
        c = QComboBox()
        c.addItem("(choose a shape)")
        c.addItems(list(other_names))
        c.setCurrentText(value if value in other_names else "(choose a shape)")
        c.currentTextChanged.connect(lambda v: on_change("" if v.startswith("(") else v))
        h.addWidget(c, 1)
    elif t == "vec":
        vals = list(value)
        box = QHBoxLayout()
        for i in range(3):
            s = QDoubleSpinBox()
            s.setRange(lo, hi)
            s.setDecimals(2)
            s.setSingleStep(0.1)
            s.setValue(float(vals[i]))

            def ch(v, i=i):
                vals[i] = float(v)
                on_change(list(vals))
            s.valueChanged.connect(ch)
            box.addWidget(s)
        h.addLayout(box, 2)
    return w


class ForgeWindow(QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("MOT Forge")
        self.setWindowIcon(look.app_icon())
        self.resize(1360, 880)
        self.setStyleSheet(look.theme_qss(QSS))
        self.sc = Scene()
        self.tool = "select"
        self.path = ""
        self.simple = bool(look.SETTINGS.get("forge_simple", True))
        self.engine = forge_engine.Engine(look.SETTINGS)
        self.pv_engine = forge_engine.Engine(look.SETTINGS)            # a second engine for the live preview, so editing never waits for it
        self.engine.state_changed.connect(self._engine_state)
        self.auto, self._cat_stamp = engine_update.load_catalog()          # modifiers the engine in use offers beyond the hand-made ones
        self._geo_timer = QTimer(self)
        self._geo_timer.setSingleShot(True)
        self._geo_timer.timeout.connect(self._geo_sync)
        self._stack_obj = None
        self._syncing = False
        self.sub_mode, self.subsel, self.sub_obj, self.sub_idx = "off", set(), None, -1      # Edit Poly: points / edges / faces being selected
        self._want_sel = False
        self._build()
        self.refresh()
        t = QTimer(self)
        t.timeout.connect(self._usd_check)
        t.start(3000)
        QTimer.singleShot(2500, self._ensure_catalog)
        self._pv = {"on": False, "sig": None, "gen": 0, "busy": False, "stable": 0, "n": 0}
        self._pv_timer = QTimer(self)
        self._pv_timer.timeout.connect(self._pv_tick)

    # ------------------------------------------------------------ building the window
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
        use_gl = bool(look.SETTINGS.get("forge_gl", True)) and gl_available()
        self.views = [(ForgeViewGL if (use_gl and k == "Perspective") else ForgeViewSW)(self.sc, k, lambda: self.tool) for k in ("Perspective", "Top", "Front", "Left")]
        for v in self.views:
            v.changed.connect(self.refresh)
            v.picked.connect(self._activate)
            v.sub_of = lambda: (self.sub_mode, self.subsel, self.sub_obj)
            v.sub_picked.connect(self._sub_pick)
            v.sub_moved.connect(self._sub_move)
        self.grid_host = QWidget()
        self.vgrid = QGridLayout(self.grid_host)
        self.vgrid.setContentsMargins(2, 2, 2, 2)
        self.vgrid.setSpacing(2)
        self.grid_host.setStyleSheet("background:#0f1013;")
        left.addWidget(self.grid_host)
        self.bottom = QTabWidget()
        self.net = Network(self)
        self.bottom.addTab(self.net, look.make_icon("layers", "#cfd3d9", 14), "Network")
        self.sheet = QTableWidget(0, 4)
        self.sheet.setHorizontalHeaderLabels(["Point", "X", "Y", "Z"])
        self.sheet.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bottom.addTab(self.sheet, "Spreadsheet")
        self.stage = QTableWidget(0, 3)
        self.stage.setHorizontalHeaderLabels(["USD shape", "File", "State"])
        self.stage.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.stage.horizontalHeader().setStretchLastSection(True)
        self.bottom.addTab(self.stage, "USD Stage")
        left.addWidget(self.bottom)
        left.setSizes([500, 280])
        main.addWidget(left)
        main.addWidget(self._command_panel())
        main.setSizes([1030, 330])
        lay.addWidget(main, 1)
        lay.addWidget(self._timeline())
        sb = QStatusBar()
        self.setStatusBar(sb)
        self.st_sel, self.st_xyz = QLabel("Nothing selected"), QLabel("")
        sb.addWidget(self.st_sel, 1)
        sb.addPermanentWidget(self.st_xyz)
        sb.addPermanentWidget(QLabel("Grid 1 m"))
        self.engine_lab = QLabel("Engine: idle")
        sb.addPermanentWidget(self.engine_lab)
        self.set_layout("quad")
        self._activate(self.views[0])

    def _titlebar(self):
        f = QFrame()
        f.setStyleSheet("background:#181a1e;")
        f.setFixedHeight(36)
        h = QHBoxLayout(f)
        h.setContentsMargins(10, 0, 10, 0)
        lg = QLabel()
        lg.setPixmap(look.logo_pixmap().scaledToHeight(29, Qt.TransformationMode.SmoothTransformation))
        h.addWidget(lg)
        brand = QLabel("MOT")
        brand.setStyleSheet("color:#edeef1;font-family:'Arial Black', Arial;font-size:21px;font-weight:900;letter-spacing:-1px;padding-right:14px;border-right:1px solid #42464c;")
        h.addWidget(brand)
        t = QLabel("Forge")
        t.setStyleSheet("color:#fff; font-size:14px; font-weight:600;")
        h.addWidget(t)
        s = QLabel("part of MOT Studio")
        s.setStyleSheet("color:#6f7681;")
        h.addWidget(s)
        self.file_lab = QLabel("")
        self.file_lab.setStyleSheet("color:#6f7681;")
        h.addWidget(self.file_lab)
        h.addStretch(1)
        self.mode_btn = QPushButton()
        self.mode_btn.setCheckable(True)
        self.mode_btn.setChecked(self.simple)
        self.mode_btn.setToolTip("Simple mode shows hints for beginners. Switch it off for a tidier panel.")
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
        add("&File", [("New scene", self.new_scene, "Ctrl+N"), ("Open scene...", self.open_scene, "Ctrl+O"), ("Save scene", self.save_scene, "Ctrl+S"), ("Save scene as...", lambda: self.save_scene(True)), None,
                      ("Import model (ArchiCAD OBJ, FBX, glTF, USD)...", self.import_usd), ("Export selected as USD...", self.export_usd), ("Export whole scene as USD (Houdini, Maya)...", self.export_usd_all), None, ("Close", self.close)])
        add("&Edit", [("Delete", self.delete_sel, "Del"), ("Duplicate", self.duplicate_sel, "Ctrl+D"), None, ("Select none", self.select_none, "Ctrl+Shift+A")])
        add("&Tools", [("Select", lambda: self.set_tool("select"), "Q"), ("Move", lambda: self.set_tool("move"), "W"), ("Rotate", lambda: self.set_tool("rotate"), "E"), ("Scale", lambda: self.set_tool("scale"), "R")])
        vm = add("&Views", [("Four views", lambda: self.set_layout("quad")), ("Perspective only", lambda: self.set_layout("one")), None, ("Reset views", self.reset_views, "Home"), None])
        a = vm.addAction("Use the graphics card (reopen MOT Forge to apply)")
        a.setCheckable(True)
        a.setChecked(bool(look.SETTINGS.get("forge_gl", True)))
        a.toggled.connect(self._set_gl)
        add("&Create", [(k, (lambda kk=k: self.add_shape(kk))) for k in list(PRIMS) + list(FS.LIGHT_KINDS)])
        self._mods_menu = self._mbar.addMenu("&Modifiers")
        self._mods_menu.setToolTipsVisible(True)
        self._fill_mods(self._mods_menu)
        pm = self._mbar.addMenu("&Procedural")
        pm.setToolTipsVisible(True)
        for n, (doc, _p) in PR.NODES.items():
            a = pm.addAction(n, lambda nn=n: self.add_mod("node", nn))
            a.setToolTip(doc)
        add("&USD", [("Import USD...", self.import_usd), ("Export selected as USD...", self.export_usd), ("Export whole scene as USD (Houdini, Maya)...", self.export_usd_all), ("Reload changed USD", self.reload_usd)])
        add("&Rendering", [("Render picture...", self.render_dialog, "F9"), ("Live preview on / off", lambda: self.set_live(not self._pv["on"]), "F10")])
        add("&Help", [("How to start", self.show_help), None, ("Update the 3D engine...", self.update_engine), ("Licences", self.show_licences)])

    def _fill_mods(self, m):
        m.clear()
        m.addAction("Edit Poly", lambda: self.add_mod("edit", "Edit Poly")).setToolTip("Select points, edges or faces in the views and extrude, inset, bevel, move or delete them")
        m.addSeparator()
        for n, (doc, _p) in PR.MODS.items():
            m.addAction(n, lambda nn=n: self.add_mod("max", nn)).setToolTip(doc)
        if self.auto:
            sub = m.addMenu("More modifiers (from the engine)")
            sub.setToolTipsVisible(True)
            for n, d in sorted(self.auto.items()):
                sub.addAction(n, lambda nn=n: self.add_mod("auto", nn)).setToolTip(d.get("doc", ""))

    def _mod_specs(self, m):
        if m["type"] == "edit":
            return []
        if m["type"] == "auto":
            return self.auto.get(m["name"], {}).get("params", [])
        return (PR.MODS if m["type"] == "max" else PR.NODES)[m["name"]][1]

    def _ensure_catalog(self):
        """ask the engine which modifiers it has; done again whenever the engine changes, so new ones appear by themselves"""
        if not self.engine.available() or (self.auto and self._cat_stamp == engine_update.stamp()):
            return

        def got(r):
            if r.get("ok") and r.get("catalog") is not None:
                self.auto = r["catalog"]
                engine_update.save_catalog(self.auto)
                self._cat_stamp = engine_update.stamp()
                self._fill_mods(self._mods_menu)
        self.engine.request({"cmd": "catalog"}, got, key="catalog")

    def update_engine(self):
        engine_update.run_dialog(self)

    def show_licences(self):
        QMessageBox.information(self, "Licences", "MOT Forge uses a free, open-source 3D engine in the background. It is licensed under the GNU General Public Licence (GPL), "
                                "which allows it to be shipped with this program. The licence text is in the engine folder (engine\\core\\license) of the installation.")

    def _set_gl(self, on):
        look.SETTINGS["forge_gl"] = bool(on)
        try:
            import mot_studio_render
            mot_studio_render.save_settings()
        except Exception:
            pass
        self.statusBar().showMessage("Graphics card drawing %s. Close and open MOT Forge to apply." % ("on" if on else "off"), 6000)

    def show_help(self):
        QMessageBox.information(self, "MOT Forge", "1. Pick a shape on the right (Create) and it appears in the views.\n2. Click a shape to select it, then use Move, Rotate or Scale on the toolbar and drag.\n"
                                "3. Right-drag in the Perspective view to turn, middle-drag to slide, wheel to zoom.\n4. Modify changes size, position and colour and holds the Modifier List.\n"
                                "5. Nodes grow shapes by rules (scatter shrubs, extrude, mountains).\n6. USD saves a shape as a reusable asset. Render makes the picture.")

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
        lb = QToolButton()
        lb.setIcon(look.make_icon("play", "#c4c9d1", 18))
        lb.setText(" Live preview")
        lb.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        lb.setCheckable(True)
        lb.setToolTip("The Perspective view becomes a path-traced picture (real light) that gets cleaner while you wait")
        lb.clicked.connect(self.set_live)
        self.live_btn = lb
        h.addWidget(lb)
        h.addStretch(1)
        r = QPushButton("Render")
        r.setObjectName("primary")
        r.setIcon(look.make_icon("play", "#1b1710", 16))
        r.setToolTip("Make a finished picture of the scene (F9)")
        r.clicked.connect(self.render_dialog)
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
        for t in ("Modeling", "Procedural", "Lights", "USD"):
            tb.addTab(t)
        self.shelf_stack = QStackedWidget()
        self.shelf_stack.setFixedHeight(34)

        def strip(items):
            w = QWidget()
            sh = QHBoxLayout(w)
            sh.setContentsMargins(10, 0, 0, 2)
            sh.setSpacing(4)
            for label, ic, fn in items:
                b = QPushButton(label)
                b.setIcon(look.make_icon(ic, "#dfe3e8", 14))
                b.clicked.connect(fn)
                sh.addWidget(b)
            sh.addStretch(1)
            return w
        self.shelf_stack.addWidget(strip([(k, ic, (lambda _=0, kk=k: self.add_shape(kk))) for k, ic in (("Box", "cube"), ("Sphere", "globe"), ("Cylinder", "layers"), ("Plane", "floor"), ("Torus", "compass"), ("Cone", "roof"))]))
        self.shelf_stack.addWidget(strip([(n, "layers", (lambda _=0, nn=n: self.add_mod("node", nn))) for n in ("Scatter", "Copy to Points", "PolyExtrude", "Subdivide", "Mountain", "Array")]))
        self.shelf_stack.addWidget(strip([(k, ic, (lambda _=0, kk=k: self.add_shape(kk))) for k, ic in (("Sun", "sun"), ("Light", "star"), ("Spot", "target"), ("Camera", "camera"))]))
        self.shelf_stack.addWidget(strip([("Import USD", "import", self.import_usd), ("Export selected", "export", self.export_usd), ("Export scene", "export", self.export_usd_all), ("Reload changed", "refresh", self.reload_usd)]))
        tb.currentChanged.connect(self.shelf_stack.setCurrentIndex)
        h.addWidget(tb)
        h.addWidget(self.shelf_stack, 1)
        return f

    def _command_panel(self):
        host = QWidget()
        host.setObjectName("cmdhost")
        host.setStyleSheet("QWidget#cmdhost, QScrollArea > QWidget > QWidget { background:#2a2d33; }")
        host.setMinimumWidth(300)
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
        self.hint = QLabel()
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
        self.cmd_stack.addWidget(self._tab_create())
        self.cmd_stack.addWidget(self._tab_modify())
        self.cmd_stack.addWidget(self._tab_nodes())
        self.cmd_stack.addWidget(self._tab_usd())
        self.cmd_tabs.currentChanged.connect(self._cmd_changed)
        self._cmd_changed(0)
        return host

    def _cmd_changed(self, i):
        self.cmd_stack.setCurrentIndex(i)
        self.hint.setText(("Start here: 1. Click a shape below.  2. Click it in the view.  3. Press Move on the toolbar and drag it.",
                           "Change the selected shape here: where it sits, how big it is, its colour. Add a modifier to bend, taper, shell or smooth it.",
                           "Nodes build by rules. Pick a shape, then Scatter to cover a surface with copies of another shape.",
                           "USD assets are reusable models: save a shape once, place it as many times as you like.")[i])

    def _tab_create(self):
        c = QWidget()
        cl = QVBoxLayout(c)
        cl.setContentsMargins(8, 4, 8, 8)
        for title, items in (("Shapes", (("Box", "cube"), ("Sphere", "globe"), ("Cylinder", "layers"), ("Cone", "roof"), ("Torus", "compass"), ("Plane", "floor"))),
                             ("Lights and cameras", (("Sun", "sun"), ("Light", "star"), ("Spot", "target"), ("Camera", "camera")))):
            lab = QLabel(title)
            lab.setObjectName("ttl")
            cl.addWidget(lab)
            g = QGridLayout()
            g.setSpacing(4)
            for i, (k, ic) in enumerate(items):
                b = QPushButton(k)
                b.setIcon(look.make_icon(ic, "#dfe3e8", 16))
                b.setMinimumHeight(30)
                b.clicked.connect(lambda _=0, kk=k: self.add_shape(kk))
                g.addWidget(b, i // 2, i % 2)
            cl.addLayout(g)
        cl.addStretch(1)
        return c

    def _tab_modify(self):
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        m = QWidget()
        self.mlay = QVBoxLayout(m)
        self.mlay.setContentsMargins(8, 4, 8, 8)
        self.mlay.setSpacing(5)
        self.m_name = QLineEdit()
        self.m_name.editingFinished.connect(self._rename)
        self.mlay.addWidget(self.m_name)
        self.m_vis = QCheckBox("Show in the views and in the render")
        self.m_vis.toggled.connect(self._set_visible)
        self.mlay.addWidget(self.m_vis)
        self.spins, self.spin_rows = {}, {}
        for lab_, key in (("Position X", "px"), ("Position Y", "py"), ("Position Z", "pz"), ("Turn (degrees)", "rot"), ("Width", "sx"), ("Depth", "sy"), ("Height", "sz")):
            r = QWidget()
            rl = QHBoxLayout(r)
            rl.setContentsMargins(0, 0, 0, 0)
            l = QLabel(lab_)
            l.setObjectName("ttl")
            s = QDoubleSpinBox()
            s.setRange(-10000, 10000)
            s.setDecimals(2)
            s.setSingleStep(0.1)
            s.valueChanged.connect(lambda val, k=key: self._set_prop(k, val))
            self.spins[key] = s
            rl.addWidget(l, 1)
            rl.addWidget(s, 1)
            self.spin_rows[key] = r
            self.mlay.addWidget(r)
        self.m_color = QPushButton("Colour...")
        self.m_color.clicked.connect(self._pick_color)
        self.mlay.addWidget(self.m_color)
        self.up_row = QWidget()
        ur = QHBoxLayout(self.up_row)
        ur.setContentsMargins(0, 0, 0, 0)
        l = QLabel("Model is saved upright on")
        l.setObjectName("ttl")
        self.up_box = QComboBox()
        self.up_box.addItems(["Y (most programs)", "Z (CAD, if it lies on its side)"])
        self.up_box.setToolTip("If an imported OBJ lies on its side, switch this.")
        self.up_box.currentIndexChanged.connect(self._set_up)
        ur.addWidget(l, 1)
        ur.addWidget(self.up_box, 1)
        self.mlay.addWidget(self.up_row)
        self._mat_widgets()
        self.m_add = QPushButton("Modifier List  (bend, taper, shell...)")
        self.m_add.setIcon(look.make_icon("add", "#dfe3e8", 14))
        self.m_add.clicked.connect(self._mod_menu)
        self.mlay.addWidget(self.m_add)
        self.stack_host = QWidget()
        self.stack_lay = QVBoxLayout(self.stack_host)
        self.stack_lay.setContentsMargins(0, 0, 0, 0)
        self.stack_lay.setSpacing(5)
        self.mlay.addWidget(self.stack_host)
        self.light_host = QWidget()
        self.light_lay = QVBoxLayout(self.light_host)
        self.light_lay.setContentsMargins(0, 0, 0, 0)
        self.mlay.addWidget(self.light_host)
        self.m_empty = QLabel("Select a shape to change it.")
        self.m_empty.setObjectName("ttl")
        self.mlay.addWidget(self.m_empty)
        self.mlay.addStretch(1)
        sa.setWidget(m)
        return sa

    def _mat_widgets(self):
        self.mat_host = QFrame()
        self.mat_host.setObjectName("mod")
        ml = QVBoxLayout(self.mat_host)
        ml.setContentsMargins(8, 6, 8, 8)
        ml.setSpacing(4)
        t = QLabel("Material (used in the render)")
        t.setStyleSheet("font-weight:600;")
        ml.addWidget(t)
        self.mat_preset = QComboBox()
        self.mat_preset.currentTextChanged.connect(self._mat_preset)
        ml.addWidget(self.mat_preset)
        self.mat_spins = {}
        for key, lab_, hi in (("rough", "Roughness", 1.0), ("metal", "Metallic", 1.0), ("glass", "Glass", 1.0), ("glow", "Glow", 100.0)):
            r = QHBoxLayout()
            l = QLabel(lab_)
            l.setObjectName("ttl")
            s = QDoubleSpinBox()
            s.setRange(0, hi)
            s.setDecimals(2)
            s.setSingleStep(0.1)
            s.valueChanged.connect(lambda v, k=key: self._mat_set(k, v))
            self.mat_spins[key] = s
            r.addWidget(l, 1)
            r.addWidget(s, 1)
            ml.addLayout(r)
        r = QHBoxLayout()
        self.mat_tex_btn = QPushButton("Picture...")
        self.mat_tex_btn.setToolTip("A picture on the surface (wood, concrete, brick). It is wrapped round the shape like a box.")
        self.mat_tex_btn.clicked.connect(self._mat_tex)
        r.addWidget(self.mat_tex_btn, 1)
        b = QPushButton("No picture")
        b.setObjectName("small")
        b.clicked.connect(lambda: self._mat_set("tex", ""))
        r.addWidget(b)
        ml.addLayout(r)
        r = QHBoxLayout()
        self.mat_mx_btn = QPushButton("MaterialX...")
        self.mat_mx_btn.setToolTip("A material from a .mtlx file, made in Houdini, Maya or another program. It is translated for the render.")
        self.mat_mx_btn.clicked.connect(self._mat_mtlx)
        r.addWidget(self.mat_mx_btn, 1)
        self.mat_mx_off = QPushButton("Remove")
        self.mat_mx_off.setObjectName("small")
        self.mat_mx_off.clicked.connect(lambda: self._mat_set("mtlx", ""))
        r.addWidget(self.mat_mx_off)
        ml.addLayout(r)
        r = QHBoxLayout()
        l = QLabel("Picture size (m)")
        l.setObjectName("ttl")
        s = QDoubleSpinBox()
        s.setRange(0.05, 100)
        s.setDecimals(2)
        s.valueChanged.connect(lambda v: self._mat_set("tex_scale", v))
        self.mat_tex_scale = s
        r.addWidget(l, 1)
        r.addWidget(s, 1)
        ml.addLayout(r)
        self.mlay.addWidget(self.mat_host)

    def _set_up(self, i):
        o = self.sc.sel
        if o is None or self._syncing or o.kind != "USD":
            return
        o.up = "Z" if i == 1 else "Y"
        o.geo_sig = None
        self._geo_dirty()

    def _mat_sync(self):
        o = self.sc.sel
        self.up_row.setVisible(o is not None and o.kind == "USD" and os.path.splitext(o.src)[1].lower() in (".obj", ".ply", ".stl"))
        if o is not None and o.kind == "USD":
            self.up_box.blockSignals(True)
            self.up_box.setCurrentIndex(1 if o.up == "Z" else 0)
            self.up_box.blockSignals(False)
        self.mat_host.setVisible(o is not None and o.is_mesh)
        if o is None or not o.is_mesh:
            return
        self.mat_preset.blockSignals(True)
        self.mat_preset.clear()
        self.mat_preset.addItems((["Own (as imported)"] if o.kind == "USD" else []) + list(FS.PRESETS) + ["Custom"])
        pr = o.mat.get("preset", "Matte")
        self.mat_preset.setCurrentText("Own (as imported)" if pr == "Own" else pr)
        self.mat_preset.blockSignals(False)
        for k, s in self.mat_spins.items():
            s.setValue(float(o.mat.get(k, 0)))
            s.setEnabled(pr != "Own")
        self.mat_tex_scale.setValue(float(o.mat.get("tex_scale", 1.0)))
        self.m_color.setEnabled(pr != "Own")
        self.mat_tex_btn.setText("Picture: " + os.path.basename(o.mat["tex"]) if o.mat.get("tex") else "Picture...")
        mx = o.mat.get("mtlx")
        self.mat_mx_btn.setText("MaterialX: " + os.path.basename(mx) if mx else "MaterialX...")
        self.mat_mx_off.setVisible(bool(mx))
        for s in self.mat_spins.values():
            s.setEnabled(pr != "Own" and not mx)

    def _mat_preset(self, txt):
        o = self.sc.sel
        if o is None or self._syncing or not txt:
            return
        if txt.startswith("Own"):
            o.mat["preset"] = "Own"
        elif txt in FS.PRESETS:
            o.mat.update(FS.PRESETS[txt], preset=txt)
        else:
            o.mat["preset"] = "Custom"
        self._syncing = True
        self._mat_sync()
        self._syncing = False

    def _mat_set(self, k, v):
        o = self.sc.sel
        if o is None or self._syncing:
            return
        o.mat[k] = v
        if k in ("rough", "metal", "glass", "glow") and o.mat.get("preset") not in ("Custom",):
            o.mat["preset"] = "Custom"
            self._syncing = True
            self._mat_sync()
            self._syncing = False
        elif k in ("tex", "mtlx"):
            self._syncing = True
            self._mat_sync()
            self._syncing = False

    def _mat_mtlx(self):
        o = self.sc.sel
        if o is None:
            return
        fp, _ = QFileDialog.getOpenFileName(self, "MaterialX material", os.path.expanduser("~"), "MaterialX (*.mtlx)")
        if not fp:
            return
        try:
            names = FS.mtlx_names(fp)
        except Exception as e:
            QMessageBox.information(self, "MaterialX", "This file could not be read: %s" % e)
            return
        if not names:
            QMessageBox.information(self, "MaterialX", "There is no material in this file.")
            return
        name = names[0]
        if len(names) > 1:
            name, ok = QInputDialog.getItem(self, "MaterialX", "The file holds several materials. Which one?", names, 0, False)
            if not ok:
                return
        o.mat["mtlx_name"] = name
        if o.mat.get("preset") == "Own":
            o.mat["preset"] = "Custom"
        self._mat_set("mtlx", fp)

    def _mat_tex(self):
        o = self.sc.sel
        if o is None:
            return
        fp, _ = QFileDialog.getOpenFileName(self, "Picture for the surface", os.path.expanduser("~"), "Pictures (*.png *.jpg *.jpeg *.bmp *.tif *.tiff)")
        if fp:
            self._mat_set("tex", fp)

    def _tab_nodes(self):
        c = QWidget()
        cl = QVBoxLayout(c)
        cl.setContentsMargins(8, 4, 8, 8)
        lab = QLabel("Select a shape, then click a node to put it on that shape.")
        lab.setObjectName("ttl")
        lab.setWordWrap(True)
        cl.addWidget(lab)
        for n, (doc, _p) in PR.NODES.items():
            b = QPushButton("%s\n%s" % (n, doc))
            b.setIcon(look.make_icon("layers", "#dfe3e8", 16))
            b.setToolTip(doc)
            b.clicked.connect(lambda _=0, nn=n: self.add_mod("node", nn))
            cl.addWidget(b)
        cl.addStretch(1)
        sa = QScrollArea()
        sa.setWidgetResizable(True)
        sa.setWidget(c)
        return sa

    def _tab_usd(self):
        c = QWidget()
        cl = QVBoxLayout(c)
        cl.setContentsMargins(8, 4, 8, 8)
        l = QLabel("Library folder")
        l.setObjectName("ttl")
        cl.addWidget(l)
        row = QHBoxLayout()
        self.usd_lib = QLineEdit(look.SETTINGS.get("forge_usd_lib") or os.path.join(os.path.expanduser("~"), "Documents", "MOT Forge USD"))
        self.usd_lib.editingFinished.connect(self._usd_lib_changed)
        row.addWidget(self.usd_lib, 1)
        b = QPushButton("...")
        b.setObjectName("small")
        b.clicked.connect(self._usd_browse)
        row.addWidget(b)
        cl.addLayout(row)
        l = QLabel("Save the selected shape as an asset")
        l.setObjectName("ttl")
        cl.addWidget(l)
        row = QHBoxLayout()
        self.usd_name = QLineEdit()
        self.usd_name.setPlaceholderText("asset name")
        row.addWidget(self.usd_name, 1)
        b = QPushButton("Make asset")
        b.setObjectName("primary")
        b.clicked.connect(self.make_asset)
        row.addWidget(b)
        cl.addLayout(row)
        l = QLabel("Assets in the library (double-click to place)")
        l.setObjectName("ttl")
        cl.addWidget(l)
        self.usd_list = QListWidget()
        self.usd_list.itemDoubleClicked.connect(lambda it: self.place_asset(it.text()))
        cl.addWidget(self.usd_list, 1)
        row = QHBoxLayout()
        b = QPushButton("Place")
        b.clicked.connect(lambda: self.usd_list.currentItem() and self.place_asset(self.usd_list.currentItem().text()))
        row.addWidget(b)
        b = QPushButton("Import file...")
        b.clicked.connect(self.import_usd)
        row.addWidget(b)
        cl.addLayout(row)
        self.usd_warn = QLabel("")
        self.usd_warn.setObjectName("warn")
        self.usd_warn.setWordWrap(True)
        cl.addWidget(self.usd_warn)
        b = QPushButton("Reload USD shapes that changed")
        b.setIcon(look.make_icon("refresh", "#dfe3e8", 14))
        b.clicked.connect(self.reload_usd)
        cl.addWidget(b)
        self._usd_list_refresh()
        return c

    def _timeline(self):
        f = QFrame()
        f.setStyleSheet("background:#202328;")
        f.setFixedHeight(28)
        h = QHBoxLayout(f)
        h.setContentsMargins(10, 0, 10, 0)
        h.addWidget(QLabel("Time"))
        s = QSlider(Qt.Orientation.Horizontal)
        s.setRange(0, 100)
        s.setToolTip("The timeline is for animation, which comes later")
        h.addWidget(s, 1)
        self.t_lab = QLabel("0 / 100")
        s.valueChanged.connect(lambda v: self.t_lab.setText("%d / 100" % v))
        h.addWidget(self.t_lab)
        return f

    # ------------------------------------------------------------ the engine
    def _engine_state(self, st):
        self.engine_lab.setText({"off": "Engine: idle", "starting": "Engine: starting...", "ready": "Engine: ready", "working": "Engine: working...", "error": "Engine: not available"}.get(st, st))

    def _need_engine(self):
        if self.engine.available():
            return True
        QMessageBox.information(self, "MOT Forge", "The 3D engine is not part of this install yet. Update with the full installer (Check for updates, then choose the full update).")
        return False

    def _geo_dirty(self):
        self._geo_timer.start(160)

    def _geo_sync(self):
        dirty = self.sc.dirty()
        if not dirty:
            return
        if not self.engine.available():
            self.statusBar().showMessage("Modifiers need the 3D engine, which comes with the full installer.", 6000)
            for o in dirty:
                o.geo_sig = self.sc.sig(o)
            return
        sigs = {o.name: self.sc.sig(o) for o in dirty}
        specs = {}
        for o in dirty:
            for r in self.sc.closure([o.name]):
                specs[r.name] = r.spec()
        msg = {"cmd": "geometry", "specs": list(specs.values()), "want": list(sigs)}
        self.engine.request(msg, lambda r, s=sigs: self._on_geo(s, r), key="geo")

    def _on_geo(self, sigs, r):
        if not r.get("ok"):
            self.statusBar().showMessage("Engine: " + str(r.get("error", "failed"))[:140], 8000)
            for n, s in sigs.items():
                o = self.sc.by_name(n)
                if o:
                    o.geo_sig = s
            return
        for n, s in sigs.items():
            o = self.sc.by_name(n)
            g = r.get("geo", {}).get(n)
            if o is None or not g or "error" in g:
                continue
            o.geo = forge_engine.decode_geo(g)
            o.polys = forge_engine.decode_polys(g)
            o.geo_sig = s
            if self._want_sel and o is self.sub_obj and g.get("sel"):
                self._want_sel = False
                self.subsel = set(g["sel"]["ids"])
                if g["sel"]["mode"] != self.sub_mode:
                    self.sub_mode = g["sel"]["mode"]
                    self._stack_obj = None
                    self.refresh()
        for v in self.views:
            v.update()
        self._fill_sheet()
        if self.sc.dirty():
            self._geo_dirty()

    # ------------------------------------------------------------ behaviour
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

    def select(self, o):
        if o is not self.sub_obj:
            self.sub_mode, self.sub_obj, self.sub_idx, self.subsel = "off", None, -1, set()
            self._stack_obj = None
        self.sc.sel = o
        self.refresh()

    def add_shape(self, kind):
        self.sc.add(kind)
        self.refresh()
        self._geo_dirty()
        self.statusBar().showMessage("%s added. Click it in a view, then use Move on the toolbar." % kind, 4000)

    def new_scene(self):
        self.sc.objs.clear()
        self.sc.sel = None
        self.sc.count.clear()
        self.path = ""
        self.file_lab.setText("")
        self._stack_obj = None
        self.refresh()

    def delete_sel(self):
        o = self.sc.sel
        if o is None:
            return
        if self.sub_mode != "off" and self.sub_obj is o and self.subsel:
            self._add_op(o, self.sub_idx, {"op": "delete"})              # in Edit Poly the Delete key removes the picked points, edges or faces
            return
        self.sc.remove(o)
        for x in self.sc.objs:                                   # nothing may point at a shape that is gone
            for m in x.mods:
                for k in ("Instance", "object"):
                    if m.get("params", {}).get(k) == o.name:
                        m["params"][k] = ""
        self._stack_obj = None
        self.refresh()
        self._geo_dirty()

    def duplicate_sel(self):
        o = self.sc.sel
        if o is None:
            return
        self.sc.count[o.kind] = self.sc.count.get(o.kind, 0) + 1
        n = Obj(o.kind, "%s_%02d" % (o.kind, self.sc.count[o.kind]))
        n.pos, n.rot, n.size, n.color = o.pos + np.array([1.0, 1.0, 0.0]), o.rot, o.size.copy(), QColor(o.color)
        n.mods = json.loads(json.dumps(o.mods))
        n.params = dict(o.params)
        n.src, n.mtime = o.src, o.mtime
        self.sc.objs.append(n)
        self.sc.sel = n
        self._stack_obj = None
        self.refresh()
        self._geo_dirty()

    def select_none(self):
        self.sc.sel = None
        self.refresh()

    def _rename(self):
        o = self.sc.sel
        new = self.m_name.text().strip()
        if o is None or not new or new == o.name or self.sc.by_name(new):
            self.refresh()
            return
        old = o.name
        o.name = new
        for x in self.sc.objs:
            for m in x.mods:
                for k in ("Instance", "object"):
                    if m.get("params", {}).get(k) == old:
                        m["params"][k] = new
        self._stack_obj = None
        self.refresh()
        self._geo_dirty()

    def _set_visible(self, on):
        if self.sc.sel is not None and not self._syncing:
            self.sc.sel.visible = bool(on)
            for v in self.views:
                v.update()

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
            self._geo_dirty()
        for v in self.views:
            v.update()
        self._status()

    def _pick_color(self):
        o = self.sc.sel
        if o is None:
            return
        c = QColorDialog.getColor(o.color, self, "Colour")
        if c.isValid():
            o.color = c
            self.refresh()

    # ---- modifiers and nodes
    def _mod_menu(self):
        m = QMenu(self)
        m.setToolTipsVisible(True)
        self._fill_mods(m)
        m.exec(self.m_add.mapToGlobal(self.m_add.rect().bottomLeft()))

    def add_mod(self, typ, name):
        o = self.sc.sel
        if o is None or not o.is_mesh:
            self.statusBar().showMessage("Select a shape first, then add the %s." % name, 5000)
            return
        spec = [] if typ == "edit" else self.auto[name]["params"] if typ == "auto" else (PR.MODS if typ == "max" else PR.NODES)[name][1]
        params = PR.defaults(spec)
        for k in ("Instance", "object"):
            if k in params and not params[k]:
                other = next((x.name for x in self.sc.objs if x is not o and x.is_mesh), "")
                params[k] = other
                if not other:
                    self.statusBar().showMessage("%s needs a second shape to work with. Add one, then choose it in Modify." % name, 7000)
        mod = {"type": typ, "name": name, "on": True, "params": params}
        if typ == "auto":
            mod["bl"] = self.auto[name]["bl"]
        if typ == "edit":
            mod["ops"] = []
        o.mods.append(mod)
        self._stack_obj = None
        self.cmd_tabs.setCurrentIndex(1)
        self.refresh()
        self._geo_dirty()

    def _mod_action(self, o, i, what):
        if what == "up" and i > 0:
            o.mods[i - 1], o.mods[i] = o.mods[i], o.mods[i - 1]
        elif what == "down" and i < len(o.mods) - 1:
            o.mods[i + 1], o.mods[i] = o.mods[i], o.mods[i + 1]
        elif what == "del":
            o.mods.pop(i)
        self._stack_obj = None
        self.refresh()
        self._geo_dirty()

    def _rebuild_stack(self):
        for lay in (self.stack_lay, self.light_lay):
            while lay.count():
                w = lay.takeAt(0).widget()
                if w is not None:
                    w.setParent(None)
                    w.deleteLater()
        o = self.sc.sel
        self._stack_obj = (o, len(o.mods) if o else 0)
        if o is None:
            return
        others = [x.name for x in self.sc.objs if x is not o and x.is_mesh]
        if o.is_light:
            for sp in PR.LIGHTS[o.kind]:
                self.light_lay.addWidget(param_row(sp, o.params.get(sp["key"], sp["default"]), lambda v, k=sp["key"]: self._light_param(o, k, v)))
            return
        for i, m in enumerate(o.mods):
            fr = QFrame()
            fr.setObjectName("mod")
            fl = QVBoxLayout(fr)
            fl.setContentsMargins(8, 6, 8, 8)
            fl.setSpacing(4)
            head = QHBoxLayout()
            cb = QCheckBox()
            cb.setChecked(m.get("on", True))
            cb.setToolTip("Switch this on or off")
            cb.toggled.connect(lambda v, mm=m: self._mod_on(mm, v))
            head.addWidget(cb)
            nm = QLabel(m["name"] + ("  (frozen)" if m.get("lock") else ""))
            nm.setStyleSheet("font-weight:600; color:%s;" % ({"max": "#8fb39a", "auto": "#d6b58f", "edit": "#e0a070"}.get(m["type"], "#b59cd6")))
            head.addWidget(nm, 1)
            for txt, what in (("▲", "up"), ("▼", "down"), ("✕", "del")):
                b = QPushButton(txt)
                b.setObjectName("small")
                b.setFixedWidth(26)
                b.clicked.connect(lambda _=0, ii=i, w=what: self._mod_action(o, ii, w))
                head.addWidget(b)
            fl.addLayout(head)
            if m["type"] == "edit":
                fl.addWidget(self._edit_panel(o, i, m))
            for sp in self._mod_specs(m):
                val = m["params"].get(sp["key"], sp["default"])
                row = param_row(sp, val, lambda v, mm=m, k=sp["key"]: self._mod_param(mm, k, v), others)
                row.setEnabled(not m.get("lock"))                     # a frozen node cannot be changed
                fl.addWidget(row)
            self.stack_lay.addWidget(fr)

    # ---- Edit Poly
    def _edit_panel(self, o, i, m):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(4)
        row = QHBoxLayout()
        self._sub_btns = {}
        for key, txt in (("vertex", "Point"), ("edge", "Edge"), ("face", "Face"), ("off", "Off")):
            b = QPushButton(txt)
            b.setObjectName("small")
            b.setCheckable(True)
            b.setStyleSheet("padding:3px 2px; text-align:center;")
            b.setChecked(self.sub_mode == key if (self.sub_obj is o and self.sub_idx == i) else key == "off")
            b.clicked.connect(lambda _=0, k=key: self._set_sub(o, i, k))
            row.addWidget(b)
            self._sub_btns[key] = b
        v.addLayout(row)
        active = self.sub_obj is o and self.sub_idx == i and self.sub_mode != "off"
        self.sub_lab = QLabel("%d selected. Click in a view to pick, Shift to add. With Move, drag the selection." % len(self.subsel) if active else "Choose Points, Edges or Faces to start editing.")
        self.sub_lab.setWordWrap(True)
        self.sub_lab.setObjectName("ttl")
        v.addWidget(self.sub_lab)
        if active:
            def op(title, fields, build):
                col = QVBoxLayout()
                col.setSpacing(2)
                ed = []
                if fields:
                    bx = QHBoxLayout()
                    bx.setSpacing(3)
                    for lab_, lo, hi, val, dec in fields:
                        l = QLabel(lab_)
                        l.setObjectName("ttl")
                        sp = QDoubleSpinBox()
                        sp.setRange(lo, hi)
                        sp.setDecimals(dec)
                        sp.setValue(val)
                        sp.setSingleStep(0.1)
                        sp.setMinimumWidth(48)
                        ed.append(sp)
                        bx.addWidget(l)
                        bx.addWidget(sp, 1)
                    col.addLayout(bx)
                b = QPushButton(title)
                b.setObjectName("primary")
                b.clicked.connect(lambda _=0: self._add_op(o, i, build([x.value() for x in ed])))
                col.addWidget(b)
                v.addLayout(col)
            if self.sub_mode == "face":
                op("Extrude", [("Amount", -100, 100, 0.3, 2)], lambda a: {"op": "extrude", "amount": a[0]})
                op("Inset", [("Thickness", 0, 100, 0.1, 2), ("Depth", -100, 100, 0.0, 2)], lambda a: {"op": "inset", "thickness": a[0], "depth": a[1]})
                op("Flip", [], lambda a: {"op": "flip"})
            if self.sub_mode == "edge":
                op("Extrude up", [("Amount", -100, 100, 0.3, 2)], lambda a: {"op": "extrude", "amount": a[0]})
            if self.sub_mode in ("edge", "vertex"):
                op("Bevel", [("Width", 0, 100, 0.05, 3), ("Segments", 1, 12, 2, 0)], lambda a: {"op": "bevel", "width": a[0], "segments": int(a[1])})
            if self.sub_mode == "vertex":
                op("Weld", [], lambda a: {"op": "weld"})
            if self.sub_mode in ("edge", "face"):
                op("Subdivide", [("Cuts", 1, 12, 1, 0)], lambda a: {"op": "subdivide", "cuts": int(a[0])})
            op("Move", [("X", -1000, 1000, 0.0, 2), ("Y", -1000, 1000, 0.0, 2), ("Z", -1000, 1000, 0.0, 2)], lambda a: {"op": "move", "delta": a})
            op("Scale", [("Factor", 0.01, 100, 1.0, 2)], lambda a: {"op": "scale", "factor": a[0]})
            op("Delete", [], lambda a: {"op": "delete"})
        row = QHBoxLayout()
        n = len(m.get("ops", []))
        b = QPushButton("Undo last  (%d done)" % n)
        b.setObjectName("small")
        b.setEnabled(n > 0)
        b.clicked.connect(lambda: self._undo_op(o, m))
        row.addWidget(b)
        b = QPushButton("Clear")
        b.setObjectName("small")
        b.setEnabled(n > 0)
        b.clicked.connect(lambda: self._undo_op(o, m, True))
        row.addWidget(b)
        v.addLayout(row)
        return w

    def _set_sub(self, o, i, key):
        self.sc.sel = o
        if key == "off":
            self.sub_mode, self.sub_obj, self.sub_idx, self.subsel = "off", None, -1, set()
        else:
            self.sub_mode, self.sub_obj, self.sub_idx, self.subsel = key, o, i, set()
            o.disp = i                                   # edit on top of what the node before makes: show this node
            o.visible = True
            self.set_tool("select")
            self._geo_dirty()
        self._stack_obj = None
        self.refresh()

    def _sub_pick(self, hit, add):
        if hit is None:
            if not add:
                self.subsel = set()
        elif add:
            self.subsel ^= {hit}
        else:
            self.subsel = {hit}
        self._after_sub()

    def _after_sub(self):
        if getattr(self, "sub_lab", None) is not None:
            try:
                self.sub_lab.setText("%d selected. Click in a view to pick, Shift to add. With Move, drag the selection." % len(self.subsel))
            except RuntimeError:
                pass
        for v in self.views:
            v.update()

    def _edit_mod(self):
        o = self.sub_obj
        return (o, o.mods[self.sub_idx]) if o is not None and 0 <= self.sub_idx < len(o.mods) and o.mods[self.sub_idx]["type"] == "edit" else (None, None)

    def _add_op(self, o, i, op):
        m = o.mods[i]
        if not self.subsel:
            self.statusBar().showMessage("Pick something in a view first.", 4000)
            return
        op.update({"mode": self.sub_mode, "ids": sorted(self.subsel)})
        ops = m.setdefault("ops", [])
        if op["op"] == "move" and not any(op["delta"]):
            return
        if op["op"] == "move" and ops and ops[-1]["op"] == "move" and ops[-1]["mode"] == op["mode"] and ops[-1]["ids"] == op["ids"]:
            ops[-1]["delta"] = [a + b for a, b in zip(ops[-1]["delta"], op["delta"])]     # one drag after another is one move
        else:
            ops.append(op)
        o.disp = i
        self._want_sel = True
        self._stack_obj = None
        self.refresh()
        self._geo_dirty()

    def _sub_move(self, dworld):
        o, m = self._edit_mod()
        if o is None or not self.subsel:
            return
        c, s = math.cos(math.radians(o.rot)), math.sin(math.radians(o.rot))
        R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        self._add_op(o, self.sub_idx, {"op": "move", "delta": [float(x) for x in R.T @ dworld]})

    def _undo_op(self, o, m, clear=False):
        if clear:
            m["ops"] = []
        elif m.get("ops"):
            m["ops"].pop()
        self.subsel = set()
        self._stack_obj = None
        self.refresh()
        self._geo_dirty()

    def node_flag(self, o, idx, flag):
        """a flag of a node was clicked: idx -1 is the shape's own node, otherwise the index of the modifier or node"""
        m = o.mods[idx] if idx >= 0 else None
        if flag == "info":
            self._node_info(o, m)
            return
        if flag == "bypass":
            if m is None:
                o.bypass = not o.bypass
            else:
                m["on"] = not m.get("on", True)
        elif flag == "lock":
            if m is None:
                o.locked = not o.locked
            else:
                m["lock"] = not m.get("lock", False)
        elif flag == "display":
            if o.disp_index() == idx:
                o.visible = not o.visible                  # clicking the node that already carries the flag shows or hides the whole shape
            else:
                o.disp, o.visible = idx, True              # the flag moves: this node is what is shown and rendered
        elif flag == "template":
            o.template = (o.template + 1) % 3              # off, template (ghost), selectable template
            self.statusBar().showMessage(("Template off", "Template: shown as a ghost, cannot be picked, not rendered", "Selectable template: shown as a ghost, can be picked, not rendered")[o.template], 5000)
        self._stack_obj = None
        self.sc.sel = o
        self.refresh()
        self._geo_dirty()

    def connect_ref(self, o, idx, name):
        """a wire was dropped on (or unplugged from) the second input of node idx of shape o"""
        m = o.mods[idx]
        k = next((sp["key"] for sp in self._mod_specs(m) if sp["type"] == "object"), None)
        if k is None:
            return
        if name == o.name:
            self.statusBar().showMessage("A shape cannot feed itself.", 4000)
            return
        m["params"][k] = name
        self._stack_obj = None
        self.sc.sel = o
        self.refresh()
        self._geo_dirty()
        self.statusBar().showMessage(("%s now uses %s" % (m["name"], name)) if name else "%s unplugged" % m["name"], 4000)

    def _node_info(self, o, m):
        V, T, _E = o.geom()
        lines = ["Shape: %s (%s)" % (o.name, o.kind)]
        if m is None:
            lines += ["Size: %.2f x %.2f x %.2f" % tuple(o.size), "Position: %.2f, %.2f, %.2f" % tuple(o.pos), "Nodes on it: %d" % len(o.mods)]
        else:
            lines += ["Node: %s (%s)" % (m["name"], {"max": "modifier", "auto": "modifier from the engine", "edit": "Edit Poly"}.get(m["type"], "procedural node"))]
            lines += ["%s: %s" % (k, v) for k, v in m.get("params", {}).items()]
        lines += ["", "What comes out of the shape now: %d points, %d triangles" % (len(V), len(T))]
        flags = [n for n, on in (("hidden", not o.visible), ("bypassed", o.bypass), ("frozen", o.locked), ("template", o.template)) if on]
        if flags:
            lines.append("Flags: " + ", ".join(flags))
        QMessageBox.information(self, "Information", "\n".join(lines))

    def _mod_param(self, m, k, v):
        m["params"][k] = v
        self._geo_dirty()

    def _mod_on(self, m, v):
        m["on"] = bool(v)
        self.net.rebuild()
        self._geo_dirty()

    def _light_param(self, o, k, v):
        o.params[k] = v
        for x in self.views:
            x.update()

    # ---- USD
    def _usd_lib_changed(self):
        look.SETTINGS["forge_usd_lib"] = self.usd_lib.text().strip()
        try:
            import mot_studio_render
            mot_studio_render.save_settings()
        except Exception:
            pass
        self._usd_list_refresh()

    def _usd_browse(self):
        d = QFileDialog.getExistingDirectory(self, "USD library folder", self.usd_lib.text() or os.path.expanduser("~"))
        if d:
            self.usd_lib.setText(d)
            self._usd_lib_changed()

    def _usd_list_refresh(self):
        self.usd_list.clear()
        d = self.usd_lib.text().strip()
        if os.path.isdir(d):
            for f in sorted(os.listdir(d)):
                if f.lower().endswith((".usd", ".usda", ".usdc", ".usdz")):
                    self.usd_list.addItem(f)

    def _specs_for(self, names):
        specs = {}
        for n in names:
            for r in self.sc.closure([n]):
                specs[r.name] = dict(r.spec(), pos=[float(x) for x in r.pos], rot=float(r.rot), color=[r.color.red(), r.color.green(), r.color.blue()], mat=r.mat,
                                     own_mats=r.mat.get("preset") == "Own")
        return list(specs.values())

    def make_asset(self):
        o = self.sc.sel
        if o is None or not o.is_mesh:
            self.statusBar().showMessage("Select the shape you want to save as an asset.", 5000)
            return
        name = (self.usd_name.text().strip() or o.name).replace(" ", "_")
        d = self.usd_lib.text().strip()
        if not d or not self._need_engine():
            return
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, name + ".usdc")
        self.statusBar().showMessage("Saving the asset...")

        def done(r):
            self.statusBar().showMessage(("Saved %s" % path) if r.get("ok") else "Could not save: %s" % r.get("error", ""), 8000)
            self._usd_list_refresh()
        self.engine.request({"cmd": "usd_export", "specs": self._specs_for([o.name]), "names": [o.name], "path": path}, done)

    def place_asset(self, fname):
        self._place_usd(os.path.join(self.usd_lib.text().strip(), fname))

    def import_usd(self):
        fp, _ = QFileDialog.getOpenFileName(self, "Import a model", self.usd_lib.text() or os.path.expanduser("~"),
                                            "Models (*.obj *.fbx *.glb *.gltf *.stl *.ply *.usd *.usda *.usdc *.usdz);;All files (*)")
        if fp:
            self._place_usd(fp)

    def _place_usd(self, path):
        ext = os.path.splitext(path)[1].lower()
        if ext in (".ifc", ".dae", ".3ds", ".skp", ".pln", ".pla", ".dwg", ".dxf"):
            QMessageBox.information(self, "Import a model", "MOT Forge reads OBJ, FBX, glTF (GLB), STL, PLY and USD.\n\nIn ArchiCAD use File > Save As (or Publish) and choose OBJ, FBX or glTF, then import that file here.")
            return
        if ext not in (".obj", ".fbx", ".glb", ".gltf", ".stl", ".ply", ".usd", ".usda", ".usdc", ".usdz"):
            QMessageBox.information(self, "Import a model", "That file type is not supported. Use OBJ, FBX, glTF (GLB), STL, PLY or USD.")
            return
        if not os.path.exists(path) or not self._need_engine():
            return
        self.sc.count["USD"] = self.sc.count.get("USD", 0) + 1
        o = Obj("USD", os.path.splitext(os.path.basename(path))[0].replace(" ", "_") + "_%02d" % self.sc.count["USD"])
        o.src, o.mtime = path, os.path.getmtime(path)
        o.size = np.array([1.0, 1.0, 1.0])
        self.sc.objs.append(o)
        self.sc.sel = o
        self._stack_obj = None
        self.refresh()
        self._geo_dirty()

    def export_usd_all(self):
        self.export_usd(whole=True)

    def export_usd(self, *_a, whole=False):
        o = self.sc.sel
        names = [o.name] if o is not None and o.is_mesh and not whole else [x.name for x in self.sc.objs if x.is_mesh and (x.rendered() or not whole)]
        if not names or not self._need_engine():
            return
        fp, _ = QFileDialog.getSaveFileName(self, "Export USD", os.path.join(self.usd_lib.text() or os.path.expanduser("~"), ("scene" if whole else names[0]) + ".usdc"), "USD (*.usdc *.usda *.usd)")
        if not fp:
            return
        self.statusBar().showMessage("Writing the USD file...")
        self.engine.request({"cmd": "usd_export", "specs": self._specs_for(names), "names": names, "path": fp, "place": whole or len(names) > 1},
                            lambda r: self.statusBar().showMessage(("Exported %s, %d material%s with MaterialX. Keep the folders that were written next to it." % (fp, r.get("materialx", 0), "" if r.get("materialx") == 1 else "s"))
                                                                   if r.get("ok") else "Could not export: %s" % r.get("error", ""), 9000))

    def reload_usd(self):
        n = 0
        for o in self.sc.objs:
            if o.kind == "USD" and os.path.exists(o.src):
                o.mtime = os.path.getmtime(o.src)
                o.geo_sig = None
                n += 1
        self.statusBar().showMessage(("Reloading %d USD shape(s)..." % n) if n else "No USD shapes in the scene.", 4000)
        self._usd_check()
        self._geo_dirty()

    def _usd_check(self):
        changed = [o.name for o in self.sc.objs if o.kind == "USD" and os.path.exists(o.src) and os.path.getmtime(o.src) > o.mtime + 1]
        self.usd_warn.setText(("Changed on disk: " + ", ".join(changed)) if changed else "")
        us = [o for o in self.sc.objs if o.kind == "USD"]
        self.stage.setRowCount(len(us))
        for i, o in enumerate(us):
            for j, t in enumerate((o.name, o.src, "changed on disk" if o.name in changed else ("missing" if not os.path.exists(o.src) else "up to date"))):
                self.stage.setItem(i, j, QTableWidgetItem(t))

    # ---- scene files
    def save_scene(self, as_new=False):
        if not self.path or as_new is True:
            fp, _ = QFileDialog.getSaveFileName(self, "Save scene", os.path.join(os.path.expanduser("~"), "Documents", "scene.motf"), "MOT Forge scene (*.motf)")
            if not fp:
                return
            self.path = fp if fp.lower().endswith(".motf") else fp + ".motf"
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.sc.to_dict(), f)
        self.file_lab.setText(os.path.basename(self.path))
        self.statusBar().showMessage("Saved " + self.path, 4000)

    def open_scene(self):
        fp, _ = QFileDialog.getOpenFileName(self, "Open scene", os.path.join(os.path.expanduser("~"), "Documents"), "MOT Forge scene (*.motf)")
        if not fp:
            return
        with open(fp, encoding="utf-8") as f:
            self.sc.load_dict(json.load(f))
        self.path = fp
        self.file_lab.setText(os.path.basename(fp))
        self._stack_obj = None
        self.refresh()
        self._geo_dirty()

    # ---- rendering
    def render_dialog(self):
        if not self.sc.objs:
            self.statusBar().showMessage("Add something to the scene first.", 4000)
            return
        d = QDialog(self)
        d.setWindowTitle("Render a picture")
        lay = QVBoxLayout(d)
        grid = QGridLayout()
        size = QComboBox()
        for t, wh in (("Preview 960 x 540", (960, 540)), ("HD 1920 x 1080", (1920, 1080)), ("Large 3840 x 2160", (3840, 2160))):
            size.addItem(t, wh)
        q = QComboBox()
        for t, s in (("Draft (fast)", 24), ("Good", 96), ("Final (slow, cleanest)", 400)):
            q.addItem(t, s)
        q.setCurrentIndex(1)
        grid.addWidget(QLabel("Size"), 0, 0)
        grid.addWidget(size, 0, 1)
        grid.addWidget(QLabel("Quality"), 1, 0)
        grid.addWidget(q, 1, 1)
        dev = QComboBox()
        for t, k in (("Graphics card (fast)", "auto"), ("Processor", "cpu")):
            dev.addItem(t, k)
        dev.setToolTip("An NVIDIA RTX card renders with OptiX. Without a suitable card the processor does the work by itself.")
        dev.setCurrentIndex(1 if look.SETTINGS.get("forge_device") == "cpu" else 0)
        grid.addWidget(QLabel("Render with"), 2, 0)
        grid.addWidget(dev, 2, 1)
        lay.addLayout(grid)
        n = QLabel("It renders with real light paths (path tracing) from the Perspective view, or from the first Camera you added. With no light added, a soft sun is used.")
        n.setWordWrap(True)
        n.setObjectName("ttl")
        lay.addWidget(n)
        go = QPushButton("Render")
        go.setObjectName("primary")
        go.clicked.connect(d.accept)
        lay.addWidget(go)
        if d.exec() != QDialog.DialogCode.Accepted or not self._need_engine():
            return
        w, h = size.currentData()
        if look.SETTINGS.get("forge_device", "auto") != dev.currentData():
            look.SETTINGS["forge_device"] = dev.currentData()
            try:
                import mot_studio_render
                mot_studio_render.save_settings()
            except Exception:
                pass
        self._render(w, h, q.currentData())

    def _scene_parts(self, with_camera=True):
        specs, lights = [], []
        for o in self.sc.objs:
            if o.is_mesh:
                sp = o.spec()
                sp.update({"pos": [float(x) for x in o.pos], "rot": float(o.rot), "color": [o.color.red(), o.color.green(), o.color.blue()], "visible": o.rendered(), "mat": o.mat, "own_mats": o.mat.get("preset") == "Own"})
                specs.append(sp)
            elif o.visible:
                lights.append({"kind": o.kind, "pos": [float(x) for x in o.pos], "params": dict(o.params)})
        cams = [l for l in lights if l["kind"] == "Camera"]
        lights = [l for l in lights if l["kind"] != "Camera"] + (cams[:1] if with_camera else [])
        return specs, lights

    def _render(self, w, h, samples):
        specs, lights = self._scene_parts()
        v = self.views[0]
        out_dir = os.path.join(os.path.expanduser("~"), "Pictures", "MOT Studio Render")
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "Forge_%s.png" % time.strftime("%Y%m%d_%H%M%S"))
        msg = {"cmd": "render", "specs": specs, "lights": lights, "view": {"eye": [float(x) for x in v.eye()], "ctr": [float(x) for x in v.ctr]}, "w": w, "h": h, "samples": samples, "path": path, "device": look.SETTINGS.get("forge_device", "auto")}
        pd = QProgressDialog("Rendering... this takes a little while.", "Cancel", 0, 0, self)
        pd.setWindowTitle("MOT Forge")
        pd.setWindowModality(Qt.WindowModality.WindowModal)
        pd.setMinimumDuration(0)
        state = {"cancelled": False}

        def cancelled():
            state["cancelled"] = True
            self.engine.cancel()
        pd.canceled.connect(cancelled)

        def done(r):
            pd.canceled.disconnect(cancelled)               # closing the box counts as Cancel for Qt; the picture is ready, so it must not
            pd.close()
            if state["cancelled"]:
                return
            if not r.get("ok") or not r.get("exists"):
                QMessageBox.warning(self, "MOT Forge", "The render did not finish: %s" % r.get("error", "no picture was made"))
                return
            self.statusBar().showMessage("Rendered with %s" % (r.get("card") or "the processor"), 9000)
            self._show_render(path)
        pd.show()
        self.engine.request(msg, done, key="render")

    def _show_render(self, path):
        d = QDialog(self)
        d.setWindowTitle("Render done")
        lay = QVBoxLayout(d)
        lab = QLabel()
        lab.setPixmap(QPixmap(path).scaled(900, 560, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        lay.addWidget(lab)
        lay.addWidget(QLabel("Saved in Pictures > MOT Studio Render (it also shows in the Gallery):\n" + path))
        row = QHBoxLayout()
        b = QPushButton("Save a copy...")

        def save():
            fp, _ = QFileDialog.getSaveFileName(d, "Save a copy", os.path.basename(path), "PNG (*.png)")
            if fp:
                import shutil
                shutil.copyfile(path, fp)
        b.clicked.connect(save)
        row.addWidget(b)
        b = QPushButton("Close")
        b.setObjectName("primary")
        b.clicked.connect(d.accept)
        row.addWidget(b)
        lay.addLayout(row)
        d.exec()

    # ---- refresh
    def _fill_sheet(self):
        o = self.sc.sel
        if o is None or not o.is_mesh:
            self.sheet.setRowCount(0)
            return
        V = o.geom()[0]
        n = min(len(V), 1000)
        self.sheet.setRowCount(n)
        for i in range(n):
            for j, t in enumerate(("%d" % i, "%.3f" % V[i][0], "%.3f" % V[i][1], "%.3f" % V[i][2])):
                self.sheet.setItem(i, j, QTableWidgetItem(t))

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
        if self.sub_mode != "off" and o is not self.sub_obj:             # picked another shape: Edit Poly selection ends
            self.sub_mode, self.sub_obj, self.sub_idx, self.subsel = "off", None, -1, set()
            self._stack_obj = None
        key = (o, len(o.mods) if o else 0)
        self._syncing = True
        try:
            self.m_name.setText(o.name if o else "")
            self.m_name.setEnabled(o is not None)
            self.m_vis.setChecked(bool(o.visible) if o else False)
            self.m_vis.setEnabled(o is not None)
            vals = {"px": o.pos[0], "py": o.pos[1], "pz": o.pos[2], "rot": o.rot, "sx": o.size[0], "sy": o.size[1], "sz": o.size[2]} if o else {}
            for k, s in self.spins.items():
                s.setEnabled(o is not None and not o.locked)
                s.setValue(float(vals.get(k, 0.0)))
                self.spin_rows[k].setVisible(o is not None and (o.is_mesh or k in ("px", "py", "pz", "rot")))
            self._mat_sync()
            self.m_empty.setVisible(o is None)
            self.m_add.setVisible(o is not None and o.is_mesh)
            self.m_color.setVisible(o is not None and o.is_mesh)
            if self._stack_obj != key:
                self._rebuild_stack()
        finally:
            self._syncing = False
        for v in self.views:
            v.update()
        self.net.rebuild()
        self._fill_sheet()
        self._usd_check()
        self._status()

    # ---- live path-traced preview
    def set_live(self, on):
        pv = self._pv
        pv["on"], pv["sig"] = bool(on), None
        pv["gen"] += 1
        self.live_btn.setChecked(bool(on))
        v = self.views[0]
        if on:
            if not self._need_engine():
                self.live_btn.setChecked(False)
                pv["on"] = False
                return
            self._pv_timer.start(300)
            self.statusBar().showMessage("Live preview: the Perspective view turns into a path-traced picture that gets cleaner while you wait.", 7000)
        else:
            self._pv_timer.stop()
            v.preview_pix = None
            self.pv_engine.stop()
            pv["busy"] = False
        v.update()

    def _pv_signature(self):
        v = self.views[0]
        parts = []
        for o in self.sc.objs:
            parts.append((o.name, o.kind, tuple(np.round(o.pos, 4)), round(o.rot, 3), tuple(np.round(o.size, 4)), o.color.name(), o.visible, o.template, json.dumps(o.mods, sort_keys=True, default=str),
                          json.dumps(o.params, sort_keys=True, default=str), json.dumps(o.mat, sort_keys=True), o.bypass, o.disp, o.src))
        return hash((tuple(parts), round(v.az, 2), round(v.el, 2), round(v.dist, 3), tuple(np.round(v.ctr, 3)), v.width(), v.height()))

    def _pv_tick(self):
        pv, v = self._pv, self.views[0]
        if not pv["on"] or pv["busy"]:
            return
        if v._drag is not None or self.sc.dirty():                 # still being dragged, or the shapes are being rebuilt
            pv["stable"] = 0
            return
        sig = self._pv_signature()
        if sig != pv["sig"]:
            pv["sig"], pv["stable"], pv["n"], pv["gen"] = sig, 0, 0, pv["gen"] + 1
            if v.preview_pix is not None:
                v.preview_pix = None                               # the picture no longer matches: back to the shaded view until a new one is ready
                v.update()
            return
        pv["stable"] += 1
        if pv["stable"] >= 2 and pv["n"] < 4:
            self._pv_pass(pv["n"])

    def _pv_pass(self, n):
        pv, v = self._pv, self.views[0]
        scale, samples = ((0.25, 3), (0.4, 12), (0.6, 40), (0.85, 120))[n]
        w, h = max(64, int(v.width() * scale)), max(48, int(v.height() * scale))
        specs, lights = self._scene_parts(with_camera=False)
        d = os.path.join(look_data_dir(), "fusion")
        os.makedirs(d, exist_ok=True)
        path = os.path.join(d, "live_%d.png" % (n % 2))
        tan = (min(v.width(), v.height()) / 2.0) / (min(v.width(), v.height()) * 1.15)
        msg = {"cmd": "render", "specs": specs, "lights": lights, "view": {"eye": [float(x) for x in v.eye()], "ctr": [float(x) for x in v.ctr], "tan": tan}, "w": w, "h": h, "samples": samples, "path": path, "device": look.SETTINGS.get("forge_device", "auto")}
        gen, sig = pv["gen"], pv["sig"]
        pv["busy"] = True

        def done(r):
            pv["busy"] = False
            if not pv["on"] or gen != pv["gen"]:
                return                                              # the scene changed while this was rendering
            if r.get("ok") and r.get("exists"):
                pm = QPixmap(path)
                if not pm.isNull():
                    v.preview_pix, v.preview_info = pm, "%d samples, %s" % (samples, "graphics card" if r.get("device", "CPU") != "CPU" else "processor")
                    v.update()
                    pv["n"] = n + 1
                    pv["stable"] = 2
            else:
                self.statusBar().showMessage("Live preview stopped: %s" % str(r.get("error", ""))[:120], 8000)
                self.set_live(False)
        self.pv_engine.request(msg, done, key="live")

    def closeEvent(self, e):
        self.pv_engine.stop()
        self.engine.stop()
        super().closeEvent(e)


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
