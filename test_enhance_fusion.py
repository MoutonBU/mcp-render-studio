import unittest
from unittest.mock import patch

import enhance_fusion as fusion
import mot_enhance as me


class FusionTests(unittest.TestCase):
    def options(self, sample, **extra):
        opts = me.settings(dict(mode=3,**extra))
        with patch.object(fusion,"inspect_clip",return_value=sample):
            return fusion.plan({},2,opts,lambda _:None,lambda:False)

    def test_legacy_modes(self):
        for index,name in enumerate(("Fast","Pro","Ultra","Fusion")):
            self.assertTrue(me.MODES[me.settings(dict(mode=index))["mode"]].startswith(name))

    def test_opt_in(self):
        soft = ("soft",False,True,True)
        self.assertEqual(self.options(soft)["mode"],3)
        selected = self.options(soft,fusion_ai=True,protect=False)
        self.assertEqual(selected["mode"],1)
        self.assertTrue(selected["protect"])
        self.assertEqual(self.options(soft,style=2,fusion_ai=True)["mode"],3)
        self.assertEqual(self.options(("soft",False,True,False),fusion_ai=True)["mode"],3)
        self.assertEqual(self.options(("sharp",True,True,True),fusion_ai=True)["mode"],3)

    def test_motion_and_trims(self):
        moving = self.options(("normal",True,True,False),rate=2,style=0)
        chain = me.filters(moving,adaptive=True)
        self.assertIn("0a=0.012",chain)
        self.assertLess(chain.index("trim="),chain.index("atadenoise"))
        self.assertLess(chain.index("cas="),chain.index("fps=30"))
        self.assertNotIn("atadenoise",fusion.chain(dict(moving,protect=False)))
        self.assertNotIn("atadenoise",fusion.chain(dict(moving,fusion_temporal=False)))

    def test_cancel_releases_input(self):
        with patch.object(fusion.cv,"VideoCapture") as cap:
            cap.return_value.get.return_value = 24
            with self.assertRaisesRegex(RuntimeError,"Stopped"):
                fusion.inspect_clip({"path":"sample.mp4"},2,lambda:True)
            cap.return_value.release.assert_called_once()

    def test_reference_selection(self):
        from types import SimpleNamespace
        node = SimpleNamespace(canvas=None,items=[dict(path="take",recipe={"original_images":["a.png"]})])
        opts = me.settings(dict(mode=3))
        import node_canvas  # Initialise media plug-ins in application order.
        with patch("node_media.pics_in",return_value=[SimpleNamespace(path="b.png")]):
            self.assertEqual(me.with_references(node,opts,dict(path="take"))["references"],["a.png","b.png"])
            self.assertEqual(me.with_references(node,dict(opts,fusion_image="off"))["references"],[])
            self.assertEqual(me.with_references(node,dict(opts,fusion_image="c.png"))["references"],["c.png"])
        self.assertNotIn("references",opts)

    def test_motion_and_rejection(self):
        from fusion_reference import Tracker
        from pathlib import Path
        import tempfile
        import cv2 as cv
        import numpy as np
        rng = np.random.default_rng(2)
        image = rng.integers(0,256,(360,640),dtype=np.uint8)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"ref.png"
            cv.imencode(".png",image)[1].tofile(str(path))
            track = Tracker([path])
            self.assertIsNotNone(track.matrix(image))
            matrix,flow = track.matrix(np.roll(image,3,axis=1))
            self.assertAlmostEqual(matrix[0,2],-3,delta=.7)
            self.assertEqual(flow.shape,(96,128,2))
            self.assertIsNone(track.matrix(np.zeros_like(image)))
            self.assertIsNone(Tracker([path]).matrix(rng.integers(0,256,image.shape,dtype=np.uint8)))

    def test_no_sharpen_on_failed_match(self):
        opts = self.options(("soft",True,True,True))
        self.assertNotIn("cas=",fusion.chain(dict(opts,reference_skipped=True)))
