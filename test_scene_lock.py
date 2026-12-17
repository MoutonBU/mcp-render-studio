import unittest
from types import SimpleNamespace
from tempfile import TemporaryDirectory
from pathlib import Path

import numpy as np
from PIL import Image

import scene_detail as detail
import scene_lock as sl


class SceneTests(unittest.TestCase):
    def setUp(self):
        self.folder = TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.pic = Path(self.folder.name)/"view.png"
        Image.new("RGB",(200,100)).save(self.pic)
        self.z = np.full((100,200),4.,np.float32)
        self.view = sl.View("room",self.z,np.zeros(3),np.eye(3),90)

    def test_move_and_hide(self):
        a = self.view.lift(.5,.5)
        np.testing.assert_allclose(a,[0,0,4])
        v = sl.View("room",self.z,[1,0,0],np.eye(3),90)
        np.testing.assert_allclose(v.project(a),(.375,.5))
        self.z[50,75] = 2
        self.assertIsNone(v.project(a))
        self.assertIsNone(v.project([0,0,-1]))
        self.assertIsNone(v.project([30,0,1]))

    def test_projection_keeps_subject(self):
        rgb = np.zeros((100,200,3),np.uint8)
        rgb[40:60,90:110,0] = 255
        self.z[40:60,90:110] = 2
        eye,axes,anchor = detail.orbit(self.view,(.45,.4,.1,.2),8,6,0,False)
        self.assertGreater(eye[0],0)
        self.assertLess(eye[1],0)
        im,z = detail.project(self.view,rgb,eye,axes)
        self.assertEqual(im[50,100,0],255)
        self.assertTrue(np.isfinite(z[50,100]))
        np.testing.assert_allclose(axes@(anchor-eye),[0,0,2],atol=1e-6)
        original,depth = detail.project(self.view,rgb,np.zeros(3),np.eye(3))
        np.testing.assert_array_equal(original,rgb)
        np.testing.assert_array_equal(depth,self.z)

    def test_registration(self):
        rng = np.random.default_rng(9)
        xyz = rng.uniform([-1,-.7,2.5],[1,.7,3.8],(16,3))
        uv = [self.view.project(p) for p in xyz]
        pose = sl.align(xyz,uv,2,90)
        np.testing.assert_allclose(pose["eye"],0,atol=1e-5)
        with self.assertRaises(ValueError):
            sl.align(xyz[:4],uv[:4],2,90)
        with self.assertRaises(ValueError):
            sl.align([[x,y,2] for x,y,z in xyz],uv,2,90)

    def test_camera_prompt_and_identity(self):
        sl.save_view(self.pic,"room",self.z,np.zeros(3),np.eye(3),90)
        self.assertEqual(sl.native(self.pic).scene,"room")
        state = dict(enabled=True,scene="room",pins=[dict(name="Tap",xyz=[0,0,4])])
        pics = [SimpleNamespace(path=self.pic),SimpleNamespace(depth=True)]
        hint = sl.prompt(state,pics)
        self.assertIn("Tap",hint)
        self.assertIn("x 50.00%",hint)
        self.assertIn("Picture 2 is target depth",hint)
        self.assertEqual(sl.prompt({},pics),"")
        other = Path(self.folder.name)/"output.png"
        Image.new("RGB",(400,200)).save(other)
        sl.inherit(self.pic,[other])
        self.assertIsNotNone(sl.native(other))
        Image.new("RGB",(40,40)).save(self.pic)
        self.assertIsNone(sl.native(self.pic))
        with self.assertRaises(ValueError):
            sl.prompt(state,pics)

    def test_new_angle_from_saved_camera(self):
        sl.save_view(self.pic,"site",self.z,np.zeros(3),np.eye(3),90)
        result = detail.build(self.pic,self.folder.name,(.35,.3,.2,.2),3,2,0,False,65,
                              "garden light","Keep bushes",lambda _:None)
        shot,depth,text,share,measured = result
        self.assertTrue(measured)
        self.assertIn("garden light",text)
        self.assertGreater(share,.75)
        self.assertEqual(sl.native(shot).scene,"site")
        with Image.open(depth) as im:
            self.assertEqual(im.size,(200,100))

    def test_arrow_camera_modes(self):
        side,up = detail.arrow_angles((.2,.7),(.45,.3),2)
        self.assertEqual((side,up),(5,4))
        eye,axes = detail.direct(self.view,side,up,0,"move")
        self.assertTrue(eye[0]>0 and eye[1]<0 and eye[2]==0)
        np.testing.assert_allclose(axes,self.view.axes)
        eye,axes = detail.direct(self.view,side,up,0,"turn")
        np.testing.assert_allclose(eye,self.view.eye)
        self.assertTrue(axes[2,0]>0 and axes[2,1]<0)
        np.testing.assert_allclose(axes@axes.T,np.eye(3),atol=1.e-7)

    def test_travel_distance_and_direction(self):
        near,_ = detail.direct(self.view,0,0,0,"travel",((.65,.45),(.75,.25)))
        far,_ = detail.direct(self.view,0,0,0,"travel",((.25,.7),(.75,.25)))
        self.assertGreater(far[2],near[2])
        np.testing.assert_allclose(far/far[2],[.5,-.25,1])
        with self.assertRaises(ValueError):
            detail.direct(self.view,0,0,0,"travel")

    def test_arrow_only_guide(self):
        sl.save_view(self.pic,"site",self.z,np.zeros(3),np.eye(3),90)
        shot,depth,text,share,measured = detail.build(
            self.pic,self.folder.name,None,0,0,0,False,65,"","",lambda _:None,
            mode="travel",arrow=((.5,.8),(.55,.4)))
        self.assertIn("advances toward x 55.0%",text)
        self.assertNotIn("selected detail",text)
        self.assertGreater(sl.native(shot).eye[2],0)
        self.assertTrue(measured)
