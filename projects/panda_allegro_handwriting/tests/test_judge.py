"""Neutral inputs and synthetic images only. No robot controller fixtures."""

import json
from pathlib import Path
import string
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np


PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "evaluation"))
import judge
import metrics
from runner import run


NEUTRAL = b"""import numpy as np
from PIL import Image

def reset(target):
    global tick
    tick = 0
    assert target.dtype == np.uint8 and target.shape == (300, 400)
    assert (target < 128).any()

def act(obs):
    global tick
    assert {'tick', 'q', 'dq', 'pen'} <= set(obs)
    assert len(obs['q']) == len(obs['dq']) == 23
    assert tick == obs['tick']
    tick += 1
    if tick <= 3:
        return obs["q"]
"""


class StubQuality:
    fragments = 1
    up_seconds = .1

    def components(self, points, ink_area):
        return dict(grip=100., pressure=100., motion=100.)


class Matching(unittest.TestCase):
    def test_weights(self):
        self.assertEqual(metrics.WEIGHTS, dict(image=50, grip=20, pressure=15, motion=15))

    def test_custom_layout(self):
        target = np.full((300, 400), 255, dtype=np.uint8)
        target[150, 25:160] = 0
        target[150, 220:355] = 0
        cells = [("一", 0, 180), ("一", 180, 400)]
        fixture = SimpleNamespace(quality=StubQuality(), ink_points=[(0., .2, 1., .9)], lifted=True, held=True,
                                  tip_height=.003, failed="", tick=100, dt=.01)
        ink = target < 128
        with patch.object(metrics, "ink_mask", return_value=ink):
            self.assertEqual(metrics.score(fixture, target, cells)["score"], 100)
            ink[:, 180:] = False
            row = metrics.score(fixture, target, cells)
            self.assertAlmostEqual(row["score"], 75.)
            self.assertFalse(row["success"])
        for invalid in ([], [("一", 0, 180)], [("一", 0, 180), ("一", 179, 400)],
                        [("一", 0, 20), ("一", 20, 400)], [("", 0, 400)]):
            with self.subTest(cells=invalid), self.assertRaises(ValueError):
                metrics.compare(target, ink, invalid)

    def test_cells(self):
        target = metrics.load_target()
        exact = target < 128
        matches = metrics.compare(target, exact)
        self.assertEqual([x["char"] for x in matches], list("新年好"))
        self.assertTrue(all(x["success"] and x["f1"] == 1 for x in matches))
        missing = exact.copy()
        missing[:, 133:267] = False
        self.assertEqual([g["success"] for g in metrics.compare(target, missing)],
                         [True, False, True])
        for bad in (np.zeros_like(exact), np.ones_like(exact), np.flipud(exact)):
            self.assertFalse(any(g["success"] for g in metrics.compare(target, bad)))

    def test_centerline_across_widths(self):
        center = np.zeros((300, 400), bool)
        center[150, 100:300] = True
        edges = np.zeros_like(center)
        edges[[148, 152], 100:300] = True
        for width in (1, 2, 3, 5, 7):
            target = np.full(center.shape, 255, np.uint8)
            start = 150 - width // 2
            target[start:start+width, 100:300] = 0
            def match(mask):
                return metrics.compare(target, mask, [("一", 0, 400)])[0]
            line = match(center)
            self.assertTrue(line["success"])
            self.assertGreater(line["match"], match(edges)["match"])
            self.assertFalse(match(np.roll(center, 10, axis=0))["success"])

    def test_filling_cannot_increase_travel_budget(self):
        target = np.full((300, 400), 255, np.uint8)
        target[148:153, 100:300] = 0
        fixture = SimpleNamespace(quality=StubQuality(), ink_points=[(0., .2, 1., .9)],
                                  lifted=True, held=True, tip_height=.003, failed="", tick=100, dt=.01)
        with patch.object(metrics, "ink_mask", return_value=target < 128), patch.object(
            fixture.quality, "components", wraps=fixture.quality.components
        ) as parts:
            metrics.score(fixture, target, [("一", 0, 400)])
            self.assertLessEqual(parts.call_args.args[1], 200)

    def test_public_examples_and_held_out_styles(self):
        from playground.server import sheet
        folder = PROJECT / "workspace" / "examples"
        labels = json.loads((folder / "cells.json").read_text(encoding="utf-8"))
        from PIL import Image
        for name, cells in labels.items():
            im, expected = sheet("Happy New Year" if name == "latin" else "".join(c[0] for c in cells))
            self.assertEqual(list(map(tuple, cells)), expected)
            with Image.open(folder / (name + ".png")) as png:
                np.testing.assert_array_equal(im, np.asarray(png))
        texts = judge._targets(16)
        self.assertTrue(any(" " in t for t in texts))
        self.assertTrue(any(len(t) >= 5 and not t.isascii() for t in texts))
        for text in texts:
            for size, stroke in ((.8, 0), (1.1, 4)):
                im, cells = judge._translated_sheet(text, 15, -15, size=size, stroke=stroke)
                metrics.validate_target(im, cells)

    def test_no_bridges_over_pen_lifts_or_jumps(self):
        mask = metrics.ink_mask([
            (.0001, .2499, 1, .000), (.0041, .2499, 1, .002),
            (.0081, .2499, 1, .006), (.0151, .2499, 1, .008),
        ])
        self.assertTrue(mask[100, 200:205].all())
        self.assertFalse(mask[100, 205:208].any())
        self.assertFalse(mask[100, 209:215].any())

    def test_physics_gates_override_perfect_image(self):
        fixture = SimpleNamespace(quality=StubQuality(), ink_points=[(0., .2, 1., .9)], lifted=False, held=True,
                                  tip_height=.003, failed="", tick=100, dt=.01)
        with patch.object(metrics, "ink_mask", return_value=metrics.load_target() < 128):
            self.assertFalse(metrics.score(fixture)["success"])
            fixture.lifted = True
            row = metrics.score(fixture)
            self.assertTrue(row["success"])
            self.assertEqual(row["score"], 100.)
            self.assertEqual(row["strokes"], 1)
            fixture.tick = 99
            self.assertEqual(metrics.score(fixture)["reason"], "unfinished")
            fixture.tick = 100
            fixture.held = False
            self.assertFalse(metrics.score(fixture)["success"])
            fixture.held = True
            fixture.tip_height = .001
            self.assertFalse(metrics.score(fixture)["success"])
            fixture.failed = "physics"
            self.assertEqual(metrics.score(fixture)["score"], 0)
            self.assertFalse(metrics.score(fixture)["success"])


class Evaluation(unittest.TestCase):
    def test_custom_target_delivery(self):
        custom = np.full((300, 400), 255, dtype=np.uint8)
        custom[150, 110:290] = 0
        source = b"""
def reset(target):
    assert (target == 0).sum() == 180
    target[:] = 255
def act(obs):
    return None
"""
        cells = [("一", 0, 400)]
        row = run(source, 42, target=custom, cells=cells)
        self.assertEqual([g["char"] for g in row["glyphs"]], ["一"])
        self.assertEqual(np.count_nonzero(custom == 0), 180)
        for bad in (custom[:50], custom.astype(float)):
            with self.assertRaises(ValueError):
                run(source, 42, target=bad, cells=cells)

    def test_closed_loop(self):
        ticks = []
        row = run(NEUTRAL, 3, record=lambda world: ticks.append(world.tick))
        self.assertEqual(ticks, [0, 1, 2, 3])
        self.assertEqual(row["reason"], "no_pickup")
        self.assertEqual(row["score"], 0)
        self.assertEqual([g["char"] for g in row["glyphs"]], list("新年好"))

    def test_bad_actions(self):
        for result in ("[0]*22", "[1.01]*23", "[float('nan')]*23", "['0']*23"):
            with self.subTest(result=result), self.assertRaises((ValueError, RuntimeError)):
                run(f"def reset(t): pass\ndef act(o): return {result}".encode(), 0)
        with self.assertRaises(RuntimeError):
            run(b"def act(o): return None", 0)

    def test_hung_policy(self):
        with self.assertRaises(TimeoutError):
            run(b"def reset(t): pass\ndef act(o):\n while True: pass", 0, timeout=.5)

    def test_generalization_pool(self):
        from playground.server import sheet
        self.assertEqual(len(set(judge.HAN)), 237)
        self.assertFalse(set(judge.HAN) & set("新年好"))
        for alphabet in (judge.HAN, string.ascii_letters):
            for i in range(0, len(alphabet), 3):
                text = alphabet[i:i + 3]
                target, cells = sheet(text)
                metrics.validate_target(target, cells)
                self.assertEqual("".join(c for c, _, _ in cells), text)

    def test_translated_sheet(self):
        from playground.server import sheet
        for text in ("山水林", "Wig"):
            target, cells = sheet(text)
            for dx, dy in ((15, -15), (-15, 15)):
                image, shifted = judge._translated_sheet(text, dx, dy)
                metrics.validate_target(image, shifted)
                np.testing.assert_array_equal(np.roll(target, (dy, dx), axis=(0, 1)), image)
                self.assertEqual([b for _, _, b in shifted[:-1]],
                                 [b + dx for _, _, b in cells[:-1]])
            with self.assertRaises(ValueError):
                judge._translated_sheet(text, 400, 0)

    def test_independent_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            nominal = Path(tmp) / "nominal"
            nominal.mkdir()
            (nominal / "policy.py").write_bytes(NEUTRAL)
            (nominal / "surprise").touch()
            with self.assertRaises(ValueError):
                judge._read_submission(nominal)
            (nominal / "surprise").unlink()
            with patch.object(judge, "PRIVATE", Path(tmp) / "reports"):
                report, summary = judge.evaluate(nominal, 2, 2)
            result = json.loads(report.read_text())
            self.assertEqual(summary["bytes"], len(NEUTRAL))
            self.assertEqual(summary["success_rate"], 0)
            self.assertEqual(summary["invalid"], 0)
            self.assertEqual(len({r["seed"] for r in result["results"]}), 2)
            self.assertEqual((report.parent / "policy.py").read_bytes(), NEUTRAL)
            for row in result["results"]:
                self.assertEqual(set(row["components"]), set(metrics.WEIGHTS))
                self.assertEqual(row["target"], "新年好")
                self.assertEqual(row["offset_px"], [0, 0])
            with patch.object(judge, "PRIVATE", Path(tmp) / "reports"):
                report, summary = judge.evaluate(nominal, 2, 1, generalization=True)
            result = json.loads(report.read_text())
            inputs = json.loads((report.parent / "inputs.json").read_text())
            self.assertEqual(inputs["styles"], [r["style"] for r in result["results"]])
            self.assertEqual(inputs["offsets_px"], [r["offset_px"] for r in result["results"]])
            self.assertEqual(set(summary["groups"]), {"han", "latin"})
            self.assertEqual(summary["invalid"], 0)
            for group in summary["groups"].values():
                self.assertEqual(group, dict(trials=1, success_rate=0., mean_score=0.))
            for row in result["results"]:
                self.assertEqual(set(row["components"]), set(metrics.WEIGHTS))
                self.assertFalse(set(row["target"]) & set("新年好"))


if __name__ == "__main__":
    unittest.main()
