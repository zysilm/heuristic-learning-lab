"""Run from the project directory after setup."""

import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from fixture import checkpoint

from benchmarks.generated import probes
from benchmarks.runner import judge, rows, run
from evaluate import CACHE, missing_effect, replay, targets, worker
from workspace.inference import Engine

PROJECT = Path(__file__).resolve().parents[1]


class Contract(unittest.TestCase):
    def test_cumulative_targets(self):
        previous = {}
        for phase in range(1, 6):
            current = targets(phase)
            self.assertTrue(all(current[k] >= v for k, v in previous.items()))
            previous = current
        self.assertNotIn("bfcl", targets(1))
        self.assertIn("bfcl", targets(2))
        self.assertEqual(
            {k for k in previous if k.startswith("ruler-")},
            {"ruler-4k", "ruler-8k", "ruler-16k", "ruler-32k"},
        )

    def test_multiturn(self):
        self.assertEqual(len(list(probes("integrated", 1))), 100)
        self.assertEqual(
            run(CACHE, "integrated", lambda m, v: "", False, 2, 1, 4096)["score"], 0
        )
        self.assertFalse(judge({"good": "a", "bad": "b"}, "climp", lambda m, v: -1))

    def test_offline(self):
        with TemporaryDirectory() as work:
            checkpoint(work)
            with worker(Path(work)) as (call, stats):
                for name in list(targets(5)) + ["bbh"]:
                    with self.subTest(name=name):
                        kind, _, length = name.partition("-")
                        item = run(
                            CACHE,
                            kind,
                            call,
                            False,
                            1,
                            1,
                            int(length[:-1] if length.endswith("k") else 4) * 1024,
                            phase=int(length[1:]) if length.startswith("p") else 1,
                        )
                        self.assertEqual(item["total"], 1)
                self.assertGreater(stats["calls"], 18)

    def test_code(self):
        item = rows(CACHE, "humaneval_plus", False)[0]
        self.assertTrue(
            judge(item, "humaneval_plus", lambda *_: item["prompt"] + item["answer"])
        )
        self.assertFalse(judge(item, "humaneval_plus", lambda *_: "raise Exception()"))

    def test_closure(self):
        for suite in ("composition", "counterfactual", "integrated"):
            for phase in range(1, 6):
                self.assertIn(f"{suite}-p{phase}", targets(5))
        self.assertIn("integrated-p1", targets(2))
        self.assertIn("integrated-p2", targets(2))

    def test_shared_distribution_and_counts(self):
        with TemporaryDirectory() as work:
            model = checkpoint(work)
            engine = Engine(work)
            original = engine.logprob("hello")
            messages = [{"role": "user", "content": "Hi"}]
            reply = "".join(engine.chat(messages))
            self.assertTrue(reply)
            self.assertEqual(
                engine.counts["weight_bytes"], sum(p.nbytes for p in model.parameters())
            )
            with worker(work) as (call, stats):
                self.assertEqual(call("chat", messages), reply)
                self.assertEqual(call("logprob", "hello"), original)
                self.assertTrue(call("ablate", ["chat", messages]))
                self.assertTrue(call("ablate", ["logprob", "hello"]))
                self.assertGreater(stats["tokens_per_second"], 0)

    def test_replay_boundaries(self):
        with TemporaryDirectory() as directory:
            dest = Path(directory)
            path = dest / "123.json"
            args = SimpleNamespace(replay=path, phase=1, limit=None)
            path.write_text(
                json.dumps(
                    {"phase": 1, "seed": 5, "protocol": "v2", "independent": True}
                )
            )
            self.assertEqual(replay(args, dest, "v2")["seed"], 5)
            with self.assertRaises(ValueError):
                replay(args, dest, "v1")
            with self.assertRaises(ValueError):
                replay(args, dest.parent, "v2")

    def test_work_launcher_rejects_operator_flags(self):
        for option in ("--artifact", "--art", "--replay", "--work", "--level"):
            check = subprocess.run(
                [
                    sys.executable,
                    "-IB",
                    str(PROJECT / "workspace/evaluate.py"),
                    "--all",
                    option,
                    "test",
                ],
                capture_output=True,
                check=False,
                text=True,
            )
            self.assertEqual(check.returncode, 2)
            self.assertIn("unrecognized arguments", check.stderr)

    def test_joint_attention_checks(self):
        results = {k: {"attention_changed": 1} for k in targets(5)}
        results["babi"]["attention_changed"] = 0
        self.assertFalse(missing_effect(5, results))
        results["ruler-4k"]["attention_changed"] = 0
        self.assertEqual(missing_effect(5, results), ["babi/ruler-4k"])
        results["integrated-p2"]["attention_changed"] = 0
        self.assertIn("integrated-p2", missing_effect(5, results))
