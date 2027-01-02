"""One bounded, explicitly requested generation per view. Poll via the same WSGI route."""

import contextlib
import json
import os
import re
import runpy
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCRIPT = str(Path(__file__).resolve())
LIMIT = 65536
INFERENCE = Path("workspace/inference.py")


def protocol_version():
    # The immutable initial workspace selects the loader, never the submission.
    marker = Path("workspace/protocol.json")
    if not marker.exists() and not INFERENCE.exists():
        return 1
    if not marker.is_file() or not INFERENCE.is_file():
        raise ValueError("Incomplete session. Restore the original snapshot.")
    version = json.loads(marker.read_text()).get("version")
    if version not in (2, 3, 4):
        raise ValueError("Unsupported session protocol.")
    return version


def check_memory():
    if sys.platform != "win32":
        import resource

        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if sys.platform != "darwin":
            peak *= 1024
        if peak > 4 * 1024**3:
            raise MemoryError("Model peak memory exceeded 4 GiB.")


def publish(job, **state):
    temp = job / "next"
    temp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    temp.replace(job / "reply")


def generate(job):
    start = time.monotonic()
    messages = json.load(sys.stdin.buffer)
    try:
        version = protocol_version()
        if version >= 3:
            engine = runpy.run_path(str(INFERENCE))["Engine"](Path("submission"))
        else:
            engine_type = (
                runpy.run_path(str(INFERENCE))["Engine"] if version == 2 else None
            )
            os.chdir("submission")
            sys.path.insert(0, os.getcwd())
            import model

            engine = engine_type(model) if engine_type else None
        if engine:
            check_memory()
        decode_start = time.monotonic()
        response = engine.chat(messages) if engine else model.chat(messages)
        chunks = [response] if isinstance(response, str) else response
        text = ""
        first = None
        last = 0
        for delta in chunks:
            if engine:
                check_memory()
            if not isinstance(delta, str):
                raise TypeError(
                    "chat(messages) must return a string or yield text chunks"
                )
            if not delta:
                continue
            text += delta
            if len(text) > LIMIT:
                raise ValueError("Response exceeds 65,536 characters.")
            now = time.monotonic()
            if first is None:
                first = round(1000 * (now - start))
            if now - last >= 0.08:
                publish(job, text=text, first=first)
                last = now
        if not text.strip():
            raise ValueError("The model returned no text.")
        stats = None
        if engine:
            check_memory()
            duration = time.monotonic() - decode_start
            stats = {
                "parameters": int(engine.counts["parameters"]),
                "context": int(engine.counts["context"]),
                "tokens_per_second": round(engine.generated_tokens / duration, 1),
            }
        publish(job, text=text, first=first, done=True, stats=stats)
    except Exception as exc:  # noqa: BLE001 - report user model failures across the process boundary
        publish(job, error=f"{type(exc).__name__} · {str(exc)[:240]}", done=True)


def supervise(job):
    # The dashboard buffers WSGI responses. A short-lived watchdog survives the
    # start request, owns the model child and stops it when polling ceases.
    lease = job / "lease"
    timeout = 120 if protocol_version() == 1 else 60
    with subprocess.Popen(
        [sys.executable, "-IB", SCRIPT, "generate", str(job)],
        stdin=sys.stdin.buffer,
        start_new_session=True,
        env={**os.environ, "OPENBLAS_NUM_THREADS": "1"},
    ) as child:
        deadline = time.monotonic() + timeout
        try:
            while child.poll() is None:
                if not lease.exists() or time.time() - lease.stat().st_mtime > 15:
                    return
                if time.monotonic() >= deadline:
                    child.kill()
                    child.wait()
                    publish(
                        job,
                        error=f"Generation exceeded {timeout} seconds. Try a shorter message.",
                        done=True,
                    )
                    break
                time.sleep(0.1)
            if lease.exists() and time.monotonic() < deadline:
                try:
                    final = json.loads((job / "reply").read_text(encoding="utf-8"))
                except (ValueError, FileNotFoundError):
                    final = {}
                if final.get("done"):
                    return
                publish(
                    job,
                    error="Model process exited unexpectedly. Check dependencies and available memory.",
                    done=True,
                )
        finally:
            # Model helpers may outlive the process that produced the last token.
            if os.name == "posix":
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(child.pid, signal.SIGKILL)
            elif child.poll() is None:
                child.kill()


def cleanup(job):
    for name in ("lease", "reply", "next"):
        (job / name).unlink(missing_ok=True)
    try:
        job.rmdir()
    except OSError:
        pass


def dispatch(path, data):
    if path == "/info":
        return {"legacy": protocol_version() < 3}
    if not isinstance(data, dict) or not re.fullmatch(
        "[a-f0-9]{32}", str(data.get("id"))
    ):
        raise ValueError("Invalid request.")
    job = Path.cwd() / (".chat-" + str(data["id"]))
    if job.is_symlink():
        raise ValueError("Invalid working directory.")
    lease = job / "lease"
    if path == "/start":
        version = protocol_version()
        messages = data.get("messages")
        if not isinstance(messages, list) or not messages:
            raise ValueError("Provide a conversation ending with a user message.")
        roles = (
            ["system"]
            if isinstance(messages[0], dict) and messages[0].get("role") == "system"
            else []
        )
        turns = len(messages) - len(roles)
        if turns % 2 == 0:
            raise ValueError("The last message must be from the user.")
        roles.extend(["user", "assistant"] * (turns // 2))
        roles.append("user")
        for role, row in zip(roles, messages, strict=True):
            if (
                not isinstance(row, dict)
                or set(row) != {"role", "content"}
                or row["role"] != role
                or not isinstance(row["content"], str)
                or not row["content"].strip()
            ):
                raise ValueError("Invalid conversation.")
        required = "model.safetensors" if version >= 3 else "model.py"
        if not Path("submission", required).is_file():
            raise ValueError(
                f"Missing {required}. Select a round with a complete submission."
            )
        if any(Path.cwd().glob(".chat-*/lease")):
            raise ValueError("Generation in progress. Try again shortly.")
        job.mkdir()
        lease.touch()
        try:
            with tempfile.TemporaryFile() as prompt:
                prompt.write(json.dumps(messages, ensure_ascii=False).encode())
                prompt.seek(0)
                subprocess.Popen(
                    [sys.executable, "-IB", SCRIPT, "watch", str(job)],
                    stdin=prompt,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
        except Exception:
            cleanup(job)
            raise
        return {}
    if path == "/stop":
        lease.unlink(missing_ok=True)
        return {}
    if path == "/poll" and lease.is_file():
        os.utime(lease)
        try:
            with (job / "reply").open("rb") as f:
                result = json.loads(f.read(1024 * 1024))
        except FileNotFoundError:
            return {}
        if result.get("done"):
            lease.unlink(missing_ok=True)
        return result
    raise ValueError("Generation ended or expired. Please regenerate.")


def application(environ, start_response):
    try:
        size = int(environ["CONTENT_LENGTH"])
        if environ["REQUEST_METHOD"] != "POST" or not 0 < size <= 1024 * 1024:
            raise ValueError("Use POST with a conversation up to 1 MiB.")
        result = dispatch(
            environ["PATH_INFO"], json.loads(environ["wsgi.input"].read(size))
        )
        status = "200 OK"
    except (ValueError, RecursionError, OSError) as exc:
        result, status = {"error": str(exc)[:240]}, "400 Bad Request"
    start_response(status, [("Content-Type", "application/json")])
    return [json.dumps(result).encode()]


if __name__ == "__main__":
    job = Path(sys.argv[2])
    if sys.argv[1] == "generate":
        generate(job)
    else:
        try:
            supervise(job)
            lease = job / "lease"
            while lease.exists() and time.time() - lease.stat().st_mtime < 15:
                time.sleep(0.1)
        finally:
            cleanup(job)
