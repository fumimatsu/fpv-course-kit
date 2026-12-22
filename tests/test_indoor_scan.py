import unittest
import numpy as np
from indoor_scan import scan, bays, blocks, level


class IndoorScan(unittest.TestCase):
    def test_levels_and_wall(self):
        a,b = np.mgrid[0:5:.08,0:4:.08]
        plane = np.column_stack((a.ravel(), np.zeros(a.size), b.ravel()))
        u,v = np.mgrid[0:5:.05,0:3:.04]
        wall = np.column_stack((u.ravel(), v.ravel(), np.full(u.size,1.04)))
        cloud = np.vstack((plane,plane+[0,3,0],wall))
        result,_,_=scan(cloud,None,[-1,-1,6,5])
        self.assertAlmostEqual(result["floor"]["y"],0)
        self.assertAlmostEqual(result["ceiling"]["y"],3)
        self.assertTrue(any(w["axis"]=="z" and abs(w["offset"]-1.04)<.01
                            for w in result["vertical"]))
        self.assertFalse(result["color"])

    def test_sparse_rejected(self):
        with self.assertRaises(ValueError):
            level(np.zeros((100,3)),-.1,.1)

    def test_bays_are_inferred(self):
        rows=[dict(axis="x",offset=x,start=1,end=3.5) for x in (0,1.8,3.6,5.4)]
        self.assertFalse(bays(rows[:3],0))
        items=bays(rows,0)
        self.assertEqual(len(items),3)
        for i,a in enumerate(items):
            self.assertEqual(a["points"],0)
            a["id"]=str(i)
        self.assertEqual(len(blocks(dict(items=items))),24)

    def test_bright_patch(self):
        from indoor_scan import fixtures
        x,z=np.mgrid[0:.65:.02,0:.48:.02]
        p=np.column_stack((x.ravel(),np.full(x.size,2.95),z.ravel()))
        self.assertEqual(fixtures(p,np.ones_like(p),0,3)[0]["kind"],"panel")
        self.assertFalse(fixtures(p,np.zeros_like(p),0,3))

    def test_blue_rim_requires_edges_and_empty_center(self):
        from indoor_scan import blue_frames
        x,z=np.mgrid[0:2:.02,0:1.5:.02]
        cloud=np.column_stack((x.ravel(),np.full(x.size,3.),z.ravel()))
        def find(p):
            return blue_frames(p,np.tile([.15,.35,.95],(len(p),1)),3.)
        rim=cloud[((x<.06)|(x>1.92)|(z<.06)|(z>1.42)).ravel()]
        self.assertFalse(find(cloud))
        self.assertFalse(find(rim[rim[:,0]>.1]))
        self.assertFalse(blue_frames(rim,np.ones_like(rim),3.))
        items=find(rim)
        self.assertEqual(len(items),1)
        self.assertAlmostEqual(items[0]["span"][0],2,delta=.12)
        items[0]["id"]="rim"
        parts=blocks(dict(items=items,ceiling=dict(y=3)))
        self.assertEqual(len(parts),9)
        self.assertTrue(all(a["center"][1]+a["size"][1]/2<=3 for a in parts))

    def test_split_from_brightness(self):
        from indoor_scan import panel_gap
        x,z=np.mgrid[-.3:.3:.01,-.3:.3:.01]
        p=np.column_stack((x.ravel(),np.zeros(x.size),z.ravel()))
        for axis,key in [(0,"x"),(2,"z")]:
            self.assertEqual(panel_gap(p[abs(p[:,axis])>.08],[0]*3,[.6]*3),key)
        self.assertIsNone(panel_gap(p,[0]*3,[.6]*3))
