import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
from PIL import Image
import pano360 as p
import pano_job
import pano_web


class PanoramaTests(unittest.TestCase):
    def test_overlap(self):
        front = np.full((100,100,3),200,np.uint8)
        view,mask = p.guide(1,100,[front])
        self.assertGreater(mask[:,0].mean(),.9)
        self.assertFalse(mask[:,50:].any())
        self.assertEqual(view[50,0,0],200)
        self.assertFalse(p.guide(2,100,[front])[1].any())

    def test_directions_and_poles(self):
        colors = np.array([[240,0,0],[0,240,0],[0,0,240],[180,210,120],[100,100,100],[220,220,220]],np.uint8)
        frames = np.broadcast_to(colors[:,None,None],(6,64,64,3))
        with patch("pano_cuda.compile_kernel",side_effect=OSError()):
            result = p.stitch(frames,512,lambda s:None)
        for k,(yaw,pitch) in enumerate([(0,0),(90,0),(180,0),(-90,0),(0,90),(0,-90)]):
            view = p.viewport(result,101,101,yaw,pitch,80)
            np.testing.assert_array_equal(view[50,50],colors[k])
        np.testing.assert_array_equal(result[:,0],result[:,-1])

    def test_continuous_rays(self):
        frames = []
        for i in range(6):
            xyz = p.square_rays(128,i)
            frames.append(np.rint(127+120*xyz/np.linalg.norm(xyz,axis=-1,keepdims=True)).astype(np.uint8))
        output = p.stitch(frames,512,lambda s:None)
        expected = np.empty_like(output)
        p.cpu(np.stack(frames),512,expected)
        self.assertLessEqual(np.abs(expected.astype(float)-output).max(),2)
        self.assertLessEqual(np.abs(np.diff(output.astype(float),axis=1)).max(),4)

    def test_cad_depth(self):
        verts = np.array([[-2,-2,2],[2,-2,2],[2,2,2],[-2,2,2]],np.float32)
        faces = np.array([[0,1,2],[2,3,0]],np.int32)
        soup = verts,faces,np.full((2,3),125,np.uint8)
        for scene in ("room:a","site:b"):
            cad = soup,scene,[0,0,0],np.eye(3)
            _,depth,view = pano_job.capture(cad,0,128)
            self.assertAlmostEqual(view.depth(.5,.5),2)
            self.assertGreater(depth[64,64],0)
            self.assertEqual(view.scene,scene)

    def test_self_contained_html(self):
        with tempfile.TemporaryDirectory() as folder:
            image = Path(folder)/"private.png"
            dest = image.with_suffix(".html")
            Image.new("RGB",(128,64)).save(image)
            pano_web.export(image,dest)
            page = dest.read_text(encoding="utf8")
            self.assertIn("data:image/jpeg;base64,",page)
            self.assertNotIn("private.png",page)
            self.assertNotIn("https://",page)
            Image.new("RGB",(128,90)).save(image)
            with self.assertRaises(ValueError):
                pano_web.export(image,dest)


class ResumeTests(unittest.TestCase):
    def test_failed_run_continues_without_paying_twice(self):
        import io
        import threading
        from types import SimpleNamespace as NS
        with tempfile.TemporaryDirectory() as folder:
            outputs = Path(folder)
            source = outputs/"render.png"
            Image.new("RGB",(160,90),(90,120,150)).save(source)
            data = io.BytesIO()
            Image.new("RGB",(64,64),(120,130,140)).save(data,"PNG")
            calls = []

            def generate(*args,**kwargs):
                if len(calls)==3:
                    raise RuntimeError("network down")
                calls.append(args)
                return [data.getvalue()]

            def run(root):
                return pano_job.render(NS(store=None),str(source),root,False,"m","1K",512,70,None,
                                       {"memory":False},"key",threading.Event(),lambda s:None)

            sig = pano_job.signature(str(source),False,"m","1K",70,None,{"memory":False})
            root = outputs/"MOT 360 a"
            root.mkdir()
            pano_job.remember(root,sig)
            with patch("cloud_client.generate",side_effect=generate), patch("pano_cuda.compile_kernel",side_effect=OSError()):
                with self.assertRaises(RuntimeError):
                    run(root)
                self.assertEqual(pano_job.unfinished(outputs,sig),(root,3))
                calls.append(None)                      # the network is back
                run(root)
            self.assertEqual(len(calls)-1,6)            # six paid views in total, none twice
            self.assertEqual(pano_job.unfinished(outputs,sig),(None,0))

    def test_other_settings_start_a_new_run(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder)/"render.png"
            Image.new("RGB",(16,16)).save(source)
            args = dict(source=str(source),outdoor=False,model="m",tier="1K",fov=70,cad=None,state={"memory":False})
            base = pano_job.signature(**args)
            for change in (dict(model="other"),dict(tier="2K"),dict(fov=60),dict(outdoor=True)):
                self.assertNotEqual(pano_job.signature(**dict(args,**change)),base)
            mesh = (np.zeros((3,3),np.float32),np.array([[0,1,2]]),np.zeros((1,3),np.uint8))
            cad = (mesh,"room:a",[0,0,0],np.eye(3))
            painted = ((mesh[0],mesh[1],np.full((1,3),9,np.uint8)),"room:a",[0,0,0],np.eye(3))
            self.assertNotEqual(pano_job.signature(**dict(args,cad=cad)),pano_job.signature(**dict(args,cad=painted)))
            self.assertIsNone(pano_job.finished_view(folder))
