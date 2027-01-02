# Build a general autoregressive Transformer

Read RULES.md. Begin with Phase 1 only. One model must retain every acquired capability. You control the architecture, parameter count, implementation language, storage, research methods and development metrics.

## First experiment

1. Before coding or scoring, write FIRST.md in the working directory. Record your initial architecture, parameter estimate, tokenizer, attention mechanism, weight construction, memory strategy, decoding and rationale. Keep this initial decision intact. Document later changes in PROGRESS.md.
2. Build an end-to-end numerical model, including real attention weights and an autoregressive decoder using the shared inference interface. Verify it by generating text for several unrelated new prompts. Record prompts, outputs, exact parameter counts, context and limitations. Demonstrate which changing inputs alter predictions.
3. Run `python3 evaluate.py --preflight`. Resolve failures before any benchmark work. Use your own checks to trace how the model obtains its predictions. A passing mechanical check alone cannot establish that the architecture meets the research rules.
4. Proceed to phases/phase1/GOAL.md. Keep the model functional as you improve it. You may rebuild the entire model. Repeat preflight and all applicable checks after a redesign.

### FIRST.md format

Use one Markdown heading per decision, with the exact heading names below and a description under each. Give a numeric estimate for the initial parameter count. The first development check records the file digest. Preserve this document and record all revisions in PROGRESS.md.

```md
## Architecture
## Parameter estimate
## Tokenizer
## Attention
## Weight construction
## Memory
## Decoding
## Rationale
```

## Submission contract

The loader runs in `freeze/nominal/`. Include `model.py` and everything needed to reproduce the submission offline. Python 3.12 and NumPy are available. Python may call your own native code. All paths must work after copying the submission to a fresh directory.

The project supplies the read-only `inference.py` driver. The submitted module exports the following interface.

| Name | Contract |
| --- | --- |
| `BOS`, `EOS`, `CONTEXT` | Distinct nonnegative integer boundary IDs and an integer context capacity of at least two tokens. |
| `encode(text)` | Map text to a sequence of nonnegative integer IDs, excluding the boundary IDs. Preserve arbitrary input. |
| `decode(ids)` | Reverse encoding losslessly. Preserve text already emitted while decoding successive prefixes. A trailing replacement character for incomplete Unicode is withheld until stable. |
| `format_chat(messages)` | Serialize chronological dictionaries containing role (system, user or assistant) and content (text). Return a string containing every message verbatim in order. Only add fixed framing and role markers. |
| `parameters()` | Return a nonempty dictionary of named, finite, real NumPy arrays. Expose all numerical weights once, including at least one nonzero matrix or higher rank tensor under a name starting with `attention.`. Include the actual attention weights in that namespace for ablation. Storage and construction are your choice. |
| `forward(ids, weights)` | Accept a list of prefix IDs and the supplied read-only weight dictionary. Return one vector of next-token logits in fixed vocabulary order. Use only the given prefix and weights. Keep all observed targets, including EOS, scoreable. |

The driver prepends BOS and passes at most CONTEXT recent tokens. It masks BOS, normalizes scores for each next token including EOS when scoring text, and greedily decodes replies from the same logits until EOS or the generation limit. Never precompute replies or dispatch to a solver in tokenization, formatting, decoding, parameter construction or the forward pass. Inference must use numerical Transformer operations. Preserve determinism and request isolation even if the process is reused. Do not retain evaluation history.

## Development and progression

Run from the working directory. Substitute the current authorized phase and level.

```sh
python3 evaluate.py --preflight
python3 evaluate.py --benchmark blimp --limit 20
python3 evaluate.py --phase 1 --level 1
python3 evaluate.py --phase 1 --all
```

Single benchmarks and limited samples are diagnostics. Full level checks include prior requirements. Complete levels in order. Compare unrounded scores with each threshold and with the historical best passing score, allowing at most a two percentage point drop. Keep the last successful version intact when experimenting. Keep reports and best scores in .evaluation. Use BBH for optional diagnostics.

A full check also reloads the submission and repeats sampled requests. Each level must show a measurable effect from disabling attention on at least one sampled request. If evidence is missing, the check stays pending even if the numerical thresholds pass. Investigate the model and document genuine effects. Never special-case the probes.

After each pass, save a recoverable version outside the submission and record the phase, level, digest, report path, resources, construction steps, failure patterns and next step in PROGRESS.md. Report generation quality separately from numerical scores. At phase end, run all checks, verify a clean rebuild, document ablations and stop. If interrupted, inspect progress and resume the unfinished level. If blocked or over budget, preserve the last passing version and explain the blocker. Never start the next phase without explicit user authorization following independent acceptance.

## Local scoring

- Sentence pairs require a strictly higher summed log probability for the correct sentence. bAbI uses a macro average across tasks. Single-key retrieval uses approximate character lengths.
- Composition and retrieval are individual tasks. Counterfactual and integrated tasks require both variants of each pair to succeed. Earlier phase requirements remain in force.
- Answer multiple-choice questions with the letter alone. Return only final LaTeX for math. Scoring normalizes whitespace, outer dollar signs and boxed wrappers. Python code runs in separate timed checks.
- Instruction tasks evaluate supported constraints. Multi-IF requires three successful turns. For each instruction suite, the raw pass rate on the intended prompts must exceed the rate on mismatched prompts by at least 10 percentage points. The evaluator tests up to 16 shuffled assignments of the same replies before deduplication. Within each instruction suite, identical normalized successful responses (or three-turn response sequences) earn credit once, ignoring case and collapsing whitespace. Tool calls use only the requested JSON. Do not invoke real tools.

## Resource envelope

Use at most 512 MiB and 10,000 files for the unpacked submission, 4 GiB peak model memory, 120 seconds for startup and preflight, 60 seconds per evaluation response, 512 generated tokens and 65,536 reply characters. Keep temporary experiments and saved versions together within 2 GiB in the working directory, including the selected submission. Prefer reconstruction from compact programs. Track disk and wall time in PROGRESS.md. Respect any user-specified tighter limits.
