import json
import tempfile
import unittest
from pathlib import Path
from projects import Projects
from mot_scene import save_scene,restore,Twin


class SceneTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.projects = Projects(tmp.name)
        self.store = Path(self.projects.workspace())
        self.store.write_text(json.dumps(dict(nodes=[dict(id=1,path="a.png")],queue_active=1,pending_cards=[1])))
        self.scene = self.store.with_name("Sample.motscene")
        for value in ("oak","steel"):
            Twin(self.store).approve("material","finish",dict(value=value))
        save_scene(self.store,self.scene)

    def test_copy(self):
        pid = restore(self.projects,self.scene)
        dest = Path(self.projects.workspace(pid))
        self.assertNotEqual(dest,self.store)
        self.assertEqual(Twin(dest).records(True),Twin(self.store).records(True))
        data = json.loads(dest.read_bytes())
        self.assertEqual(data["nodes"][0]["path"],"a.png")
        self.assertFalse(data["pending_cards"])
        self.assertTrue(data["queue_paused"])
        self.assertEqual(json.loads(self.store.read_bytes())["queue_active"],1)

    def test_removed_project_preserved(self):
        pid = restore(self.projects,self.scene)
        dest = Path(self.projects.workspace(pid))
        self.projects.remove(pid)
        self.assertNotEqual(pid,restore(self.projects,self.scene))
        self.assertTrue(dest.exists())

    def test_version(self):
        self.scene.write_text('{"version":2,"format":"MOT Scene"}')
        with self.assertRaises(ValueError):
            restore(self.projects,self.scene)

    def test_transfer(self):
        import numpy as np
        import scene_lock as sl
        from PIL import Image
        import shutil
        from zipfile import ZipFile
        root = self.store.parent/"originals"
        a,b = [root/d/"view.png" for d in ("a","b")]
        for i,path in enumerate((a,b)):
            path.parent.mkdir(parents=True)
            Image.new("RGB",(4,4),(i,50,80)).save(path)
        sl.save_view(a,"site:demo",np.ones((4,4)),[0,0,0],np.eye(3),80)
        self.store.write_text(json.dumps(dict(nodes=[dict(id=1,path=str(a),history=[str(a),str(b)])])))
        Twin(self.store).approve("view","approved",dict(path=str(a)))
        save_scene(self.store,self.scene,portable=True)
        with ZipFile(self.scene) as z:
            self.assertEqual(len(z.namelist()),4)
        shutil.rmtree(root)
        with tempfile.TemporaryDirectory() as other:
            projects = Projects(other)
            dest = Path(projects.workspace(restore(projects,self.scene)))
            card = json.loads(dest.read_bytes())["nodes"][0]
            restored = Path(card["path"])
            self.assertEqual(restored,Path(card["history"][0]))
            self.assertEqual(Twin(dest).records()[0]["payload"]["path"],str(restored))
            self.assertEqual(sl.native(restored).scene,"site:demo")
            self.assertEqual([Image.open(p).getpixel((0,0))[0] for p in card["history"]],[0,1])

    def test_missing_media(self):
        old = self.scene.read_bytes()
        with self.assertRaises(ValueError):
            save_scene(self.store,self.scene,portable=True)
        self.assertEqual(old,self.scene.read_bytes())

    def test_invalid_archive(self):
        from zipfile import ZipFile
        with ZipFile(self.scene,"w") as z:
            z.writestr("scene.json",json.dumps(dict(media=["../bad.png"])))
        with self.assertRaises(ValueError):
            restore(self.projects,self.scene)
        self.assertFalse(list(self.store.parent.glob("scene-media-*")))
