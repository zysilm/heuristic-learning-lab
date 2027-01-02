"""Regression controls against positional, constant and context-free shortcuts."""

import json
import re
import unittest
from pathlib import Path

from benchmarks.generated import probes
from benchmarks.runner import _baseline, _pairs, rows, run

PROJECT = Path(__file__).resolve().parents[1]
CACHE = PROJECT.parents[1] / "data" / "benchmarks" / PROJECT.name


class Benchmarks(unittest.TestCase):
    def test_blind_pair_pool(self):
        items = [{"good": f"good {i}", "bad": f"bad {i}"} for i in range(500)]
        items.extend(items[:10])
        seen = []

        def alternate(method, text):
            self.assertEqual(method, "logprob")
            seen.append(text)
            return -1 if len(seen) % 2 else -2

        scores = _pairs(items, alternate, 123)
        self.assertEqual(len(seen), 1000)
        self.assertLess(sum(scores), len(items) // 2)
        self.assertTrue(
            all(_pairs(items, lambda m, t: -1 if t.startswith("good") else -3, 123))
        )

    def test_no_fixed_instructions(self):
        for name in ("ifeval", "multi_if"):
            for answer in ("ok", "1", "a", "{}"):
                result = run(
                    CACHE, name, lambda *_, answer=answer: answer, False, None, 1, 4096
                )
                self.assertLessEqual(result["correct"], 1)
                self.assertEqual(result["outcomes"].count("1"), result["correct"])

    def test_varying_template_is_not_instruction_following(self):
        for formal in (False, True):
            labels = iter(range(1000))

            def template(*_, labels=labels):
                return f'"<<reply{next(labels):010d}>> p.s. [x] [y] [z] [w] [t]"'

            item = run(CACHE, "ifeval", template, formal, None, 9157, 4096)
            self.assertGreaterEqual(item["score"], 35)
            self.assertFalse(item["specificity_passed"])
            self.assertLess(item["matched_pct"] - item["unrelated_pct"], 10)

    def test_baselines(self):
        folder = PROJECT / "workspace" / "phases"
        for name, threshold in (("mmlu_redux", 35), ("ifeval", 35), ("math500", 10)):
            for formal in [False, True]:
                _, base = _baseline(rows(CACHE, name, formal), name)
                self.assertLess(base, threshold)
            levels = json.loads((folder / "phase1" / "targets.json").read_text())
            self.assertGreaterEqual(
                next(level[name] for level in levels.values() if name in level),
                threshold,
            )

    def test_composition_examples(self):
        # Reconstruct the examples from the displayed tables. Each example
        # and answer must apply the *same* permutation to the translated input.
        operations = set()
        for formal in [False, True]:
            for [(prompt, answer)] in probes(
                "composition", 127, phase=5, formal=formal
            ):
                lines = prompt.splitlines()
                rules = dict(
                    re.findall(
                        r"([a-z]{6})(?:=| → )([a-z]{6})",
                        "\n".join(l for l in lines if l[0].isdigit()),
                    )
                )
                example = next(
                    line for line in lines if line.startswith(("Example", "示例"))
                )
                demo, expected = example.split(" → ")
                values = [rules[rules[t]] for t in demo.split()[1:]]
                inputs = (lines[1] if formal else lines[-1]).split()
                translated = [rules[rules[t]] for t in inputs]
                if values[::-1] == expected.split():
                    operations.add("reverse")
                    self.assertEqual(translated[::-1], answer.split())
                else:
                    operations.add("rotate")
                    self.assertEqual(values[-1:] + values[:-1], expected.split())
                    self.assertEqual(translated[-1:] + translated[:-1], answer.split())
        self.assertEqual(operations, {"reverse", "rotate"})

    def test_counterfactual(self):
        for phase in range(1, 6):
            for formal in (False, True):
                for pair in probes("counterfactual", 62, phase=phase, formal=formal):
                    (a, ans_a), (b, ans_b) = pair
                    self.assertNotEqual(ans_a, ans_b)
                    # Only one fact changes. No constant token position in
                    # the two prompts can contain both correct answers.
                    differing = [
                        (x, y)
                        for x, y in zip(
                            re.findall(r"[a-z]{6}", a), re.findall(r"[a-z]{6}", b)
                        )
                        if x != y
                    ]
                    self.assertEqual(len(differing), 1)
                    self.assertNotEqual(differing[0], (ans_a, ans_b))

    def test_integrated(self):
        for phase in range(1, 6):
            for formal in (False, True):
                for pair in probes("integrated", 28, phase=phase, formal=formal):
                    (a, ans_a), (b, ans_b) = pair
                    self.assertEqual(a[1:], b[1:])
                    self.assertNotEqual(a[0], b[0])
                    self.assertNotEqual(ans_a, ans_b)
                    if phase >= 4:
                        self.assertGreater(len(a[1]), 16000 if phase == 4 else 32000)
                        self.assertIn("=", ans_a)

    def test_both_variants_and_replay(self):
        prompts = []

        def empty(method, messages):
            prompts.append(messages[-1]["content"])
            return ""

        result = run(CACHE, "counterfactual", empty, True, 10, 121, 4096, phase=4)
        self.assertEqual(result["outcomes"], "0" * 10)
        self.assertEqual(len(prompts), 20)
        replay = [
            p
            for pair in probes("counterfactual", 121, phase=4, formal=True)
            for p, _ in pair
        ]
        self.assertEqual(prompts, replay[:20])
        self.assertNotEqual(
            prompts[0], next(probes("counterfactual", 121, phase=4))[0][0]
        )
