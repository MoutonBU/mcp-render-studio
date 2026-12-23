"""Opens a window with an OpenGL canvas, as the Workspace has, and the MOT Flora tab, on real Windows, and saves what the screen shows."""
import os, sys
os.environ["QT_OPENGL"] = "software"
from PySide6.QtCore import QEventLoop, QPoint, Qt, QTimer, qInstallMessageHandler
qInstallMessageHandler(lambda t, c, m: print("QT", m, flush=True))
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QGraphicsScene, QGraphicsView, QMainWindow, QPushButton, QStackedWidget, QVBoxLayout, QWidget
from PySide6.QtOpenGLWidgets import QOpenGLWidget
QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
app = QApplication([])
import flora_page
w = QMainWindow(); w.setGeometry(20, 40, 980, 660); box = QWidget(); lay = QVBoxLayout(box); lay.addWidget(QPushButton("Tabs of the program")); st = QStackedWidget(); lay.addWidget(st, 1); w.setCentralWidget(box)
sc = QGraphicsScene(); g = QGraphicsView(sc); sc.addText("canvas"); g.setViewport(QOpenGLWidget()); st.addWidget(g)
def wait(ms):
    l = QEventLoop(); QTimer.singleShot(ms, l.quit); l.exec()
n = [0]
def shot(name):
    n[0] += 1; app.primaryScreen().grabWindow(0).save("shot_%d_%s.png" % (n[0], name)); print("SHOT", name, "view", p.view and p.view.isVisible(), flush=True)
w.show(); wait(1200)
p = flora_page.FloraPage(os.path.abspath("fd")); st.addWidget(p); st.setCurrentWidget(p); p.open(); wait(25000); shot("open")
st.setCurrentWidget(g); wait(1500); shot("canvas")
st.setCurrentWidget(p); w.move(60, 10); w.resize(900, 600); wait(3000); shot("moved")
for k in range(8):
    st.setCurrentWidget(g); wait(700); st.setCurrentWidget(p); wait(1500); shot("switch%d" % k)
w.showMinimized(); wait(1500); shot("minimised"); w.showNormal(); wait(2500)
p.web.runJavaScript("(()=>{const r=document.getElementById('sea').getBoundingClientRect();return JSON.stringify([r.left+r.width/2,r.top+r.height/2])})()", 0, lambda r: globals().__setitem__("xy", __import__('json').loads(r))); wait(1500)
t = p.view.focusProxy() or p.view; QTest.mouseClick(t, Qt.MouseButton.LeftButton, pos=QPoint(int(xy[0]), int(xy[1]))); wait(2000); shot("dropdown")
print("DONE", flush=True); os._exit(0)
