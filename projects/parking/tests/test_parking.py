import math
import unittest

from projects.parking.workspace import parking as sim


class ParkingTests(unittest.TestCase):
    def stationary(self, x, y=1.1, angle=0):
        env = sim.Env()
        env.reset_pose(6., x - 6., y, math.radians(angle))
        while env.status == "running":
            env.step((0., 0.))
        return env

    def test_gap_is_soft_and_ignores_curb(self):
        close = self.stationary(1.1)
        clear = self.stationary(1.5, 1.)
        self.assertEqual((close.status, clear.status), ("success", "success"))
        self.assertAlmostEqual(close.min_gap_m, .15)
        self.assertAlmostEqual(close.close_cost_s, .125)
        self.assertAlmostEqual(clear.min_gap_m, .55)
        self.assertEqual(clear.quality()["points"]["clearance"], 20)
        self.assertLess(close.quality()["points"]["clearance"], 15)
        self.assertAlmostEqual(self.stationary(2.2).min_gap_m, .15)

    def test_contact_fails_before_success(self):
        for x, y in ((.95, 1.25), (2.35, 1.25), (1.5, .92)):
            env = self.stationary(x, y)
            self.assertEqual(env.status, "collision")
            self.assertEqual(env.steps, 1)
            self.assertEqual(env.quality()["score"], 0)

    def test_both_corners_and_heading_must_qualify(self):
        self.assertTrue(sim.parked((1.65, 1.22, 0, 0, 0), 6))
        self.assertFalse(sim.parked((1.65, 1.22001, 0, 0, 0), 6))
        self.assertFalse(sim.parked((1.65, 1.10, 0, .001, 0), 6))
        for sign in (-1, 1):
            # Place body center halfway between 0 and 30 cm curb gaps.
            h = sign * math.radians(3)
            y = .15 + sim.WIDTH*math.cos(h) - sim.OFFSET*math.sin(h)
            self.assertTrue(sim.parked((1.65, y, h, 0, 0), 6))
            self.assertFalse(sim.parked((1.65, y+.04, h, 0, 0), 6))
            self.assertFalse(sim.parked((1.65, y, h*1.01, 0, 0), 6))
        outside = self.stationary(1.65, 1.5785)
        self.assertEqual(outside.status, 'timeout')
        self.assertEqual(outside.quality()['score'], 0)

    def test_placement_targets_adjacent_cars_and_center(self):
        ideal = self.stationary(1.65).quality()
        self.assertEqual(ideal["time_s"], .5)
        self.assertAlmostEqual(ideal["points"]["placement"], 10)
        for x, y in [(1.3, 1.1), (1.65, 1.22), (1.65, .95)]:
            other = self.stationary(x, y).quality()
            self.assertLess(other["points"]["placement"], ideal["points"]["placement"])
            self.assertLess(other["score"], ideal["score"])

    def test_prolonging_identical_motion_cannot_improve_score(self):
        # Delay the same inputs while outside the target, then compare identical
        # final states. The delay must count even beyond the former 45 s limit.
        def delayed(wait):
            env = sim.Env()
            h = math.radians(-1)
            y = sim.WIDTH * math.cos(h) + .95 * math.sin(h) + .3001
            env.reset_pose(6., -4.35, y, h)
            for _ in range(wait):
                env.step((0., 0.))
            env.step((0., 2.))
            env.step((0., -3.))
            while env.status == 'running':
                env.step((0., 0.))
            self.assertEqual(env.status, 'success')
            return env.quality()

        fast, slow = delayed(0), delayed(600)
        self.assertGreater(fast['variation'], 0)
        self.assertEqual(fast['variation'], slow['variation'])
        self.assertAlmostEqual(fast['points']['time'], slow['points']['time'] * 8)
        self.assertGreater(fast['score'], slow['score'])

    def test_stops_do_not_erase_reversals(self):
        env = sim.Env()
        env.reset_pose(6., -4.35, 1.1, 0.)
        for acc in (1, -2, -1, 2):
            env.step((0, acc))
        while env.status == 'running':
            env.step((0., 0.))
        q = env.quality()
        self.assertEqual(env.shifts, 1)
        self.assertLess(q['points']['changes'], 25)
        self.assertLess(q['points']['smoothness'], 10)
        self.assertEqual(env.steps, 8)
        with self.assertRaises(RuntimeError):
            env.step((0, 0))

    def test_swing_tracks_front_corner_and_reset(self):
        env = sim.Env()
        env.reset_pose(6., 1., 4., 0.)
        for _ in range(10):
            env.step((sim.STEER, 1.))
        _, y, h, _, _ = env.state
        peak = y + 3.65 * math.sin(h) + .92 * math.cos(h)
        self.assertAlmostEqual(env.peak_outer_m, peak)
        self.assertGreater(env.quality()["extra_width_m"], y - 4.)
        self.assertAlmostEqual(env.quality()["extra_width_m"], peak - 4.92)
        env.reset(7)
        for key in ('variation', 'extra_width_m', 'time_s', 'score'):
            self.assertEqual(env.quality()[key], 0.)

    def test_batch_ranking(self):
        a = dict(score_version=2, n=1000, wins=900, score=75, bytes=20)
        b = dict(a, wins=895, score=76, bytes=2000)
        c = dict(a, wins=894, score=80)
        self.assertEqual(sim.best_candidates([a,b,c]), [b])
        self.assertEqual(sim.best_candidates([a,dict(a,bytes=21)]), [a])
        self.assertEqual(sim.best_candidates([dict(a,wins=0)]), [])
        bad = sim.episode(lambda obs: (0, 4), 7)
        self.assertEqual(bad["status"], "invalid")
        env = self.stationary(1.65)
        good = dict(env.quality(), status=env.status, shifts=env.shifts, steps=env.steps)
        summary = sim.summary([bad, good])
        self.assertEqual(summary["rate"], .5)
        self.assertEqual(summary["score"], good["score"]/2)
        self.assertAlmostEqual(summary["score"], sum(summary['points'].values()))
        self.assertIsNone(sim.summary([bad])["time_s"])
        with self.assertRaises(ValueError):
            sim.summary([bad, dict(bad, score_version=1)])
        with self.assertRaises(ValueError):
            sim.best_candidates([a,dict(b, score_version=1)])
