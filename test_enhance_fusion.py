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
