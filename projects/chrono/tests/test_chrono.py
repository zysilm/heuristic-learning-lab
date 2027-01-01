import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "workspace"))
import parking as p
import preview


class ParkingTests(unittest.TestCase):
    def test_parking_rules(self):
        for angle in (0, math.radians(2)):
            self.assertTrue(p.parked((3.5, 1.10, angle, 0, 0), 7))
        self.assertFalse(p.parked((3.5, 1.17, math.radians(2), 0, 0), 7))
        self.assertFalse(p.parked((3.5, 1.06, math.radians(3.01), 0, 0), 7))
        self.assertFalse(p.parked((3.5, 1.11, 0, 0.04, 0), 7))
        self.assertFalse(p.parked((3.5, 1.58, 0, 0, 0), 7))

    def test_mirror_only(self):
        # The two main bodies have 31 cm of air between them.
        pose = (8.96, 3.28, 0)
        self.assertLessEqual(p.metrics(pose, p.geometry(6.5))[0], 0)
        with self.assertRaises(ValueError):
            p.Env(pose=(6.5, 2.46, 3.28, 0))
        self.assertAlmostEqual(p.metrics((8.96, 3.30, 0), p.geometry(6.5))[1], 0.01)
        self.assertLessEqual(p.metrics((3, 0.93, 0), p.geometry(6.5))[0], 0)

    def test_native_mirror_contact(self):
        # Bypass only the early pose check to probe actual Chrono contact.
        from vehicle import Sedan

        with self.assertRaisesRegex(ValueError, "Contact while settling"):
            Sedan(8.96, 3.28, 0, p.geometry(6.5), p.PARTS)

    def test_hold_and_score(self):
        e = p.Env(pose=(6.5, -3.25, 1.11, 0))
        for _ in range(4):
            self.assertEqual(e.step((0, 0, 1, 1))[1], "running")
        self.assertEqual(e.step((0, 0, 1, 1))[1], "success")
        q = e.quality()
        self.assertAlmostEqual(q["score"], sum(q["points"].values()))
        self.assertGreater(q["score"], 95)
        e.steps += 200
        self.assertAlmostEqual(e.quality()["points"]["time"], q["points"]["time"] / 2)
        self.assertEqual(e.quality()["points"]["smoothness"], q["points"]["smoothness"])
        with self.assertRaises(RuntimeError):
            e.step((0, 0, 1, 1))

    def test_drive_brake_and_reverse(self):
        e = p.Env(7)
        for _ in range(12):
            e.step((0.2, 0.15, 0, 1))
        self.assertGreater(e.state[3], 0.1)
        self.assertGreater(e.state[4], 0)
        e.step((0, 0, 1, -1))
        self.assertEqual(e.engine.gear, 1)
        for _ in range(16):
            e.step((0, 0, 1, 1))
        self.assertLess(abs(e.state[3]), 0.03)
        for _ in range(12):
            e.step((0, 0.15, 0, -1))
        self.assertLess(e.state[3], -0.1)
        self.assertEqual(e.shifts, 1)
        e.reset(7)
        self.assertEqual(e.steps, 0)
        self.assertEqual(e.step((0, -1, 0, 1))[1], "invalid")

    def test_capture_is_passive(self):
        def run():
            e = p.Env(7)
            for _ in range(100):
                if e.step((-0.4, 0.1, 0, -1))[1] != "running":
                    break
            self.assertEqual(e.status, "collision")
            return e.trace()

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(preview, "ROOT", Path(tmp) / "test"),
        ):
            expected = run()
            preview.ROOT.mkdir()
            self.assertEqual(run(), expected)
            self.assertEqual(
                json.loads((preview.ROOT / "failure.json").read_text())["frames"],
                expected["frames"],
            )

    def test_ranking(self):
        a = {"n": 1000, "wins": 900, "score_version": 2, "score": 60, "bytes": 100}
        b = dict(a, wins=895, score=61, bytes=120)
        c = dict(a, wins=894, score=62)
        self.assertEqual(p.best_candidates([a, b, c]), [b])
        self.assertEqual(p.best_candidates([a, dict(a, bytes=101)]), [a])


if __name__ == "__main__":
    unittest.main()
