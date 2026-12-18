import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image

import scene_lock as sl
import scene_match
import scene_memory as sm
import scene_v2 as v2


class MemoryTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.a,self.b,self.target = [Path(folder.name)/p for p in ("a.png","b.png","target.png")]
        for path in (self.a,self.b,self.target):
            Image.new("RGB",(160,100),(150,120,90)).save(path)
        self.view = sl.View("house",np.full((100,160),4.),[0,0,0],np.eye(3),90)

    def row(self,path,x):
        item = dict(kind="chair",name="chair",box=[x-.1,.3,x+.1,.6],uv=[x,.6],
                    finish="oak",support="floor",status="projected",target=[x,.6],estimated=False)
        item["style"] = v2.describe(path,[item],self.view)
        return item

    def test_geometry_and_palette(self):
        row = self.row(self.a,.5)
        self.assertAlmostEqual(row["xyz"][2],4)
        self.assertGreater(row["extent"][0],0)
        self.assertEqual(row["swatch"],"#96785a")
        self.assertIn("white balance",sm.guidance([row]))
        json.dumps(row,allow_nan=False)

    def test_merge_separate_instances(self):
        objects = [self.row(self.a,.5)]
        v2.merge(objects,[self.row(self.b,.5),self.row(self.b,.84)])
        self.assertEqual(len(objects),2)
        self.assertNotEqual(objects[0]["uid"],objects[1]["uid"])
        self.assertNotEqual(objects[0]["name"],objects[1]["name"])

    def test_adjustments_stay_on_camera(self):
        item = self.row(self.a,.4)
        state = dict(placements=dict(camera=sl.identity(self.target),points={item["uid"]:[.6,.8]}))
        v2.apply_positions([item],state,self.b)
        self.assertNotIn("manual",item)
        v2.apply_positions([item],state,self.target)
        self.assertIn("manual | target x 60.0%",sm.guidance([item]))

    def test_camera_sidecar_invalidates_cache(self):
        def key():
            return v2.cache_key([], [self.a],self.target,{})
        first = key()
        sl.save_view(self.target,"house",self.view.z,[0,0,0],np.eye(3),90)
        self.assertNotEqual(first,key())

    def test_reciprocal_matching_and_fallback(self):
        a = np.random.default_rng(42).random((380,128),dtype=np.float32)
        b = a[::-1].copy()
        with patch("scene_match.gpu",side_effect=OSError()),patch("fusion_cuda.program",return_value=b""):
            expected = scene_match.match(a,b)
        self.assertEqual(len(expected),len(a))
        self.assertEqual(scene_match.match(a,b),expected)

    def test_cache_keeps_manual_edits_private(self):
        row = self.row(self.a,.4)
        self.assertEqual(v2.cache_key([],[],self.target,{}),
                         v2.cache_key([],[],self.target,{"placements":{row["uid"]:[.7,.5]}}))
        self.assertNotEqual(v2.cache_key([],[],self.target,{}),
                            v2.cache_key([],[],self.target,{"fov":45}))
