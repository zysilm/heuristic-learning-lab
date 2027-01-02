"""Offline evaluation. Keep scoring data, labels and pair identities in this process."""

import json
import random
import re
import statistics
from collections import Counter, defaultdict

from evaluator.code import check

from .generated import GENERATED, probes

PAIR_SUITES = {"blimp", "climp"}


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


def _clean_math(s):
    s = re.sub(r"\s+", "", s).strip("$").replace(r"\dfrac", r"\frac")
    return s[7:-1] if s.startswith(r"\boxed{") and s.endswith("}") else s


def _pairs(items, call, seed):
    # Score each distinct sentence once, in a shuffled pool. Never deliver
    # a good/bad pair as consecutive labelled requests.
    pool = list(dict.fromkeys(row[k] for row in items for k in ("good", "bad")))
    random.Random(seed).shuffle(pool)
    scores = {text: call("logprob", text) for text in pool}
    return [scores[r["good"]] > scores[r["bad"]] for r in items]


def _instructions(items, call, seed):
    # Reuse actual replies, never supply extra feedback to the submitted model.
    # Check whether a response matches its intended constraints better than
    # the constraints of unrelated prompts. Varying a template's ID is insufficient.
    n = len(items)
    shifts = random.Random(seed).sample(range(1, n), min(n - 1, 16))
    seen = set()
    outcomes = []
    matches = mismatches = 0
    for i, row in enumerate(items):
        if "turns" in row:
            answer = conversation(call, [m["content"] for m in row["turns"]])
            key = tuple(map(normalize, answer))
        else:
            answer = call("chat", row["messages"])
            key = (normalize(answer),)
        ok = row["score"](answer)
        matches += int(ok)
        mismatches += sum(items[(i + j) % n]["score"](answer) for j in shifts)
        outcomes.append(ok and key not in seen)
        if ok:
            seen.add(key)
    controls = {}
    if shifts:
        matched = 100 * matches / n
        unrelated = 100 * mismatches / (n * len(shifts))
        controls = {
            "matched_pct": matched,
            "unrelated_pct": unrelated,
            "specificity_passed": (matches * len(shifts) - mismatches) * 10
            >= n * len(shifts),
        }
    return outcomes, controls


def judge(row, name, call):
    if name in PAIR_SUITES:
        return _pairs([row], call, None)[0]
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
        return _clean_math(reply) == _clean_math(row["answer"])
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


def _baseline(items, name):
    """Trivial controls in the same percentage units as the score."""
    if name in PAIR_SUITES:
        return "random ordering", 50.0
    if name in ("multi_if", "ifeval"):
        return "constant response upper bound", 100 / len(items)
    if name == "humaneval_plus":
        return "empty program", 0.0
    if name == "bfcl":
        calls = Counter(row["function_name"] for row in items)
        return "constant tool name upper bound", 100 * max(calls.values()) / len(items)
    if name == "babi":
        counts = defaultdict(Counter)
        for row in items:
            counts[row["group"]][normalize(row["answer"])] += 1
        return "per-task majority", 100 * statistics.mean(
            max(c.values()) / c.total() for c in counts.values()
        )
    clean = _clean_math if name == "math500" else normalize
    counts = Counter(clean(row["answer"]) for row in items)
    return "most frequent answer", 100 * max(counts.values()) / len(items)


def run(root, name, call, formal, limit, seed, length, phase=1):
    controls = {}
    groups = defaultdict(list)
    outcomes = []
    if name in GENERATED:
        constants = Counter()
        for i, pair in enumerate(probes(name, seed, length, phase, formal)):
            if limit and i >= limit:
                break
            # Always execute both variants to avoid an answer-dependent
            # interaction pattern and unequal budgets between submissions.
            checks = []
            for prompt, answer in pair:
                messages = [prompt] if isinstance(prompt, str) else prompt
                checks.append(conversation(call, messages)[-1].strip() == answer)
            ok = all(checks)
            if len({answer for _, answer in pair}) == 1:
                constants[pair[0][1]] += 1
            groups["zh" if i % 2 == 0 else "en"].append(ok)
            outcomes.append(ok)
        label, baseline = (
            "best constant",
            100 * max(constants.values(), default=0) / len(outcomes),
        )
        profile = "held-out phrasing" if formal else "development phrasing"
    else:
        items = rows(root, name, formal)[:limit]
        if not items:
            raise ValueError("No cases for " + name)
        label, baseline = _baseline(items, name)
        if name in PAIR_SUITES:
            outcomes = _pairs(items, call, f"{seed}/{name}/{formal}")
        elif name in ("ifeval", "multi_if"):
            outcomes, controls = _instructions(items, call, f"{seed}/{name}/{formal}")
        else:
            outcomes = [bool(judge(row, name, call)) for row in items]
        for row, passed in zip(items, outcomes, strict=True):
            groups[row.get("group", "all")].append(passed)
        profile = "public reserve" if formal else "public development"
    rate = (
        statistics.mean(map(statistics.mean, groups.values()))
        if name == "babi"
        else statistics.mean(outcomes)
    )
    return {
        **controls,
        "score": 100 * rate,
        "correct": sum(outcomes),
        "total": len(outcomes),
        "groups": {k: [sum(v), len(v)] for k, v in groups.items()},
        "profile": profile,
        "baseline_name": label,
        "baseline": baseline,
        "outcomes": "".join("1" if v else "0" for v in outcomes),
    }
