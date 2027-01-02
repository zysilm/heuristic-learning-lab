"""Contract checks for the operator and research copies of the project."""

import json
import tempfile
import unittest
from pathlib import Path

from protocol import PLAN, initial_plan, manifest, verify

PROJECT = Path(__file__).resolve().parents[1]


class ProtocolTests(unittest.TestCase):
    def test_first_decisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            plan = work / "FIRST.md"
            for value in (
                "x",
                "## Architecture\nTest",
                "".join(f"## {k}\n" for k in PLAN),
            ):
                plan.write_text(value)
                with self.assertRaises(ValueError):
                    initial_plan(work, work)
            template = "".join(
                f"## {k}\nTest decision {i + 1}\n" for i, k in enumerate(PLAN)
            )
            plan.write_text(template)
            self.assertEqual(initial_plan(work, work), initial_plan(work, work))
            plan.write_text(template + "revision")
            with self.assertRaisesRegex(ValueError, "Restore"):
                initial_plan(work, work)

    def test_design_matches_instructions(self):
        rows = {}
        for line in (PROJECT / "GOAL_DESIGN.md").read_text().splitlines():
            if line.startswith("| ") and "%" not in line:
                key, *columns = [part.strip() for part in line.strip("|").split("|")]
                if key not in {"Metric", "Retrieval length"}:
                    rows[key] = columns
        self.assertEqual(len(rows), 13)
        self.assertLessEqual(len((PROJECT / "GOAL.md").read_text()), 1200)
        for i in range(1, 6):
            folder = PROJECT / "workspace/phases" / f"phase{i}"
            checks = json.loads((folder / "targets.json").read_text())
            self.assertEqual(
                {k: v for m in checks.values() for k, v in m.items()},
                {k: float(v[i - 1]) for k, v in rows.items() if v[i - 1] != "—"},
            )
            for level, items in checks.items():
                source = folder / (
                    "GOAL.md" if level == "final" else f"level0{level}.md"
                )
                for k, v in items.items():
                    self.assertIn(
                        f"{k} ≥ {v}%" if level != "final" else f"{v}%",
                        source.read_text(),
                    )

    def test_cannot_silently_change_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("workspace", "session", "cache"):
                (root / name).mkdir()
            work = root / "session"
            cache = root / "cache"
            files = [
                "protocol.py",
                "prepare.py",
                "GOAL.md",
                "evaluate.py",
                "workspace/inference.py",
                "session/inference.py",
                "cache/a.jsonl",
            ]
            for name in files:
                (root / name).write_text("v1")
            (work / "protocol.json").write_text(manifest(root, cache))
            verify(root, work, cache)
            for name in files:
                (root / name).write_text("v2")
                with self.assertRaises(ValueError):
                    verify(root, work, cache)
                (root / name).write_text("v1")
