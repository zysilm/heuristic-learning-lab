import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from src import goal_runner, runtime


class PortableResume(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        data = Path(tmp.name).resolve()
        env = patch.multiple(runtime, DATA=data, processes={})
        env.start()
        self.addCleanup(env.stop)
        self.root = data / "sessions/demo/abc"
        self.work = self.root / "work"
        self.work.mkdir(parents=True)
        (self.root / "goal.md").write_text("Original goal")
        runtime.save(
            self.root,
            dict(
                archived=False,
                thread=None,
                language="en",
                turns=[dict(note="Earlier request", status="achieved")],
            ),
        )
        log = runtime.turn_dir(self.root, 1)
        log.mkdir(parents=True)
        (log / "agent.jsonl").write_text(
            json.dumps(
                dict(
                    type="item.completed",
                    item=dict(type="agent_message", text="Earlier result"),
                )
            )
        )
        (log / "goal.md").write_text("[HL Lab Round 1]")

    def test_resume_without_thread(self):
        self.assertTrue(runtime.summary(self.root)["canResume"])
        with (
            patch.object(runtime, "invoke", return_value=Mock(pid=99)) as invoke,
            patch.object(runtime.threading, "Thread"),
        ):
            runtime.resume("abc", "Check the controller")
        task, cwd, log = invoke.call_args.args
        self.assertEqual(self.work, cwd)
        self.assertEqual(log.name, "0002")
        self.assertIn("Original goal", task)
        self.assertIn("Check the controller", task)
        self.assertNotIn("thread", invoke.call_args.kwargs)
        self.assertEqual(
            goal_runner.prior_rounds(cwd),
            [
                dict(
                    round=1,
                    status="achieved",
                    request="Earlier request",
                    last_reply="Earlier result",
                )
            ],
        )

    def test_missing_rollout_only(self):
        client = object.__new__(goal_runner.Server)
        client.call = Mock(side_effect=RuntimeError("authorization failed"))
        with self.assertRaisesRegex(RuntimeError, "authorization failed"):
            client.run("goal", "abc")
        self.assertEqual(client.call.call_count, 1)
        client.call = Mock(
            side_effect=[
                RuntimeError("no rollout found for thread id abc"),
                {"thread": {"id": "new"}},
                {},
                RuntimeError("stop before research"),
            ]
        )
        with (
            patch.object(
                goal_runner, "prior_rounds", return_value=[{"request": "prior"}]
            ),
            patch.object(goal_runner, "emit") as emit,
            self.assertRaisesRegex(RuntimeError, "stop before research"),
        ):
            client.run("goal", "abc")
        self.assertEqual(
            [c.args[0] for c in client.call.call_args_list],
            ["thread/resume", "thread/start", "thread/inject_items", "thread/goal/set"],
        )
        self.assertEqual(emit.call_args.kwargs["replaced_thread"], "abc")
