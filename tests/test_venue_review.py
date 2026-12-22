import json
from pathlib import Path
import unittest

from course import generate
from furnish import furnish
from venue_review import review
from veloci import placement
import numpy as np


class VenueTests(unittest.TestCase):
    def setUp(self):
        self.data = dict(version=1, start=dict(position=[0, .2, 0], forward=[1,0,0]),
            gates=[dict(kind="plane", id="P", center=[1,1,1], normal=[0,0,1], opening=[2,2]),
                   dict(kind="plane", id="B", center=[0,2,4], normal=[0,0,1], opening=[2,2])],
            blocks=[dict(id=k, center=p, size=s, normal=[0,0,1], color="black") for k,p,s in [
                ("Pole",[0,.5,1],[.04,1,.04]), ("Bar",[0,.95,4],[2,.1,.05]),
                ("Roof",[0,3.05,4],[4,.1,2])]])
        self.spec = {"passes":{
            "P": dict(pole="Pole",side="right",range_m=[.1,1.8],height_m=[.1,1.65]),
            "B": dict(bars=["Bar"],ceiling="Roof",inset_m=.05,clearance_m=0)}}

    def check(self):
        data,_ = placement(self.data,None)
        scene = generate(data)[1]
        review(scene,self.spec,None,.055)
        return scene["report"]["timing_checks"]

    def test_rotated(self):
        rows=self.check()
        self.assertEqual([r["status"] for r in rows],["covered","covered"])

    def test_misses(self):
        self.data["gates"][0]["normal"]=[0,0,-1]
        self.data["gates"][1].update(center=[0,1.5,4],opening=[2,1])
        p,b=self.check()
        self.assertIn("wrong_side",p["issues"])
        self.assertAlmostEqual(b["shortfall_m"][3],1)
        self.assertAlmostEqual(b["missed_fraction"],.5)

    def test_missing(self):
        self.spec["passes"]["B"]["ceiling"]="absent"
        with self.assertRaises(ValueError):
            self.check()

    def test_decor(self):
        anchors=json.loads((Path(__file__).resolve().parents[1]/"examples"/"indoor-anchors.json").read_bytes())
        draft,spec=furnish(self.data,anchors)
        self.assertEqual(len(self.data["blocks"]),3)
        self.assertEqual(self.data["gates"],draft["gates"])
        scene=generate(draft)[1]
        path=np.array([[0,-5,.74,3],[1,-1,.74,3]])
        review(scene,spec,path,.055)
        groups=scene["report"]["decor"]
        self.assertEqual(groups[0]["status"],"review")
        self.assertLess(groups[0]["clearance_m"],0)
        self.assertTrue(0 < groups[0]["t"] < 1)
        self.assertEqual(groups[2]["count"],9)
        self.assertTrue(all(g["count"] for g in groups))
