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
