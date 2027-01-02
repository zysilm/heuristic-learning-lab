"""One trusted submission per worker. Only data for the current request enters the model."""

import contextlib
import hashlib
import json
import os
import resource
import secrets
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workspace"))
from inference import Engine


def peak():
    size = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return size if sys.platform == "darwin" else size * 1024


def fingerprint(engine):
    digest = hashlib.sha256()
    for name, value in sorted(engine.weights.items()):
        digest.update(repr((name, value.shape, value.dtype.str)).encode())
        digest.update(np.ascontiguousarray(value).view(np.uint8))
    return digest.hexdigest()


def disabled(engine):
    zeroed = dict(engine.weights)
    for name in engine.attention:
        zeroed[name] = np.broadcast_to(
            np.zeros((), engine.weights[name].dtype), engine.weights[name].shape
        )
    return zeroed


def changed(engine, method, value):
    """Check actual scored inputs, independently of admission probes."""
    if method == "logprob":
        regular = engine.logprob(value)
        original = engine.weights
        engine.weights = disabled(engine)
        try:
            return not bool(
                np.isclose(regular, engine.logprob(value), rtol=1e-7, atol=1e-8)
            )
        finally:
            engine.weights = original
    prefix = engine.prompt(value)
    zeroed = disabled(engine)
    for _ in range(8):
        token = int(engine.scores(prefix).argmax())
        if token != engine.scores(prefix, zeroed).argmax():
            return True
        if token == engine.eos:
            break
        prefix.append(token)
    return False


def preflight(engine):
    """Falsification probes only. Confirm the architecture and task paths by inspection."""
    original = fingerprint(engine)
    zeroed = disabled(engine)
    samples = []
    changes = 0
    tested = 0
    history_effect = False
    token = secrets.token_hex(4)
    previous = None
    for prompt in [
        f"Describe a river near {token}.",
        f"Invent a story about {token[::-1]}.",
        "How could I remember this name?",
    ]:
        messages = [{"role": "user", "content": prompt}]
        prefix = engine.prompt(messages)
        if previous is not None and len(prefix) >= 2:
            # Distinct histories ending in the same token.
            other = previous[:-1] + [prefix[-1]]
            history_effect |= not np.allclose(
                engine.scores(other), engine.scores(prefix), atol=1e-7
            )
        previous = prefix
        reply = "".join(engine.chat(messages))
        samples.append(
            {"input": prompt, "output": reply[:160], "tokens": engine.generated_tokens}
        )
        for _ in range(8):
            scores = engine.scores(prefix)
            candidate = int(scores.argmax())
            changes += int(candidate != engine.scores(prefix, zeroed).argmax())
            tested += 1
            if candidate == engine.eos:
                break
            prefix.append(candidate)
    if not history_effect:
        raise ValueError("Forward pass did not distinguish earlier context")
    if not changes:
        raise ValueError("Zeroing attention.* never changed a sampled greedy decision")
    if len({s["output"] for s in samples if s["output"].strip()}) < 2 or not any(
        s["tokens"] >= 3 and s["output"].strip() for s in samples
    ):
        raise ValueError("Need distinct nonempty replies and multi-token generation")
    text = "A small test " + token
    score = engine.logprob(text)
    engine.logprob("A different test")
    if engine.logprob(text) != score or fingerprint(engine) != original:
        raise ValueError("Score or parameters changed between requests")
    repeat = "".join(engine.chat([{"role": "user", "content": samples[0]["input"]}]))
    if repeat[:160] != samples[0]["output"]:
        raise ValueError("Generation changed between requests")
    return {
        "attention_changed": changes,
        "attention_trials": tested,
        "samples": samples,
        "attention_names": engine.attention,
        "weights_sha256": original,
    }


def main(out):
    start = time.monotonic()
    sys.path.insert(0, os.getcwd())
    import model

    engine = Engine(model)
    loaded = time.monotonic()
    probes = preflight(engine)
    info = {
        **engine.counts,
        "load_seconds": loaded - start,
        "check_seconds": time.monotonic() - loaded,
        "peak_bytes": peak(),
        "probe": probes,
    }
    print(json.dumps(info), file=out, flush=True)
    for line in sys.stdin:
        method, value = json.loads(line)
        start = time.monotonic()
        generated = 0
        if method == "ablate":
            response = changed(engine, *value)
        elif method == "chat":
            response = "".join(engine.chat(value))
            generated = engine.generated_tokens
        elif method == "logprob":
            response = engine.logprob(value)
        else:
            raise ValueError("Unknown request")
        print(
            json.dumps(
                [response, time.monotonic() - start, peak(), generated], allow_nan=False
            ),
            file=out,
            flush=True,
        )


if __name__ == "__main__":
    with os.fdopen(os.dup(1), "w") as out, contextlib.redirect_stdout(sys.stderr):
        os.dup2(2, 1)
        try:
            main(out)
        except Exception as exc:
            print(json.dumps({"error": str(exc)[:500]}), file=out, flush=True)
            raise
