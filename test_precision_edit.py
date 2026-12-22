import os
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QBuffer, QByteArray, QRect
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtWidgets import QApplication

app = QApplication.instance() or QApplication([])
import node_canvas
import node_region


def png(im):
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QBuffer.OpenModeFlag.WriteOnly)
    im.save(buf, "PNG")
    return bytes(data)


class PrecisionEditTests(TestCase):
    def edit(self, rect):
        with TemporaryDirectory() as tmp:
            old = QImage(1000, 800, QImage.Format.Format_ARGB32)
            old.fill(QColor(0, 0, 0))
            old.save(str(Path(tmp)/"o.png"))
            new = QImage(1000, 800, QImage.Format.Format_ARGB32)
            new.fill(QColor(255, 255, 255))
            mask = QImage(1000, 800, QImage.Format.Format_Grayscale8)
            mask.fill(0)
            p = QPainter(mask)
            p.fillRect(rect, QColor(255, 255, 255))
            p.end()
            mask.save(str(Path(tmp)/"m.png"))
            node = NS(source_path=lambda: str(Path(tmp)/"o.png"), mask_file=lambda: str(Path(tmp)/"m.png"), region=None, crop=None)
            return QImage.fromData(node_region.RegionNode.post_process(node, [png(new)])[0])

    def test_edge_is_soft_and_stays_inside(self):
        out = self.edit(QRect(300, 200, 400, 400))
        row = [out.pixelColor(x, 400).red() for x in range(298, 320)]
        self.assertEqual(row[:2], [0, 0])
        self.assertLess(row[2], 80)
        self.assertLess(max(b - a for a, b in zip(row, row[1:])), 80)
        self.assertEqual(out.pixelColor(500, 400).red(), 255)

    def test_thin_stroke_still_edits(self):
        out = self.edit(QRect(300, 400, 400, 4))
        self.assertGreater(out.pixelColor(500, 401).red(), 200)
        self.assertEqual(out.pixelColor(500, 399).red(), 0)

    def test_failed_edit_keeps_the_paid_picture(self):
        canvas = NS(_threads=[], add_used=Mock(), _finish=Mock(), win=NS(save_results=Mock(return_value=["kept.png"])))
        card = NS(kind="redo", _batch=dict(w=dict(name="edit")), post_process=Mock(side_effect=ValueError("No mask.")))
        node_canvas.NodeCanvas._accept_images(canvas, card, [b"img"], None, None)
        canvas.win.save_results.assert_called_once_with([b"img"], "edit not applied")
        self.assertIn("kept.png", canvas._finish.call_args[0][2])

    def test_bad_selection_is_refused_before_the_run(self):
        with TemporaryDirectory() as tmp:
            pic, empty = str(Path(tmp)/"p.png"), str(Path(tmp)/"m.png")
            image = QImage(200, 100, QImage.Format.Format_Grayscale8)
            image.fill(0)
            image.save(pic)
            image.save(empty)
            self.assertIn("empty", node_region.selection_problem(pic, None, empty))
            self.assertIn("too small", node_region.selection_problem(pic, (.5, .5, .505, .9)))
            self.assertIsNone(node_region.selection_problem(pic, (.2, .2, .6, .6)))
