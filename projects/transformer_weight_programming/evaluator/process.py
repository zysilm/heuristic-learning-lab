"""Bound model traffic and keep the data, targets and benchmark code out of the model protocol."""

import contextlib
import json
import math
import os
import select
import signal
import subprocess
import sys
import time
from pathlib import Path

MEMORY = 4 << 30


def receive(stream, deadline):
    payload = bytearray()
    while len(payload) <= 1 << 20:
        remaining = deadline - time.monotonic()
        if remaining <= 0 or not select.select([stream], [], [], remaining)[0]:
            raise TimeoutError("Model exceeded the response deadline")
        chunk = os.read(stream.fileno(), 65536)
        if not chunk:
            raise RuntimeError("Model worker exited")
        payload.extend(chunk)
        if b"\n" in chunk:
            data = json.loads(payload)
            if isinstance(data, dict) and "error" in data:
                raise ValueError(f"Model rejected: {data['error']}")
            return data
    raise ValueError("Oversized worker message")


@contextlib.contextmanager
def worker(model, formal=False):
    """Reuse the loaded model while independently testing request isolation."""
    proc = subprocess.Popen(
        [sys.executable, "-IB", str(Path(__file__).with_name("worker.py"))],
        cwd=model,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL if formal else None,
        env={**os.environ, "OPENBLAS_NUM_THREADS": "1"},
        start_new_session=True,
    )
    try:
        stats = receive(proc.stdout, time.monotonic() + 120)
        if stats["peak_bytes"] > MEMORY:
            raise MemoryError("4 GiB model budget exceeded")
        stats.update(
            seconds=0, calls=0, generated_tokens=0, chat_seconds=0, tokens_per_second=0
        )

        def call(method, value):
            deadline = time.monotonic() + 60
            msg = memoryview((json.dumps([method, value]) + "\n").encode())
            while msg:
                if not select.select(
                    [], [proc.stdin], [], max(0, deadline - time.monotonic())
                )[1]:
                    raise TimeoutError("Model did not read input in time")
                msg = msg[os.write(proc.stdin.fileno(), msg[:4096]) :]
            answer, seconds, rss, generated = receive(proc.stdout, deadline)
            if method == "chat":
                if not isinstance(answer, str) or len(answer) > 65536:
                    raise ValueError("Invalid generated answer")
                stats["generated_tokens"] += generated
                stats["chat_seconds"] += seconds
                stats["tokens_per_second"] = stats["generated_tokens"] / max(
                    stats["chat_seconds"], 1e-9
                )
            elif method == "ablate":
                if type(answer) is not bool:
                    raise ValueError("Invalid contribution check")
            elif not math.isfinite(answer) or answer > 0:
                raise ValueError("Invalid sequence score")
            stats["seconds"] += seconds
            stats["calls"] += 1
            stats["peak_bytes"] = max(stats["peak_bytes"], rss)
            if stats["peak_bytes"] > MEMORY:
                raise MemoryError("4 GiB model budget exceeded")
            return answer

        yield call, stats
    finally:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
        proc.stdin.close()
        proc.stdout.close()
