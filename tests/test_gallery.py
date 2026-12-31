import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
import numpy as np
from projects.hand.evaluation.gallery import catalog, describe, positions
from projects.hand.workspace._observer import Observer


def spin(n, turns):
    q = np.zeros((n, 29), "<f4")
    q[:, 24] = 0.19
    angle = np.linspace(0, turns * np.pi, n)
    q[:, 25] = np.cos(angle)
    q[:, 28] = np.sin(angle)
    return q


class GalleryTests(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.d = Path(cache.name)
        self.work = self.d / "work"
        self.live = self.work / ".hl-preview"
        self.live.mkdir(parents=True)
        self.turn = {"started": datetime.fromtimestamp(10000).isoformat()}

    def test_numeric_only(self):
        for q in (np.zeros((10, 20)), np.array([None] * 9), np.zeros((12002, 29))):
            np.savez(self.work / "bad.npz", q=q)
            with self.assertRaises(ValueError):
                positions(self.work / "bad.npz")
        (self.work / "link.npz").symlink_to(self.work / "bad.npz")
        with self.assertRaises(OSError):
            positions(self.work / "link.npz")

    def test_longest_survives_short_exit(self):
        o = Observer(None, self.live)
        for q in (spin(12000, 8), spin(216, 0)):
            o.frames.clear()
            o.frames.extend(row.tobytes() for row in q)
            o.flush(True)
        o.frames.clear()
        views = catalog(self.d, 1, self.turn, True)
        self.assertEqual(views["rotation"]["rotation"], 8)
        self.assertEqual(views["latest"]["duration"], 1.08)
        self.assertEqual(views["duration"]["duration"], 60)
        self.assertEqual(views["rotation"]["final"], 0.667)

    def test_sealed_turn_and_timestamp(self):
        for name, count in (("current", 3), ("before", 12)):
            p = self.work / (name + ".npz")
            np.savez_compressed(p, q=spin(2001, count))
            if name == "before":
                os.utime(p, (200, 200))
        first = catalog(self.d, 1, self.turn, False)
        self.assertEqual(first["rotation"]["rotation"], 3)
        np.savez(self.work / "current.npz", q=spin(2001, 6))
        self.assertEqual(catalog(self.d, 1, self.turn, False), first)
        self.assertEqual(
            catalog(self.d, 2, self.turn, False)["rotation"]["rotation"], 6
        )

    def test_area_is_not_yaw(self):
        q = spin(12001, 0)
        t = np.linspace(0, 200 * np.pi, len(q))
        yaw = 0.4 * np.sin(t)
        pitch = 0.5 + 0.4 * np.cos(t)
        a, b = np.cos(yaw / 2), np.sin(yaw / 2)
        c, d = np.cos(pitch / 2), np.sin(pitch / 2)
        q[:, 25:] = np.column_stack((a * c, -b * d, a * d, b * c))
        info = describe(q, "oscillation", 1)
        self.assertEqual(info["rotation"], 0)
        self.assertGreater(info["area"], 3)
