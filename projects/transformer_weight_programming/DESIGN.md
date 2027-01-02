# Building a modern Transformer language model from scratch

This design is for project maintainers. Keep it outside the initial research workspace.

## Research question

Can heuristic learning and weight-space programming construct a modern autoregressive Transformer that generalizes to unfamiliar inputs without pretrained weights, backpropagation or gradient descent?

Investigate how the model combines existing capabilities to handle unfamiliar concepts, expressions and task combinations. The research agent may encode its existing knowledge through programs it writes. Distinguish knowledge written directly into weights, information acquired from the current context and reasoning about new problems. Independent evaluation measures progress toward the long-term capabilities of advanced general language models.

## Intended use

Describe the full application from the first round. The model should generate coherent text, follow instructions and track references, facts and corrections across turns. It should answer knowledge questions, learn rules and definitions from a few examples, apply them in novel combinations, reason logically and mathematically, and write code. Later phases increase difficulty while checking retention.

## First experiment

Before optimizing any benchmark, record the initial architecture, tokenizer, parameter budget, attention design, weight construction, decoding and rationale in FIRST.md. Then implement the complete numerical model and demonstrate free generation on unfamiliar prompts. Keep the original plan for comparison. Record actual parameter counts and limitations, and pass preflight before running benchmarks. Later redesigns are welcome.

## Architecture and methods

Use a modern decoder-only Transformer provided by the pinned Transformers library. The agent chooses the native computation layout, parameter count, depth, width, grouped-query or multi-head attention, context length, dense or expert feed-forward layers, embedding sharing and weight programming methods. It may shrink, expand, migrate selected parameters or rebuild at any point. At each resume, reconsider whether the model and construction method can scale to the full task. Preserve useful mechanisms based on evidence from unfamiliar inputs. Explore which representations, memory mechanisms and generalizations can be implemented by writing numerical parameters directly.

The primary research question concerns weight construction within these layouts. The inference runtime, greedy decoding, role framing and byte-level tokenizer pipeline are fixed. The agent can define ordinary subword merges from scratch. These constraints make it possible to review the learned behavior of the same model independently of construction code.

## Materials and constraints

Provide local tensor, serialization and profiling tools, native Transformer computation, checkpoint export, development feedback, independent evaluation, resource measurement and an interactive playground. The researcher creates its own experiments, parameter generation methods and reproducible build process.

Exclude pretrained tokenizers, model configurations and weights, teacher answers, reference solutions and historical submissions from the initial environment. Research and deployment run offline without other models or external intelligence services. Use only approved local materials, agent-generated content and experiment feedback. Setup supplies a verified 200 MB WikiText training excerpt for optional offline research. The researcher chooses whether and how to use it.

Allow direct assignment, non-gradient statistical fitting, corpus statistics, forward passes and activation analysis of the agent’s own models. This permission draws on the weight construction methods in [A Systematic Study into Weight-Space Programming, section 3.4](https://arxiv.org/html/2612.48142v1). Keep the architecture and scale open within the supported layouts. Distillation, backpropagation, gradient descent and estimated gradient updates are prohibited, including through general-purpose libraries.

The research agent chooses its working metrics and the order and frequency of experiments. No corpus prediction score determines acceptance. Each phase measures the capabilities of one checkpoint across the complete set of tasks. A reviewer should look for benchmark-specific behavior even if all thresholds pass.

## Delivery and interaction

Use Flexible mode (`artifact = "free"`). Freeze a complete local Hugging Face checkpoint in `freeze/nominal/`. Keep construction source, architecture notes and rebuild instructions separately in `research/`. The round archive contains the architecture configuration, Safetensors weights, tokenizer, fixed chat template and generation settings. See [TASK.md](workspace/TASK.md) for the exact contract.

Playground and evaluation load the same files offline with remote code disabled. Both use the same project driver and native causal model. Only numerical weights and validated configuration data enter the model loader. The project computes normalized sequence probabilities under causal masking and decodes replies greedily from the same logits. No task labels, benchmark names or solver selection signals enter this interface.

Reject task routing, independent solvers, prepared answer lookup, benchmark-specific tables and externally composed replies. The agent may encode general lexical and factual knowledge in weights. Evaluate each improvement on unrelated prompts and new combinations as well as cumulative suites.

## Evidence

Preflight checks interface consistency, context dependence, repeatability, nontrivial generation and sensitivity to attention ablation. A random model or a model that memorizes examples can pass these probes. A reviewer must inspect construction, tokenization, the actual decision path, examples and ablations before accepting any scientific claim. A procedural solver with a decorative attention layer is ineligible regardless of its scores.

- **Generalization.** After freezing, introduce fresh facts, random symbols, paraphrases and new combinations. Change one relationship, query order or prior fact at a time. Report familiar tasks, transfer and open conversation separately.
- **Model contribution.** Trace active layers and parameters. Replace or disable key components and inspect failures to distinguish copying, recall and inference. A score drop alone cannot establish general intelligence.
- **Cost.** Measure program and data size, expanded weights, nonzero parameters, peak memory, speed and context capacity. Set upper limits while leaving model size open.
- **Independence.** Keep hidden questions, baseline outputs and formal reports outside the research workspace. Match inputs and budgets for comparisons. Record agent completion and independent acceptance separately.

See [GOAL_DESIGN.md](GOAL_DESIGN.md) for the five phases and stopping conditions.
