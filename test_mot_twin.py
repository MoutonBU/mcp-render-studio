import tempfile
import unittest
from pathlib import Path
from mot_twin import Twin


class TestTwin(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"A.json"
        self.twin = Twin(self.path)
        self.twin.approve("material","roof",{"colour":"charcoal"},expected=0)

    def test_reopen(self):
        self.assertEqual(Twin(self.path).records()[0]["payload"]["colour"],"charcoal")

    def test_isolation(self):
        self.assertEqual(Twin(self.path.with_name("B.json")).records(),[])

    def test_history(self):
        self.twin.approve("material","roof",{"colour":"white"},expected=1)
        self.assertEqual(len(self.twin.records()),1)
        self.assertEqual(len(self.twin.records(True)),2)

    def test_stale(self):
        with self.assertRaises(ValueError):
            self.twin.approve("material","roof",{"colour":"white"},expected=0)
        self.assertEqual(len(self.twin.records(True)),1)

    def test_views(self):
        self.twin.approve("view","roof",{"image":"roof.png"})
        self.assertEqual(len(Twin(self.path).records()),2)

    def test_invalid(self):
        with self.assertRaises(ValueError):
            self.twin.approve("camera","front",{"lens":float("nan")})

    def test_review_history(self):
        from mot_twin import record
        for path in ("first.png", "second.png"):
            self.assertIsNone(record(self.path, "IFC", "room", {"face": 0, "image": path}))
        self.assertIsNone(record(self.path, "Scene Memory", "master", {"approved": []}))
        self.assertEqual(len(self.twin.records()), 3)
        self.assertEqual(len(self.twin.records(True)), 4)
        self.assertTrue(record(None, "IFC", "room", {"face": 1}))

    @unittest.skipUnless(__import__("os").environ.get("QT_QPA_PLATFORM") == "offscreen",
                         "Run with QT_QPA_PLATFORM=offscreen for Qt smoke test")
    def test_history_dialog(self):
        from PySide6 import QtCore, QtWidgets as W
        from mot_twin import record, show_history
        app = W.QApplication.instance() or W.QApplication([])
        record(self.path, "Scene Memory", "house", {"master":"house.png", "approved":["side.png"]})
        record(self.path, "IFC", "room", {"face":0, "image":"front.png"})
        results = []

        def inspect_dialog():
            dialog = app.activeModalWidget()
            try:
                results.append(dialog.findChild(W.QPlainTextEdit).toPlainText())
            finally:
                dialog.close()

        for path in (self.path, self.path.with_name("other.json")):
            QtCore.QTimer.singleShot(0, inspect_dialog)
            show_history(None, path)
        self.assertIn("Approved image: front.png", results[0])
        self.assertIn("Approved view: side.png", results[0])
        self.assertLess(results[0].index("front.png"), results[0].index("side.png"))
        self.assertIn("No recorded approvals", results[1])

    def test_project_finishes(self):
        from mot_twin import finish_prompt
        self.assertEqual(finish_prompt(self.path), "")
        for text in ("Charcoal", "Zinc", ""):
            self.twin.approve("material", "Project finishes", {"text": text})
            prompt = finish_prompt(self.path)
            self.assertEqual(bool(prompt), bool(text))
            if text:
                self.assertIn(text, prompt)
        self.assertEqual(finish_prompt(self.path.with_name("other.json")), "")
