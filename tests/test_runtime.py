from contextlib import closing
import tempfile, unittest, sqlite3
from pathlib import Path
from unittest.mock import patch
from src import runtime as r


class RuntimeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name).resolve()
        env = patch.multiple(
            r, PROJECTS=base / "projects", DATA=base / "data", processes={}
        )
        env.start()
        self.addCleanup(env.stop)
        r.PROJECTS.mkdir()

    def test_create(self):
        req = dict(id="example", goal="Test", template="blank")
        r.create(req)
        self.assertEqual(len(r.projects()), 1)
        with self.assertRaises(ValueError):
            r.create(req)
        with self.assertRaises(ValueError):
            r.create(dict(req, id="../escape"))
        self.assertFalse(list(r.PROJECTS.rglob("*.db")))

    def test_snapshot(self):
        a, b = r.PROJECTS, r.DATA
        (a / "task.txt").write_text("v1")
        (a / "a.db").touch()
        r.copy_workspace(a, b)
        (a / "task.txt").write_text("v2")
        self.assertEqual((b / "task.txt").read_text(), "v1")
        self.assertFalse((b / "a.db").exists())
        (a / "outside").symlink_to(b)
        with self.assertRaises(ValueError):
            r.copy_workspace(a, b / "copy")

    def test_index(self):
        d = r.DATA / "sessions/test/abc"
        (d / "work").mkdir(parents=True)
        (d / "goal.md").write_text("task")
        (d / "work/events.jsonl").write_text(
            '{"v":1,"stage":"自选","metrics":{"x":2}}\n{"v":'
        )
        for _ in range(2):
            self.assertEqual(len(r.index()[0]["events"]), 1)
        with closing(sqlite3.connect(r.DATA / "hl_lab.db")) as db:
            self.assertEqual(
                db.execute("select count(*) from sessions").fetchone()[0], 1
            )

    def test_research_without_ui(self):
        r.create(dict(id="clean", goal="测量", template="blank"))
        import subprocess

        def fake(task, work, log):
            self.assertNotIn("events.jsonl", task)
            self.assertNotIn("metrics", task)
            self.assertNotIn("dashboard", task.lower())
            (log / "goal.md").write_text(task)
            (work / "notes.txt").write_text("结果")
            return subprocess.Popen([r.sys.executable, "-c", "pass"])

        with patch.object(r, "invoke", fake), patch.object(r.threading, "Thread"):
            sid = r.start("clean")["id"]
            r.watch(r.processes[sid][1], r.folder(sid))
            self.assertEqual(len(r.listing()), 1)
            self.assertEqual(r.listing()[0]["events"], [])
