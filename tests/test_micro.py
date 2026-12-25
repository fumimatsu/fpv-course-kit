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

    def test_rotated_native_stack_and_fit(self):
        data = dict(version=1, start=dict(position=[3, .2, 4], forward=[1, 0, 0]),
                    entry_count=1, gates=[
                        dict(id="launch", kind="frame", center=[4, 1, 4],
                             normal=[1, 0, 0], opening=[.47, .47]),
                        dict(id="high", kind="frame", center=[6, 2.6, 5],
                             normal=[3, 0, 4], opening=[.66, .66]),
                        dict(id="low", kind="frame", center=[6, 1, 5],
                             normal=[-3, 0, -4], opening=[.55, .46])])
        # Mapping order differs from gate order. One gate retains proxy timing.
        spec = dict(gates={
            "low": dict(part="WhoopDecalGate", fit="opening"),
            "high": dict(part="NewBeeDroneSquare", fit="opening", timing="native"),
            "launch": dict(part="BetaFPVCircle", scale=.99, timing="native")})
        track, report = veloci.placed(data, None, micro_spec=spec)
        launch, high, low = track["gates"]
        self.assertEqual([g["prefab"] for g in track["gates"]], [771, 777, 88])
        self.assertEqual([g["gate"] for g in track["gates"]], [0, 1, 2])
        self.assertTrue(launch["lap1only"] and high["start"] and high["finish"])
        self.assertEqual(launch["trans"]["scale"], [99, 99, 99])
        self.assertEqual(high["trans"]["scale"], [100, 134, 125])
        self.assertEqual(report["micro"]["frames"]["high"]["opening_m"], [.66196, .6575])
        grid, model = track["barriers"]
        self.assertEqual(model["prefab"], 3413)
        self.assertEqual(model["trans"]["scale"], [100, 120, 100])
        a, b = rotation(high["trans"]["rot"]), rotation(model["trans"]["rot"])
        np.testing.assert_allclose(a[:, 0], -b[:, 0], atol=.002)
        centre = np.array(high["trans"]["pos"])/100 + a @ [0, -.0098*1.34, .39235*1.25]
        np.testing.assert_allclose(centre, veloci.START + [-1, 2.6, 3], atol=.006)

    def test_native_decal_and_circle_opening(self):
        spec = veloci.read(EX / "micro-native.json")
        spec["gates"]["Under"]["part"] = "WhoopDecalGate"
        track, report = veloci.placed(veloci.read(EX / "micro-course.json"), None,
                                      micro_spec=spec)
        self.assertEqual(track["gates"][3]["prefab"], 3413)
        self.assertEqual(track["gates"][1]["trans"]["scale"], [100, 102, 102])
        self.assertEqual(report["micro"]["frames"]["A"]["opening_m"], [.4794, .4794])

    def test_native_invalid_options(self):
        for params in (dict(fit="opening", scale=1), dict(fit="outer"), dict(),
                       dict(scale=1, timing="typo"), dict(scale=True),
                       dict(scale=1, typo=True)):
            with self.subTest(params=params), self.assertRaises(ValueError):
                veloci.placed(veloci.read(EX / "micro-course.json"), None,
                              micro_spec=dict(gates={"A": dict(part="BetaFPVCircle", **params)}))
        data = veloci.read(EX / "micro-course.json")
        data["gates"][1]["opening"] = [.48, .50]
        with self.assertRaisesRegex(ValueError, "equal width"):
            veloci.placed(data, None, micro_spec=veloci.read(EX / "micro-native.json"))
        spec = dict(gates={"Turn": dict(part="WhoopDecalGate", timing="native", scale=1)})
        with self.assertRaisesRegex(ValueError, "already replaced"):
            veloci.placed(veloci.read(EX / "micro-course.json"), None,
                          pole_spec=veloci.read(EX / "native-poles.json"), micro_spec=spec)
