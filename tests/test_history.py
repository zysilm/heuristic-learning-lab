import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import history, runtime


def event(kind="agent_message", **fields):
    item = dict(type=kind, **fields)
    return json.dumps(dict(type="item.completed", item=item), ensure_ascii=False) + "\n"


class History(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        root = Path(cache.name).resolve()
        patched = patch.object(runtime, "DATA", root)
        patched.start()
        self.addCleanup(patched.stop)
        session = root / "sessions/demo/example"
        self.path = runtime.turn_dir(session, 1) / "agent.jsonl"
        self.path.parent.mkdir(parents=True)
        (session / "session.json").write_text('{"turns":[{}]}')

    def test_paginate_both_directions_preserving_full_text(self):
        output = "x" * (1024**2 - 4096)
        message = "说明" * 1500
        self.path.write_text(
            event(text=message)
            + event("reasoning", text="ignore")
            + '{"type":"item.started"}\n'
            + "".join(event(text=str(n)) for n in range(2, 50))
            + event(
                "command_execution",
                command="a" * 600,
                aggregated_output=output,
                exit_code=7,
            ),
            encoding="utf-8",
        )
        newest = history.page("example", 1, 0)
        self.assertEqual(newest["total"], 50)
        self.assertEqual(newest["pages"], 3)
        self.assertEqual(
            newest["activity"][0],
            dict(number=50, command="a" * 600, output=output, exit=7),
        )
        self.assertEqual(
            history.page("example", 1, 2)["activity"][-1],
            dict(number=1, message=message),
        )
        numbers = [
            entry["number"]
            for i in range(3)
            for entry in history.page("example", 1, i, "oldest")["activity"]
        ]
        self.assertEqual(numbers, list(range(1, 51)))
        # The stream continues to use the original lightweight summary.
        self.assertEqual(
            len(runtime.history("example", 1)["activity"][-1]["output"]), 1200
        )

    def test_empty_log_and_partial_append(self):
        self.assertEqual(history.page("example", 1, 0)["total"], 0)
        record = event(text="next")
        self.path.write_text(event(text="first") + record[:12])
        self.assertEqual(history.page("example", 1, 0)["total"], 1)
        with self.path.open("a") as out:
            out.write(record[12:])
        self.assertEqual(history.page("example", 1, 0)["total"], 2)

    def test_invalid_requests(self):
        for args in ((1, -1), (2, 0), (1, 1), (1, 0, "wrong")):
            with self.subTest(args=args), self.assertRaises(ValueError):
                history.page("example", *args)
