import json
import tempfile
import unittest
from pathlib import Path

import numpy as np

from existing import inspect
from plan import aligned, load_calibration, render, vertices


class Existing(unittest.TestCase):
    def test_model(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            path = root / "test.ply"
            pts = np.array([[1, 2, 3], [-4, -2, 2], [5, 6, 7], [3, -3, 2]], dtype="<f4")
            original = (
                b"ply\nformat binary_little_endian 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nend_header\n"
                + pts.tobytes()
            )
            path.write_bytes(original)
            v = vertices(path)
            np.testing.assert_allclose(aligned(v, "z-up", 2, 5)[0], [2, 1, -4])
            np.testing.assert_allclose(aligned(v, "spirula", 2, 5)[0], [2, -9, -6])
            np.testing.assert_allclose(aligned(v), pts)
            del v
            out = root / "report"
            m = inspect(path, out)
            self.assertEqual(len(m["views"]), 3)
            self.assertEqual(len(list(out.glob("*.png"))), 6)
            self.assertNotIn(
                "MODEL_DATA", (out / "index.html").read_text(encoding="utf8")
            )
            self.assertEqual(path.read_bytes(), original)
            with self.assertRaises(FileExistsError):
                inspect(path, out)
            render(path, [0, 3, 0, 2, -5, -3], 200, "z-up", 2, 5)
            with self.assertRaises(ValueError):
                render(path, [0, 3, 0, 2, -5, -3], 200)

    def test_unsupported(self):
        with self.assertRaisesRegex(ValueError, "PLY"):
            inspect(Path("packed.spz"), Path("unused"))

    def test_calibration_file(self):
        with tempfile.TemporaryDirectory() as d:
            cal = Path(d) / "calibration.json"
            cal.write_text(
                json.dumps(
                    {"frame": "spirula", "meters_per_unit": 0.5, "ground": 1.25}
                ),
                encoding="utf8",
            )
            self.assertEqual(load_calibration(cal), ("spirula", 0.5, 1.25))
            cal.write_text(
                json.dumps({"frame": "bad", "meters_per_unit": 1, "ground": 0}),
                encoding="utf8",
            )
            with self.assertRaises(ValueError):
                load_calibration(cal)
