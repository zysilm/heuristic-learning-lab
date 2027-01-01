import hashlib
import json
import shutil
import stat
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from src import runtime, session_pack


class SessionPack(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.root = Path(cache.name).resolve()
        self.session = self.root / "source/demo/sid"
        self.archive = self.root / "sessions/demo/sid.zip"
        self.data = self.root / "clone/data"
        self.dest = self.data / "sessions/demo/sid"
        self.files = {
            "goal.md": b"Original task",
            "initial/GOAL.md": b"Original task",
            "initial/project.toml": b'id="old_name"',
            "initial/workspace/model.npz": b"model",
            "work/model.npz": b"model",
            "work/freeze/nominal/file.npy": b"submission",
            "work/test.py": b"raise RuntimeError('never run')",
            "work/results/research.jsonl": b"large" * 150000,
            "turns/0001/goal.md": b"Round one",
            "turns/0001/agent.jsonl": b'{"type":"thread.started","thread_id":"old"}',
            "turns/0001/artifact.zip": b"frozen",
            "turns/0001/visualization/01 Example.mp4": b"video",
        }
        self.skipped = [
            "turns/0001/samples/demo.bin",
            "turns/0001/stderr.log",
            "work/large.npz",
            "work/data/run.npy",
            "work/__pycache__/test.pyc",
        ]
        for rel in [*self.files, *self.skipped]:
            path = self.session / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(self.files.get(rel, b"skip"))
        manifest = {
            k.removeprefix("initial/"): hashlib.sha256(v).hexdigest()
            for k, v in self.files.items()
            if k.startswith("initial/")
        }
        (self.session / "snapshot.json").write_text(json.dumps(manifest))
        self.meta = {
            "thread": "original",
            "language": "en",
            "archived": False,
            "updated": "today",
            "name": "demo",
            "turns": [
                {
                    "status": "achieved",
                    "pid": 42,
                    "artifact": {"count": 1},
                    "note": "continue",
                }
            ],
        }
        runtime.save(self.session, self.meta)

    def test_roundtrip(self):
        self.assertEqual(session_pack.pack(self.session, self.archive), self.archive)
        before = self.archive.read_bytes()
        (self.session / "goal.md").touch()
        session_pack.pack(self.session, self.archive)
        self.assertEqual(self.archive.read_bytes(), before)
        self.assertEqual(runtime.metadata(self.session), self.meta)
        self.assertEqual(session_pack.restore(self.archive, self.data), self.dest)
        for rel, expected in self.files.items():
            self.assertEqual((self.dest / rel).read_bytes(), expected)
        for rel in self.skipped:
            self.assertFalse((self.dest / rel).exists())
        meta = runtime.metadata(self.dest)
        self.assertIsNone(meta["thread"])
        self.assertNotIn("pid", meta["turns"][0])
        self.assertEqual(meta["turns"][0]["note"], "continue")
        with patch.object(runtime, "DATA", self.data):
            self.assertEqual(runtime.folder("sid"), self.dest)
            self.assertEqual(runtime.index()[0]["project"], "demo")
        (self.dest / "goal.md").write_bytes(b"edited")
        self.assertIsNone(session_pack.restore(self.archive, self.data))
        self.assertEqual((self.dest / "goal.md").read_bytes(), b"edited")
        other = self.root / "sessions/other/sid.zip"
        other.parent.mkdir()
        shutil.copyfile(self.archive, other)
        self.assertIsNone(session_pack.restore(other, self.data))
        self.assertFalse((self.data / "sessions/other/sid").exists())

    def test_no_partial_exports(self):
        session_pack.pack(self.session, self.archive)
        before = self.archive.read_bytes()
        for status in ("running", "pausing"):
            self.meta["turns"][0]["status"] = status
            runtime.save(self.session, self.meta)
            with self.assertRaises(ValueError):
                session_pack.pack(self.session, self.archive)
        self.meta["turns"][0]["status"] = "completed"
        runtime.save(self.session, self.meta)
        (self.session / "initial/workspace/model.npz").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "snapshot"):
            session_pack.pack(self.session, self.archive)
        self.assertEqual(self.archive.read_bytes(), before)

    def test_unsafe_archives_leave_no_partial_session(self):
        linked = zipfile.ZipInfo("work/symlink")
        linked.external_attr = (stat.S_IFLNK | 0o777) << 16
        # On Windows ZipInfo normalizes backslashes in its constructor.
        # Write the literal malformed member name on every platform.
        backslash = zipfile.ZipInfo("work/a/b")
        backslash.filename = "work/a\\b"
        for unsafe in (
            "../escape",
            "/absolute",
            "work/../escape",
            "work/a:b",
            "work/CON",
            backslash,
            "work/a//b",
            linked,
            "initial/new_asset",
            "work/test.py/nested",
        ):
            with self.subTest(path=unsafe):
                session_pack.pack(self.session, self.archive)
                with zipfile.ZipFile(self.archive, "a") as z:
                    z.writestr(unsafe, "bad")
                with self.assertRaises(ValueError):
                    session_pack.restore(self.archive, self.data)
                self.assertFalse(self.dest.exists())
                self.assertEqual(list(self.data.iterdir()), [])
        session_pack.pack(self.session, self.archive)
        with patch.object(session_pack, "_LIMIT", 100), self.assertRaises(ValueError):
            session_pack.restore(self.archive, self.data)
        self.assertFalse(self.dest.exists())

    def test_unsafe_links(self):
        session_pack.pack(self.session, self.archive)
        self.data.mkdir(parents=True)
        try:
            (self.data / "sessions").symlink_to(self.root, target_is_directory=True)
            (self.session / "work/reference").symlink_to(self.session / "goal.md")
        except OSError:
            self.skipTest("symlinks unavailable")
        with self.assertRaises(ValueError):
            session_pack.restore(self.archive, self.data)
        with self.assertRaises(ValueError):
            session_pack.pack(self.session, self.archive)
        self.assertFalse((self.root / "demo").exists())
