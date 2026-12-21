import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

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
            action="check",
            name="Trial",
            points=None,
            path=EX / "skyloop.csv",
            project=EX / "skyloop.json",
            confirm="Trial",
            allow_unverified=False,
            out=self.root / "before",
        )

    def test_insert_and_collision(self):
        a = self.a
        self.assertTrue(v.execute(a)["available"])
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
        self.assertEqual(v.execute(a)["verified_id"], receipt["verified_id"])
        for name in ["trial", "EXISTING"]:
            a.action = "install"
            a.confirm = a.name = name
            with self.assertRaisesRegex(ValueError, "already exists"):
                v.execute(a)

    def test_refuse(self):
        a = self.a
        a.action = "install"
        a.confirm = "oops"
        with self.assertRaisesRegex(ValueError, "confirm"):
            v.execute(a)
        a.confirm = a.name
        with patch.object(v, "game_closed", side_effect=ValueError("open")):
            with self.assertRaisesRegex(ValueError, "open"):
                v.execute(a)
        with closing(v.database(self.file)) as c:
            self.assertIsNone(v.row(c, "Trial"))
        a.path = None
        with self.assertRaisesRegex(ValueError, "passing path"):
            v.execute(a)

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

    def test_rotated_start(self):
        data = v.read(self.a.project)
        data["start"]["forward"] = [1, 0, 0]
        t, _ = v.placed(data, None)
        self.assertEqual(t["barriers"][0]["trans"]["pos"], [-8188, 16, 6482])
        self.assertEqual(t["gates"][0]["trans"]["pos"], [-9188, 0, 6482])
