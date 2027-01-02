"""One trusted model per process. No scoring data is sent to this process."""

import contextlib
import json
import math
import os
import resource
import sys
import time

out = sys.stdout
with contextlib.redirect_stdout(sys.stderr):
    sys.path.insert(0, os.getcwd())
    import model

    for line in sys.stdin:
        method, value = json.loads(line)
        start = time.monotonic()
        if method == "chat":
            result = model.chat(value)
            if not isinstance(result, str):
                parts = []
                size = 0
                for n, chunk in enumerate(result):
                    size += len(chunk)
                    if n >= 65536 or size > 65536:
                        raise ValueError("oversize reply")
                    parts.append(chunk)
                result = "".join(parts)
            if len(result) > 65536:
                raise ValueError("oversize reply")
        else:
            result = float(model.logprob(value))
            if not math.isfinite(result) or result > 0:
                raise ValueError("invalid log probability")
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        print(json.dumps([result, time.monotonic() - start, rss]), file=out, flush=True)
