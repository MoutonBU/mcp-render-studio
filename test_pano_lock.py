import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import threading

import numpy as np
from PIL import Image
import pano360 as p
import pano_lock as lock
import scene_lock as sl


class GeometryTests(TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.ref = str(self.root/"approved.png")
        Image.new("RGB",(128,128),"grey").save(self.ref)
        verts = np.array([[-4,-4,2],[4,-4,2],[4,4,2],[-4,4,2]],np.float32)
        faces = np.array([[0,1,2],[2,3,0]],np.int32)
        self.cad = (verts,faces,np.full((2,3),120,np.uint8)),"room:test",np.zeros(3),np.eye(3)
        self.stop = threading.Event()
        sl.save_view(self.ref,"room:test",np.full((128,128),2.),np.zeros(3),np.eye(3),108)

    def test_occlusion(self):
        view = sl.native(self.ref)
        self.assertTrue(lock.visible(view,view).all())
        near = sl.View(view.scene,np.ones((128,128)),view.eye,view.axes,108)
        self.assertFalse(lock.visible(view,near).any())

    def test_change_camera_or_quality(self):
        key = lock.signature(self.cad,128,[self.ref])
        self.assertNotEqual(key,lock.signature(self.cad,256,[self.ref]))
        self.cad[2][0] += .1
        self.assertNotEqual(key,lock.signature(self.cad,128,[self.ref]))

    def test_restore_and_approval(self):
        def scan():
            return lock.scan(self.cad,[self.ref],128,self.root,self.stop,lambda s:None)
        with patch("fusion_cuda.program",side_effect=OSError()):
            state = scan()
        self.assertEqual(state["faces"][0]["percent"],100)
        self.assertEqual(state["faces"][2]["percent"],0)
        face = state["faces"][0]
        face["candidate"] = str(self.root/"take.png")
        Image.new("RGB",(128,128)).save(face["candidate"])
        lock.accept(state,0)
        first = face["accepted"]
        face["candidate"] = self.ref
        lock.save(state)
        with patch("pano_job.capture",side_effect=AssertionError()):
            self.assertEqual(lock.approved(scan()),{0:first})
        with self.assertRaises(ValueError):
            lock.finish(state,512,print)

    def test_semantic_suggestions_and_manual_precedence(self):
        import pano_review
        state = dict(root=str(self.root),refs=[self.ref,self.ref],faces=[dict(scores=[0,0],percent=0) for _ in p.NAMES])
        for name in p.NAMES:
            folder = self.root/name
            folder.mkdir()
            Image.new("RGB",(128,128)).save(folder/"view.png")
        with patch("node_angle.ask",return_value='['+','.join(['[2,"partial"]']*6)+']'):
            pano_review.semantic(state,"mock")
        f = state["faces"][0]
        self.assertEqual(lock.best(f),1)
        f["assigned"] = 0
        self.assertEqual(lock.best(f),0)
