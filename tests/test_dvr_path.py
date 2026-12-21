import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np

from dvr_path import extract, same_scene


class Registered(unittest.TestCase):
    def make(self, names):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        f = Path(td.name) / "images.bin"
        meta = struct.pack("<i7di", 1, 2**-0.5, 0, 0, 2**-0.5, 1, 0, 0, 1)
        f.write_bytes(
            struct.pack("<Q", len(names))
            + b"".join(meta + n.encode() + bytes(9) for n in names)
        )
        return f

    def test_time_and_pose(self):
        f = self.make(["dvr/f5_t200.jpg", "survey/0.jpg", "dvr/f1_t100.jpg"])
        np.testing.assert_allclose(
            extract(f, "dvr", np.eye(4)), [[0.1, 0, 1, 0], [0.2, 0, 1, 0]], atol=1e-7
        )

    def test_take(self):
        f = self.make(["take000/0000.jpg", "take000/0030.jpg"])
        m = same_scene(dict(frame="spirula", meters_per_unit=2, ground=1))
        np.testing.assert_allclose(
            extract(f, "take000", m, 30), [[0, 0, -1, 2], [1, 0, -1, 2]], atol=1e-7
        )
        with self.assertRaises(ValueError):
            extract(f, "take000", m)
        with self.assertRaises(ValueError):
            extract(f, "unknown", m, 30)

    def test_duplicate_and_bad_registration(self):
        f = self.make(["dvr/00000.jpg", "dvr/00000.jpg"])
        with self.assertRaises(ValueError):
            extract(f, "dvr", np.eye(4), 30)
        with self.assertRaises(ValueError):
            extract(f, "dvr", np.zeros((4, 4)), 30)
