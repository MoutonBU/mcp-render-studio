"""Start-up file of the installed program.

When a code-only update has been installed (Menu > Check for updates), the newer .py files live in
~/MOT_Studio_Render/code_update and are used in place of the ones inside the installer. They are used only while they belong to the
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
    return os.path.join(os.path.expanduser("~"), "MOT_Studio_Render", "code_update")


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

def _early_splash():
    """The splash is on screen before the big program files are even read, so the start feels instant."""
    if any(a in sys.argv for a in ("--ready", "--restore", "--selftest")):
        return None
    try:
        import look
        from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, QTimer, Qt
        from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen, QPixmap
        from PySide6.QtWidgets import QApplication, QWidget
        try:
            QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
        except Exception:
            pass
        app = QApplication.instance() or QApplication(sys.argv)
        app.setWindowIcon(look.app_icon())
        pm = look.logo_pixmap()
        class _Splash(QWidget):
            """Show the suite identity while application modules load."""
            def __init__(self, logo):
                super().__init__(None, Qt.WindowType.SplashScreen | Qt.WindowType.FramelessWindowHint)
                self.setFixedSize(480, 256)
                self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
                self.logo = logo
                self.t = QElapsedTimer()
                self.t.start()
                self.tm = QTimer(self)
                self.tm.timeout.connect(self.update)
                self.tm.start(33)

            def paintEvent(self, e):
                p = QPainter(self)
                p.setRenderHint(QPainter.RenderHint.Antialiasing)
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                p.setPen(QPen(QColor("#363a40"), 1))
                p.setBrush(QColor("#141619"))
                p.drawRoundedRect(QRectF(.5, .5, 479, 255), 16, 16)
                p.drawPixmap(46, 58, 92, 69, self.logo)
                p.setPen(QColor("#edeef1"))
                font = QFont("Arial Black")
                font.setPixelSize(54)
                font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, -2)
                p.setFont(font)
                p.drawText(151, 113, "MOT")
                p.setPen(QPen(QColor("#42464c"), 1))
                p.drawLine(310, 67, 310, 119)
                font = QFont("Segoe UI")
                font.setPixelSize(21)
                font.setWeight(QFont.Weight.DemiBold)
                p.setFont(font)
                p.setPen(QColor("#edeef1"))
                p.drawText(332, 89, "Studio")
                p.drawText(332, 114, "Render")
                font.setPixelSize(13)
                font.setWeight(QFont.Weight.Normal)
                p.setFont(font)
                p.setPen(QColor("#aab1bc"))
                p.drawText(48, 187, "Opening workspace…")
                p.drawText(QRectF(305, 169, 127, 24), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, "Studio AI  /  Forge")
                p.fillRect(48, 204, 384, 3, QColor("#303339"))
                p.setClipRect(48, 204, 384, 3)
                x = (self.t.elapsed() % 1600) / 1600
                p.fillRect(int(48 + x*500 - 116), 204, 116, 3, QColor("#a7cc8d"))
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
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MOT.Studio.Render")
        except (AttributeError, OSError):
            pass
    _early_splash()
    finder = _start_overlay()
    try:
        import mot_studio_render as M
    except Exception:
        if finder is None:
            raise
        _drop_overlay(finder)
        import mot_studio_render as M
    M.main()


if __name__ == "__main__":
    run()
