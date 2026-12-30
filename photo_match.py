"""Photo match: lay a 3D model (IFC, GLB, OBJ...) over a photo of the site (a Google Earth screenshot, a drone photo, a street photo) and line it up like a perspective match.

How it works
  1. Open the photo and the model.
  2. Give the camera: either click the four corners of the stand (or any rectangle on the ground whose width and depth you know) and the camera is worked out for you
     (position, direction and lens), or set the camera by eye with the boxes and the ground grid.
  3. Slide the model on the ground with the mouse, turn it with the wheel.
  4. Cut away what should not show: an erase brush, a lasso, or "keep only inside the stand".
  5. Save the picture (photo + model), the model alone with a see-through background, and send it to the canvas.
Metres everywhere, x = east, y = north, z = up. The stand rectangle: corner 1 is (0, 0), corner 2 is (width, 0), corner 3 is (width, depth), corner 4 is (0, depth)."""
import json
import math
import os
import threading
import time

import cv2
import numpy as np
from PySide6.QtCore import QPointF, QRectF, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QHBoxLayout, QLabel, QPushButton, QSlider, QVBoxLayout, QWidget, QButtonGroup, QScrollArea)

import viewer3d as V
import zbuf as Z

def log(t):
    try:
        print("--- PHOTO MATCH: %s" % t, flush=True)
    except Exception:
        pass


def watch_crashes():
    """If the program dies without a message (a crash inside a library), the native stack is written to photo_match_crash.log in the program's data folder."""
    try:
        import faulthandler
        import update_core
        import mot_studio_render as M
        if getattr(M.crash_log, "file", None):              # the program's own crash log already listens
            return M.crash_log.file
        f = open(os.path.join(update_core._user_data_dir(), "photo_match_crash.log"), "a")
        f.write("\n=== %s\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
        f.flush()
        faulthandler.enable(file=f, all_threads=True)
        return f
    except Exception:
        return None


def gl_flag():
    try:
        import update_core
        return os.path.join(update_core._user_data_dir(), "photo_match_gl.flag")
    except Exception:
        return ""


PREVIEW_W = 960
MASK_W = 1600
_RENDER_LOCK = threading.Lock()


class PCam:
    """A camera in the site: where it stands (x, y, z metres), compass heading, pitch (negative = looking down), roll, and the horizontal field of view."""

    def __init__(self, x=0.0, y=-60.0, z=40.0, heading=0.0, pitch=-30.0, roll=0.0, fov=50.0):
        self.x, self.y, self.z, self.heading, self.pitch, self.roll, self.fov = x, y, z, heading, pitch, roll, fov

    def copy(self):
        return PCam(self.x, self.y, self.z, self.heading, self.pitch, self.roll, self.fov)

    def basis(self):
        h, a, rl = math.radians(self.heading), math.radians(self.pitch), math.radians(self.roll)
        f = np.array((math.sin(h) * math.cos(a), math.cos(h) * math.cos(a), math.sin(a)))
        r0 = np.array((math.cos(h), -math.sin(h), 0.0))
        u0 = np.cross(r0, f)
        c, s = math.cos(rl), math.sin(rl)
        r = r0 * c + u0 * s
        u = u0 * c - r0 * s
        return (self.x, self.y, self.z), tuple(r), tuple(u), tuple(f)


def project(cam, P, w, h):
    """Pixels (u, v) and camera depth of world points P (n, 3) for a picture w x h."""
    e, r, u, f = [np.array(v, np.float64) for v in cam.basis()]
    d = np.asarray(P, np.float64) - e
    x, y, z = d @ r, d @ u, d @ f
    fp = (w / 2.0) / math.tan(math.radians(cam.fov / 2.0))
    zz = np.where(np.abs(z) < 1e-9, 1e-9, z)
    return w / 2.0 + fp * x / zz, h / 2.0 - fp * y / zz, z


def ray(cam, px, py, w, h):
    """Origin and direction of the ray through picture pixel (px, py)."""
    e, r, u, f = [np.array(v, np.float64) for v in cam.basis()]
    fp = (w / 2.0) / math.tan(math.radians(cam.fov / 2.0))
    d = r * (px - w / 2.0) / fp - u * (py - h / 2.0) / fp + f
    return e, d / np.linalg.norm(d)


def ground_hit(cam, px, py, w, h, z0=0.0):
    e, d = ray(cam, px, py, w, h)
    if abs(d[2]) < 1e-6:
        return None
    t = (z0 - e[2]) / d[2]
    if t <= 0:
        return None
    return e + d * t


def cam_from_pose(R, C, fov):
    """PCam from an OpenCV pose (R: world to camera, C: camera centre)."""
    r, f = R[0], R[2]
    if abs(f[2]) > 0.9995:
        h = math.atan2(-r[1], r[0])
        pitch = math.copysign(90.0, f[2])
        roll = 0.0
    else:
        h = math.atan2(f[0], f[1])
        pitch = math.degrees(math.asin(max(-1.0, min(1.0, f[2]))))
        r0 = np.array((math.cos(h), -math.sin(h), 0.0))
        u0 = np.cross(r0, f)
        roll = math.degrees(math.atan2(float(r @ u0), float(r @ r0)))
    return PCam(float(C[0]), float(C[1]), float(C[2]), math.degrees(h) % 360.0, pitch, roll, fov)


def solve_stand(img_pts, width, depth, iw, ih, fov=None):
    """The camera from the four corners of a ground rectangle (corner 1 = (0,0), 2 = (width,0), 3 = (width,depth), 4 = (0,depth)) clicked on a picture iw x ih.
    fov given: that lens is used. fov None: the lens is found too (the one that fits the four points best). Returns (PCam, mean pixel error)."""
    obj = np.array([(0, 0, 0), (width, 0, 0), (width, depth, 0), (0, depth, 0)], np.float64)
    img = np.array(img_pts, np.float64).reshape(4, 1, 2)

    def one(fv):
        fp = (iw / 2.0) / math.tan(math.radians(fv / 2.0))
        K = np.array([[fp, 0, iw / 2.0], [0, fp, ih / 2.0], [0, 0, 1]], np.float64)
        n, rv, tv, err = cv2.solvePnPGeneric(obj, img, K, None, flags=cv2.SOLVEPNP_IPPE)
        best = None
        for i in range(n):
            R, _ = cv2.Rodrigues(rv[i])
            C = -R.T @ tv[i].ravel()
            if C[2] <= 0:
                continue
            e = float(np.ravel(err[i])[0]) if np.size(err) > i else 0.0
            if best is None or e < best[0]:
                best = (e, R, C)
        return best

    if fov is not None:
        b = one(fov)
        if b is None:
            raise RuntimeError("These corners do not give a camera above the ground. Click them in order: 1 and 2 along the front, 3 and 4 along the back.")
        return cam_from_pose(b[1], b[2], fov), b[0]
    best = None
    for fv in list(np.arange(12.0, 100.0, 2.0)):
        b = one(fv)
        if b is not None and (best is None or b[0] < best[0]):
            best = (b[0], fv, b)
    if best is None:
        raise RuntimeError("These corners do not give a camera above the ground. Click them in order: 1 and 2 along the front, 3 and 4 along the back.")
    fv0 = best[1]
    for fv in list(np.arange(fv0 - 2.0, fv0 + 2.01, 0.25)):
        b = one(fv)
        if b is not None and b[0] < best[0]:
            best = (b[0], fv, b)
    b = best[2]
    return cam_from_pose(b[1], b[2], best[1]), b[0]


def solve_pins(P3, P2, iw, ih, fov=None):
    """The camera from points that are known on both sides: P3 (n, 3) metres on the model, P2 (n, 2) pixels on the picture iw x ih. n >= 4. fov None: the lens is found too.
    Returns (PCam, mean pixel error)."""
    obj = np.array(P3, np.float64).reshape(-1, 1, 3)
    img = np.array(P2, np.float64).reshape(-1, 1, 2)

    def one(fv):
        fp = (iw / 2.0) / math.tan(math.radians(fv / 2.0))
        K = np.array([[fp, 0, iw / 2.0], [0, fp, ih / 2.0], [0, 0, 1]], np.float64)
        try:
            ok, rv, tv = cv2.solvePnP(obj, img, K, None, flags=cv2.SOLVEPNP_SQPNP)
        except Exception:
            ok, rv, tv = cv2.solvePnP(obj, img, K, None, flags=cv2.SOLVEPNP_ITERATIVE)
        if not ok:
            return None
        try:
            rv, tv = cv2.solvePnPRefineLM(obj, img, K, None, rv, tv)
        except Exception:
            pass
        pr, _ = cv2.projectPoints(obj, rv, tv, K, None)
        err = float(np.mean(np.linalg.norm(pr.reshape(-1, 2) - img.reshape(-1, 2), axis=1)))
        R, _ = cv2.Rodrigues(rv)
        zc = (R @ obj.reshape(-1, 3).T + tv.reshape(3, 1))[2]
        if (zc <= 0).any():
            return None
        return err, R, -R.T @ tv.ravel()

    if fov is not None:
        b = one(fov)
        if b is None:
            raise RuntimeError("These points do not give a camera. Check that each pair is the same spot.")
        return cam_from_pose(b[1], b[2], fov), b[0]
    best = None
    for fv in list(np.arange(12.0, 100.0, 3.0)):
        b = one(fv)
        if b is not None and (best is None or b[0] < best[0]):
            best = (b[0], fv, b)
    if best is None:
        raise RuntimeError("These points do not give a camera. Check that each pair is the same spot.")
    for fv in list(np.arange(best[1] - 3.0, best[1] + 3.01, 0.5)):
        b = one(fv)
        if b is not None and b[0] < best[0]:
            best = (b[0], fv, b)
    return cam_from_pose(best[2][1], best[2][2], best[1]), best[0]


def face_components(F, nv):
    """For every triangle the number of the connected piece it belongs to (triangles that share corners are one piece: a wall, a roof, the whole ground mesh)."""
    f = F.astype(np.int64)
    try:
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components
        a = np.concatenate([f[:, 0], f[:, 1]])
        b = np.concatenate([f[:, 1], f[:, 2]])
        g = coo_matrix((np.ones(len(a), np.int8), (a, b)), shape=(nv, nv))
        _n, lab = connected_components(g, directed=False)
        return lab[f[:, 0]].astype(np.int32)
    except Exception:
        pass
    lab = np.arange(nv, dtype=np.int64)
    for _ in range(300):
        m = np.minimum(np.minimum(lab[f[:, 0]], lab[f[:, 1]]), lab[f[:, 2]])
        new = lab.copy()
        for k in range(3):
            np.minimum.at(new, f[:, k], m)
        new = new[new]
        if np.array_equal(new, lab):
            break
        lab = new
    return lab[f[:, 0]].astype(np.int32)


def qimage_rgb(img):
    img = img.convertToFormat(QImage.Format.Format_RGB888)
    w, h = img.width(), img.height()
    buf = np.frombuffer(img.constBits(), np.uint8).reshape(h, img.bytesPerLine())[:, :w * 3]
    return buf.reshape(h, w, 3).copy()                                  # a real copy: the picture's own memory is freed as soon as this returns


def np_qimage(rgb):
    h, w = rgb.shape[:2]
    return QImage(np.ascontiguousarray(rgb).data, w, h, 3 * w, QImage.Format.Format_RGB888).copy()


def compose(photo, model, cov, erase, opacity=1.0):
    """photo, model (h, w, 3 uint8 RGB), cov (h, w) float 0..1 where the model has a surface, erase (h, w) float 0..1 where it is cut away. The picture with the model laid over."""
    a = cv2.GaussianBlur(cov.astype(np.float32), (0, 0), 0.7) if cov.size else cov
    a = np.clip(a, 0, 1) * (1.0 - erase) * float(opacity)
    return np.clip(photo.astype(np.float32) * (1 - a[:, :, None]) + model.astype(np.float32) * a[:, :, None], 0, 255).astype(np.uint8), a


class View(QWidget):
    """The picture with the model on it; the mouse works on it. Coordinates given out are shares of the picture (0..1)."""
    pressed = Signal(float, float, int, bool)
    moved = Signal(float, float, int)
    released = Signal(float, float, int)
    wheeled = Signal(float, float, int, bool)
    double = Signal(float, float)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(640, 420)
        self.setMouseTracking(True)
        self.setStyleSheet("background:#0b0b0a;")
        self.pix = None
        self.aspect = 1.6
        self.painter_fn = None
        self.cursor_r = None
        self._pos = None
        self.zoom_k = 1.0                      # wheel zoom: 1 = the whole picture, up to 16 times
        self.pan = QPointF(0, 0)               # how far the picture was moved with the middle button
        self.zoom_pred = None                  # (wheel event) -> True when the wheel should zoom this view
        self._panning = None

    def box(self):
        W, H = self.width() - 16, self.height() - 16
        w = W
        h = w / self.aspect
        if h > H:
            h = H
            w = h * self.aspect
        w, h = w * self.zoom_k, h * self.zoom_k
        return QRectF(self.width() / 2.0 + self.pan.x() - w / 2.0, self.height() / 2.0 + self.pan.y() - h / 2.0, w, h)

    def reset_zoom(self):
        self.zoom_k = 1.0
        self.pan = QPointF(0, 0)
        self.update()

    def zoom_at(self, pos, k):
        """Zooms by the factor k keeping the spot under pos where it is."""
        n = self.to_n(pos)
        nz = max(1.0, min(16.0, self.zoom_k * k))
        if abs(nz - self.zoom_k) < 1e-6:
            return
        self.zoom_k = nz
        if nz <= 1.0:
            self.pan = QPointF(0, 0)
        else:
            b = self.box()
            self.pan = QPointF(self.pan.x() + (pos.x() - (b.left() + n[0] * b.width())), self.pan.y() + (pos.y() - (b.top() + n[1] * b.height())))
        self.update()

    def to_n(self, p):
        b = self.box()
        return (p.x() - b.left()) / b.width(), (p.y() - b.top()) / b.height()

    def to_w(self, nx, ny):
        b = self.box()
        return QPointF(b.left() + nx * b.width(), b.top() + ny * b.height())

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#0b0b0a"))
        b = self.box()
        if self.pix is not None:
            p.drawImage(b, self.pix)
        else:
            p.setPen(QColor("#8a8578"))
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter, "Open the photo of the site, then the 3D model.")
        if self.painter_fn:
            p.save()
            p.setClipRect(b)
            self.painter_fn(p, b)
            p.restore()
        if self.zoom_k > 1.001:
            p.setPen(QColor(232, 210, 138))
            p.drawText(QRectF(10, self.height() - 26, 420, 20), Qt.AlignmentFlag.AlignVCenter, "Zoom %.1fx   middle button drags the picture, Home resets" % self.zoom_k)
        if self.cursor_r and self._pos is not None:
            p.setPen(QPen(QColor(255, 255, 255, 200), 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(self._pos, self.cursor_r * b.width(), self.cursor_r * b.width())

    def _ev(self, e):
        self._pos = e.position()
        nx, ny = self.to_n(e.position())
        return nx, ny

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.MiddleButton:                  # middle button: move the zoomed picture
            self._panning = (e.position(), QPointF(self.pan))
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        nx, ny = self._ev(e)
        self.pressed.emit(nx, ny, int(e.button().value), bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier))

    def mouseMoveEvent(self, e):
        if self._panning is not None:
            p0, pan0 = self._panning
            self.pan = pan0 + (e.position() - p0)
            self.update()
            return
        nx, ny = self._ev(e)
        self.moved.emit(nx, ny, int(e.buttons().value))
        if self.cursor_r:
            self.update()

    def mouseReleaseEvent(self, e):
        if self._panning is not None and e.button() == Qt.MouseButton.MiddleButton:
            self._panning = None
            self.unsetCursor()
            return
        nx, ny = self._ev(e)
        self.released.emit(nx, ny, int(e.button().value))

    def mouseDoubleClickEvent(self, e):
        nx, ny = self._ev(e)
        self.double.emit(nx, ny)

    def wheelEvent(self, e):
        if self.zoom_pred is not None and self.zoom_pred(e):
            self.zoom_at(e.position(), 1.25 if e.angleDelta().y() > 0 else 0.8)
            e.accept()
            return
        nx, ny = self._ev(e)
        self.wheeled.emit(nx, ny, int(e.angleDelta().y()), bool(e.modifiers() & Qt.KeyboardModifier.ShiftModifier))


def spin(lo, hi, val, step=1.0, dec=1, suf=""):
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setDecimals(dec)
    s.setSingleStep(step)
    s.setValue(val)
    if suf:
        s.setSuffix(suf)
    s.setKeyboardTracking(False)
    return s


class PhotoMatch(QDialog):
    rendered = Signal(object)

    def __init__(self, canvas):
        super().__init__(canvas.window())
        self.c = canvas
        self.setWindowTitle("Photo match: 3D model on a photo of the site")
        self.resize(1360, 860)
        self.setStyleSheet("QDialog{background:#0d0d0c;} QLabel{color:#eceef0;} QCheckBox{color:#eceef0;} QPushButton{background:#1e1c18;color:#eceef0;border:1px solid #3a352b;border-radius:8px;padding:6px 12px;}"
                           "QPushButton:checked{background:#c9a85c;color:#16140f;} QPushButton:disabled{color:#6b665a;} QDoubleSpinBox,QComboBox{background:#17150f;color:#eceef0;border:1px solid #3a352b;border-radius:6px;padding:3px;}")
        self.photo = None                      # RGB uint8, full size
        self.photo_path = ""
        self.soup = None
        self.model_name = ""
        self.size = 20.0
        self.gl = None
        self.pins = []                         # model points picked on the plan and the same spots on the photo: [model xyz or None, photo (nx, ny) or None]
        self.hidden = set()                    # pieces of the model that are hidden (the ground mesh ...)
        self.face_comp = None
        self.plan = None
        self.base = (0.0, 0.0, 0.0)            # model centre x, y and lowest z: it turns and stands about this
        self.unlit = False
        self.cam = PCam()
        self.corners = []                      # the four stand corners, shares of the picture
        self.lasso = []
        self.mask = None                       # (h, w) float32 0..1, 1 = the model is cut away here; MASK_W wide
        self.history = []
        self.overlay = None                    # (model rgb, coverage) at preview size
        self._busy = False
        self._dirty = False
        self._soup_key = None
        self._soup_t = None
        self._drag = None
        self.pin_sel = None
        self._plan_drag = None
        self._stroke = False
        self.saved.connect(self._saved)

        root = QHBoxLayout(self)
        self.view = View()
        self.view.painter_fn = self.paint_marks
        self.view.pressed.connect(self.on_press)
        self.view.moved.connect(self.on_move)
        self.view.released.connect(self.on_release)
        self.view.wheeled.connect(self.on_wheel)
        self.view.double.connect(self.on_double)
        root.addWidget(self.view, 3)
        self.plan_view = View()
        self.plan_view.aspect = 1.0
        self.plan_view.setMinimumSize(360, 360)
        self.plan_view.painter_fn = self.paint_plan
        self.plan_view.zoom_pred = lambda e: True
        self.view.zoom_pred = lambda e: bool(e.modifiers() & Qt.KeyboardModifier.ControlModifier) or self.tool in ("pins", "stand", "lasso", "hide")
        self.plan_view.pressed.connect(self.on_plan_press)
        self.plan_view.moved.connect(self.on_plan_move)
        self.plan_view.released.connect(self.on_plan_release)
        self.plan_view.setVisible(False)
        root.addWidget(self.plan_view, 2)
        side = QVBoxLayout()
        side.setSpacing(5)
        wrap = QWidget()
        wrap.setLayout(side)
        scroll = QScrollArea()
        scroll.setWidget(wrap)
        scroll.setWidgetResizable(True)
        scroll.setFixedWidth(372)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        root.addWidget(scroll)

        side.addWidget(self._head("1   The photo and the model"))
        r = QHBoxLayout()
        self.photo_btn = QPushButton("Open photo...")
        self.photo_btn.clicked.connect(self.open_photo)
        self.canvas_box = QComboBox()
        self.canvas_box.setToolTip("Or take a picture that is already on the canvas (a Google Earth screenshot you captured, say).")
        self.canvas_box.activated.connect(self.pick_canvas_photo)
        r.addWidget(self.photo_btn)
        r.addWidget(self.canvas_box, 1)
        side.addLayout(r)
        r = QHBoxLayout()
        import camera_lens
        auto_lens = QPushButton("Auto lens")
        auto_lens.setToolTip("Estimate horizontal field of view and hold it for the next point solve.")
        def estimate_lens():
            if camera_lens.apply(self.photo_path,self.cf,self.say):
                if self.lens_cb.isChecked():
                    self._auto_hold = True
                self.lens_cb.setChecked(False)
        auto_lens.clicked.connect(estimate_lens)
        r.addWidget(auto_lens)
        self.model_btn = QPushButton("Open 3D model...")
        self.model_btn.clicked.connect(self.open_model)
        self.up_box = QComboBox()
        self.up_box.addItems(["Z is up (IFC)", "Y is up (OBJ)"])
        r.addWidget(self.model_btn)
        r.addWidget(self.up_box)
        side.addLayout(r)
        self.rv_btn = QPushButton("Use the model open in the Room viewer")
        self.rv_btn.clicked.connect(self.model_from_room_viewer)
        side.addWidget(self.rv_btn)
        self.info = QLabel("")
        self.info.setWordWrap(True)
        self.info.setStyleSheet("color:#8a8578;")
        side.addWidget(self.info)

        side.addWidget(self._head("2   Line the model up on the photo"))
        self.tools = QButtonGroup(self)
        self.tools.setExclusive(True)
        self.tool_btns = {}
        tips = {"move": "Drag = slide the model on the ground. Wheel = turn it. Shift + wheel = raise or lower it. Arrow keys nudge it, Q / E turn it.",
                "cam": "Drag = slide the camera along the ground, wheel = move it forward / back, Shift + wheel = up / down.",
                "stand": "Click the four corners of the stand (or any rectangle on the ground you know the size of): 1 and 2 along the front, 3 and 4 along the back. Drag a corner to correct it.",
                "erase": "Left drag = hide the model under the brush, right drag = bring it back.",
                "lasso": "Click points round the house and its ground. Double click (or Enter) closes the outline and cuts. Right click removes the last point.",
                "pins": "For a model that has its own ground: click a spot on the PLAN (right), then the same spot on the PHOTO (left), for example the corners of the stand. Four pairs or more place the camera. The building then stays exactly where it is in your model.",
                "hide": "Click a part of the model (the ground mesh, a wall...) to hide it. Click Show all parts to bring everything back."}
        names = {"move": "Move the model", "cam": "Move the camera", "stand": "4 stand corners", "erase": "Erase brush",
                 "lasso": "Cut round it (lasso)", "pins": "Match points (best)", "hide": "Hide a part"}
        for key in ("move", "cam", "stand", "erase", "lasso", "pins", "hide"):
            b = QPushButton(names[key])
            b.setCheckable(True)
            b.setMinimumHeight(30)
            b.setToolTip(tips[key])
            self.tools.addButton(b)
            self.tool_btns[key] = b
            b.clicked.connect(lambda _=False, k=key: self.set_tool(k))

        def pair(a_, b_):
            rr = QHBoxLayout()
            rr.addWidget(self.tool_btns[a_])
            rr.addWidget(self.tool_btns[b_])
            side.addLayout(rr)
        pair("pins", "stand")
        pair("move", "cam")
        self.keys_lab = QLabel("Keys with Move the model: arrows nudge (Shift = fine, Ctrl = big), Q / E turn, PageUp / PageDown raise.")
        self.keys_lab.setWordWrap(True)
        self.keys_lab.setStyleSheet("color:#8a8578;")
        side.addWidget(self.keys_lab)
        r = QHBoxLayout()
        self.unpin_btn = QPushButton("Undo last point")
        self.unpin_btn.clicked.connect(self.undo_pin)
        self.clrpin_btn = QPushButton("Clear points")
        self.clrpin_btn.clicked.connect(self.clear_pins)
        r.addWidget(self.unpin_btn)
        r.addWidget(self.clrpin_btn)
        side.addLayout(r)
        r = QHBoxLayout()
        self.sw = spin(1, 2000, 20.0, 0.5, 2)
        self.sd = spin(1, 2000, 30.0, 0.5, 2)
        r.addWidget(QLabel("Stand width"))
        r.addWidget(self.sw)
        r.addWidget(QLabel("depth"))
        r.addWidget(self.sd)
        side.addLayout(r)
        r = QHBoxLayout()
        self.lens_cb = QCheckBox("Find the lens too")
        self.lens_cb.setChecked(True)
        self.lens_cb.setToolTip("On: the lens that fits the four corners best is worked out as well. Off: the lens below is kept (use this when the corners are not exact).")
        self.solve_btn = QPushButton("Solve camera")
        self.solve_btn.clicked.connect(self.solve)
        self.clear_btn = QPushButton("Clear corners")
        self.clear_btn.clicked.connect(self.clear_corners)
        r.addWidget(self.lens_cb)
        r.addWidget(self.solve_btn)
        r.addWidget(self.clear_btn)
        side.addLayout(r)

        side.addWidget(self._head("3   Cut the model to the stand"))
        self.ground_btn = QPushButton("1 click: hide the terrain mesh")
        self.ground_btn.setMinimumHeight(30)
        self.ground_btn.setToolTip("Hides the biggest connected piece of the model, normally the terrain with its contours, so only the building shows.")
        self.ground_btn.clicked.connect(self.hide_ground)
        side.addWidget(self.ground_btn)
        r = QHBoxLayout()
        self.showall_btn = QPushButton("Show all parts")
        self.showall_btn.clicked.connect(self.show_all)
        r.addWidget(self.tool_btns["hide"])
        r.addWidget(self.showall_btn)
        side.addLayout(r)
        r = QHBoxLayout()
        r.addWidget(self.tool_btns["lasso"])
        self.lasso_mode = QComboBox()
        self.lasso_mode.addItems(["keep what is inside", "hide what is inside"])
        self.lasso_mode.setToolTip("What the lasso does when you close it. 'Keep what is inside' cuts the house and its own ground out of the model, like a Photoshop cut-out.")
        r.addWidget(self.lasso_mode, 1)
        side.addLayout(r)
        r = QHBoxLayout()
        self.cut_in = QPushButton("Cut now (Enter)")
        self.cut_in.setToolTip("Closes the outline you drew and cuts. A double click does the same.")
        self.cut_in.clicked.connect(self.lasso_apply)
        self.cut_out = QPushButton("Drop outline (Esc)")
        self.cut_out.clicked.connect(self.lasso_drop)
        r.addWidget(self.cut_in)
        r.addWidget(self.cut_out)
        side.addLayout(r)
        self.keep_btn = QPushButton("Keep only inside the 4 stand corners")
        self.keep_btn.setToolTip("Hides the model everywhere outside the four corners.")
        self.keep_btn.clicked.connect(self.keep_inside_stand)
        side.addWidget(self.keep_btn)
        r = QHBoxLayout()
        self.undo_btn = QPushButton("Undo cut (Ctrl+Z)")
        self.undo_btn.clicked.connect(self.undo)
        self.reset_btn = QPushButton("Bring everything back")
        self.reset_btn.clicked.connect(self.reset_mask)
        r.addWidget(self.undo_btn)
        r.addWidget(self.reset_btn)
        side.addLayout(r)
        r = QHBoxLayout()
        r.addWidget(self.tool_btns["erase"])
        self.brush = QSlider(Qt.Orientation.Horizontal)
        self.brush.setRange(5, 150)
        self.brush.setValue(35)
        r.addWidget(QLabel("size"))
        r.addWidget(self.brush, 1)
        side.addLayout(r)
        self.tool_btns["move"].setChecked(True)
        self.tool = "move"

        side.addWidget(self._head("Look"))
        r = QHBoxLayout()
        self.op = QSlider(Qt.Orientation.Horizontal)
        self.op.setRange(10, 100)
        self.op.setValue(100)
        self.op.valueChanged.connect(self.recompose)
        r.addWidget(QLabel("Model"))
        r.addWidget(self.op, 1)
        side.addLayout(r)
        r = QHBoxLayout()
        self.grid_cb = QCheckBox("Ground grid")
        self.grid_cb.setChecked(True)
        self.grid_cb.toggled.connect(lambda *_: self.view.update())
        self.model_cb = QCheckBox("Show model")
        self.model_cb.setChecked(True)
        self.model_cb.toggled.connect(self.recompose)
        r.addWidget(self.grid_cb)
        r.addWidget(self.model_cb)
        side.addLayout(r)
        r = QHBoxLayout()
        self.gpu_cb = QCheckBox("Graphics card")
        self.gpu_cb.setToolTip("Draws the model on the graphics card (much faster for a big IFC). If the card cannot do it, or it failed last time, the processor is used.")
        self.gpu_cb.setChecked(True)
        self.gpu_cb.toggled.connect(self.gpu_toggled)
        self.gpu_lab = QLabel("")
        self.gpu_lab.setStyleSheet("color:#8a8578;")
        r.addWidget(self.gpu_cb)
        r.addWidget(self.gpu_lab, 1)
        side.addLayout(r)

        self.num_btn = QPushButton("Exact numbers (camera and model)  +")
        self.num_btn.setCheckable(True)
        side.addWidget(self.num_btn)
        self.num_box = QWidget()
        nl = QVBoxLayout(self.num_box)
        nl.setContentsMargins(0, 0, 0, 0)
        self.cx, self.cy, self.cz = spin(-5000, 5000, 0, 1), spin(-5000, 5000, -60, 1), spin(0.5, 5000, 40, 1)
        self.ch, self.cp, self.cr, self.cf = spin(0, 360, 0, 1, 1), spin(-90, 90, -30, 1, 1), spin(-180, 180, 0, 0.5, 1), spin(8, 120, 50, 1, 1)
        nl.addWidget(self._head("Camera"))
        self._row(nl, (("x", self.cx), ("y", self.cy), ("height", self.cz)))
        self._row(nl, (("heading", self.ch), ("pitch", self.cp), ("roll", self.cr)))
        self._row(nl, (("lens (horizontal FOV)", self.cf),))
        self.mx, self.my, self.mz = spin(-5000, 5000, 0, 0.5), spin(-5000, 5000, 0, 0.5), spin(-500, 500, 0, 0.1)
        self.mr, self.ms = spin(-360, 360, 0, 1, 1), spin(0.01, 100, 1.0, 0.01, 3)
        nl.addWidget(self._head("Model"))
        self._row(nl, (("x", self.mx), ("y", self.my), ("elevation", self.mz)))
        self._row(nl, (("turn", self.mr), ("scale", self.ms)))
        side.addWidget(self.num_box)
        self.num_box.setVisible(False)
        self.num_btn.toggled.connect(lambda on: (self.num_box.setVisible(on), self.num_btn.setText("Exact numbers (camera and model)  " + ("-" if on else "+"))))
        for sp in (self.cx, self.cy, self.cz, self.ch, self.cp, self.cr, self.cf, self.mx, self.my, self.mz, self.mr, self.ms):
            sp.valueChanged.connect(self.from_boxes)

        side.addStretch(1)
        self.status = QLabel("Open the photo of the site, then the 3D model.")
        self.status.setWordWrap(True)
        self.status.setStyleSheet("color:#c9a85c;")
        side.addWidget(self.status)
        r = QHBoxLayout()
        self.save_btn = QPushButton("Save picture")
        self.save_btn.setStyleSheet("font-weight:700;")
        self.save_btn.clicked.connect(lambda: self.save(False))
        self.send_btn = QPushButton("Save and send to canvas")
        self.send_btn.clicked.connect(lambda: self.save(True))
        r.addWidget(self.save_btn)
        r.addWidget(self.send_btn)
        side.addLayout(r)
        self.blend_btn = QPushButton("Blend into the photo (AI makes the house real)")
        self.blend_btn.setStyleSheet("font-weight:700;background:#c9a85c;color:#16140f;")
        self.blend_btn.setToolTip("Saves the picture and makes an Image Generator card on the canvas with it connected and the prompt written. Press Generate there: ONE request. The result keeps your photo exactly as it was everywhere except round the house.")
        self.blend_btn.clicked.connect(lambda: self.save(True, blend=True))
        side.addWidget(self.blend_btn)

        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(90)
        self.timer.timeout.connect(self.start_render)
        self.refresh_canvas_box()
        self.set_tool("move")
        try:
            ff = gl_flag()
            if ff and os.path.exists(ff):                               # the last try with the graphics card never finished: leave it off until it is ticked again
                os.remove(ff)
                self.gpu_cb.blockSignals(True)
                self.gpu_cb.setChecked(False)
                self.gpu_cb.blockSignals(False)
                self.gpu_lab.setText("off (it failed last time)")
        except Exception:
            pass

    # ---- small helpers
    def _head(self, t):
        l = QLabel(t)
        l.setStyleSheet("color:#c9a85c;font-weight:700;margin-top:4px;")
        return l

    def _row(self, lay, items):
        r = QHBoxLayout()
        for name, w in items:
            r.addWidget(QLabel(name))
            r.addWidget(w, 1)
        lay.addLayout(r)

    def say(self, t):
        self.status.setText(t)

    def refresh_canvas_box(self):
        self.canvas_box.clear()
        self.canvas_box.addItem("a picture on the canvas...", None)
        try:
            for n in self.c.nodes:
                p = getattr(n, "path", "")
                if getattr(n, "out_type", "") == "image" and p and os.path.exists(p):
                    self.canvas_box.addItem(str(n.title)[:30], p)
        except Exception:
            pass

    def showEvent(self, e):
        self.refresh_canvas_box()
        super().showEvent(e)

    # ---- photo and model
    def open_photo(self):
        fp, _ = QFileDialog.getOpenFileName(self, "The photo of the site", os.path.expanduser("~"), "Pictures (*.png *.jpg *.jpeg *.webp *.bmp)")
        if fp:
            self.set_photo(fp)

    def pick_canvas_photo(self, i):
        p = self.canvas_box.itemData(i)
        if p:
            self.set_photo(p)

    def set_photo(self, path):
        im = cv2.imread(path, cv2.IMREAD_COLOR)
        if im is None:
            self.say("Could not read that picture.")
            return
        self.photo = cv2.cvtColor(im, cv2.COLOR_BGR2RGB)
        if getattr(self,"_auto_hold",False):
            self.lens_cb.setChecked(True)
            self._auto_hold = False
        self.photo_path = path
        h, w = self.photo.shape[:2]
        self.view.aspect = w / float(h)
        mh = int(round(MASK_W * h / float(w)))
        self.mask = np.zeros((mh, MASK_W), np.float32)
        self.history = []
        self.corners = []
        self.lasso = []
        self.overlay = None
        self.say("Photo: %d x %d. %s" % (w, h, "Now open the 3D model." if self.soup is None else "Click the four corners of the stand, or set the camera by eye."))
        self.recompose()
        self.request_render()

    def open_model(self):
        import node_canvas
        fp, _ = QFileDialog.getOpenFileName(self, "The 3D model", os.path.expanduser("~"), "3D models (*.ifc *.glb *.gltf *.obj *.3ds *.stl *.ply);;All files (*.*)")
        if not fp:
            return
        self.say("Reading the model (an IFC of a whole house can take a minute)...")
        self.model_btn.setEnabled(False)
        yup = self.up_box.currentIndex() == 1

        def read(prog):
            ext = os.path.splitext(fp)[1].lower()
            if ext in (".glb", ".gltf"):
                try:
                    import gen3d
                    soup, info = gen3d.load_colored(fp)
                    return soup, info, True
                except Exception:
                    pass
            if ext == ".ifc":
                soup, info = V.load_ifc_soup(fp, yup, prog)
                return soup, info, False
            m, info = V.load_mesh(fp, yup)
            return m, info, False
        th = node_canvas._Work(read, self.c)
        th.progress.connect(self.say)

        def fin(res, err):
            self.c._threads = [t for t in self.c._threads if t.isRunning()]
            self.model_btn.setEnabled(True)
            if err or not res:
                self.say(str(err or "Could not read that model.")[:400])
                return
            mesh, info, tex = res
            log("model read: %s" % os.path.basename(fp))
            try:
                self.set_model(mesh, os.path.basename(fp), info, tex)
            except Exception as ex:
                log("set_model failed: %r" % ex)
                self.say("Could not use that model: %s" % str(ex)[:300])
        th.done.connect(fin)
        th.finished.connect(th.deleteLater)
        self.c._threads.append(th)
        th.start()

    def model_from_room_viewer(self):
        d = getattr(self.c, "_room_viewer", None)
        if d is None or getattr(d, "mesh", None) is None:
            self.say("Open the model in the Room viewer first, or use Open 3D model.")
            return
        self.set_model(d.mesh, getattr(d, "name", "model"), "", getattr(d, "unlit", False))

    def set_model(self, mesh, name, info="", unlit=False):
        soup = mesh if isinstance(mesh, tuple) else Z.soup_from_mesh(mesh)
        used = soup[0][np.unique(soup[1])]
        mn, mx = used.min(axis=0), used.max(axis=0)
        self.soup = soup
        self.unlit = unlit
        self.model_name = name
        self.base = (float((mn[0] + mx[0]) / 2.0), float((mn[1] + mx[1]) / 2.0), float(mn[2]))
        self.size = float(max(mx[0] - mn[0], mx[1] - mn[1], 1.0))
        self._soup_key = None
        self.hidden = set()
        self.pins = []
        self.shifted = ((soup[0].astype(np.float64) - np.array(self.base)).astype(np.float32), soup[1], soup[2])
        try:
            self.face_comp = face_components(soup[1], len(soup[0]))
        except Exception as ex:
            log("pieces not worked out: %r" % ex)
            self.face_comp = None
        self.info.setText("%s: %.1f x %.1f m, %.1f m high. %s" % (name, mx[0] - mn[0], mx[1] - mn[1], mx[2] - mn[2], info))
        if len(self.corners) < 4:                                   # no stand yet: the model stands at the origin and the camera looks at it from the south, a little above
            D, H = self.size * 2.4, self.size * 1.3
            self.cam = PCam(0.0, -D, H, 0.0, -math.degrees(math.atan2(H, D)), 0.0, 50.0)
            self.mx.blockSignals(True)
            self.my.blockSignals(True)
            self.mx.setValue(0.0)
            self.my.setValue(0.0)
            self.mx.blockSignals(False)
            self.my.blockSignals(False)
            self.to_boxes()
        self.say("Model ready. %s" % ("Click the four corners of the stand, or set the camera by eye." if self.photo is not None else "Open the photo."))
        self.build_plan()
        self.request_render()

    # ---- boxes <-> state
    def to_boxes(self):
        pairs = ((self.cx, self.cam.x), (self.cy, self.cam.y), (self.cz, self.cam.z), (self.ch, self.cam.heading), (self.cp, self.cam.pitch), (self.cr, self.cam.roll), (self.cf, self.cam.fov))
        for s, v in pairs:
            s.blockSignals(True)
            s.setValue(float(v))
            s.blockSignals(False)

    def from_boxes(self, *_):
        self.cam = PCam(self.cx.value(), self.cy.value(), self.cz.value(), self.ch.value(), self.cp.value(), self.cr.value(), self.cf.value())
        self.request_render()

    def place(self):
        return (self.mx.value(), self.my.value(), self.mz.value(), self.mr.value(), self.ms.value())

    def placed_soup(self, full=False):
        """The model as placed (with the hidden pieces left out unless full)."""
        key = self.place()
        if self._soup_key != key or self._soup_t is None:
            V0, F, C = self.soup
            mx, my, mz, rot, sc = key
            a = math.radians(-rot)                                      # positive = clockwise seen from above (a compass turn)
            ca, sa = math.cos(a), math.sin(a)
            p = V0.astype(np.float64) - np.array(self.base)
            q = np.empty_like(p)
            q[:, 0] = (p[:, 0] * ca - p[:, 1] * sa) * sc + mx
            q[:, 1] = (p[:, 0] * sa + p[:, 1] * ca) * sc + my
            q[:, 2] = p[:, 2] * sc + mz
            self._soup_t = (q.astype(np.float32), F, C)
            self._soup_key = key
        q, F, C = self._soup_t
        if full or not self.hidden or self.face_comp is None:
            return self._soup_t
        hk = (key, tuple(sorted(self.hidden)))
        if getattr(self, "_soup_f", None) is None or self._soup_f[0] != hk:
            keep = ~np.isin(self.face_comp, np.array(sorted(self.hidden), np.int32))
            self._soup_f = (hk, (q, F[keep], C[keep]))
        return self._soup_f[1]

    # ---- rendering (in a thread; the newest request wins)
    def request_render(self):
        self.view.update()
        self.timer.start()

    def start_render(self):
        if self.soup is None or self.photo is None or self._busy:
            self.view.update()
            return
        self._busy = True
        try:
            h, w = self.photo.shape[:2]
            W = PREVIEW_W
            H = int(round(W * h / float(w)))
            log("drawing the model %dx%d" % (W, H))
            self.overlay = render_model(self.placed_soup(), self.cam.copy(), W, H, self.unlit, gl=self.glr())
            self.gl_proved()
            log("drawn")
            self.recompose()
        except Exception as ex:
            log("could not draw: %r" % ex)
            self.say("Could not draw the model: %s" % str(ex)[:200])
        finally:
            self._busy = False

    def recompose(self, *_):
        if self.photo is None:
            return
        h, w = self.photo.shape[:2]
        W = PREVIEW_W
        H = int(round(W * h / float(w)))
        ph = cv2.resize(self.photo, (W, H), interpolation=cv2.INTER_AREA)
        if self.overlay is not None and self.model_cb.isChecked() and self.overlay[0].shape[:2] == (H, W):
            er = cv2.resize(self.mask, (W, H), interpolation=cv2.INTER_LINEAR) if self.mask is not None else np.zeros((H, W), np.float32)
            out, _a = compose(ph, self.overlay[0], self.overlay[1], er, self.op.value() / 100.0)
        else:
            out = ph
        self.view.pix = np_qimage(out)
        self.view.update()

    # ---- drawing the marks over the picture
    def paint_marks(self, p, b):
        if self.photo is None:
            return
        if self.grid_cb.isChecked():
            self.draw_grid(p, b)
        show_c = self.tool == "stand"                              # the yellow corners only show while that tool is in use, so they cannot be mixed up with Match points
        if show_c and len(self.corners) >= 2:
            pts = [self.view.to_w(*c) for c in self.corners]
            p.setPen(QPen(QColor(255, 200, 70), 2))
            p.setBrush(QColor(255, 200, 70, 40) if len(pts) == 4 else Qt.BrushStyle.NoBrush)
            if len(pts) == 4:
                p.drawPolygon(QPolygonF(pts))
            else:
                p.drawPolyline(QPolygonF(pts))
        for i, pr in enumerate(self.pins):
            if pr[1] is None:
                continue
            q = self.view.to_w(*pr[1])
            p.setPen(QPen(QColor(20, 18, 12), 1))
            p.setBrush(QColor(80, 200, 255))
            if i == self.pin_sel and self.tool == "pins":
                p.setPen(QPen(QColor(255, 255, 255), 2))
                p.drawEllipse(q, 12, 12)
                p.setPen(QPen(QColor(20, 18, 12), 1))
            p.drawEllipse(q, 8, 8)
            p.setPen(QColor(20, 18, 12))
            p.drawText(QRectF(q.x() - 8, q.y() - 8, 16, 16), Qt.AlignmentFlag.AlignCenter, str(i + 1))
        for i, c in enumerate(self.corners if show_c else []):
            q = self.view.to_w(*c)
            p.setPen(QPen(QColor(20, 18, 12), 1))
            p.setBrush(QColor(255, 200, 70))
            p.drawEllipse(q, 7, 7)
            p.setPen(QColor(20, 18, 12))
            p.drawText(QRectF(q.x() - 7, q.y() - 7, 14, 14), Qt.AlignmentFlag.AlignCenter, str(i + 1))
        b = b.intersected(QRectF(self.view.rect()))                 # banner and magnifier stay on screen when the picture is zoomed
        if self.tool == "pins" and self.pin_sel is not None and self.pin_sel < len(self.pins) and self.pins[self.pin_sel][1] is not None and getattr(self.view, "pix", None) is not None:
            nx, ny = self.pins[self.pin_sel][1]                    # a magnifier on the point being placed: model and photo side by side at the pixel
            pw, ph = self.view.pix.width(), self.view.pix.height()
            half = 22
            src = QRectF(nx * pw - half, ny * ph - half, 2 * half, 2 * half)
            box = QRectF(b.right() - 190, b.top() + 50, 180, 180)
            p.setPen(QPen(QColor(232, 210, 138), 2))
            p.setBrush(QColor(0, 0, 0))
            p.drawRect(box)
            p.drawImage(box, self.view.pix, src)
            p.setPen(QPen(QColor(255, 255, 255, 200), 1))
            c0 = box.center()
            p.drawLine(QPointF(c0.x() - 14, c0.y()), QPointF(c0.x() - 4, c0.y()))
            p.drawLine(QPointF(c0.x() + 4, c0.y()), QPointF(c0.x() + 14, c0.y()))
            p.drawLine(QPointF(c0.x(), c0.y() - 14), QPointF(c0.x(), c0.y() - 4))
            p.drawLine(QPointF(c0.x(), c0.y() + 4), QPointF(c0.x(), c0.y() + 14))
        if self.tool == "pins":
            done = len([q for q in self.pins if q[1] is not None])
            waiting = bool(self.pins) and self.pins[-1][1] is None
            msg = ("Now click the SAME spot on this PHOTO (point %d)" % len(self.pins)) if waiting else ("%d of 4 pairs done. Click a spot on the PLAN (right) first" % done if done < 4 else "Drag a blue point (or arrow keys) to fine-tune. Right click removes one")
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(20, 18, 12, 220))
            p.drawRoundedRect(QRectF(b.left() + 10, b.top() + 10, 440, 30), 6, 6)
            p.setPen(QColor(255, 120, 40) if waiting else QColor(230, 215, 150))
            p.drawText(QRectF(b.left() + 20, b.top() + 10, 430, 30), Qt.AlignmentFlag.AlignVCenter, msg)
        if self.lasso:
            pts = [self.view.to_w(*c) for c in self.lasso]
            p.setPen(QPen(QColor(90, 200, 255), 2, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPolyline(QPolygonF(pts))
            for q in pts:
                p.drawEllipse(q, 3, 3)

    def draw_grid(self, p, b):
        h, w = self.photo.shape[:2]
        step = 5.0 if self.size < 60 else 10.0 if self.size < 200 else 50.0
        n = 14
        cx, cy = self.mx.value(), self.my.value()
        pen = QPen(QColor(120, 220, 160, 130), 1)
        p.setPen(pen)
        t = np.linspace(-n, n, 60) * step
        for k in range(-n, n + 1):
            for line in (np.stack([np.full_like(t, cx + k * step), cy + t, np.zeros_like(t)], 1), np.stack([cx + t, np.full_like(t, cy + k * step), np.zeros_like(t)], 1)):
                u, v, z = project(self.cam, line, w, h)
                ok = (z > 0.3) & np.isfinite(u) & np.isfinite(v) & (np.abs(u) < 1e6) & (np.abs(v) < 1e6)
                poly, prev = [], False
                for i in range(len(t)):
                    if ok[i]:
                        poly.append(QPointF(b.left() + u[i] / w * b.width(), b.top() + v[i] / h * b.height()))
                    elif poly:
                        p.drawPolyline(QPolygonF(poly))
                        poly = []
                if poly:
                    p.drawPolyline(QPolygonF(poly))

    # ---- tools
    def set_tool(self, k):
        self.tool = k
        for kk, b in self.tool_btns.items():
            b.setChecked(kk == k)
        self.view.cursor_r = (self.brush.value() / 1000.0) if k == "erase" else None
        self.plan_view.setVisible(k == "pins")
        if k == "pins":
            self.say("Click a spot on the PLAN (right), then the same spot on the PHOTO (left): the corners of the stand are good. Four pairs place the camera.")
        elif k == "hide":
            self.say("Click the part of the model to hide (the ground mesh, say).")
        if k == "stand":
            self.say("Click the four stand corners: 1 and 2 along the front, 3 and 4 along the back (width, then depth). Drag a corner to correct it.")
        elif k == "lasso":
            self.say("Click points round the house and its own ground, then double click (or Enter) to cut it out. Right click removes the last point.")
        elif k == "erase":
            self.say("Left drag hides the model under the brush, right drag brings it back.")
        elif k == "move":
            self.say("Drag the model along the ground. Wheel turns it, Shift + wheel raises it.")
        elif k == "cam":
            self.say("Drag slides the camera along the ground, wheel moves it forward or back, Shift + wheel up or down.")
        self.view.update()

    def _pix(self, nx, ny):
        h, w = self.photo.shape[:2]
        return nx * w, ny * h

    def on_press(self, nx, ny, btn, shift):
        if self.photo is None or not (0 <= nx <= 1 and 0 <= ny <= 1):
            return
        k = self.tool
        h, w = self.photo.shape[:2]
        if k == "stand":
            for i, c in enumerate(self.corners):                    # grab a corner
                q = self.view.to_w(*c)
                if (q - self.view.to_w(nx, ny)).manhattanLength() < 14:
                    self._drag = ("corner", i)
                    return
            if len(self.corners) < 4:
                self.corners.append((nx, ny))
                if len(self.corners) == 4:
                    self.solve()
                else:
                    self.say("Corner %d placed. %d to go." % (len(self.corners), 4 - len(self.corners)))
                self.view.update()
        elif k == "lasso":
            if btn == 1:
                self.lasso.append((nx, ny))
            elif self.lasso:
                self.lasso.pop()
            self.view.update()
        elif k == "pins":
            i = self.pin_near(nx, ny)
            if i is not None and btn == 2:                          # right click on a pin: take the pair away
                self.pins.pop(i)
                self.pin_sel = None
                self.after_pin_change()
            elif i is not None:                                     # grab a placed point: drag it (or use the arrow keys) until it sits exactly right
                self.pin_sel = i
                self._drag = ("pin", i)
                self.view.update()
            elif btn == 1:
                self.photo_pin(nx, ny)
        elif k == "hide":
            self.hide_click(nx, ny)
        elif k == "erase":
            self._push_history()
            self._stroke = True
            self.paint_brush(nx, ny, 1.0 if btn == 1 else 0.0)
        elif k in ("move", "cam"):
            px, py = self._pix(nx, ny)
            if k == "move":
                g = ground_hit(self.cam, px, py, w, h, self.mz.value())
                self._drag = ("move", g)
            else:
                g = ground_hit(self.cam, px, py, w, h, 0.0)
                self._drag = ("cam", g)

    def on_move(self, nx, ny, buttons):
        if self.photo is None:
            return
        h, w = self.photo.shape[:2]
        if self._drag and self._drag[0] == "pin":
            i = self._drag[1]
            if i < len(self.pins):
                self.pins[i][1] = (min(1, max(0, nx)), min(1, max(0, ny)))
                self.live_solve()
                self.view.update()
            return
        if self._drag and self._drag[0] == "corner":
            self.corners[self._drag[1]] = (min(1, max(0, nx)), min(1, max(0, ny)))
            self.view.update()
            return
        if self.tool == "erase" and self._stroke:
            self.paint_brush(nx, ny, 1.0 if (buttons & 1) else 0.0)
            return
        if self._drag and self._drag[0] in ("move", "cam") and self._drag[1] is not None and (buttons & 1):
            px, py = self._pix(nx, ny)
            if self._drag[0] == "move":
                g = ground_hit(self.cam, px, py, w, h, self.mz.value())
                if g is not None:
                    d = g - self._drag[1]
                    self.mx.blockSignals(True)
                    self.my.blockSignals(True)
                    self.mx.setValue(self.mx.value() + float(d[0]))
                    self.my.setValue(self.my.value() + float(d[1]))
                    self.mx.blockSignals(False)
                    self.my.blockSignals(False)
                    self.request_render()
            else:                                                   # the picture follows the mouse: the camera slides the other way
                g = ground_hit(self.cam, px, py, w, h, 0.0)
                if g is not None:
                    d = g - self._drag[1]
                    self.cam.x -= float(d[0])
                    self.cam.y -= float(d[1])
                    self.to_boxes()
                    self.request_render()

    def on_release(self, nx, ny, btn):
        if self._drag and self._drag[0] == "pin":
            self._drag = None
            self.live_solve(force=True)
            self.view.update()
            return
        if self._drag and self._drag[0] == "corner" and len(self.corners) == 4:
            self.solve()
        self._drag = None
        if self._stroke:
            self._stroke = False

    def on_wheel(self, nx, ny, dy, shift):
        if self.photo is None:
            return
        s = 1 if dy > 0 else -1
        if self.tool == "move":
            if shift:
                self.mz.setValue(self.mz.value() + 0.5 * s)
            else:
                self.mr.setValue((self.mr.value() + 3.0 * s + 540) % 360 - 180)
        elif self.tool == "cam" or self.tool == "stand":
            e, r, u, f = [np.array(v) for v in self.cam.basis()]
            if shift:
                self.cam.z = max(0.5, self.cam.z + s * max(0.5, self.cam.z * 0.05))
            else:
                step = max(0.5, self.cam.z * 0.08) * s
                self.cam.x += float(f[0]) * step
                self.cam.y += float(f[1]) * step
                self.cam.z = max(0.5, self.cam.z + float(f[2]) * step)
            self.to_boxes()
            self.request_render()
        elif self.tool == "erase":
            self.brush.setValue(self.brush.value() + 5 * s)
            self.view.cursor_r = self.brush.value() / 1000.0
            self.view.update()

    def on_double(self, nx, ny):
        if self.tool == "lasso":
            self.lasso_apply()                                      # the first click of the double click already placed the last point

    def keyPressEvent(self, e):
        k = e.key()
        mod = e.modifiers()
        if k == Qt.Key.Key_Z and (mod & Qt.KeyboardModifier.ControlModifier):
            self.undo()
        elif k == Qt.Key.Key_Home:
            self.view.reset_zoom()
            self.plan_view.reset_zoom()
        elif k == Qt.Key.Key_Escape:
            self.lasso = []
            self.view.update()
        elif k in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.tool == "lasso":
            self.lasso_apply()
        elif k == Qt.Key.Key_Backspace and self.tool == "lasso" and self.lasso:
            self.lasso.pop()
            self.view.update()
        elif self.tool == "pins" and self.pin_sel is not None and self.pin_sel < len(self.pins) and self.pins[self.pin_sel][1] is not None and k in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down):
            h, w = self.photo.shape[:2]
            st = 0.25 if (mod & Qt.KeyboardModifier.ShiftModifier) else 1.0                     # pixels of the photo
            dx = {Qt.Key.Key_Left: -st, Qt.Key.Key_Right: st}.get(k, 0.0)
            dy = {Qt.Key.Key_Up: -st, Qt.Key.Key_Down: st}.get(k, 0.0)
            nx, ny = self.pins[self.pin_sel][1]
            self.pins[self.pin_sel][1] = (min(1, max(0, nx + dx / w)), min(1, max(0, ny + dy / h)))
            self.live_solve(force=True)
            self.view.update()
        elif self.tool == "move" and self.photo is not None and k in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down,
                                                                      Qt.Key.Key_Q, Qt.Key.Key_E, Qt.Key.Key_PageUp, Qt.Key.Key_PageDown):
            st = 0.1 if (mod & Qt.KeyboardModifier.ShiftModifier) else (2.0 if (mod & Qt.KeyboardModifier.ControlModifier) else 0.5)
            e0, r0, u0, f0 = [np.array(v, float) for v in self.cam.basis()]
            fw = np.array([f0[0], f0[1]])
            rt = np.array([r0[0], r0[1]])
            fw = fw / (np.linalg.norm(fw) or 1.0)
            rt = rt / (np.linalg.norm(rt) or 1.0)
            if k in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down):
                d = {Qt.Key.Key_Left: -rt, Qt.Key.Key_Right: rt, Qt.Key.Key_Up: fw, Qt.Key.Key_Down: -fw}[k] * st
                self.mx.setValue(self.mx.value() + float(d[0]))      # each spin box change redraws
                self.my.setValue(self.my.value() + float(d[1]))
            elif k in (Qt.Key.Key_Q, Qt.Key.Key_E):
                self.mr.setValue((self.mr.value() + (-1 if k == Qt.Key.Key_Q else 1) * st * 2 + 540) % 360 - 180)
            else:
                self.mz.setValue(self.mz.value() + (st if k == Qt.Key.Key_PageUp else -st))
        else:
            super().keyPressEvent(e)

    # ---- graphics card
    def glr(self):
        """The running graphics card renderer, or None (not ticked, not possible)."""
        if not self.gpu_cb.isChecked():
            return None
        if self.gl is None:
            ff = gl_flag()
            try:
                if ff:
                    open(ff, "w").write(time.strftime("%H:%M:%S"))      # if the program dies inside the driver this stays, and the next start has the card off
                import glrender
                g = glrender.GLRender()
                g.start()
                self.gl = g
                log("graphics card drawing on: %s" % g.name)
            except Exception as ex:
                log("graphics card not used: %s" % ex)
                self.gl = False
                self.gpu_lab.setText("processor (%s)" % str(ex)[:60])
                try:
                    if ff and os.path.exists(ff):
                        os.remove(ff)
                except Exception:
                    pass
        return self.gl if (self.gl and self.gl.ok) else None

    def gl_proved(self):
        """After the first picture came back from the card: it works, the safety flag goes."""
        try:
            ff = gl_flag()
            if ff and os.path.exists(ff):
                os.remove(ff)
        except Exception:
            pass
        g = self.gl
        if not self.gpu_cb.isChecked():
            self.gpu_lab.setText("processor")
        elif g and g.ok:
            self.gpu_lab.setText("on: %s, %.0f ms" % ((g.name or "graphics card").strip("b'\" ")[:28], g.ms))
        else:
            self.gpu_lab.setText("processor" + ((" (%s)" % g.err[:50]) if g and g.err else ""))

    def gpu_toggled(self, on):
        if on:
            self.gl = None
        self.gpu_lab.setText("")
        self.request_render()
        self.build_plan()

    # ---- the plan and the match points
    def build_plan(self):
        """A view from straight above of the whole model (ground included), north up, to click points on."""
        if self.soup is None:
            return
        try:
            S = 760
            V = self.shifted[0]
            used = V[np.unique(self.shifted[1])]
            mn, mx = used.min(axis=0), used.max(axis=0)
            ext = float(max(mx[0] - mn[0], mx[1] - mn[1], 1.0)) * 1.12
            fov = 30.0
            cam = PCam(float((mn[0] + mx[0]) / 2.0), float((mn[1] + mx[1]) / 2.0), float(mx[2]) + ext / 2.0 / math.tan(math.radians(fov / 2.0)), 0.0, -90.0, 0.0, fov)
            with _RENDER_LOCK:
                rgb, cov, zb = render_model(self.shifted, cam, S, S, self.unlit, gl=self.glr())
            rgb = np.where(cov[:, :, None] > 0.5, rgb, np.array([30, 30, 28], np.uint8))
            self.plan = dict(cam=cam, zb=zb, S=S)
            self.plan_view.pix = np_qimage(rgb.astype(np.uint8))
            self.plan_view.update()
        except Exception as ex:
            log("plan failed: %r" % ex)
            self.plan = None

    def on_plan_press(self, nx, ny, btn, shift):
        if self.tool != "pins" or self.plan is None or not (0 <= nx <= 1 and 0 <= ny <= 1):
            return
        S = self.plan["S"]
        px, py = min(S - 1, int(nx * S)), min(S - 1, int(ny * S))
        zc = float(self.plan["zb"][py, px])
        if not math.isfinite(zc):
            self.say("Nothing of the model there. Click on the ground or the building.")
            return
        e, d = ray(self.plan["cam"], px, py, S, S)
        f = np.array(self.plan["cam"].basis()[3])
        P = e + d * (zc / float(d @ f))
        j = self.plan_pin_near(nx, ny)
        if j is not None:
            if btn == 2:
                self.pins.pop(j)
                self.pin_sel = None
                self.after_pin_change()
            else:
                self.pin_sel = j
                self._plan_drag = j
                self.plan_view.update()
                self.view.update()
            return
        if self.pins and self.pins[-1][1] is None:
            self.pins[-1][0] = P                                   # not paired yet: the new point replaces it
        else:
            self.pins.append([P, None])
        self.say("Point %d on the plan. Now click the SAME spot on the photo." % len(self.pins))
        self.plan_view.update()
        self.view.update()

    # ---- placed points: drag, nudge, delete
    def pin_near(self, nx, ny, r=14):
        q0 = self.view.to_w(nx, ny)
        best = None
        for i, q in enumerate(self.pins):
            if q[1] is None:
                continue
            d = (self.view.to_w(*q[1]) - q0).manhattanLength()
            if d < r and (best is None or d < best[0]):
                best = (d, i)
        return best[1] if best else None

    def live_solve(self, force=False):
        """While a point is dragged the camera follows (about 8 times a second); on release it is worked out once more."""
        done = [q for q in self.pins if q[1] is not None]
        if len(done) < 4:
            return
        now = time.time()
        if not force and now - getattr(self, "_ls_t", 0.0) < 0.12:
            return
        self._ls_t = now
        self.solve_pairs(quiet=not force)

    def after_pin_change(self):
        self.plan_view.update()
        self.view.update()
        if len([q for q in self.pins if q[1] is not None]) >= 4:
            self.solve_pairs()

    def plan_point(self, nx, ny):
        if self.plan is None or not (0 <= nx <= 1 and 0 <= ny <= 1):
            return None
        S = self.plan["S"]
        px, py = min(S - 1, int(nx * S)), min(S - 1, int(ny * S))
        zc = float(self.plan["zb"][py, px])
        if not math.isfinite(zc):
            return None
        e, d = ray(self.plan["cam"], px, py, S, S)
        f = np.array(self.plan["cam"].basis()[3])
        return e + d * (zc / float(d @ f))

    def plan_pin_near(self, nx, ny, r=14):
        if self.plan is None:
            return None
        q0 = self.plan_view.to_w(nx, ny)
        best = None
        S = self.plan["S"]
        for i, q in enumerate(self.pins):
            u, v, z = project(self.plan["cam"], np.array([q[0]]), S, S)
            d = (self.plan_view.to_w(u[0] / S, v[0] / S) - q0).manhattanLength()
            if d < r and (best is None or d < best[0]):
                best = (d, i)
        return best[1] if best else None

    def on_plan_move(self, nx, ny, buttons):
        j = getattr(self, "_plan_drag", None)
        if j is None or j >= len(self.pins) or not (buttons & 1):
            return
        P = self.plan_point(nx, ny)
        if P is not None:
            self.pins[j][0] = P
            self.live_solve()
            self.plan_view.update()
            self.view.update()

    def on_plan_release(self, nx, ny, btn):
        if getattr(self, "_plan_drag", None) is not None:
            self._plan_drag = None
            self.live_solve(force=True)

    def photo_pin(self, nx, ny):
        if not self.pins or self.pins[-1][1] is not None:
            self.say("First click a spot on the PLAN (right), then the same spot on the photo.")
            return
        self.pins[-1][1] = (nx, ny)
        done = [q for q in self.pins if q[1] is not None]
        if len(done) >= 4:
            self.solve_pairs()
        else:
            self.say("Pair %d done. %d more pair(s) needed (4 in all, spread out, not in one line)." % (len(done), 4 - len(done)))
        self.plan_view.update()
        self.view.update()

    def solve_pairs(self, quiet=False):
        done = [q for q in self.pins if q[1] is not None]
        h, w = self.photo.shape[:2]
        try:
            cam, err = solve_pins([q[0] for q in done], [(q[1][0] * w, q[1][1] * h) for q in done], w, h, None if self.lens_cb.isChecked() else self.cf.value())
        except Exception as ex:
            self.say(str(ex)[:300])
            return
        self.cam = cam
        for sp, v in ((self.mx, 0.0), (self.my, 0.0), (self.mz, 0.0), (self.mr, 0.0), (self.ms, 1.0)):   # the model sits exactly where it is in its own file
            sp.blockSignals(True)
            sp.setValue(v)
            sp.blockSignals(False)
        self.to_boxes()
        if quiet:
            self.request_render()
            return
        self.say("Camera worked out from %d pairs: lens %.0f degrees, %.0f m high, fit %.1f px (under about 5 is good). Add pairs to improve it; then Hide the ground mesh." % (len(done), cam.fov, cam.z, err))
        self.request_render()

    def undo_pin(self):
        if self.pins:
            q = self.pins[-1]
            if q[1] is not None:
                q[1] = None
            else:
                self.pins.pop()
            self.plan_view.update()
            self.view.update()

    def clear_pins(self):
        self.pins = []
        self.plan_view.update()
        self.view.update()

    def paint_plan(self, p, b):
        for i, q in enumerate(self.pins):
            if self.plan is None:
                break
            u, v, z = project(self.plan["cam"], np.array([q[0]]), self.plan["S"], self.plan["S"])
            pt = QPointF(b.left() + u[0] / self.plan["S"] * b.width(), b.top() + v[0] / self.plan["S"] * b.height())
            p.setPen(QPen(QColor(20, 18, 12), 1))
            p.setBrush(QColor(255, 140, 40) if q[1] is None else QColor(255, 200, 70))
            p.drawEllipse(pt, 8, 8)
            p.setPen(QColor(20, 18, 12))
            p.drawText(QRectF(pt.x() - 8, pt.y() - 8, 16, 16), Qt.AlignmentFlag.AlignCenter, str(i + 1))

    # ---- hiding parts of the model
    def hide_ground(self):
        if self.face_comp is None or self.soup is None:
            self.say("Open the model first.")
            return
        V, F, _C = self.soup
        comp = self.face_comp
        order = np.argsort(comp, kind="stable")
        cs = comp[order]
        starts = np.flatnonzero(np.r_[True, cs[1:] != cs[:-1]])
        ids = cs[starts]
        fx = V[F][:, :, 0]
        fy = V[F][:, :, 1]
        def span(a, fn):
            return fn.reduceat(a[order], starts)
        w_ = span(fx.max(1), np.maximum) - span(fx.min(1), np.minimum)
        d_ = span(fy.max(1), np.maximum) - span(fy.min(1), np.minimum)
        k = int(np.argmax(w_ * d_))
        self.hidden.add(int(ids[k]))
        n = int(np.sum(comp == ids[k]))
        self.say("Hid the ground mesh (%d triangles, %.0f x %.0f m). If a building went with it, press Show all parts and use Hide a part instead." % (n, w_[k], d_[k]))
        self.request_render()

    def show_all(self):
        self.hidden = set()
        self.say("All parts are showing.")
        self.request_render()

    def hide_click(self, nx, ny):
        o = self.overlay
        if o is None or len(o) < 3:
            return
        zb = o[2]
        H, W = zb.shape
        px, py = min(W - 1, int(nx * W)), min(H - 1, int(ny * H))
        zc = float(zb[py, px])
        if not math.isfinite(zc) or self.face_comp is None:
            self.say("No part of the model there.")
            return
        e, d = ray(self.cam, px, py, W, H)
        f = np.array(self.cam.basis()[3])
        P = e + d * (zc / float(d @ f))
        q, F, _C = self.placed_soup(full=True)
        cen = q[F].mean(axis=1)
        vis = ~np.isin(self.face_comp, np.array(sorted(self.hidden), np.int32)) if self.hidden else np.ones(len(F), bool)
        dist = np.linalg.norm(cen - P.astype(np.float32), axis=1)
        dist[~vis] = np.inf
        i = int(np.argmin(dist))
        self.hidden.add(int(self.face_comp[i]))
        self.say("Part hidden. Show all parts brings everything back.")
        self.request_render()

    # ---- stand -> camera
    def clear_corners(self):
        self.corners = []
        self.view.update()

    def solve(self):
        if self.photo is None or len(self.corners) != 4:
            self.say("Place the four stand corners first.")
            return
        h, w = self.photo.shape[:2]
        pts = [(c[0] * w, c[1] * h) for c in self.corners]
        try:
            cam, err = solve_stand(pts, self.sw.value(), self.sd.value(), w, h, None if self.lens_cb.isChecked() else self.cf.value())
        except Exception as ex:
            self.say(str(ex)[:300])
            return
        self.cam = cam
        self.to_boxes()
        if self.soup is not None:                                    # the model goes to the middle of the stand
            for s, v in ((self.mx, self.sw.value() / 2.0), (self.my, self.sd.value() / 2.0)):
                s.blockSignals(True)
                s.setValue(v)
                s.blockSignals(False)
        self.say("Camera worked out: %.0f m high, lens %.0f degrees (corner fit %.1f px). Slide the model with the mouse, turn it with the wheel." % (cam.z, cam.fov, err))
        self.request_render()

    # ---- cutting
    def _push_history(self):
        if self.mask is not None:
            self.history.append(self.mask.copy())
            self.history = self.history[-15:]

    def undo(self):
        if self.history:
            self.mask = self.history.pop()
            self.recompose()

    def reset_mask(self):
        if self.mask is not None:
            self._push_history()
            self.mask[:] = 0
            self.recompose()

    def paint_brush(self, nx, ny, val):
        if self.mask is None:
            return
        mh, mw = self.mask.shape
        r = max(1, int(self.brush.value() / 1000.0 * mw))
        cv2.circle(self.mask, (int(nx * mw), int(ny * mh)), r, float(val), -1, cv2.LINE_AA)
        self.recompose()

    def _poly_mask(self, pts):
        mh, mw = self.mask.shape
        m = np.zeros((mh, mw), np.uint8)
        cv2.fillPoly(m, [np.array([(int(x * mw), int(y * mh)) for x, y in pts], np.int32)], 255, cv2.LINE_AA)
        return m.astype(np.float32) / 255.0

    def lasso_cut(self, inside):
        if len(self.lasso) < 3 or self.mask is None:
            self.say("Draw an area with the Lasso first (at least three points).")
            return
        self._push_history()
        m = self._poly_mask(self.lasso)
        self.mask = np.maximum(self.mask, m if inside else 1.0 - m)
        self.lasso = []
        self.recompose()

    def lasso_apply(self):
        if len(self.lasso) < 3:
            self.say("Click at least three points round the house first.")
            return
        keep = self.lasso_mode.currentIndex() == 0
        self.lasso_cut(not keep)
        self.say("Cut done. Ctrl+Z undoes it." if keep else "Hidden. Ctrl+Z undoes it.")

    def lasso_drop(self):
        self.lasso = []
        self.view.update()

    def keep_inside_stand(self):
        if len(self.corners) != 4 or self.mask is None:
            self.say("Place the four stand corners first.")
            return
        self._push_history()
        self.mask = np.maximum(self.mask, 1.0 - self._poly_mask(self.corners))
        self.recompose()

    # ---- save
    def save(self, send, blend=False):
        if self.photo is None or self.soup is None:
            self.say("Open the photo and the model first.")
            return
        h, w = self.photo.shape[:2]
        W = min(w, 3200)
        H = int(round(W * h / float(w)))
        self.say("Drawing the final picture at %d x %d..." % (W, H))
        self.save_btn.setEnabled(False)
        self.send_btn.setEnabled(False)
        self.blend_btn.setEnabled(False)
        cam = self.cam.copy()
        soup = self.placed_soup()
        photo, mask, op, unlit = self.photo, self.mask.copy(), self.op.value() / 100.0, self.unlit
        place = self.place()
        corners = list(self.corners)

        QApplication.processEvents()
        try:
            log("saving at %dx%d" % (W, H))
            model, cov, _zb = render_model(soup, cam, W, H, unlit, ss=2 if W <= 1800 else 1, gl=self.glr())
            ph = cv2.resize(photo, (W, H), interpolation=cv2.INTER_AREA if w > W else cv2.INTER_CUBIC)
            er = np.clip(cv2.GaussianBlur(cv2.resize(mask, (W, H), interpolation=cv2.INTER_CUBIC), (0, 0), 1.0), 0, 1)
            out, a = compose(ph, model, cov, er, op)
            import mot_studio_render as M
            os.makedirs(M.OUT_DIR, exist_ok=True)
            stamp = time.strftime("%Y%m%d_%H%M%S")
            base = os.path.join(M.OUT_DIR, "photomatch_%s" % stamp)
            cv2.imwrite(base + ".png", cv2.cvtColor(out, cv2.COLOR_RGB2BGR))
            rgba = np.dstack([cv2.cvtColor(model, cv2.COLOR_RGB2BGR), (a * 255).astype(np.uint8)])
            cv2.imwrite(base + "_model.png", rgba)
            cv2.imwrite(base + "_house.png", (np.clip(cov * (1.0 - er), 0, 1) * 255).astype(np.uint8))
            with open(base + ".json", "w") as jf:
                json.dump(dict(photo=self.photo_path, model=self.model_name, camera=[cam.x, cam.y, cam.z, cam.heading, cam.pitch, cam.roll, cam.fov], model_place=list(place),
                               stand=dict(width=self.sw.value(), depth=self.sd.value(), corners=corners)), jf)
            self.saved.emit((base + ".png", send, None, blend))
        except Exception as ex:
            log("save failed: %r" % ex)
            self.saved.emit(("", send, str(ex), blend))

    saved = Signal(object)

    def _saved(self, res):
        path, send, err, blend = res
        self.save_btn.setEnabled(True)
        self.send_btn.setEnabled(True)
        self.blend_btn.setEnabled(True)
        if err:
            self.say("Could not save: %s" % err[:300])
            return
        self.say("Saved in Pictures > MOT Studio Render: %s (and %s with a see-through background)." % (os.path.basename(path), os.path.basename(path)[:-4] + "_model.png"))
        if send:
            try:
                n = self.c.add_image(path, self.c._view_center())
                if blend and n is not None:
                    self.make_blend_card(n, path)
            except Exception as ex:
                self.say("Saved, but could not add it to the canvas: %s" % str(ex)[:200])

    def make_blend_card(self, img_node, path):
        """An Image Generator card, the picture connected, the prompt written, the model a Seedream one if there is one; it keeps the original photo round the house."""
        from PySide6.QtCore import QPointF
        g = self.c.add_gen(img_node.pos() + QPointF(img_node.w + 90, 0))
        if g is None:
            return
        g.prompt.setPlainText(BLEND_PROMPT)
        names = [g.model.itemText(i) for i in range(g.model.count())]
        pick = [n for n in names if "seedream" in n.lower() and "cloud" in n.lower()] or [n for n in names if "seedream" in n.lower()]
        if pick:
            g.model.setCurrentIndex(names.index(pick[0]))
        self.c.connect_nodes(img_node, g)
        g.pm_back = dict(photo=self.photo_path, mask=path[:-4] + "_house.png")
        self.c.touch()
        self.say("Done. On the canvas: your picture and an Image Generator card ready to go. Press Generate there (one request).")


def render_model(soup, cam, W, H, unlit=False, ss=1, gl=None):
    """(model picture RGB uint8 H x W x 3, coverage float H x W 0..1, depth float32 H x W: metres along the line of sight, inf where the model has no surface).
    gl: a running GLRender draws it on the graphics card; if that fails the processor does it."""
    if gl is not None and gl.ok:
        try:
            rgb, zb = gl.render(soup, cam, W, H, unlit)
            return rgb, np.isfinite(zb).astype(np.float32), zb
        except Exception as ex:
            gl.ok = False
            gl.err = str(ex)[:200]
            log("graphics card drawing failed, the processor takes over: %s" % ex)
    img = Z.render(soup, cam, W, H, ss=ss, lit=not unlit)
    rgb = qimage_rgb(img)
    Z.render(soup, cam, W, H, mode="depth")
    zb = Z.LAST_Z[0].copy()
    cov = np.isfinite(zb).astype(np.float32)
    if cov.shape != rgb.shape[:2]:
        cov = cv2.resize(cov, (rgb.shape[1], rgb.shape[0]), interpolation=cv2.INTER_LINEAR)
    return rgb, cov, zb


BLEND_PROMPT = ("PICTURE 1 is a real aerial photograph of a site with a new house and its landscaped platform placed on it as a flat-coloured CAD render. Make ONE photorealistic photograph of this same view. "
                "Re-render ONLY the house and its platform so they look photographed and part of this scene. Keep the house exactly as it is: its shape, size, position, roof, walls, windows, balconies and the way it sits on the land. Keep the camera and everything else exactly where it is. "
                "Turn the flat colours into real materials: flat green into real grass, planting and soil, flat red into real brick paving, grey into real plaster, steel, glass and roof sheeting. "
                "Light it with the same low warm sun, haze and colour as the rest of the photograph, with soft natural shadows falling on the platform and on the bush round it. "
                "Blend the edges of the platform into the surrounding bush and earth with a natural cut, fill and embankment. Remove any outline or mark drawn on the ground. Everything outside the house and its platform must stay identical. Do not add anything else.")


def paste_back(result_path, pb):
    """The AI's picture with the original photo kept everywhere except round the house (its shape grown a little, so its shadows and the ground it touches are allowed to change). Saved next to the result; returns its path."""
    photo = cv2.imread(pb["photo"], cv2.IMREAD_COLOR)
    house = cv2.imread(pb["mask"], cv2.IMREAD_GRAYSCALE)
    res = cv2.imread(result_path, cv2.IMREAD_COLOR)
    if photo is None or house is None or res is None:
        return None
    h, w = res.shape[:2]
    ph = cv2.resize(photo, (w, h), interpolation=cv2.INTER_AREA if photo.shape[1] > w else cv2.INTER_CUBIC)
    m = cv2.resize(house, (w, h), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
    r = max(3, int(0.03 * w))
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
    m = cv2.dilate((m > 0.2).astype(np.uint8) * 255, k).astype(np.float32) / 255.0
    m = cv2.GaussianBlur(m, (0, 0), max(2.0, r * 0.45))[:, :, None]
    out = np.clip(res.astype(np.float32) * m + ph.astype(np.float32) * (1 - m), 0, 255).astype(np.uint8)
    fp = os.path.splitext(result_path)[0] + "_keep.png"
    cv2.imwrite(fp, out)
    return fp


def open_dialog(c):
    d = getattr(c, "_photo_match", None)
    if d is None:
        c._pm_crash = watch_crashes()
    if d is None or not d.isVisible():
        d = PhotoMatch(c)
        c._photo_match = d
    d.show()
    d.raise_()
    return d
