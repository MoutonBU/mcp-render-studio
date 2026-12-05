"""Graphics-card view for the Site viewer: the same scene as the software view, drawn by OpenGL (depth buffer, textures, smooth edges).
Only imported when the person ticks "Use the graphics card"; any failure makes the viewer fall back to the software view."""
import array
import math

from PySide6.QtGui import QImage, QMatrix4x4, QPainter, QSurfaceFormat, QVector2D, QVector3D
from PySide6.QtOpenGL import (QOpenGLBuffer, QOpenGLFramebufferObject, QOpenGLFramebufferObjectFormat, QOpenGLShader, QOpenGLShaderProgram, QOpenGLTexture)
from PySide6.QtOpenGLWidgets import QOpenGLWidget

import viewer3d as V

GL_TRIANGLES, GL_TRIANGLE_STRIP, GL_FLOAT = 0x0004, 0x0005, 0x1406
GL_DEPTH_TEST, GL_POLYGON_OFFSET_FILL, GL_CULL_FACE, GL_BLEND = 0x0B71, 0x8037, 0x0B44, 0x0BE2
GL_COLOR_BUFFER_BIT, GL_DEPTH_BUFFER_BIT, GL_LEQUAL = 0x4000, 0x0100, 0x0203

VERT = """
attribute vec3 aPos; attribute vec3 aNrm; attribute vec3 aCol; attribute vec2 aUv;
uniform mat4 uMvp; uniform vec2 uRot; uniform vec3 uSun; uniform vec2 uLight; uniform vec2 uZ;
varying vec3 vCol; varying vec2 vUv; varying float vSh; varying float vWz;
void main() {
  vec3 n = vec3(uRot.x * aNrm.x - uRot.y * aNrm.y, uRot.y * aNrm.x + uRot.x * aNrm.y, aNrm.z);
  vSh = uLight.x + uLight.y * abs(dot(n, uSun));
  vCol = aCol; vUv = aUv; vWz = aPos.z * uZ.x + uZ.y;
  gl_Position = uMvp * vec4(aPos, 1.0);
}
"""
FRAG = """
#ifdef GL_ES
precision mediump float;
#endif
uniform sampler2D uTex; uniform float uUseTex; uniform float uClipZ;
varying vec3 vCol; varying vec2 vUv; varying float vSh; varying float vWz;
void main() {
  if (vWz < uClipZ) discard;
  vec3 c = vCol;
  if (uUseTex > 0.5) c = texture2D(uTex, vUv).rgb;
  gl_FragColor = vec4(min(c * vSh, vec3(1.0)), 1.0);
}
"""
BG_VERT = """
attribute vec2 aPos; attribute vec2 aUv; varying vec2 vUv;
void main() { vUv = aUv; gl_Position = vec4(aPos, 0.0, 1.0); }
"""
BG_FRAG = """
#ifdef GL_ES
precision mediump float;
#endif
uniform sampler2D uTex; varying vec2 vUv;
void main() { gl_FragColor = vec4(texture2D(uTex, vUv).rgb, 1.0); }
"""
FLOATS = 11                                         # position 3, normal 3, colour 3, texture 2
SUN = (0.45, -0.35, 0.82)


def _program(vs, fs):
    p = QOpenGLShaderProgram()
    if not p.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Vertex, vs):
        raise RuntimeError("vertex shader: " + p.log())
    if not p.addShaderFromSourceCode(QOpenGLShader.ShaderTypeBit.Fragment, fs):
        raise RuntimeError("fragment shader: " + p.log())
    if not p.link():
        raise RuntimeError("shader link: " + p.log())
    return p


def _pow2(n):
    k = 1
    while k * 2 <= n:
        k *= 2
    return k


class Scene:
    """Owns the GL programs and the uploaded meshes / textures. All calls need a current GL context."""

    def __init__(self, funcs):
        self.f = funcs
        self.prog = _program(VERT, FRAG)
        self.bgp = _program(BG_VERT, BG_FRAG)
        self.cache = {}                             # (id(mesh), tint) -> (mesh, [(texture index, buffer, vertex count)])
        self.tex = {}                               # id(QImage) -> (QImage, QOpenGLTexture)
        quad = array.array("f", [-1, -1, 0, 0, 1, -1, 1, 0, -1, 1, 0, 1, 1, 1, 1, 1]).tobytes()
        self.quad = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
        self.quad.create()
        self.quad.bind()
        self.quad.allocate(quad, len(quad))
        self.quad.release()

    # ---- uploading
    def _texture(self, img):
        e = self.tex.get(id(img))
        if e is None:
            im = img.convertToFormat(QImage.Format.Format_RGBA8888)
            w, h = _pow2(im.width()), _pow2(im.height())
            if (w, h) != (im.width(), im.height()):
                im = im.scaled(w, h)
            t = QOpenGLTexture(im.mirrored())
            t.setMinMagFilters(QOpenGLTexture.Filter.LinearMipMapLinear, QOpenGLTexture.Filter.Linear)
            t.setWrapMode(QOpenGLTexture.WrapMode.Repeat)
            e = self.tex[id(img)] = (img, t)
        return e[1]

    def _batches(self, mesh, tint):
        key = (id(mesh), tint)
        e = self.cache.get(key)
        if e is not None:
            return e[1]
        v, fa, col = mesh.v, mesh.f, mesh.c
        uvs, txs = mesh.uv, mesh.tx
        groups = {}
        for k, t in enumerate(fa):
            a, b, c = v[t[0]], v[t[1]], v[t[2]]
            ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
            wx, wy, wz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
            nx, ny, nz = uy * wz - uz * wy, uz * wx - ux * wz, ux * wy - uy * wx
            ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            nx, ny, nz = nx / ln, ny / ln, nz / ln
            r, g, bl = col[k]
            if tint:
                r, g, bl = r + (228 - r) * tint, g + (231 - g) * tint, bl + (228 - bl) * tint
            r, g, bl = r / 255.0, g / 255.0, bl / 255.0
            tx = txs[k] if (txs is not None and uvs is not None) else -1
            uv = uvs[k] if tx >= 0 else ((0.0, 0.0),) * 3
            arr = groups.get(tx)
            if arr is None:
                arr = groups[tx] = array.array("f")
            arr.extend((a[0], a[1], a[2], nx, ny, nz, r, g, bl, uv[0][0], uv[0][1],
                        b[0], b[1], b[2], nx, ny, nz, r, g, bl, uv[1][0], uv[1][1],
                        c[0], c[1], c[2], nx, ny, nz, r, g, bl, uv[2][0], uv[2][1]))
        out = []
        for tx, arr in groups.items():
            data = arr.tobytes()
            buf = QOpenGLBuffer(QOpenGLBuffer.Type.VertexBuffer)
            buf.create()
            buf.bind()
            buf.allocate(data, len(data))
            buf.release()
            out.append((tx, buf, len(arr) // FLOATS))
        self.cache[key] = (mesh, out)
        return out

    def forget_unused(self, used):
        for k in [k for k, (m, _b) in self.cache.items() if id(m) not in used]:
            for _tx, buf, _n in self.cache.pop(k)[1]:
                buf.destroy()

    # ---- drawing
    def draw(self, parts, cam, vp, bg_image, look):
        f = self.f
        x0, y0, W, H = vp
        L = V.LOOKS.get(look, V.LOOKS["natural"])
        tmix = L.get("terrain_mix", 0.0)
        # background picture (sky, far hills)
        f.glViewport(x0, y0, W, H)
        f.glDisable(GL_DEPTH_TEST)
        f.glClearColor(1.0, 1.0, 1.0, 1.0)
        f.glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        t = QOpenGLTexture(bg_image.convertToFormat(QImage.Format.Format_RGBA8888).mirrored())
        t.setMinMagFilters(QOpenGLTexture.Filter.Linear, QOpenGLTexture.Filter.Linear)
        t.setWrapMode(QOpenGLTexture.WrapMode.ClampToEdge)
        p = self.bgp
        p.bind()
        t.bind(0)
        p.setUniformValue1i("uTex", 0)
        self.quad.bind()
        for name, off in (("aPos", 0), ("aUv", 8)):
            loc = p.attributeLocation(name)
            p.enableAttributeArray(loc)
            p.setAttributeBuffer(loc, GL_FLOAT, off, 2, 16)
        f.glDrawArrays(GL_TRIANGLE_STRIP, 0, 4)
        for name in ("aPos", "aUv"):
            p.disableAttributeArray(p.attributeLocation(name))
        self.quad.release()
        t.release()
        t.destroy()
        p.release()
        # the scene
        f.glEnable(GL_DEPTH_TEST)
        f.glDepthFunc(GL_LEQUAL)
        eye, r, u, fw = cam.basis()
        view = QMatrix4x4(r[0], r[1], r[2], -(r[0] * eye[0] + r[1] * eye[1] + r[2] * eye[2]),
                          u[0], u[1], u[2], -(u[0] * eye[0] + u[1] * eye[1] + u[2] * eye[2]),
                          -fw[0], -fw[1], -fw[2], fw[0] * eye[0] + fw[1] * eye[1] + fw[2] * eye[2],
                          0, 0, 0, 1)
        aspect = W / float(max(1, H))
        vfov = math.degrees(2.0 * math.atan(math.tan(math.radians(cam.fov / 2.0)) / aspect))
        proj = QMatrix4x4()
        proj.perspective(vfov, aspect, 0.3, 30000.0)
        sl = math.sqrt(sum(s * s for s in SUN))
        amb, dif = L["light"]
        prog = self.prog
        prog.bind()
        prog.setUniformValue1i("uTex", 0)
        prog.setUniformValue("uSun", QVector3D(SUN[0] / sl, SUN[1] / sl, SUN[2] / sl))
        prog.setUniformValue("uLight", QVector2D(amb, dif))
        used = set()
        locs = [(n, prog.attributeLocation(n), off, k) for n, off, k in (("aPos", 0, 3), ("aNrm", 12, 3), ("aCol", 24, 3), ("aUv", 36, 2))]
        for part in parts:
            m, kind = V.as_mesh(part[0]), part[1]
            xf = part[2] if len(part) > 2 else None
            clipz = part[3] if len(part) > 3 else None
            used.add(id(m))
            rot, sc, ox, oy, oz = xf if xf else (0.0, 1.0, 0.0, 0.0, 0.0)
            a = math.radians(-rot)
            co, si = math.cos(a), math.sin(a)
            model = QMatrix4x4(sc * co, -sc * si, 0, ox, sc * si, sc * co, 0, oy, 0, 0, sc, oz, 0, 0, 0, 1)
            prog.setUniformValue("uMvp", proj * view * model)
            prog.setUniformValue("uRot", QVector2D(co, si))
            prog.setUniformValue("uZ", QVector2D(sc, oz))
            prog.setUniformValue1f("uClipZ", -1e9 if clipz is None else float(clipz))
            if kind == "terrain":
                f.glDisable(GL_POLYGON_OFFSET_FILL)
            else:
                f.glEnable(GL_POLYGON_OFFSET_FILL)
                f.glPolygonOffset(-1.0, -1.0)
            for tx, buf, n in self._batches(m, tmix if kind == "terrain" else 0.0):
                tex = None
                if tx >= 0 and tx < len(m.tex):
                    tex = self._texture(m.tex[tx])
                if tex is not None:
                    tex.bind(0)
                prog.setUniformValue1f("uUseTex", 1.0 if tex is not None else 0.0)
                buf.bind()
                for name, loc, off, k in locs:
                    prog.enableAttributeArray(loc)
                    prog.setAttributeBuffer(loc, GL_FLOAT, off, k, FLOATS * 4)
                f.glDrawArrays(GL_TRIANGLES, 0, n)
                for name, loc, off, k in locs:
                    prog.disableAttributeArray(loc)
                buf.release()
                if tex is not None:
                    tex.release()
        prog.release()
        f.glDisable(GL_POLYGON_OFFSET_FILL)
        f.glDisable(GL_DEPTH_TEST)
        self.forget_unused(used)


def make_view_class(gizmo_cls):
    """The OpenGL widget class, with the viewer's gizmo and mouse handling mixed in."""
    class _GLView(gizmo_cls, QOpenGLWidget):
        def __init__(self, owner):
            QOpenGLWidget.__init__(self)
            fmt = QSurfaceFormat()
            fmt.setDepthBufferSize(24)
            fmt.setSamples(4)
            self.setFormat(fmt)
            self.gizmo_init(owner)
            self.scene = None
            self.failed = None
            self._ok = False

        def initializeGL(self):
            try:
                self.scene = Scene(self.context().functions())
            except Exception as ex:
                self._fail("Could not start the graphics card view: %s" % str(ex)[:200])

        def _fail(self, msg):
            self.failed = msg
            self.scene = None
            from PySide6.QtCore import QTimer
            QTimer.singleShot(0, lambda: self.o.gpu_failed(msg))

        def paintGL(self):
            if self.scene is None:
                return
            try:
                dpr = self.devicePixelRatioF()
                W, H = max(1, self.width()), max(1, self.height())
                cam = self.o.cam
                bg = V.render_background(W, H, cam, self.o.backdrop_fn(), self.o.look_key())
                self.scene.draw(self.o.gl_parts(), cam, (0, 0, int(W * dpr), int(H * dpr)), bg, self.o.look_key())
            except Exception as ex:
                self._fail("The graphics card view failed: %s" % str(ex)[:200])
                return
            p = QPainter(self)
            g = self._geo()
            if g is not None:
                self._draw_gizmo(p, *g)
            p.end()
            if not self._ok:
                self._ok = True
                self.o.gpu_ok()

        def render_image(self, parts, cam, W, H, bg, look):
            """A finished picture of the scene at any size (for Capture)."""
            self.makeCurrent()
            try:
                if self.scene is None:
                    raise RuntimeError(self.failed or "graphics card view is not ready")
                fm = QOpenGLFramebufferObjectFormat()
                fm.setAttachment(QOpenGLFramebufferObject.Attachment.Depth)
                fbo = QOpenGLFramebufferObject(W, H, fm)
                fbo.bind()
                self.scene.draw(parts, cam, (0, 0, W, H), bg, look)
                self.scene.f.glFinish()
                img = fbo.toImage()
                fbo.release()
                return img.convertToFormat(QImage.Format.Format_RGB32)
            finally:
                self.doneCurrent()

    return _GLView
