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
