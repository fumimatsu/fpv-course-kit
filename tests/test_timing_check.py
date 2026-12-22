import unittest
from copy import deepcopy

import numpy as np

from course import generate
from veloci import placed


def fixture():
    points = [[0, 1, 2], [0, 1, 3], [0, 2, 2]]
    beams = [
        dict(id=f"G-{i}", a=a, b=b, front=[1, 0, 0],
             section=[.03, .03], color="white")
        for i, (a, b) in enumerate(zip(points, points[1:] + points[:1]))
    ]
    gates = [
        dict(id="G", kind="plane", center=[0, 1.5, 2.5], normal=[1, 0, 0],
             opening=[1, 1]),
        dict(id="return", kind="plane", center=[0, 3, 2.5], normal=[-1, 0, 0],
             opening=[1, 1]),
    ]
    return dict(version=1, start=dict(position=[1, 0, 0], forward=[1, 0, 0]),
                beams=beams, gates=gates)


class TimingCheck(unittest.TestCase):
    def test_asymmetric_and_stacked(self):
        data = fixture()
        for report in (generate(data)[1]["report"], placed(deepcopy(data), None)[1]):
            g, back = report["timing_checks"]
            self.assertLess(g["missed_fraction"], .01)
            self.assertAlmostEqual(g["outside_fraction"], .5, delta=.01)
            self.assertEqual(back["status"], "unchecked")
        data["gates"][0]["opening"] = [.5, .5]
        g = generate(data)[1]["report"]["timing_checks"][0]
        self.assertAlmostEqual(g["missed_fraction"], .75, delta=.01)
        self.assertIn("miss", g["issues"])

    def test_unclosed_or_wrong_plane(self):
        for point in ([0, 1.2, 2], [1, 1, 2]):
            data = fixture()
            data["beams"][-1]["b"] = point
            self.assertEqual(generate(data)[1]["report"]["timing_checks"][0]["status"],
                             "unchecked")

    def test_frame_and_reverse(self):
        data = fixture()
        data["beams"] = []
        data["gates"][1]["kind"] = "frame"
        path = np.array([ [0, -1, 3, 2.5], [.1, 1, 3, 2.5] ])
        report = generate(data, path)[1]["report"]
        self.assertIn("reverse: return", report["warnings"])
        self.assertEqual(report["timing_checks"][1]["status"], "covered")
