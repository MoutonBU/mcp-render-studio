import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import tempfile
import unittest
from PySide6.QtWidgets import QApplication,QWidget,QMainWindow,QStackedWidget


class SimpleWorkspaceTests(unittest.TestCase):
    def test_change_modes_and_pages(self):
        app = QApplication.instance() or QApplication([])
        from mot_studio_render import MainWindow
        from projects import Projects
        class Shell(QMainWindow):
            _build_nodes = MainWindow._build_nodes
            _refresh_ws_strip = MainWindow._refresh_ws_strip
            _workspace_visibility = MainWindow._workspace_visibility
            def cloud_key(self): return ""
            def _ws_new(self): pass
            def _ws_copy(self): pass
            def toast(self,msg): pass
        with tempfile.TemporaryDirectory() as temp:
            win = Shell()
            win.projects = Projects(temp)
            win.studio_header,win.side = QWidget(win),QWidget(win)
            win.stack = QStackedWidget()
            win.setCentralWidget(win.stack)
            win.home_page = QWidget()
            win.stack.addWidget(win.home_page)
            win.nodes_page = win._build_nodes()
            win.stack.addWidget(win.nodes_page)
            win.resize(1200,800)
            win.show()
            try:
                win.stack.setCurrentWidget(win.nodes_page)
                win._workspace_visibility()
                app.processEvents()
                for mode in (0,1,2,0):
                    win.nodes.mode_picker.activated.emit(mode)
                    app.processEvents()
                    for item in [win.studio_header,win.side,win.nodes.action_strip,*win._full_buttons]:
                        self.assertEqual(item.isVisible(),mode!=0)
                    self.assertEqual(win.nodes.viewportMargins().top(),44 if mode else 0)
                    self.assertEqual(win._simple_buttons[0].isVisible(),mode==0)
                win._refresh_ws_strip()
                self.assertIn(win.nodes._quick["Tidy"],win._simple_buttons[-1].menu().actions())
                win.stack.setCurrentWidget(win.home_page)
                win._workspace_visibility()
                self.assertTrue(win.studio_header.isVisible())
            finally:
                win.close()
                win.deleteLater()
                app.processEvents()
