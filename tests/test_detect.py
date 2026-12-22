import importlib.util
import json
import shutil
import struct
import subprocess
import sys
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

    def test_empty_filters(self):
        info = {}
        for points, span, height, threshold, reason, hint in [
            (frame() * 0.5, 2.8, 2.8, 21, "insufficient_posts", "scale"),
            (frame(), 1.6, 2.8, 21, "span_mismatch", "--span"),
            (frame(), 2.8, 4, 21, "frame_geometry", "--height"),
            (frame(top=False), 2.8, 2.8, 21, "frame_geometry", "rails"),
            (frame(), 3, 2.8, 24, "below_min_score", "--min-score"),
        ]:
            with self.subTest(reason=reason, height=height):
                self.assertFalse(
                    d.detect(points, span, height, 0.45, threshold, diagnostics=info)
                )
                self.assertEqual(info["reason"], reason)
                self.assertIn(hint, info["hint_en"])
                for option in ("--meters-per-unit", "--span", "--height", "--frame"):
                    self.assertIn(option, info["hint_ja"])
                    self.assertIn(option, info["hint_en"])
                if reason == "insufficient_posts":
                    self.assertIsNone(info["median_nearest_post_m"])
                else:
                    self.assertAlmostEqual(
                        info["median_nearest_post_m"], 2.8, delta=0.06
                    )
                if reason == "below_min_score":
                    self.assertLess(info["best_score"], threshold)
                    self.assertEqual(info["matching_pairs"], 1)
        self.assertEqual(
            d.detect(frame(), 2.8, 2.8, 0.45, diagnostics=info),
            d.detect(frame(), 2.8, 2.8, 0.45),
        )
        self.assertEqual(info, {})

    def test_single_post(self):
        post = frame(top=False)[::2]
        info = {}
        self.assertFalse(d.detect(post, 2.8, 2.8, 0.45, diagnostics=info))
        self.assertEqual(info["post_count"], 1)
        self.assertEqual(info["reason"], "insufficient_posts")
        self.assertIsNone(info["median_nearest_post_m"])

    def test_cli_no_candidates(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ply = root / "frames.ply"
            xyz = np.vstack([frame() + [0, 0, z] for z in (0, 8, 16)])
            ply.write_bytes(
                (
                    f"ply\nformat binary_little_endian 1.0\nelement vertex {len(xyz)}\n"
                    "property float x\nproperty float y\nproperty float z\nend_header\n"
                ).encode()
                + xyz.astype("<f4").tobytes()
            )

            def run(name, scale, span):
                return subprocess.run(
                    [
                        sys.executable,
                        str(Path(d.__file__)),
                        str(ply),
                        "--frame",
                        "y-up",
                        "--meters-per-unit",
                        str(scale),
                        "--span",
                        str(span),
                        "--height",
                        "2.8",
                        "--out",
                        str(root / name),
                    ],
                    capture_output=True,
                )

            normal = run("valid", 1, 2.8)
            self.assertEqual(normal.returncode, 0, normal.stderr)
            self.assertEqual(
                json.loads(normal.stdout), {"status": "review_required", "count": 3}
            )
            width = run("width", 1, 1.6)
            self.assertEqual(width.returncode, 0, width.stderr)
            result = json.loads(width.stdout)
            self.assertEqual(result["status"], "no_candidates")
            self.assertEqual(result["count"], 0)
            info = result["diagnostics"]
            self.assertEqual(info["post_count"], 6)
            self.assertEqual(info["matching_pairs"], 0)
            self.assertEqual(info["reason"], "span_mismatch")
            self.assertAlmostEqual(info["median_nearest_post_m"], 2.8, delta=0.06)
            report = json.loads(
                (root / "width/candidates.json").read_text(encoding="utf8")
            )
            self.assertEqual(report["diagnostics"], info)
            self.assertEqual(report["candidates"], [])
            self.assertEqual(report["span"], 1.6)
            self.assertEqual(report["meters_per_unit"], 1)
            page = root / "width/index.html"
            self.assertIn(json.dumps(info), page.read_text(encoding="utf8"))
            if shutil.which("node"):
                subprocess.run(
                    [
                        "node",
                        str(Path(__file__).with_name("empty-review.mjs")),
                        str(page),
                    ],
                    check=True,
                )
            large = run("scale-large", 2.5, 2.8)
            self.assertEqual(large.returncode, 0, large.stderr)
            result = json.loads(large.stdout)
            self.assertEqual(result["status"], "no_candidates")
            info = result["diagnostics"]
            self.assertEqual(info["reason"], "span_mismatch")
            self.assertEqual(info["post_count"], 6)
            self.assertEqual(info["matching_pairs"], 0)
            self.assertAlmostEqual(info["median_nearest_post_m"], 7.0, delta=0.06)
            self.assertIn("縮尺", info["hint_ja"])
            self.assertIn("上方向", info["hint_ja"])
            self.assertIn("--span 2.8", info["hint_ja"])
            self.assertIn("--height 2.8", info["hint_ja"])
            report = json.loads(
                (root / "scale-large/candidates.json").read_text(encoding="utf8")
            )
            self.assertEqual(report["meters_per_unit"], 2.5)
            self.assertEqual(report["diagnostics"], info)
            small = run("scale", 0.5, 2.8)
            self.assertEqual(small.returncode, 0, small.stderr)
            self.assertEqual(
                json.loads(small.stdout)["diagnostics"]["reason"], "insufficient_posts"
            )
            self.assertEqual(run("width", 1, 2.8).returncode, 1)
            unusable = run("unusable", 0.01, 2.8)
            self.assertEqual(unusable.returncode, 1)
            self.assertIn(b"No usable points", unusable.stderr)
