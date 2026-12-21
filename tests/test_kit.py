import contextlib
import io
import json
import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np

import course
import layout
import plan
from survey import axes, measure

EX = Path(__file__).resolve().parents[1] / "examples"


class KitTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((EX / "course.json").read_text())
        self.path = course.path_csv(EX / "flight.csv")
        self.survey = json.loads((EX / "survey.json").read_text())

    def report(self):
        return course.generate(self.data, self.path)[1]["report"]

    def test_route(self):
        r = self.report()
        self.assertEqual(r["status"], "pass")
        self.assertEqual(
            [e["id"] for e in r["events"]], ["Entry", "A", "Over", "Under", "Turn", "A"]
        )
        self.assertAlmostEqual(r["events"][2]["t"], 0.9)
        track, _ = course.generate(self.data)
        self.assertEqual([g["gate"] for g in track["gates"] if g["start"]], [1])
        self.assertTrue(track["gates"][0]["lap1only"])
        self.assertEqual(len(track["barriers"]), 9)

    def test_wrong_direction(self):
        self.data["gates"][3]["normal"] = [0, 0, 1]
        self.assertIn("reverse: Under", self.report()["warnings"])

    def test_exact_sample_wins(self):
        self.path[1, 0] = 0.17
        self.assertEqual(self.report()["events"][0]["t"], 0.17)

    def test_missing(self):
        self.path = self.path[:-2]
        self.assertIn("crossing order or count", self.report()["warnings"])

    def test_gap(self):
        self.path[-1, 0] += 1
        self.assertIn("trajectory gap", self.report()["warnings"])

    def test_segment_contact_between_samples(self):
        self.data["blocks"][0].update(center=[0, 1, 1], size=[0.05, 0.05, 0.05])
        self.assertIn("possible contact: Flag", str(self.report()["warnings"]))

    def test_rotated_frame(self):
        for f in [[1, 0, 0], [0, 0, -1], [0.3, -0.2, 0.8]]:
            r = axes(f, [0, 1, 0])
            np.testing.assert_allclose(
                layout.rotation(layout.quaternion(r)), r, atol=0.002
            )

    def test_measure(self):
        r = measure(self.survey)
        np.testing.assert_allclose(r["points"]["A"], [0, 1, 4], atol=1e-7)
        self.assertLess(r["max_ray_error_m"]["A"], 1e-7)
        self.survey["distance_m"] = 20
        np.testing.assert_allclose(
            measure(self.survey)["points"]["A"], [0, 2, 8], atol=1e-7
        )

    def test_fit(self):
        self.data["gates"][1] = dict(
            id="A", kind="arch", normal=[0, 0, 1], corners=["bl", "br", "tr", "tl"]
        )
        r = measure(self.survey)
        self.assertEqual(course.resolve(self.data, r)["gates"][1]["center"], [0, 1, 4])
        r["points"]["tr"][2] += 2
        with self.assertRaises(ValueError):
            course.resolve(self.data, r)

    def test_parallel(self):
        self.survey["points"]["A"] = {"left": [0.5, 0.5], "right": [0.5, 0.5]}
        with self.assertRaises(ValueError):
            measure(self.survey)

    def test_invalid(self):
        self.data["gates"][2]["id"] = "A"
        with self.assertRaises(ValueError):
            self.report()

    def test_export(self):
        self.data["gates"][1]["id"] = "</script><script>alert(1)</script>"
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "input.json"
            p.write_text(json.dumps(self.data))
            dest = Path(tmp) / "new folder"
            argv = ["build", str(p), "--out", str(dest)]
            with (
                contextlib.redirect_stdout(io.StringIO()),
                contextlib.redirect_stderr(io.StringIO()),
            ):
                self.assertEqual(course.main(argv), 0)
                self.assertEqual(course.main(argv), 1)
            self.assertEqual(
                json.loads((dest / "report.json").read_text())["status"], "unverified"
            )
            self.assertEqual(
                (dest / "index.html").read_text(encoding="utf8").count("</script>"), 1
            )

    def test_draft_from_gates_and_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            gates_in = root / "reviewed-gates.json"
            gates_in.write_text(
                json.dumps(
                    {
                        "gates": [
                            {
                                "id": "G001",
                                "kind": "plane",
                                "center": [0, 1.4, 2],
                                "normal": [0, 0, 1],
                                "opening": [2.2, 2.0],
                            },
                            {
                                "id": "G002",
                                "kind": "plane",
                                "center": [0, 1.4, 10],
                                "normal": [0, 0, -1],
                                "opening": [2.2, 2.0],
                            },
                        ]
                    }
                ),
                encoding="utf8",
            )
            out1 = root / "draft-gates"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(
                    course.main(["draft", str(gates_in), "--out", str(out1)]), 0
                )
            draft1 = json.loads((out1 / "course.json").read_text(encoding="utf8"))
            self.assertEqual(len(draft1["gates"]), 2)
            self.assertEqual(draft1["gates"][0]["opening"], [2.2, 2.0])
            self.assertEqual(
                course.generate(draft1)[1]["report"]["status"], "unverified"
            )

            passes_in = root / "reviewed-passes.json"
            passes_in.write_text(
                json.dumps(
                    {
                        "passes": [
                            {
                                "order": 1,
                                "id": "H01",
                                "center": [0, 3.0, 5.0],
                                "normal": [0, 1, 0],
                                "up": [1, 0, 0],
                                "times": {"0": 1.2},
                            },
                            {
                                "order": 2,
                                "id": "H01",
                                "center": [0, 3.0, 5.0],
                                "normal": [0, -1, 0],
                                "up": [1, 0, 0],
                                "times": {"0": 2.4},
                            },
                        ]
                    }
                ),
                encoding="utf8",
            )
            out2 = root / "draft-passes"
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(
                    course.main(
                        [
                            "draft",
                            str(passes_in),
                            "--opening",
                            "2.4",
                            "2.2",
                            "--out",
                            str(out2),
                        ]
                    ),
                    0,
                )
            draft2 = json.loads((out2 / "course.json").read_text(encoding="utf8"))
            self.assertEqual([g["id"] for g in draft2["gates"]], ["H01", "H01_2"])
            self.assertEqual(draft2["gates"][0]["opening"], [2.4, 2.2])
            self.assertIn(
                "Provisional opening",
                (out2 / "draft-notes.md").read_text(encoding="utf8"),
            )
            self.assertEqual(
                course.generate(draft2)[1]["report"]["status"], "unverified"
            )
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(
                    course.main(["draft", str(passes_in), "--out", str(out2)]), 1
                )
            self.assertIn("new --out", err.getvalue())

    def test_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "cloud.ply"
            p.write_bytes(
                b"ply\nformat binary_little_endian 1.0\nelement vertex 2\nproperty float x\nproperty float y\nproperty float z\nend_header\n"
                + struct.pack("<6f", 0, 1, 3, 1, 0, 1)
            )
            png, m = plan.render(p, [0, 3, 0, 2, 0, 3], 128)
            self.assertEqual(m["width"], 128)
            self.assertGreater(plan.Image.open(io.BytesIO(png)).getpixel((0, 0))[1], 0)
            with self.assertRaises(ValueError):
                plan.render(p, [0, 3, 4, 5, 0, 3], 128)
