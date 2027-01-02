# Transformer Weight Programming

Build a Transformer from scratch over five phases of one HL Lab session. See the [research design](DESIGN.md) and [phase plan](GOAL_DESIGN.md). The agent receives the goal and a copy of the workspace. No trained model is included.

## Setup

Run from the source checkout root. Full evaluation requires macOS, uv, Python 3.12, Node.js, npm, curl and FFmpeg with libx264. Configure Codex for research. Initial installation downloads data. Review the terms below first.

```sh
./hl setup transformer_weight_programming
./hl
```

Explicit setup prepares the environment and downloads verified datasets. This project is excluded from setup all. After moving the checkout, rerun setup and create a fresh session. Select Transformer Weight Programming in the browser. Creating a session starts research. Resume continues unfinished work. After independent acceptance, enter “Start Phase 2” and repeat through Phase 5. A phase may span multiple rounds. Verify authorization against the goal and progress log. Phase transitions rely on agent compliance.

## Three entry points

1. **Research and replay.** Follow [TASK.md](workspace/TASK.md) in the working directory. Development checks write reports to .evaluation and samples to .hl-preview/scores.jsonl. Replay shows recent percentages including diagnostic samples. Use complete JSON reports for decisions.
2. **Independent evaluation.** Review the submission before running it. From the repository root, replace SESSION_ID, round number and phase in the example below. Both evaluation paths share the project scoring code.
3. **Playground.** Select a trusted completed submission, confirm and send a message. The page loads model.py and passes the full conversation on each request. Responses stream via polling. Stop, regenerate, start over or switch rounds. Switching or closing clears chat while preserving research records. An active chat stays on its selected version. No fallback replies are provided.

```sh
P=projects/transformer_weight_programming
S=data/sessions/transformer_weight_programming/SESSION_ID
.venv/bin/python "$P/evaluate.py" --work "$S" --artifact "$S/turns/0001/artifact.zip" --phase 1 --all
```

Independent reports go to data/evaluations/transformer_weight_programming/SESSION_ID. Use --limit 2 for smoke tests or --benchmark bbh for diagnostics. Only passing eligible checks update best scores. Review construction, parameters, inference paths, ablations, resource use, conversation quality and request isolation manually. Regression compares historical scores. Fresh probes change between independent runs. The runner does not automatically replay all prior versions on identical new inputs. Record independent acceptance separately from platform completion.

## Data and local scoring

The shared cache under data/benchmarks/transformer_weight_programming uses about 98 MB. Setup reuses verified downloads. See [datasets.py](benchmarks/datasets.py), [sources.json](benchmarks/sources.json) and [instructions.py](benchmarks/instructions.py) for source locations, revisions and SHA-256 digests. Follow the terms for each source, especially [Multi-IF](https://huggingface.co/datasets/facebook/Multi-IF) under CC BY-NC 2.0 for noncommercial research. Never include cached data or answers in submissions.

- BLiMP and CLiMP compare total log probabilities. bAbI uses a macro average over tasks. BBH and MMLU-Redux 2.0 use short answer matching. Normalized LaTeX matching on MATH-500 may reject equivalent expressions.
- HumanEval+ compares reference and candidate outputs on base and extra inputs in separate restricted macOS processes. IFEval and Multi-IF cover supported constraints. BFCL v3 uses offline simple JSON calls without external services.
- Fixed datasets are deduplicated and shuffled deterministically, reserving roughly 20% for development and 80% for independent evaluation. Generated suites use 100 groups each. The ruler probe uses single-key retrieval with approximate character lengths. Composition, counterfactual and integrated probes are custom. These local scores are not directly comparable to official leaderboards. Phase thresholds remain uncalibrated.
- Run `../../.venv/bin/python -m unittest discover -s tests -v` from the project directory after setup to check data loading, scoring and progression with a temporary neutral interface. This does not start research.

## Operating limits

Only load trusted submissions. Model processes run with local user permissions. For strict blind evaluation, isolate scoring code, datasets and reports from the model with separate permissions or machines. A separate workspace alone cannot enforce this. Evaluation requests time out after 60 seconds. The 4 GiB model memory budget is checked after responses and cannot prevent transient overuse. Code checks have no hard memory cap. Monitor total research time and disk usage.

Keep submissions within 512 MiB and 10,000 files. Prefer reproducible weight generators. Chat accepts up to 1 MiB per request and 65,536 characters per reply. Generation stops after 120 seconds or around 15 seconds without polling. First-chunk latency includes loading. Chat data stays outside evaluation and research records.
