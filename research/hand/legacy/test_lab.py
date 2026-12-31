import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from research.hand import legacy as hlab
from .web import trace


class LabTests(unittest.TestCase):
    def test_resume_and_replay(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(hlab, "LAB", Path(tmp)):
            policy = Path(tmp) / "rest.py"
            policy.write_text("play=lambda eye: ([], [[0]*22])")
            with self.assertRaises(InterruptedError):
                with hlab.Experiment("test") as e:
                    e.run(policy, duration=0.1, trials=3, keep=1)
                    e.note("test")
                    raise InterruptedError
            self.assertEqual(hlab.info(e.id)["status"], "failed")
            old = (e.path / "0.json").stat().st_mtime_ns
            (e.path / "2.json").unlink()
            hlab.resume(e.id)
            self.assertEqual(old, (e.path / "0.json").stat().st_mtime_ns)
            m = hlab.info(e.id, True)
            self.assertEqual(m["status"], "completed")
            self.assertIsNone(m["rate"])
            self.assertEqual(len(m["results"]), 3)
            self.assertEqual(len(trace(e.id, 0)["target"]), 21)

    def test_sdk(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(hlab, "LAB", Path(tmp)):
            with hlab.Experiment("first") as e:
                e.snapshot(__file__)
                e.log({"step": 1})
            with hlab.Experiment("second", parent=e.id) as x:
                x.note("ok")
            self.assertEqual(hlab.info(x.id)["parent"], e.id)
            self.assertEqual(hlab.info(e.id, True)["logs"][0]["step"], 1)

    def test_archived_runner(self):
        env = hlab.environment()
        hashes = env["hashes"]
        del hashes["research/hand/legacy/runner.py"]
        hashes["projects/hand/evaluation/runner.py"] = (
            "25048e992bf95a3ab284e6ee442f2b6091a7199c56245549f5b53d163431c022"
        )
        self.assertTrue(hlab.compatible(env))
        hashes["projects/hand/workspace/arena.py"] = "changed"
        self.assertFalse(hlab.compatible(env))
