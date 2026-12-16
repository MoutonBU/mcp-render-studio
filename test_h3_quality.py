import unittest
from pathlib import Path
import tempfile
import cv2 as cv
import numpy as np
from PySide6.QtGui import QImage
import h3_quality as quality
import h3_profiles as hp
import video_workflows as vw


class H3QualityTests(unittest.TestCase):
    def test_original_reference_and_crop(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = str(Path(tmp)/"photo.png")
            image = QImage(4000,2000,QImage.Format.Format_RGB32)
            image.fill(0)
            self.assertTrue(image.save(path))
            full = QImage.fromData(quality.reference(path,1920,1088))
            self.assertEqual((full.width(),full.height()),(2880,1440))
            crop = QImage.fromData(quality.reference(path,1920,1088,crop=(0,0,.25,.25)))
            self.assertEqual((crop.width(),crop.height()),(1000,500))
            with self.assertRaises(ValueError):
                quality.reference(path,1920,1088,crop=(.5,0,.4,1))

    def test_guidance(self):
        for text in ("locked-off tripod", "slow pan left", "Camera tracks a runner", "orbit around subject"):
            self.assertFalse(quality.can_vary(text,6,[]))
        self.assertTrue(quality.can_vary("A puppy plays",6,[]))
        self.assertFalse(quality.can_vary("A puppy plays",0,[]))
        self.assertFalse(quality.can_vary("A puppy plays",6,["ref.mp4"]))
        text = "Pan left\n\noverall_soundscape:\nRain"
        prompt = hp.guided(text)
        self.assertEqual(prompt,hp.guided(prompt))
        self.assertTrue(prompt.endswith("overall_soundscape:\nRain"))
        self.assertNotIn("window",prompt)

    def test_softness(self):
        sharp = np.random.default_rng(5).integers(0,256,(320,480),dtype=np.uint8)
        self.assertGreater(quality.edge_score(sharp),.095)
        self.assertLess(quality.edge_score(cv.GaussianBlur(sharp,(0,0),2.2)),.095)
        self.assertIsNone(quality.edge_score(np.zeros_like(sharp)))

    def test_stage_conditioning(self):
        base = vw.set_references(vw.minimax_h3_ref("model","clip","vae","sound"),["ref.png"])
        for pins in ([],[("anchor.png",11)]):
            wf = vw.h3_pins(base,pins)
            for profile in hp.PROFILES:
                low,high = profile.dimensions(16,9)
                out = hp.refine(wf,profile,low,high)
                samplers = [v["inputs"] for v in out.values() if v["class_type"]=="SamplerCustomAdvanced"]
                self.assertEqual(len(samplers),2)
                self.assertEqual(samplers[0]["noise"],samplers[1]["noise"])
                for sampler,size in zip(samplers,(low,high)):
                    index = out[sampler["guider"][0]]["inputs"]["conditioning"][0]
                    if pins:
                        self.assertEqual(out[index]["class_type"],"MiniMaxH3AddGuide")
                        index = out[index]["inputs"]["positive"][0]
                    params = out[index]["inputs"]
                    self.assertEqual((params["width"],params["height"]),size)
                    self.assertEqual(params["ref_images.ref_image_0"],base["6"]["inputs"]["ref_images.ref_image_0"])
        self.assertEqual(base["6"]["inputs"]["width"],"{{width}}")
