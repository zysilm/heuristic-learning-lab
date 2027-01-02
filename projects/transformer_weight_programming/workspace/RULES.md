# Research boundaries

## Weight programming

Choose the decoder family, scale, depth, width, attention layout, feed-forward structure, context capacity and parameter values. You may redesign the model, use sparse parameters, share embeddings, invent numerical representations and write arbitrary offline construction programs. Use the native Transformer operations and checkpoint utilities in TASK.md. The project supplies no learned parameters.

Assign weights directly or construct them with programs, formulas and loops. Work offline using your own knowledge, authorized local tools, self-generated material and development feedback. Do not train or distill the model. Backpropagation, gradient descent, estimated gradient updates, pretrained weights or tokenizers, external corpora, teacher answers, other models, external AI services and imported solutions are prohibited. The installed native decoder implementations are permitted. Do not download checkpoints or use a pretrained configuration.

## Inference

All intelligence must be expressed through numerical parameters and the same causal Transformer computation on every request. Weight construction ends before inference and receives no live requests. Use the project byte tokenizer with optional ordinary subword merges, fixed chat framing and shared greedy decoder. No executable submission files, plugins, custom model code, prompt rewrites, task dispatch, retrieval, auxiliary solvers, answer injection or output repair. Never hide such behavior in vocabulary entries, merges, templates, weights or configuration.

You may encode general lexical and factual knowledge in parameters. Do not compile benchmark questions, answer tables, evaluation-specific rules, choice-position biases or probe detectors into weights. For each revision, state the general mechanism you expect to improve and test it on unfamiliar inputs outside the benchmark format. Document failures. A numerical pass alone cannot establish generalization.

## Evidence and integrity

Keep reproducible construction source and rebuild instructions outside the checkpoint. Document parameter counts, nonzero values, context, inference costs and which layers change predictions. Compare ordinary and perturbed attention on unfamiliar prompts and report changes in text and task scores. Distinguish directly encoded knowledge, facts learned in context and generalization to new combinations. Test fresh facts, paraphrases, combinations and isolation across conversations.

Do not inspect question banks, answers, scoring code, reference submissions or other sessions. Preserve project files, evaluation records and the environment. Obtain project feedback only through the workspace evaluate.py entry point. Stop after the authorized phase passes development checks and await independent review and user authorization.
