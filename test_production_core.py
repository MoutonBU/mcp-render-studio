import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import Mock, patch
import production_core as core


class ProductionTests(TestCase):
    def test_recover_previous(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"board.json"
            canvas = NS(store=path, win=NS(toast=Mock()))
            original = dict(nodes=[dict(id=1)],pending_cards=[1])
            core.save_workspace(path,json.dumps(original).encode())
            core.save_workspace(path,b'{"nodes":[]}')
            path.write_bytes(b'broken')
            self.assertEqual(core.load_workspace(canvas),original)
            self.assertEqual(json.loads(path.read_bytes()),original)
            self.assertEqual(next(Path(tmp).glob("*.damaged-*")).read_bytes(),b'broken')

    def test_no_overwrite_damaged(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"x.json"
            path.write_bytes(b'broken')
            with self.assertRaises(OSError):
                core.save_workspace(path,b'{"nodes":[]}')
            self.assertEqual(path.read_bytes(),b'broken')

    def test_both_damaged_still_saves(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"x.json"
            path.write_bytes(b'broken')
            Path(str(path)+".previous").write_bytes(b'also broken')
            self.assertIsNone(core.load_workspace(NS(store=path, win=NS(toast=Mock()))))
            core.save_workspace(path,b'{"nodes":[]}')
            self.assertEqual(sorted(p.read_bytes() for p in Path(tmp).glob("*.damaged-*")),[b'also broken',b'broken'])

    def test_preflight(self):
        c=NS(_lost_wires=[[10,3]],inputs_of=lambda n:[NS(out_type="audio",title="Voice",path="missing.wav")])
        self.assertEqual(len(core.issues(c,NS(nid=3,port_enabled=lambda t:False))),3)

    def test_relink(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"new.mp4"
            path.write_bytes(b"test")
            record=dict(id=1,kind="vfile",path="lost.mp4")
            target=NS(nid=2)
            c=NS(nodes=[target],wires=[],_unloaded=[record],_lost_wires=[[1,2]],_lost_slots=[3],
                 connect_nodes=Mock(return_value=True),touch=Mock())
            def make(data,pos,nid):
                n=NS(nid=nid,path=data["path"])
                c.nodes.append(n)
                return n
            c._make=make
            self.assertTrue(core.relink(c,record,str(path)))
            c.connect_nodes.assert_called_once_with(c.nodes[1],target,3)
            self.assertFalse(c._lost_wires)

    @patch("production_core.urllib.request.urlopen")
    @patch("production_core.subprocess.run")
    def test_probe(self,run,url):
        run.return_value.stdout="0, GPU A, 1, 2, 3, 4\n1, GPU B, 2, 3, 4, 5"
        url.return_value.__enter__.return_value.read.side_effect=[b'{"devices":[]}',b'{"Loaded":{}}']
        result=core.diagnostics("http://localhost:8188",{"Loaded","Missing"})
        for word in ("GPU A","GPU B","Missing node types · Missing"):
            self.assertIn(word,result)

class LostWireTests(TestCase):
    def test_deleted_or_rewired_cards_stop_blocking(self):
        import node_canvas
        canvas = NS(_lost_wires=[[1,3],[2,3],[4,5]], _lost_slots=[0,1,None])
        node_canvas.NodeCanvas._forget_lost(canvas, lambda a,b: b==3 and a==1)
        self.assertEqual((canvas._lost_wires,canvas._lost_slots),([[2,3],[4,5]],[1,None]))
