"""Run with python -B -m unittest discover -s tests."""
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_seams
import patch
import redraw
import screen


y, x = np.indices((96,112))
gap = (x-56)**2+(y-48)**2 < 18**2


def dots(i, j, slope=0):
    area = i*i+j*j
    u = ((i*x+j*y)/area+.5)%1-.5
    v = ((i*y-j*x)/area+.5)%1-.5
    return np.rint(255*np.clip((np.hypot(u,v)-.24)*5+.5-slope*(x-56),0,1))


class TestOffline(unittest.TestCase):
    def setUp(self):
        log = redirect_stdout(io.StringIO())
        log.__enter__()
        self.addCleanup(log.__exit__, None, None, None)

    def test_screens(self):
        for basis in [(6,0), (4,4), (5,2), (3,0), (2,2)]:
            for slope in [0,.013]:
                with self.subTest(basis=basis, slope=slope):
                    g = dots(*basis, slope)
                    before = np.where(gap, 127, g)
                    expected, *_ = screen.predict(before, gap)
                    self.assertLess(np.abs(expected[gap]-g[gap]).mean(), 4)
                    self.assertTrue(screen.check(before, g, gap))
                    self.assertFalse(screen.check(before, np.roll(g, 1, 1), gap))
                    self.assertFalse(screen.check(before, g*.75, gap))

    def test_screen_interior(self):
        # A phase slip inside the fill cannot be found by a boundary scan alone.
        g = dots(4,4)
        src = np.repeat(np.where(gap, 127, g)[:,:,None],3,axis=2)
        after = np.repeat(g[:,:,None],3,axis=2)
        after[42:54,50:62] = after[42:54,51:63].copy()
        self.assertFalse(check_seams.scan(src,after,gap,(10,20))[2])
        self.assertTrue(check_seams.scan(src,after,gap,(10,20),
                                        screens=[(10,20,122,116)])[2])

    def test_refuse_non_screen(self):
        for g in [x, x%6*20, np.random.default_rng(42).normal(127,30,x.shape),
                  np.where(abs(x-17)<3,0,dots(4,4))]:
            with self.assertRaises(ValueError):
                screen.predict(g, gap)

    def test_step_outside_and_unchanged(self):
        mask = (x>=30)&(x<70)&(y>15)&(y<80)
        before = np.repeat(np.where(x<30, 80., 180.)[:,:,None],3,axis=2)
        after = before.copy()
        after[30,50] = 0
        self.assertEqual(check_seams.scan(before,after,mask,(0,0))[1:], (0,[]))
        after[35:48,30:36] = 120
        after[4,4] = 170
        _, outside, issues = check_seams.scan(before,after,mask,(0,0))
        self.assertEqual(outside,1)
        self.assertIn((30,35), issues)

    def test_patch(self):
        with tempfile.TemporaryDirectory() as tmp:
            src, rgba, prefix = [Path(tmp)/s for s in ("src.png","p.png","test")]
            g = dots(4,4).astype("uint8")
            Image.fromarray(np.where(gap, 127, g).astype("uint8")).save(src, dpi=(96,96))
            data = np.dstack((g,g,g,gap*255)).astype("uint8")
            data[gap,:3] = 0
            Image.fromarray(data).save(rgba, dpi=(120,120))
            with self.assertRaises(ValueError):
                patch.prepare(src,rgba,prefix,(10,20),120)
            result = patch.prepare(src,rgba,prefix,(10,20),96,fills=[(10,20,122,116)])
            self.assertEqual(result,0)
            with Image.open(str(prefix)+"-patch.png") as im:
                self.assertAlmostEqual(im.info["dpi"][0],96,delta=.03)
                np.testing.assert_array_equal(np.asarray(im)[:,:,0],g)
                np.testing.assert_array_equal(np.asarray(im)[:,:,3]>0,gap)
            with self.assertRaises(FileExistsError):
                patch.prepare(src,rgba,prefix,(10,20),96)
            data[48,56,3] = 128
            Image.fromarray(data).save(rgba)
            with self.assertRaises(ValueError):
                patch.prepare(src,rgba,prefix,(0,0))

    def test_clone_and_bridge(self):
        g = np.where(abs(y-40)<2, 20, 230).astype("uint8")
        mask = (x>=40)&(x<=60)&(abs(y-40)<6)
        with self.assertRaises(ValueError):
            redraw.clone(g, mask, 1, 1)
        base = redraw.clone(g, mask, 0, 20, match=True)
        self.assertTrue((base[mask]==230).all())
        np.testing.assert_array_equal(redraw.bridge(base,mask,(40,40),(60,40)),g)
        np.testing.assert_array_equal(redraw.bridge(base.T,mask.T,(40,60),(40,40)),g.T)
