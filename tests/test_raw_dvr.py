import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

try:
    import cv2
    import scipy  # noqa: F401 - optional dependency check
except ImportError:
    raise unittest.SkipTest("Install requirements-dvr.txt")

import raw_dvr as raw
from dvr_constraints import solve
from dvr_features import read_matches
from dvr_pose import pnp


class DVR(unittest.TestCase):
    def test_visibility(self):
        ms = np.arange(180) * 33
        weights = np.ones(180)
        weights[60:90] = 0
        weights[120:124] = 0
        keep, r = raw.quality(ms, np.zeros((180, 3)), weights, np.zeros(180))
        self.assertFalse(keep[50:100].any())
        self.assertTrue(keep[120:124].all())
        self.assertEqual(r["anchors"], 146)
        self.assertFalse(keep[0] or keep[-1])

    def test_reject(self):
        ms = np.arange(180) * 33
        w = np.ones(180)
        w[20:140] = 0
        for bad in (w, np.zeros(180), np.full(180, np.nan)):
            with self.assertRaises(raw.InsufficientCoverage):
                raw.quality(ms, np.zeros((180, 3)), bad, np.zeros(180))

    def test_unsafe_match(self):
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "matches.bin"
            f.write_bytes(struct.pack("<4sIII", b"VKMT", 5, 1, 4) + b"../x" + bytes(8))
            with self.assertRaises(ValueError):
                read_matches(f)

    def test_fisheye_translation(self):
        cal = raw.CAL
        K = np.array([[cal["fx"], 0, 480], [0, cal["fy"], 360], [0, 0, 1.0]])
        c = np.array([125.0, -92.0, 3.0])
        points = c + np.random.default_rng(1).uniform([-2, -2, 4], [2, 2, 9], (80, 3))
        uv, _ = cv2.fisheye.projectPoints(
            points[:, None, :], np.zeros(3), -c, K, np.array(cal["k"])
        )
        uv[:8] = 0
        estimated = pnp((uv[:, 0], points), cal)
        np.testing.assert_allclose(estimated[0], c, atol=0.001)

    def test_motion(self):
        t = np.arange(75) * 33
        i = np.arange(len(t) - 1)
        rot = np.diag([1.0, -1.0, -1.0])
        poses = {
            k: (np.array([k / 1000.0, 0.0, 2.0]), rot, np.arange(90), 0.2)
            for k in t
            if not 700 < k < 900
        }
        edges = (
            t,
            i,
            i + 1,
            np.tile(rot @ rot, (len(i), 1, 1)),
            np.tile([1.0, 0, 0], (len(i), 1)),
        )
        _, pos, _, _, _ = solve(poses, edges, 0.0)
        np.testing.assert_allclose(pos[:, 0], t / 1000.0, atol=0.1)
