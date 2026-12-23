import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image
import scene_lock as sl
import angle_check
import object_lock
from angle_projection import project,angle_png


class ObjectTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.a,self.b = [self.folder/name for name in ("a.png","b.png")]
        self.z = np.full((10,10),5.)
        self.base = np.zeros((10,10,3),np.uint8)
        for p,colour,z in [(self.a,"blue",self.z),(self.b,"red",self.z+.03)]:
            Image.new("RGB",(10,10),colour).save(p)
            sl.save_view(p,"room:a",z,[0,0,0],np.eye(3),90)
        self.target = sl.native(self.a)
        self.locks = [dict(name="Chair",image=object_lock.fingerprint(self.b),
                           points=[[.2,.2],[.6,.2],[.6,.6],[.2,.6]])]

    def test_priority_and_occlusion(self):
        self.target.z[4,4] = 2
        for paths in ([self.a,self.b],[self.b,self.a]):
            owners = np.zeros((10,10),np.uint16)
            rgb,_ = project(self.base,self.target,paths,locks=self.locks,owners=owners)
            self.assertEqual(owners[4,4],0)
            self.assertEqual(owners[3,3],1)
            self.assertEqual(rgb[3,3,0],255)
            self.assertEqual(rgb[0,0,2],255)
            self.assertIn("Chair",object_lock.describe(owners,self.locks))

    def test_changed_source(self):
        Image.new("RGB",(10,10),"yellow").save(self.b)
        sl.save_view(self.b,"room:a",self.z,[0,0,0],np.eye(3),90)
        notes = []
        angle_png(self.a,self.a.read_bytes(),[self.b],self.locks,notes)
        self.assertFalse("".join(notes))

    def test_preview(self):
        angle_check.angle(self.a,[self.b],self.folder,self.locks)
        with Image.open(self.folder/"object-1.png") as mask:
            self.assertGreater(mask.getpixel((3,3)),0)
            self.assertEqual(mask.getpixel((0,0)),0)
        notes = []
        angle_png(self.a,self.a.read_bytes(),[self.b],self.locks,notes)
        self.assertIn("Chair",notes[0])
