import unittest
from unittest.mock import Mock, patch

import node_canvas  # Load the canvas before its media plug-ins.
import mot_enhance
import timeline_editor as te


class StudioPreviewTests(unittest.TestCase):
    def test_preview_quality_and_export(self):
        with patch("node_media.has_audio",return_value=True):
            for size,scaled in (((3840,2160),(1920,1080)),((1080,1920),(1080,1920)),((800,450),(800,450))):
                m = te.new_model(size)
                te.add_clip(m,"V1","test.mp4",2.)
                for quick,expected,crf in ((True,scaled,"17"),(False,size,"16")):
                    args,_ = te.compose_command(m,"out.mp4",quick)
                    self.assertIn("scale=%d:%d"%expected," ".join(args))
                    self.assertEqual(args[args.index("-crf")+1],crf)
                    self.assertIn("-c:a",args)

    def test_replay_does_not_discard_timeline(self):
        import node_timeline_edit as edit
        node = Mock()
        node._pv_file = "original.mp4"
        node.tl_prev.preview_cache = ("preview.mp4",b"cached")
        node.tl_prev.active.return_value = False
        mot_enhance.replay_preview(node)
        self.assertEqual(node.tl_prev.proxy._media_bytes,b"cached")
        self.assertTrue(node.tl_prev.previewing)
        edit._tl_play(node)
        self.assertEqual(node.tl_prev.play_from.call_count,2)
        edit._tl_pos(node,1.5)
        node.tl_view.set_playhead_quiet.assert_not_called()
        self.assertEqual(node._pv_file,"original.mp4")

    def test_frame_mapping(self):
        from studio_inspect import original_index
        self.assertEqual([original_index(i,30,24,1) for i in range(5)],[24,25,26,26,27])
        self.assertEqual(original_index(59,30,24,0),47)
        self.assertEqual(original_index(0,24,24,2),48)

    def test_reject_cut_and_track_motion(self):
        import cv2 as cv
        import numpy as np
        from fusion_reference import motion_pair
        flow = cv.DISOpticalFlow_create(cv.DISOPTICAL_FLOW_PRESET_ULTRAFAST)
        frame = np.random.default_rng(3).integers(0,100,(180,320),dtype=np.uint8)
        self.assertEqual(motion_pair(flow,frame,frame+100,640,360),(None,None))
        a,b = motion_pair(flow,frame,np.roll(frame,2,axis=1),640,360)
        self.assertAlmostEqual(float(np.median(a[...,0])),4,delta=1)
        self.assertAlmostEqual(float(np.median(b[...,0])),-4,delta=1)
