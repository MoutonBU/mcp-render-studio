import json
import tempfile
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch

from PySide6 import QtWidgets as W
from PySide6.QtCore import QTimer, QPointF
from PySide6.QtGui import QImage

import studio_start as start


class StudioStartTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app=W.QApplication.instance() or W.QApplication([])

    def test_branch_excludes_siblings(self):
        edges=[(1,2),(2,3),(2,4),(4,5)]
        c=NS(wires=[NS(src=a,dst=b) for a,b in edges])
        self.assertEqual(start.branch(c,[4]),{1,2,4,5})

    def test_solo_preserves_card_state_and_blocks_global_run(self):
        root=Mock()
        root.isSelected.return_value=True
        action=Mock()
        c=Mock(nodes=[root],_quick={"Run workflow":action})
        start.solo(c,True)
        action.setEnabled.assert_called_once_with(False)
        self.assertEqual(c.solo_roots,[root])
        start.solo(c,False)
        action.setEnabled.assert_called_with(True)
        root.setOpacity.assert_not_called()
        self.assertFalse(c.solo_roots)

    def test_generate_is_setup_only(self):
        c=Mock(nodes=[])
        start.start(c,"gen",None)
        c.add_tool.assert_called_once_with("gen",c._view_center.return_value)
        c.run_node.assert_not_called()

    def test_use_selected_file(self):
        n=Mock(path=__file__,busy=False,out_type="image")
        n.isSelected.return_value=True
        c=Mock(nodes=[n])
        c._compatible_actions.return_value={"redo"}
        start.start(c,"redo","image")
        c._add_connected.assert_called_once_with(n,"redo")
        c.run_node.assert_not_called()

    def test_cancel_import(self):
        c=Mock(nodes=[])
        with patch.object(W.QFileDialog,"getOpenFileName",return_value=("","")):
            start.start(c,"timeline","video")
        c.add_media.assert_not_called()
        c._add_connected.assert_not_called()

    def test_quick_create_dialog(self):
        c=W.QWidget()
        c.nodes=[]
        c.TOOLS={"gen":None}
        def click():
            dialog=self.app.activeModalWidget()
            next(b for b in dialog.findChildren(W.QPushButton) if b.text()=="Generate").click()
        QTimer.singleShot(10,click)
        with patch.object(start,"start") as fn:
            start.quick(c)
            fn.assert_called_once_with(c,"gen",None)

    def test_recent_project(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            file=root/"shot.png"
            image=QImage(64,64,QImage.Format_RGB32)
            image.fill(0)
            image.save(str(file))
            board=root/"board.json"
            board.write_text(json.dumps({"nodes":[{"id":1,"path":str(file)}]}))
            win=Mock(_nodes_loaded=False)
            win.projects.get.return_value={"id":"current"}
            win.nodes.nav.projects.return_value=[("Film",board,"film")]
            w=W.QWidget()
            start.home(win,W.QVBoxLayout(w))
            start.refresh(win)
            item=win.project_strip.item(0)
            self.assertFalse(item.icon().isNull())
            win.project_strip.itemClicked.emit(item)
            win.switch_project.assert_called_once_with("film")
