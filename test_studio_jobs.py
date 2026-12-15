"""Regression checks with no renderer, network, tokens or paid requests."""
import json
import unittest
from unittest.mock import Mock, patch

import cloud_client
import h3_profiles as hp
import video_workflows as vw


class StudioJobs(unittest.TestCase):
    def test_dual_graph(self):
        source = vw.minimax_h3_ref("u","c","v","a")
        source = vw.h3_pins(source, [("guide.png", 3)])
        for steps, profile in enumerate(hp.PROFILES, 1):
            low, high = profile.dimensions(16,9)
            self.assertEqual(profile.dimensions(9,16), (low[::-1], high[::-1]))
            self.assertTrue(all(x % 32 == 0 for x in low + high))
            wf = hp.refine(source, profile, low, high)
            self.assertEqual(wf["6"]["inputs"]["width"], low[0])
            final = wf[wf["12"]["inputs"]["samples"][0]]["inputs"]
            self.assertEqual(wf["13"],source["13"])
            sigmas = wf[final["sigmas"][0]]["inputs"]["sigmas"]
            self.assertEqual(steps, sigmas.count(","))
            up = wf[final["latent_image"][0]]["inputs"]
            self.assertEqual((up["width"],up["height"]),high)
            self.assertIn("lms", wf[up["model"][0]]["inputs"]["model_name"])
            guide = wf[wf[final["guider"][0]]["inputs"]["conditioning"][0]]
            self.assertEqual(guide["inputs"]["latent"],final["latent_image"])

    def test_unsupported_workflow(self):
        with self.assertRaises(ValueError):
            hp.refine({}, hp.PROFILES[0], (864,480), (1280,704))

    def test_image_timeout_keeps_identity(self):
        events, requests = [], []
        body = {"image":"x"*700000}
        def send(req, timeout):
            payload = b"".join(req.data)
            self.assertEqual(int(req.get_header("Content-length")),len(payload))
            self.assertEqual(json.loads(payload),body)
            requests.append(req.get_header("Idempotency-key"))
            if len(requests)==1:
                raise TimeoutError()
            from io import BytesIO
            response = BytesIO(b'{"ok":true}')
            response.headers = {}
            return response
        with patch("urllib.request.urlopen",send), patch.object(cloud_client,"_need_comfy"):
            result = cloud_client._post("test","model",body,events.append,image_progress=True)
        self.assertTrue(result["ok"])
        self.assertTrue(requests[0])
        self.assertEqual(requests,[requests[0]]*2)
        self.assertEqual(sum(e.startswith("Upload complete") for e in events),2)
        self.assertTrue(events[-1].startswith("Cloud response received"))

    def test_deleted_estimate_does_not_block_results(self):
        from PySide6.QtCore import QThread
        from shiboken6 import delete
        from node_canvas import NodeCanvas
        class Canvas:
            _threads = NodeCanvas._threads
            complete_job = NodeCanvas.complete_job
            _accept_images = NodeCanvas._accept_images
            _finish = Mock()
            win = Mock()
            add_used = Mock()
            _stopped = False
        c = Canvas()
        estimate, live = QThread(),QThread()
        c._threads = [estimate,live]
        delete(estimate)
        self.assertEqual(c._threads,[live])
        c.win.save_results.return_value = ["output.png"]
        g = Mock()
        g._batch = dict(w=dict(name="Test"),items=[1],i=0)
        NodeCanvas._done(c,g,[b"image"],"")
        g.add_result.assert_called_once_with("output.png")
        self.assertTrue(c._finish.call_args.args[1])
