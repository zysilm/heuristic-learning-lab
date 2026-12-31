import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

from projects.parking.workspace import parking


class EvaluationTests(unittest.TestCase):
    def test_scoring_matches_local_simulation(self):
        evaluator = Path(__file__).resolve().parents[1] / "evaluation/check.py"
        with tempfile.TemporaryDirectory() as tmp:
            policy = Path(tmp) / "policy.py"
            policy.write_text("def act(obs): return (0, 0)")
            output = subprocess.check_output(
                [sys.executable, "-IB", str(evaluator), tmp, "--seed", "7", "--count", "1"],
                timeout=15,
            )
            row, batch = map(json.loads, output.splitlines())
            expected = parking.episode(lambda obs: (0, 0), random.Random(7).getrandbits(64))
            self.assertEqual(row, json.loads(json.dumps(expected)))
            self.assertEqual(batch, dict(parking.summary([row]), bytes=policy.stat().st_size))
