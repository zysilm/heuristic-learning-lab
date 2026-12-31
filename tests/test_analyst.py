import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from src import analyst, runtime


class AnalystTests(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        data = patch.object(runtime, "DATA", Path(cache.name))
        data.start()
        self.addCleanup(data.stop)
        self.work = runtime.DATA / "sessions/abc/test/work"
        self.work.mkdir(parents=True)
        (self.work.parent / "goal.md").write_text("only a test")
        (self.work / "observations.csv").write_text("success,4")
        (self.work / "secrets.py").write_text("private")

    def test_running_denied(self):
        with self.assertRaises(ValueError):
            analyst.start("test")
        with self.assertRaises(ValueError):
            analyst.read("../test")
        self.assertEqual(analyst.read("test"), {"status": "idle"})

    def test_independent_pipeline(self):
        def fake(cmd, **kwargs):
            self.assertIn("read-only", cmd)
            self.assertNotIn("private", kwargs["input"])
            self.assertNotEqual(kwargs["cwd"], self.work)
            (kwargs["cwd"] / "response.json").write_text(
                json.dumps(
                    {
                        "title": "test",
                        "summary": "ok",
                        "sections": [
                            {
                                "title": "test",
                                "metrics": [],
                                "finding": "ok",
                                "evidence": ["observations.csv", "../outside"],
                            }
                        ],
                    }
                )
            )

        d = analyst._directory("test")
        d.mkdir(parents=True)
        before = sorted(self.work.rglob("*"))
        with patch.object(analyst.subprocess, "run", side_effect=fake):
            analyst._run("test", d)
        self.assertEqual(before, sorted(self.work.rglob("*")))
        self.assertEqual(
            analyst.read("test")["report"]["sections"][0]["evidence"],
            ["observations.csv"],
        )
