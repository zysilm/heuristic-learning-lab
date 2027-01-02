"""Run from the project directory after setup."""

import json
import runpy
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace

from benchmarks.generated import probes
from benchmarks.runner import judge, rows, run
from evaluate import CACHE, missing_effect, replay, targets, worker
from workspace.inference import Engine

FIXTURE = Path(__file__).with_name("fixture.py")
PROJECT = FIXTURE.parents[1]


class Contract(unittest.TestCase):
    def test_levels(self):
        for p in range(1, 6):
            levels = range(1, 7 if p == 1 else 8)
            for k in levels:
                folder = Path(f"workspace/phases/phase{p}")
                self.assertTrue((folder / f"level0{k}.md").is_file())
                self.assertTrue(
                    all(targets(p, None)[n] >= v for n, v in targets(p, k).items())
                )
        self.assertNotIn("bfcl", targets(1, None))
        self.assertIn("ruler-4k", targets(5, None))
        self.assertIn("ruler-32k", targets(5, None))
        with self.assertRaises(ValueError):
            targets(1, 7)

    def test_multiturn(self):
        self.assertEqual(len(list(probes("integrated", 1))), 100)
        self.assertEqual(
            run(CACHE, "integrated", lambda m, v: "", False, 2, 1, 4096)["score"], 0
        )
        self.assertFalse(judge({"good": "a", "bad": "b"}, "climp", lambda m, v: -1))

    def test_offline(self):
        with TemporaryDirectory() as work:
            Path(work, "model.py").write_text(FIXTURE.read_text())
            with worker(Path(work)) as (call, stats):
                for name in list(targets(5, None)) + ["bbh"]:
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
                self.assertIn(f"{suite}-p{phase}", targets(5, None))
        self.assertIn("integrated-p1", targets(2, 1))
        self.assertNotIn("integrated-p2", targets(2, 1))

    def test_legacy_and_fake_attention_rejected(self):
        fixture = FIXTURE.read_text()
        with TemporaryDirectory() as work:
            for source, reason in [
                (
                    "def chat(m):return 'ok'\ndef logprob(t):return 0",
                    "causal inference",
                ),
                (
                    fixture.replace('2 * weights["attention.stub"][0, 0]', "2"),
                    "Zeroing",
                ),
                (
                    fixture + "\ndef forward(ids,weights):return np.zeros(258)",
                    "earlier context",
                ),
                (
                    fixture + "\ndef format_chat(messages):return 'constant'",
                    "preserve messages",
                ),
            ]:
                Path(work, "model.py").write_text(source)
                with (
                    self.assertRaisesRegex(ValueError, reason),
                    worker(work, formal=True),
                ):
                    self.fail("An invalid model was admitted")

    def test_shared_distribution_and_counts(self):
        model = SimpleNamespace(**runpy.run_path(str(FIXTURE)))
        engine = Engine(model)
        original = engine.logprob("hello")
        messages = [{"role": "user", "content": "Hi"}]
        reply = "".join(engine.chat(messages))
        self.assertEqual(len(reply), 4)
        self.assertEqual(engine.counts["weight_bytes"], 8)
        self.assertEqual(engine.generated_tokens, 5)
        with TemporaryDirectory() as work:
            Path(work, "model.py").write_text(
                FIXTURE.read_text()
                + "\ndef logprob(t):return 0\ndef chat(m):return 'bypass'"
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
        for option in ("--artifact", "--art", "--replay", "--work"):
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

    def test_attention_contribution_per_level(self):
        results = {
            k: {"attention_changed": int(k in ("climp", "blimp"))}
            for k in targets(1, 2)
        }
        self.assertEqual(missing_effect(1, 2, results), ["phase1/2"])
        results["babi"]["attention_changed"] = 1
        self.assertFalse(missing_effect(1, 2, results))
