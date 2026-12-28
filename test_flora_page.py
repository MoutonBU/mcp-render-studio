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

    def test_park_is_packed(self):
        html = (HERE / "MOT-Flora.html").read_text(encoding="utf-8")
        for name in ('"env": "data:application', '"sky": "data:image', '"lawn": "data:image', '"grass": "data:image'):
            self.assertIn(name, html)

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

    def test_scene_link_follows_a_file_and_forge(self):
        """A saved file comes through once, and again after every save; the Forge scene comes through when a shape changes."""
        import base64
        import flora_page
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as temp:
            link = flora_page.SceneLink(None, temp)
            got, data = [], []
            link.piece.connect(lambda t: data.clear() if t == "" else data.append(t))
            link.ready.connect(lambda name, what: got.append((name, b"".join(base64.b64decode(t) for t in data))))
            path = Path(temp) / "scene one.glb"
            path.write_bytes(b"glTF" + bytes(4000000))
            link.follow(str(path))
            self.assertEqual([g[0] for g in got], ["scene one.glb"])
            self.assertEqual(got[0][1], path.read_bytes())
            link._look()
            self.assertEqual(len(got), 1)
            path.write_bytes(b"glTF second save")
            link._look()
            link._look()
            self.assertEqual(got[1][1], b"glTF second save")
            path.unlink()
            link._look()
            self.assertEqual(len(got), 2)

            class Window:
                specs = [{"name": "Box_01", "pos": [0, 0, 0], "visible": True}]

                def _scene_parts(self, camera):
                    return [dict(s) for s in self.specs], []

            asked = []
            link._forge = Window
            link._read = lambda: asked.append(link.specs)
            link.follow("forge")
            link._look()
            link._look()
            self.assertEqual(len(asked), 1)
            Window.specs = [{"name": "Box_01", "pos": [2, 0, 0], "visible": True}]
            link._look()
            link._look()
            self.assertEqual(asked[-1][0]["pos"], [2, 0, 0])
            link.stop()
            app.processEvents()
        server = (HERE / "mot_fusion" / "engine_server.py").read_text(encoding="utf-8")
        for command in ('c == "convert"', 'c == "scene_glb"'):
            self.assertIn(command, server)

    def test_never_opens_a_browser(self):
        main = (HERE / "mot_studio_render.py").read_text(encoding="utf-8")
        self.assertNotIn("MOT-Flora.html", main)
        # MOT Flora itself never does. The one address it may open there is the Fab website, when the user clicks a button for scans
        page = (HERE / "flora_page.py").read_text(encoding="utf-8")
        self.assertEqual(page.count("openUrl"), 1)
        from unittest import mock
        import flora_page
        host = flora_page.Host.fab
        for word in ("", "swiss cheese plant", "x&seller=evil#/../", "https://example.com"):
            with mock.patch("PySide6.QtGui.QDesktopServices.openUrl") as go:
                host(mock.Mock(), "web", word)
                url = go.call_args[0][0]
                self.assertEqual((url.scheme(), url.host()), ("https", "www.fab.com"))
                self.assertTrue(bytes(url.toEncoded()).endswith(b"Quixel%20Megascans"), url)
                self.assertNotIn("evil&", url.query())

    def test_engine_is_in_the_installer(self):
        spec = (HERE / "mot_studio_render.spec").read_text(encoding="utf-8")
        excluded = spec.split("excludes=[")[1].split("]")[0]
        for name in ("QtWebEngine", "QtWebChannel", "QtQuick", "QtQml"):
            self.assertNotIn(name, excluded)
        import PySide6.QtWebEngineCore  # noqa: F401
