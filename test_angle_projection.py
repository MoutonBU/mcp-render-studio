import tempfile
import unittest
from pathlib import Path
import numpy as np
from PIL import Image
import scene_lock as sl
from angle_projection import project, angle_png


class ProjectionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name)/"source.png"
        self.rgb = np.arange(96,dtype=np.uint8).reshape(4,8,3)
        Image.fromarray(self.rgb).save(self.path)
        self.base = np.full_like(self.rgb,200)
        self.z = np.full((4,8),4.,np.float32)
        self.target = sl.View("room:a",self.z.copy(),np.zeros(3),np.eye(3),90)
        self.save()

    def save(self):
        sl.save_view(self.path,"room:a",self.z,np.zeros(3),np.eye(3),90)

    def test_translation(self):
        self.target.eye[0] = 1
        result,mask = project(self.base,self.target,[self.path])
        np.testing.assert_array_equal(result[:,:7],self.rgb[:,1:])
        self.assertFalse(mask[:,7].any())
        self.assertTrue((result[:,7]==200).all())

    def test_occlusion_sky_and_seam(self):
        self.z[0,:3] = [1,8,np.inf]
        self.save()
        self.target.z[0,3:5] = [0,np.inf]
        seam = np.zeros_like(self.z)
        seam[0,5] = .2
        result,mask = project(self.base,self.target,[self.path],seam)
        self.assertEqual(mask.sum(),26)
        self.assertTrue((result[0,:6]==200).all())
        np.testing.assert_array_equal(result[mask],self.rgb[mask])

    def test_missing_stale_and_unrelated(self):
        self.target.scene = "room:b"
        self.assertFalse(project(self.base,self.target,[self.path])[1].any())
        self.target.scene = "room:a"
        self.path.write_bytes(b"changed")
        self.assertFalse(project(self.base,self.target,[self.path])[1].any())
        self.assertIsNone(angle_png("missing",b"",[self.path]))

    def test_reverse_camera(self):
        self.target.axes = np.diag([-1,1,-1])
        self.assertFalse(project(self.base,self.target,[self.path])[1].any())

    def test_inherited_camera_and_resized_render(self):
        dest = self.path.with_name("render.png")
        Image.fromarray(self.rgb).resize((16,8),Image.Resampling.NEAREST).save(dest)
        sl.inherit(self.path,[dest])
        self.assertEqual(angle_png(self.path,self.path.read_bytes(),[dest]),self.path.read_bytes())

    def test_rotated_camera_crosses_strip_boundary(self):
        self.target.axes = np.diag([-1,-1,1])
        base = np.zeros((100,200,3),np.uint8)
        result,mask = project(base,self.target,[self.path])
        self.assertTrue(mask.all())
        np.testing.assert_array_equal(result[12::25,12::25],self.rgb[::-1,::-1])

    def test_best_depth_wins_in_either_order(self):
        second = self.path.with_name("better.png")
        Image.fromarray(self.base).save(second)
        sl.inherit(self.path,[second])
        self.z += .04
        self.save()
        for paths in ([self.path,second],[second,self.path]):
            guide,_ = project(self.rgb,self.target,paths)
            np.testing.assert_array_equal(guide,self.base)

    def test_local_angle_masks(self):
        from angle_check import angle
        dest = self.path.with_name("target.png")
        Image.fromarray(self.base).save(dest)
        sl.save_view(dest,"room:a",self.z,[1,0,0],np.eye(3),90)
        folder,rows = angle(dest,[self.path],dest.parent)
        self.assertEqual(rows,[("Angle",.875)])
        with Image.open(folder/"Angle-repair.png") as im:
            mask = np.asarray(im)
            self.assertTrue(mask[:,-1].all())
            self.assertFalse(mask[:,:-1].any())

    def test_photo_panorama(self):
        from angle_check import panorama
        import threading
        folder,rows = panorama(self.path,[],None,90,64,self.path.parent,threading.Event(),lambda msg:None)
        self.assertEqual(len(rows),6)
        self.assertGreater(rows[0][1],0)
        self.assertEqual(rows[2][1],0)
        self.assertEqual(len(list(folder.glob("*-repair.png"))),6)

    def test_cad_panorama_with_calibrated_capture(self):
        import threading
        from unittest.mock import patch
        from angle_check import panorama
        cad = (None,"room:a",np.zeros(3),np.eye(3))
        with patch("pano_job.capture",return_value=(self.base,None,self.target)) as capture:
            _,rows = panorama(self.path,[],cad,90,8,self.path.parent,threading.Event(),lambda msg:None)
        self.assertEqual(capture.call_count,6)
        self.assertTrue(all(r==1 for _,r in rows))
