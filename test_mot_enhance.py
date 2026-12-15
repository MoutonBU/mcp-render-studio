import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import mot_enhance as me


class EnhanceTests(unittest.TestCase):
    def test_legacy_defaults(self):
        self.assertEqual(me.settings(), dict(protect=True, mode=0, style=1, size=0, rate=0, auto=False))
        self.assertEqual(me.settings(dict(style=9, rate=-1, auto="false")), me.settings())

    def test_adaptive_sharpening(self):
        for style in (0,1):
            opts = me.settings(dict(style=style))
            self.assertIn("cas=strength=", me.filters(opts,adaptive=True))
            self.assertIn("planes=1", me.filters(opts,adaptive=True))
            self.assertNotIn("cas=", me.filters(opts))
            opts["motion_finished"] = True
            self.assertTrue(me.filters(opts,adaptive=True).startswith("null,"))
        self.assertIn("hqdn3d", me.filters(me.settings(dict(style=2)),adaptive=True))

    def test_older_ffmpeg(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(me,"encode") as encode:
            src = Path(tmp)/"video.mp4"
            src.touch()
            encode.side_effect = [RuntimeError("No such filter: 'cas'"), "ok"]
            result = me.process("ffmpeg",dict(path=src),Path(tmp)/"out.mp4",
                                me.settings(),False,Mock(),lambda:False)
            self.assertEqual(result,"ok")
            self.assertIn(me.filters(me.settings()),encode.call_args.args[1])

    def test_output_controls(self):
        original = me.filters(me.settings())
        self.assertNotIn("scale=", original)
        self.assertNotIn("fps=", original)
        large = me.filters(me.settings(dict(size=3,rate=3)))
        self.assertIn("7680", large)
        self.assertIn("fps=60", large)

    def test_cancel_and_protect_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp)/"original.mp4"
            source.write_bytes(b"original")
            dest = Path(tmp)/"new.mp4"
            for output, message in [(source,"new output"),(dest,"Stopped")]:
                with self.assertRaisesRegex(RuntimeError,message):
                    me.process("ffmpeg",dict(path=source),output,me.settings(),False,print,lambda:True)
            self.assertEqual(source.read_bytes(),b"original")
            self.assertFalse(dest.exists())

    def test_auto_optional_and_safe_on_error(self):
        media, edit = Mock(), Mock()
        canvas = Mock(_stopped=False)
        edit._finish.return_value = "baseline.mp4"
        with patch.dict("sys.modules",node_media=media,node_vedit=edit), patch.object(me,"process") as run:
            args = (canvas, Mock(), "input.mp4", Mock())
            self.assertEqual(me.finish(*args,me.settings()), ("baseline.mp4",""))
            run.assert_not_called()
            run.side_effect = RuntimeError("Encoder failed")
            path, note = me.finish(*args,me.settings(dict(auto=True)))
            self.assertEqual(path,"baseline.mp4")
            self.assertIn("Encoder failed",note)
            run.side_effect = RuntimeError("Stopped.")
            with self.assertRaisesRegex(RuntimeError,"Stopped"):
                me.finish(*args,me.settings(dict(auto=True)))
