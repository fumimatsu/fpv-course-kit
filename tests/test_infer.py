import unittest

import numpy as np

import infer


def gate(label, z):
    return dict(id=label, center=[0, 1, z], normal_axis=[0, 0, 1], post_span_m=2.0)


def run(paths, meta=None, votes=1):
    meta = meta or dict(height=2.0, candidates=[gate("A", 0.0), gate("B", 1.0)])
    inputs = [
        (str(i), np.asarray(rows, float), rows[0][0], rows[-1][0])
        for i, rows in enumerate(paths)
    ]
    return infer.infer(meta, inputs, votes)


class Inference(unittest.TestCase):
    def test_shaft(self):
        meta = dict(
            height=3,
            candidates=[
                dict(
                    id=str(i),
                    center=[0, i, 0],
                    normal_axis=[0, 1, 0],
                    up=[0.8, 0, 0.6],
                    post_span_m=2,
                    height_m=2,
                )
                for i in [1, 3]
            ],
        )
        up = [[0, 0, 0, 0], [0.1, 0, 2, 0], [0.2, 0, 4, 0]]
        down = [[t, x, 4 - y, z] for t, x, y, z in up]
        rows = run([up + [[0.3, 0, 2, 0], [0.4, 0, 0, 0]]], meta)["passes"]
        self.assertEqual(
            [(r["id"], r["sign"]) for r in rows],
            [("1", 1), ("3", 1), ("3", -1), ("1", -1)],
        )
        self.assertEqual(rows[2]["up"], [0.8, 0, 0.6])
        self.assertFalse(run([[[t, 1, y, 0.75] for t, x, y, z in up]], meta)["passes"])
        gap = [[0, 0, 0, 0], [0.3, 0, 4, 0]]
        report = run([down, down, gap, gap], meta, 2)
        self.assertFalse(report["passes"])
        self.assertIn("opposite_gap_conflict", report["laps"][0]["events"][0]["flags"])

    def setUp(self):
        self.path = [[0, 0, 1, -0.5], [0.1, 0, 1, 0.5], [0.2, 0, 1, 1.5]]
        self.back = [[t, x, y, 1 - z] for t, x, y, z in self.path]

    def test_order_and_sign(self):
        rows = run([self.back])["passes"]
        self.assertEqual([r["id"] for r in rows], ["B", "A"])
        self.assertEqual(rows[0]["normal"], [0, 0, -1])
        self.assertAlmostEqual(rows[0]["times"][0], 0.05)
        self.assertIn("single_observation", rows[0]["flags"])

    def test_vertical_levels(self):
        upper = gate("top", 0)
        upper["center"][1] = 4
        result = run([self.path], dict(height=2.0, candidates=[gate("low", 0), upper]))
        self.assertEqual(result["unmatched"], ["top"])

    def test_exact_plane_and_touch(self):
        self.assertEqual(
            len(run([[[0, 0, 1, -1], [0.05, 0, 1, 0], [0.1, 0, 1, 0.4]]])["passes"]), 1
        )
        self.assertEqual(
            run([[[0, 0, 1, -1], [0.05, 0, 1, 0], [0.1, 0, 1, -1]]])["passes"], []
        )

    def test_gap_jump_edge(self):
        for t, x, y, flag in [
            (0.4, 0, 1, "gap"),
            (0.01, 0, 1, "jump"),
            (0.1, 0.9, 1, "edge"),
            (0.1, 0, 1.99, "edge"),
        ]:
            r = run([[[0, x, y, -0.5], [t, x, y, 0.5]]])
            self.assertEqual(r["passes"], [])
            self.assertIn(flag, r["laps"][0]["events"][0]["flags"])

    def test_repeat_is_not_multiple_votes(self):
        repeat = self.path + [[0.3, 0, 1, -0.5], [0.4, 0, 1, 1.5]]
        self.assertEqual(len(run([repeat])["passes"]), 6)
        rows = run([repeat, self.path], votes=2)["passes"]
        self.assertEqual(len(rows), 2)
        self.assertIn("both_directions_seen", rows[0]["flags"])

    def test_different_directions_no_consensus(self):
        self.assertFalse(run([self.path, self.back], votes=2)["passes"])

    def test_contradiction_and_ties(self):
        def lap(names):
            return dict(
                start=0,
                end=3,
                events=[dict(t=i, flags=[], id=k, sign=1) for i, k in enumerate(names)],
            )

        rows = infer.consensus([lap("AB"), lap("BA")], 2)
        self.assertIn("conflicting_order", rows[0]["flags"])
        rows = infer.consensus([lap("AB"), lap("BC"), lap("CA")], 2)
        self.assertTrue(any("cycle" in row["flags"] for row in rows))

    def test_validation(self):
        with self.assertRaises(ValueError):
            run([self.path], dict(height=2, candidates=[gate("A", 0), gate("A", 1)]))
        with self.assertRaises(ValueError):
            run([self.path], votes=2)

    def test_rotation(self):
        g = gate("A", 0)
        g["normal_axis"] = [0.6, 0, 0.8]
        r = run(
            [[[0, -0.3, 1, -0.4], [0.1, 0.3, 1, 0.4]]], dict(height=2.0, candidates=[g])
        )
        self.assertEqual(r["passes"][0]["normal"], [0.6, 0, 0.8])
