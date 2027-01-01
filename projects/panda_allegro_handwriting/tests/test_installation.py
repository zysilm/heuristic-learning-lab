"""Installation, isolation and protocol checks using neutral inputs only."""
import hashlib
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch


PROJECT = Path(__file__).resolve().parents[1]
WORK = PROJECT / "workspace"
INSTALLER = runpy.run_path(str(PROJECT / "prepare.py"))


class Installation(unittest.TestCase):
    def test_manifest(self):
        meta = tomllib.loads((PROJECT / "project.toml").read_text(encoding="utf-8"))
        self.assertEqual(meta["id"], PROJECT.name)
        self.assertEqual(meta["visualization"], "required")
        self.assertEqual(meta["playground"], "required")
        self.assertEqual(
            {p for p in meta["required_files"] if p.startswith("robot/assets/")},
            {"robot/assets/" + name for name in INSTALLER["MESHES"]},
        )
        for name in meta["required_files"]:
            self.assertTrue((WORK / name).is_file(), name)
        for name, digest in INSTALLER["MESHES"].items():
            file = WORK / "robot/assets" / name
            self.assertEqual(hashlib.sha256(file.read_bytes()).hexdigest(), digest)
        with patch("subprocess.run", side_effect=AssertionError("unexpected download")):
            INSTALLER["prepare"](WORK)

    def test_corrupt_mesh_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = Path(tmp) / "workspace"
            file = workspace / "robot/assets" / next(iter(INSTALLER["MESHES"]))
            file.parent.mkdir(parents=True)
            file.write_bytes(b"bad")
            with patch("subprocess.run", side_effect=AssertionError("unexpected download")):
                with self.assertRaises(ValueError):
                    INSTALLER["prepare"](workspace)
            self.assertEqual(file.read_bytes(), b"bad")

    def test_isolated_research_workspace(self):
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "workspace"
            shutil.copytree(WORK, copy, ignore=shutil.ignore_patterns("__pycache__", ".hl-preview"))
            for name in ("hanzi_medians.json", "strokes.py", "policy.py", "judge.py"):
                self.assertFalse(list(copy.rglob(name)))
            self.assertFalse((copy / "freeze").exists())
            subprocess.run(
                [sys.executable, "-IB", "-c", """
import sys
sys.path.insert(0, '.')
from runner import run
submission = b'''
def reset(target):
    assert target.shape == (300, 400)
def act(obs):
    assert len(obs["q"]) == len(obs["dq"]) == 23
    assert "torque" not in obs and "seed" not in obs
    if obs["tick"] < 5:
        return [0.] * 23
'''
result = run(submission, 91)
assert not result['success'] and result['reason'] == 'no_pickup', result
assert set(result['components']) == {'image', 'grip', 'pressure', 'motion'}
"""],
                cwd=copy, timeout=30, check=True,
            )
