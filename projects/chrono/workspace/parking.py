"""Chrono parallel parking with idle drive and the V3 driving score."""

import argparse
import json
import math
import os
import random
import statistics
import tempfile
from math import cos, pi, sin
from pathlib import Path

DT, LIMIT = 0.1, 1800
RATE = math.radians(45)
HALF, WIDTH = 2.46, 0.93
TARGET_GAP, MAX_HEADING, MAX_CURB = 0.30, math.radians(3), 0.30
SCORE_VERSION = 3
# Local center and half extents. Mirrors sit above curb height.
PARTS = ((0.0, 0.0, HALF, WIDTH), (0.75, 1.01, 0.12, 0.08), (0.75, -1.01, 0.12, 0.08))


def scenario(seed):
    r = random.Random(seed).uniform
    length = r(5.92, 7.92)
    h = math.radians(r(-10, 10))
    return length, r(0.5, 5), r(3.35 + HALF * abs(sin(h)), 4.4), h


def geometry(length):
    return tuple(
        (x + u - a, 1.11 + w - b, x + u + a, 1.11 + w + b)
        for x in (-HALF, length + HALF)
        for u, w, a, b in PARTS
    )


def bounds(p):
    x, y, h = p[:3]
    c, s = cos(h), sin(h)
    return x, y, c, s, HALF * abs(c) + WIDTH * abs(s), HALF * abs(s) + WIDTH * abs(c)


def metrics(p, cars):
    """Minimum separating-axis bound, exact clearance and swept-width sample."""
    x, y, c, s, _, b = bounds(p)
    margin = y - b
    gap, outer = math.inf, y + b
    for u, w, A, B in PARTS:
        X, Y = x + c * u - s * w, y + s * u + c * w
        a, b = A * abs(c) + B * abs(s), A * abs(s) + B * abs(c)
        outer = max(outer, Y + b)
        for left, low, right, high in cars:
            dx, dy = X - (left + right) / 2, Y - (low + high) / 2
            l, r = (right - left) / 2, (high - low) / 2
            sep = max(
                abs(dx) - l - a,
                abs(dy) - r - b,
                abs(dx * c + dy * s) - A - l * abs(c) - r * abs(s),
                abs(dy * c - dx * s) - B - l * abs(s) - r * abs(c),
            )
            margin = min(margin, sep)
            if sep <= 1e-12:
                gap = 0.0
            elif sep < gap:
                for i, j in ((-A, -B), (-A, B), (A, -B), (A, B)):
                    gap = min(
                        gap,
                        math.hypot(
                            max(0, abs(dx + c * i - s * j) - l),
                            max(0, abs(dy + s * i + c * j) - r),
                        ),
                    )
                for i, j in (
                    (dx - l, dy - r),
                    (dx - l, dy + r),
                    (dx + l, dy - r),
                    (dx + l, dy + r),
                ):
                    gap = min(
                        gap,
                        math.hypot(
                            max(0, abs(c * i + s * j) - A),
                            max(0, abs(c * j - s * i) - B),
                        ),
                    )
    return margin, gap, outer


def parked(p, length):
    X, Y, c, s, a, b = bounds(p)
    return (
        abs(p[3]) <= 0.03
        and abs(p[2]) <= MAX_HEADING + 1e-12
        and a <= X <= length - a
        and b < Y <= 2.5 - b
        and Y - WIDTH * c + HALF * abs(s) <= MAX_CURB + 1e-12
    )


class Env:
    def __init__(self, seed=0, pose=None):
        self.reset_pose(*(pose if pose is not None else scenario(seed)))

    def reset(self, seed):
        return self.reset_pose(*scenario(seed))

    def reset_pose(self, L, x, y, h):
        self.length = L
        self.cars = geometry(L)
        if metrics((L + x, y, h), self.cars)[0] <= 1e-12:
            raise ValueError("Start clear of the parked vehicles and curb.")
        from vehicle import Sedan

        self.engine = Sedan(L + x, y, h, self.cars, PARTS)
        self.state = self.engine.state()
        self.steps = self.hold = self.shifts = 0
        self.peak_lat = self.peak_long = 0.0
        self.variation = self.accel = self.steer_rate = 0.0
        self.steering = 0.0
        self.margin, self.min_gap_m, self.start_outer_m = metrics(self.state, self.cars)
        if self.margin <= 1e-12:
            raise ValueError("Start too close to an obstacle.")
        self.peak_outer_m = self.start_outer_m
        self.close_cost_s = 0.0
        self.moved = False
        self.status = "running"
        self.frames = [[*self.state, 0, 0, 1, 0.0, 1.0]]
        return self.observe()

    def quality(self):
        extra = self.peak_outer_m - self.start_outer_m
        X, Y, c, s, a, _b = bounds(self.state)
        curb = Y - WIDTH * c
        front, rear = curb + HALF * s, curb - HALF * s
        center = abs(X - self.length / 2)
        seconds = self.steps * DT
        # Include the return to rest, even for steering on the last tick.
        variation = self.variation + abs(self.accel) / 3 + abs(self.steer_rate) / RATE
        front_gap, rear_gap = self.length - X - a, X - a
        imbalance = abs(front_gap - rear_gap)
        points = {}
        if self.status == "success":
            lateral = max(abs(front - 0.18), abs(rear - 0.18))
            # Leave room for setup and final centering. Repeated shuttling
            # after those first two shifts costs twice as much in the exponent.
            shift_cost = self.shifts + max(0, self.shifts - 2)
            points = {
                "changes": 20 * 2 ** (-shift_cost / 4),
                "time": 15 * 2 ** (-seconds / 20),
                "clearance": 10 * min(1.0, self.min_gap_m / TARGET_GAP)
                + 10 * 2 ** (-self.close_cost_s / 0.5),
                "width": 15 * 2 ** (-extra / 0.5),
                "placement": 5 * max(0.0, 1 - lateral / 0.18)
                + 10 * 2 ** (-max(0.0, imbalance - 0.10) / 0.30),
                "smoothness": 5
                * (
                    2 ** (-variation / 12)
                    + 2 ** (-max(0.0, self.peak_lat - 1.5))
                    + 2 ** (-max(0.0, self.peak_long - 2.0))
                ),
            }
        return {
            "score_version": SCORE_VERSION,
            "score": sum(points.values()),
            "points": points,
            "time_s": seconds,
            "min_gap_m": self.min_gap_m,
            "peak_outer_m": self.peak_outer_m,
            "extra_width_m": extra,
            "close_cost_s": self.close_cost_s,
            "variation": variation,
            "front_curb_m": front,
            "rear_curb_m": rear,
            "front_gap_m": front_gap,
            "rear_gap_m": rear_gap,
            "gap_difference_m": imbalance,
            "peak_lateral_mps2": self.peak_lat,
            "peak_longitudinal_mps2": self.peak_long,
            "center_error_m": center,
            "heading_error_deg": abs(math.degrees(self.state[2])),
        }

    def observe(self):
        return {
            "state": self.state,
            "cars": self.cars,
            "slot": (0.0, 0.0, self.length, 2.5),
            "step": self.steps,
            "hold": self.hold,
            "gear": self.engine.gear,
            "steering": self.steering,
            "parts": PARTS,
        }

    def trace(self):
        return {
            "length": self.length,
            "frames": self.frames,
            "status": self.status,
            "quality": self.quality(),
        }

    def step(self, action):
        from preview import sample
        from vehicle import TICKS

        if self.status != "running":
            raise RuntimeError("reset required")
        if (
            type(action) not in (tuple, list)
            or len(action) not in (4, 5)
            or (len(action) == 5 and action[4] not in (0, 1))
            or any(type(n) not in (float, int) or not -1 <= n <= 1 for n in action)
            or min(action[1:3]) < 0
            or action[3] not in (-1, 1)
        ):
            self.status = "invalid"
            return self.observe(), self.status
        target, gas, brake, gear = action[:4]
        finish = len(action) == 4 or action[4] == 1
        eng = self.engine
        old = self.state
        if abs(old[3]) > 0.05:
            gear = eng.gear
        # Initial direction selection is free. Rejected requests and velocity
        # oscillations during brake locking cannot add shifts.
        if self.moved and gear != eng.gear:
            self.shifts += 1
        vx, vy = eng.velocity()
        self.steering += max(-0.15, min(0.15, target - self.steering))
        eng.command(self.steering, gas, brake, gear)
        last = old[:3]
        for k in range(1, TICKS + 1):
            contact = eng.tick()
            now = eng.pose()
            change = math.hypot(now[0] - last[0], now[1] - last[1])
            # 2.64 m bounds every body and mirror corner about the chassis origin.
            motion = change + 2.64 * abs(math.remainder(now[2] - last[2], 2 * pi))
            self.margin -= motion
            if self.margin <= 0 or contact or k in (TICKS // 2, TICKS):
                self.margin, gap, outer = metrics(now, self.cars)
                if contact or self.margin <= motion + 1e-12:
                    self.status = "collision"
                    break
                if k in (TICKS // 2, TICKS):
                    self.min_gap_m = min(self.min_gap_m, gap)
                    self.peak_outer_m = max(self.peak_outer_m, outer)
                    if k == TICKS // 2:
                        self.close_cost_s += DT * max(0.0, 1 - gap / TARGET_GAP) ** 2
            last = now
        self.steps += 1
        self.state = eng.state()
        x, y, heading, v, d = self.state
        self.moved |= math.hypot(x - self.frames[0][0], y - self.frames[0][1]) >= 0.1
        if not all(map(math.isfinite, self.state)):
            self.status = "error"
            return self.observe(), self.status
        # Project the world-space chassis COM velocity difference onto the
        # midpoint heading to retain cornering acceleration at constant speed.
        ux, uy = eng.velocity()
        yaw = old[2] + math.remainder(heading - old[2], 2 * pi) / 2
        ax, ay = (ux - vx) / DT, (uy - vy) / DT
        self.peak_lat = max(self.peak_lat, abs(ay * cos(yaw) - ax * sin(yaw)))
        self.peak_long = max(self.peak_long, abs(ax * cos(yaw) + ay * sin(yaw)))
        accel, rate = (v - old[3]) / DT, (d - old[4]) / DT
        self.variation += (
            abs(accel - self.accel) / 3 + abs(rate - self.steer_rate) / RATE
        )
        self.accel, self.steer_rate = accel, rate
        if self.status == "running":
            holding = (
                finish
                and gas == 0
                and brake >= 0.15
                and parked(self.state, self.length)
            )
            self.hold = self.hold + 1 if holding else 0
            if abs(v) > 3.05:
                self.status = "overspeed"
            elif self.hold >= 5:
                self.status = "success"
            elif self.steps >= LIMIT:
                self.status = "timeout"
        self.frames.append([*self.state, self.shifts, self.hold, eng.gear, gas, brake])
        sample(self)
        return self.observe(), self.status


def episode(controller, seed, trace=None):
    e = Env(seed)
    while e.status == "running":
        try:
            action = controller(e.observe())
        except Exception:  # noqa: BLE001 - mark a broken policy as a failed episode
            e.status = "error"
            break
        e.step(action)
    quality = e.quality()
    if trace:
        path = Path(trace)
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as f:
            json.dump(e.trace(), f)
        os.replace(f.name, path)
    return dict(
        seed=seed,
        status=e.status,
        steps=e.steps,
        shifts=e.shifts,
        end=e.state,
        **quality,
    )


def summary(rows):
    if not rows or any(r.get("score_version") != SCORE_VERSION for r in rows):
        raise ValueError("Expected a nonempty batch of version 3 trials")
    wins = [r for r in rows if r["status"] == "success"]
    n, k = len(rows), len(wins)
    p, z = k / n, 1.96
    center = (p + z * z / (2 * n)) / (1 + z * z / n)
    radius = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / (1 + z * z / n)
    points = {
        name: math.fsum(r["points"][name] for r in wins) / n
        for name in ("changes", "time", "clearance", "width", "placement", "smoothness")
    }
    return dict(
        score_version=SCORE_VERSION,
        score=statistics.mean(r["score"] for r in rows),
        points=points,
        n=n,
        wins=k,
        rate=p,
        wilson95=[max(0, center - radius), min(1, center + radius)],
        outcomes={
            s: sum(r["status"] == s for r in rows)
            for s in sorted({r["status"] for r in rows})
        },
        **{
            key: statistics.mean(r[key] for r in wins) if k else None
            for key in (
                "min_gap_m",
                "peak_outer_m",
                "extra_width_m",
                "close_cost_s",
                "variation",
                "shifts",
                "steps",
                "time_s",
                "front_curb_m",
                "rear_curb_m",
                "front_gap_m",
                "rear_gap_m",
                "gap_difference_m",
                "peak_lateral_mps2",
                "peak_longitudinal_mps2",
                "center_error_m",
                "heading_error_deg",
            )
        },
    )


def best_candidates(results):
    """Return all tied winners from summaries with byte counts on a common batch."""
    if (
        not results
        or len({r["n"] for r in results}) != 1
        or any(r.get("score_version") != SCORE_VERSION for r in results)
    ):
        raise ValueError("Expected version 3 results from the same nonempty batch")
    top = max(r["wins"] for r in results)
    if not top:
        return []
    eligible = [r for r in results if r["wins"] and 200 * (top - r["wins"]) <= r["n"]]

    def key(r):
        return -r["score"], r["bytes"]

    best = min(map(key, eligible))
    return [r for r in eligible if key(r) == best]


def batch(factory, seeds):
    return [episode(factory(), seed) for seed in seeds]


def load(path):
    scope = {"__name__": "policy"}
    exec(compile(Path(path).read_bytes(), "policy.py", "exec"), scope)  # noqa: S102 - user-reviewed policy
    return scope["act"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", nargs="?")
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--count", type=int, default=1)
    args = parser.parse_args()
    if args.count < 1:
        parser.error("count must be positive")
    rows = []
    for i in range(args.count):
        act = load(args.file) if args.file else lambda obs: (0, 0, 1, 1)
        row = episode(act, args.seed + i, None if i else "replay.json")
        if not i:
            print(json.dumps(row))
        rows.append(row)
    print(json.dumps(summary(rows)))
