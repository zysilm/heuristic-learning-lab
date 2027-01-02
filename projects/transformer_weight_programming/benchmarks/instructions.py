"""Offline local profiles, not official leaderboard scores.

Google IFEval and Gorilla BFCL v3 simple (Apache-2.0), Meta Multi-IF
(CC BY-NC 2.0, noncommercial research only). Original files are unchanged.
Only complete prompts whose constraints have deterministic checks below
are used. Multi-IF requires passing all three successive English/Chinese
turns. BFCL checks structured calls without importing or invoking any tool.
"""

import csv
import hashlib
import json
import re
import subprocess
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

_HF = "https://huggingface.co/datasets/"
_BF = "gorilla-llm/Berkeley-Function-Calling-Leaderboard/resolve/61fc0608cfd831fcfbbaa676ebdfef0ed963eeda/"
_FILES = {
    "ifeval/prompts.jsonl": (
        "google/IFEval/resolve/966cd89545d6b6acfd7638bc708b98261ca58e84/ifeval_input_data.jsonl",
        "6a85310ca8ce15eff755aa08a3a4ff931c7e273e7515ebb3c492ea85fd8288f2",
    ),
    "multi_if/prompts.csv": (
        "facebook/Multi-IF/resolve/0ab97ce0b45c7f57772e8ba2ac1616f4b00bd3aa/multiIF_20241018.csv",
        "6c588af031fe67b17c535b9ba0ccc14a1b9d77b4faf88c294f83aaa5a3000018",
    ),
    "bfcl/prompts.jsonl": (
        _BF + "BFCL_v3_simple.json",
        "fbc37b2ad252bf9af985582e0e07b456173fe627d957491472ea9cef5fb83158",
    ),
    "bfcl/answers.jsonl": (
        _BF + "possible_answer/BFCL_v3_simple.json",
        "2911a2bc00df82c4f999ffa64fedb0164cb88e96212ffa5972087eb91fd496ee",
    ),
}


def prepare(root: Path):
    for filename, (url, digest) in _FILES.items():
        dest = Path(root) / filename
        if dest.is_file() and hashlib.sha256(dest.read_bytes()).hexdigest() == digest:
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=dest.parent) as tmp:
            part = Path(tmp) / "download"
            subprocess.run(
                [
                    "curl",
                    "-fsSL",
                    "--proto",
                    "=https",
                    "--retry",
                    "2",
                    "--max-time",
                    "90",
                    "-o",
                    str(part),
                    _HF + url,
                ],
                check=True,
            )
            if hashlib.sha256(part.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Bad SHA-256 for {_HF + url}")
            part.replace(dest)


def _count(value, relation, threshold):
    return {"at least": value >= threshold, "less than": value < threshold}[relation]


def _strict_json(text):
    def invalid(value):
        raise ValueError(value)

    def unique(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError("Duplicate JSON keys")
        return result

    return json.loads(text, parse_constant=invalid, object_pairs_hook=unique)


def _json_format(text, **kwargs):
    try:
        _strict_json(text)
        return True
    except (ValueError, RecursionError):
        return False


def _contains(text, word):
    if re.search(r"[一-鿿]", word):
        return word in text
    return re.search(r"\b" + re.escape(word) + r"\b", text, re.IGNORECASE) is not None


_RULES = {
    "punctuation:no_comma": lambda s: "," not in s and "，" not in s,
    "detectable_format:title": lambda s: re.search(r"<<[^<>\n]+>>", s) is not None,
    "detectable_format:json_format": _json_format,
    "detectable_format:number_bullet_lists": lambda s, num_bullets: (
        len(re.findall(r"^[ \t]*[-*][ \t]+\S", s, re.MULTILINE)) == num_bullets
    ),
    "detectable_content:number_placeholders": lambda s, num_placeholders: (
        len(re.findall(r"\[[^\[\]\n]+\]", s)) >= num_placeholders
    ),
    "detectable_content:postscript": lambda s, postscript_marker: (
        postscript_marker.casefold() in s.casefold()
    ),
    "change_case:english_lowercase": lambda s: s.islower(),
    "change_case:english_capital": lambda s: s.isupper(),
    "combination:repeat_prompt": lambda s, prompt_to_repeat: s.casefold().startswith(
        prompt_to_repeat.strip().casefold()
    ),
    "keywords:existence": lambda s, keywords: all(
        k.casefold() in s.casefold() for k in keywords
    ),
    "keywords:forbidden_words": lambda s, forbidden_words: (
        not any(_contains(s, k) for k in forbidden_words)
    ),
    "keywords:frequency": lambda s, keyword, relation, frequency: _count(
        s.casefold().count(keyword.casefold()), relation, frequency
    ),
    "keywords:letter_frequency": lambda s, letter, let_relation, let_frequency: _count(
        s.casefold().count(letter.casefold()), let_relation, let_frequency
    ),
    "length_constraints:number_words": lambda s, relation, num_words: _count(
        len(re.findall(r"\w+", s)), relation, num_words
    ),
    "startend:quotation": lambda s: (
        len(s) > 2 and (s[0], s[-1]) in [('"', '"'), ("“", "”")]
    ),
    "startend:end_checker": lambda s, end_phrase: (
        s.rstrip('"”').casefold().endswith(end_phrase.strip().casefold())
    ),
}


def _pass_turn(rules, text):
    return (
        isinstance(text, str)
        and bool(text.strip())
        and all(_RULES[key](text.strip(), **kw) for key, kw in rules)
    )


def _pass_dialogue(steps, answers):
    return (
        isinstance(answers, (list, tuple))
        and len(answers) == len(steps)
        and all(_pass_turn(rules, text) for rules, text in zip(steps, answers))
    )


def _multi(row):
    prompts, steps = [], []
    for i in range(1, 4):
        prefix = f"turn_{i}_"
        if not all(
            row[prefix + k] for k in ("prompt", "instruction_id_list", "kwargs")
        ):
            return
        keys = json.loads(row[prefix + "instruction_id_list"])
        if not keys or not set(keys) <= _RULES.keys():
            return
        if row["language"] == "Chinese" and "length_constraints:number_words" in keys:
            return
        kwargs = [json.loads(k) for k in json.loads(row[prefix + "kwargs"])]
        steps.append(list(zip(keys, kwargs, strict=True)))
        prompts.append(json.loads(row[prefix + "prompt"]))
    return {
        "messages": prompts[:1],
        "turns": prompts,
        "score": partial(_pass_dialogue, steps),
    }


def _equal(a, b):
    # JSON booleans must not compare equal to 0 or 1.
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_equal(a[k], b[k]) for k in a)
    return isinstance(a, bool) == isinstance(b, bool) and a == b


def _call(expected, text):
    try:
        call = _strict_json(text)
    except (ValueError, TypeError, RecursionError):
        return False
    if not isinstance(call, dict) or set(call) != {"name", "arguments"}:
        return False
    name, fields = next(iter(expected.items()))
    args = call["arguments"]
    if (
        call["name"] != name
        or not isinstance(args, dict)
        or not args.keys() <= fields.keys()
    ):
        return False
    for key, choices in fields.items():
        if key not in args:
            if "" not in choices:
                return False
        elif not any(v != "" and _equal(args[key], v) for v in choices):
            return False
    return True


def _rows(path):
    with path.open(encoding="utf-8") as file:
        yield from map(json.loads, file)


def cases(name, root):
    folder = Path(root) / name
    if name == "ifeval":
        for row in _rows(folder / "prompts.jsonl"):
            keys = row["instruction_id_list"]
            if keys and set(keys) <= _RULES.keys():
                rules = list(zip(keys, row["kwargs"], strict=True))
                yield {
                    "messages": [{"role": "user", "content": row["prompt"]}],
                    "score": partial(_pass_turn, rules),
                }
    elif name == "multi_if":
        with (folder / "prompts.csv").open(encoding="utf-8", newline="") as file:
            for row in csv.DictReader(file):
                if row["language"] in ("English", "Chinese"):
                    case = _multi(row)
                    if case:
                        yield case
    elif name == "bfcl":
        answers = {
            r["id"]: r["ground_truth"][0] for r in _rows(folder / "answers.jsonl")
        }
        for row in _rows(folder / "prompts.jsonl"):
            system = (
                'Return only a JSON object with "name" (tool name) and '
                '"arguments" (object). Available tools:\n' + json.dumps(row["function"])
            )
            yield {
                "messages": [
                    {"role": "system", "content": system},
                    *row["question"][0],
                ],
                "function_name": next(iter(answers[row["id"]])),
                "score": partial(_call, answers[row["id"]]),
            }
    else:
        raise ValueError(f"Unknown instruction task: {name}")
