"""Page through public round activity without expanding the dashboard stream."""

import json
from functools import lru_cache

from . import runtime
from .platform_io import invalid_link

PAGE_SIZE = 24


def _entry(raw):
    try:
        event = json.loads(raw)
    except ValueError:
        return None  # The last record can be incomplete during a running round.
    if not isinstance(event, dict) or event.get("type") != "item.completed":
        return None
    item = event.get("item")
    if not isinstance(item, dict):
        return None
    if item.get("type") == "agent_message":
        return dict(message=item.get("text") or "")
    if item.get("type") == "command_execution":
        return dict(
            command=item.get("command") or "",
            output=item.get("aggregated_output") or "",
            exit=item.get("exit_code"),
        )


@lru_cache(maxsize=16)
def _offsets(path, stamp, size):
    # Cache only byte offsets. A new append or replacement gets a new index.
    offsets = []
    with path.open("rb") as stream:
        pos = 0
        for line in stream:
            if _entry(line) is not None:
                offsets.append(pos)
            pos += len(line)
    return offsets


def page(sid, turn, number, order="newest"):
    session = runtime.folder(sid)
    if not 1 <= turn <= len(runtime.metadata(session)["turns"]):
        raise ValueError("轮次无效")
    if number < 0 or order not in ("newest", "oldest"):
        raise ValueError("Invalid activity page")
    log = runtime.turn_dir(session, turn)
    path = log / "agent.jsonl"
    if any(invalid_link(p) for p in (log.parent, log, path)):
        raise ValueError("Linked round history")
    offsets = []
    if path.is_file():
        stat = path.stat()
        offsets = _offsets(path, stat.st_mtime_ns, stat.st_size)
    total = len(offsets)
    pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    if number >= pages:
        raise ValueError("Invalid activity page")
    start = number * PAGE_SIZE
    indices = range(total)
    if order == "newest":
        indices = indices[::-1]
    activity = []
    if total:
        with path.open("rb") as stream:
            for index in indices[start : start + PAGE_SIZE]:
                stream.seek(offsets[index])
                item = _entry(stream.readline())
                if item is not None:
                    activity.append(dict(item, number=index + 1))
    return dict(activity=activity, total=total, pages=pages)
