"""Build and display the actual canvas, including its timers and navigation."""
import os
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
import tempfile
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication, QWidget


class WorkspaceBootTests(unittest.TestCase):
    def test_workspace_boot(self):
        from node_canvas import NodeCanvas
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as temp:
            win = QWidget()
            win.toast = lambda msg: None
            win.cloud_key = lambda: ""
            view = NodeCanvas(win,str(Path(temp)/"workspace.json"))
            try:
                view.resize(1200,750)
                view.show()
                app.processEvents()
                self.assertTrue(view.film_clock.isActive())
                self.assertTrue(view.action_strip.isVisible())
                view._layout_preset(0)
                view.film_clock.timeout.emit()
                self.assertIn("Zoom",view.chrome.zoom.text())
            finally:
                view.close()
                view.deleteLater()
                win.deleteLater()
                app.processEvents()
