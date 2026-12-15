import unittest
from unittest.mock import patch

import render_pricing as rp


class Pricing(unittest.TestCase):
    def test_seedance(self):
        spec = {"pricing_skus":{"video_tokens":"0.0000107","video_tokens_1080p":"0.0000117"}}
        self.assertAlmostEqual(rp.video_rate(spec,"720p",5),1.1556)
        self.assertAlmostEqual(rp.video_rate(spec,"1080p",5,ratio="9:16"),1920*1080*120/1024*.0000117)
        self.assertIsNone(rp.video_rate(spec,"720p",5,video=True))

    def test_audio_and_resolution(self):
        spec = {"pricing_skus":{"duration_seconds_with_audio_720p":".10","duration_seconds_without_audio_720p":".08"},
                "supported_durations":[4,8]}
        self.assertAlmostEqual(rp.video_rate(spec,"720p",5,True),.4)
        self.assertAlmostEqual(rp.video_rate(spec,"720p",8,False),.64)
        self.assertIsNone(rp.video_rate(spec,"1080p",5))

    def test_cents(self):
        spec = {"pricing_skus":{"cents_per_video_output_second_720p":5,"cents_per_image_input":1}}
        self.assertAlmostEqual(rp.video_rate(spec,"720p",5,images=2),.27)
        self.assertIsNone(rp.video_rate(spec,"4K",5))
        self.assertAlmostEqual(rp.video_rate({"pricing_skus":{"cents_per_second_output":28,
                                                "minimum_cents_per_generation":56}},"720p",1),.56)

    def test_ranges_and_missing_fields(self):
        for d in (dict(source="exact"),dict(source="exact",amount="nan"),dict(source="exact",credits=-1),
                  dict(source="estimated",min_amount=1,max_amount=.5)):
            self.assertEqual(rp.comfy(d,211)["source"],"unknown")
        self.assertEqual(rp.comfy(dict(source="exact",credits=5),211)["credits"],5)
        self.assertEqual(rp.comfy(dict(source="free"),211)["credits"],0)
        with patch("cloud_client.estimate",return_value=rp.comfy(dict(source="estimated",min_amount=.2,max_amount=.4),211)):
            q = rp.batch("","",{},3,"",0,{})
            self.assertAlmostEqual(q["comfy"],.4*211*3)
            self.assertEqual(q["router"],0)
            self.assertTrue(q["range"])

    def test_provider_and_batch(self):
        with patch("cloud_client.estimate",return_value=dict(source="catalog",provider="openrouter",usd=.02)):
            q = rp.batch("","",{},3,"",0,{})
        self.assertAlmostEqual(q["router"],.06)
        self.assertEqual(q["comfy"],0)

    def test_image_options_control_route(self):
        import cloud_client as c
        with patch("openrouter.route",return_value=("comfy",None)) as route, patch.object(c,"_call",return_value=(200,dict(source="exact",credits=7),{})):
            q=c.estimate("test","image-id",{},opts={"transparent":True})
            route.assert_called_once_with("image-id",{"transparent":True},"test")
            self.assertEqual(q["credits"],7)
