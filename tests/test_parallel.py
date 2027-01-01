"""Exercise real process groups without launching Codex or touching live sessions."""

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from uuid import uuid4
from zipfile import ZipFile

from src import runtime as lab


class ParallelSessions(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        root = Path(cache.name).resolve()
        env = patch.multiple(
            lab, DATA=root / "data", PROJECTS=root / "projects", processes={}
        )
        env.start()
        self.addCleanup(env.stop)
        lab.PROJECTS.mkdir()
        for project in ("handtest", "parking"):
            lab.create(dict(id=project, goal="Test", template="blank"))
        self.addCleanup(self.shutdown)

    def shutdown(self):
        lab.stop()
        self.wait_until(lambda: not lab.processes)

    def wait_until(self, condition):
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            with lab.guard:
                if condition():
                    return
            time.sleep(0.01)
        self.fail("Timed out waiting for session processes")

    @staticmethod
    def invoke(task, work, log, thread=None):
        event = dict(type="thread.started", thread_id=thread or str(uuid4()))
        (log / "agent.jsonl").write_text(json.dumps(event))
        (log / "goal.md").write_text(task)
        result = work / "freeze/nominal"
        result.mkdir(parents=True, exist_ok=True)
        (result / "policy.py").write_text(work.parent.name)
        return subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(15)"],
            cwd=work,
            start_new_session=True,
            stderr=subprocess.DEVNULL,
        )

    def test_isolated_lifecycles(self):
        with patch.object(lab, "invoke", self.invoke):
            a, b, c = [
                lab.start(name)["id"] for name in ("handtest", "handtest", "parking")
            ]
            self.assertEqual(set(lab.processes), {a, b, c})
            peers = [lab.processes[x][1] for x in (b, c)]
            with self.assertRaises(ValueError):
                lab.edit(a, archived=True)
            lab.stop(a)
            self.wait_until(lambda: a not in lab.processes)
            d = lab.folder(a)
            self.assertEqual(lab.summary(d)["status"], "paused")
            thread = lab.metadata(d)["thread"]
            lab.edit(a, archived=True)
            lab.edit(a, archived=False)
            lab.resume(a)
            with self.assertRaises(ValueError):
                lab.resume(a)
            with lab.guard:
                lab.stop(a)
                with self.assertRaises(ValueError):
                    lab.resume(a)
            self.wait_until(lambda: a not in lab.processes)
            self.assertEqual(lab.metadata(d)["thread"], thread)
            self.assertEqual(len(lab.metadata(d)["turns"]), 2)
            for proc in peers:
                self.assertIsNone(proc.poll())
            self.shutdown()
            for sid in (a, b, c):
                folder = lab.folder(sid)
                self.assertEqual(lab.summary(folder)["status"], "paused")
                with ZipFile(lab.turn_dir(folder, 1) / "artifact.zip") as archive:
                    self.assertEqual(archive.read("policy.py").decode(), sid)
