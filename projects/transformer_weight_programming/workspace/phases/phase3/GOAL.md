# Phase 3 · Multi-step reasoning

Maintain intermediate information across distractions, changes in conditions and multiple turns. Produce runnable code.

Read TASK.md and RULES.md. Consider the full capability set together. Choose your own research order and check transfer on unfamiliar examples. Preserve the strongest prior checkpoint while testing larger changes.

## Minimum scores for one checkpoint

- blimp ≥ 75.0%
- climp ≥ 75.0%
- babi ≥ 90.0%
- ruler ≥ 80.0%
- composition ≥ 75.0%
- counterfactual ≥ 75.0%
- mmlu_redux ≥ 64.4%
- math500 ≥ 73.0%
- humaneval_plus ≥ 30.0%
- ifeval ≥ 68.2%
- multi_if ≥ 44.7%
- bfcl ≥ 52.2%
- integrated ≥ 70.0%

The ruler probe uses approximately 8K characters. Retain all earlier lengths, task variants and regression requirements. The integrated check requires at least 70.0% across tasks combining distractors and corrections across turns. Run `python3 evaluate.py --phase 3 --all`. Once it passes, freeze, verify and stop.
