"""Graphics card drawing for Photo match: the model is drawn on the card (OpenGL 3.3, off screen) from any PCam (position, heading, pitch, roll, lens) and handed back as a picture
and a depth map (metres along the line of sight, inf where nothing is), the same two things the processor renderer (zbuf.render) gives. Whole models stay on the card; only the camera changes.
Anything that goes wrong raises an error, and the caller carries on with the processor."""
import math
import os
import time

import numpy as np
from PySide6.QtCore import QObject
from PySide6.QtGui import (QImage, QMatrix4x4, QOffscreenSurface, QOpenGLContext, QOpenGLFunctions, QSurfaceFormat, QVector3D)
from PySide6.QtOpenGL import (QOpenGLBuffer, QOpenGLFramebufferObject, QOpenGLFramebufferObjectFormat, QOpenGLShader, QOpenGLShaderProgram, QOpenGLVertexArrayObject)

import zbuf as Z

_VS = """#version 330 core
layout(location=0) in vec3 pos;
layout(location=1) in vec4 col;
uniform mat4 mvp;
out vec3 wp;
out vec4 vc;
out float vz;
void main(){ wp = pos; vc = col; gl_Position = mvp * vec4(pos, 1.0); vz = gl_Position.w; }
"""
_FS = """#version 330 core
in vec3 wp;
in vec4 vc;
in float vz;
uniform vec3 sun;
uniform float lit;
out vec4 o;
void main(){
    vec3 n = normalize(cross(dFdx(wp), dFdy(wp)));
    float lam = abs(dot(n, sun));
    float sh = mix(1.0, 0.78 + 0.22 * lam, lit);
    o = vec4(clamp(vc.rgb * sh, 0.0, 1.0), vc.a);
}
"""
_FS_Z = """#version 330 core
in float vz;
uniform float far;
out vec4 o;
void main(){
    float v = clamp(vz / far, 0.0, 0.99999);
    vec3 e = fract(v * vec3(1.0, 255.0, 65025.0));
    e -= e.yzz * vec3(1.0 / 255.0, 1.0 / 255.0, 0.0);
    o = vec4(e, 1.0);
}
"""


class _Batch:
    def __init__(self, parent):
        self.vao = QOpenGLVertexArrayObject(parent)
        self.vao.create()
        self.vbo = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
        self.vbo.create()
        self.cbo = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
        self.cbo.create()
        self.count = 0

    def fill(self, prog, pos, col):
        self.count = 0
        if not len(pos):
            return
        self.vao.bind()
        self.vbo.bind()
        self.vbo.allocate(pos.tobytes(), pos.nbytes)
        prog.enableAttributeArray(0)
        prog.setAttributeBuffer(0, 0x1406, 0, 3, 12)                      # GL_FLOAT
        self.cbo.bind()
        self.cbo.allocate(col.tobytes(), col.nbytes)
        prog.enableAttributeArray(1)
        prog.setAttributeBuffer(1, 0x1401, 0, 4, 4)                       # GL_UNSIGNED_BYTE, read as 0..1
        self.cbo.release()
        self.vao.release()
        self.count = int(len(pos))


def _rgba(img):
    img = img.convertToFormat(QImage.Format.Format_RGBA8888)
    w, h = img.width(), img.height()
    buf = np.frombuffer(img.constBits(), np.uint8).reshape(h, img.bytesPerLine())[:, :w * 4]
    return buf.reshape(h, w, 4).copy()                                    # a real copy: the image's memory is freed when it goes


class GLRender(QObject):
    def __init__(self):
        super().__init__()
        self.ok = False
        self.err = ""
        self.ctx = None
        self.surf = None
        self._soup = None
        self.solid = self.glass = None
        self.size = (0, 0)
        self.ctr = (0.0, 0.0, 0.0)
        self.rad = 10.0
        self.name = ""
        self.ms = 0.0

    def start(self):
        """Makes the context and the shaders. Raises if the card cannot do it."""
        fmt = QSurfaceFormat()
        fmt.setVersion(3, 3)
        fmt.setProfile(QSurfaceFormat.OpenGLContextProfile.CoreProfile)
        fmt.setDepthBufferSize(24)
        self.surf = QOffscreenSurface()
        self.surf.setFormat(fmt)
        self.surf.create()
        self.ctx = QOpenGLContext()
        self.ctx.setFormat(fmt)
        if not self.ctx.create():
            raise RuntimeError("no OpenGL 3.3 on this card")
        if not self.ctx.makeCurrent(self.surf):
            raise RuntimeError("OpenGL could not start")
        try:
            self.f = QOpenGLFunctions(self.ctx)
            self.f.initializeOpenGLFunctions()
            self.p_col = self._program(_VS, _FS)
            self.p_z = self._program(_VS, _FS_Z)
            self.solid, self.glass = _Batch(self), _Batch(self)
            try:
                self.name = str(self.f.glGetString(0x1F01))
            except Exception:
                self.name = ""
        finally:
            self.ctx.doneCurrent()
        self.ok = True

    def _program(self, vs, fs):
        p = QOpenGLShaderProgram(self)
        ok = p.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, vs) and p.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, fs) and p.link()
        if not ok:
            raise RuntimeError(p.log())
        return p

    def _upload(self, soup):
        V_, F_, C_ = np.asarray(soup[0]), np.asarray(soup[1]), np.asarray(soup[2])
        self.solid.count = self.glass.count = 0
        if not len(F_):
            return
        used = V_[np.unique(F_)]
        lo, hi = used.min(axis=0), used.max(axis=0)
        self.ctr = tuple(float(x) for x in (lo + hi) / 2.0)
        self.rad = float(np.linalg.norm(hi - lo)) / 2.0 + 1.0
        C_ = np.clip(C_, 0, 255).astype(np.uint8)
        if C_.ndim == 2 and C_.shape[1] == 3:
            C_ = np.concatenate([C_, np.full((len(C_), 1), 255, np.uint8)], axis=1)
        see = C_[:, 3] < 250
        for batch, m in ((self.solid, ~see), (self.glass, see)):
            if not m.any():
                batch.count = 0
                continue
            pos = np.ascontiguousarray(V_[F_[m]].reshape(-1, 3), dtype=np.float32)       # three corners per triangle
            col = np.ascontiguousarray(np.repeat(C_[m], 3, axis=0))
            batch.fill(self.p_col, pos, col)

    @staticmethod
    def _matrix(cam, aspect, near, far):
        e, r, u, f = cam.basis()
        fx = 1.0 / math.tan(math.radians(cam.fov) / 2.0)
        fy = fx * aspect
        d = lambda v: -(v[0] * e[0] + v[1] * e[1] + v[2] * e[2])
        A, B = (far + near) / (near - far), 2.0 * far * near / (near - far)
        rows = [[fx * r[0], fx * r[1], fx * r[2], fx * d(r)],
                [fy * u[0], fy * u[1], fy * u[2], fy * d(u)],
                [-A * f[0], -A * f[1], -A * f[2], -A * d(f) + B],
                [f[0], f[1], f[2], d(f)]]
        return QMatrix4x4(*[float(x) for row in rows for x in row])

    def render(self, soup, cam, W, H, unlit=False):
        """(picture RGB uint8 H x W x 3, depth float32 H x W with inf where the model has no surface)."""
        if not self.ok:
            raise RuntimeError("graphics card drawing is not running")
        if not self.ctx.makeCurrent(self.surf):
            raise RuntimeError("OpenGL could not be made current")
        t0 = time.time()
        try:
            f = self.f
            if soup is not self._soup:
                self._upload(soup)
                self._soup = soup
            if not (self.solid.count + self.glass.count):
                return np.full((H, W, 3), Z.SKY, np.uint8), np.full((H, W), np.inf, np.float32)
            ex, ey, ez = cam.x, cam.y, cam.z
            dc = math.sqrt((ex - self.ctr[0]) ** 2 + (ey - self.ctr[1]) ** 2 + (ez - self.ctr[2]) ** 2)
            near = max(0.05, (dc - self.rad) * 0.5)
            far = dc + self.rad * 1.3 + 10.0
            mvp = self._matrix(cam, W / float(H), near, far)
            # 1. the picture: solid, then glass over it (4x smoothing)
            fm = QOpenGLFramebufferObjectFormat()
            fm.setAttachment(QOpenGLFramebufferObject.Attachment.Depth)
            fm.setSamples(4)
            fms = QOpenGLFramebufferObject(W, H, fm)
            fc = QOpenGLFramebufferObject(W, H, QOpenGLFramebufferObjectFormat())
            fms.bind()
            f.glViewport(0, 0, W, H)
            f.glClearColor(Z.SKY[0] / 255.0, Z.SKY[1] / 255.0, Z.SKY[2] / 255.0, 1.0)
            f.glClear(0x4000 | 0x100)
            f.glEnable(0xB71)                                                  # depth test
            f.glDepthFunc(0x201)
            P_ = self.p_col
            P_.bind()
            P_.setUniformValue(P_.uniformLocation("mvp"), mvp)
            f.glUniform3f(P_.uniformLocation("sun"), float(Z.SUN[0]), float(Z.SUN[1]), float(Z.SUN[2]))
            f.glUniform1f(P_.uniformLocation("lit"), 0.0 if unlit else 1.0)
            self._draw(self.solid)
            if self.glass.count:
                f.glEnable(0xBE2)
                f.glBlendFunc(0x302, 0x303)
                f.glDepthMask(0)
                self._draw(self.glass)
                f.glDepthMask(1)
                f.glDisable(0xBE2)
            P_.release()
            f.glDisable(0xB71)
            fms.release()
            QOpenGLFramebufferObject.blitFramebuffer(fc, fms)
            rgb = _rgba(fc.toImage())[:, :, :3]
            # 2. the distance of every solid pixel, packed into the three colour bytes (no smoothing, so no mixed values)
            fz = QOpenGLFramebufferObject(W, H, fm2 := QOpenGLFramebufferObjectFormat())
            fm2.setAttachment(QOpenGLFramebufferObject.Attachment.Depth)
            fz = QOpenGLFramebufferObject(W, H, fm2)
            fz.bind()
            f.glViewport(0, 0, W, H)
            f.glClearColor(1.0, 1.0, 1.0, 1.0)
            f.glClear(0x4000 | 0x100)
            f.glEnable(0xB71)
            f.glDepthFunc(0x201)
            Z_ = self.p_z
            Z_.bind()
            Z_.setUniformValue(Z_.uniformLocation("mvp"), mvp)
            f.glUniform1f(Z_.uniformLocation("far"), float(far))
            self._draw(self.solid)
            Z_.release()
            f.glDisable(0xB71)
            fz.release()
            e = _rgba(fz.toImage()).astype(np.float64)
            v = e[:, :, 0] / 255.0 + e[:, :, 1] / 65025.0 + e[:, :, 2] / 16581375.0
            zb = np.where(v >= 0.99998, np.inf, v * far).astype(np.float32)
            self.ms = (time.time() - t0) * 1000.0
            return np.ascontiguousarray(rgb), zb
        finally:
            self.ctx.doneCurrent()

    def _draw(self, b):
        if b is not None and b.count:
            b.vao.bind()
            self.f.glDrawArrays(0x4, 0, b.count)
            b.vao.release()
