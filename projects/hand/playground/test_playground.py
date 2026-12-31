import base64
import sys
import unittest
from unittest.mock import patch

import numpy as np

from projects.hand.workspace.arena import shaft

from .server import HERE, digest, initial, simulate, validate


class PlaygroundTests(unittest.TestCase):
    def test_release(self):
        q = initial([-115, 15, 650, 90, 10])
        np.testing.assert_allclose(q[22:25], [-0.115, 0.015, 0.65])
        angle = np.deg2rad(10)
        np.testing.assert_allclose(
            shaft(q), [0, np.cos(angle), np.sin(angle)], atol=1e-12
        )

    def test_bounds(self):
        with self.assertRaises(ValueError):
            validate({"seed": 42, "pose": [-100, 0, 900, 0, 0]})

    @unittest.skipUnless(sys.platform == "darwin", "macOS policy sandbox")
    def test_saved_drop(self):
        policy = (HERE.parent / "examples/rest.py").read_bytes()
        params = {
            "seed": 10,
            "pose": [-100, 0, 500, 30, 0],
            "sha": digest(policy),
        }
        with (
            patch("sys.path", [str(HERE.parent), *sys.path]),
            patch(__package__ + ".server.policy", return_value=policy),
        ):
            with self.assertRaises(ValueError):
                simulate(dict(params, sha="wrong"))
            result = simulate(params)
        frames = np.frombuffer(base64.b64decode(result["frames"]), "<f4").reshape(
            -1, 25, 7
        )
        np.testing.assert_allclose(frames[0, -1], initial(params["pose"])[22:])
        self.assertTrue(np.isfinite(frames).all())
        self.assertEqual(
            len(frames), int(np.ceil(result["metrics"]["survival_s"] * 50)) + 1
        )
