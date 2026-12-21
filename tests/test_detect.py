import importlib.util
import json
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np

if importlib.util.find_spec("scipy"):
    import detect as d


def frame(y=0, top=True):
    # Off-axis square frame at a nonzero offset.
    c = np.array([1.0, 0.0, -3.0])
    axis = np.array([0.8, 0.0, 0.6])
    pts = []
    for h in np.arange(0.3, 2.82, 0.08):
        for side in [-1, 1]:
            pts.append(c + side * axis * 1.4 + [0, h + y, 0])
    if top:
        for x in np.arange(-1.4, 1.4, 0.08):
            pts.append(c + x * axis + [0, y + 2.8, 0])
    return np.array(pts)


@unittest.skipUnless(importlib.util.find_spec("scipy"), "Optional scipy")
class Candidates(unittest.TestCase):
    def test_horizontal_square(self):
        u = np.array([0.6, 0, -0.8])
        r = np.array([0.8, 0, 0.6])
        c = np.array([1, 2.8, -3]) + 1.4 * u
        p = np.vstack(
            [
                frame(),
                [
                    c + i * x + 1.4 * j * s
                    for x in np.arange(-1.4, 1.4, 0.07)
                    for i, j in [(u, r), (r, u)]
                    for s in (-1, 1)
                ],
            ]
        )
        seeds = d.detect(frame(), 2.8, 2.8, 0.45)
        self.assertFalse(d.horizontal(frame(), seeds, 2.8))
        items = d.horizontal(p, seeds, 2.8)
        self.assertEqual(len(items), 1)
        np.testing.assert_allclose(items[0]["center"], c, atol=0.08)
        self.assertEqual(items[0]["normal_axis"], [0, 1, 0])
        panel = [
            c + x * r + z * u
            for x in np.arange(-1, 1, 0.1)
            for z in np.arange(-1, 1, 0.1)
        ]
        self.assertFalse(d.horizontal(np.vstack([p, panel]), seeds, 2.8))

    def test_rotation_and_axis(self):
        items = d.detect(frame(), 2.8, 2.8, 0.4)
        self.assertEqual(len(items), 1)
        np.testing.assert_allclose(items[0]["center"], [1, 1.4, -3], atol=0.06)
        self.assertAlmostEqual(
            abs(np.dot(items[0]["normal_axis"], [0.6, 0, -0.8])), 1, places=2
        )
        self.assertNotIn("normal", items[0])
        self.assertNotIn("opening", items[0])

    def test_stacked(self):
        items = d.detect(np.vstack([frame(), frame(2.8)]), 2.8, 2.8, 0.4)
        np.testing.assert_allclose(
            sorted(x["center"][1] for x in items), [1.4, 4.2], atol=0.06
        )

    def test_missing_crossbar_and_wrong_span(self):
        self.assertFalse(d.detect(frame(top=False), 2.8, 2.8, 0.4))
        self.assertFalse(d.detect(frame(), 1.7, 2.8, 0.2))

    def test_filled_panel(self):
        panel = np.array(
            [
                [1 + x * 0.8, y, -3 + x * 0.6]
                for x in np.arange(-1, 1, 0.08)
                for y in np.arange(0.5, 2.4, 0.1)
            ]
        )
        self.assertFalse(d.detect(np.vstack([frame(), panel]), 2.8, 2.8, 0.4))

    def test_spirula(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "points.ply"
            path.write_bytes(
                b"ply\nformat binary_little_endian 1.0\nelement vertex 2\nproperty float x\nproperty float y\nproperty float z\nend_header\n"
                + struct.pack("<6f", 1, -2, 3, 0, 5, 0)
            )
            p = d.cloud(path, "spirula", 2, 1, 10)
            np.testing.assert_allclose(p, [[2, 3, -6]])

    def test_review_file(self):
        with tempfile.TemporaryDirectory() as td:
            out = Path(td)
            pts = frame()
            items = d.detect(pts, 2.8, 2.8, 0.45)
            px = d.overlay(pts, items, out / "candidates.png")
            d.review(out, pts, items, px, dict(candidates=items, height=2.8))
            html = (out / "index.html").read_text(encoding="utf8")
            self.assertNotIn("MAP_BASE64", html)
            self.assertNotIn("/*MODEL*/null", html)
            self.assertIn(json.dumps(items), html)
