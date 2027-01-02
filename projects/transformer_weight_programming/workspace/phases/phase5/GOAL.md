# Phase 5 · Generalization

Demonstrate all acquired skills together on novel situations, integrated tasks and cumulative checks with one frozen model.

Read TASK.md and RULES.md. Consider the full capability set together. Choose your own research order and check transfer on unfamiliar examples. Preserve the strongest prior checkpoint while testing larger changes.

## Minimum scores for one checkpoint

- blimp ≥ 82.0%
- climp ≥ 82.0%
- babi ≥ 95.0%
- ruler ≥ 85.0%
- composition ≥ 85.0%
- counterfactual ≥ 85.0%
- mmlu_redux ≥ 79.5%
- math500 ≥ 87.4%
- humaneval_plus ≥ 60.0%
- ifeval ≥ 83.0%
- multi_if ≥ 69.2%
- bfcl ≥ 60.2%
- integrated ≥ 80.0%

The ruler probe uses approximately 32K characters. Retain all earlier lengths, task variants and regression requirements. The integrated check requires at least 80.0% across tasks combining unfamiliar rule combinations, retrieval, tool results and calculation. Run `python3 evaluate.py --phase 5 --all`. Once it passes, freeze, verify and stop.
