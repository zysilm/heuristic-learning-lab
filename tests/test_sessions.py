import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

import numpy as np
from src import runtime as lab
from projects.hand.workspace import arena
from projects.hand.workspace._observer import Observer
from projects.hand.evaluation import preview


class Sessions(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.root = Path(cache.name)
        patched = patch.multiple(
            lab,
            DATA=self.root / "data",
            PROJECTS=self.root / "projects",
            proc=None,
            active=None,
        )
        patched.start()
        self.addCleanup(patched.stop)
        lab.PROJECTS.mkdir()
        lab.create(dict(id="test", goal="目标", template="blank"))

    def test_persistent_session(self):
        tid = "00000000-0000-4000-8000-000000000001"
        p = MagicMock(pid=4321)
        p.poll.return_value = None
        p.wait.return_value = 0
        with (
            patch.object(lab.subprocess, "Popen", return_value=p) as spawn,
            patch.object(lab.threading, "Thread"),
            patch.object(lab.os, "killpg") as kill,
        ):
            sid = lab.start("test", "抓笔")["id"]
            d = lab.folder(sid)
            cmd = spawn.call_args.args[0]
            self.assertNotIn("--ephemeral", cmd)
            self.assertNotIn("分钟", cmd[-1])
            (d / "work" / "progress").write_text("1")
            log = lab.turn_dir(d, 1) / "agent.jsonl"
            log.write_text(json.dumps(dict(type="thread.started", thread_id=tid)))
            with self.assertRaises(ValueError):
                lab.stop("wrong")
            kill.assert_not_called()
            lab.stop(sid)
            lab.watch(p, d)
            p.wait.assert_called_once_with()
            self.assertEqual(lab.summary(d)["status"], "paused")
            lab.edit(sid, name="继续", archived=True)
            with self.assertRaises(ValueError):
                lab.resume(sid)
            lab.edit(sid, archived=False)
            lab.resume(sid, "继续测试")
            cmd = spawn.call_args.args[0]
            self.assertEqual(cmd[-3:-1], ["resume", tid])
            self.assertEqual(spawn.call_args.kwargs["cwd"], d / "work")
            self.assertIn("继续测试", cmd[-1])
            lab.watch(p, d)
            self.assertEqual(len(lab.summary(d)["turns"]), 2)
            self.assertTrue(log.exists())
            self.assertEqual((d / "work" / "progress").read_text(), "1")
            other = lab.folder(lab.start("test")["id"])
            self.assertFalse((other / "work" / "progress").exists())
            lab.watch(p, other)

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
        q, _ = preview.read(self.root / "preview.bin")
        np.testing.assert_array_equal(q, ref[0].astype("<f4"))
        observer.frames.clear()

    def test_bad_trace(self):
        path = self.root / "preview.bin"
        np.full((2, 29), np.nan, dtype="<f4").tofile(path)
        with self.assertRaises(ValueError):
            preview.read(path)
