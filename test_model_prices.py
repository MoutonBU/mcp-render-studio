"""The newest picture and video models, and what the program says they cost (price rows as OpenRouter published them on 1 January 2027)."""
import unittest
from unittest.mock import patch

import cloud_catalog
import cloud_client
import cloud_models as CM
import comfy_prices
import openrouter
import render_pricing as rp

PNG = b"\x89PNG" + b"0" * 80


def out(usd, variant=None, unit="image", kind="output_image"):
    return dict({"billable": kind, "unit": unit, "cost_usd": usd}, **({"variant": variant} if variant else {}))


class PicturePrices(unittest.TestCase):
    def rate(self, mid, rows, *a):
        return [round(x, 4) for x in rp.image_rate(mid, rows, *a)]

    def test_price_follows_the_size(self):
        pro = [out(.045), out(.09, "high_resolution"), out(.003, kind="input_image")]
        self.assertEqual(self.rate("x", pro, "1K")[0], .045)
        self.assertEqual(self.rate("x", pro, "1.5K")[0], .045)
        self.assertEqual(self.rate("x", pro, "2K", 2)[0], .096)
        river = [out(.13), out(.15, "2k"), out(.17, "4k")]
        self.assertEqual([self.rate("x", river, t)[0] for t in ("1K", "2K", "4K")], [.13, .15, .17])

    def test_quality_rows(self):
        rows = [out(.015, "low_1k"), out(.11, "low_4k"), out(.03, "high_1k"), out(.28, "high_4k")]
        self.assertEqual(self.rate("x", rows, "4K", 0, "high"), [.28] * 3)
        self.assertEqual(self.rate("x", rows, "4K"), [.28, .11, .28])

    def test_tokens(self):
        rows = [out(3e-5, unit="token")]
        self.assertEqual([self.rate("google/gemini-nano-banana-3", rows, t)[0] for t in ("1K", "2K", "4K", "8K")], [.0336, .0504, .1134, .3402])
        self.assertEqual(self.rate("openai/gpt-image-2.6-flare", rows)[0], .0435)
        self.assertIsNone(rp.image_rate("microsoft/mai-image-2.7", rows, "1K"))

    def test_last_cost_when_the_price_cannot_be_known(self):
        rows = [[out(3.4e-5, unit="token")]]
        with patch.object(openrouter, "_img_rows", return_value=rows), patch.object(openrouter, "image_models", return_value={}), \
                patch.object(openrouter, "_costs", return_value={"microsoft/mai-image-2.7|1K": .04}):
            q = openrouter.quote_image("microsoft/mai-image-2.7", "1K")
            self.assertEqual(rp.describe(dict(q, source="catalog", provider="openrouter")), "OpenRouter · $0.0400 last time")
            self.assertIsNone(openrouter.quote_image("microsoft/mai-image-2.7", "2K"))


class VideoPrices(unittest.TestCase):
    def test_new_price_names(self):
        flux = {"pricing_skus": {"cents_per_second_output_low_1080p": "20", "cents_per_second_output_high_1080p": "22", "cents_per_second_reference_high_1080p": "23"}}
        self.assertAlmostEqual(rp.video_rate(flux, "1080p", 5), 1.10)
        self.assertAlmostEqual(rp.video_rate(flux, "1080p", 5, images=1, refs=1), 1.15)
        self.assertAlmostEqual(rp.video_rate({"pricing_skus": {"video_output_seconds_720p": "0.08"}}, "720p", 5), .4)
        omni = {"pricing_skus": {"duration_seconds_with_audio_720p": "0.07"}}
        self.assertAlmostEqual(rp.video_rate(omni, "720p", 5, False), .35)

    def test_a_start_picture_is_not_a_paid_reference(self):
        h3 = {"pricing_skus": {"duration_seconds": "0.13", "reference_images": "0.04"}}
        self.assertAlmostEqual(rp.video_rate(h3, "2K", 5, images=1), .65)
        self.assertAlmostEqual(rp.video_rate(h3, "2K", 5, images=7, refs=7), .73)

    def test_fallback_table(self):
        self.assertAlmostEqual(comfy_prices.per_second("kling/kling-4.0-flash", "720p", True), 19.83)
        self.assertAlmostEqual(comfy_prices.per_second("kling/kling-4.0", "720p", True), 33.13)
        self.assertGreater(comfy_prices.per_second("kling/kling-4.5-preview", "1080p", True), 50)
        self.assertEqual(comfy_prices.per_second("kling/kling-v3", "std", False), 17.72)
        self.assertIsNone(comfy_prices.per_second("minimax/minimax-h3-image", "2K", False))


class Models(unittest.TestCase):
    def test_new_models_are_listed(self):
        for n in ("Nano Banana 3 (cloud)", "Nano Banana 2.1 (cloud)", "Qwen Image 3.5 (cloud)", "Kling Image 4.0 (cloud)", "Grok Imagine Image 2.0 (cloud)"):
            self.assertIn(n, CM._STATIC_IMAGE)
        for n in ("Seedance 2.6", "Seedance 2.6 Flash", "MiniMax H3 (cloud)", "Grok Imagine Video 1.5 Lite", "PixVerse V7, text only"):
            self.assertIn(n, CM._STATIC_VIDEO)
        self.assertEqual(CM.current_name("Nano Banana Pro 3 (cloud)", CM._STATIC_IMAGE), "Nano Banana 3 (cloud)")

    def test_nano_banana_3_goes_to_8k(self):
        mid = CM._STATIC_IMAGE["Nano Banana 3 (cloud)"][0]
        with patch.dict(CM.FAMILY, {mid: "gemini"}):
            self.assertEqual(CM.image_caps(mid)["tiers"][-1], "8K")
            self.assertEqual(CM.image_body(mid, "x", [], 1, "1600x900", {"tier": "8K"})["generationConfig"]["imageConfig"]["imageSize"], "8K")
        self.assertEqual(openrouter.ROUTE[mid], "google/gemini-nano-banana-3")

    def test_flux_31_takes_pictures(self):
        with patch.dict(CM.FAMILY, {"bfl/flux-3.1-image": "bfl31"}):
            self.assertEqual(len(CM.image_body("bfl/flux-3.1-image", "x", [PNG] * 2, 1, "1600x900", {"tier": "4K"})["images"]), 2)

    def test_qwen_keeps_the_prompt_as_written(self):
        with patch.dict(CM.FAMILY, {"qwen/qwen-image-3.5": "qwen"}):
            b = CM.image_body("qwen/qwen-image-3.5", "the house", [PNG] * 2, 1, "1600x900", {"tier": "2K"})
        self.assertFalse(b["parameters"]["prompt_extend"])
        self.assertEqual(b["input"]["messages"][0]["content"][-1], {"text": "the house"})
        self.assertEqual(cloud_client.count_pics(b), 2)

    def test_ltx_sends_the_chosen_size(self):
        with patch.dict(CM.VIDEO_MODELS, CM._STATIC_VIDEO):
            self.assertEqual(CM.video_body("LTX 2.5 Fast, text only", "x", res="720p")[1]["resolution"], "1280x720")
            self.assertEqual(CM.video_body("LTX 2.5 Fast, text only", "x", res="4k")[1]["resolution"], "3840x2160")

    def test_limits_and_kinds(self):
        self.assertEqual(cloud_catalog.wan_limits("wan/wan2.7-i2v"), (("720P", "1080P"), CM.rng(2, 15)))
        self.assertEqual(cloud_catalog.classify("fal/flux-3-max"), "video")
        self.assertEqual(cloud_catalog.classify("bfl/flux-3-image"), "image")

    def test_what_openrouter_cannot_do_goes_to_comfy(self):
        have = {"bytedance/seedance-2.5": {"supported_resolutions": ["480p", "720p", "1080p"], "input_modalities": [{"type": "text"}, {"type": "image", "supported_inputs": {"role": {}}}]}}
        with patch.object(openrouter, "has_key", return_value=True), patch.object(openrouter, "prefer", return_value=True), patch.object(openrouter, "video_models", return_value=have):
            have["bytedance/seedance-2.5"]["input_modalities"][1]["supported_inputs"]["role"] = {"values": ["first_frame"]}
            go = lambda *a: openrouter.video_route("Seedance 2.5", "", *a)  # noqa: E731
            self.assertEqual(go("1080p", 0, "comfy-key"), "bytedance/seedance-2.5")
            self.assertIsNone(go("4k", 0, "comfy-key"))
            self.assertIsNone(go("720p", 2, "comfy-key"))
            self.assertEqual(go("4k", 2, ""), "bytedance/seedance-2.5")


if __name__ == "__main__":
    unittest.main()
