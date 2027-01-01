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

    def test_45_reference_pictures(self):
        name = cloud_catalog.pretty("kling/kling-4.5-preview")
        self.assertEqual(models.ref_caps(models.VIDEO_MODELS[name]), (9, 0, 0))
        mid, body = models.video_body(name, "Put the chair of picture 2 in picture 1", refs=[b"a", b"b", b"c"], res="480p", ratio="16:9")
        self.assertEqual([i["type"] for i in body["contents"]], ["prompt"] + ["refer_image"] * 3)
        self.assertEqual([i["id"] for i in body["contents"][1:]], ["image1", "image2", "image3"])
        self.assertEqual(body["contents"][0]["text"], "Put the chair of @image2 in @image1\nUse @image3 as reference.")
        self.assertEqual(body["settings"]["aspect_ratio"], "16:9")

    def test_unsupported(self):
        for version, args in [("4.0-flash", dict(last=b"x")), ("4.5-preview", dict(refs=[b"x"] * 10)), ("4.5-preview", dict(refs=[b"x"], first=b"y")), ("4.5-preview", dict(vids=[b"x"])),
                              ("4.0", dict(auds=[b"x"])), ("4.0", dict(vids=[b"x"] * 6))]:
            with self.assertRaises(models.CloudError):
                self.body(version, **args)


class KlingDrafts(unittest.TestCase):
    def setUp(self):
        import cloud_client
        self.client = cloud_client
        self.result = {"data": [{"id": "task", "outputs": [
            {"id": "audio", "type": "audio", "url": "audio.mp3"},
            {"id": "take", "type": "video", "url": "clip.mp4"}]}]}

    def test_round_trip(self):
        import json
        c = self.client
        info = {}
        with patch.dict(c.VIDEO_MODELS, {"Preview": {"id": c.KLING_PREVIEW}}), \
                patch("openrouter.video_route", return_value=None), \
                patch.object(c, "video_body", return_value=(c.KLING_PREVIEW, {})), \
                patch.object(c, "_queue", return_value=self.result) as queue, \
                patch.object(c, "_download", return_value=b"clip") as download:
            self.assertEqual(c.video("key", "Preview", "pan", resolution="480p", draft_info=info), (b"clip", None))
            download.assert_called_once_with("clip.mp4")
            self.assertEqual(info["id"], "take")
            saved = json.loads(json.dumps(info))
            self.assertEqual(c.kling_final("key", saved, None, None), b"clip")
            queue.assert_called_with("key", c.KLING_PREVIEW, {"draft_id": "take"}, None, None)
            other = {}
            c.video("key", "Preview", "pan", resolution="1080p", draft_info=other)
            self.assertFalse(other)

    def test_invalid_drafts_never_submit(self):
        c = self.client
        with patch.object(c, "_queue") as queue:
            for draft in ({}, {"id": "expired", "created": 1}):
                with self.assertRaises(c.CloudError):
                    c.kling_final("key", draft, None, None)
            queue.assert_not_called()

    def test_no_retry_without_id(self):
        c = self.client
        with patch.dict(c.DROPPED, {c.KLING_PREVIEW: {"draft_id"}}), \
                patch.object(c, "_call", side_effect=c.CloudError("invalid draft_id")) as call:
            with self.assertRaises(c.CloudError):
                c._queue("key", c.KLING_PREVIEW, {"draft_id": "take"})
            call.assert_called_once_with("key", c.BASE + c.KLING_PREVIEW + "/requests", "POST", {"draft_id": "take"})
