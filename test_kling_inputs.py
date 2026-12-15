import unittest
from unittest.mock import patch

import cloud_catalog
import cloud_models as models


class KlingInputs(unittest.TestCase):
    def setUp(self):
        for table in (models.VIDEO_MODELS, models.IMAGE_MODELS, models.IMAGE_AUTO):
            self.enter_patch(table)
        profiles = {}
        for version in ("4.0", "4.0-flash", "4.5-preview"):
            mid = "kling/kling-" + version
            profiles[mid] = dict(kind="video", map={"prompt": {}}, text_only=True,
                                 durs=[5], ress=["480p" if version == "4.5-preview" else "720p"], ratios=["16:9"])
        cloud_catalog.apply({"models": profiles})

    def enter_patch(self, table):
        guard = patch.dict(table)
        guard.start()
        self.addCleanup(guard.stop)

    def body(self, version, **kwargs):
        name = cloud_catalog.pretty("kling/kling-" + version)
        return models.video_body(name, "Pan", res=models.VIDEO_MODELS[name]["ress"][0], **kwargs)[1]

    def test_prompt_only(self):
        for v in ("4.0", "4.0-flash", "4.5-preview"):
            body = self.body(v)
            self.assertEqual(body["prompt"], "Pan")
            self.assertNotIn("contents", body)
            self.assertEqual(body["settings"]["aspect_ratio"], "16:9")

    def test_frames(self):
        for v in ("4.0", "4.5-preview"):
            body = self.body(v, first=b"a", last=b"b")
            self.assertNotIn("prompt", body)
            self.assertNotIn("aspect_ratio", body["settings"])
            self.assertEqual([i["type"] for i in body["contents"]], ["prompt", "first_frame", "last_frame"])
            self.assertEqual(body["contents"][2]["url"], models.uri(b"b"))

    @patch("link_host.upload", return_value="https://example.org/video.mp4")
    def test_references(self, upload):
        for v in ("4.0", "4.0-flash"):
            with patch("link_host.active", return_value=True):
                items = self.body(v, refs=[b"a"], vids=[b"clip"])["contents"]
            self.assertEqual([i["type"] for i in items], ["prompt", "refer_image", "feature_video"])
            self.assertEqual(items[-1]["url"], upload.return_value)
            upload.assert_called_once_with(b"clip", ext="mp4", mime="video/mp4")
            upload.reset_mock()
            with patch("link_host.active", return_value=False):
                self.body(v, vids=[b"clip"])
            upload.assert_not_called()

    def test_unsupported(self):
        for version, args in [("4.0-flash", dict(last=b"x")), ("4.5-preview", dict(refs=[b"x"])),
                              ("4.0", dict(auds=[b"x"])), ("4.0", dict(vids=[b"x"] * 6))]:
            with self.assertRaises(models.CloudError):
                self.body(version, **args)
