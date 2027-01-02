import itertools
import json
import stat
import tempfile
import threading
import unittest
import zipfile
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import MagicMock, patch

from src import playgrounds
from src import runtime as lab
from src.server import Handler


class Interfaces(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        root = Path(cache.name).resolve()
        env = patch.multiple(lab, PROJECTS=root / "projects", DATA=root / "data")
        env.start()
        self.addCleanup(env.stop)
        lab.PROJECTS.mkdir()
        self.addCleanup(playgrounds.shutdown)

    def test_combinations(self):
        modes = ("required", "off")
        for viz, web in itertools.product(modes, repeat=2):
            project = f"example-{viz}-{web}"
            with self.subTest(viz=viz, web=web):

                def generate(task, draft, job, viz=viz, web=web):
                    self.assertIn(
                        f"visualization={viz}, playground={web}.",
                        task,
                    )
                    self.assertIn("A CLI, video or seed-only replay", task)
                    self.assertIn("playground/index.html", task)
                    self.assertIn("playground/server.py", task)
                    self.assertNotIn("playground port", task)
                    (draft / "workspace/TASK.md").write_text("test")
                    (draft / "README.md").write_text("test")
                    for name, mode in (("visualization", viz), ("playground", web)):
                        if mode == "required":
                            for file in lab.INTERFACES[name]:
                                path = draft / file
                                path.parent.mkdir(exist_ok=True)
                                path.write_text("test")
                    return MagicMock(wait=MagicMock(return_value=0))

                with patch.object(lab, "invoke", side_effect=generate):
                    result = lab.create(
                        {
                            "id": project,
                            "template": "codex",
                            "goal": "demo",
                            "visualization": viz,
                            "playground": web,
                        }
                    )
                self.assertEqual(result["renderer"], viz == "required")
                self.assertEqual(result["playground"], web == "required")
                self.assertEqual(result["goal"], "demo\n")

    def test_requirements(self):
        for feature, entries in lab.INTERFACES.items():
            root = lab.PROJECTS
            with self.assertRaises(ValueError):
                lab.validate_interfaces(root, {feature: "required"})
            for file in entries:
                (root / file).parent.mkdir(exist_ok=True)
                (root / file).write_text("  ")
            for mode in ("required", "off"):
                with self.assertRaises(ValueError):
                    lab.validate_interfaces(root, {feature: mode})
        for feature in lab.INTERFACES:
            with self.assertRaisesRegex(ValueError, "Invalid interface preference"):
                lab.create({"id": "demo", "template": "codex", "goal": "demo", feature: "auto"})

    def fixture(self):
        lab.create({"id": "example", "goal": "demo"})
        self.entry = lab.PROJECTS / "example/playground"
        self.entry.mkdir()
        (self.entry / "index.html").write_text("hello")
        for sid in ("a", "b"):
            session = lab.DATA / "sessions/example" / sid
            workspace = session / "initial/workspace"
            workspace.mkdir(parents=True)
            (workspace / "value").write_text(sid)
            lab.save(session, {"turns": [{"status": "completed"}] * 2})
            for n in (1, 2):
                turn = lab.turn_dir(session, n)
                turn.mkdir(parents=True)
                with zipfile.ZipFile(turn / "artifact.zip", "w") as z:
                    z.writestr("dir/input", sid + str(n))

    def test_playground_file_exemption(self):
        self.fixture()
        config = self.entry.parent / "project.toml"
        with patch.object(playgrounds, "_LIMIT", 1):
            with self.assertRaises(ValueError):
                playgrounds.launch("a", "1")
            with config.open("a") as out:
                out.write('\nplayground_unlimited_file = "dir/input"\n')
            playgrounds.close(playgrounds.launch("a", "1")["token"])
            archive = lab.turn_dir(lab.folder("a"), 1) / "artifact.zip"
            for name, mode in (("other", zipfile.ZIP_STORED), ("dir/input", zipfile.ZIP_DEFLATED)):
                with zipfile.ZipFile(archive, "w", compression=mode) as z:
                    z.writestr(name, "large")
                with self.assertRaises(ValueError):
                    playgrounds.launch("a", "1")

    def test_isolated_rounds(self):
        self.fixture()
        self.assertEqual(playgrounds.choices("a"), ["2", "1"])
        with self.assertRaises(ValueError):
            playgrounds.launch("a", "3")
        one = playgrounds.launch("a", "1")["token"]
        two = playgrounds.launch("b", "2")["token"]
        req = playgrounds.request
        self.assertEqual(req(one, "GET", "")[2], b"hello")
        self.assertEqual(req(one, "GET", "workspace/value")[2], b"a")
        self.assertEqual(req(two, "GET", "submission/dir/input")[2], b"b2")
        with self.assertRaises(ValueError):
            req(one, "GET", "%2e%2e/session.json")
        with self.assertRaises(FileNotFoundError):
            req(one, "GET", "scene")
        (self.entry / "server.py").write_text(
            "from pathlib import Path\n"
            "def application(env, start_response):\n"
            "    start_response('200 OK', [('Content-Type','text/plain')])\n"
            "    Path('workspace/value').unlink()\n"
            "    return [env['PATH_INFO'].encode(), env['wsgi.input'].read(), Path('submission/dir/input').read_bytes()]\n"
        )
        with self.assertRaises(FileNotFoundError):
            req(one, "GET", "server.py")
        self.assertEqual(
            req(one, "POST", "trial", body=b"!"), (200, "text/plain", b"/trial!a1")
        )
        self.assertEqual((lab.folder("a") / "initial/workspace/value").read_text(), "a")
        playgrounds.close(one)
        with self.assertRaises(FileNotFoundError):
            req(one, "GET", "")
        self.assertEqual(req(two, "GET", "workspace/value")[2], b"b")

    def test_only_completed_submissions(self):
        self.fixture()
        d = lab.folder("b")
        for state in ("running", "pausing", "paused", "failed", "blocked", "interrupted"):
            lab.save(d, {"turns": [{"status": "achieved"}, {"status": state}]})
            self.assertEqual(playgrounds.choices("b"), ["1"])
            with self.assertRaises(ValueError):
                playgrounds.launch("b", "2")
        (lab.turn_dir(d, 1) / "artifact.zip").unlink()
        backup = d / "work/freeze/nominal"
        backup.mkdir(parents=True)
        (backup / "file").write_text("unfinished")
        self.assertEqual(playgrounds.choices("b"), [])
        for choice in ("current", "preview", "1"):
            with self.assertRaises(ValueError):
                playgrounds.launch("b", choice)

    def test_unsafe_inputs(self):
        self.fixture()
        d = lab.folder("a")
        archive = lab.turn_dir(d, 1) / "artifact.zip"
        link = zipfile.ZipInfo("link")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for item in ["../escape", "/absolute", r"..\escape", "nested/../escape", link]:
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr(item, "target")
            with self.assertRaises(ValueError):
                playgrounds.launch("a", "1")
        (d / "initial/workspace/link").symlink_to(d)
        with self.assertRaises(ValueError):
            playgrounds.launch("a", "2")
        self.assertFalse(any((lab.DATA / "playgrounds").iterdir()))

    def test_http_isolation(self):
        self.fixture()
        http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(http.server_close)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        self.addCleanup(http.shutdown)
        conn = HTTPConnection("127.0.0.1", http.server_port)
        self.addCleanup(conn.close)
        body = {"id": "a", "turn": "2"}
        headers = {
            "Origin": f"http://127.0.0.1:{http.server_port}",
            "X-HL-Action": "project",
        }
        conn.request("POST", "/api/playground", json.dumps(body), headers)
        self.assertEqual(conn.getresponse().status, 400)
        body["trust"] = "confirmed"
        conn.request("POST", "/api/playground", json.dumps(body), headers)
        token = json.load(conn.getresponse())["token"]
        conn.request("GET", f"/playground/{token}/")
        page = conn.getresponse()
        self.assertEqual(page.read(), b"hello")
        self.assertEqual(page.getheader("Access-Control-Allow-Origin"), "null")
        csp = page.getheader("Content-Security-Policy")
        self.assertIn("sandbox allow-scripts;", csp)
        self.assertIn(f"/playground/{token}/", csp)
        headers["Origin"] = "null"
        conn.request(
            "POST", "/api/playground/close", json.dumps({"token": token}), headers
        )
        self.assertEqual(conn.getresponse().status, 403)
