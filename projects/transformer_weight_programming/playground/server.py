"""One bounded, explicitly requested generation per view. Poll via the same WSGI route."""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCRIPT = str(Path(__file__).resolve())
LIMIT = 65536


def publish(job, **state):
    temp = job / "next"
    temp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    temp.replace(job / "reply")


def generate(job):
    start = time.monotonic()
    messages = json.load(sys.stdin.buffer)
    try:
        # Keep normal imports and model-relative file access inside the submission.
        os.chdir("submission")
        sys.path.insert(0, os.getcwd())
        import model

        response = model.chat(messages)
        chunks = [response] if isinstance(response, str) else response
        text = ""
        first = None
        last = 0
        for delta in chunks:
            if not isinstance(delta, str):
                raise TypeError("chat(messages) must return a string or yield text chunks")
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
        publish(job, text=text, first=first, done=True)
    except Exception as exc:  # noqa: BLE001 - report user model failures across the process boundary
        publish(job, error=f"{type(exc).__name__} · {str(exc)[:240]}", done=True)


def supervise(job):
    # The dashboard buffers WSGI responses. A short-lived watchdog survives the
    # start request, owns the model child and stops it when polling ceases.
    lease = job / "lease"
    with subprocess.Popen(
        [sys.executable, "-IB", SCRIPT, "generate", str(job)],
        stdin=sys.stdin.buffer,
    ) as child:
        deadline = time.monotonic() + 120
        try:
            while child.poll() is None:
                if not lease.exists() or time.time() - lease.stat().st_mtime > 15:
                    return
                if time.monotonic() >= deadline:
                    child.kill()
                    child.wait()
                    publish(job, error="Generation exceeded 120 seconds. Try a shorter message.", done=True)
                    break
                time.sleep(0.1)
            if lease.exists() and time.monotonic() < deadline:
                try:
                    final = json.loads((job / "reply").read_text(encoding="utf-8"))
                except (ValueError, FileNotFoundError):
                    final = {}
                if final.get("done"):
                    return
                publish(job, error="Model process exited unexpectedly. Check dependencies and available memory.", done=True)
        finally:
            if child.poll() is None:
                child.kill()


def cleanup(job):
    for name in ("lease", "reply", "next"):
        (job / name).unlink(missing_ok=True)
    try:
        job.rmdir()
    except OSError:
        pass


def dispatch(path, data):
    if not isinstance(data, dict) or not re.fullmatch(
        "[a-f0-9]{32}", str(data.get("id"))
    ):
        raise ValueError("Invalid request.")
    job = Path.cwd() / (".chat-" + str(data["id"]))
    if job.is_symlink():
        raise ValueError("Invalid working directory.")
    lease = job / "lease"
    if path == "/start":
        messages = data.get("messages")
        if not isinstance(messages, list) or not messages or len(messages) % 2 == 0:
            raise ValueError("The last message must be from the user.")
        for i, row in enumerate(messages):
            if (
                not isinstance(row, dict)
                or set(row) != {"role", "content"}
                or row["role"] != ("assistant" if i % 2 else "user")
                or not isinstance(row["content"], str)
                or not row["content"].strip()
            ):
                raise ValueError("Invalid conversation.")
        if not Path("submission/model.py").is_file():
            raise ValueError("Missing model.py. Select a round with a complete submission.")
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
