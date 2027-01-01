import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from src import media, runtime


class ProjectVideos(unittest.TestCase):
    def setUp(self):
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        root = Path(cache.name).resolve()
        env = patch.multiple(runtime, PROJECTS=root / "projects", DATA=root / "data")
        env.start()
        self.addCleanup(env.stop)
        self.session = runtime.DATA / "sessions/traffic/test"
        self.work = self.session / "work"
        self.work.mkdir(parents=True)
        self.turn = self.session / "turns/0001"
        self.turn.mkdir(parents=True)

    def test_generic_project(self):
        self.assertIsNone(media.renderer("traffic"))
        viz = runtime.PROJECTS / "traffic/visualization"
        viz.mkdir(parents=True)
        (viz / "render.py").write_text(
            "import sys, pathlib\nw,o=map(pathlib.Path,sys.argv[1:])\n(o/'道路.mp4').write_bytes((w/'input').read_bytes())\n"
        )
        (self.work / "input").write_bytes(b"fixture")
        self.assertEqual(
            media.render_once(media.renderer("traffic"), self.work, self.turn), 0
        )
        items = media.listing(self.session)
        self.assertEqual(items[0]["name"], "道路")
        self.assertNotIn("path", items[0])
        with media.open_video(self.session, items[0]["id"]) as f:
            self.assertEqual(f.read(), b"fixture")
        self.assertEqual([p.name for p in self.work.iterdir()], ["input"])

    def test_discovery(self):
        for turn in ("0001", "0002"):
            folder = self.session / "turns" / turn / "visualization"
            folder.mkdir(parents=True)
            for name in ("02 Full.mp4", "01 Clip.mp4", "foo.txt", ".draft.mp4"):
                (folder / name).write_bytes(b"test")
            (folder / "link.mp4").symlink_to(folder / "foo.txt")
            (folder / "pending.mp4").touch()
        rows = media.listing(self.session)
        self.assertEqual([r["turn"] for r in rows], [2, 2, 1, 1])
        self.assertEqual(rows[0]["name"], "01 Clip")
        with self.assertRaises(FileNotFoundError):
            media.open_video(self.session, "../input")
