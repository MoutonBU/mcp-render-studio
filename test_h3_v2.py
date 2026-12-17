import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from io import BytesIO
from unittest.mock import Mock

import h3_profiles as hp
import video_workflows as vw
from mot_h3_v2 import choose_curve


class AdaptiveTests(unittest.TestCase):
    def test_graph(self):
        base = vw.multigpu(vw.set_references(vw.minimax_h3_ref("m","c","v","a"),2*["frame.png"]),2)
        for profile in hp.PROFILES:
            low,high = profile.dimensions(1920,1080)
            graph = hp.refine(base,profile,low,high)
            self.assertTrue(hp.adaptive(graph,set(base),dict(detail=88,motion=76)))
            node, = [n["inputs"] for n in graph.values() if n["class_type"]==hp.V2_NODE]
            self.assertEqual(node["detail"],88)
            self.assertEqual(graph[node["base"][0]]["inputs"]["sigmas"],profile.sigmas)
            first = graph[node["draft"][0]]["inputs"]
            self.assertEqual(first["noise"],base[node["draft"][0]]["inputs"]["noise"])
            self.assertFalse(hp.adaptive(graph,set(base)))
        self.assertFalse(hp.adaptive(base,set(base)))

    def test_lines(self):
        base = vw.set_references(vw.minimax_h3_ref("m","c","v","a"),["frame.png"])
        graph = hp.line_final(base,(1280,736),(1920,1088))
        self.assertTrue(hp.adaptive(graph,set(base),lines=True))
        node, = [n["inputs"] for n in graph.values() if n["class_type"]==hp.V2_NODE]
        self.assertEqual(node["draft"],["11",0])
        self.assertTrue(node["lines"])
        self.assertEqual(choose_curve([.8,.3158,0],.406,-1,-1,True),[.8,.30,0])

    def test_bounds(self):
        for profile in hp.PROFILES:
            base = list(map(float,profile.sigmas.split(",")))
            slow = choose_curve(base,.3,30,90,False)
            fast = choose_curve(base,.8,30,90,False)
            self.assertLess(fast[0],base[0])
            self.assertGreater(slow[0],base[0])
            for curve in (fast,slow):
                self.assertEqual(len(curve),len(base))
                self.assertEqual(curve[-1],0)
                self.assertEqual(curve,sorted(curve,reverse=True))

    def test_install(self):
        with TemporaryDirectory() as folder:
            nodes = Path(folder)/"ComfyUI"/"custom_nodes"
            nodes.mkdir(parents=True)
            self.assertTrue(hp.install_v2(folder))
            path = nodes/"mot_h3_v2.py"
            path.write_bytes(b"unrelated")
            self.assertFalse(hp.install_v2(folder))
            self.assertEqual(path.read_bytes(),b"unrelated")
        client = Mock()
        client._req.return_value = BytesIO(b'{"MOT_H3RefinementV2":{}}')
        self.assertTrue(hp.supports_v2(client))
        client._req.side_effect = TimeoutError()
        self.assertFalse(hp.supports_v2(client))
