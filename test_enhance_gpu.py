import threading
import unittest
from unittest.mock import Mock, patch

import enhance_gpu as gpu


class EnhanceGpuTests(unittest.TestCase):
    def test_concurrent_order(self):
        barrier = threading.Barrier(2, timeout=5)
        def run(client, job, label, stopped):
            if job < 2:
                barrier.wait()
            return client, job
        self.assertEqual(gpu.distribute("AB", range(5), run, lambda: False),
                         [('A',0), ('B',1), ('A',2), ('B',3), ('A',4)])

    def test_cancel(self):
        run = Mock()
        with self.assertRaisesRegex(RuntimeError, "Stopped"):
            gpu.distribute("AB", range(4), run, lambda: True)
        run.assert_not_called()

    def test_error(self):
        with self.assertRaisesRegex(ValueError, "failed"):
            gpu.distribute("AB", range(4), Mock(side_effect=ValueError("failed")), lambda: False)

    def test_single_gpu_preference(self):
        with patch("engine.installed", return_value=True), patch("engine.want_both_gpus", return_value=False):
            self.assertFalse(gpu.eligible(20))

    def test_release_only_when_idle(self):
        stack = Mock()
        with patch.object(gpu, "_pool", (stack, [])), patch.object(gpu, "_timer", None):
            with gpu._lock:
                gpu.release_idle()
                stack.close.assert_not_called()
            gpu.release_idle()
            gpu.release_idle()
            stack.close.assert_called_once()
