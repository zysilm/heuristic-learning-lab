import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from projects.dex5s_pen_spinning.visualization.gallery import positions
from projects.dex5s_pen_spinning.workspace import arena
from projects.dex5s_pen_spinning.workspace._observer import Observer


class Environment(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.root = Path(cache.name)

    def test_sampler_matches_original(self):
        def simulate():
            sim = arena.World(2, arena.PLANT, 100, 42)
            frames = []
            for _ in range(60):
                sim.step(
                    np.zeros((2, 22)),
                    record=lambda i, d: (
                        frames.append(d.qpos.copy()) if i == 0 else None
                    ),
                )
            return np.asarray(frames), sim.eye, sim.q, sim.v

        ref = simulate()
        observer = Observer(arena.mj, self.root)
        with patch.object(arena, "mj", observer):
            for expected, actual in zip(ref, simulate()):
                np.testing.assert_array_equal(expected, actual)
        observer.flush(True)
        q, _ = positions(self.root / "preview.bin")
        np.testing.assert_array_equal(q, ref[0].astype("<f4"))
        observer.frames.clear()

    def test_bad_trace(self):
        path = self.root / "preview.bin"
        np.full((2, 29), np.nan, dtype="<f4").tofile(path)
        with self.assertRaises(ValueError):
            positions(path)

    def test_reset_and_invalid_inputs(self):
        with arena.world(1, seed=10) as sim:
            eye = sim.eye.copy()
            sim.step(np.zeros((1, 22)))
            np.testing.assert_array_equal(eye, sim.reset(seed=10))
            for invalid in (np.zeros(22), np.full((1, 22), np.inf)):
                with self.assertRaises(ValueError):
                    sim.step(invalid)
