"""Private reference data. Only the scorer sees character names and medians."""
from functools import lru_cache
import json
from pathlib import Path

import numpy as np


@lru_cache(maxsize=1)
def _load():
    return json.loads(Path(__file__).with_name("hanzi_medians.json").read_text(encoding="utf-8"))


def supports(cells):
    return cells is None or all(char in _load() for char, _, _ in cells)


def _sample(line):
    """Sample by arc length. Writing speed and duplicated points do not change shape."""
    t = np.r_[0., np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]
    return np.column_stack([np.interp(np.linspace(0, t[-1], 24), t, x) for x in line.T])


def _expected(target, cells):
    for char, left, right in cells:
        y, x = np.where(target[:, left:right] < 128)
        lines = [np.asarray(s) * [1, -1] for s in _load()[char]]
        p = np.vstack(lines)
        scale = np.maximum(0, np.array([np.ptp(x), np.ptp(y)]) - 1) / np.maximum(np.ptp(p, 0), 1e-8)
        center = [left + (x.min() + x.max() + 1) / 2, (y.min() + y.max() + 1) / 2]
        origin = (p.min(0) + p.max(0)) / 2
        for line in lines:
            yield _sample((line - origin) * scale + center)


def _written(points):
    line = []
    for x, y, _, t in points:
        u, v = (x + .2) * 1000, (.35 - y) * 1000
        if line and (t - prev > .00201 or (u-line[-1][0])**2 + (v-line[-1][1])**2 > 25.000001):
            yield np.asarray(line)
            line = []
        line.append((u, v))
        prev = t
    if line:
        yield np.asarray(line)


def stroke_score(points, target, cells):
    """Order-preserving soft matching, with extra and missed strokes penalized."""
    if not supports(cells):
        return None
    if not points:
        return 0.
    if cells is None:
        from metrics import GLYPHS
        cells = GLYPHS
    refs = np.array(list(_expected(target, cells)))
    # Bound work for a policy that repeatedly taps the paper.
    lines = list(_written(points))
    if len(lines) > 4 * len(refs):
        return 0.
    row = np.zeros(len(refs) + 1)
    for line in lines:
        if len(line) < 2:
            continue
        sample = _sample(line)
        distance = np.linalg.norm(refs - sample, axis=2).mean(axis=1)
        reverse = np.linalg.norm(refs - sample[::-1], axis=2).mean(axis=1)
        weight = np.clip((6 - distance) / 4, 0., 1.)
        weight[reverse <= distance] = 0.
        row[1:] = np.maximum.accumulate(np.maximum(row[1:], row[:-1] + weight))
    return float(200 * row[-1] / (len(lines) + len(refs)))
