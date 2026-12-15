import unittest
from unittest.mock import patch
import numpy as np
import mot_detail as md


class Frames:
    def __init__(self, values):
        self.values = iter(values)
        self.closed = False

    def read(self):
        item = next(self.values,None)
        return (False,None) if item is None else (True,np.full((4,4,3),item,np.uint8))

    def release(self):
        self.closed = True


class DetailTests(unittest.TestCase):
    def test_crossfade_matches_frame_numbers(self):
        a,b = Frames([0,10,20,30,40]),Frames([20,30,40,50,60])
        with patch.object(md.cv,"VideoCapture",side_effect=[a,b]):
            reader = md.Sections([(0,5,"a"),(2,7,"b")])
            self.assertEqual([int(reader.read()[1][0,0,0]) for _ in range(7)],list(range(0,70,10)))
            self.assertTrue(a.closed and b.closed)

    def test_unsupported_edge_is_limited(self):
        original = np.full((64,64),120,np.float32)
        predicted = original.copy()
        predicted[16:48,16:48] = 230
        self.assertLessEqual(np.abs(md.detail(original,predicted)).max(),4)

    def test_hard_cut_rejects_previous_frame(self):
        def sample(value):
            y = np.full((96,96),value,np.float32)
            return None,y,np.full((32,32),value,np.uint8),np.zeros_like(y)
        grid = np.stack(np.meshgrid(np.arange(96,dtype=np.float32),np.arange(96,dtype=np.float32)),axis=-1)
        flow = md.cv.DISOpticalFlow_create(md.cv.DISOPTICAL_FLOW_PRESET_FAST)
        weight,_,_ = md.align(flow,grid,sample(200),sample(50))
        self.assertEqual(weight.max(),0)

    def test_transition_gradually_replaces_old_prediction(self):
        a,b = Frames([0]*6),Frames([100]*6)
        with patch.object(md.cv,"VideoCapture",side_effect=[a,b]):
            reader = md.Sections([(0,6,"a"),(2,8,"b")])
            values = [int(reader.read()[1][0,0,0]) for _ in range(8)]
            self.assertEqual(values,[0,0,10,35,65,90,100,100])

    def test_cancel_before_decoding(self):
        with patch.object(md.cv,"VideoCapture") as decoder:
            with self.assertRaisesRegex(RuntimeError,"Stopped"):
                md.render("ffmpeg","input",[],"output",(64,64),24,2,print,lambda:True)
            decoder.assert_not_called()
