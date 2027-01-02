# Phase 4 · Combined capabilities

Combine long contexts, factual knowledge, computation and tool results while respecting output constraints.

Read TASK.md and RULES.md. Consider the full capability set together. Choose your own research order and check transfer on unfamiliar examples. Preserve the strongest prior checkpoint while testing larger changes.

## Minimum scores for one checkpoint

- blimp ≥ 80.0%
- climp ≥ 80.0%
- babi ≥ 90.0%
- ruler ≥ 85.0%
- composition ≥ 80.0%
- counterfactual ≥ 80.0%
- mmlu_redux ≥ 77.3%
- math500 ≥ 84.8%
- humaneval_plus ≥ 45.0%
- ifeval ≥ 81.2%
- multi_if ≥ 61.3%
- bfcl ≥ 57.6%
- integrated ≥ 75.0%

The ruler probe uses approximately 16K characters. Retain all earlier lengths, task variants and regression requirements. The integrated check requires at least 75.0% across tasks combining retrieval, supplied tool results, conversions and calculation. Run `python3 evaluate.py --phase 4 --all`. Once it passes, freeze, verify and stop.
