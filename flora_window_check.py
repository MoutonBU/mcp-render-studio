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
if mode == "window":
    v = p.view; p.lay.removeWidget(v); v.setParent(None); v.resize(1200, 700); v.winId()
    p.lay.insertWidget(0, QWidget.createWindowContainer(v.windowHandle(), p), 1); v.show()
wait(45000)
out = []
p.web.runJavaScript("[!!window.MOT,document.getElementById('busy')&&document.getElementById('busy').textContent,document.getElementById('log')&&document.getElementById('log').textContent,(()=>{const g=document.createElement('canvas').getContext('webgl2');return g?g.getParameter(g.VERSION):'no webgl'})()].join(' | ')", 0, out.append); wait(4000)
print("PAGE", mode, out, flush=True)
app.primaryScreen().grabWindow(0).save("shot_%s.png" % mode)
st.setCurrentWidget(g); wait(1500); st.setCurrentWidget(p); wait(2500); app.primaryScreen().grabWindow(0).save("shot_%s_back.png" % mode)
print("DONE", flush=True); os._exit(0)
