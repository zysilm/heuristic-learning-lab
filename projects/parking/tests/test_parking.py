import math
import unittest

from projects.parking.workspace import parking as sim


class ParkingTests(unittest.TestCase):
    def stationary(self, x, y=1.25):
        env = sim.Env()
        env.reset_pose(6., x - 6., y, 0.)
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
        self.assertEqual(clear.quality()["maneuver_cost"], 0)
        self.assertAlmostEqual(self.stationary(2.2).min_gap_m, .15)

    def test_contact_fails_before_success(self):
        for x, y in ((.95, 1.25), (2.35, 1.25), (1.5, .92)):
            env = self.stationary(x, y)
            self.assertEqual(env.status, "collision")
            self.assertEqual(env.steps, 1)

    def test_swing_tracks_front_corner_and_reset(self):
        env = sim.Env()
        env.reset_pose(6., 1., 4., 0.)
        for _ in range(10):
            env.step((sim.STEER, 1.))
        _, y, h, _, _ = env.state
        peak = y + 3.65 * math.sin(h) + .92 * math.cos(h)
        self.assertAlmostEqual(env.peak_outer_m, peak)
        self.assertGreater(env.quality()["extra_width_m"], y - 4.)
        self.assertAlmostEqual(env.quality()["maneuver_cost"], peak - 4.92)
        env.reset(7)
        self.assertEqual(env.quality()["maneuver_cost"], 0.)

    def test_batch_ranking(self):
        a = dict(n=1000, wins=900, maneuver_cost=.4, effort=.1, shifts=1, bytes=20)
        b = dict(a, wins=895, maneuver_cost=.2, bytes=2000)
        c = dict(a, wins=894, maneuver_cost=0.)
        self.assertEqual(sim.best_candidates([a,b,c]), [b])
        self.assertEqual(sim.best_candidates([a,dict(a,bytes=21)]), [a])
        self.assertEqual(sim.best_candidates([dict(a,wins=0)]), [])
        bad = sim.episode(lambda obs: (0, 4), 7)
        good = dict(bad, status="success", maneuver_cost=.4)
        summary = sim.summary([bad, good])
        self.assertEqual(summary["rate"], .5)
        self.assertEqual(summary["maneuver_cost"], .4)
        self.assertIsNone(sim.summary([bad])["maneuver_cost"])
