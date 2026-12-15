import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import film_studio as f


class StudioTests(unittest.TestCase):
    def test_camera(self):
        for camera in f.CAMERAS:
            text = f.optimise("Villa", camera, "Kling", 5)
            self.assertEqual(text, f.optimise(text, camera, "Kling", 5))
            self.assertEqual(f.optimise(text, "Original", "Wan", 5), "Villa")

    def test_architecture(self):
        self.assertEqual(f.architecture(False, "", ""), "")
        prompt = f.architecture(True, "oak", "sunset")
        for word in ("footprint", "oak", "sunset"):
            self.assertIn(word, prompt)

    def test_storyboard(self):
        raw = '[{"picture":1,"camera":"Tripod","prompt":"Villa"}]'
        self.assertEqual(f.parse_plan(raw, 1, ["a.png"]), [("Villa", "Tripod", "a.png")])
        with self.assertRaises(ValueError):
            f.parse_plan(raw, 1, [])
        with self.assertRaises(ValueError):
            f.parse_plan(raw, 2, ["a.png"])

    def test_budget(self):
        rows = [{"actual": 12, "reserved": 10}, {}]
        with self.assertRaises(ValueError):
            f.reserve(rows, rows[1], 5, 16)
        f.reserve(rows, rows[1], 4, 16)
        self.assertEqual(f.spent(rows), 16)

    def test_upper_bound(self):
        with patch.object(f.cloud, "_call", return_value=(200, {"source":"estimated", "max_amount":2}, {})):
            self.assertEqual(f.quote("key","model",{}), 2*f.cloud.CREDITS_PER_USD)
        with patch.object(f.cloud, "_call", return_value=(200, {"source":"unknown"}, {})):
            with self.assertRaises(ValueError):
                f.quote("key","model",{})

    def test_reconnect_without_post(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/"queue.json"
            row = dict(mid="model", name="test", output=str(Path(folder)/"take.mp4"), state="Submitting")
            with patch.object(f.cloud, "_call", return_value=(202, {"request_id":"job"}, {})):
                f.submit("key", row, {}, lambda: f.save(path, row))
            row = json.loads(path.read_text())
            with patch.object(f.cloud, "_call", side_effect=[f.cloud.CloudError("offline"), (200, {}, {})]) as call, \
                    patch.object(f.cloud, "video_from", return_value=(b"film", None)), patch.object(f.time, "sleep"):
                f.recover("key", row, lambda: f.save(path, row), lambda s: None, lambda: False)
                self.assertEqual(call.call_count, 2)
                for args, _ in call.call_args_list:
                    self.assertEqual(args, ("key", f.cloud.BASE+"model/requests/job"))
            self.assertEqual(row["state"], "Done")
            self.assertEqual(Path(row["output"]).read_bytes(), b"film")

    def test_uncertain_submission(self):
        states = []
        row = dict(mid="model", state="Submitting")
        with patch.object(f.cloud, "_call", side_effect=f.cloud.CloudError("offline")) as post:
            with self.assertRaises(f.cloud.CloudError):
                f.submit("key", row, {}, lambda: states.append(row["state"]))
            self.assertEqual(states, ["Submitting"])
            self.assertEqual(post.call_count, 1)
