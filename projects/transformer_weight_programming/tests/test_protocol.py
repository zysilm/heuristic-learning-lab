"""Contract checks for the operator and research copies of the project."""

import json
import tempfile
import unittest
from pathlib import Path

from corpus import location, verified
from protocol import PLAN, initial_plan, manifest, verify

PROJECT = Path(__file__).resolve().parents[1]


class ProtocolTests(unittest.TestCase):
    def test_authorized_corpus(self):
        self.assertTrue(verified(location(PROJECT)))
        with tempfile.TemporaryDirectory() as tmp:
            corrupt = Path(tmp) / "train.txt.gz"
            corrupt.write_bytes(b"corrupt")
            self.assertFalse(verified(corrupt))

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
                checks, {k: float(v[i - 1]) for k, v in rows.items() if v[i - 1] != "—"}
            )
            instructions = (folder / "GOAL.md").read_text()
            for name, value in checks.items():
                self.assertIn(f"{name} ≥ {value}%", instructions)
            self.assertFalse(list(folder.glob("level*")))
            self.assertIn(f"--phase {i} --all", instructions)

    def test_cannot_silently_change_rules(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "projects" / "example"
            root.mkdir(parents=True)
            corpus = location(root)
            for name in ("workspace", "session", "cache"):
                (root / name).mkdir()
            work = root / "session"
            corpus.write_text("text")
            (work / corpus.name).write_text("text")
            cache = root / "cache"
            files = [
                "corpus.py",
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
            corpus.write_text("altered")
            with self.assertRaises(ValueError):
                verify(root, work, cache)
            corpus.write_text("text")
            (work / corpus.name).write_text("altered")
            with self.assertRaisesRegex(ValueError, "Research input changed"):
                verify(root, work, cache)
            (work / corpus.name).write_text("text")
            for name in files:
                (root / name).write_text("v2")
                with self.assertRaises(ValueError):
                    verify(root, work, cache)
                (root / name).write_text("v1")
