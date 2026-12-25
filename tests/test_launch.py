import unittest
from pathlib import Path
import json
import course


class LaunchTest(unittest.TestCase):
    def test_draft(self):
        src = {"passes": [dict(id=k, center=[0, 1, i*4], normal=[0, 0, 1], opening=[2,2])
                          for i,k in enumerate(("Launch", "Timing", "Turn"))]}
        d, notes = course.draft_course(src, kind="arch", entry_count=1)
        self.assertEqual(d["gates"][0]["kind"], "plane")
        self.assertIn("計測開始は Timing", notes)
        track, scene = course.generate(d, laps=2)
        self.assertEqual([g["lap1only"] for g in track["gates"]], [True, False, False])
        self.assertEqual([g["start"] for g in track["gates"]], [False, True, False])
        self.assertEqual(scene["report"]["expected"], ["Launch","Timing","Turn","Timing","Turn","Timing"])
        for n in (-1, 2):
            with self.assertRaises(ValueError):
                course.draft_course(src, entry_count=n)

    def test_launch_skip_and_review(self):
        root = Path(__file__).resolve().parents[1] / "examples"
        d = json.loads((root / "course.json").read_text())
        path, _ = course.read_flight(root / "flight.csv")
        _, s = course.generate(d, path, 1)
        self.assertEqual(s["report"]["launch"]["entry_only"], ["Entry"])
        t = s["report"]["events"][0]["t"]
        _, skip = course.generate(d, path[path[:, 0] > t], 1)
        self.assertIn("crossing order or count", skip["report"]["warnings"])
        d["entry_count"] = 0
        d["start"]["forward"] = [0, 0, -1]
        self.assertTrue(course.generate(d)[1]["report"]["launch"]["review_approach"])
