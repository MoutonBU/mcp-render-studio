import unittest
from unittest.mock import patch
import types
import cloud_catalog as catalog
import cloud_models as models


class ReferenceTests(unittest.TestCase):
    def caps(self,*tags):
        fields = dict(type={"enum":["prompt","first_frame","last_frame",*tags]},url={"type":"string"})
        doc = {"components":{"schemas":{"Content":{"properties":fields}}}}
        return catalog.kling_reference_caps(doc,dict(contents={"maxItems":3,"items":{"$ref":"#/components/schemas/Content"}}))

    def test_frames_only(self):
        self.assertEqual(self.caps(),dict(mi=0,mv=0,media_limit=2))

    def test_video_only(self):
        self.assertEqual(self.caps("feature_video"),dict(mi=0,mv=2,media_limit=2))

    def test_reference_request(self):
        sp = dict(id="kling/kling-4.5-preview",frames=True,refs=True,ress=["720p"],durs=[5],ratios=[],**self.caps("refer_image"))
        def build(images,clips):
            return models.kling_contents_body(sp,"pan",None,None,images,clips,[],5,None,"720p")[1]
        with patch.dict("sys.modules",link_host=types.SimpleNamespace(active=lambda:False)):
            self.assertEqual(build([b"test"],[])["contents"][1]["type"],"refer_image")
            with self.assertRaises(models.CloudError):
                build([],["video"])
            with self.assertRaises(models.CloudError):
                build([b"x"]*3,[])
