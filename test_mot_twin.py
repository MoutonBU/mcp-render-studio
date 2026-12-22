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
