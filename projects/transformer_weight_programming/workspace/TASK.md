# Build a general autoregressive Transformer

Read RULES.md and phases/phase1/GOAL.md before designing the model. Begin with Phase 1 only. On every resume, follow RESUME.md. One model must retain every acquired capability. Choose the architecture within the supported decoder families, parameter count, weight construction language, research methods and development metrics.

## First experiment

1. Before coding or scoring, write FIRST.md in the working directory. Record your initial architecture, parameter estimate, tokenizer, attention mechanism, weight construction, memory strategy, decoding and rationale. Keep this initial decision intact. Document later changes in PROGRESS.md.
2. Develop a reusable weight construction method. Build a complete numerical Transformer with working attention and export its checkpoint. Verify it by generating text for several unrelated new prompts. Record prompts, outputs, exact parameter counts, context and limitations. Demonstrate which changing inputs alter predictions.
3. Run `python3 evaluate.py --preflight`. Resolve failures before any benchmark work. Use your own checks to trace how the model obtains its predictions. A passing mechanical check alone cannot establish that the architecture meets the research rules.
4. Investigate the whole authorized phase together. Choose your own research sequence and diagnostics. Keep the model functional as you improve it. You may rebuild the entire model. Repeat preflight and all applicable checks after a redesign.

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

## Research materials

The optional research corpus is an excerpt of WikiText-103 raw training text from Wikipedia contributors, distributed by Salesforce under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). The first 200 MB of nonblank rows are retained through the last complete row. Read train.txt.gz locally as UTF-8. Keep it outside submissions and preserve attribution and license terms for derivatives.

```python
import gzip

with gzip.open("train.txt.gz", "rt", encoding="utf-8") as corpus:
    first_line = next(corpus)
```

Choose your own feedback measures and how often to evaluate. Use unfamiliar examples to distinguish improvements in general language ability from progress specific to a benchmark. When gains narrow, reconsider the underlying representation, scale and construction algorithm. You may migrate selected tensors or replace the entire model. Preserve the evidence behind that decision.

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

Run from the working directory. Substitute the authorized phase number.

```sh
python3 evaluate.py --preflight
python3 evaluate.py --phase 1 --benchmark blimp --limit 20
python3 evaluate.py --phase 1 --all
```

Single suites, BBH and limited samples provide diagnostics only. A complete phase check evaluates one checkpoint against all current and earlier requirements, including earlier retrieval lengths and generated task variants. Each score must reach its unrounded threshold and remain within two percentage points of its historical best passing score or improve on it. Keep .evaluation intact.

The full check reloads the submission and repeats sampled requests. Disabling attention must affect sampled predictions in each applicable group. The groups are BLiMP with CLiMP, bAbI with each retrieval length, composition with counterfactual reasoning at each difficulty, knowledge, math with code, instruction following with Multi-IF, tool calls and each integrated task variant. Missing evidence requires review.

Save recoverable versions outside the submission. Record the phase, digest, report path, resources, construction steps, failures, open generation quality and next step in PROGRESS.md. Verify a clean rebuild and confirm the selected checkpoint passes the cumulative check. Freeze and stop for independent review. If blocked or over budget, preserve the strongest recoverable version and explain the blocker. Advance only after independent acceptance and user authorization.

## Local scoring

- Sentence pairs require a strictly higher summed log probability for the correct sentence. bAbI uses a macro average across tasks. Single-key retrieval uses approximate character lengths.
- Composition and retrieval are individual tasks. Counterfactual and integrated tasks require both variants of each pair to succeed. Earlier phase requirements remain in force.
- Answer multiple-choice questions with the letter alone. Return only final LaTeX for math. Scoring normalizes whitespace, outer dollar signs and boxed wrappers. Python code runs in separate timed checks.
- Instruction tasks evaluate supported constraints. Multi-IF requires three successful turns. For each instruction suite, the raw pass rate on the intended prompts must exceed the rate on mismatched prompts by at least 10 percentage points. The evaluator tests up to 16 shuffled assignments of the same replies before deduplication. Within each instruction suite, identical normalized successful responses (or three-turn response sequences) earn credit once, ignoring case and collapsing whitespace. Tool calls use only the requested JSON. Do not invoke real tools.

## Resource envelope

There is no fixed file size limit on model.safetensors. Check available disk space before expanding the model and allow for checkpoint copies and round archives. Use at most 512 MiB of checkpoint metadata, 4 GiB peak model memory, 120 seconds for startup and preflight, 60 seconds per evaluation response, 512 generated tokens and 65,536 reply characters. Keep temporary experiments and saved versions together within 2 GiB in the working directory, excluding Safetensors weight files. Prefer reconstruction from compact programs. Track disk and wall time in PROGRESS.md. Respect any user-specified tighter limits.
