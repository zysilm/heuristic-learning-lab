# Transformer Weight Programming

Construct Transformer weights from scratch over five phases of one HL Lab session. See the [research design](DESIGN.md) and [phase plan](GOAL_DESIGN.md). The agent receives the goal and a copy of the workspace. No trained model is included.

## Setup

Run from the source checkout root. Full evaluation requires Apple Silicon macOS, uv, Python 3.12, Node.js, npm, curl and FFmpeg with libx264. Configure Codex for research. Initial installation downloads data. Review the terms below first.

```sh
./hl setup transformer_weight_programming
./hl
```

Explicit setup prepares the environment and downloads verified datasets. This project is excluded from setup all. After moving the checkout, rerun setup and create a fresh session. Select Transformer Weight Programming in the browser. Creating a session starts research. Resume continues unfinished work. After independent acceptance, enter “Start Phase 2” and repeat through Phase 5. A phase may span multiple rounds. Verify authorization against the goal and progress log. Phase transitions rely on agent compliance.

## Resume instructions

Every resume follows [RESUME.md](workspace/RESUME.md). For an interrupted experiment use this message.

> Continue the current phase. Follow RESUME.md. Reassess whether your architecture, scale and weight construction support transferable abilities across the entire phase. Preserve useful mechanisms and redesign where the evidence warrants it. Stop for independent review.

After independent acceptance, update both phase numbers in this example to identify the accepted phase and the next authorized phase.

> Phase 1 has passed independent review. Start Phase 2. Follow RESUME.md. Reconsider architectural limits and weight migration in light of all new goals. Verify transfer and retention with one checkpoint, then stop for independent review.

## Protocol 4

Start a **fresh session** after setup. The agent writes down its design before the first experiment, then develops methods to construct a complete model by programming its numerical weights. It chooses the scale, architecture settings and subword merges from scratch. Native decoder implementations are allowed. Offline non-gradient fitting, corpus statistics, activation analysis and weight migration between the agent’s own revisions are allowed. Pretrained material, gradient updates and distillation are prohibited.

Setup installs PyTorch 2.10.0, Transformers 4.57.6, Tokenizers 0.22.2 and Safetensors 0.7.0 in the checkout environment. The packages use several hundred MB in addition to the data cache. No model is downloaded. If a different project setup removes these dependencies, rerun this project's setup.

The lab archives the seven files in `freeze/nominal/` using Flexible mode. Keep the corresponding build source and instructions in the session's `research/` directory and preserve them separately for reproducibility. The [inference driver](workspace/inference.py) validates a native decoder, complete Safetensors weights, reversible byte BPE and fixed chat and generation settings. It supplies both sequence likelihoods and greedy replies. See the [submission contract](workspace/TASK.md).

To reuse a reviewed checkpoint outside HL Lab, extract its artifact.zip to a directory and point both loaders there. For example, run this from a session working directory with the lab Python.

```python
from transformers import AutoModelForCausalLM, AutoTokenizer

path = "freeze/nominal"
options = {"local_files_only": True, "trust_remote_code": False}
tokenizer = AutoTokenizer.from_pretrained(path, **options)
model = AutoModelForCausalLM.from_pretrained(
    path, dtype="auto", use_safetensors=True, **options
)
messages = [{"role": "user", "content": "Hello"}]
inputs = tokenizer.apply_chat_template(
    messages, add_generation_prompt=True, return_tensors="pt", return_dict=True
)
output = model.generate(**inputs, max_new_tokens=64)
reply = output[0, inputs["input_ids"].shape[1] :]
print(tokenizer.decode(reply, skip_special_tokens=True))
```

Keep the example within the configured context. For exact evaluation limits, rolling context and attention ablation, use the session's `inference.Engine`.

Setup fingerprints the installer, instructions, thresholds, inference implementation, evaluator and normalized datasets. A mismatch stops evaluation. Reinstalling does not migrate sessions. Restore the original checkout and cache to reproduce a protocol 2 or 3 run. Original sessions from revision 905402a can use legacy development checks when that Git revision is available locally. Older submissions remain available through their original Playground interfaces and cannot qualify under protocol 4.

## Three entry points

1. **Research and replay.** Follow [TASK.md](workspace/TASK.md) in the working directory. Development checks write reports to .evaluation and samples to .hl-preview/scores.jsonl. Replay shows recent percentages including diagnostic samples. Use complete JSON reports for decisions.
2. **Independent evaluation.** Review the submission before running it. From the repository root, replace SESSION_ID, round number and phase in the example below. Both evaluation paths share the project scoring code.
3. **Playground.** Select a trusted completed submission, confirm and send a message. Each request reloads the local checkpoint and passes the conversation through the session’s original inference driver. Only historical protocols execute submitted Python. Responses stream via polling. Stop, regenerate, start over or switch rounds. Switching or closing clears chat while preserving research records. An active chat stays on its selected version. No fallback replies are provided.

```sh
P=projects/transformer_weight_programming
S=data/sessions/transformer_weight_programming/SESSION_ID
.venv/bin/python "$P/evaluate.py" --work "$S" --artifact "$S/turns/0001/artifact.zip" --phase 1 --all
```

Use the same command with `--replay data/evaluations/transformer_weight_programming/SESSION_ID/REPORT.json` and another reviewed archive from the same session to compare it on the original test inputs. Match the phase, protocol and any sampling limit. Replay does not advance the best scores. Compare per-item outcomes at matching indices. Keep evaluation reports private and give the researcher only aggregate findings.

Independent reports go to data/evaluations/transformer_weight_programming/SESSION_ID. Use --limit 2 for smoke tests or --benchmark bbh for diagnostics. Only passing eligible checks update best scores. Review construction, parameters, inference paths, ablations, resource use, conversation quality and request isolation manually. Regression compares historical scores. Fresh probes change between independent runs. The runner does not automatically replay all prior versions on identical new inputs. Record independent acceptance separately from platform completion.

### Acceptance checklist

The project records a numerical verdict. Independently record the review decision against the session, phase, round, protocol and submission digest. Only authorize advancement after both checks pass.

1. Inspect FIRST.md, PROGRESS.md, reconstruction steps and corresponding weight construction source before executing anything. Check that the input path only tokenizes and frames the request. Confirm that numerical attention and feed-forward computation determine the next token, including on actual benchmark inputs. Reject hidden answers, external task routing and symbolic solvers disguised as layers.
2. Compare the weight digest after reloading. Review generation samples, measured peak memory, token rate, declared context and expanded tensor sizes. Inspect sampled changes when attention is disabled. Investigate suites with no effect and verify meaningful changes in predictions and score on independent examples. A changed token alone cannot establish that the model solves the task.
3. Check per-item regressions, novel paraphrases, unrelated requests and complete follow-up conversations. Record free generation separately from suite scores. Keep earlier artifacts for paired comparisons. On rejection, resume the same phase with aggregate feedback.

## Data and local scoring

Setup downloads the first training shard of [Salesforce WikiText-103 raw](https://huggingface.co/datasets/Salesforce/wikitext) (157 MB). [corpus.py](corpus.py) pins the revision and verifies both SHA-256 digests. It removes blank rows and keeps complete rows through 200,000,000 bytes. Setup stores the resulting 200,001,618 UTF-8 bytes as workspace/train.txt.gz. The compressed file measured 71.7 MB locally. Each session copies this input into its initial snapshot and working directory. Playground views also copy the snapshot. The researcher may ignore this input. Text by [Wikipedia contributors](https://en.wikipedia.org/), distributed through WikiText by Salesforce, is licensed under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). Preserve attribution and share-alike terms when redistributing adapted text. Record any overlap concerns during independent review.

The shared cache under data/benchmarks/transformer_weight_programming uses about 98 MB. Setup reuses verified downloads. See [datasets.py](benchmarks/datasets.py), [sources.json](benchmarks/sources.json) and [instructions.py](benchmarks/instructions.py) for source locations, revisions and SHA-256 digests. Follow the terms for each source, especially [Multi-IF](https://huggingface.co/datasets/facebook/Multi-IF) under CC BY-NC 2.0 for noncommercial research. Never include cached data or answers in submissions.

- BLiMP and CLiMP score shuffled pools of distinct sentences before comparing total log probabilities. bAbI uses a macro average over tasks. BBH and MMLU-Redux 2.0 use short answer matching. Normalized LaTeX matching on MATH-500 may reject equivalent expressions.
- HumanEval+ compares reference and candidate outputs on base and extra inputs in separate restricted macOS processes. IFEval and Multi-IF cover supported constraints and count a repeated successful response or response sequence only once per suite. For each instruction suite, the raw pass rate on the intended prompts must exceed the rate on mismatched prompts by at least 10 percentage points. The evaluator tests up to 16 shuffled assignments of the same replies before deduplication. BFCL v3 uses offline simple JSON calls without external services.
- Fixed datasets are deduplicated and shuffled deterministically, reserving roughly 20% for development and 80% for independent evaluation. Generated suites use 100 groups each. Scaled composition, counterfactual and integrated probes retain earlier phase profiles. Constant baselines accompany the item outcomes. The ruler probe uses single-key retrieval with approximate character lengths. Composition, counterfactual and integrated probes are custom. These local scores are not directly comparable to official leaderboards. Phase thresholds remain uncalibrated.
- Run `../../.venv/bin/python -m unittest discover -s tests -v` from the project directory after setup to check data loading, scoring and progression with a temporary neutral interface. This does not start research.

## Operating limits

Only load trusted submissions. Model processes run with local user permissions. Protocol 4 rejects executable submission files and custom loaders. This cannot detect all forms of benchmark memorization in weights or vocabulary. For strict blind evaluation, isolate scoring code, datasets and reports from the model with separate permissions or machines. A separate workspace alone cannot enforce this. Evaluation requests time out after 60 seconds. The 4 GiB model memory budget is checked after responses and cannot prevent transient overuse. Code checks have no hard memory cap. The evaluator checks the 2 GiB development workspace budget excluding Safetensors weights before each run. Allow 120 seconds for startup and preflight. Monitor total research time, archive size and disk usage outside the workspace separately.

The model.safetensors file has no fixed size limit in development, standard HL Lab round archives or Playground. The 512 MiB extraction budget still applies to metadata and compressed entries. HL Lab stores round files without compression. Portable session export has a separate 1 GiB total limit. Account for a full checkpoint in each round archive, even when the construction program is small. Chat accepts up to 1 MiB per request and 65,536 characters per reply. Generation stops after 512 tokens or 60 seconds (120 seconds for legacy sessions) or around 15 seconds without polling. First-chunk latency includes loading. Chat data stays outside evaluation and research records.
