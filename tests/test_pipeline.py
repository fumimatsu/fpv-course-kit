import json
import struct
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from PIL import Image

import pipeline as p


class Adapter(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.root = Path(td.name)
        self.files = [self.root / "a.mov", self.root / "b.mov"]
        for f in self.files:
            f.touch()
        self.calls = []
        self.size = (32, 18)

    def fake(self, out, name, exe, *args):
        self.calls.append(args)
        if name.startswith("extract"):
            for i in range(12):
                Image.new("RGB", self.size).save(args[4] / f"{i:04}.jpg")

    def extract(self, proj, count=1, delta=0):
        a = SimpleNamespace(
            video=self.files[:count],
            projection=proj,
            imu=False,
            skip=12,
            start=1,
            end=20,
            stage="smoke",
            masks=None,
            rotate=0,
            ffmpeg=None,
        )
        meta = [dict(width=32, height=18, fps=30, frames=900 + n) for n in (0, delta)]
        with (
            patch.object(p, "execute", self.fake),
            patch.object(p, "inspect", return_value=meta),
        ):
            return p.extract(a, self.root, "exe")

    def test_bad_archive(self):
        target = self.root / "tool"
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            p.unpack(b"bad", target)
        self.assertFalse(target.exists())

    def test_phone(self):
        self.extract(None)
        self.assertIn("opencv", self.calls[-1])
        self.assertTrue((self.root / "capture.jpg").is_file())

    def test_separate_takes(self):
        a = SimpleNamespace(
            takes=self.files,
            video=None,
            projection=None,
            imu=False,
            skip=15,
            start=0,
            end=20,
            stage="smoke",
            masks=None,
            rotate=0,
            ffmpeg=None,
        )

        def run(*args):
            self.fake(*args)
            if args[1] == "extract1":
                folder = args[7]
                for f in folder.glob("*.jpg"):
                    f.rename(f.with_name("alt" + f.name))

        with patch.object(p, "execute", run):
            ds = p.extract(a, self.root, "exe")
        self.assertEqual(self.calls[-1].count("--sequence"), 2)
        self.assertIn("folder", self.calls[-1])
        self.assertNotIn("--manifest", self.calls[-1])
        self.assertEqual(
            json.loads((ds / "capture.json").read_text())["takes"],
            ["take000", "take001"],
        )
        self.assertTrue((ds / "images/take001/alt0001.jpg").is_file())
        a.takes = [self.files[0]] * 2
        with self.assertRaisesRegex(ValueError, "distinct"):
            p.extract(a, self.root, "exe")

    def test_pano(self):
        self.size = (32, 16)
        self.extract("equirect")
        self.assertIn("equirectangular", self.calls[-1])

    def test_pano_shape(self):
        with self.assertRaisesRegex(ValueError, "2:1"):
            self.extract("equirect")

    def test_ambiguous(self):
        self.size = (32, 16)
        with self.assertRaisesRegex(ValueError, "specify"):
            self.extract(None)

    def test_fish(self):
        self.extract("fisheye")
        self.assertIn("opencv-fisheye", self.calls[-1])

    def test_pair(self):
        ds = self.extract(None, 2, 1)
        self.assertEqual(
            json.loads((ds / "manifest.json").read_text())["rigs"][0]["kind"],
            "dual-fisheye",
        )
        self.assertEqual(len(self.calls), 3)

    def test_pair_mismatch(self):
        with self.assertRaisesRegex(ValueError, "lengths"):
            self.extract(None, 2, 4)
        self.assertFalse(self.calls)

    def test_registration(self):
        ds = self.root / "data"
        (ds / "images").mkdir(parents=True)
        sparse = ds / "sparse/0"
        sparse.mkdir(parents=True)
        for i in range(75):
            (ds / "images" / f"{i}.jpg").touch()
        data = struct.pack("<Q", 71) + b"".join(
            bytes(64) + f"{i}.jpg".encode() + bytes(9) for i in range(71)
        )
        (sparse / "images.bin").write_bytes(data)
        (self.root / "sfm.log").write_text(
            "Reprojection error: mean 0.653 px, median 0.528 px"
        )
        self.assertEqual(p.registration(ds)["reprojection_px"]["mean"], 0.653)
        with self.assertRaisesRegex(ValueError, "95%"):
            p.train(SimpleNamespace(), self.root, "exe", ds)
        (sparse / "images.bin").write_bytes(data[:-1])
        with self.assertRaises(struct.error):
            p.registration(ds)

    def test_joint_model_requires_each_take(self):
        ds = self.root / "data"
        sparse = ds / "sparse/0"
        sparse.mkdir(parents=True)
        names = []
        for take, total, registered in (("take000", 100, 100), ("take001", 20, 18)):
            folder = ds / "images" / take
            folder.mkdir(parents=True)
            for i in range(total):
                (folder / f"{i}.jpg").touch()
                if i < registered:
                    names.append(f"{take}/{i}.jpg")
        (sparse / "images.bin").write_bytes(
            struct.pack("<Q", len(names))
            + b"".join(bytes(64) + name.encode() + bytes(9) for name in names)
        )
        self.assertEqual(p.registration(ds)["views"]["take001"]["fraction"], 0.9)
        with self.assertRaisesRegex(ValueError, "95%"):
            p.train(SimpleNamespace(), self.root, "exe", ds)
        (ds / "sparse/1").mkdir()
        (ds / "sparse/1/images.bin").touch()
        with self.assertRaisesRegex(ValueError, "split"):
            p.registration(ds)

    def test_assessment(self):
        m = self.root / "model"
        m.mkdir()
        p.save(
            m / "run.json",
            dict(status="completed", num_splats=1, num_iterations=420, final_step=420),
        )
        p.save(
            m / "metrics.json",
            dict(avg_psnr=21, avg_ssim=0.8, num_eval_images=1, psnr=[21], ssim=[0.8]),
        )
        (m / "model.ply").write_bytes(
            b"ply\nformat binary_little_endian 1.0\nelement vertex 1\nproperty float x\nproperty float y\nproperty float z\nend_header\n"
            + bytes(12)
        )
        self.assertEqual(p.assess(m, self.root)["status"], "hold")
        for name in ("gt", "render"):
            Image.new("RGB", (16, 16)).save(m / f"eval-{name}-00000.png")
        self.assertEqual(p.assess(m, self.root)["status"], "visual_review_required")
        self.assertEqual(p.assess(m, self.root, min_ssim=0.9)["status"], "hold")
        self.assertFalse(p.assess(m, self.root)["metric_geometry_verified"])

    def test_doctor_capabilities(self):
        info = p.doctor(None)
        self.assertIn("optional_packages", info)
        self.assertIn("capabilities", info)
        self.assertTrue(info["capabilities"]["core_survey_and_course"])
        self.assertFalse(info["capabilities"]["video_training"])
