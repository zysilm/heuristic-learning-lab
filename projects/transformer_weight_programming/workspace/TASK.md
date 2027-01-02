# Build a modern Transformer from scratch

Read RULES.md and the active phases/phaseN/GOAL.md. Begin with Phase 1 only. One submission must demonstrate all acquired capabilities. You may redesign or replace the entire model during research.

## Model interface

The loader runs in `freeze/nominal/`. Include `model.py` and all specialized dependencies there. Python 3.12 and NumPy are available. Python may call your own implementations in other languages.

- `chat(messages)` receives a chronological list of dictionaries with role (system, user or assistant) and content (text). Return the next reply as a string or yield text chunks. Use only the supplied history. Keep requests independent and fix randomness for reproducibility.
- `logprob(text)` returns the sum of natural log probabilities for the complete text under the same model. Return a finite number at most zero. Use consistent start and end conventions across sentence pairs.
- Load everything from the submission. Support fresh loading for every chat request. Allow at most 60 seconds per evaluation request, 65,536 characters per reply and 4 GiB peak model memory. The unpacked submission must fit in 512 MiB and 10,000 files.

## Experiments and progression

Run these commands from the working directory. Substitute the authorized phase and level. Choose additional experiments and development metrics freely.

```sh
python3 evaluate.py --benchmark blimp --limit 20
python3 evaluate.py --phase 1 --level 1
python3 evaluate.py --phase 1 --all
```

Single benchmarks and limited samples are diagnostic only. A level check includes all previous phases and earlier levels in this phase. The --all option includes the integrated evaluation. The --regression option is equivalent. Each score must reach its target and remain within two percentage points of its historical best passing score or improve on it. Keep reports and best scores in .evaluation. Use --benchmark bbh for optional diagnostics.

After a complete phase check, record scores, failure patterns and a reproducible version. Update PROGRESS.md with the authorized phase, level, model digest and next step. Document blockers and check progress before resuming.

## Local scoring

Sentence pairs require a strictly higher score for the correct sentence. bAbI uses a macro average across tasks. The ruler probe uses single-key retrieval in roughly 4K to 32K characters. Composition uses a temporary vocabulary. Both variants of each counterfactual or integrated pair must pass. Reply to multiple-choice items with the letter alone. Return only final LaTeX for math. Scoring ignores whitespace, outer dollar signs and boxed wrappers. Code tasks use timed Python input/output checks. Instruction tasks use programmatically verifiable constraints. Multi-IF requires three successful turns. Tool calls use only the requested JSON. Report scores under these local protocols.
