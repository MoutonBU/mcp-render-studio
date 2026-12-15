import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import node_canvas  # registers the media card classes before node_media
import starlight as st


class StarlightTests(unittest.TestCase):
    def test_choices(self):
        self.assertIsNone(st.choice(6))
        self.assertEqual([st.choice(i) for i in range(7,12)],list(st.MODELS))
        self.assertIsNone(st.choice(12))

    def test_separate_copies(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp)/"original.mov"
            src.write_bytes(b"video")
            files = [st.prepare(dict(path=src), name, False, tmp) for name in st.MODELS*2]
            self.assertEqual(len(set(files)),10)
            self.assertTrue(all(p.read_bytes()==src.read_bytes() for p in files))

    def test_trim_and_preview(self):
        with tempfile.TemporaryDirectory() as tmp, patch("node_media.run_ffmpeg") as encode:
            source = Path(tmp)/"source.mp4"
            source.touch()
            for duration,trial in [(1.5,True),(4,True),(4,False)]:
                st.prepare({"path":source,"in":2.5,"dur":duration},st.MODELS[0],trial,tmp)
                args = encode.call_args.args[0]
                self.assertEqual(float(args[args.index("-ss")+1]),2.5)
                self.assertEqual(float(args[args.index("-t")+1]),min(2,duration) if trial else duration)
