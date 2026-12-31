"""Deterministic parking environment. All distances in metres, angles in radians."""
import argparse
import json
import math
import os
import random
import statistics
import tempfile
from pathlib import Path
from math import sin, cos, tan, pi

DT, LIMIT = .1, 450
STEER, RATE = math.radians(35), math.radians(45)
WB, OFFSET, HALF, WIDTH = 2.7, 1.35, 2.3, .92
TARGET_GAP = 0.30  # Soft preference in metres, never a collision threshold.


def scenario(seed):
    r = random.Random(seed).uniform
    length = r(5.6, 7.6)
    h = math.radians(r(-10, 10))
    return (length, r(.5, 5), r(3.1+max(0,-3.65*sin(h)), 4.2), h)


def geometry(length):
    return ((-4.6, .18, 0., 2.02), (length, .18, length+4.6, 2.02))


def bounds(p):
    x,y,h,v,d = p
    c,s = cos(h),sin(h)
    X,Y = x+OFFSET*c,y+OFFSET*s
    a,b = HALF*abs(c)+WIDTH*abs(s), HALF*abs(s)+WIDTH*abs(c)
    return X,Y,c,s,a,b


def clearance(p, cars):
    # Lower bound on Euclidean separation from the separating axes.
    X,Y,c,s,a,b = bounds(p)
    gap = Y-b
    for left,low,right,high in cars:
        dx,dy = X-(left+right)/2,Y-(low+high)/2
        sep = max(abs(dx)-HALF-a, abs(dy)-WIDTH-b,
                  abs(dx*c+dy*s)-HALF-a, abs(dy*c-dx*s)-WIDTH-b)
        gap = min(gap,sep)
    # Round-off in the axis projections must not turn touching into separation.
    return 0. if abs(gap) <= 1e-12 else gap


def body_metrics(p, cars):
    """Nearest vehicle gap and outermost body y at a collision-free pose."""
    X, Y, c, s, a, b = bounds(p)
    outer = Y + b
    gap = math.inf
    for left, low, right, high in cars:
        # A separating axis often gives the exact answer for parallel cars.
        dx = max(left - X - a, X - a - right, 0.)
        dy = max(low - Y - b, Y - b - high, 0.)
        lower = math.hypot(dx, dy)
        if lower >= gap:
            continue
        if s == 0:
            gap = lower
            continue
        # For disjoint rectangles a closest pair includes a corner of one
        # rectangle and its projection onto the other (including endpoints).
        for u in (-HALF, HALF):
            for v in (-WIDTH, WIDTH):
                x, y = X + c*u - s*v, Y + s*u + c*v
                gap = min(gap, math.hypot(max(left-x, x-right, 0.),
                                          max(low-y, y-high, 0.)))
        for x in (left-X, right-X):
            for y in (low-Y, high-Y):
                gap = min(gap, math.hypot(max(abs(c*x+s*y)-HALF, 0.),
                                          max(abs(c*y-s*x)-WIDTH, 0.)))
    return gap, outer


def advance(p, distance, d, v):
    x,y,h,_,_ = p
    turn = distance*tan(d)/WB
    half = turn/2
    chord = distance*sin(half)/half if half else distance
    return (x+chord*cos(h+half), y+chord*sin(h+half),
            (h+turn+pi)%(2*pi)-pi, v, d)


def swept(p, distance, d, cars):
    # Every corner is within 3.77 m of the rear axle.
    travel = abs(distance)*(1+3.77*abs(tan(d))/WB)
    if clearance(p,cars) > travel:
        return True
    mid = advance(p,distance/2,d,0)
    gap = clearance(mid,cars)
    if gap > travel/2:
        return True
    if gap <= 0 or travel < 1e-5:
        return False
    return swept(p,distance/2,d,cars) and swept(mid,distance/2,d,cars)


def parked(p,length):
    X,Y,c,s,a,b = bounds(p)
    return (a <= X <= length-a and b <= Y <= 2.5-b
            and abs(p[2]) <= pi/36 and p[3] == 0)


class Env:
    def __init__(self,seed=0):
        self.reset(seed)

    def reset(self,seed):
        L,x,y,h = scenario(seed)
        return self.reset_pose(L, x, y, h)

    def reset_pose(self, L, x, y, h):
        self.length = L
        self.cars = geometry(L)
        self.state = (L+x,y,h,0.,0.)
        self.steps = self.hold = self.shifts = self.direction = 0
        self.effort = 0.
        self.min_gap_m, self.start_outer_m = body_metrics(self.state, self.cars)
        self.peak_outer_m = self.start_outer_m
        self.close_cost_s = 0.
        self.status = 'running'
        return self.observe()

    def quality(self):
        extra = self.peak_outer_m - self.start_outer_m
        return dict(min_gap_m=self.min_gap_m, peak_outer_m=self.peak_outer_m,
                    extra_width_m=extra, close_cost_s=self.close_cost_s,
                    maneuver_cost=self.close_cost_s + extra)

    def observe(self):
        return dict(state=self.state, cars=self.cars, slot=(0.,0.,self.length,2.5),
                    step=self.steps, hold=self.hold)

    def step(self,action):
        if self.status != 'running':
            raise RuntimeError('reset required')
        if (type(action) not in (tuple,list) or len(action)!=2 or
            any(type(n) not in (float,int) or not -1e100<n<1e100 for n in action)
            or abs(action[0])>STEER or abs(action[1])>3):
            self.status = 'invalid'
            return self.observe(), self.status
        target,acc = action
        p = self.state
        v,d0 = p[3:]
        d = d0+max(-RATE*DT,min(RATE*DT,target-d0))
        cap = 3 if v*acc<0 else 2
        w = min(3.,max(-3.,v+DT*max(-cap,min(cap,acc))))
        if v*w<0 or abs(w)<1e-12:
            w = 0.
        distance = DT*(v+w)/2
        self.steps += 1
        self.effort += ((w-v)/(.1*3))**2 + ((d-d0)/(.1*RATE))**2
        if w:
            sign = 1 if w>0 else -1
            self.shifts += int(self.direction == -sign)
            self.direction = sign
        self.state = advance(p,distance,d,w)
        if not swept(p,distance,d,self.cars):
            self.status = 'collision'
        else:
            mid = advance(p, distance/2, d, 0)
            gap, outer = body_metrics(mid, self.cars)
            end_gap, end_outer = body_metrics(self.state, self.cars)
            self.min_gap_m = min(self.min_gap_m, gap, end_gap)
            self.peak_outer_m = max(self.peak_outer_m, outer, end_outer)
            self.close_cost_s += DT * max(0., 1 - gap/TARGET_GAP)**2
            self.hold = self.hold+1 if parked(self.state,self.length) else 0
            if self.hold>=5:
                self.status = 'success'
            elif self.steps>=LIMIT:
                self.status = 'timeout'
        return self.observe(), self.status


def episode(controller,seed,trace=None):
    e = Env(seed)
    frames = [e.state]
    while e.status=='running':
        try:
            action = controller(e.observe())
        except Exception:
            e.status = 'error'
            break
        e.step(action)
        if trace and e.status!='invalid':
            frames.append(e.state)
    if trace:
        path = Path(trace)
        path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile('w',dir=path.parent,delete=False) as f:
            json.dump(dict(length=e.length,frames=frames,status=e.status),f)
        os.replace(f.name,path)
    return dict(seed=seed,status=e.status,steps=e.steps,shifts=e.shifts,
                effort=e.effort/max(1,e.steps),end=e.state, **e.quality())


def summary(rows):
    wins = [r for r in rows if r['status']=='success']
    n,k = len(rows),len(wins)
    p,z = k/n,1.96
    center = (p+z*z/(2*n))/(1+z*z/n)
    radius = z*math.sqrt((p*(1-p)+z*z/(4*n))/n)/(1+z*z/n)
    return dict(n=n,wins=k,rate=p,wilson95=[max(0,center-radius),min(1,center+radius)],
                outcomes={s:sum(r['status']==s for r in rows) for s in sorted({r['status'] for r in rows})},
                **{key:statistics.mean(r[key] for r in wins) if k else None
                   for key in ('min_gap_m','peak_outer_m','extra_width_m',
                               'close_cost_s','maneuver_cost','effort','shifts','steps')})


def best_candidates(results):
    """Return all tied winners from summaries with byte counts on a common batch."""
    if not results or len({r['n'] for r in results}) != 1:
        raise ValueError('Expected results from the same nonempty batch')
    top = max(r['wins'] for r in results)
    if not top:
        return []
    eligible = [r for r in results if r['wins'] and
                200 * (top - r['wins']) <= r['n']]
    def key(r):
        return r['maneuver_cost'], r['effort'], r['shifts'], r['bytes']
    best = min(map(key, eligible))
    return [r for r in eligible if key(r) == best]


def batch(factory,seeds):
    return [episode(factory(),seed) for seed in seeds]


def load(path):
    scope = {'__name__':'policy'}
    exec(compile(Path(path).read_bytes(),'policy.py','exec'),scope)
    return scope['act']


if __name__=='__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('file',nargs='?')
    parser.add_argument('--seed',type=int,default=0)
    parser.add_argument('--count',type=int,default=1)
    args = parser.parse_args()
    if args.count<1:
        parser.error('count must be positive')
    rows = []
    for i in range(args.count):
        act = load(args.file) if args.file else lambda obs:(0,0)
        row = episode(act,args.seed+i,None if i else 'replay.json')
        if not i:
            print(json.dumps(row))
        rows.append(row)
    print(json.dumps(summary(rows)))
