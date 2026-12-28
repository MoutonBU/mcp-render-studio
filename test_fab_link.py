"""The live link to Megascans: what Fab and Quixel Bridge send, and what must never be taken."""
import json
import os
import socket
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path

import fab_link as f


def png(path, size=(8, 8), color=(40, 90, 30, 255)):
    from PIL import Image
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", size, color).save(path)
    return str(path)


def wait(what, seconds=6):
    end = time.time() + seconds
    while time.time() < end:
        if what():
            return True
        time.sleep(.02)
    return False


class FabTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.got, self.said = [], []
        self.link = f.Link(str(self.dir / "files"), self.got.append, self.said.append, "1.2.3", ports=(0, 0), spare=0, downloads=str(self.dir / "down"))

    def tearDown(self):
        self.link.stop()
        self.tmp.cleanup()

    def test_names(self):
        for name, slot in {"T_vkhkbcdga_2K_B-O.png": "albedo", "T_vkhkbcdga_4K_N.png": "normal", "sfeoG_4K_Albedo.jpg": "albedo", "sfeoG_4K_Opacity.jpg": "opacity",
                           "wdvlditia_2K_Translucency.jpg": "trans", "wdvlditia_2K_Displacement.jpg": "height", "Banana_Leaf_Roughness_LOD0.jpg": "gloss", "x_4K_Cavity.jpg": "-",
                           "Aset_plant_preview.png": "-", "bark_BaseColor.png": "albedo", "bark_base_color_4k.png": "albedo", "tdcnajdva_4K_Normal_LOD0.jpg": "normal"}.items():
            self.assertEqual(f.slot_of(name)[0], slot, name)
        self.assertEqual(f.slot_of("T_x_4K_ORT.png"), ("albedo", "ort"))
        self.assertEqual(f.slot_of("a.png")[0], "")
        self.assertEqual(f.slot_of("0001.png", "opacity")[0], "opacity")

    def plant(self, d="Banana_Plant"):
        for s in ("Albedo", "Opacity", "Normal", "Roughness"):
            png(self.dir / d / "Textures" / "Atlas" / ("abc_2K_%s.png" % s))
            png(self.dir / d / "Textures" / "Atlas" / ("abc_4K_%s.png" % s), (16, 16))
            png(self.dir / d / "Textures" / "Billboard" / ("abc_8K_%s.png" % s))
        for n in ("Var1/Var1_LOD0.fbx", "Var1/Var1_LOD1.fbx", "Var2/Var2_LOD1.fbx", "Var2/Var2_LOD0.fbx"):
            p = self.dir / d / n
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"x")
        return self.dir / d

    def send(self, data, port):
        with socket.create_connection(("127.0.0.1", port), 3) as s:
            s.sendall(data)

    def test_live(self):
        """ping gets the version; an asset arrives sorted; the launcher hears that it went well"""
        d, back, heard = self.plant(), socket.create_server(("127.0.0.1", 0)), []

        def launcher():
            c, _ = back.accept()
            heard.append(c.recv(4096))
            c.close()
        threading.Thread(target=launcher, daemon=True).start()
        port = self.link.start()["fab"]
        with socket.create_connection(("127.0.0.1", port), 3) as s:
            s.sendall(b"ping")
            self.assertEqual(s.recv(64), b"1.2.3")
        a = d / "Textures" / "Atlas"
        msg = {"id": "7", "metadata": {"launcher": {"listening_port": back.getsockname()[1]}, "fab": {"listing": {"title": "Banana Plant"}}},
               "meshes": [{"file": str(d / "Var1" / "Var1_LOD0.fbx"), "material_index": 0}], "materials": [{"name": "m", "textures": {"albedo": str(a / "abc_4K_Albedo.png"), "opacity": str(a / "abc_4K_Opacity.png")}}]}
        self.send(json.dumps(msg).encode(), port)
        self.assertTrue(wait(lambda: self.got and heard))
        g = self.got[0]
        self.assertEqual((g["name"], g["what"], [m["slot"] for m in g["maps"]]), ("Banana Plant", "plant", ["albedo", "opacity"]))
        self.assertTrue(g["thumb"].startswith("data:image/jpeg"))
        self.assertEqual(json.loads(heard[0].rstrip(b"\0"))["status"], "success")
        back.close()

    def test_bridge_folder(self):
        """Quixel Bridge names the folder; the largest maps and the finest meshes are taken, never the billboard"""
        port = self.link.start()["bridge"]
        self.send(json.dumps([{"id": "abc", "name": "Banana", "type": "3dplant", "path": str(self.plant())}]).encode(), port)
        self.assertTrue(wait(lambda: self.got))
        g = self.got[0]
        self.assertTrue(all("4K" in m["name"] and "Atlas" in m["path"] for m in g["maps"]))
        self.assertEqual([os.path.basename(p) for p in g["meshes"]], ["Var1_LOD0.fbx", "Var2_LOD0.fbx"])

    def test_refused(self):
        """a web page, a network path and rubbish are not taken, and the link lives on"""
        port, d = self.link.start()["fab"], self.plant()
        self.send(b"POST / HTTP/1.1\r\n\r\n" + json.dumps({"path": str(d)}).encode(), port)
        self.send(b"{not json}", port)
        self.send(b"Bye Fab", port)
        self.assertEqual(f.paths_in({"a": "\\\\host\\share\\x.png", "b": "//host/share/x.png", "c": "x.png"}), [])
        self.assertTrue(wait(lambda: self.said))
        self.assertEqual(self.got, [])
        self.send(json.dumps({"name": "Again", "path": str(d)}).encode(), port)
        self.assertTrue(wait(lambda: self.got))

    def test_zip(self):
        """names in a zip cannot leave the folder; Downloads gives only new sets of maps"""
        src, down = self.plant(), self.dir / "down"
        down.mkdir()
        z = down / "old.zip"
        with zipfile.ZipFile(z, "w") as o:
            o.write(src / "Textures/Atlas/abc_2K_Albedo.png", "../../../evil_Albedo.png")
            o.writestr("run.exe", b"x")
        out = f.unpack(str(z), str(self.dir / "files"))
        self.assertEqual([p.name for p in Path(out).rglob("*") if p.is_file()], ["evil_Albedo.png"])
        self.link.watch(True, .05)
        with zipfile.ZipFile(self.dir / "bark.tmp", "w") as o:
            for s in ("Albedo", "Normal", "Roughness"):
                o.write(src / ("Textures/Atlas/abc_2K_%s.png" % s), "oak_bark/oak_bark_2K_%s.png" % s)
        with zipfile.ZipFile(down / "letters.zip", "w") as o:
            o.writestr("a.txt", "x")
        os.replace(self.dir / "bark.tmp", down / "Oak_Bark_2K.zip")
        self.assertTrue(wait(lambda: self.got))
        self.assertEqual((self.got[0]["name"], self.got[0]["what"], len(self.got)), ("Oak Bark", "bark", 1))


if __name__ == "__main__":
    unittest.main()
