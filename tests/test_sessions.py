import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

from src import runtime as lab


class Sessions(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.root = Path(cache.name).resolve()
        patched = patch.multiple(
            lab,
            DATA=self.root / "data",
            PROJECTS=self.root / "projects",
            processes={},
        )
        patched.start()
        self.addCleanup(patched.stop)
        lab.PROJECTS.mkdir()
        lab.create(dict(id="test", goal="目标", template="blank"))

    def test_persistent_session(self):
        tid = "00000000-0000-4000-8000-000000000001"
        p = MagicMock(pid=4321)
        p.poll.return_value = None
        p.wait.return_value = 0
        with (
            patch.object(lab.subprocess, "Popen", return_value=p) as spawn,
            patch.object(lab.threading, "Thread"),
            patch.object(lab, "stop_group") as kill,
        ):
            sid = lab.start("test", "抓笔")["id"]
            d = lab.folder(sid)
            cmd = spawn.call_args.args[0]
            self.assertTrue(cmd[-1].startswith("【HL Lab 第 1 轮】"))
            self.assertNotIn("HL Lab 第", (d / "goal.md").read_text())
            self.assertNotIn("--ephemeral", cmd)
            self.assertNotIn("分钟", cmd[-1])
            (d / "work" / "progress").write_text("1")
            log = lab.turn_dir(d, 1) / "agent.jsonl"
            log.write_text(json.dumps(dict(type="thread.started", thread_id=tid)))
            with self.assertRaises(ValueError):
                lab.stop("wrong")
            kill.assert_not_called()
            lab.stop(sid)
            lab.watch(p, d)
            p.wait.assert_called_once_with()
            self.assertEqual(lab.summary(d)["status"], "paused")
            lab.edit(sid, name="继续", archived=True)
            with self.assertRaises(ValueError):
                lab.resume(sid)
            lab.edit(sid, archived=False)
            lab.resume(sid, "继续测试")
            cmd = spawn.call_args.args[0]
            self.assertEqual(cmd[-3:-1], ["resume", tid])
            self.assertEqual(spawn.call_args.kwargs["cwd"], d / "work")
            self.assertTrue(cmd[-1].startswith("【HL Lab 第 2 轮】"))
            self.assertNotIn("旧轮次对照", cmd[-1])
            self.assertIn("继续测试", cmd[-1])
            lab.watch(p, d)
            self.assertEqual(len(lab.summary(d)["turns"]), 2)
            self.assertTrue(log.exists())
            self.assertEqual((d / "work" / "progress").read_text(), "1")
            other = lab.folder(lab.start("test")["id"])
            self.assertFalse((other / "work" / "progress").exists())
            lab.watch(p, other)

    def test_goal_selection_and_completion(self):
        p = MagicMock(pid=4321)
        p.wait.return_value = 0
        models = {"models": [{"id": "demo", "efforts": ["low", "max"]}]}
        with (
            patch.object(lab, "models", return_value=models),
            patch.object(lab.subprocess, "Popen", return_value=p) as spawn,
            patch.object(lab.threading, "Thread"),
        ):
            with self.assertRaises(ValueError):
                lab.start("test", model="demo", effort="unavailable")
            spawn.assert_not_called()
            sid = lab.start("test", model="demo", effort="max")["id"]
            d = lab.folder(sid)
            cmd = spawn.call_args.args[0]
            self.assertEqual(cmd[-4:-1], ["--model", "demo", "max"])
            self.assertIn("目标", cmd[-1])
            tid = "00000000-0000-4000-8000-000000000001"
            log = d / "turns/0001/agent.jsonl"

            def event(kind, **fields):
                with log.open("a") as f:
                    print(json.dumps(dict(type=kind, **fields)), file=f)

            event("thread.started", model="demo", effort="max", thread_id=tid)
            event("turn.completed", number=1, status="completed")
            event("turn.started", number=2)
            self.assertEqual(lab.summary(d)["status"], "running")
            self.assertEqual(lab.summary(d)["turns"][0]["steps"], 2)
            event("goal.ended", turns=2, status="blocked")
            lab.watch(p, d)
            self.assertEqual(lab.summary(d)["status"], "blocked")
            lab.resume(sid, model="demo", effort="low")
            self.assertEqual(
                spawn.call_args.args[0][-6:-1],
                ["--model", "demo", "low", "resume", tid],
            )
            log = d / "turns/0002/agent.jsonl"
            event("thread.started", model="demo", effort="low", thread_id=tid)
            event("goal.ended", turns=1, status="complete")
            lab.watch(p, d)
            self.assertEqual(lab.summary(d)["status"], "achieved")
            self.assertEqual(
                [x["effort"] for x in lab.metadata(d)["turns"]], ["max", "low"]
            )

    def test_ui_goal_lengths_match_prompts(self):
        lengths = json.loads((lab.ROOT / "src/ui/goalLengths.json").read_text())
        self.assertEqual(lengths["limit"], lab.GOAL_LIMIT)
        for language in ("zh", "en"):
            for mode in ("compact", "free", "resume"):
                meta = dict(language=language, artifact=mode, goal="")
                task = (
                    lab.resume_goal("", meta) if mode == "resume"
                    else lab.initial_goal(meta)
                )
                counts = lab.goal_lengths(self.root, [], task, language == "en")
                self.assertEqual(counts["base"], lengths[language][mode])
                self.assertEqual(counts["withNote"] - counts["base"], lengths[language]["note"])

    def test_english_session_prompts(self):
        config = lab.PROJECTS / "test/project.toml"
        with config.open("a") as out:
            out.write('\nlanguage = "en"\n')
        (lab.PROJECTS / "test/GOAL.md").write_text("Run the experiment.")
        with (
            patch.object(
                lab.subprocess, "Popen", return_value=MagicMock(pid=4321)
            ) as spawn,
            patch.object(lab.threading, "Thread"),
        ):
            sid = lab.start("test", note="First note")["id"]
            d = lab.folder(sid)
            first = spawn.call_args.args[0][-1]
            self.assertEqual(spawn.call_args.kwargs["env"]["HL_LANGUAGE"], "en")
            initial = lab.read_project(lab.PROJECTS / "test")["goalLengths"]
            self.assertEqual(initial["withNote"] + len("First note"), len(first))
            self.assertIn("First note", first)
            self.assertNotIn("First note", (d / "goal.md").read_text())
            self.assertNotRegex(first, r"[\u4e00-\u9fff]")
            m = lab.metadata(d)
            self.assertTrue(m["name"].startswith("Research "))
            m["thread"] = "00000000-0000-4000-8000-000000000001"
            m["turns"][0]["status"] = "paused"
            lab.save(d, m)
            lab.processes.clear()
            resumed = lab.summary(d)["goalLengths"]
            lab.resume(sid, "Second note")
            second = spawn.call_args.args[0][-1]
            self.assertTrue(second.startswith("[HL Lab Round 2]"))
            self.assertEqual(resumed["withNote"] + len("Second note"), len(second))
            self.assertIn("Second note", second)
            self.assertNotIn("First note", second)
            self.assertNotRegex(second, r"[\u4e00-\u9fff]")

    def test_round_artifacts(self):
        from src import artifacts

        d = lab.DATA / "sessions/test/example"
        work = d / "work/freeze/nominal"
        (work / "nested").mkdir(parents=True)
        (work / "nested/blob").write_bytes(b"\0a")
        (work / "agent.rs").write_text("one")
        m = dict(thread=None, turns=[])
        for n in (1, 2):
            lab.turn_dir(d, n).mkdir(parents=True)
            m["turns"].append(dict(status="running"))
            lab.save(d, m)
            lab.finish(d, "completed")
            m = lab.metadata(d)
            (work / "agent.rs").write_text("two")
        self.assertEqual(m["turns"][0]["artifact"], dict(count=2, size=5))
        for n, text in enumerate(["one", "two"], 1):
            archive = artifacts.archive_path("example", n)
            self.assertEqual(artifacts.preview(archive, 0)["text"], text)
            self.assertIsNone(artifacts.preview(archive, 1)["text"])
        (work / "unsafe").symlink_to(self.root)
        with self.assertRaises(ValueError):
            artifacts.snapshot(d / "work", d)

    def test_creation_modes(self):
        def generate(task, draft, job):
            self.assertIn("Autonomous mode", task)
            self.assertIn("Artifact preference: free", task)
            self.assertIn("visualization=required, playground=required.", task)
            for entries in lab.INTERFACES.values():
                for entry in entries:
                    (draft / entry).parent.mkdir(exist_ok=True)
                    (draft / entry).write_text("test")
            (draft / "workspace/TASK.md").write_text("test")
            (draft / "README.md").write_text("test")
            return MagicMock(wait=MagicMock(return_value=0))

        with patch.object(lab, "invoke", side_effect=generate):
            project = lab.create(
                dict(id="new", goal="demo", template="codex", artifact="free")
            )
        self.assertEqual(project["artifact"], "free")
        self.assertEqual(lab.read_project(lab.PROJECTS / "test")["artifact"], "compact")
