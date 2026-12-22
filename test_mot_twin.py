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

    @unittest.skipUnless(__import__("os").environ.get("QT_QPA_PLATFORM") == "offscreen",
                         "Run with QT_QPA_PLATFORM=offscreen")
    def test_compare_finishes(self):
        from unittest.mock import patch
        from PySide6 import QtCore as C, QtGui as G, QtWidgets as W, QtTest
        from mot_twin import surface_colour, compare_finishes
        app = W.QApplication.instance() or W.QApplication([])
        image = G.QImage(40, 40, G.QImage.Format.Format_ARGB32)
        image.fill(0)
        self.assertIsNone(surface_colour(image, 0, 0))
        paths = []
        for value in (10, 60):
            image.fill(G.QColor(value, 20, 30))
            image.setPixelColor(20, 20, G.QColor("white"))
            paths.append(str(self.path.with_name(f"{value}.png")))
            self.assertTrue(image.save(paths[-1]))
        labels = []

        row = dict(origin=paths[0], name="Roof", uv=[0.5, 0.5], target=[0.5, 0.5])

        def check():
            dialog = app.activeModalWidget()
            labels.extend(combo.currentText() for combo in dialog.findChildren(W.QComboBox))
            try:
                for panel in dialog.findChildren(W.QWidget):
                    if hasattr(panel, "point"):
                        QtTest.QTest.mouseClick(panel, C.Qt.MouseButton.LeftButton)
                labels.extend(label.text() for label in dialog.findChildren(W.QLabel))
            finally:
                dialog.close()

        with patch.object(W.QFileDialog, "getOpenFileName", return_value=(paths[1], "")):
            C.QTimer.singleShot(0, check)
            compare_finishes(None, paths[0], [row])
        self.assertIn("Roof · original difference 50/255", labels)
        self.assertIn("50/255", " ".join(labels))

    @unittest.skipUnless(__import__("os").environ.get("QT_QPA_PLATFORM") == "offscreen",
                         "Run with QT_QPA_PLATFORM=offscreen")
    def test_marker_filter_and_order(self):
        from mot_twin import finish_matches
        from PySide6.QtGui import QImage, QColor
        ref = QImage(40, 40, QImage.Format.Format_RGB32)
        ref.fill(QColor("black"))
        render = ref.copy()
        for x in range(20):
            for y in range(40):
                render.setPixelColor(x, y, QColor("red"))
        row = dict(origin="a", uv=[.5, .5], target=[.75, .5])
        rows = [row, dict(row, target=[.25,.5]), dict(row, origin="b"),
                dict(row, status="hidden"), dict(row, target=[2,0]), {}]
        self.assertEqual([m[0] for m in finish_matches("a", rows, [ref, render])], [255, 0])

    def test_continuity(self):
        from mot_twin import CUES, continuity_prompt
        self.assertEqual(continuity_prompt(self.path), "")
        data = {CUES[2]: "Blue sparks", CUES[1]: "Hero bottle", "enabled": True}
        self.twin.approve("continuity", "Project continuity", data)
        self.assertIn("Blue sparks", continuity_prompt(self.path))
        self.assertIn("Hero bottle", continuity_prompt(self.path))
        self.assertEqual(continuity_prompt(self.path.with_name("B.json")), "")
        self.twin.approve("continuity", "Project continuity", dict(data, enabled=False))
        self.assertEqual(continuity_prompt(self.path), "")

    def test_shot_delta(self):
        import numpy as np
        from mot_twin import shot_delta
        a = np.zeros((100,100,4), np.uint8)
        a[:,:,3] = 255
        b = a.copy()
        b[10:20,30:40,0] = 255
        self.assertEqual((shot_delta(a,b)>24).sum(), 100)
        self.assertEqual(shot_delta(b,a)[12,32], 255)
        a[:,:,3] = b[:,:,3] = 0
        self.assertFalse(shot_delta(a,b).any())
        with self.assertRaises(ValueError):
            shot_delta(a,b[:50])

    @unittest.skipUnless(__import__("os").environ.get("QT_QPA_PLATFORM") == "offscreen", "Qt smoke test")
    def test_shot_dialog(self):
        from unittest.mock import patch
        from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
        from mot_twin import inspect_shot
        app = W.QApplication.instance() or W.QApplication([])
        paths, results = [], []
        for level in (0, 50):
            im = G.QImage(32, 32, G.QImage.Format_RGBA8888)
            im.fill(G.QColor(level, 0, 0))
            path = str(self.path.with_name(f"frame-{level}.png"))
            self.assertTrue(im.save(path))
            paths.append((path,""))
        def check():
            d = app.activeModalWidget()
            try:
                for value in (24, 51):
                    d.findChild(W.QSlider).setValue(value)
                    results.append(" ".join(x.text() for x in d.findChildren(W.QLabel)))
            finally:
                d.close()
        with patch.object(W.QFileDialog, "getOpenFileName", side_effect=paths):
            C.QTimer.singleShot(0,check)
            inspect_shot(None)
        self.assertIn("100.00%",results[0])
        self.assertIn("· 0.00%",results[1])
