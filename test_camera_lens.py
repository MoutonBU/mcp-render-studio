import math
from pathlib import Path
import tempfile
import unittest
import cv2
import numpy as np
from PIL import Image
import camera_lens as lens
import scene_lock


class LensTests(unittest.TestCase):
    def test_receding_edges(self):
        for angle in (45,65,90):
            gray = np.zeros((720,1200),np.uint8)
            f = 600/math.tan(math.radians(angle/2))
            for dx in (-1,1):
                for y in range(80,681,80):
                    end = (600+dx*420,round(y+(360-y)*420/f))
                    cv2.line(gray,(600,y),end,255,3,cv2.LINE_AA)
            self.assertAlmostEqual(lens.perspective(gray),angle,delta=1.5)

    def test_insufficient_evidence(self):
        gray = np.zeros((400,600),np.uint8)
        with self.assertRaises(ValueError):
            lens.perspective(gray)
        gray[::25]=255
        with self.assertRaises(ValueError):
            lens.perspective(gray)

    def test_metadata_and_saved_camera(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root)/"test.jpg"
            tags = Image.Exif()
            tags[41989] = 36
            Image.new("RGB",(300,200)).save(path,exif=tags)
            self.assertAlmostEqual(lens.estimate(path)[0],53.13,places=2)
            scene_lock.save_view(path,"room:1",np.ones((2,3)),[0,0,0],np.eye(3),71)
            self.assertAlmostEqual(lens.estimate(path)[0],71)
