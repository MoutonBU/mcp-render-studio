"""MOT Flora lives inside the program: its page, its file and its place in the build."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import re
import tempfile
import unittest
from pathlib import Path
from PySide6.QtWidgets import QApplication

HERE = Path(__file__).resolve().parent


class FloraPageTests(unittest.TestCase):
    def test_page_waits_until_it_is_opened(self):
        import flora_page
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as temp:
            page = flora_page.FloraPage(temp)
            self.assertIsNone(page.view)
            self.assertFalse((Path(temp) / "flora").exists())
            page.shutdown()
            page.deleteLater()
            app.processEvents()

    def test_offline_file_is_complete(self):
        import flora_page
        text = Path(flora_page.program_file()).read_text(encoding="utf-8")
        for part in ("self.MOT_WORKER=", "self.MOT_PLANTS=", "self.MOT_TEX="):
            self.assertIn(part, text)
        self.assertIsNone(re.search(r'<(script|link)[^>]+(src|href)="http', text))

    def test_optix_layouts(self):
        """The sizes of NVIDIA's own header for ABI 87, and a clear answer without an NVIDIA driver."""
        import ctypes
        import optix_denoise as o
        self.assertEqual([ctypes.sizeof(t) for t in (o.Image, o.Options, o.Guides, o.Layer, o.Params, o.Sizes, o.ContextOptions)], [32, 12, 192, 104, 32, 56, 24])
        self.assertEqual((o.Layer.output.offset, o.Layer.kind.offset, o.Sizes.scratch.offset, o.Params.average.offset), (64, 96, 16, 16))
        if not o.library():
            with self.assertRaises(RuntimeError):
                o.Helper().run(64, 64, b"", b"", b"")
        self.assertIn("--optix-helper", (HERE / "launcher.py").read_text(encoding="utf-8"))

    def test_never_opens_a_browser(self):
        main = (HERE / "mot_studio_render.py").read_text(encoding="utf-8")
        self.assertNotIn("MOT-Flora.html", main)
        self.assertNotIn("openUrl", (HERE / "flora_page.py").read_text(encoding="utf-8"))

    def test_engine_is_in_the_installer(self):
        spec = (HERE / "mot_studio_render.spec").read_text(encoding="utf-8")
        excluded = spec.split("excludes=[")[1].split("]")[0]
        for name in ("QtWebEngine", "QtWebChannel", "QtQuick", "QtQml"):
            self.assertNotIn(name, excluded)
        import PySide6.QtWebEngineCore  # noqa: F401
