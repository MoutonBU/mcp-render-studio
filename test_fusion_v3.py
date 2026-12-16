import unittest
from unittest.mock import patch

import numpy as np

import fusion_reference as fusion
import h3_ranking as ranking


class FusionTests(unittest.TestCase):
    def test_motion(self):
        a = np.ones((6,8,2),np.float32)
        self.assertIsNone(fusion.compose_motion(a,None,160,96))
        self.assertTrue((fusion.compose_motion(a,a,160,96)[2,2]==2).all())
        self.assertTrue((fusion.compose_motion(a,-4*a,160,96)[2,2]==1000).all())

    def window(self,cut=None):
        z = np.zeros((6,8,2),np.float32)
        pairs = [(None,None) if i==cut else (z,z) for i in range(1,6)]
        win = fusion.Window(160,96,None)
        with patch.object(fusion,"motion_pair",side_effect=pairs):
            out = [win.add(np.full(160*96,i,np.uint8),None) for i in range(6)]
        while win.frames:
            out.append(win.pop())
        return [sorted(int(n[0].flat[0]) for n in item[1][1]) for item in out if item]

    def test_window(self):
        self.assertEqual(self.window(),[[1,2],[0,2,3],[0,1,3,4],[1,2,4,5],[2,3,5],[3,4]])

    def test_cut(self):
        self.assertEqual(self.window(3),[[1,2],[0,2],[0,1],[4,5],[3,5],[3,4]])


class RankingTests(unittest.TestCase):
    def test_common_scores(self):
        takes = [dict(seed=1,quality=dict(detail=50,motion=100,reference=100)),
                 dict(seed=2,quality=dict(detail=70)),dict(seed=3,quality={})]
        ranking.rank(takes)
        self.assertEqual([t["seed"] for t in takes],[1,2,3])
        self.assertEqual([t.get("rank") for t in takes],[2,1,None])
        self.assertEqual(takes[0]["score"],50)
        ranking.rank(takes[:1])
        self.assertNotIn("rank",takes[0])

    def test_jitter(self):
        img = np.random.default_rng(6).integers(0,256,(180,320),dtype=np.uint8)
        left,right = (np.roll(img,x,axis=1) for x in (-2,2))
        self.assertGreater(ranking.stability(left,img,right),ranking.stability(left,img,left))

    def test_failed_decode(self):
        with patch.object(ranking.cv,"VideoCapture",side_effect=ranking.cv.error()):
            self.assertEqual(ranking.Rater([]).measure("bad"),{})
