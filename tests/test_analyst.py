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
        data = patch.object(runtime, "DATA", Path(cache.name).resolve())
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

    def test_english_report_instruction(self):
        (self.work.parent / "session.json").write_text(
            json.dumps({"language": "en", "turns": [{}]})
        )
        d = analyst._directory("test")
        d.mkdir(parents=True)
        (d / "response.json").write_text(json.dumps({"sections": []}))
        with patch.object(analyst.subprocess, "run") as run:
            analyst._run("test", d)
        self.assertIn("summary in English", run.call_args.kwargs["input"])

    def test_goal_terminal_states(self):
        for state in (
            "achieved",
            "blocked",
            "limited",
            "paused",
            "completed",
            "running",
            "pausing",
        ):
            with self.subTest(state=state), patch.object(analyst.threading, "Thread"):
                runtime.save(
                    self.work.parent, dict(turns=[dict(status=state)], updated="")
                )
                if state in ("running", "pausing"):
                    with self.assertRaises(ValueError):
                        analyst.start("test")
                else:
                    try:
                        self.assertEqual(analyst.start("test"), {"status": "running"})
                    finally:
                        analyst._active.discard("test")

    def test_report_and_comparison_precede_raw_logs(self):
        for i in range(8):
            (self.work / f"a{i}.jsonl").write_text("1\n" * 5000)
        (self.work / "REPORT.md").write_text("results")
        (self.work / "comparison.json").write_text("{}")
        bundle = analyst._snapshot("test")
        self.assertEqual(list(bundle)[:2], ["REPORT.md", "comparison.json"])
        self.assertLessEqual(len(bundle), 18)
