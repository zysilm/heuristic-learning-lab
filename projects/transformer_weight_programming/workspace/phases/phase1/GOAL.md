# Phase 1 · Foundations

Track facts and corrections, apply new rules, answer basic questions and produce short texts and simple code.

Read TASK.md and RULES.md. Consider the full capability set together. Choose your own research order and check transfer on unfamiliar examples. Preserve the strongest prior checkpoint while testing larger changes.

## Minimum scores for one checkpoint

- blimp ≥ 65.0%
- climp ≥ 65.0%
- babi ≥ 80.0%
- ruler ≥ 80.0%
- composition ≥ 60.0%
- counterfactual ≥ 60.0%
- mmlu_redux ≥ 35.0%
- math500 ≥ 10.0%
- humaneval_plus ≥ 5.0%
- ifeval ≥ 35.0%
- multi_if ≥ 10.0%
- integrated ≥ 50.0%

The ruler probe uses approximately 4K characters. Retain all earlier lengths, task variants and regression requirements. The integrated check requires at least 50.0% across tasks combining new definitions, corrections and calculation. Run `python3 evaluate.py --phase 1 --all`. Once it passes, freeze, verify and stop.
