import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import cv2 as cv
import numpy as np
import studio_assets as assets
from fusion_reference import OriginalLock
from studio_media_cache import probe, stamp


class SurfaceReleaseTests(unittest.TestCase):
    def test_reject_independent_motion(self):
        rng = np.random.default_rng(47)
        image = rng.integers(16,220,(320,512),dtype=np.uint8)
        image = cv.GaussianBlur(image,(5,5),1)
        y = cv.convertScaleAbs(image,alpha=219/255,beta=16)
        y[85:235,300:450] = rng.integers(16,220,(150,150),dtype=np.uint8)
        tracker = SimpleNamespace(ref=(image,image),prev=y)
        lock = OriginalLock(512,320)
        mat,field = lock.track(tracker,(np.eye(3,dtype=np.float32),np.zeros((96,128,2),np.float32)))
        self.assertTrue(np.allclose(mat,np.eye(3)))
        self.assertLess(abs(field[30:65,15:55]).mean(),.1)
        self.assertTrue((field[34:61,82:104]==1000).all())
        self.assertIsNone(lock.track(tracker,None))
        self.assertIsNone(lock.previous)

    def test_probe_reuse_and_replacement(self):
        import node_canvas
        with tempfile.TemporaryDirectory() as folder, patch("node_media.ffmpeg_exe",return_value="ffmpeg"), patch("subprocess.run") as run:
            run.return_value.stderr = b"duration"
            path = Path(folder)/"take.mp4"
            for content in (b"a",b"a new take"):
                path.write_bytes(content)
                for _ in range(3):
                    self.assertEqual(probe(stamp(path)),"duration")
            self.assertEqual(run.call_count,2)

    def test_requests(self):
        payload = assets.body(assets.AUDIO["Seed Audio 1.5"],"Wind",None,5)
        self.assertEqual(payload["content"][0]["text"],"Wind")
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder)/"model.png"
            image.write_bytes(b"mock")
            payload = assets.body("byteplus/seed3d-3.0","",image,5)
            self.assertTrue(payload["content"][0]["image_url"]["url"].startswith("data:image/png;base64,"))
            with patch.object(assets.cloud,"_download",return_value=b"glTFmodel") as get:
                path = assets.save_result({"input":"https://example.org/source","output":{"model_urls":{"glb":"https://example.org/asset"}}},True,folder)
                get.assert_called_once_with("https://example.org/asset")
                self.assertEqual(Path(path).read_bytes(),b"glTFmodel")
            self.assertTrue(assets.save_result(b"ID3audio",False,folder).endswith(".mp3"))
            with self.assertRaises(ValueError):
                assets.save_result(b"not audio",False,folder)


    def test_sky_grid_penalty(self):
        import h3_ranking
        sky = np.full((720,1280,3),[205,155,100],np.uint8)
        self.assertFalse(h3_ranking.sky_grid(sky))
        patch = sky[50:135,600:710]
        patch[:] = [155,140,175]
        patch[::2,::2] = [210,200,230]
        self.assertTrue(h3_ranking.sky_grid(sky))
        takes = [dict(quality=dict(detail=92,sky_grid=True)),dict(quality=dict(detail=90))]
        h3_ranking.rank(takes)
        self.assertEqual(takes[1]["rank"],1)

    def test_capture_bounds_and_controls(self):
        from PySide6.QtCore import QPoint, QRect
        import studio_capture as capture
        area = capture.pixels(QPoint(-1920,0),QRect(8,4,321,181),1.5)
        self.assertEqual(area,(-1908,6,480,270))
        args = capture.command(area,30,False,"demo.mp4")
        self.assertIn("480x270",args)
        self.assertIn("-an",args)
        self.assertEqual(args[args.index("-draw_mouse")+1],"0")
        self.assertNotIn("done",vars(capture.Recorder))
