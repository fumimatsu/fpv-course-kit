import unittest

import numpy as np

from course import audit


class TestEntryOverlap(unittest.TestCase):
    def test_same_crossing_different_phases(self):
        def face(name, x, direction):
            return dict(id=name, center=[x, 1, 0], normal=[direction, 0, 0],
                        right=[0, 0, 1], up=[0, 1, 0], half=[1, 1])
        faces = [face("entry", 0, 1), face("start", 1, 1), face("return", 0, 1)]
        path = np.array([[i/10, x, 1, z] for i, (x,z) in enumerate(
            [(-1,0),(2,0),(2,3),(-1,3),(-1,0),(2,0)])])
        ids = ["entry","start","return","start"]
        r = audit(faces, [], path, ids, .05, .25, entry=1)
        self.assertEqual(r["status"], "pass")
        self.assertEqual([e["id"] for e in r["inactive_crossings"]], ["return","entry"])
        self.assertEqual(audit(faces, [], path, ids, .05, .25)["status"], "review")
        faces[0]["center"][2] = 2
        self.assertEqual(audit(faces, [], path, ids, .05, .25, entry=1)["status"], "review")
