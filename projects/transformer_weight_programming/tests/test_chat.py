"""Exercise the platform's WSGI bridge using a private, disposable view."""

import json
import os
import runpy
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from uuid import uuid4

from fixture import checkpoint

PROJECT = Path(__file__).resolve().parents[1]
BRIDGE = PROJECT.parents[1] / "src/playground_worker.py"
SERVER = PROJECT / "playground/server.py"
USER = [{"role": "user", "content": "Hello"}]


class ChatContract(unittest.TestCase):
    def setUp(self):
        view = tempfile.TemporaryDirectory()
        self.addCleanup(view.cleanup)
        self.root = Path(view.name)
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()
        (self.root / "submission").mkdir()
        self.model = self.root / "submission/model.py"

    def post(self, path, status=200, **payload):
        data = json.dumps(payload).encode()
        response = subprocess.run(
            [
                sys.executable,
                "-IB",
                str(BRIDGE),
                str(SERVER),
                "POST",
                path,
                "",
                "application/json",
                str(len(data)),
            ],
            cwd=self.root,
            input=data,
            capture_output=True,
            check=True,
            timeout=10,
        )
        headers, body = response.stdout.split(b"\r\n\r\n", 1)
        self.assertIn(f"Status: {status}".encode(), headers, body)
        return json.loads(body)

    def reply(self, messages):
        key = uuid4().hex
        self.post("/start", id=key, messages=messages)
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            response = self.post("/poll", id=key)
            if response.get("done"):
                return response
            time.sleep(0.05)
        self.post("/stop", id=key)
        self.fail("Generation timed out")

    def test_playground_matches_snapshot(self):
        inference = self.workspace / "inference.py"
        shutil.copy(PROJECT / "workspace/inference.py", inference)
        (self.workspace / "protocol.json").write_text('{"version":3}')
        checkpoint(self.model.parent)
        engine = runpy.run_path(str(inference))["Engine"](self.model.parent)
        self.assertFalse(self.post("/info")["legacy"])
        for messages in [
            USER,
            [{"role": "system", "content": "Context"}, *USER],
            [
                *USER,
                {"role": "assistant", "content": "OK"},
                {"role": "user", "content": "More"},
            ],
            USER,
        ]:
            reply = self.reply(messages)
            self.assertEqual(reply.get("text"), "".join(engine.chat(messages)), reply)
            self.assertEqual(reply["stats"]["parameters"], engine.counts["parameters"])
            self.assertEqual(reply["stats"]["context"], engine.counts["context"])
            self.assertGreater(reply["stats"]["tokens_per_second"], 0)

        # No model.py fallback, even if a checkpoint entry is missing.
        self.model.write_text("raise AssertionError()")
        self.assertIn("seven checkpoint files", self.reply(USER)["error"])
        self.model.with_name("model.safetensors").unlink()
        self.post("/start", 400, id=uuid4().hex, messages=USER)

    def test_legacy_is_explicit(self):
        self.model.write_text(
            "from pathlib import Path\n"
            "Path('imported').touch()\n"
            "def chat(messages):\n"
            "    yield 'legacy '\n"
            "    yield messages[-1]['content']\n"
        )
        self.assertTrue(self.post("/info")["legacy"])
        self.assertFalse(self.model.with_name("imported").exists())
        self.assertEqual(self.reply(USER)["text"], "legacy Hello")
        (self.workspace / "protocol.json").write_text("{}")
        self.post("/start", 400, id=uuid4().hex, messages=USER)
        (self.workspace / "protocol.json").write_text('{"version":2}')
        (self.workspace / "inference.py").write_text(
            "class Engine:\n"
            "    def __init__(self, model): self.chat = model.chat\n"
            "    counts = dict(parameters=1, context=2)\n"
            "    generated_tokens = 1\n"
        )
        self.assertTrue(self.post("/info")["legacy"])
        self.assertEqual(self.reply(USER)["text"], "legacy Hello")

    @unittest.skipUnless(os.name == "posix", "process groups require POSIX")
    def test_stop_cleans_up_model_helpers(self):
        helper = (
            "from pathlib import Path; import time; Path('started').touch(); "
            "time.sleep(1); Path('survived').touch()"
        )
        self.model.write_text(
            "import time, subprocess, sys\n"
            "def chat(messages):\n"
            f"    subprocess.Popen([sys.executable, '-c', {helper!r}])\n"
            "    time.sleep(10)\n"
        )
        key = uuid4().hex
        self.post("/start", id=key, messages=USER)
        for _ in range(100):
            if self.model.with_name("started").exists():
                break
            time.sleep(0.03)
        self.assertTrue(self.model.with_name("started").exists())
        self.post("/stop", id=key)
        time.sleep(1.1)
        self.assertFalse(self.model.with_name("survived").exists())

    def test_cancel_and_invalid_inputs(self):
        key = uuid4().hex
        self.post("/start", 400, id=key, messages=USER)
        self.model.write_text(
            "import time\ndef chat(messages):\n    time.sleep(15)\n    return 'late'\n"
        )
        self.post("/start", 400, id=key, messages=[*USER, *USER])
        self.post("/start", id=key, messages=USER)
        self.post("/stop", id=key)
        self.post("/poll", 400, id=key)
        for _ in range(50):
            if not (self.root / (".chat-" + key)).exists():
                break
            time.sleep(0.05)
        self.assertFalse((self.root / (".chat-" + key)).exists())
