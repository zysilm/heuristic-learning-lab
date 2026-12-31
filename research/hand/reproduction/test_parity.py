import runpy
import tempfile
import unittest
from pathlib import Path

from projects.hand.evaluation import judge as j


class JudgeTests(unittest.TestCase):
    def test_match_cpu(self):
        evaluator = Path(__file__).resolve().parents[1] / "references/unitree/eval.py"
        if not evaluator.is_file():
            self.skipTest("Run ./hl assets to download the pinned CPU evaluator")
        ev = runpy.run_path(str(evaluator))
        with tempfile.TemporaryDirectory() as tmp, j.world(1, seed=12) as sim:
            p = Path(tmp) / "p.py"
            source = b"play=lambda e:([],[[.03]*22,[-.02]*22])"
            p.write_bytes(source)
            m = sim.cpu
            passed, turns = ev["evaluate"](
                m, j.mj.MjData(m), (sim.static, sim.base, sim.speed), p, 12, None
            )
            actual = j.trial((source, 12))
            self.assertEqual(passed, actual["pass"])
            self.assertAlmostEqual(turns, actual["turns"], places=4)

    def test_hand_goal_includes_public_prompts(self):
        from src import runtime as lab

        hand = lab.ROOT / "projects/hand"
        self.assertEqual(lab.read_project(hand)["language"], "en")
        goal = (hand / "GOAL.md").read_text()
        for name in ("prompt.txt", "followup.txt"):
            self.assertIn(
                (lab.ROOT / "research/hand/upstream" / name).read_text().strip(), goal
            )


if __name__ == "__main__":
    unittest.main()
