import unittest
import numpy as np
import cv2 as cv
from fusion_reference import SurfaceTracker, SurfaceBlend
from mot_enhance import settings


class SurfaceTests(unittest.TestCase):
    def test_saved_option(self):
        for mode in (2,3):
            for enabled in (True,False):
                self.assertEqual(settings(dict(mode=mode,drift=enabled))["drift"],enabled)

    def test_motion_and_cut(self):
        rng = np.random.default_rng(42)
        y = cv.GaussianBlur(rng.integers(0,256,(270,480),np.uint8),(3,3),0)
        tracker = SurfaceTracker(480,270,24)
        self.assertIsNone(tracker.track(y))
        patch = tracker.track(np.roll(y,2,axis=1))
        self.assertTrue(np.array_equal(patch[0],y))
        self.assertFalse(patch[0].flags.writeable)
        self.assertEqual(patch[3],-2)
        self.assertAlmostEqual(np.median(patch[2][8:-8,8:-8,0]),-2,delta=.2)
        self.assertIsNone(tracker.track(np.zeros_like(y)))

    def test_handoff_and_cut(self):
        rng = np.random.default_rng(42)
        y = cv.GaussianBlur(rng.integers(0,256,(180,320),np.uint8),(3,3),0)
        blend = SurfaceBlend(320,180,24)
        self.assertEqual(blend.patches(y),[])
        life = blend.current.life
        for i in range(1,life+1):
            patches = blend.patches(np.roll(y,i,axis=1))
            self.assertAlmostEqual(sum(p[-1] for p in patches),1.)
            if life-4<i<life:
                self.assertEqual(len(patches),2)
        self.assertEqual(blend.patches(np.zeros_like(y)),[])
        self.assertIsNone(blend.next)

    def test_flat_scene(self):
        tracker = SurfaceTracker(320,180,24)
        for _ in range(3):
            self.assertIsNone(tracker.track(np.full((180,320),86,np.uint8)))
