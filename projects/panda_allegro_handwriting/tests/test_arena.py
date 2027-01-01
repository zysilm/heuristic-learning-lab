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
        self.assertEqual(world.model.nu, 23)
        self.assertEqual(world.model.nq, 30)
        self.assertEqual(world.model.neq, 0)
        self.assertEqual(world.model.nsensor, 0)
        self.assertEqual(world.model.ncam, 3)
        self.assertEqual(world.data.time, 0.)
        np.testing.assert_array_equal(world.model.opt.gravity, [0., 0., -9.81])
        self.assertAlmostEqual(world.model.body("pen").mass[0], world.params["mass"])
        self.assertEqual(world.model.geom("pen_grip_geom").size[0], .009)
        self.assertAlmostEqual(world.model.opt.timestep, .002)
        self.assertFalse(world.active or world.lifted or world.failed)
        self.assertEqual(world.ink_points, [])
        self.assertTrue(arena.valid_pose(world.pose))
        obs = world.observe()
        self.assertEqual(set(obs), {"tick", "q", "dq", "pen_tick", "pen"})
        self.assertEqual(json.loads(json.dumps(obs, allow_nan=False)), obs)
        self.assertEqual(obs["tick"], 0)
        for key in ("q", "dq"):
            self.assertEqual(len(obs[key]), 23)
        x, y, yaw = world.pose
        pos = np.array([x, y, S.TABLE_TOP + S.PEN_RADIUS])
        np.testing.assert_allclose(world.data.qpos[-7:-4], pos, atol=.001)
        error = np.abs(obs["pen"][:3] - world.data.xpos[world._body])
        self.assertTrue(0 < max(error) <= .001)
        axis = obs["pen"][3:]
        self.assertAlmostEqual(np.linalg.norm(axis), 1)
        np.testing.assert_allclose(axis, [math.cos(yaw), math.sin(yaw), 0], atol=.02)
        obs["pen"][0] = 50
        self.assertEqual(world.observe(), arena.World(13, pose=world.pose).observe())
        other = arena.World(14)
        self.assertNotEqual(world.pose, other.pose)
        self.assertNotEqual(world.params, other.params)

    def test_pose_excludes_overlap_with_paper(self):
        self.assertFalse(arena.valid_pose((.26, .2, 0)))
        self.assertTrue(arena.valid_pose((.26, .2, math.pi / 2)))
        for pose in [(math.nan, .1, 0), (.1, .2, 0), (.26, .2, math.pi), (.33, .3, 10)]:
            with self.assertRaises(ValueError):
                arena.World(pose=pose)
        rng = np.random.default_rng(42)
        for _ in range(500):
            self.assertTrue(arena.valid_pose(arena.sample_pose(rng)))

    def test_late_and_missing_frames(self):
        w = arena.World(13)
        self.assertFalse(w._visible(np.array([0., .20, -.01])))
        original = w.observe()["pen"]
        with patch.object(w, "_visible", return_value=False):
            for _ in range(11):
                obs = w.step(w.home)
                self.assertEqual(obs["pen_tick"], 0)
                self.assertEqual(obs["pen"], original)
        for _ in range(10):
            obs = w.step(w.home)
            self.assertIsNone(obs["pen_tick"])
            self.assertIsNone(obs["pen"])
        obs = w.step(w.home)
        self.assertEqual(obs["pen_tick"], 20)
        self.assertNotEqual(obs["pen"], original)

    def test_action_and_tick_contract(self):
        w = arena.World()
        m, d = w.model, w.data
        for bad in ([0] * 23, [0] * 34, [[0] * 23], [2] * 23, [-2] * 23,
                    ["0"] * 23, [math.nan] * 23, [math.inf] * 23):
            with self.assertRaises(ValueError):
                w.step(bad)
        self.assertEqual(w.tick, 0)
        target = w._target.copy()
        action = w.home.copy()
        action[6] = 1.5
        old = d.qfrc_actuator[:7].copy()
        obs = w.step(action)
        self.assertEqual(obs, w.observe())
        self.assertAlmostEqual(d.time, .01)
        self.assertAlmostEqual(w._target[6] - target[6], 20 * .002**2 * sum(range(1, 6)))
        self.assertTrue(w.active)
        self.assertEqual(obs["q"], d.qpos[:23].tolist())
        self.assertTrue((abs(old - d.qfrc_actuator[:7]) <= 10.0001).all())
        self.assertFalse(d.qfrc_applied.any() or d.xfrc_applied.any())
        self.assertTrue(m.jnt_actfrclimited[:23].all())
        np.testing.assert_array_equal(m.jnt_actfrcrange[:23, 1], S.MAX_TORQUE)
        np.testing.assert_array_equal(m.jnt_actfrcrange[:23, 0], -S.MAX_TORQUE)
        w.finish()
        with self.assertRaises(RuntimeError):
            w.step(action)

    def test_position_tracking_and_reversal(self):
        w = arena.World(7)
        target = w.home.copy()
        target[0] += .2
        target[8] += .05
        for _ in range(60):
            w.step(target)
        np.testing.assert_allclose(w._target, target, atol=1e-12)
        np.testing.assert_allclose(w._ref_vel, 0., atol=1e-10)
        self.assertFalse(w.failed)
        self.assertGreater(w.observe()["q"][0], .15)
        # Stress the reference generator alone, including abrupt reversals.
        dt = w.model.opt.timestep
        for dest, count in [(0, 100), (1, 200), (0, 1800), (1, 1800)]:
            for _ in range(count):
                v = w._ref_vel.copy()
                w._advance_reference(w._limits[dest])
                self.assertTrue((abs(w._ref_vel - v) <= S.MAX_ACC * dt + 1e-12).all())
                self.assertTrue((abs(w._ref_vel) <= S.MAX_VEL + 1e-12).all())
                self.assertTrue((w._target >= w._limits[0]).all())
                self.assertTrue((w._target <= w._limits[1]).all())
            if count == 1800:
                np.testing.assert_allclose(w._target, w._limits[dest], atol=1e-12)

    def test_real_contact_materials(self):
        w = arena.World()
        m, d = w.model, w.data
        self.assertTrue(d.ncon)
        for c in d.contact:
            self.assertIn(w._table, c.geom)
            self.assertEqual(c.dim, 6)
            self.assertEqual(c.friction[0], w.params["table_mu"])
        # Static probe on the physical Allegro index pad.
        name = "robot-ff-fingertip-collision"
        pad = d.geom(name)
        quat = np.zeros(4)
        mj.mju_mat2Quat(quat, pad.xmat)
        d.qpos[-7:] = np.r_[pad.xpos + pad.xmat.reshape(3, 3) @ [.0209, 0., .035], quat]
        mj.mj_forward(m, d)
        contacts = [c for c in d.contact if m.geom(name).id in c.geom]
        self.assertTrue(contacts)
        for c in contacts:
            self.assertEqual(c.dim, 3)
            self.assertEqual(c.friction[0], w.params["hand_mu"])
        self.assertEqual(set(w.finger_ids.values()), {"thumb", "index", "middle", "ring"})

    def test_nib_vs_barrel_and_unheld_ink(self):
        w = arena.World()
        w.data.qvel[-6:] = 0.
        for z, quat in [(S.PAPER_TOP + .0089, [2**-.5, 2**-.5, 0, 0]),
                        (S.PAPER_TOP + .07 + .0005, [1, 0, 0, 0])]:
            w.data.qpos[-7:] = [.1, .21, z, *quat]
            mj.mj_forward(w.model, w.data)
            w.quality.update(w)
            self.assertFalse(w.failed)
            self.assertEqual(w.ink_points, [])
        w.data.qpos[-5] = S.PAPER_TOP + .07 - .0001
        mj.mj_forward(w.model, w.data)
        self.assertAlmostEqual(w.tip_height, -.0001)
        w.quality.update(w)
        self.assertGreater(w.quality.nib_force, .02)
        self.assertTrue(w.failed)
        self.assertFalse(w.ink_points)

    def test_recording_is_passive(self):
        a = arena.World(29)
        b = arena.World(29, record=True)
        for _ in range(10):
            self.assertEqual(a.step(a.home), b.step(b.home))
        self.assertFalse(a.active or b.active)
        np.testing.assert_array_equal(a.data.qpos, b.data.qpos)
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "trace.bin"
            b.preview.save(out)
            self.assertGreater(out.stat().st_size, 0)

    def test_full_idle_trial(self):
        w = arena.World(41)
        for _ in range(arena.MAX_TICKS):
            w.step(w.home)
        self.assertAlmostEqual(w.data.time, 60.)
        self.assertFalse(w.active or w.lifted or w.failed or w.ink_points)
        with self.assertRaises(RuntimeError):
            w.step(w.home)


if __name__ == "__main__":
    unittest.main()
