"""Opens a window that holds an OpenGL canvas, as the Workspace does, and the MOT Flora page, on real Windows. Saves what the screen shows."""
import os, sys, time
mode = sys.argv[1]
os.environ["QT_OPENGL"] = "software"
from PySide6.QtCore import QEventLoop, Qt, QTimer, qInstallMessageHandler
qInstallMessageHandler(lambda t, c, m: print("QT", m, flush=True))
from PySide6.QtWidgets import QApplication, QGraphicsScene, QGraphicsView, QMainWindow, QStackedWidget, QWidget, QVBoxLayout
QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
if mode == "opengl":
    from PySide6.QtQuick import QQuickWindow, QSGRendererInterface
    QQuickWindow.setGraphicsApi(QSGRendererInterface.GraphicsApi.OpenGL)
app = QApplication([])
from PySide6.QtOpenGLWidgets import QOpenGLWidget
import flora_page
w = QMainWindow(); w.resize(1200, 700); st = QStackedWidget(); w.setCentralWidget(st)
sc = QGraphicsScene(); g = QGraphicsView(sc); sc.addText("canvas"); g.setViewport(QOpenGLWidget()); st.addWidget(g)
def wait(ms):
    l = QEventLoop(); QTimer.singleShot(ms, l.quit); l.exec()
w.show(); wait(1500)
p = flora_page.FloraPage(os.path.abspath("fd_" + mode)); st.addWidget(p); st.setCurrentWidget(p); p.open()
v = p.view
if mode in ("shown", "plain", "child", "overlay"):
    p.lay.removeWidget(v); v.setParent(None); v.setWindowFlags(Qt.WindowType.FramelessWindowHint | (Qt.WindowType.Tool if mode == "overlay" else Qt.WindowType.Window))
if mode == "shown":
    v.show(); wait(500); c = QWidget.createWindowContainer(v.windowHandle(), p); p.lay.insertWidget(0, c, 1); c.show()
if mode == "plain":
    v.winId(); c = QWidget.createWindowContainer(v.windowHandle(), p); p.lay.insertWidget(0, c, 1); c.show(); wait(200); v.setVisible(True)
if mode == "child":
    import ctypes
    from ctypes import wintypes
    u = ctypes.WinDLL("user32", use_last_error=True)
    u.SetParent.argtypes = [wintypes.HWND, wintypes.HWND]; u.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]; u.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]; u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    v.show(); h = int(v.winId()); st_ = u.GetWindowLongPtrW(h, -16)
    u.SetWindowLongPtrW(h, -16, (st_ & ~0x80000000) | 0x40000000); u.SetParent(h, int(w.winId()))
    o = p.mapTo(w, p.rect().topLeft()); u.MoveWindow(wintypes.HWND(h), o.x(), o.y(), p.width(), p.height(), True)
if mode == "overlay":
    v.setParent(w, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint); v.move(p.mapToGlobal(p.rect().topLeft())); v.resize(p.size()); v.show()
if mode == "quick":
    pass
wait(20000)
print("STATE", v.isVisible(), v.size(), v.windowHandle(), flush=True)
out = []
p.web.runJavaScript("[!!window.MOT,document.getElementById('busy')&&document.getElementById('busy').textContent,document.getElementById('log')&&document.getElementById('log').textContent,(()=>{const g=document.createElement('canvas').getContext('webgl2');return g?g.getParameter(g.VERSION):'no webgl'})()].join(' | ')", 0, out.append); wait(4000)
print("PAGE", mode, out, flush=True)
app.primaryScreen().grabWindow(0).save("shot_%s.png" % mode)
st.setCurrentWidget(g); wait(1500); st.setCurrentWidget(p); wait(2500); app.primaryScreen().grabWindow(0).save("shot_%s_back.png" % mode)
print("DONE", flush=True); os._exit(0)
