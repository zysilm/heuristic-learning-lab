"""Fresh CPU holdouts for a reviewed handwriting submission.

Run from a source checkout. A subprocess can't protect the host from untrusted
code. Use separate OS-level isolation for blind tests.
"""

import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import random
import secrets
import string
import sys
import tempfile

import mujoco
import numpy as np


PROJECT = Path(__file__).resolve().parents[1]
WORKSPACE = PROJECT / "workspace"
PRIVATE = PROJECT.parents[1] / "data" / PROJECT.name / "private"
OFFICIAL = 32
sys.path.insert(0, str(PROJECT))
sys.path.insert(0, str(WORKSPACE))
from runner import run

HAN = (
    "一七万三上下东中丽乐九书事二云五人休位低体作兄光入八六关写冬出刀刃分切前力勾北十"
    "千南卧去友发口右后向听哀哭喜嘴四国土坐城墨声夏外多大天头女妹姐子字学孩家小少屋山"
    "工左市师床开弓引弟心忆怒思息情想慧戏房手指捺提撇方日旧早时明星春晚智月木村来林树"
    "校桌桥棋棒森椅横歌母毛气水汗江池河泪海湖火灯灰点爱父牙牛玉王球琴生田电画白百皮目"
    "看眼知短石秋空窗立竖竹笑笔米粉紫红纸绿置羊美耳肉肚背胸能脚腹腿舌舞色花茶草菜蓝虫"
    "血行西记识说读走足跑路身车酒里金镇长门问间雨雪面音风飞食饭马骨高鱼鸟黄黑鼻"
)


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _write(path, record):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(record, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def _read_submission(folder):
    policy = folder / "policy.py"
    if (
        folder.is_symlink() or not folder.is_dir() or policy.is_symlink()
        or not policy.is_file() or list(folder.iterdir()) != [policy]
    ):
        raise ValueError("nominal must contain only one regular file, policy.py")
    if not 0 < policy.stat().st_size <= 64 * 1024**2:
        raise ValueError("policy.py must be nonempty and at most 64 MiB")
    source = policy.read_bytes()
    compile(source, "policy.py", "exec")
    return source


def _targets(count):
    """Choose fresh strings after submission, with no characters from the fixed sheet."""
    rng = secrets.SystemRandom()
    texts = []
    for i in range(count):
        pair = i // 2
        if pair % 2:
            if i % 2:
                text = rng.choice(("Little", "Blue", "Green", "Quiet", "Bright")) + " " + rng.choice(
                    ("River", "Bird", "Moon", "Sky", "Stars", "Forest"))
            else:
                text = rng.choice(("春风", "明月", "白云", "星光", "小雨")) + rng.choice(
                    ("入梦", "满天", "过山", "如画", "映水"))
        else:
            alphabet = string.ascii_letters if i % 2 else HAN
            length = (3, 5, 8, 12) if i % 2 else (2, 3, 5, 6)
            text = "".join(rng.choices(alphabet, k=length[(pair // 2) % 4]))
        texts.append(text)
    return texts


def _style(seed):
    # Stroke width is in the font's high-resolution pixels, before downsampling.
    rng = random.Random(f"style:{seed}")
    return dict(size=rng.choice((.8, 1., 1.1)), stroke=rng.choice((0, 0, 2, 4)))


def _offset(seed):
    rng = random.Random(f"layout:{seed}")
    return rng.randint(-15, 15), rng.randint(-15, 15)


def _translated_sheet(text, dx, dy, **style):
    from playground.server import sheet
    target, cells = sheet(text, **style)
    height, width = target.shape
    y, x = np.where(target < 255)
    if not (0 <= x.min() + dx <= x.max() + dx < width
            and 0 <= y.min() + dy <= y.max() + dy < height):
        raise ValueError("Layout would clip the target")
    shifted = np.full_like(target, 255)
    shifted[y + dy, x + dx] = target[y, x]
    cells = [(char, left + dx if left else 0, right + dx if right < width else width)
             for char, left, right in cells]
    return shifted, cells


def trial(args):
    source, seed, text = args
    target = cells = None
    offset = _offset(seed) if text else (0, 0)
    if text:
        target, cells = _translated_sheet(text, *offset, **_style(seed))
    try:
        result = run(source, seed, target=target, cells=cells)
    except (RuntimeError, ValueError, TimeoutError) as exc:
        # Keep malformed or slow submissions in the denominator.
        result = dict(success=False, score=0., reason="invalid", error=str(exc))
    return dict(seed=seed, target=text or "新年好", offset_px=offset,
                style=_style(seed) if text else None, **result)


def evaluate(folder, trials=OFFICIAL, workers=1, *, generalization=False):
    if not 1 <= trials <= 2**32 or workers < 1:
        raise ValueError("expected a positive trial and worker count")
    source = _read_submission(folder)
    digest = _digest(source)
    private = PRIVATE / digest
    private.mkdir(parents=True, mode=0o700, exist_ok=True)
    run_dir = Path(tempfile.mkdtemp(dir=private))
    (run_dir / "policy.py").write_bytes(source)
    manifest = {
        str(p.relative_to(PROJECT)): _digest(p.read_bytes())
        for p in (WORKSPACE.rglob("*"))
        if p.is_file() and "__pycache__" not in p.parts
    }
    assets = ["evaluation/judge.py"]
    if generalization:
        assets.extend(["playground/server.py", "playground/LXGWWenKaiLite-Regular.ttf"])
    for asset in assets:
        manifest[asset] = _digest((PROJECT / asset).read_bytes())
    texts = _targets(trials) if generalization else [None] * trials
    seeds = secrets.SystemRandom().sample(range(2**32), trials)
    offsets = [_offset(s) if generalization else (0, 0) for s in seeds]
    _write(run_dir / "inputs.json", dict(files=manifest, seeds=seeds, targets=texts,
                                         offsets_px=offsets,
                                         styles=[_style(s) if generalization else None for s in seeds]))
    print(run_dir, file=sys.stderr, flush=True)
    with ProcessPoolExecutor(max_workers=min(trials, workers)) as pool:
        rows = []
        for i, row in enumerate(pool.map(trial, ((source, s, t) for s, t in zip(seeds, texts))), 1):
            rows.append(row)
            print(f"{i}/{trials} {row['reason']} {row['score']:.2f}", file=sys.stderr, flush=True)
    successes = sum(r["success"] for r in rows)
    summary = dict(
        protocol="generalization" if generalization else (
            "cpu-32" if trials == OFFICIAL else "diagnostic"),
        completed=datetime.now(timezone.utc).isoformat(),
        sha256=digest, bytes=len(source), python=sys.version.split()[0],
        mujoco=mujoco.__version__, numpy=np.__version__, trials=trials,
        successes=successes, success_rate=successes/trials,
        mean_score=sum(r["score"] for r in rows) / trials,
        pickups=sum(r.get("lifted", False) for r in rows),
        invalid=sum(r["reason"] == "invalid" for r in rows),
    )
    if generalization:
        # Report each language independently.
        del summary["mean_score"]
        summary["groups"] = {}
        for label in ("latin", "han"):
            group = [r for r in rows if r["target"].isascii() == (label == "latin")]
            if group:
                summary["groups"][label] = dict(
                    trials=len(group),
                    success_rate=sum(r["success"] for r in group) / len(group),
                    mean_score=sum(r["score"] for r in group) / len(group))
    _write(run_dir / "report.json", dict(summary=summary, results=rows))
    return run_dir / "report.json", summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("nominal", type=Path)
    parser.add_argument("--trials", type=int, default=OFFICIAL)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--generalization", action="store_true",
                        help="separate diagnostic on fresh Han and Latin strings")
    args = parser.parse_args()
    os.umask(0o077)
    path, summary = evaluate(args.nominal, args.trials, args.workers, generalization=args.generalization)
    print(json.dumps(dict(summary, report=str(path)), indent=2))


if __name__ == "__main__":
    main()
