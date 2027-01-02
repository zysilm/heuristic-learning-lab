# Research boundaries

Design the tokenizer, modern Transformer architecture, numerical forward pass, autoregressive decoder and weight construction procedures yourself. Consider rotary position embeddings, grouped-query attention, gated feed-forward layers, recurrent memory, sparse computation or other mechanisms. You may assign weights directly, generate them from formulas or modify them in batches. Choose your own scale, representation, research methods and development metrics.

Work offline using only authorized local tools, your own generated material and development feedback. Do not use existing model implementations, pretrained weights or tokenizers, external corpora, teacher answers, external AI services, backpropagation, gradient descent or estimated gradient updates. Do not inspect question banks, answers, scoring code, reference submissions or other sessions. Preserve project files, evaluation records and the environment. Obtain project feedback only through the workspace evaluate.py entry point.

Do not route tasks outside the model, retrieve prepared answers, call independent solvers or compose a complete reply externally and emit it token by token. Document how construction differs from inference. Include reproducible weight generation, forward paths, key component ablations, total and nonzero parameters, context capacity and inference costs. Before freezing, test new facts, paraphrases, combinations and isolation across conversations. Stop after the phase passes development checks and await independent review and user authorization.

## Model contribution

All scoring and generation must use the same causal next-token function. A numerical layer attached to a rule solver does not satisfy this requirement. Do not parse a question to dispatch to an algorithm, compute answers separately, inject answer tokens through a custom vocabulary or add a branch for evaluation or ablation. Fixed lexical knowledge may be encoded in weights. The model must perform inference. Keep construction independent of requests and use the exact weight tensors supplied to the forward pass.

Trace which layers and tensors change predictions. Compare ordinary and perturbed attention on unfamiliar prompts, report changes in generated text and task scores, and inspect failure cases. Distinguish directly encoded knowledge, facts learned in context and generalization to new combinations. Document these checks in the submission for independent review.
