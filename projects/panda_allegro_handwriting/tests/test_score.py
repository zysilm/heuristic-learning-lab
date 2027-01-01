"""Private reference checks use synthetic ink, never a robot solution."""

from pathlib import Path
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(PROJECT / "workspace"))
import metrics
from quality import Quality, grip_score
from evaluation import strokes


def samples(lines):
    return [((x - 200) / 1000, (350 - y) / 1000, 2., i * .1 + j * .002)
            for i, line in enumerate(lines) for j, (x, y) in enumerate(line)]


class Sequence(unittest.TestCase):
    def setUp(self):
        self.target = metrics.load_target()
        self.reference = list(strokes._expected(self.target, metrics.GLYPHS))

    def test_reference(self):
        self.assertEqual(len(self.reference), 25)
        self.assertTrue(strokes.supports(None))
        self.assertTrue(strokes.supports([("中", 0, 400)]))
        self.assertIsNone(strokes.stroke_score([], self.target, [("A", 0, 400)]))
        self.assertFalse(any((PROJECT / "workspace").rglob("*median*")))
        self.assertEqual(strokes.stroke_score([], self.target, None), 0.)

    def test_order_and_direction(self):
        def score(lines):
            return strokes.stroke_score(samples(lines), self.target, None)
        lines = self.reference
        self.assertEqual(score(lines), 100.)
        self.assertEqual(score([s + [1., 0] for s in lines]), 100.)
        self.assertLess(score(lines[::-1]), 20.)
        self.assertLess(score([s[::-1] for s in lines]), 20.)
        self.assertLess(score(lines[13:] + lines[:13]), 70.)
        self.assertLess(score(lines + lines), 70.)
        self.assertEqual(score(lines * 5), 0.)
        image = metrics.ink_mask(samples(lines[::-1]))
        self.assertTrue(all(c["success"] for c in metrics.compare(self.target, image)))

    def test_taps(self):
        taps = [s[:1] for s in self.reference]
        self.assertEqual(strokes.stroke_score(samples(taps), self.target, None), 0.)



class Contacts(unittest.TestCase):
    """Injected contact samples check the gates independently of robot control."""

    def setUp(self):
        class Contacts(list):
            @property
            def geom(self):
                return [p.geom for p in self]

        model = SimpleNamespace(body=lambda name: SimpleNamespace(id=1),
                                opt=SimpleNamespace(timestep=.002),
                                geom_bodyid=[0, 0, 1, 1, 2, 3, 4])
        data = SimpleNamespace(time=0., contact=Contacts(),
                               xpos=np.array([[0., 0., 0.], [0., .2, .075]]),
                               xmat=np.array([np.eye(3).ravel()] * 2),
                               site_xpos=np.array([[.0, .2, .005]]),
                               qpos=np.zeros(23), qvel=np.zeros(23))
        w = self.w = SimpleNamespace(
            model=model, data=data, _pen={2, 3}, _paper=1, _table=0, _nib=2, _tip=0,
            _force=np.zeros(6), finger_ids={4: "thumb", 5: "index", 6: "middle"},
            _held=0, lifted=False, held=False, failed="", ink_points=[],
            _limits=np.array([[-1.] * 23, [1.] * 23]), max_vel=np.ones(23),
            _q=np.arange(23), _v=np.arange(23), dt=.01)
        w.quality = Quality(w)

    def advance(self, pairs, steps=1):
        w = self.w
        def force(model, data, i, out):
            out[0] = pairs[i][2]
        w.data.contact[:] = [
            SimpleNamespace(geom=(a, b), pos=np.array([.009 * (-1)**a, .2, .04]))
            for a, b, _ in pairs]
        with patch("quality.mj.mj_contactForce", force):
            for _ in range(steps):
                w.data.time += .002
                w.quality.update(w)
                if w.failed:
                    break

    def test_support_ink_and_lift(self):
        w = self.w
        fingers = [(4, 3, .1), (5, 3, .1), (6, 3, .1)]
        self.advance(fingers[:1] * 2, 100)
        self.assertFalse(w.held)
        self.advance(fingers + [(3, 0, .3)], 100)
        self.assertFalse(w.lifted)
        self.advance(fingers, 99)
        self.assertFalse(w.lifted)
        self.advance(fingers)
        self.assertTrue(w.lifted)
        self.advance(fingers + [(1, 2, .019)])
        self.assertFalse(w.ink_points)
        self.advance(fingers + [(2, 1, .2)])
        self.assertEqual(len(w.ink_points), 1)
        self.assertGreater(w.quality.grip, .9)
        self.assertEqual(w.quality.up_seconds, 0.)
        w.data.site_xpos[0, 2] += .003
        self.advance(fingers, 50)
        self.assertGreaterEqual(w.quality.up_seconds, .1 - 1e-9)
        self.advance([], 50)
        self.assertTrue(w.failed)

    def test_press_without_grasp_or_with_barrel(self):
        for pairs in [[(1, 2, .2)], [(4, 3, .2), (5, 3, .2), (1, 2, .2), (1, 3, .1)]]:
            self.w.lifted = True
            self.w.failed = ""
            self.advance(pairs)
            self.assertTrue(self.w.failed)
            self.assertFalse(self.w.ink_points)

    def test_natural_grip_and_retracing(self):
        good = dict(thumb=(.009, 0., -.03), index=(-.009, 0., -.03), middle=(0., .009, -.03))
        bad = dict(index=(.009, 0., .05), ring=(.009, 0., .06))
        self.assertAlmostEqual(grip_score(good, 1., 1.), 1.)
        self.assertLess(grip_score(bad, .2, 0.), .2)
        q = self.w.quality
        q.moves = q.fragments = 1
        line = [(i * .001, 0., 1., i * .002) for i in range(20)]
        self.assertGreater(q.components(line, 20)["motion"], q.components(line, 2)["motion"])

if __name__ == "__main__":
    unittest.main()
