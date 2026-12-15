import unittest
from unittest.mock import Mock, patch
from pathlib import Path
import tempfile

import arch_reference as arch
import mot_ai
import mot_enhance


class ArchitectureTests(unittest.TestCase):
    def test_texture_avoids_sharpening(self):
        opts = mot_enhance.settings(dict(mode=2,style=1,size=2,rate=2,protect=False))
        graph = mot_ai.texture_graph(opts,2304,1312,1896,1080)
        self.assertIn("scale=2304:1312",graph)
        self.assertIn("grainextract",graph)
        self.assertNotIn("unsharp",graph)
        self.assertNotIn("cas=",graph)
        self.assertLess(graph.index("grainmerge"),graph.index("fps=30"))
        self.assertEqual(mot_ai.texture_graph(dict(opts,texture=0),2304,1312,1896,1080),"")
        self.assertEqual(mot_ai.texture_graph(dict(opts,style=2),2304,1312,1896,1080),"")
        self.assertEqual(mot_enhance.settings(dict(texture=1))["texture"],1)

    def test_reference_slots(self):
        ref = dict(path="roof",geometry=True,materials=True,crop=[0,.2,.5,.6])
        text, crop = arch.guidance(ref,["other","roof"])
        self.assertIn("<Picture 2>",text)
        self.assertIn("<Picture 3>",text)
        self.assertIn("roof",text)
        self.assertIn("colour",text)
        self.assertEqual(crop,ref["crop"])
        with self.assertRaises(ValueError):
            arch.guidance(ref,["other"])
        with self.assertRaises(ValueError):
            arch.guidance(ref,["roof"]*9)
        self.assertEqual(arch.guidance({},[]),("",None))

    def test_crop(self):
        from PySide6.QtGui import QImage
        from PySide6.QtCore import QBuffer,QIODevice
        buf = QBuffer()
        buf.open(QIODevice.OpenModeFlag.WriteOnly)
        image = QImage(200,120,QImage.Format.Format_RGB32)
        image.fill(0)
        image.save(buf,"PNG")
        detail = QImage.fromData(arch.detail_png(bytes(buf.data()),[0,.25,.5,.75]))
        self.assertEqual((detail.width(),detail.height()),(100,60))

    def test_loopback_only(self):
        self.assertEqual(mot_ai.local_url("http://localhost:8189"),"http://127.0.0.1:8189")
        for addr in ["http://remote:8189","http://127.0.0.1@example.com","https://example.com"]:
            with self.assertRaises(RuntimeError):
                mot_ai.local_url(addr)

    def test_workflow(self):
        for mode,kind in ((1,"ImageUpscaleWithModel"),(2,"SeedVR2TemporalMerge")):
            graph = mot_ai.workflow(mode,"test.mp4",640,360,24)
            self.assertIn(kind,[n["class_type"] for n in graph.values()])
            for node in graph.values():
                for inp in node["inputs"].values():
                    if isinstance(inp,list):
                        self.assertIn(inp[0],graph)

    def test_trial_source_arguments(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(mot_ai,"restore") as restore:
            src = Path(tmp)/"source.mp4"
            src.touch()
            mot_enhance.process("ffmpeg",{"path":str(src),"in":1.5,"dur":5},Path(tmp)/"result.mp4",
                                mot_enhance.settings({"mode":2}),True,Mock(),lambda:False)
            self.assertEqual(restore.call_args.args[1],["-ss","1.5","-i",str(src),"-t","2.0"])

    def test_removed_job_stops_waiting(self):
        import io
        client = Mock()
        client.queue.return_value = "ours"
        client._req.side_effect = [io.BytesIO(b'{"queue_running":[],"queue_pending":[]}'),io.BytesIO(b'{}')]
        client.wait.side_effect = lambda pid,tick,**kw: tick(1)
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/"sample.mp4"
            source.touch()
            with self.assertRaisesRegex(RuntimeError,"removed"):
                mot_ai.segment(client,2,source,None,640,360,24,Mock(),lambda:False)
        client.interrupt.assert_not_called()
