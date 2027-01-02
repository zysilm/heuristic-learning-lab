"""Offline checkpoint export and shared causal inference for protocol 4."""

import json
import math
import os
import tempfile
from contextlib import contextmanager
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

import torch
from safetensors import safe_open
from tokenizers import Tokenizer, decoders, models, pre_tokenizers
from transformers import (
    AutoModelForCausalLM,
    GenerationConfig,
    LlamaConfig,
    MistralConfig,
    MixtralConfig,
    PreTrainedTokenizerFast,
)

MAX_TOKENS = 512
MAX_CHARS = 65536
CONFIGS = {cls.model_type: cls for cls in (LlamaConfig, MistralConfig, MixtralConfig)}
TEMPLATE = (
    "{{ bos_token }}{% for m in messages %}"
    "{{ m['role'] + ': ' + m['content'] + '\\n' }}{% endfor %}"
    "{% if add_generation_prompt %}{{ 'assistant:' }}{% endif %}"
)
FILES = {
    "config.json",
    "model.safetensors",
    "generation_config.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "special_tokens_map.json",
    "chat_template.jinja",
}


def build_tokenizer(context, merges=()):
    """Make a reversible byte BPE. Only ordinary adjacent symbol merges vary."""
    vocab = {c: i for i, c in enumerate(sorted(pre_tokenizers.ByteLevel.alphabet()))}
    pairs = []
    for left, right in merges:
        symbol = left + right
        if left not in vocab or right not in vocab or symbol in vocab:
            raise ValueError("Invalid byte BPE merge")
        vocab[symbol] = len(vocab)
        pairs.append((left, right))
    backend = Tokenizer(models.BPE(vocab=vocab, merges=pairs))
    backend.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
    backend.decoder = decoders.ByteLevel()
    tokenizer = PreTrainedTokenizerFast(
        tokenizer_object=backend,
        bos_token="<|bos|>",
        eos_token="<|eos|>",
        model_max_length=context,
        model_input_names=["input_ids", "attention_mask"],
        chat_template=TEMPLATE,
    )
    if len(tokenizer) != len(vocab) + 2:
        raise ValueError("Reserved token in merge vocabulary")
    return tokenizer


def generation_config(tokenizer):
    return GenerationConfig(
        bos_token_id=tokenizer.bos_token_id,
        eos_token_id=tokenizer.eos_token_id,
        pad_token_id=tokenizer.eos_token_id,
        suppress_tokens=[tokenizer.bos_token_id],
        max_new_tokens=MAX_TOKENS,
    )


def export_checkpoint(model, tokenizer, directory="freeze/nominal"):
    """Serialize a researcher-supplied native model without saving build code."""
    model.generation_config = generation_config(tokenizer)
    model.save_pretrained(directory, safe_serialization=True)
    tokenizer.save_pretrained(directory)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Provide a local checkpoint directory")
    entries = list(root.iterdir())
    if {p.name for p in entries} != FILES or any(
        p.is_symlink() or not p.is_file() for p in entries
    ):
        raise ValueError("Expected only the seven checkpoint files in TASK.md")
    if (
        sum(p.stat().st_size for p in entries if p.name != "model.safetensors")
        > 512 << 20
    ):
        raise ValueError("Checkpoint metadata exceeds 512 MiB")

    data = read_json(root / "config.json")
    cls = CONFIGS.get(data.get("model_type"))
    if not cls or data.get("architectures") != [
        cls.__name__.removesuffix("Config") + "ForCausalLM"
    ]:
        raise ValueError("Use a supported native causal decoder")
    allowed = set(cls().to_diff_dict()) | {"architectures", "dtype"}
    if extra := data.keys() - allowed:
        raise ValueError(f"Unsupported configuration fields: {sorted(extra)}")
    if data.get("dtype") not in {"float32", "float16", "bfloat16"}:
        raise ValueError("Use one supported floating point dtype")
    context = data["max_position_embeddings"]
    if type(context) is not int or context < 2:
        raise ValueError("Invalid context length")
    # Rebuild all metadata from merges. No submitted templates, processors,
    # normalization rules or generation instructions run during validation.
    tokenizer = build_tokenizer(
        context, read_json(root / "tokenizer.json")["model"]["merges"]
    )
    if (data["vocab_size"], data["bos_token_id"], data["eos_token_id"]) != (
        len(tokenizer),
        tokenizer.bos_token_id,
        tokenizer.eos_token_id,
    ):
        raise ValueError("Model vocabulary and boundary IDs must match the tokenizer")
    with tempfile.TemporaryDirectory() as tmp:
        tokenizer.save_pretrained(tmp)
        generation_config(tokenizer).save_pretrained(tmp)
        for expected in Path(tmp).iterdir():
            actual = root / expected.name
            read = read_json if expected.suffix == ".json" else Path.read_bytes
            if read(actual) != read(expected):
                raise ValueError(f"Nonstandard {actual.name}. Use export_checkpoint.")
    check_layout(cls.from_dict(data), root / "model.safetensors")
    return tokenizer


def check_layout(config, path):
    # Check shapes on the meta device before the library can allocate or
    # randomly initialize missing weights based on the submitted dimensions.
    with safe_open(path, framework="pt") as saved:
        if not 0 < config.num_hidden_layers <= len(saved.keys()):
            raise ValueError("Invalid layer count for this checkpoint")
        if getattr(config, "num_local_experts", 1) * config.num_hidden_layers > len(
            saved.keys()
        ):
            raise ValueError("Invalid expert count for this checkpoint")
        with torch.device("meta"):
            layout = AutoModelForCausalLM.from_config(config)
        expected = dict(layout.named_parameters())
        if set(saved.keys()) != expected.keys():
            raise ValueError("Checkpoint must contain exactly the named parameters")
        for name, parameter in expected.items():
            tensor = saved.get_tensor(name)
            if tensor.shape != parameter.shape or tensor.dtype != config.dtype:
                raise ValueError(f"Incorrect shape or dtype: {name}")


class Engine:
    """Load only local standard tensors. Never add the submission to sys.path."""

    def __init__(self, directory="freeze/nominal"):
        root = Path(directory).absolute()
        self.tokenizer = validate(root)
        torch.set_num_threads(1)
        self.model, info = AutoModelForCausalLM.from_pretrained(
            root,
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True,
            dtype="auto",
            output_loading_info=True,
        )
        if any(info.values()):
            raise ValueError(
                f"Incomplete or incompatible checkpoint: {str(info)[:300]}"
            )
        self.model.eval().requires_grad_(False)
        self.bos = self.tokenizer.bos_token_id
        self.eos = self.tokenizer.eos_token_id
        self.context = self.tokenizer.model_max_length
        self.weights = dict(self.model.named_parameters())
        self.attention = []
        self.counts = {
            "context": self.context,
            "parameters": 0,
            "weight_bytes": 0,
            "nonzero_parameters": 0,
        }
        # Transformers can silently initialize missing tensors, rename keys,
        # cast dtypes or re-tie weights. Require the exact native storage layout.
        with safe_open(root / "model.safetensors", framework="pt") as saved:
            if set(saved.keys()) != self.weights.keys():
                raise ValueError("Checkpoint must contain exactly the named parameters")
            for name, value in self.weights.items():
                source = saved.get_tensor(name)
                if source.dtype != value.dtype or not torch.equal(value, source):
                    raise ValueError(f"Loaded parameter differs from export: {name}")
                if not torch.isfinite(value).all():
                    raise ValueError(f"Nonfinite parameter: {name}")
                count = int(value.count_nonzero())
                self.counts["parameters"] += value.numel()
                self.counts["weight_bytes"] += value.nbytes
                self.counts["nonzero_parameters"] += count
                if name.endswith(".self_attn.o_proj.weight") and count:
                    self.attention.append(name)
        if not self.attention:
            raise ValueError("Expected nonzero attention output projections")

    @contextmanager
    def without_attention(self):
        """Remove every attention contribution just before the residual add."""
        handles = []
        try:
            for layer in self.model.model.layers:
                handles.append(
                    layer.self_attn.o_proj.register_forward_hook(
                        lambda module, args, out: torch.zeros_like(out)
                    )
                )
            yield
        finally:
            for handle in handles:
                handle.remove()

    def tokens(self, text):
        ids = self.tokenizer.encode(
            text, add_special_tokens=False, split_special_tokens=True, verbose=False
        )
        if self.tokenizer.decode(ids) != text:
            raise ValueError("Tokenizer must round-trip the input")
        return ids

    def prompt(self, messages):
        return self.tokenizer.apply_chat_template(
            messages,
            tokenize=True,
            add_generation_prompt=True,
            tokenizer_kwargs={"verbose": False},
        )

    @torch.inference_mode()
    def _forward(self, ids, cache=None, *, all_positions=False, use_cache=False):
        result = self.model(
            input_ids=torch.tensor([ids], dtype=torch.long),
            past_key_values=cache,
            use_cache=use_cache,
            logits_to_keep=0 if all_positions else 1,
        )
        logits = result.logits[0].double()
        if not torch.isfinite(logits).all():
            raise ValueError("Nonfinite logits")
        logits[:, self.bos] = -torch.inf
        return logits, result.past_key_values

    def scores(self, prefix):
        logits, _ = self._forward(prefix[-self.context :])
        return (logits[-1] - logits[-1].max()).numpy()

    def logprob(self, text):
        ids = [self.bos, *self.tokens(text), self.eos]
        # Causal masking scores the first window together. Each subsequent
        # position restarts at the same rolling context boundary as generation.
        n = min(len(ids) - 1, self.context)
        logits, _ = self._forward(ids[:n], all_positions=True)
        total = logits.log_softmax(-1)[range(n), ids[1 : n + 1]].sum().item()
        for i in range(n + 1, len(ids)):
            logits, _ = self._forward(ids[i - self.context : i])
            total += logits.log_softmax(-1)[0, ids[i]].item()
        if not math.isfinite(total) or total > 0:
            raise ValueError("Invalid sequence log probability")
        return total

    def chat(self, messages):
        self.generated_tokens = 0
        ids = self.prompt(messages)[-self.context :]
        generated = []
        emitted = decoded = ""
        cache = None
        for _ in range(MAX_TOKENS):
            logits, cache = self._forward(
                ids if cache is None else ids[-1:], cache, use_cache=True
            )
            token = int(logits[-1].argmax())
            self.generated_tokens += 1
            if token == self.eos:
                break
            ids.append(token)
            if len(ids) > self.context:
                ids = ids[-self.context :]
                cache = None
            generated.append(token)
            decoded = self.tokenizer.decode(generated)
            if len(decoded) > MAX_CHARS:
                raise ValueError("Oversized decoded text")
            if not decoded.startswith(emitted):
                raise ValueError("Decode must preserve already emitted text")
            stable = decoded.rstrip("\ufffd")
            if len(stable) > len(emitted):
                yield stable[len(emitted) :]
                emitted = stable
        if len(decoded) > len(emitted):
            yield decoded[len(emitted) :]
