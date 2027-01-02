"""One causal distribution for conversation and scoring. This file is project infrastructure."""

import math
import operator

import numpy as np

MAX_TOKENS = 512
MAX_CHARS = 65536


def _index(value):
    if isinstance(value, (bool, np.bool_)):
        raise TypeError("Boolean token ID")
    return operator.index(value)


class Engine:
    """Load one immutable set of numerical parameters and execute the submitted forward pass."""

    def __init__(self, model):
        self.model = model
        if not all(
            hasattr(model, k)
            for k in (
                "BOS",
                "EOS",
                "CONTEXT",
                "parameters",
                "forward",
                "format_chat",
                "encode",
                "decode",
            )
        ):
            raise ValueError(
                "Model must implement the causal inference interface in TASK.md"
            )
        self.bos, self.eos, self.context = map(
            _index, (model.BOS, model.EOS, model.CONTEXT)
        )
        if min(self.bos, self.eos) < 0 or self.bos == self.eos or self.context < 2:
            raise ValueError("Invalid BOS, EOS or CONTEXT")
        self.weights = model.parameters()
        if not isinstance(self.weights, dict) or not self.weights:
            raise ValueError("Expected a nonempty parameter dictionary")
        self.attention = []
        self.generated_tokens = 0
        self.vocab = None
        self.counts = {
            "context": self.context,
            "parameters": 0,
            "weight_bytes": 0,
            "nonzero_parameters": 0,
        }
        for name, value in self.weights.items():
            if (
                not isinstance(name, str)
                or not name
                or not isinstance(value, np.ndarray)
            ):
                raise ValueError("Expected named NumPy tensors")
            if value.dtype.kind not in "iuf" or not np.isfinite(value).all():
                raise ValueError(f"{name} must be finite and real")
            value.flags.writeable = False
            count = int(np.count_nonzero(value))
            self.counts["parameters"] += value.size
            self.counts["weight_bytes"] += value.nbytes
            self.counts["nonzero_parameters"] += count
            if name.startswith("attention.") and count:
                self.attention.append(name)
        if not any(self.weights[k].ndim >= 2 for k in self.attention):
            raise ValueError("Expected nonzero attention.* matrices")

    def tokens(self, text):
        ids = [_index(x) for x in self.model.encode(text)]
        if (
            (text and not ids)
            or self.bos in ids
            or self.eos in ids
            or any(i < 0 for i in ids)
        ):
            raise ValueError("Invalid text token IDs")
        if self.model.decode(ids) != text:
            raise ValueError("Tokenizer must round-trip the input")
        return ids

    def prompt(self, messages):
        parts = [m["content"] for m in messages]
        text = self.model.format_chat([dict(m) for m in messages])
        if not isinstance(text, str):
            raise TypeError("format_chat must return text")
        pos = 0
        for part in parts:
            idx = text.find(part, pos)
            if idx < 0:
                raise ValueError("format_chat must preserve messages in order")
            pos = idx + len(part)
        return [self.bos, *self.tokens(text)]

    def scores(self, prefix, weights=None):
        """Raw logits on a bounded prefix. Never pass the evaluator's method or target."""
        ids = prefix[-self.context :]
        raw = np.asarray(
            self.model.forward(ids, dict(self.weights if weights is None else weights))
        )
        if raw.ndim != 1 or raw.dtype.kind not in "iuf":
            raise ValueError("forward must return one real vector")
        if self.vocab is None:
            self.vocab = len(raw)
        if len(raw) != self.vocab or max(self.bos, self.eos, max(ids)) >= self.vocab:
            raise ValueError("Inconsistent vocabulary or invalid input ID")
        scores = raw.astype(np.float64, copy=True)
        scores[self.bos] = -np.inf
        high = scores.max()
        if not math.isfinite(high):
            raise ValueError("Invalid logits or no available next token")
        scores -= high
        return scores

    def logprob(self, text):
        ids = [self.bos, *self.tokens(text), self.eos]
        total = 0.0
        for i, target in enumerate(ids[1:], 1):
            values = self.scores(ids[max(0, i - self.context) : i])
            if target >= self.vocab:
                raise ValueError("Target outside vocabulary")
            total += float(values[target]) - math.log(float(np.exp(values).sum()))
        if not math.isfinite(total) or total > 0:
            raise ValueError("Invalid sequence log probability")
        return total

    def chat(self, messages):
        self.generated_tokens = 0
        ids = self.prompt(messages)
        generated = []
        emitted = ""
        for _ in range(MAX_TOKENS):
            token = int(self.scores(ids).argmax())
            self.generated_tokens += 1
            if token == self.eos:
                break
            ids.append(token)
            generated.append(token)
            decoded = self.model.decode(list(generated))
            if not isinstance(decoded, str) or len(decoded) > MAX_CHARS:
                raise ValueError("Invalid or oversized decoded text")
            if not decoded.startswith(emitted):
                raise ValueError("Decode must preserve already emitted text")
            # A byte tokenizer may have a trailing incomplete code point.
            stable = decoded.rstrip("\ufffd")
            if len(stable) > len(emitted):
                yield stable[len(emitted) :]
                emitted = stable
        if generated and len(decoded) > len(emitted):
            yield decoded[len(emitted) :]
