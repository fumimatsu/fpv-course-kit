import unittest
import numpy as np
from venue_features import tunnel, display, parts, booths


class VenueFeatures(unittest.TestCase):
    def test_taper(self):
        t=np.linspace(0,1,180)
        p=np.vstack([np.column_stack((np.full(len(t),x),y,z))
                     for x in (1,2,3) for y,z in (
                         (2.3*t,t*0+x*.1),(2.3*t,t*0+3),
                         (t*0+2.3,x*.1+(3-x*.1)*t))])
        rows=tunnel(p,np.ones_like(p),0)
        self.assertEqual(len(rows),3)
        self.assertAlmostEqual(rows[-1]["left"],.3)
        blocks=parts(dict(portal=rows),0)
        self.assertEqual(len(blocks),15)
        self.assertEqual(len(set(b["id"] for b in blocks)),15)
        with self.assertRaises(ValueError):
            tunnel(p,np.zeros_like(p),0)

    def test_screen(self):
        t=np.linspace(0,1,250)
        p=np.vstack([np.column_stack((t*0+1,y,z)) for y,z in (
            (t*2.8,t*0),(t*2.8,t*0+4),(t*0+.2,t*4),(t*0+2.8,t*4))])
        face=display(p,0)
        self.assertAlmostEqual(face["right"],4)
        self.assertAlmostEqual(face["bottom"],.2)
        with self.assertRaises(ValueError):
            display(p[:500],0)

    def test_booth_needs_both_colours(self):
        p=np.repeat([[0,.42,0],[0,.91,0],[0,1.8,.4]],80,axis=0)
        bays=[dict(axis="x",spacing=1.8,center=[0,0,0])]
        rgb=np.repeat([[.9,.1,.1],[.9,.1,.1],[.95,.7,.4]],80,axis=0)
        self.assertEqual(len(booths(p,rgb,bays)),1)
        with self.assertRaises(ValueError):
            booths(p,np.ones_like(p),bays)
