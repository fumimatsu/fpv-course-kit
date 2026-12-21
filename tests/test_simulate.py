import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

import course
import simulate

EX = Path(__file__).resolve().parents[1] / "examples"


class Simulation(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((EX / "course.json").read_text())

    def test_laps_after_entry_and_stacked_return(self):
        self.data["expected"] = ["Entry"]  # unrelated partial recording
        layout, scene, path = simulate.simulate(self.data, laps=3)
        self.assertEqual(self.data["expected"], ["Entry"])
        self.assertEqual(layout, course.generate(self.data)[0])
        report = scene["report"]
        self.assertEqual(report["status"], "pass")
        self.assertTrue(report["synthetic"])
        events = report["events"]
        self.assertEqual(
            [e["id"] for e in events],
            ["Entry"] + ["A", "Over", "Under", "Turn"] * 3 + ["A"],
        )
        self.assertTrue(all(e["forward"] for e in events))
        self.assertEqual(len(report["laps"]), 3)
        for lap, i in zip(report["laps"], (1, 5, 9)):
            self.assertEqual(lap["start_s"], events[i]["t"])
            self.assertEqual(lap["end_s"], events[i + 4]["t"])
            self.assertAlmostEqual(lap["time_s"], lap["end_s"] - lap["start_s"])
        np.testing.assert_allclose(np.diff(path[:, 0]), 1 / 60)
        np.testing.assert_allclose(path[0, 1:], self.data["start"]["position"])
        self.assertGreater(path[-1, 0], events[-1]["t"])

    def test_rotated_asymmetric_course(self):
        # Rotate and translate the whole design including the offset flag.
        rotation = np.array([[0.8, 0, 0.6], [0, 1, 0], [-0.6, 0, 0.8]])
        for item in [self.data["start"], *self.data["gates"], *self.data["blocks"]]:
            for key in ("position", "center", "forward", "normal"):
                if key in item:
                    v = rotation @ item[key]
                    if key in ("position", "center"):
                        v += [17, 0, -4]
                    item[key] = v.tolist()
        _, scene, _ = simulate.simulate(self.data)
        self.assertEqual(scene["report"]["status"], "pass")
        self.assertEqual(len(scene["report"]["laps"]), 1)

    def test_straight_return_and_speed(self):
        self.data["entry_count"] = 0
        self.data["gates"] = self.data["gates"][:2]
        blocked = simulate.simulate(self.data, speed=2)[1]["report"]
        self.assertEqual(blocked["status"], "review")
        self.assertIn("possible contact: Flag", str(blocked["warnings"]))
        self.data["blocks"] = []
        _, scene, slow = simulate.simulate(self.data, speed=2)
        _, _, fast = simulate.simulate(self.data, speed=6)
        self.assertEqual(scene["report"]["status"], "pass")
        self.assertGreater(slow[-1, 0], fast[-1, 0])

    def test_no_lap_on_reverse_missing_or_partial_clip(self):
        _, _, path = simulate.simulate(self.data)
        reverse = path[::-1].copy()
        reverse[:, 0] = path[-1, 0] - reverse[:, 0]
        for trial in (reverse, path[:100]):
            report = course.generate(self.data, trial)[1]["report"]
            self.assertEqual(report["status"], "review")
            self.assertEqual(report["laps"], [])
        self.data["expected"] = ["Entry", "A"]
        report = course.generate(self.data, path[:100])[1]["report"]
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["laps"], [])
        self.assertEqual(course.generate(self.data)[1]["report"]["laps"], [])

    def test_limits(self):
        for kwargs in (
            {"laps": 0},
            {"laps": -1},
            {"laps": 1000000},
            {"speed": 0},
            {"speed": float("nan")},
            {"speed": 1e-8},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                simulate.simulate(self.data, **kwargs)

    def test_cli_roundtrip_and_review_output(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            contextlib.redirect_stdout(io.StringIO()),
            contextlib.redirect_stderr(io.StringIO()),
        ):
            root = Path(tmp)
            project = root / "input.json"
            dest = root / "preview"
            self.data["blocks"][0].update(center=[0, 1, 2], size=[0.2, 0.2, 0.2])
            project.write_text(json.dumps(self.data))
            args = [str(project), "--out", str(dest)]
            self.assertEqual(simulate.main(args), 2)
            self.assertEqual(simulate.main(args), 1)
            report = json.loads((dest / "report.json").read_text())
            self.assertIn("possible contact: Flag", str(report["warnings"]))
            self.assertEqual(report["laps"], [])
            self.assertTrue(report["synthetic"])
            self.assertTrue((dest / "index.html").is_file())
            self.assertTrue((dest / "layout.json").is_file())
            csv = dest / "synthetic-flight.csv"
            self.assertEqual(
                course.main(
                    [
                        "build",
                        str(project),
                        "--path",
                        str(csv),
                        "--out",
                        str(root / "rebuild"),
                    ]
                ),
                2,
            )
            self.assertEqual(
                json.loads((root / "rebuild/report.json").read_text()), report
            )
