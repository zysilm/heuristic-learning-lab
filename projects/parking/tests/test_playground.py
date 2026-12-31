import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
PROJECT = ROOT / "projects/parking"


class ParkingPlaygroundTests(unittest.TestCase):
    def run_policy(self, source):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            shutil.copytree(PROJECT / "workspace", folder / "workspace")
            (folder / "submission").mkdir()
            (folder / "submission/policy.py").write_bytes(source)
            body = json.dumps({
                "pose": [6.5, 2, 4, 0],
                "policy": {"sha": hashlib.sha256(source).hexdigest(), "size": len(source)},
            }).encode()
            response = subprocess.run(
                [sys.executable, "-IB", str(ROOT / "src/playground_worker.py"),
                 str(PROJECT / "playground/server.py"), "POST", "/run", "",
                 "application/json", str(len(body))],
                cwd=work, input=body, stdout=subprocess.PIPE, timeout=10, check=True,
            )
            return json.loads(response.stdout.split(b"\r\n\r\n", 1)[1])

    def test_compressed_policy(self):
        result = self.run_policy(b"""import base64, bz2
from fractions import Fraction
encoded = base64.b85encode(bz2.compress(b'0'))
def act(obs):
    return float(Fraction(bz2.decompress(base64.b85decode(encoded)).decode())), 0
""")
        self.assertEqual(result["status"], "timeout")
        self.assertEqual(len(result["frames"]), 1801)
        self.assertEqual(result["quality"]["score_version"], 2)
        self.assertEqual(result["quality"]["score"], 0)

    def test_missing_import(self):
        result = self.run_policy(b"import missing_policy_module")
        self.assertIn("missing_policy_module", result["error"])
        self.assertNotIn(str(ROOT), result["error"])
