# Build a general autoregressive Transformer

Read RULES.md. Begin with Phase 1 only. One model must retain every acquired capability. Choose the architecture within the supported decoder families, parameter count, weight construction language, research methods and development metrics.

## First experiment

1. Before coding or scoring, write FIRST.md in the working directory. Record your initial architecture, parameter estimate, tokenizer, attention mechanism, weight construction, memory strategy, decoding and rationale. Keep this initial decision intact. Document later changes in PROGRESS.md.
2. Develop a reusable weight construction method. Build a complete numerical Transformer with working attention and export its checkpoint. Verify it by generating text for several unrelated new prompts. Record prompts, outputs, exact parameter counts, context and limitations. Demonstrate which changing inputs alter predictions.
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

Keep your construction programs, architecture notes and rebuild instructions in research/ in the working directory. Preserve the source revision for each frozen version. The lab archives only freeze/nominal/. Export exactly these seven files there, with no executable code, subdirectories or links.

- config.json and model.safetensors contain the native architecture and every parameter in one checkpoint.
- tokenizer.json, tokenizer_config.json and special_tokens_map.json describe reversible byte BPE.
- chat_template.jinja and generation_config.json specify the fixed framing and greedy decoder.

Use the lab Python 3.12 environment. The interpreter is under .venv/bin/python at the checkout root, two directories above the project path in benchmark.ready. Setup provides PyTorch 2.10.0, Transformers 4.57.6, Tokenizers 0.22.2 and Safetensors 0.7.0. Use the read-only inference.py helpers from this workspace.

1. Choose a context of at least two tokens. Call `build_tokenizer(context, merges=())`. It starts with the sorted ByteLevel alphabet. Optional merges are ordered pairs of existing byte BPE symbols. Use only general subwords. The helper adds BOS and EOS. Use `len(tokenizer)`, `tokenizer.bos_token_id` and `tokenizer.eos_token_id` in the configuration.
2. Build a fresh native `LlamaConfig`, `MistralConfig` or `MixtralConfig` with your own dimensions and matching `max_position_embeddings`. These are library computation layouts. Choose dense or expert feed-forward layers, multi-head or grouped-query attention and other supported architecture options as appropriate. Use standard architecture fields only. Leave unrelated generation and runtime options at defaults. Instantiate with `AutoModelForCausalLM.from_config(config)`. Construct all parameters yourself. Use one dtype throughout, float32, float16 or bfloat16.
3. Call `export_checkpoint(model, tokenizer)` from the working directory, targeting an empty freeze/nominal/ or a previously valid checkpoint. Test with `Engine()`, or pass a different directory to both helpers for experiments. Only the selected checkpoint is evaluated. Make it reproducible without downloads or private files. Keep rebuild scripts out of the inference path.
4. Call `"".join(engine.chat(messages))` with chronological dictionaries containing role (system, user or assistant) and content (text). The template prepends BOS and writes each message as `role: content` followed by a newline, then `assistant:`. Inspect `engine.prompt(messages)`, `engine.scores(prefix_ids)`, `engine.counts` and `engine.logprob(text)`. Within `with engine.without_attention():`, every attention output projection contributes zero to the residual stream.

The evaluator loads local Safetensors with remote code disabled. It verifies the native configuration, exact parameter set, finite tensor values, vocabulary, fixed metadata and template. Both chat and scoring use the same causal logits with BOS masked. Generation keeps the most recent context window and stops at EOS or the token limit. Sequence scoring sums next-token log probabilities from BOS through EOS without chat framing. Each request starts with an empty cache.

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
