"""Run from the project directory after setup."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from benchmarks.generated import probes
from benchmarks.runner import judge, rows, run
from evaluate import CACHE, targets, worker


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
            Path(work, "model.py").write_text(
                'def chat(messages): yield "?"\ndef logprob(text): return -1.0\n'
            )
            with worker(Path(work)) as (call, stats):
                for name in list(targets(5, None)) + ["bbh"]:
                    with self.subTest(name=name):
                        kind, _, length = name.partition("-")
                        item = run(
                            CACHE, kind, call, False, 1, 1, int(length[:-1] or 4) * 1024
                        )
                        self.assertEqual(item["total"], 1)
                self.assertGreater(stats["calls"], 18)

    def test_code(self):
        item = rows(CACHE, "humaneval_plus", False)[0]
        self.assertTrue(
            judge(item, "humaneval_plus", lambda *_: item["prompt"] + item["answer"])
        )
        self.assertFalse(judge(item, "humaneval_plus", lambda *_: "raise Exception()"))
