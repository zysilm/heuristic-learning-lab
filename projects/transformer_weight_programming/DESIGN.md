# Building a modern Transformer language model from scratch

This design is for project maintainers. Keep it outside the initial research workspace.

## Research question

Can heuristic learning and weight-space programming construct a modern autoregressive Transformer that generalizes to unfamiliar inputs without pretrained weights, external training corpora, backpropagation or gradient descent?

Investigate how the model combines existing capabilities to handle unfamiliar concepts, expressions and task combinations. The research agent may encode its existing knowledge through programs it writes. Distinguish knowledge written directly into weights, information acquired from the current context and reasoning about new problems. Independent evaluation measures progress toward the long-term capabilities of advanced general language models.

## Intended use

Describe the full application from the first round. The model should generate coherent text, follow instructions and track references, facts and corrections across turns. It should answer knowledge questions, learn rules and definitions from a few examples, apply them in novel combinations, reason logically and mathematically, and write code. Later phases increase difficulty while checking retention.

## First experiment

Before optimizing any benchmark, record the initial architecture, tokenizer, parameter budget, attention design, weight construction, decoding and rationale in FIRST.md. Then implement the complete numerical model and demonstrate free generation on unfamiliar prompts. Keep the original plan for comparison. Record actual parameter counts and limitations, and pass preflight before beginning Level 1. Later redesigns are welcome.

## Architecture and methods

Use a modern Transformer. Explore efficient computation, memory, internal representations and scalable inference. Possible techniques include rotary position embeddings, gated feed-forward networks, grouped-query attention, sparse or linear attention, recurrent memory, mixtures of experts and cross-layer parameter sharing.

The agent designs the tokenizer, network, parameter representation, weight construction, memory and inference engine. It chooses methods, development metrics and model size within the resource budget. It may shrink, expand or rebuild at any point. Investigate which mechanisms work when writing weights directly.

## Materials and constraints

Provide general numerical, tensor, serialization and profiling tools as available, a conversation protocol, development feedback, independent evaluation, resource measurement and an interactive playground. The agent creates its own experiments, implementation, weight generator, optimizations and reproducible offline submission.

Exclude existing language model implementations, pretrained tokenizers or weights, external training corpora, teacher answers, reference solutions and historical submissions from the initial environment. Research and deployment run offline without other models or external intelligence services. Use only approved local materials, agent-generated content and experiment feedback.

Direct parameter assignment and programmatic construction with formulas or loops are allowed. Backpropagation, gradient descent and estimated gradient updates are prohibited, including through general-purpose libraries.

## Delivery and interaction

Use Flexible mode (`artifact = "free"`). Freeze the selected version in `freeze/nominal/` with all specialized files required to load or reconstruct it in a clean environment. Internal structure, language and storage format remain open. See [TASK.md](workspace/TASK.md) for the interface.

Playground and evaluation use the same ordered conversation input and next-reply interface. The project driver computes normalized sequence probabilities and greedy generation from a single submitted next-token function. It never supplies the target token to that function. The agent provides its tokenizer, prompt serializer, numerical parameters and forward implementation. A NumPy view of the weights supports measurement and controlled ablation while storage remains flexible. Support new conversations, follow-ups and historical versions. Supply no task labels, benchmark names or solver selection signals.

Generate replies through tokenization, numerical Transformer inference and autoregressive decoding. Keep construction separate from request handling. Allow inference optimizations while excluding external task routing, independent solvers, prepared answer lookup and externally composed replies emitted token by token.

## Evidence

Preflight checks interface consistency, context dependence, repeatability, nontrivial generation and sensitivity to attention ablation. A synthetic program could pass these probes. A reviewer must inspect construction, tokenization, the actual decision path, examples and ablations before accepting any scientific claim. A procedural solver with a decorative attention layer is ineligible regardless of its scores.

- **Generalization.** After freezing, introduce fresh facts, random symbols, paraphrases and new combinations. Change one relationship, query order or prior fact at a time. Report familiar tasks, transfer and open conversation separately.
- **Model contribution.** Trace active layers and parameters. Replace or disable key components and inspect failures to distinguish copying, recall and inference. A score drop alone cannot establish general intelligence.
- **Cost.** Measure program and data size, expanded weights, nonzero parameters, peak memory, speed and context capacity. Set upper limits while leaving model size open.
- **Independence.** Keep hidden questions, baseline outputs and formal reports outside the research workspace. Match inputs and budgets for comparisons. Record agent completion and independent acceptance separately.

See [GOAL_DESIGN.md](GOAL_DESIGN.md) for the five phases and stopping conditions.
