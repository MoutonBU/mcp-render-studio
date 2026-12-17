import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
import numpy as np
from PIL import Image
import scene_lock as sl
import scene_memory as sm


class MemoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.a = self.root/"original.png"
        self.b = self.root/"room_shot_018.png"
        for p in (self.a,self.b):
            Image.new("RGB",(200,100)).save(p)
        self.raw = json.dumps([
            dict(name="chair",finish="oak",box_2d=[150,350,600,650],anchor_yx=[500,500]),
            dict(name="chair",box_2d=[100,700,600,950],anchor_yx=[500,800]),
            dict(name="bad",box_2d=[100,20,200,9999])])
        self.items = sm.parse(self.raw)

    def test_scan_once_until_image_changes(self):
        ask = Mock(return_value=self.raw)
        for path in (self.a,self.b):
            sm.scan(path,self.root,ask,Mock())
        self.assertEqual(ask.call_count,1)
        Image.new("RGB",(200,100),"red").save(self.a)
        sm.scan(self.a,self.root,ask,Mock())
        self.assertEqual(ask.call_count,2)

    def test_invalid_response_not_saved(self):
        with self.assertRaises(ValueError):
            sm.scan(self.a,self.root,lambda:"[]",Mock())
        self.assertFalse(list(self.root.glob("*.json")))
        self.assertEqual([o["name"] for o in self.items],["chair","chair 2"])
        self.assertEqual(self.items[1]["uv"],[.8,.5])

    def test_project_and_occlude(self):
        z = np.full((100,200),4.)
        sl.save_view(self.a,"site",z,[0,0,0],np.eye(3),90)
        z[:,125:] = 1.
        sl.save_view(self.b,"site",z,[1,0,0],np.eye(3),90)
        placed = sm.locate(self.items,self.a,self.b)
        np.testing.assert_allclose(placed[0]["target"],[.375,.5])
        self.assertEqual(placed[1]["status"],"hidden")
        state = dict(memory=True,object_target=sl.identity(self.b),objects=placed)
        self.assertIn("37.5%",sm.for_shot(state,self.b))
        self.assertEqual(sm.for_shot(state,self.a),"")
        self.assertNotIn("xyz",self.items[0])

    def test_dense_map_matches_source(self):
        y,x = np.indices((100,200))
        mp = self.root/"room_map_018.npz"
        np.savez(mp,ref=str(self.a),W=200,H=100,RW=200,RH=100,px=x+50,py=y,
                 cz=np.ones_like(x),keep=np.ones_like(x,dtype=bool))
        placed = sm.locate(self.items,self.a,self.b)
        np.testing.assert_allclose(placed[0]["target"],[.75,.5])
        self.assertEqual(placed[1]["status"],"hidden")
        self.assertIsNone(sm.mapping(self.b,self.b))

    def test_no_registration_no_coordinates(self):
        rows = sm.locate(self.items,self.a,self.b)
        self.assertEqual(rows[0]["status"],"unmatched")
        self.assertNotIn("target x",sm.guidance(rows))
        self.assertIn("oak",sm.guidance(rows))

    def test_screenshot_fit(self):
        rng = np.random.default_rng(2)
        rgb = rng.integers(0,256,(360,640,3),dtype=np.uint8)
        for p in (self.a,self.b):
            Image.fromarray(rgb).save(p)
        z = rng.uniform(3.,6.,(360,640))
        sl.save_view(self.a,"room",z,[0,0,0],np.eye(3),60)
        placed = sm.locate(self.items,self.a,self.b)
        self.assertTrue(placed[0]["estimated"])
        np.testing.assert_allclose(placed[0]["target"],[.5,.5],atol=.005)
