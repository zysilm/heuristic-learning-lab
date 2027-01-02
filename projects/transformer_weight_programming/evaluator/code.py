"""Local HumanEval+ profile. Only run reviewed submissions on macOS.

The canonical and submitted functions run in separate sandboxed interpreters.
The parent checks actual results; a zero exit status alone is insufficient.
This is a resource-limited research check, not a hostile-code security boundary.
"""

import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

_MAX_OUTPUT = 4 << 20


def _execute(source, row):
    payload = [source, row["entry_point"], row["base_input"] + row["plus_input"]]
    with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryFile() as output:
        try:
            proc = subprocess.run(
                [sys.executable, "-ISB", str(Path(__file__).resolve())],
                input=json.dumps(payload).encode(),
                cwd=tmp,
                env={},
                stdout=output,
                stderr=subprocess.DEVNULL,
                timeout=20,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return None
        output.seek(0)
        data = output.read(_MAX_OUTPUT + 1)
        if proc.returncode or len(data) > _MAX_OUTPUT:
            return None
        try:
            values = json.loads(data)
        except (ValueError, RecursionError):
            return None
        if (
            not isinstance(values, list)
            or not values
            or len(values) != len(payload[-1])
        ):
            return None
        return values


def _equal(a, b, tol):
    if isinstance(a, float) and type(b) in (float, int):
        return math.isclose(a, b, rel_tol=1e-7, abs_tol=tol)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_equal(x, y, tol) for x, y in zip(a, b))
    return type(a) is type(b) and a == b


def check(row, reply):
    if sys.platform != "darwin":
        raise RuntimeError("Code checks require macOS libsandbox in this edition")
    block = re.search(
        r"```(?:python|py)?[ \t]*\r?\n(.*?)```", reply, re.DOTALL | re.IGNORECASE
    )
    code = block.group(1) if block else reply
    if not re.search(r"(?m)^def\s+" + re.escape(row["entry_point"]) + r"\s*\(", code):
        code = row["prompt"] + code
    expected = _execute(row["prompt"] + row["answer"], row)
    if expected is None:
        raise RuntimeError("Could not run sandboxed reference for " + row["task_id"])
    actual = _execute(code, row)
    if actual is None:
        return False
    tol = row.get("atol") or 1e-6
    try:
        if row["task_id"] == "HumanEval/32":
            # Different real roots of the same polynomial are valid.
            return all(
                type(x) in (int, float)
                and (
                    x == ref or abs(sum(c * x**i for i, c in enumerate(args[0]))) <= tol
                )
                for x, ref, args in zip(
                    actual, expected, row["base_input"] + row["plus_input"]
                )
            )
        return _equal(expected, actual, tol)
    except (ArithmeticError, RecursionError):
        return False


def _worker():
    import ctypes
    import hashlib
    import resource

    resource.setrlimit(resource.RLIMIT_CPU, (15, 15))
    resource.setrlimit(resource.RLIMIT_FSIZE, (_MAX_OUTPUT, _MAX_OUTPUT))
    # Initialize the sandbox before receiving any code or inputs. Restrict
    # filesystem reads to the active standard library and system libraries.
    lib = ctypes.CDLL("/usr/lib/libsandbox.dylib")
    error = ctypes.c_char_p()
    stdlib = json.dumps(
        os.path.dirname(os.path.realpath(os.__file__)), ensure_ascii=False
    )
    profile = (
        f"(version 1)(deny default)(allow sysctl-read)"
        f'(allow file-read* (subpath {stdlib})(subpath "/usr/lib")'
        f'(subpath "/System/Library"))'
    )
    if lib.sandbox_init(profile.encode(), 0, ctypes.byref(error)):
        raise RuntimeError(error.value)
    source, entry, inputs = json.load(sys.stdin)
    ns = {"__name__": "submission"}
    exec(source, ns)  # noqa: S102 - required only inside the restricted test interpreter
    fn = ns[entry]

    # Some expected values have a million terms or decimal digits. Compare
    # their bounded digests, retaining small numeric results for tolerance.
    def encode(value):
        if type(value) is int and value.bit_length() > 4096:
            raw = value.to_bytes(value.bit_length() // 8 + 1, "big", signed=True)
            return {"integer_digest": hashlib.sha256(raw).hexdigest()}
        if isinstance(value, (str, tuple, list)):
            raw = json.dumps(value, allow_nan=False)
            if len(raw) > 1024:
                return {"value_digest": hashlib.sha256(raw.encode()).hexdigest()}
        return value

    json.dump([encode(fn(*args)) for args in inputs], sys.stdout, allow_nan=False)


if __name__ == "__main__":
    _worker()
