"""The tidy model lists of the cards."""
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

import brands as B
import cloud_client
import cloud_models as CM

PNG = b"\x89PNG" + b"0" * 80


class Labels(unittest.TestCase):
    def test_short_names(self):
        for name, mid, want in (("Wan3.0 video prime (wan)", "wan/wan3.0-video-prime", "Wan 3.0 Prime"), ("Gemini 3.1 Flash Image (cloud)", "vertexai/gemini-3.1-flash-image", "Nano Banana 2"),
                                ("Ideogram 4 6 (ideogram, cloud)", "ideogram/ideogram-4-6", "Ideogram 4.6"), ("Gpt image 2.6 flare (openai, cloud)", "openai/gpt-image-2.6-flare", "GPT Image 2.6 Flare"),
                                ("Recraftv4 1 pro (recraft, cloud)", "recraft/recraftv4_1_pro", "Recraft V4.1 Pro"), ("Kling 4.5 preview (kling)", "kling/kling-4.5-preview", "Kling 4.5 Preview")):
            self.assertEqual(B.label_of(name, mid)[0], want)
        self.assertEqual(B.label_of("LTX 2.5 Pro, text only", "ltx/ltx-2-5-pro"), ("LTX 2.5 Pro", "text only"))
        self.assertEqual(B.label_of("My own workflow", ""), ("My own workflow", ""))

    def test_new_models_are_never_folded(self):
        for mid in ("byteplus/seedream-6-0", "kling/kling-5.0", "openai/gpt-image-3", "qwen/qwen-image-4", "google/veo-4", "black-forest-labs/flux-4-image"):
            self.assertIsNone(B.OLDER.search(mid))


class Lists(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def fill(self, names, **kw):
        cb = B.ModelCombo()
        B.group_combo(cb, names, ["My own workflow"], **kw)
        return cb

    def test_groups_keep_the_real_name(self):
        with patch.dict(CM.VIDEO_MODELS, CM._STATIC_VIDEO, clear=True):
            cb = self.fill(list(CM.VIDEO_MODELS), default="Seedance 2.5")
            self.assertEqual(cb.currentText(), "Seedance 2.5")
            self.assertGreaterEqual(cb.findText("LTX 2.5 Pro, text only"), 0)
            self.assertEqual(cb.itemText(1), "Seedance 2.6")                 # newest first under the heading
            self.assertEqual(cb.itemData(0, B.HEADER), "header")
            self.assertEqual(cb.itemData(cb.count() - 1, B.HEADER), "more")

    def test_folding(self):
        with patch.dict(CM.VIDEO_MODELS, CM._STATIC_VIDEO, clear=True):
            cb = self.fill(list(CM.VIDEO_MODELS), keep="Kling 2.6")
            old, kept = cb.findText("Seedance 1.0 Pro"), cb.findText("Kling 2.6")
            cb._fold()
            self.assertTrue(cb.view().isRowHidden(old))
            self.assertFalse(cb.view().isRowHidden(kept))                    # the chosen one stays in sight
            self.assertEqual(cb.currentText(), "Kling 2.6")
            cb.all_shown = True
            cb._fold()
            self.assertFalse(cb.view().isRowHidden(old))


class WanRequests(unittest.TestCase):
    def body(self, name, **kw):
        with patch.dict(CM.VIDEO_MODELS, CM._STATIC_VIDEO, clear=True):
            return cloud_client.video_body(name, "x", res="720P", **kw)

    def test_one_line_three_models(self):
        mid, b = self.body("Wan 2.7", first=PNG, last=PNG)
        self.assertEqual((mid, [m["type"] for m in b["input"]["media"]]), ("wan/wan2.7-i2v", ["first_frame", "last_frame"]))
        mid, b = self.body("HappyHorse 1.1", refs=[PNG] * 3)
        self.assertEqual((mid, len(b["input"]["media"])), ("wan/happyhorse-1.1-r2v", 3))
        mid, b = self.body("HappyHorse 1.1")
        self.assertEqual(mid, "wan/happyhorse-1.1-t2v")
        self.assertNotIn("media", b["input"])


if __name__ == "__main__":
    unittest.main()
