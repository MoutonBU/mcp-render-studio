import tempfile
from types import SimpleNamespace as NS
from pathlib import Path
from unittest import TestCase
import numpy as np
import studio_review as studio
import production_core


class ReviewTests(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def test_sequence(self):
        for name in ("a.0001.exr","a.0003.exr","a.1.exr","b.0002.exr"):
            (self.root/name).touch()
        files,gaps = studio.sequence(self.root/"a.0003.exr")
        self.assertEqual((len(files),gaps),(2,1))

    def test_reference_weights(self):
        wf = {"wf":{"1":{"class_type":"IPAdapter","inputs":{"weight":.25}},
                    "2":{"class_type":"IPAdapter","inputs":{"weight":["3",0]}}}}
        n = NS(nid=4,model=NS(currentText=lambda:"Test"))
        settings = {"4":{"model":"Test","values":{"IPAdapter/1":.75,"IPAdapter/2":.2}}}
        out = studio.adjusted(wf,n,settings)
        self.assertEqual(out["wf"]["1"]["inputs"]["weight"],.75)
        self.assertEqual(wf["wf"]["1"]["inputs"]["weight"],.25)
        self.assertEqual(out["wf"]["2"],wf["wf"]["2"])
        settings["4"]["model"]="Other"
        self.assertIs(studio.adjusted(wf,n,settings),wf)

    def test_exr(self):
        import OpenEXR
        path = str(self.root/"shot.exr")
        x = np.linspace(0,1,256,dtype=np.float32).reshape(16,16)
        OpenEXR.File({},{"R":x,"G":x,"B":x,"Z":x,"A":x,"N.X":x*2-1,
                          "N.Y":x,"N.Z":x}).write(path)
        before = Path(path).read_bytes()
        for role in ["Depth","Mask","Normal","Beauty"]:
            im = studio.preview(path,role,0,"","","",32)
            self.assertEqual(im.width(),16)
            self.assertLess(im.pixelColor(0,0).red(),5)
            self.assertGreater(im.pixelColor(15,15).red(),250)
        self.assertEqual(Path(path).read_bytes(),before)

    def test_hdr_ocio(self):
        import cv2
        import PyOpenColorIO as ocio
        path = str(self.root/"shot.hdr")
        cv2.imwrite(path,np.full((8,8,3),.5,dtype=np.float32))
        config = self.root/"raw.ocio"
        config.write_text(ocio.Config.CreateRaw().serialize())
        image = studio.preview(path,"Beauty",0,str(config),"raw","raw",4)
        self.assertEqual(image.width(),4)
        self.assertIn(image.pixelColor(0,0).red(),(127,128))

    def test_scripts(self):
        for host in ("Blender","3ds Max","Houdini","Unreal"):
            compile(studio.bridge(host,["Unicode ñ's.exr"]),host,"exec")

    def test_preflight(self):
        n = NS(kind="video",nid=3,is_local=lambda:False,caps=(1,0,0),
               use=NS(currentIndex=lambda:2,isEnabled=lambda:True),port_enabled=lambda k:True)
        c = NS(inputs_of=lambda n:[NS(out_type="image",path=__file__)]*2)
        self.assertIn("2 connected",production_core.issues(c,n)[0])
        n.caps=(2,0,0)
        self.assertEqual(production_core.issues(c,n),[])

    def test_signature(self):
        n = NS(kind="gen",extra_json=lambda:{"prompt":"a"},nid=4)
        c = NS(inputs_of=lambda n:[],directions={})
        first = studio.fingerprint(c,n)
        self.assertEqual(first,studio.fingerprint(c,n))
        c.directions["4"]={"Lens":"35 mm"}
        self.assertNotEqual(first,studio.fingerprint(c,n))
        self.assertIn("35 mm",studio.guided(c,n,"frame"))

    def test_direction_does_not_add_edit_steps(self):
        c = NS(directions={"1":{"Lens":"50 mm","Preserve":"a\nb","Composition":"Wide"}})
        result = studio.guided(c,NS(nid=1),"change sky\nchange ground")
        self.assertEqual(len(result.splitlines()),2)
