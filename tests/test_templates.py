"""Template copies and installation must work without any bundled project."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src import prepare, runtime


class TemplateTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name)
        projects = base / "projects"
        self.enterContext(
            patch.multiple(runtime, PROJECTS=projects, DATA=base / "data")
        )
        self.enterContext(patch.multiple(prepare, PROJECTS=projects, ROOT=base))
        (base / "pyproject.toml").write_text('[tool.hl-lab]\nauto_prepare = ["demo"]')
        self.assertEqual(runtime.projects(), [])
        prepare.prepare()
        runtime.create(dict(id="demo", goal="Source"))
        self.p = projects / "demo"
        with (self.p / "project.toml").open("a") as out:
            out.write('copyable = true\nrequired_files = ["model"]\n')
        (self.p / "prepare.py").write_text(
            'from pathlib import Path\nPath("workspace/model").touch()'
        )
        (self.p / "visualization").mkdir()
        (self.p / "visualization/render.py").write_text("pass")
        (self.p / "secret").touch()

    def test_copy(self):
        for template in ("copy:demo", "demo"):
            name = "target" if ":" in template else "old"
            request = dict(id=name, template=template, goal="New goal")
            if name == "target":
                with self.assertRaisesRegex(ValueError, "setup demo"):
                    runtime.create(request)
                prepare.prepare()
            meta = runtime.create(request)
            self.assertTrue(meta["renderer"])
            self.assertFalse(meta["copyable"])
            self.assertNotIn("icon", meta)
            self.assertEqual(meta["goal"], "New goal\n")
            target = self.p.parent / name
            self.assertFalse((target / "secret").exists())
            (target / "workspace/model").unlink()
            with self.assertRaisesRegex(ValueError, "Missing workspace"):
                runtime.start(name)
            prepare.prepare()
            self.assertFalse((target / "workspace/model").exists())
            prepare.prepare(name)
            runtime.check_assets(target, meta)

    def test_invalid_source(self):
        for template in ("copy:../demo", "copy:demo\n"):
            with self.assertRaises(ValueError):
                runtime.create(dict(id="bad", template=template, goal="Test"))
        (self.p / "workspace/model").symlink_to(self.p / "secret")
        with self.assertRaises(ValueError):
            runtime.create(dict(id="bad", template="copy:demo", goal="Test"))
        with self.assertRaises(ValueError):
            runtime.required_files(dict(required_files=["../secret"]))

    def test_restore_older_copy(self):
        target = self.p.parent / "a"
        (target / "workspace").mkdir(parents=True)
        (target / "project.toml").write_text('template = "demo"')
        (target / "GOAL.md").write_text("Legacy goal")
        prepare.prepare()
        self.assertTrue((target / "workspace/model").is_file())
        self.assertFalse((target / "secret").exists())
