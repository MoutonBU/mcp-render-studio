"""The folder through which MOT Flora and this program talk: what it may put here, and the scene of MOT Forge going back."""
import os
import tempfile
import time
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

import flora_link as f

HERE = Path(__file__).resolve().parent


class Window:
    def __init__(self):
        self.specs = [{"name": "Box_01", "pos": [0, 0, 0], "visible": True}]

    def _scene_parts(self, camera):
        return [dict(s) for s in self.specs], []


class Engine:
    def __init__(self):
        self.asked, self.stopped, self.bad = [], 0, ""

    def available(self):
        return True

    def request(self, msg, done, key=None):
        self.asked.append(msg)
        if self.bad:
            return done({"ok": False, "error": "RuntimeError: " + self.bad})
        Path(msg["path"]).write_bytes(b"glTF%d" % len(self.asked))
        done({"ok": True})

    def stop(self):
        self.stopped += 1


class FloraLinkTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.box = self.dir / "link"
        os.environ["MOT_FLORA_LINK"] = str(self.box)
        self.forge, self.work, self.said, self.win, self.opens, self.engine = [], [], [], None, 0, Engine()
        self.link = f.FloraLink(None, str(self.dir / "sent"), self.forge.append, self.work.append, lambda: self.win, self.open, self.said.append, self.engine)

    def tearDown(self):
        self.link.stop()
        os.environ.pop("MOT_FLORA_LINK", None)
        self.tmp.cleanup()

    def open(self):
        self.opens += 1
        self.win = Window()

    def post(self, n, to, name, data=b"1", file=None):
        (self.box / "inbox" / n).mkdir(parents=True)
        (self.box / "inbox" / n / name).write_bytes(data)
        f.put(str(self.box / "inbox" / (n + ".json")), {"to": to, "file": file or name})

    def state(self):
        return f.get(str(self.box / "forge" / "state.json"))

    def test_takes_what_was_sent(self):
        self.post("a", "forge", "my plant.glb", b"glTF")
        self.post("b", "work", "view.png")
        self.link.look()
        self.assertTrue((self.box / "render.json").exists())
        self.assertEqual(Path(self.forge[0]).read_bytes(), b"glTF")
        self.assertEqual(Path(self.forge[0]).parent, self.dir / "sent")
        self.assertEqual(len(self.work), 1)
        self.assertEqual(os.listdir(self.box / "inbox"), [])
        self.post("c", "forge", "my plant.glb", b"glTF2")          # the same name again: the first file stays, an open scene uses it
        self.link.look()
        self.assertNotEqual(self.forge[0], self.forge[1])
        self.assertEqual(Path(self.forge[0]).read_bytes(), b"glTF")

    def test_only_models_and_pictures_from_its_own_folder(self):
        (self.dir / "secret.glb").write_bytes(b"x")
        self.post("a", "forge", "a.glb", file="../../../secret.glb")
        self.post("b", "work", "a.exe")
        self.post("c", "elsewhere", "a.glb")
        self.link.look()
        self.assertEqual((self.forge, self.work), ([], []))
        self.assertTrue((self.dir / "secret.glb").exists())
        self.assertEqual(os.listdir(self.box / "inbox"), [])

    def test_one_bad_file_does_not_stop_the_next(self):
        self.link.to["forge"] = lambda path: 1 / 0
        self.post("a", "forge", "a.glb")
        self.post("b", "work", "b.png")
        self.link.look()
        self.assertEqual(len(self.work), 1)
        self.assertTrue(any("could not be placed" in t for t in self.said))

    def test_scene_goes_to_flora(self):
        self.link.look()
        self.assertEqual(self.opens, 0)                              # nothing asked, nothing opened
        begin = time.time()
        f.put(str(self.box / "want.json"), {"open": begin})
        for _ in range(4):
            self.link.look()
        self.assertEqual((self.opens, len(self.engine.asked)), (1, 1))
        one = self.state()
        self.assertTrue(one["time"] >= begin and not one["empty"] and not one["error"])
        self.assertEqual((self.box / "forge" / "scene.glb").read_bytes(), b"glTF1")
        self.win.specs[0]["pos"] = [2, 0, 0]
        self.link.look()
        self.assertEqual(len(self.engine.asked), 1)                  # still being moved
        self.link.look()
        self.assertGreater(self.state()["n"], one["n"])
        self.win = None                                              # closed by the user: it stays closed until the button is pressed again
        self.link.look()
        self.assertEqual(self.opens, 1)
        f.put(str(self.box / "want.json"), {"open": begin + 1})
        for _ in range(3):
            self.link.look()
        self.assertEqual((self.opens, len(self.engine.asked)), (2, 3))
        self.win.specs = []
        for _ in range(3):
            self.link.look()
        self.assertTrue(self.state()["empty"])
        os.utime(self.box / "want.json", (time.time() - 60,) * 2)    # MOT Flora is gone
        self.link.used = time.time() - 500
        self.link.look()
        self.assertIsNone(self.link.engine)
        self.assertEqual(self.engine.stopped, 1)

    def test_says_what_is_wrong(self):
        self.engine.bad = "There is no mesh in it"
        f.put(str(self.box / "want.json"), {"open": time.time()})
        for _ in range(4):
            self.link.look()
        self.assertIn("There is no mesh in it", self.state()["error"])
        self.assertEqual(len(self.engine.asked), 1)

    def test_engine_that_never_answers(self):
        self.engine.request = lambda msg, done, key=None: setattr(self.engine, "state", "off")
        f.put(str(self.box / "want.json"), {"open": time.time()})
        for _ in range(5):
            self.link.look()
        self.assertIn("did not start", self.state()["error"])
        self.assertFalse(self.link.reading)

    def test_engine_knows_the_command(self):
        self.assertIn('c == "scene_glb"', (HERE / "mot_fusion" / "engine_server.py").read_text(encoding="utf-8"))
        main = (HERE / "mot_studio_render.py").read_text(encoding="utf-8")
        self.assertIn("flora_link.install(self, DATA_DIR)", main)
        self.assertIn("self.flora_link.stop()", main)


if __name__ == "__main__":
    unittest.main()
