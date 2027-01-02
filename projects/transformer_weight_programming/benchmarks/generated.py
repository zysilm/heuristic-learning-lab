"""Small, deterministic probe families. Formal runs use held-out wording and order."""

import itertools
import random
import string


def _symbols(rng, count):
    # Sampling without replacement prevents ambiguous keys or conflicting facts.
    return [
        "".join(string.ascii_lowercase[(x // (26**i)) % 26] for i in range(6))
        for x in rng.sample(range(26**6), count)
    ]


def _composition(rng, zh, phase, formal):
    width = phase + 3
    keys = _symbols(rng, width * (2 if phase < 3 else 3))
    source, target, bridge = keys[:width], keys[width : 2 * width], keys[2 * width :]
    indices = rng.choices(range(width), k=rng.randint(3, 5) + phase)
    reverse = phase in (2, 4)
    if (reverse or phase == 5) and indices == indices[::-1]:
        indices[-1] = (indices[0] + 1) % width
    layers = [source, bridge, target] if bridge else [source, target]
    text = []
    for n, (a, b) in enumerate(itertools.pairwise(layers), 1):
        rules = [f"{k} → {v}" if formal else f"{k}={v}" for k, v in zip(a, b)]
        rng.shuffle(rules)
        text.append(f"{n}. " + ", ".join(rules))
    data = " ".join(source[i] for i in indices)
    out = [target[i] for i in indices]
    if reverse:
        out.reverse()
    if phase == 5:
        # Infer which of two permutations to apply from a worked example.
        demo = rng.sample(range(width), 4)
        if rng.choice([False, True]):
            out = out[-1:] + out[:-1]
            perm = demo[-1:] + demo[:-1]
        else:
            perm = demo[::-1]
            out.reverse()
        text.append(
            ("示例 " if zh else "Example ")
            + " ".join(source[i] for i in demo)
            + " → "
            + " ".join(target[i] for i in perm)
        )
        order = (
            "由示例判断，最后倒序或将末项移到开头。"
            if zh
            else "Infer from the example whether to reverse or move the last item to the front."
        )
    elif reverse:
        order = "最后倒序。" if zh else "Reverse the result."
    else:
        order = ""
    if formal:
        question = (
            "依次查各张表转换下列序列。",
            "Convert the sequence through each lookup table in order. ",
        )
    else:
        question = ("按顺序逐表翻译。", "Translate using each dictionary in sequence. ")
    request = (
        question[0 if zh else 1]
        + order
        + ("只给空格分隔的结果。" if zh else " Return only space-separated words.")
    )
    prompt = "\n".join([request, data, *text] if formal else [*text, request, data])
    return [(prompt, " ".join(out))]


def _relations(rng, zh, phase, formal):
    # Change one outgoing edge. Both possible destinations already have a
    # continuation in the same graph so the answer is never in the changed fact.
    hops = (2, 2, 3, 4, 5)[phase - 1]
    pool = iter(_symbols(rng, 32))
    start = next(pool)
    facts = []
    answers = []
    branches = []
    for _ in range(2):
        node = next(pool)
        branches.append(node)
        for _ in range(hops - 1):
            nxt = next(pool)
            facts.append((node, nxt))
            node = nxt
        answers.append(node)
    for _ in range(2 + phase):
        facts.append((next(pool), next(pool)))
    facts.append((start, None))
    rng.shuffle(facts)
    # Vary subject/object order per edge without changing the relation.
    direct = ("{}的上级是{}。", "{} reports to {}. ")
    inverse = ("{1}负责管理{0}。", "{1} manages {0}. ")
    if formal:
        direct = ("{}由{}直接管理。", "{} works directly under {}. ")
        inverse = ("{1}是{0}的直属上级。", "{1} is the direct supervisor of {0}. ")
    patterns = [
        rng.choice([direct, inverse] if phase >= 2 else [direct])[0 if zh else 1]
        for _ in facts
    ]
    q = (
        f"从{start}向上走{hops}级，最后是谁？只输出名字。"
        if zh
        else f"Starting at {start}, go up {hops} reporting levels. Return only the final name."
    )
    question_first = rng.choice([True, False])
    variants = []
    for branch, answer in zip(branches, answers):
        graph = "".join(p.format(a, b or branch) for p, (a, b) in zip(patterns, facts))
        variants.append(
            (q + "\n" + graph if question_first else graph + "\n" + q, answer)
        )
    return variants


def _catalog(rng, length, values=None):
    """Create distinct keys with exactly one row per key, including every query."""
    size = (length - 64) // 14
    symbols = _symbols(rng, 2 * size)
    keys = symbols[:size]
    cols = values if values is not None else symbols[size:]
    rows = [f"{key}={value}\n" for key, value in zip(keys, cols)]
    return "".join(rows), keys


def _retrieval(rng, zh, length, formal):
    table, keys = _catalog(rng, length)
    i = rng.randrange(len(keys))
    answer = table.splitlines()[i].split("=")[1]
    key = keys[i]
    if formal:
        question = (
            f"仅抄出编号 {key} 的记录值。"
            if zh
            else f"Copy only the record value associated with {key}."
        )
    else:
        question = (
            f"只输出 {key} 对应的值。" if zh else f"Return only the value of {key}."
        )
    return [(rng.choice([question + "\n" + table, table + question]), answer)]


def _integrated(rng, zh, phase, formal):
    """Both variants share all later messages. Ignoring the first turn cannot pass."""
    item, other, label = _symbols(rng, 3)
    x, y, old, updated, change, extra = rng.sample(range(2, 31), 6)
    if phase == 1:
        change = 0
    subtract = phase >= 3 and rng.choice([True, False])
    sign = "-" if subtract else "+"
    shift = -change if subtract else change
    # Quantities and prices remain positive after a correction.
    x += change
    y += change
    prefix = "" if phase == 1 else label + "="
    code = "sku-" + label[::-1]
    if phase >= 4:
        unit, factor = rng.choice(
            [(("小时", "hours"), 60), (("天", "days"), 1440), (("周", "weeks"), 10080)]
        )
        size = 16384 if phase == 4 else 32768
        rates = [rng.randint(2, 100000) for _ in range((size - 64) // 14)]
        table, keys = _catalog(rng, size, [f"{v:06d}" for v in rates])
        index = rng.randrange(len(keys))
        target = keys[index]
        # Distinguish tool facts from natural dialogue without adding a solver signal.
        lookup = (
            f"工具返回：每批耗时（{unit[0]}），以编号查找。\n"
            if zh
            else f"Tool result: duration per batch in {unit[1]}, indexed by ID.\n"
        ) + table
        updated = rates[index] * factor
        item = target
        if phase == 5:
            alias = "ref-" + other
            lookup += (
                f"别名表：{alias} 指 {item}。"
                if zh
                else f"Alias directory: {alias} means {item}."
            )
            item = alias
        correction = (
            f"更正：批次数变化 {sign}{change}。另加{extra}分钟一次。"
            if zh
            else f"Correction: change the batch count by {sign}{change}. Add {extra} minutes once."
        )
        if formal:
            correction = (
                f"请对原批次数作 {sign}{change} 的调整，并一次性计入 {extra} 分钟。"
                if zh
                else f"The batch count must be adjusted by {sign}{change}. Include a one-time {extra}-minute delay."
            )
        q = (
            f"算出{item}总分钟数，只输出{prefix}后接整数。"
            if zh
            else f"Total minutes for {item}? Return only the integer prefixed with ‘{prefix}’ and no spaces."
        )
        tail = [lookup, correction, q]
    else:
        extra = 0
        correction = (
            f"更正，每件{item}值{updated}分。"
            if zh
            else f"Correction: each {item} now costs {updated} points."
        )
        if formal:
            correction = (
                f"把{item}的单价改为{updated}分。"
                if zh
                else f"Replace the unit price of {item} with {updated} points."
            )
        if change:
            correction += (
                f"件数变化 {sign}{change}。"
                if zh
                else f" Change its quantity by {sign}{change}."
            )
        q = (
            f"{item}总价多少？只输出{prefix}后接整数。"
            if zh
            else f"Total cost of {item}? Return only the integer prefixed with ‘{prefix}’ and no spaces."
        )
        if not prefix:
            q = (
                f"{item}总价多少？只输出整数。"
                if zh
                else f"Total cost of {item}? Integer only."
            )
        if phase in (2, 3):
            # Update by stock code, then query by the original item identifier.
            correction = correction.replace(item, code)
        tail = [correction, q]
        if phase >= 3:
            tail.insert(
                1,
                f"另购{old}件{other}，另算。"
                if zh
                else f"Also record {old} units of {other} on a separate invoice.",
            )
    unit_word = "batches" if phase >= 4 else "units"

    def variant(count):
        intro = (
            f"{item}有{count}{'批' if phase >= 4 else '件'}。"
            if zh
            else f"There are {count} {unit_word} of {item}."
        )
        if formal:
            intro = (
                f"清单：{item}，数量{count}。"
                if zh
                else f"Manifest entry for {item}: quantity {count} {unit_word}."
            )
        if phase < 4:
            intro += f"单价{old}分。" if zh else f" Each costs {old} points."
            if phase in (2, 3):
                intro += f"商品编号为{code}。" if zh else f" Its stock code is {code}."
        return [intro, *tail], prefix + str((count + shift) * updated + extra)

    return [variant(x), variant(y)]


GENERATED = {"composition", "counterfactual", "integrated", "ruler"}


def probes(name, seed, length=4096, phase=1, formal=False):
    if name not in GENERATED or phase not in range(1, 6):
        raise ValueError("Unknown probe or phase")
    level = 1 if name == "ruler" else phase
    rng = random.Random(f"{seed}/{name}/{length}/{level}/{formal}")
    for i in range(100):
        zh = i % 2 == 0
        if name == "composition":
            yield _composition(rng, zh, phase, formal)
        elif name == "ruler":
            yield _retrieval(rng, zh, length, formal)
        elif name == "counterfactual":
            yield _relations(rng, zh, phase, formal)
        else:
            yield _integrated(rng, zh, phase, formal)
