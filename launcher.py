"""Start-up file of the installed program.

When a code-only update has been installed (Menu > Check for updates), the newer .py files live in
~/MCP_Render_Studio/code_update and are used in place of the ones inside the installer. They are used only while they belong to the
installed program (meta.json "base" equals the installed version) and are newer than it. If they fail to load, they are put aside
(code_update.bad) and the program starts from the installer's own files."""
import importlib.abc
import importlib.util
import json
import os
import re
import sys


def _ver(txt):
    return tuple(int(x) for x in re.findall(r"\d+", str(txt)))


def _installed():
    base = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
    try:
        with open(os.path.join(base, "version.txt"), encoding="utf-8") as f:
            return _ver(f.read())
    except Exception:
        return ()


class _Overlay(importlib.abc.MetaPathFinder):
    def __init__(self, folder):
        self.folder = folder

    def find_spec(self, name, path=None, target=None):
        if "." in name:
            return None
        f = os.path.join(self.folder, name + ".py")
        if os.path.isfile(f):
            return importlib.util.spec_from_file_location(name, f)
        return None


def overlay_folder():
    return os.path.join(os.path.expanduser("~"), "MCP_Render_Studio", "code_update")


def _start_overlay():
    d = overlay_folder()
    try:
        with open(os.path.join(d, "meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
        inst = _installed()
        if not inst or _ver(meta.get("base")) != inst or _ver(meta.get("ver")) <= inst:
            return None
        finder = _Overlay(d)
        sys.dont_write_bytecode = False                     # the update's compiled files are kept, so later starts skip compiling
        sys.meta_path.insert(0, finder)
        os.environ["MOT_CODE_VER"] = str(meta["ver"])
        os.environ["MOT_CODE_DIR"] = d
        return finder
    except Exception:
        return None


def _drop_overlay(finder):
    d = finder.folder
    try:
        sys.meta_path.remove(finder)
    except ValueError:
        pass
    for n, m in list(sys.modules.items()):
        f = getattr(m, "__file__", None)
        if f and os.path.abspath(f).startswith(os.path.abspath(d)):
            del sys.modules[n]
    os.environ.pop("MOT_CODE_VER", None)
    os.environ.pop("MOT_CODE_DIR", None)
    try:
        bad = d + ".bad"
        if os.path.isdir(bad):
            import shutil
            shutil.rmtree(bad, ignore_errors=True)
        os.rename(d, bad)
    except Exception:
        pass

_LOGO = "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"


def _early_splash():
    """The splash is on screen before the big program files are even read, so the start feels instant."""
    if any(a in sys.argv for a in ("--ready", "--restore", "--selftest")):
        return None
    try:
        import base64
        from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, QTimer, Qt
        from PySide6.QtGui import QBrush, QColor, QFont, QGuiApplication, QImage, QLinearGradient, QPainter, QPen, QPixmap, QRadialGradient
        from PySide6.QtWidgets import QApplication, QWidget
        try:
            QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
        except Exception:
            pass
        app = QApplication.instance() or QApplication(sys.argv)
        pm = QPixmap()
        pm.loadFromData(base64.b64decode(_LOGO))
        class _Splash(QWidget):
            """Start-up card. The logo is built from its own pieces: each one spins in from a different side and snaps into place with a small
            squash, then a light sweeps across the finished logo while a thin red line moves underneath."""

            def __init__(self, logo):
                super().__init__(None, Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
                self.setFixedSize(440, 260)
                self.logo = None
                self.pieces = []                      # (pixmap, x, y) for every separate shape of the logo, left to right
                if logo is not None and not logo.isNull():
                    self.logo = logo.scaledToHeight(104, Qt.TransformationMode.SmoothTransformation)
                    img = self.logo.toImage().convertToFormat(QImage.Format.Format_ARGB32)
                    w, h = img.width(), img.height()
                    lab = [[0] * w for _ in range(h)]
                    n = 0
                    for y0 in range(h):
                        for x0 in range(w):
                            if lab[y0][x0] or img.pixelColor(x0, y0).alpha() <= 40:
                                continue
                            n += 1
                            st = [(x0, y0)]
                            lab[y0][x0] = n
                            while st:
                                x, y = st.pop()
                                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                                    if 0 <= nx < w and 0 <= ny < h and not lab[ny][nx] and img.pixelColor(nx, ny).alpha() > 40:
                                        lab[ny][nx] = n
                                        st.append((nx, ny))
                    for k in range(1, n + 1):
                        pts = [(x, y) for y in range(h) for x in range(w) if lab[y][x] == k]
                        if len(pts) < 30:
                            continue
                        x1, x2 = min(p[0] for p in pts), max(p[0] for p in pts)
                        y1, y2 = min(p[1] for p in pts), max(p[1] for p in pts)
                        pi = QImage(x2 - x1 + 1, y2 - y1 + 1, QImage.Format.Format_ARGB32)
                        pi.fill(0)
                        for x, y in pts:
                            pi.setPixelColor(x - x1, y - y1, img.pixelColor(x, y))
                        self.pieces.append((QPixmap.fromImage(pi), x1, y1))
                    self.pieces.sort(key=lambda p: p[1])
                self.t = QElapsedTimer()
                self.t.start()
                self.tm = QTimer(self)
                self.tm.timeout.connect(self.update)
                self.tm.start(16)

            @staticmethod
            def _back(t):
                c = 1.9
                return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2

            def paintEvent(self, e):
                import math
                p = QPainter(self)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                W, H = self.width(), self.height()
                ms = self.t.elapsed()
                p.fillRect(0, 0, W, H, QColor("#2b2d31"))
                p.setPen(QPen(QColor("#44474d"), 1))
                p.drawRect(0, 0, W - 1, H - 1)
                cx, cy = W / 2, H / 2 - 18
                pulse = 0.5 + 0.5 * math.sin(ms / 380.0)
                g = QRadialGradient(cx, cy, 125)
                g.setColorAt(0, QColor(134, 201, 160, int(30 + 38 * pulse)))
                g.setColorAt(1, QColor(134, 201, 160, 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(g)
                p.drawEllipse(QPointF(cx, cy), 125, 125)
                if self.logo is not None and self.pieces:
                    lw, lh = self.logo.width(), self.logo.height()
                    ox, oy = cx - lw / 2.0, cy - lh / 2.0
                    dirs = ((-1, 0), (0, 1), (1, 0), (0, -1))
                    for i, (pm, px, py) in enumerate(self.pieces):
                        st = 120 + i * 230
                        k = max(0.0, min(1.0, (ms - st) / 700.0))
                        if k <= 0:
                            continue
                        e_ = self._back(k)
                        dx, dy = dirs[i % 4][0] * W * 0.7 * (1 - e_), dirs[i % 4][1] * H * 0.7 * (1 - e_)
                        rot = (1 - (1 - (1 - k) ** 3)) * (1 if i % 2 else -1) * 2.2 * 57.2958
                        land = max(0.0, min(1.0, (ms - st - 640) / 260.0))
                        sq = 1 + 0.06 * math.sin(land * math.pi) * (1 - land)
                        p.save()
                        p.setOpacity(min(1.0, k * 3))
                        p.translate(ox + px + pm.width() / 2.0 + dx, oy + py + pm.height() / 2.0 + dy)
                        p.rotate(rot)
                        p.scale(1 / sq, sq)
                        p.drawPixmap(QPointF(-pm.width() / 2.0, -pm.height() / 2.0), pm)
                        p.restore()
                    if ms > 1900:                                                   # a light sweeps over the finished logo
                        ph = ((ms - 1900) % 2200) / 2200.0
                        x = ox - 30 + ph * (lw + 90)
                        sweep = QImage(lw, lh, QImage.Format.Format_ARGB32_Premultiplied)
                        sweep.fill(0)
                        q = QPainter(sweep)
                        q.drawPixmap(0, 0, self.logo)
                        q.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceAtop)
                        lg = QLinearGradient(x - ox - 24, 0, x - ox + 24, lh * 0.35)
                        lg.setColorAt(0, QColor(255, 255, 255, 0))
                        lg.setColorAt(0.5, QColor(255, 255, 255, 200))
                        lg.setColorAt(1, QColor(255, 255, 255, 0))
                        q.fillRect(0, 0, lw, lh, lg)
                        q.end()
                        p.drawImage(QPointF(ox, oy), sweep)
                elif self.logo is None:
                    p.setPen(QColor("#eceef0"))
                    f = QFont(self.font())
                    f.setPointSize(16)
                    f.setBold(True)
                    p.setFont(f)
                    p.drawText(QRectF(0, cy - 20, W, 40), Qt.AlignmentFlag.AlignCenter, "MCP Architecture & Interiors")
                ly = H - 38
                p.setPen(QPen(QColor("#44474d"), 2))
                p.drawLine(70, ly, W - 70, ly)
                ph = (ms % 1300) / 1300.0
                seg = 90
                x0 = 70 + (W - 140 + seg) * ph - seg
                a0, a1 = max(70, x0), min(W - 70, x0 + seg)
                if a1 > a0:
                    lg = QLinearGradient(x0, 0, x0 + seg, 0)
                    lg.setColorAt(0, QColor(134, 201, 160, 0))
                    lg.setColorAt(0.5, QColor(134, 201, 160, 255))
                    lg.setColorAt(1, QColor(134, 201, 160, 0))
                    p.setPen(QPen(QBrush(lg), 2))
                    p.drawLine(QPointF(a0, ly), QPointF(a1, ly))
                p.end()
        w = _Splash(pm)
        scr = app.primaryScreen().availableGeometry()
        w.move(scr.center().x() - w.width() // 2, scr.center().y() - w.height() // 2)
        w.show()
        w.repaint()
        app.processEvents()
        app._splash = w
        return w
    except Exception:
        return None


def run():
    _early_splash()
    finder = _start_overlay()
    try:
        import mcp_render_studio as M
    except Exception:
        if finder is None:
            raise
        _drop_overlay(finder)
        import mcp_render_studio as M
    M.main()


if __name__ == "__main__":
    run()
