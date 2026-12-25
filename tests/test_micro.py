import unittest
from pathlib import Path

import numpy as np

import veloci
from layout import rotation

EX = Path(__file__).resolve().parents[1] / "examples"


class MicroTest(unittest.TestCase):
    def test_sample(self):
        spec = veloci.read(EX / "micro-parts.json")
        track, report = veloci.placed(veloci.read(EX / "course.json"), None, micro_spec=spec)
        self.assertEqual(track["barriers"][0]["prefab"], 756)
        self.assertEqual(report["micro"]["replaced_boxes"], 4)
        self.assertEqual(track["barriers"][-1]["prefab"], 3413)

    def test_stacked_reversed(self):
        def project():
            return dict(version=1, start=dict(position=[3, .2, 4], forward=[1, 0, 0], grid_scale=.4),
                        flags=[dict(id="mark", base=[5, 0, 7], toward=[0, 0, -1],
                                    size=[.3, 1.4], color="blue")],
                        gates=[dict(id=str(i), kind="frame", center=[6, 1+i, 5],
                                    normal=[1-2*i, 0, 0], opening=[.5, .5]) for i in range(2)])
        plain, _ = veloci.placed(project(), None)
        spec = dict(grid="MicroStartGrid", flags={"mark": dict(part="BetaFPVFlag", scale=1)},
                    gates={str(i): dict(part="BetaFPVCircle", scale=1) for i in range(2)})
        track, _ = veloci.placed(project(), None, micro_spec=spec)
        self.assertEqual(track["gates"], plain["gates"])
        self.assertEqual([b["prefab"] for b in track["barriers"]], [756, 771, 771, 773])
        self.assertEqual(track["barriers"][0]["trans"]["scale"], [40]*3)
        for i in range(2):
            t = track["barriers"][i+1]["trans"]
            r = rotation(t["rot"])
            np.testing.assert_allclose(r[:, 0], [0, 0, 2*i-1], atol=.002)
            np.testing.assert_allclose(np.array(t["pos"])/100 + r[:, 2]*.395,
                                       veloci.START + [-1, 1+i, 3], atol=.006)
        for bad in ({"grid": 756}, {"gates": {"missing": spec["gates"]["0"]}},
                    {"flags": {"mark": spec["gates"]["0"]}}, {"gates": {}}):
            with self.assertRaises(ValueError):
                veloci.placed(project(), None, micro_spec=bad)

    def test_micro_course(self):
        from course import read_flight
        path, _ = read_flight(EX / "flight.csv")
        data = veloci.read(EX / "micro-course.json")
        track, report = veloci.placed(data, path, 1, micro_spec=veloci.read(EX / "micro-stock.json"))
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["launch"]["entry_only"], ["Entry"])
        self.assertEqual(report["launch"]["timing"], "A")
        self.assertEqual(report["micro"]["visuals"], {"A": 771, "Under": 3413, "Banner": 773})
        self.assertEqual([g["prefab"] for g in track["gates"]], [88]*5)
        self.assertEqual(track["barriers"][0]["prefab"], 756)
