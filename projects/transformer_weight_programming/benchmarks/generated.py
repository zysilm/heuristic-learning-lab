"""Fresh bilingual probes, generated independently of the model."""

import random
import string


def probes(name, seed, length=4096):
    rng = random.Random(seed)

    def symbol():
        return "".join(rng.choices(string.ascii_lowercase, k=6))

    for i in range(100):
        zh = i % 2 == 0
        a, b, c, d = [symbol() for _ in range(4)]
        x, y, z = rng.sample(range(2, 20), 3)
        if name == "composition":
            words = [symbol() for _ in range(4)]
            table = dict(zip(words, [a, b, c, d]))
            seq = rng.choices(words, k=rng.randint(3, 7))
            rule = " ".join(f"{k}={v}" for k, v in table.items())
            prompt = (
                (
                    "按词表逐词翻译，只输出空格分隔的译文。"
                    if zh
                    else "Translate word by word. Return only space-separated words. "
                )
                + rule
                + "\n"
                + " ".join(seq)
            )
            yield [(prompt, " ".join(table[w] for w in seq))]
        elif name == "ruler":
            rows = [
                symbol() + "=" + symbol() + "\n" for _ in range((length - 64) // 14)
            ]
            rows.insert(rng.randrange(len(rows)), a + "=" + b + "\n")
            yield [
                (
                    "".join(rows)
                    + (
                        f"只输出 {a} 对应的值。"
                        if zh
                        else f"Return only the value of {a}."
                    ),
                    b,
                )
            ]
        elif name == "counterfactual":
            question = (
                f"{a}的上级是{b}。谁是{a}的上级的上级？只输出名字。"
                if zh
                else f"{a} reports to {b}. Who manages the manager of {a}? Name only."
            )
            yield [
                (
                    (
                        f"{b}的上级是{v}。{other}的上级是{a}。"
                        if zh
                        else f"{b} reports to {v}. {other} reports to {a}. "
                    )
                    + question,
                    v,
                )
                for v, other in [(c, d), (d, c)]
            ]
        else:
            intro = f"每{a}值{x}分。" if zh else f"Each {a} costs {x} points."
            yield [
                (
                    [
                        intro,
                        (
                            f"更正，每{a}值{v}分。"
                            if zh
                            else f"Correction: each {a} costs {v} points."
                        ),
                        (
                            f"{z}个{a}共多少分？只输出整数。"
                            if zh
                            else f"Total for {z} units of {a}? Integer only."
                        ),
                    ],
                    str(z * v),
                )
                for v in (x + y, y)
            ]
