from pathlib import Path
import tempfile
import runpy
import unittest
from unittest.mock import patch

import numpy as np
from . import judge as j


class JudgeTests(unittest.TestCase):
    def test_isolation(self):
        for source in [
            b"def play(e):return [],[]",
            b"def play(e):return [],[[0]*20]",
            b"def plan(e):return [[0]]",
            b"open('/etc/hosts');play=lambda e:([],[[0]*22])",
            b"def play(e):return [],[[float('nan')]*22]",
        ]:
            with self.assertRaises((ValueError, RuntimeError)):
                j.generate(source, np.zeros(6))
        targets = j.generate(
            b"import numpy as np\ndef plan(e):return np.zeros((1,3000,22))", np.zeros(6)
        )
        self.assertEqual(targets.shape, (3000, 22))

    def test_freeze(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(j, "PRIVATE", Path(tmp)),
        ):
            test = Path(tmp) / "candidate.py"
            test.write_text("play=lambda e:([],[[0]*22])")
            identity = j.freeze(test)
            self.assertEqual(identity, j.freeze(test))
            frozen = Path(tmp) / identity / "policy.py"
            frozen.chmod(0o600)
            frozen.write_text("pass")
            with self.assertRaises(ValueError):
                j.evaluate(identity, 1, 1)

    def test_match_cpu(self):
        ev = runpy.run_path(str(j.ROOT / "projects/hand/references/unitree/eval.py"))
        with tempfile.TemporaryDirectory() as tmp, j.world(1, seed=12) as sim:
            p = Path(tmp) / "p.py"
            source = b"play=lambda e:([],[[.03]*22,[-.02]*22])"
            p.write_bytes(source)
            m = sim.cpu
            passed, turns = ev["evaluate"](
                m, j.mj.MjData(m), (sim.static, sim.base, sim.speed), p, 12, None
            )
            actual = j.trial((source, 12))
            self.assertEqual(passed, actual["pass"])
            self.assertAlmostEqual(turns, actual["turns"], places=4)


if __name__ == "__main__":
    unittest.main()
