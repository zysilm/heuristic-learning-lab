import json
import random
import re
import statistics
from collections import defaultdict

from evaluator.code import check

from .generated import probes


def conversation(call, prompts):
    history = []
    replies = []
    for prompt in prompts:
        history.append({"role": "user", "content": prompt})
        reply = call("chat", history)
        replies.append(reply)
        history.append({"role": "assistant", "content": reply})
    return replies


def normalize(s):
    return " ".join(str(s).strip().split()).casefold()


def judge(row, name, call):
    if name in ("blimp", "climp"):
        return call("logprob", row["good"]) > call("logprob", row["bad"])
    if "turns" in row:
        return row["score"](conversation(call, [m["content"] for m in row["turns"]]))
    if "score" in row:
        return row["score"](call("chat", row["messages"]))
    prompt = row["prompt"]
    if name == "humaneval_plus":
        prompt = "Return only Python code implementing this function.\n" + prompt
    elif name == "mmlu_redux":
        prompt += "\nReturn only the letter A, B, C or D."
    elif name == "math500":
        prompt += "\nReturn only the final answer in LaTeX."
    else:
        prompt += "\nReturn the answer only."
    reply = conversation(call, [prompt])[0]
    if name == "humaneval_plus":
        return check(row, reply)
    if name == "math500":

        def clean(s):
            s = re.sub(r"\s+", "", s).strip("$").replace(r"\dfrac", r"\frac")
            return s[7:-1] if s.startswith(r"\boxed{") and s.endswith("}") else s

        return clean(reply) == clean(row["answer"])
    return normalize(reply) == normalize(row["answer"])


def rows(root, name, formal):
    if name in ("ifeval", "multi_if", "bfcl"):
        from .instructions import cases

        items = list(cases(name, root))
    else:
        with (root / (name + ".jsonl")).open() as f:
            items = [json.loads(line) for line in f]
    unique = {}
    for item in items:
        key = item.get("prompt") or json.dumps(
            item.get("turns")
            or item.get("messages")
            or [item.get("good"), item.get("bad")],
            sort_keys=True,
        )
        unique.setdefault(key, item)
    items = list(unique.values())
    random.Random(802).shuffle(items)
    split = max(1, len(items) // 5)
    return items[split:] if formal else items[:split]


def run(root, name, call, formal, limit, seed, length):
    groups = defaultdict(list)
    if name in ("composition", "counterfactual", "integrated", "ruler"):
        for i, pair in enumerate(probes(name, seed, length)):
            if limit and i >= limit:
                break
            ok = all(
                conversation(call, [p] if isinstance(p, str) else p)[-1].strip() == a
                for p, a in pair
            )
            groups["zh" if i % 2 == 0 else "en"].append(ok)
    else:
        items = rows(root, name, formal)
        for row in items[:limit]:
            groups[row.get("group", "all")].append(bool(judge(row, name, call)))
    values = [v for group in groups.values() for v in group]
    if not values:
        raise ValueError("No cases for " + name)
    rate = (
        statistics.mean(map(statistics.mean, groups.values()))
        if name == "babi"
        else statistics.mean(values)
    )
    return {
        "score": 100 * rate,
        "correct": sum(values),
        "total": len(values),
        "groups": {k: [sum(v), len(v)] for k, v in groups.items()},
    }
