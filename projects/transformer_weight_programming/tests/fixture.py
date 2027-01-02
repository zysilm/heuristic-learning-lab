"""Synthetic ABI fixture for interface tests only. No language task or model implementation."""

import numpy as np

BOS, EOS, CONTEXT = 256, 257, 2048


def encode(text):
    return list(text.encode())


def decode(ids):
    return bytes(ids).decode(errors="replace")


def format_chat(messages):
    return "\n".join(m["role"] + " " + m["content"] for m in messages) + "\x00"


def parameters():
    return {"attention.stub": np.array([[1.0]])}


def forward(ids, weights):
    out = np.zeros(258)
    prev = ids[-1]
    if len(ids) >= 5 and ids[-5] == 0:
        out[EOS] = 4
    else:
        out[97 + sum(ids) % 26] = 2 * weights["attention.stub"][0, 0]
        out[65 + prev % 26] = 1
    return out
