"""Neutral checks for the tabletop scene and observation boundary."""
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import mujoco as mj
import numpy as np

WORK = Path(__file__).resolve().parents[1] / "workspace"
sys.path.insert(0, str(WORK))
import arena
from dexcraft import scene as S


class TestArena(unittest.TestCase):
    def test_free_pen_random_pose_and_measurements(self):
        world = arena.World(13)
        self.assertEqual(world.model.nmocap, 0)
        self.assertEqual(world.model.nu, 34)
        self.assertEqual(world.model.nq, 41)
        self.assertAlmostEqual(world.model.opt.timestep, .002)
        self.assertFalse(world.active or world.lifted or world.failed)
        self.assertEqual(world.ink_points, [])
        self.assertTrue(arena.valid_pose(world.pose))
        obs = world.observe()
        self.assertEqual(set(obs), {"tick", "q", "dq", "torque", "pen"})
        self.assertEqual(json.loads(json.dumps(obs, allow_nan=False)), obs)
        self.assertEqual(obs["tick"], 0)
        for key in ("q", "dq", "torque"):
            self.assertEqual(len(obs[key]), 34)
        x, y, yaw = world.pose
        pos = np.array([x, y, S.TABLE_TOP + S.PEN_RADIUS])
        np.testing.assert_allclose(world.data.qpos[-7:-4], pos)
        error = np.abs(obs["pen"][:3] - pos)
        self.assertTrue(0 < max(error) <= .001)
        axis = obs["pen"][3:]
        self.assertAlmostEqual(np.linalg.norm(axis), 1)
        np.testing.assert_allclose(axis, [math.cos(yaw), math.sin(yaw), 0], atol=.02)
        obs["pen"][0] = 50
        self.assertEqual(world.observe(), arena.World(13, pose=world.pose).observe())
        self.assertNotEqual(world.pose, arena.World(14).pose)

    def test_pose_excludes_overlap_with_paper(self):
        self.assertFalse(arena.valid_pose((.26, .2, 0)))
        self.assertTrue(arena.valid_pose((.26, .2, math.pi / 2)))
        for pose in [(math.nan, .1, 0), (.1, .2, 0), (.26, .2, math.pi), (.33, .3, 10)]:
            with self.assertRaises(ValueError):
                arena.World(pose=pose)
        rng = np.random.default_rng(42)
        for _ in range(500):
            self.assertTrue(arena.valid_pose(arena.sample_pose(rng)))

    def test_action_and_tick_contract(self):
        world = arena.World()
        for bad in ([0] * 33, [[0] * 34], [2] * 34, [-2] * 34,
                    ["0"] * 34, [math.nan] * 34, [math.inf] * 34):
            with self.assertRaises(ValueError):
                world.step(bad)
        self.assertEqual(world.tick, 0)
        q = world.observe()["q"]
        action = np.zeros(34)
        action[6] = .05
        action[8] = .01
        obs = world.step(action)
        self.assertEqual(obs, world.observe())
        self.assertAlmostEqual(world.data.time, .01)
        self.assertAlmostEqual(world.data.ctrl[6], q[6] + .05 * world.max_vel[6] * world.dt)
        self.assertTrue(world.active)
        self.assertEqual(world.model.actuator_trnid[6, 0], 8)
        self.assertEqual(obs["q"][6], world.data.qpos[8])
        self.assertLessEqual(abs(world.data.qfrc_applied[7]), world.max_torque[8] * .01)
        self.assertGreater(world.data.qfrc_applied[7], 0)
        world.finish()
        with self.assertRaises(RuntimeError):
            world.step(action)

    def test_nib_vs_barrel_and_unheld_ink(self):
        # Set static contact fixtures in the simulator, never in a policy.
        w = arena.World()
        for z, quat in [(S.PAPER_TOP + .004, [2**-.5, 2**-.5, 0, 0]),
                        (S.PAPER_TOP + .07 + .0005, [1, 0, 0, 0])]:
            w.data.qpos[-7:] = [.1, .21, z, *quat]
            mj.mj_forward(w.model, w.data)
            w._contacts()
            self.assertFalse(w.failed)
            self.assertEqual(w.ink_points, [])
        w.data.qpos[-5] = S.PAPER_TOP + .07 - .0001
        mj.mj_forward(w.model, w.data)
        self.assertAlmostEqual(w.tip_height, -.0001)
        w._contacts()
        self.assertTrue(w.failed)
        self.assertEqual(w.ink_points, [])
        with self.assertRaises(RuntimeError):
            w.step(np.zeros(34))

    def test_hold_duration_and_marking_logic(self):
        # Synthetic solver callbacks exercise this boundary independently of grasp research.
        w = arena.World()
        finger = next(iter(w._fingers))
        grip = (finger, w.model.geom("pen_grip_geom").id)
        nib = (w._paper, w._nib)
        class State:
            time = .2
            qpos = w.data.qpos.copy()
            site_xpos = w.data.site_xpos.copy()
            class contact:
                geom = [grip]
        w.data = State()
        w.data.qpos[w._pq + 2] = .05
        w.data.site_xpos[w._tip] = [0, .2, S.PAPER_TOP]

        def force(model, data, i, out):
            out[0] = 1.

        with patch.object(mj, "mj_contactForce", force):
            for support in [w._paper, w._table]:
                w.data.contact.geom = [grip, (grip[1], support)]
                for _ in range(120):
                    w._contacts()
                self.assertTrue(w.held)
                self.assertFalse(w.lifted)
            w.data.contact.geom = [grip]
            for _ in range(99):
                w._contacts()
            self.assertFalse(w.lifted)
            w.data.contact.geom = []
            w._contacts()
            self.assertFalse(w.held)
            w.data.contact.geom = [grip]
            for _ in range(99):
                w._contacts()
            self.assertFalse(w.lifted)
            w._contacts()
            self.assertTrue(w.lifted)
            w.data.contact.geom = [grip, nib]
            w._contacts()
            self.assertEqual(len(w.ink_points), 1)
            self.assertGreater(w.ink_points[0][2], 0)
            w.data.contact.geom = [nib]
            w._contacts()
            self.assertTrue(w.failed)
            self.assertEqual(len(w.ink_points), 1)

    def test_recording_is_passive(self):
        a = arena.World(29)
        b = arena.World(29, record=True)
        for _ in range(10):
            self.assertEqual(a.step(np.zeros(34)), b.step(np.zeros(34)))
        self.assertFalse(a.active or b.active)
        np.testing.assert_array_equal(a.data.qpos, b.data.qpos)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "trace.bin"
            b.preview.save(out)
            self.assertGreater(out.stat().st_size, 0)

    def test_full_idle_trial(self):
        w = arena.World(41)
        for _ in range(arena.MAX_TICKS):
            w.step(np.zeros(34))
        self.assertAlmostEqual(w.data.time, 60.)
        self.assertFalse(w.active or w.lifted or w.failed or w.ink_points)
        with self.assertRaises(RuntimeError):
            w.step(np.zeros(34))


if __name__ == "__main__":
    unittest.main()
