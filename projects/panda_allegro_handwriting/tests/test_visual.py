"""Small neutral replay and standalone Playground checks. No learned controls."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

PROJECT = Path(__file__).resolve().parents[1]
WORK = PROJECT / "workspace"
sys.path[:0] = [str(WORK), str(PROJECT / "visualization")]
import arena
import metrics
import preview
import render


def motion(seed, steps=32):
    world = arena.World(seed)
    action = world.home.copy()
    action[6] += 0.01
    for _ in range(steps):
        world.step(action)
    return world


class Capture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.out = self.work / "turn" / "visualization"
        self.live = self.work / ".hl-preview"
        redirect = patch.object(preview, "__file__", str(self.work / "preview.py"))
        redirect.start()
        self.addCleanup(redirect.stop)

    def test_progressive_ink_matches_scoring(self):
        points = np.array(
            [
                [0.0123, 0.1503, 3, 0.002],
                [0.0143, 0.1523, 3, 0.004],
                [0.0173, 0.1523, 2, 0.024],
                [0.0203, 0.1563, 1, 0.080],
                [0.0303, 0.1563, 2, 0.082],
            ],
            dtype=np.float32,
        )
        layer = Image.new("L", (400, 300))
        for start, end in [(0, 1), (1, 3), (3, 5)]:
            render.draw_ink(ImageDraw.Draw(layer), points, start, end)
            expected = metrics.ink_mask(points[:end].tolist())
            np.testing.assert_array_equal(np.asarray(layer) > 0, expected)

    def test_encoded_ink_preserves_pixel_boundaries(self):
        trace = preview.Trace()
        trace.record(arena.World())
        trace.ink = [[-0.2, 0.35, 1, 0]]
        _, ink, _ = render.decode(trace.encode())
        layer = Image.new("L", (400, 300))
        render.draw_ink(ImageDraw.Draw(layer), ink, 0, 1)
        np.testing.assert_array_equal(np.asarray(layer) > 0, metrics.ink_mask(trace.ink))

    def test_release_breaks_stroke(self):
        points = np.array([[.0005, .2005, 1, 59.970], [.0045, .2005, 1, 59.974]], dtype="<f4")
        layer = Image.new("L", (400, 300))
        render.draw_ink(ImageDraw.Draw(layer), points, 0, 2)
        self.assertEqual(np.count_nonzero(np.asarray(layer)), 2)

    def test_idle_parallel_and_disabled(self):
        baseline = motion(1)
        self.assertFalse(baseline.preview.enabled)
        self.live.mkdir()
        idle = arena.World()
        for _ in range(25):
            idle.step(idle.home)
        idle.finish()
        self.assertFalse(list(self.live.iterdir()))
        with ThreadPoolExecutor(2) as pool:
            worlds = list(pool.map(motion, [1, 2]))
        self.assertEqual(worlds[0].observe(), baseline.observe())
        trace = (self.live / "progress.bin").read_bytes()
        rows, _, _ = render.decode(trace)
        self.assertEqual(rows[-1, 0], 0.25)
        self.assertEqual(rows.shape[1], 31)
        self.assertEqual(trace[:4], b"HLW2")
        self.assertRaises(ValueError, render.decode, b"HLW1" + trace[4:])
        self.assertRaises(ValueError, render.decode, trace[:16] + b"\0" * len(trace[16:]))
        self.assertFalse(np.array_equal(rows[0, 1:], rows[-1, 1:]))
        self.assertRaises(ValueError, render.decode, trace[:-1])
        self.assertRaises(ValueError, render.decode, b"bad")

    def test_manual_not_published_over_live_and_failure_is_passive(self):
        world = arena.World(record=True)
        for _ in range(5):
            world.step(world.home)
        world.preview.save(self.work / "replay.bin")
        rows, _, _ = render.decode((self.work / "replay.bin").read_bytes())
        self.assertAlmostEqual(rows[-1, 0], 0.05)
        self.live.mkdir()
        with patch.object(render, "video") as encode:
            render.render(self.work, self.out)
            encode.assert_not_called()
        with patch.object(preview, "_publish", side_effect=OSError):
            failed = motion(7)
        shutil.rmtree(self.live)
        self.assertEqual(failed.observe(), motion(7).observe())

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
    def test_automatic_video_archival_and_cache(self):
        self.live.mkdir()
        world = motion(42)
        render.render(self.work, self.out)
        progress = self.out / "03 In progress.mp4"
        self.assertIn(b"ftyp", progress.read_bytes()[:20])
        world.finish()
        self.live.rename(self.out.parent / "samples")
        render.render(self.work, self.out)
        self.assertFalse(progress.exists())
        final = self.out / "02 Attempt.mp4"
        original = final.stat().st_mtime_ns
        with patch.object(render, "video") as encode:
            render.render(self.work, self.out)
            (self.out.parent / "samples" / "failure.bin").write_bytes(b"partial")
            render.render(self.work, self.out)
            encode.assert_not_called()
        self.assertEqual(final.stat().st_mtime_ns, original)


class Playground(unittest.TestCase):
    def request(self, route, payload=None):
        data = json.dumps(payload).encode() if payload is not None else b""
        worker = PROJECT.parents[1] / "src/playground_worker.py"
        proc = subprocess.run(
            [
                sys.executable,
                "-IB",
                str(worker),
                str(PROJECT / "playground/server.py"),
                "POST" if data else "GET",
                route,
                "",
                "application/json",
                str(len(data)),
            ],
            check=False,
            cwd=self.root,
            input=data,
            capture_output=True,
            timeout=50,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        head, _, body = proc.stdout.partition(b"\r\n\r\n")
        return body if b"video/mp4" in head else json.loads(body)

    def test_single_trial(self):
        with tempfile.TemporaryDirectory() as folder:
            self.root = Path(folder)
            shutil.copytree(WORK, self.root / "workspace")
            submission = self.root / "submission"
            submission.mkdir()
            self.assertIn("policy.py", self.request("/policy")["error"])
            (submission / "policy.py").write_text(
                "def reset(target): pass\ndef act(obs):\n"
                "    if obs['tick'] < 4: return obs['q']\n"
            )
            sha = self.request("/policy")["sha"]
            self.assertFalse((self.root / "trial.bin").exists())
            params = {"seed": 10, "pose": [260, 100, 0], "sha": sha}
            self.assertIn("error", self.request("/simulate", params))
            params["pose"] = [300, 180, 90]
            trial = self.request("/simulate", params)
            self.assertEqual(trial["metrics"]["reason"], "no_pickup")
            self.assertEqual(trial["metrics"]["score"], 0)
            self.assertEqual(trial["metrics"]["duration_s"], 0.04)
            self.assertIn("error", self.request("/target", []))
            original = self.request("/target", {"text": ""})
            self.assertFalse(original["custom"])
            self.assertEqual(set(original), {"image", "text", "custom"})
            self.assertIn("error", self.request("/target", {"text": "好" * 8 + "a"}))
            mixed = "新年 Happy 2027"
            custom = self.request("/target", {"text": mixed})
            self.assertTrue(custom["custom"])
            self.assertEqual(set(custom), set(original))
            self.assertNotEqual(custom["image"], original["image"])
            updated = self.request("/simulate", dict(params, text=mixed))
            self.assertNotEqual(trial["id"], updated["id"])
            self.assertEqual(
                "".join(g["char"] for g in updated["metrics"]["glyphs"]),
                mixed.replace(" ", ""),
            )
            for result in (trial, updated):
                self.assertEqual(
                    set(result["metrics"]["components"]), {"image", "grip", "pressure", "motion"}
                )
                self.assertEqual(result["metrics"]["strokes"], 0)
            self.assertIn("error", self.request("/video", {"id": trial["id"], "view": "top"}))
            self.assertIn("error", self.request("/video", {"id": updated["id"], "view": "bad"}))
            if shutil.which("ffmpeg"):
                clip = self.request("/video", {"id": updated["id"], "view": "top"})
                self.assertIn(b"ftyp", clip[:20])
