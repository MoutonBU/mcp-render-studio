import os
import tempfile
import unittest
from pathlib import Path

import cv2 as cv
import numpy as np

import fusion_reference as fusion
import mot_ai
import mot_enhance as me


class UltraTests(unittest.TestCase):
    def test_legacy_selection(self):
        self.assertEqual(me.settings({"mode":2})["ultra"],1)
        self.assertEqual(me.settings({"mode":2,"ultra":-1})["ultra"],1)
        self.assertEqual(me.settings({"mode":2,"ultra":0})["ultra"],0)
        self.assertEqual(me.with_references(None,{"mode":2,"fusion_image":"ref.png"})["references"],["ref.png"])
        self.assertEqual(me.with_references(None,{"mode":2,"fusion_image":"off"})["references"],[])

    def test_plans(self):
        for i,h in enumerate((480,720,1080)):
            (width,height),batch,context = mot_ai.ultra_plan(2160,3840,2,i)
            self.assertEqual(width,h)
            self.assertEqual(height%2,0)
            self.assertGreater(batch,2*context)
            graph = mot_ai.workflow(2,"test.mp4",width,height,24)
            self.assertEqual(graph["9"]["class_type"],"VAEEncodeTiled" if i==2 else "VAEEncode")
            self.assertEqual(graph["14"]["class_type"],"VAEDecodeTiled" if i==2 else "VAEDecode")
            self.assertEqual(mot_ai.ultra_plan(640,360,0,i)[0],(640,360))

    def test_preview_invalidation(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"clip.mp4"
            p.write_bytes(b"clip")
            ref = Path(tmp)/"ref.png"
            ref.write_bytes(b"ref")
            clip = {"path":str(p)}
            opts = {"mode":2,"references":[str(ref)]}
            sig = me.preview_signature(clip,opts)
            def key():
                return mot_ai.preview_key(["-i",str(p),"-t","2"],640,360,48,24,4)
            old = key()
            ref.write_bytes(b"other image")
            self.assertNotEqual(sig,me.preview_signature(clip,opts))
            self.assertEqual(old,key())
            p.write_bytes(b"another clip")
            self.assertNotEqual(old,key())

    def test_limited_luma(self):
        image = np.full((5,6,3),255,np.uint8)
        self.assertTrue(np.all(fusion.prediction_luma(image,10,10)==235))
        self.assertTrue(np.all(fusion.prediction_luma(image*0,10,10)==16))

    @unittest.skipUnless(os.environ.get("MOT_TEST_DUAL_GPU")=="1","requires two CUDA devices")
    def test_prediction_transfer(self):
        import fusion_cuda
        y,x = np.indices((180,320))
        target = (110+25*np.sin(x*.72)+15*np.cos(y*.63)).astype(np.uint8)
        src = cv.GaussianBlur(target,(0,0),1.1)
        zero = np.zeros((96,128,2),np.float32)
        ident = np.eye(3,dtype=np.float32)
        for gpu in (0,1):
            dev = fusion_cuda.Device(gpu,np.zeros((1,1),np.uint8),320,180)
            try:
                def restore(img):
                    return dev.apply(src.copy(),(None,[(img,ident,zero,-1)]),.65)
                out = restore(target)
                self.assertLess(cv.absdiff(out,target).mean(),cv.absdiff(src,target).mean())
                self.assertLessEqual(cv.absdiff(out,src).max(),5)
                np.testing.assert_array_equal(restore(255-target),src)
                np.testing.assert_array_equal(restore(src),src)
            finally:
                dev.close()
