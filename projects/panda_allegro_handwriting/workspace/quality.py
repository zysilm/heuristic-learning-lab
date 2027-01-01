"""Privileged, read-only physics checks and writing diagnostics.

Called by the simulator after each 2 ms integration step. Nothing in this
module is an observation channel. Distances are in metres, forces in newtons.
"""

import math

import mujoco as mj
import numpy as np

from dexcraft import scene as S


def grip_score(positions, axis, margin):
    """One contact per digit, in the pen frame, with local +Z toward the cap."""
    fingers = positions.keys()
    angles = [math.atan2(y, x) for x, y, _ in positions.values()]
    spread = max((1 - math.cos(a - b)) / 2 for a in angles for b in angles)
    tripod = sum(k in fingers for k in ("thumb", "index", "middle")) / 3
    zone = sum(-.055 <= z <= -.015 for _, _, z in positions.values()) / len(positions)
    tilt = min(1., max(0., (axis - .35) / .35))
    return .35 * tripod + .20 * spread + .20 * zone + .15 * tilt + .10 * margin


class Quality:
    """Track physical gates, per-stroke pressure and grasp, and active motion."""

    def __init__(self, world):
        self.body = world.model.body("pen").id
        self.up_seconds = 0.
        self.nib_force = 0.
        self.grip = self.pressure = self.roughness = 0.
        self.fragments = self.moves = self.lost = 0
        self.previous_velocity = np.zeros(23)
        self.previous_pressure = None

    def _motion(self, world):
        # Sample at the policy clock, not the solver clock. Ignore idle intervals.
        velocity = world.data.qvel[world._v] / world.max_vel
        change = np.abs(velocity - self.previous_velocity)
        if max(np.max(np.abs(velocity)), np.max(np.abs(self.previous_velocity))) > .01:
            self.moves += 1
            self.roughness += min(1., float(np.max(change)) / .25)
        self.previous_velocity = velocity

    def update(self, world):
        m, d = world.model, world.data
        if round(d.time / m.opt.timestep) % round(world.dt / m.opt.timestep) == 0:
            self._motion(world)
        supported = False
        barrel_on_sheet = False
        digits = {}
        self.nib_force = 0.
        for i, (a, b) in enumerate(d.contact.geom):
            if a in world._pen:
                a, b = b, a
            if b not in world._pen:
                continue
            mj.mj_contactForce(m, d, i, world._force)
            normal = float(world._force[0])
            if normal <= 0:
                continue
            if m.geom_bodyid[a] == 0:
                supported = True
                if a == world._paper:
                    if b == world._nib:
                        self.nib_force += normal
                    else:
                        barrel_on_sheet = True
            elif a in world.finger_ids:
                name = world.finger_ids[a]
                if normal >= .01 and (name not in digits or normal > digits[name][0]):
                    digits[name] = (normal, i)

        world.held = len(digits) >= 2
        if world.held and not supported and d.site_xpos[world._tip, 2] >= S.PAPER_TOP + .002:
            self.up_seconds += m.opt.timestep
        else:
            self.up_seconds = 0.
        if world.held and not supported and d.xpos[self.body, 2] > S.TABLE_TOP + .020:
            world._held += 1
            if world._held * m.opt.timestep >= .2 - 1e-9:
                world.lifted = True
        else:
            world._held = 0
        if world.lifted:
            self.lost = 0 if world.held else self.lost + 1
            if self.lost * m.opt.timestep >= .1 - 1e-9:
                world.failed = "Dropped pen after pickup"
                return
        if self.nib_force < .02:
            self.previous_pressure = None
            return
        if not (world.lifted and world.held) or barrel_on_sheet:
            world.failed = "Nib pressed without a lifted, finger-held pen or with body support"
            return

        x, y, z = d.site_xpos[world._tip]
        if abs(z - S.PAPER_TOP) > .002 or abs(x) > .2 or not .05 <= y <= .35:
            world.failed = "Nib outside writing surface"
            return

        rot = d.xmat[self.body].reshape(3, 3)
        contacts = {k: (d.contact[i].pos - d.xpos[self.body]) @ rot
                    for k, (_, i) in digits.items()}
        lo, hi = world._limits
        q = d.qpos[world._q]
        margin = float(np.mean((q > lo + .05) & (q < hi - .05)))
        self.grip += grip_score(contacts, float(rot[2, 2]), margin)

        speed = S.INK_V_REF
        if self.previous_pressure is None:
            self.fragments += 1
            jump = 0.
        else:
            px, py = world.ink_points[-1][:2]
            speed = math.hypot(x - px, y - py) / m.opt.timestep
            jump = abs(self.nib_force - self.previous_pressure)
        self.previous_pressure = self.nib_force
        # These are grading preferences, not manufacturer force ratings.
        self.pressure += min(1., self.nib_force / .1, 2. / self.nib_force) / (1 + jump)
        width, _ = S.ink_deposit("pen", self.nib_force, speed)
        world.ink_points.append((float(x), float(y), width, float(d.time)))

    def components(self, points, travel_budget):
        n = len(points)
        if not n:
            return dict(grip=0., pressure=0., motion=0.)
        # Treat brief, local contact chatter as a single gesture for quality
        # only. Never bridge these gaps in the physical ink or raw fragments.
        length = 0.
        gestures = 1
        missed = 0
        for (px, py, _, pt), (x, y, _, t) in zip(points, points[1:]):
            distance = math.hypot(x - px, y - py) * 1000
            if (t - pt <= .00201 and distance <= 5.) or (t - pt <= .01601 and distance <= 1.):
                missed += max(0, round((t - pt) / .002) - 1)
                length += distance
            else:
                gestures += 1
        efficiency = min(1., 1.5 * travel_budget / max(1., length))
        continuity = min(1., length / (3 * gestures)) * n / (n + missed)
        smooth = 1 - self.roughness / self.moves if self.moves else 0.
        return dict(grip=100 * self.grip / n,
                    pressure=100 * self.pressure / n * continuity,
                    motion=100 * smooth * efficiency)
