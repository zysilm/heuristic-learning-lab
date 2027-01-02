"""Small random checkpoint for interface tests only. Never copied into the workspace."""

import torch
from transformers import AutoModelForCausalLM, LlamaConfig

from workspace.inference import build_tokenizer, export_checkpoint


def checkpoint(root, cls=LlamaConfig, *, tied=False, merges=()):
    tokenizer = build_tokenizer(128, merges)
    config = cls(
        vocab_size=len(tokenizer),
        bos_token_id=tokenizer.bos_token_id,
        eos_token_id=tokenizer.eos_token_id,
        hidden_size=16,
        intermediate_size=24,
        num_hidden_layers=1,
        num_attention_heads=2,
        num_key_value_heads=1,
        max_position_embeddings=tokenizer.model_max_length,
        tie_word_embeddings=tied,
    )
    with torch.random.fork_rng():
        torch.manual_seed(2)
        model = AutoModelForCausalLM.from_config(config)
    # Make the random attention contribution visible in the greedy probes.
    with torch.no_grad():
        model.model.layers[0].self_attn.o_proj.weight.mul_(50)
        if not tied:
            model.lm_head.weight[32 : tokenizer.eos_token_id].zero_()
    export_checkpoint(model, tokenizer, root)
    return model
