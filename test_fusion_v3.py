import unittest
from unittest.mock import patch

import numpy as np

import fusion_reference as fusion
import h3_ranking as ranking


class FusionTests(unittest.TestCase):
    def test_anchor_resets_on_cut_fast_motion_and_age(self):
        sharp = np.random.default_rng(11).integers(0,255,(97,161),np.uint8)
        soft = np.full_like(sharp,110)
        field = np.zeros((96,128,2),np.float32)
        for back,radius in ((None,1),(field,1),(field,4)):
            anchor = fusion.DetailAnchor()
            self.assertIsNone(anchor.track(sharp,None,1))
            for age in range(1,19):
                result = anchor.track(soft,field,4)
                if age<=4:
                    self.assertIsNone(result)
                else:
                    self.assertIs(result[0],sharp)
                    self.assertEqual(result[2],age)
            self.assertIsNone(anchor.track(soft,back,radius))
            self.assertIs(anchor.source,soft)

    def test_anchor_never_crosses_a_cut(self):
        z = np.zeros((96,128,2),np.float32)
        sharp = np.random.default_rng(9).integers(0,255,(96,160),np.uint8)
        soft = np.full_like(sharp,110)
        for back,radius in ((None,1),(z,1)):
            anchor = fusion.DetailAnchor()
            anchor.track(sharp,None,1)
            for _ in range(6):
                anchor.track(soft,z,4)
            self.assertIsNone(anchor.track(soft,back,radius))
            self.assertIs(anchor.source,soft)

    def test_upscale_sizes(self):
        fit = fusion.upscale_size
        self.assertEqual(fit(2304,1312,dict(size=2)),(3794,2160))
        self.assertEqual(fit(720,1280,dict(size=1)),(1080,1920))
        self.assertEqual(fit(1280,720,dict(size=3)),(3840,2160))
        self.assertIsNone(fit(1920,1080,dict(size=1)))
        self.assertIsNone(fit(1920,1080,dict(size=0)))
        self.assertIsNone(fit(1280,720,dict(size=2,restore_size=(1920,1080))))

    def test_motion(self):
        a = np.ones((6,8,2),np.float32)
        self.assertIsNone(fusion.compose_motion(a,None,160,96))
        self.assertTrue((fusion.compose_motion(a,a,160,96)[2,2]==2).all())
        self.assertTrue((fusion.compose_motion(a,-4*a,160,96)[2,2]==1000).all())

    def test_three_step_pan(self):
        a = np.full((6,8,2),4,np.float32)
        for start,end in ((1,2),(2,1)):
            shift = fusion.compose_motion(start*a,end*a,160,96,start,end)
            self.assertTrue((shift[2,2]==12).all())

    def test_full_window(self):
        z = np.zeros((6,8,2),np.float32)
        win = fusion.Window(160,96,None)
        with patch.object(fusion,"motion_pair",return_value=(z,z)):
            for i in range(9):
                ready = win.add(np.full(160*96,i,np.uint8),None)
        frame,(_,neighbors) = ready
        self.assertTrue(frame.flags.writeable)
        self.assertEqual(sorted(n[3] for n in neighbors),[1,1,2,2,3,3,4,4])
        self.assertTrue(all(not n[0].flags.writeable for n in neighbors))

    def test_fast_motion_shortens_window(self):
        fast = np.full((6,8,2),17,np.float32)
        win = fusion.Window(160,96,None)
        with patch.object(fusion,"motion_pair",return_value=(fast,-fast)):
            for i in range(9):
                ready = win.add(np.full(160*96,i,np.uint8),None)
        self.assertEqual([n[3] for n in ready[1][1]],[1,1])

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
        self.assertEqual(self.window(),[[j for j in range(6) if 0<abs(i-j)<=4] for i in range(6)])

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


class NaturalDetailTests(unittest.TestCase):
    def test_combined_reference_and_temporal_limits(self):
        import os
        if os.environ.get("MOT_TEST_DUAL_GPU")!="1":
            self.skipTest("Set MOT_TEST_DUAL_GPU=1 on a dual CUDA system")
        import cv2 as cv
        import fusion_cuda
        rng = np.random.default_rng(101)
        ref = cv.GaussianBlur(rng.integers(0,256,(360,640),dtype=np.uint8),(0,0),1.2)
        target = cv.convertScaleAbs(ref,alpha=219/255,beta=16)
        src = cv.GaussianBlur(target,(0,0),1.)
        ident = np.eye(3,dtype=np.float32)
        flow = np.zeros((96,128,2),np.float32)
        neighbors = [(target,ident,flow,i) for i in (1,1,2,2,3,3,4,4)]
        for gpu in (0,1):
            device = fusion_cuda.Device(gpu,ref,640,360)
            try:
                out = device.apply(src.copy(),((ident,flow),neighbors),.65)
                self.assertLess(cv.absdiff(out,target).mean(),cv.absdiff(src,target).mean())
                self.assertLessEqual(cv.absdiff(out,src).max(),8)
                overshoot = (out.astype(float)-target)*(target.astype(float)-src)>0
                self.assertLess(overshoot.mean(),.04)
            finally:
                device.close()

    def test_subpixel_reconstruction_on_both_gpus(self):
        import os
        if os.environ.get("MOT_TEST_DUAL_GPU")!="1":
            self.skipTest("Set MOT_TEST_DUAL_GPU=1 on a dual CUDA system")
        import cv2 as cv
        import fusion_cuda
        w,h = 320,180
        identity = np.eye(3,dtype=np.float32)
        y,x = np.indices((h,w))
        def signal(x,y):
            return np.rint(125+23*np.sin(x*np.pi/2)+17*np.cos(y*2*np.pi/5)).astype(np.uint8)
        target = signal(np.arange(2*w)[None,:]/2-.25,np.arange(2*h)[:,None]/2-.25)
        src = signal(x,y)
        results = []
        for gpu in (0,1):
            device = fusion_cuda.Device(gpu,np.zeros((1,1),np.uint8),w,h,(w*2,h*2))
            def render(neighbors):
                frame = np.full(w*h*3//2,128,np.uint8)
                frame[:w*h] = src.ravel()
                out = device.apply(frame,(None,neighbors),.65)
                self.assertEqual(out.size,6*w*h)
                self.assertTrue(np.all(out[4*w*h:]==128))
                return out[:4*w*h].reshape(2*h,2*w)
            try:
                plain = render([])
                shifted = [(signal(x-d,y-d),identity,np.full((96,128,2),d,np.float32),1)
                           for d in (.25,-.25)]
                recovered = render(shifted)
                self.assertLess(cv.absdiff(target,recovered).mean(),cv.absdiff(target,plain).mean())
                self.assertLessEqual(cv.absdiff(plain,recovered).max(),4)
                results.append(recovered)
                # No stale samples on the next cut or rejected motion field.
                np.testing.assert_array_equal(render([]),plain)
                invalid = np.full((96,128,2),1000,np.float32)
                np.testing.assert_array_equal(render([(src,identity,invalid,1)]),plain)
            finally:
                device.close()
        np.testing.assert_array_equal(*results)

    def test_cuda_texture_and_edge_protection(self):
        import os
        if os.environ.get("MOT_TEST_DUAL_GPU")!="1":
            self.skipTest("Set MOT_TEST_DUAL_GPU=1 on a dual CUDA system")
        import cv2 as cv
        import fusion_cuda
        x = np.indices((360,640))[1]
        texture = cv.GaussianBlur(np.where(x%7<4,140,40).astype(np.uint8),(0,0),.85)
        soft = cv.GaussianBlur(texture,(0,0),1.05)
        edge = np.where(x<320,40,190).astype(np.uint8)
        offsets = np.zeros((96,128,2),np.float32)
        identity = np.eye(3,dtype=np.float32)
        results = []
        for gpu in (0,1):
            device = fusion_cuda.Device(gpu,np.zeros((1,1),np.uint8),640,360)
            def recover(src,ref):
                ref.flags.writeable = False
                nearby = [(ref,identity,offsets,i) for i in (1,1,2,2,3,3)]
                return device.apply(src.copy(),(None,nearby),.65)
            try:
                # Check recovery after all eight adjacent frames have gone soft.
                nearby = [(soft,identity,offsets,i) for i in (1,1,2,2,3,3,4,4)]
                def older(img,flow):
                    return device.apply(soft.copy(),(None,nearby+[(img,identity,flow,8)]),.65)
                tracked = older(texture,offsets)
                self.assertLess(cv.absdiff(tracked,texture).mean(),cv.absdiff(soft,texture).mean())
                np.testing.assert_array_equal(older(255-texture,offsets),soft)
                np.testing.assert_array_equal(older(texture,np.full_like(offsets,1000)),soft)
                result = recover(soft,texture)
                results.append(result)
                self.assertLess(cv.absdiff(result,texture).mean(),cv.absdiff(soft,texture).mean())
                self.assertLessEqual(cv.absdiff(result,soft).max(),5)
                np.testing.assert_array_equal(recover(soft,255-texture),soft)
                np.testing.assert_array_equal(recover(texture,texture),texture)
                np.testing.assert_array_equal(recover(edge,np.where(x<320,20,220).astype(np.uint8)),edge)
            finally:
                device.close()
        np.testing.assert_array_equal(*results)
