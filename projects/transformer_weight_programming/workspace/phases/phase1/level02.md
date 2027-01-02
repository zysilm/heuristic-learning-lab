# Phase 1 · Level 2

Compute bAbI accuracy per task and take the macro average. Report single-key retrieval by length. Retain all earlier lengths for regression. Test at approximately 4K characters.

- babi ≥ 80.0%
- ruler ≥ 80.0%

Run `python3 evaluate.py --phase 1 --level 2`. Save the version when current and historical requirements pass. Otherwise revise and retest. See TASK.md for local scoring rules.
