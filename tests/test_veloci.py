import contextlib
import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

import simulate
import veloci as v
from course import generate, path_csv

EX = Path(__file__).resolve().parents[1] / "examples"


class TestVeloci(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        folder = self.root / "profile"
        folder.mkdir()
        self.file = folder / "user7.db"
        with closing(sqlite3.connect(self.file)) as c:
            c.executescript("""CREATE TABLE tracks(id INTEGER PRIMARY KEY,scene_id,name,value,protected_track,online_id,rating,favourite,date,type);
        INSERT INTO tracks VALUES(3,16,'Existing','keep',1,42,0,0,'',0);""")
        with closing(sqlite3.connect(folder / "settings.db")) as c:
            c.executescript("""CREATE TABLE trackprefabs(id,name,gate);CREATE TABLE sceneries(id,name);
        INSERT INTO sceneries VALUES (16,'BlankCanvas');""")
            c.executemany(
                "INSERT INTO trackprefabs VALUES(?,?,?)",
                [(i, n, int(i == 88)) for i, n in v.CATALOG.items()],
            )
            c.commit()
        self.a = SimpleNamespace(
            profile=folder,
            native_poles=None,
            action="check",
            name="Trial",
            points=None,
            path=EX / "skyloop.csv",
            project=EX / "skyloop.json",
            confirm="Trial",
            allow_unverified=False,
            laps=None,
            out=self.root / "before",
        )

    def test_native_micro_roundtrip(self):
        a = self.a
        a.project, a.path = EX / "micro-course.json", EX / "flight.csv"
        a.micro_parts = EX / "micro-native.json"
        with closing(v.database(a.profile / "settings.db", "rw")) as c:
            c.executemany("INSERT INTO trackprefabs VALUES(?,?,?)",
                          [(i, name, int(i != 756 and i != 777)) for i, name in v.MICRO.items()])
            c.commit()
        with self.assertRaisesRegex(ValueError, "Incompatible part 777"):
            v.execute(a)
        with closing(v.database(a.profile / "settings.db", "rw")) as c:
            c.execute("UPDATE trackprefabs SET gate=1 WHERE id=777")
            c.commit()
        check = v.execute(a)
        self.assertEqual(check["micro"]["native_gates"], ["A", "Under"])
        a.action, a.allow_unverified = "install", True
        with patch.object(v, "game_closed"):
            v.execute(a)
        a.action = "verify"
        self.assertTrue(v.execute(a)["byte_identical"])
        with closing(v.database(self.file)) as c:
            saved = json.loads(v.row(c, a.name)[2])
        self.assertEqual([g["prefab"] for g in saved["gates"]], [88, 771, 88, 777, 88])
        self.assertTrue(saved["gates"][0]["lap1only"])
        self.assertTrue(saved["gates"][1]["start"] and saved["gates"][1]["finish"])
        self.assertFalse(any(b["prefab"] in (771, 777) for b in saved["barriers"]))

    def test_native_pole_roundtrip(self):
        a = self.a
        a.project, a.path = EX / "course.json", EX / "flight.csv"
        a.native_poles = EX / "native-poles.json"
        before, _ = v.placed(v.read(a.project), path_csv(a.path))
        with self.assertRaisesRegex(ValueError, "Incompatible part 2231"):
            v.execute(a)
        with closing(v.database(a.profile / "settings.db", "rw")) as c:
            c.execute("INSERT INTO trackprefabs VALUES(2231,'DefaultInvisibleFlagPole',1)")
            c.commit()
        check = v.execute(a)
        self.assertEqual(check["native_poles"][0]["id"], "Turn")
        a.action, a.allow_unverified = "install", True
        with patch.object(v, "game_closed"):
            v.execute(a)
        with closing(v.database(self.file)) as c:
            saved = json.loads(v.row(c, a.name)[2])
        pole = saved["gates"][-1]
        self.assertEqual(pole["prefab"], 2231)
        self.assertEqual(pole["trans"]["scale"], [10000]*3)
        self.assertEqual(pole["trans"]["pos"], [-7853, 0, 6982])
        saved["gates"][-1] = before["gates"][-1]
        self.assertEqual(saved, before)
        a.action = "verify"
        self.assertTrue(v.execute(a)["byte_identical"])

    def test_native_pole_rotated_reverse_and_elevation(self):
        from layout import rotation

        for direction, side in ((-1, "left"), (1, "right")):
            data = v.read(EX / "course.json")
            data["start"]["forward"] = [1, 0, 0]
            data["gates"][-1]["normal"] = [0, 0, direction]
            data["blocks"][0]["center"][1] += 1.45
            data["gates"][-1]["center"][1] += 1.45
            spec = v.read(EX / "native-poles.json")
            spec["passes"]["Turn"]["side"] = side
            track, _ = v.placed(data, None, pole_spec=spec)
            tr = track["gates"][-1]["trans"]
            self.assertEqual(tr["pos"][1], 145)
            np.testing.assert_allclose(-rotation(tr["rot"])[:, 0], [0, 0, 1], atol=.002)

    def test_native_pole_invalid_rules(self):
        for change in (dict(side="right"), dict(pole="missing"), dict(height_m=[0, 3.3])):
            spec = v.read(EX / "native-poles.json")
            spec["passes"]["Turn"].update(change)
            with self.assertRaises(ValueError):
                v.placed(v.read(EX / "course.json"), None, pole_spec=spec)

    def test_insert_and_collision(self):
        a = self.a
        self.assertTrue(v.execute(a)["available"])
        self.assertTrue(v.execute(a)["synthetic"])
        a.allow_unverified = True
        with closing(v.database(self.file)) as c:
            self.assertIsNone(v.row(c, "Trial"))
        a.action = "install"
        with patch.object(v, "game_closed"):
            receipt = v.execute(a)
        with closing(v.database(Path(receipt["backup"]))) as c:
            self.assertIsNone(v.row(c, "Trial"))
            self.assertEqual(v.row(c, "Existing"), (3, 16, "keep", 1, 42))
        with closing(v.database(self.file)) as c:
            self.assertEqual(v.row(c, "Existing"), (3, 16, "keep", 1, 42))
            value = v.row(c, "Trial")
            self.assertEqual(value[3:], (0, 0))
            self.assertEqual(
                json.loads(value[2])["barriers"][0]["trans"]["pos"], [-8188, 16, 6482]
            )
        a.action = "verify"
        result = v.execute(a)
        self.assertEqual(result["verified_id"], receipt["verified_id"])
        self.assertTrue(result["byte_identical"])
        self.assertEqual(result["rotation_sign_flips"], 0)
        for name in ["trial", "EXISTING"]:
            a.action = "install"
            a.confirm = a.name = name
            with self.assertRaisesRegex(ValueError, "already exists"):
                v.execute(a)

    def test_saved_rotations(self):
        a = self.a
        track, _ = v.placed(v.read(a.project), path_csv(a.path))
        for group in ("gates", "barriers"):
            tr = track[group][0]["trans"]
            tr["rot"] = [-x for x in tr["rot"]]
        value = json.dumps(track, sort_keys=True, indent=2)
        with closing(v.database(self.file, "rw")) as db:
            db.execute("INSERT INTO tracks VALUES(4,16,'Trial',?,0,0,0,1,'',0)", (value,))
            db.commit()
        a.action = "verify"
        result = v.execute(a)
        self.assertEqual(result["rotation_sign_flips"], 2)
        self.assertFalse(result["byte_identical"])
        self.assertEqual(result["saved_sha256"], v.digest(value))
        with closing(v.database(self.file)) as db:
            self.assertEqual(v.row(db, a.name)[2], value)

    def test_reject_real_changes(self):
        track, _ = v.placed(v.read(self.a.project), path_csv(self.a.path))
        for field in ("pos", "scale", "rot"):
            saved = json.loads(json.dumps(track))
            saved["gates"][1]["trans"][field][0] += 1
            with self.assertRaisesRegex(ValueError, "Different gates"):
                v.verify_saved(json.dumps(saved), track)
        for saved in (dict(track, extra=[]), dict(track, gates=track["gates"][::-1])):
            with self.assertRaisesRegex(ValueError, "Different"):
                v.verify_saved(json.dumps(saved), track)
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            v.verify_saved('{"gates":[],"gates":[]}', track)

    def test_refuse(self):
        a = self.a
        a.action = "install"
        with self.assertRaisesRegex(ValueError, "synthetic"):
            v.execute(a)
        a.allow_unverified = True
        a.confirm = "oops"
        with self.assertRaisesRegex(ValueError, "confirm"):
            v.execute(a)
        a.confirm = a.name
        with patch.object(v, "game_closed", side_effect=ValueError("open")):
            with self.assertRaisesRegex(ValueError, "open"):
                v.execute(a)
        with closing(v.database(self.file)) as c:
            self.assertIsNone(v.row(c, "Trial"))
        a.allow_unverified = False
        a.path = None
        with self.assertRaisesRegex(ValueError, "passing path"):
            v.execute(a)

    def test_synthetic_path_needs_explicit_consent(self):
        a = self.a
        a.project = self.root / "course.json"
        a.project.write_bytes((EX / "course.json").read_bytes())
        a.path = self.root / "sim" / "synthetic-flight.csv"
        with contextlib.redirect_stdout(io.StringIO()):
            simulate.main([str(a.project), "--laps", "3", "--out", str(a.path.parent)])
        with self.assertRaisesRegex(ValueError, "--laps 3"):
            v.execute(a)
        a.laps = 3
        self.assertTrue(v.execute(a)["synthetic"])
        a.action = "install"
        with patch.object(v, "game_closed"):
            with self.assertRaisesRegex(ValueError, "synthetic"):
                v.execute(a)
            self.assertFalse(a.out.exists())
            a.allow_unverified = True
            v.execute(a)
        receipt = json.loads((a.out / "receipt.json").read_text(encoding="utf8"))
        self.assertTrue(receipt["synthetic"])

    def test_plane_only_course_explains_next_step(self):
        data = v.read(self.a.project)
        for key in ("flags", "beams", "blocks"):
            data.pop(key, None)
        for gate in data["gates"]:
            gate["kind"] = "plane"
        with self.assertRaisesRegex(ValueError, "--kind arch"):
            v.placed(data, None)

    def test_wrong_catalog(self):
        with closing(v.database(self.a.profile / "settings.db", "rw")) as db:
            db.execute("UPDATE trackprefabs SET name='other' WHERE id=88")
            db.commit()
        with self.assertRaisesRegex(ValueError, "Incompatible"):
            v.execute(self.a)

    def test_path_and_poly(self):
        data = v.read(self.a.project)
        track, scene = generate(data, path_csv(self.a.path))
        self.assertEqual(scene["report"]["status"], "pass")
        self.assertEqual(len(scene["report"]["events"]), 11)
        self.assertIn(3407, [b["prefab"] for b in track["barriers"]])
        wall = next(b for b in scene["boxes"] if b["id"] == "Fence")
        np.testing.assert_allclose(wall["size"], [0.12, 0.7, 3.9])
        np.testing.assert_allclose(wall["center"], [-7, 0.35, -17], atol=0.005)
        data["blocks"][0]["center"] = [0, 1.5, 0]
        with self.assertRaisesRegex(ValueError, "contact"):
            v.placed(data, path_csv(self.a.path))

    def test_flag_course(self):
        data = v.read(EX / "skyloop-flags.json")
        path = path_csv(self.a.path)
        base, _ = generate(v.read(self.a.project), path)
        track, scene = generate(data, path)
        self.assertEqual(track["barriers"], base["barriers"])
        self.assertEqual([g["gate"] for g in track["gates"]], list(range(8)))
        self.assertEqual(scene["report"]["status"], "pass")
        self.assertEqual(len(scene["report"]["events"]), 17)
        self.assertEqual(len(scene["report"]["laps"]), 2)
        np.testing.assert_allclose([scene["faces"][i]["center"] for i in (3, 4, 7)],
                         [[4, 1.8, 8], [11, 1.8, 9.4], [7.5, 1.8, -17]])
        data["start"]["forward"] = [1, 0, 0]
        _, report = v.placed(data, path)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(len(report["events"]), 17)

    def test_flag_limits(self):
        for update in (dict(side="left"), dict(range_m=[0.4, 2]),
                       dict(height_m=[2, 4]), dict(normal=[-1, 0, 0], side="left")):
            data = v.read(EX / "skyloop-flags.json")
            data["gates"][3].update(update)
            _, scene = generate(data, path_csv(self.a.path))
            self.assertEqual(scene["report"]["status"], "review", update)
        for update in (dict(flag="unknown"), dict(side="wrong"), dict(range_m=[3, 2]),
                       dict(height_m=[0, 0]), dict(normal=[1, 1, 0]), dict(center=[1, 1, 1])):
            data = v.read(EX / "skyloop-flags.json")
            data["gates"][3].update(update)
            with self.assertRaises(ValueError):
                generate(data, None)

    def test_small_launch_grid(self):
        data = v.read(self.a.project)
        initial, _ = v.placed(json.loads(json.dumps(data)), None)
        self.assertEqual(initial["barriers"][0]["trans"]["scale"], [100]*3)
        data["start"]["grid_scale"] = 0.2
        small, _ = v.placed(json.loads(json.dumps(data)), None)
        initial["barriers"][0]["trans"]["scale"] = [20]*3
        self.assertEqual(initial, small)
        for bad in (True, 0, -1, 1.1, "0.2"):
            data["start"]["grid_scale"] = bad
            with self.assertRaises(ValueError):
                v.placed(json.loads(json.dumps(data)), None)

    def test_rotated_start(self):
        data = v.read(self.a.project)
        data["start"]["forward"] = [1, 0, 0]
        t, _ = v.placed(data, None)
        self.assertEqual(t["barriers"][0]["trans"]["pos"], [-8188, 16, 6482])
        self.assertEqual(t["gates"][0]["trans"]["pos"], [-9188, 0, 6482])
