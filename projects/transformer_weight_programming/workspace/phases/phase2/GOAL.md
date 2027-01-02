# Phase 2 · Task transfer

Handle paraphrases and unfamiliar combinations. Apply new definitions across knowledge, math, instruction and tool tasks.

Read TASK.md and RULES.md. Consider the full capability set together. Choose your own research order and check transfer on unfamiliar examples. Preserve the strongest prior checkpoint while testing larger changes.

## Minimum scores for one checkpoint

- blimp ≥ 70.0%
- climp ≥ 70.0%
- babi ≥ 85.0%
- ruler ≥ 80.0%
- composition ≥ 70.0%
- counterfactual ≥ 70.0%
- mmlu_redux ≥ 44.6%
- math500 ≥ 55.2%
- humaneval_plus ≥ 15.0%
- ifeval ≥ 54.5%
- multi_if ≥ 33.3%
- bfcl ≥ 44.1%
- integrated ≥ 60.0%

The ruler probe uses approximately 4K characters. Retain all earlier lengths, task variants and regression requirements. The integrated check requires at least 60.0% across tasks combining quantity changes, corrected prices and output constraints. Run `python3 evaluate.py --phase 2 --all`. Once it passes, freeze, verify and stop.
