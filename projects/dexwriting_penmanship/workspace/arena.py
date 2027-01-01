"""One continuous DexWriting table, pen and paper trial.

Adapted from DexCraft's hybrid controller, table reset and ink deposition
(env.py, Apache-2.0). This adapter omits demonstrations, grasp initialization,
assists and rewards. It requires direct nib contact and continuous pickup.
"""
import math

import mujoco as mj
import numpy as np

from dexcraft import scene as S

JOINTS = tuple(S.ALL_JOINTS)
ARM = len(S.ARM_JOINTS)  # UR5e plus wrist roll
MAX_TICKS = 6000
SUBSTEPS = 5
HOLD_STEPS = 100  # 200 ms at 500 Hz


def valid_pose(pose):
    """Table pose in metres and radians, excluding initial paper overlaps."""
    x, y, yaw = pose
    return (0.26 <= x <= 0.34 and 0.1 <= y <= 0.3 and -math.pi <= yaw <= math.pi
            and x >= 0.2 + 0.07 * abs(math.cos(yaw)) + 0.0045)


def sample_pose(rng):
    while True:
        pose = tuple(rng.uniform([0.26, 0.1, -math.pi], [0.34, 0.3, math.pi]))
        if valid_pose(pose):
            return pose


class World:
    """Independent episode. Only observe() and step() results go to policies."""
    dt = 0.01

    def __init__(self, seed=0, pose=None, record=False):
        poses, vision = np.random.SeedSequence(seed).spawn(2)
        self._vision = np.random.default_rng(vision)
        self.pose = sample_pose(np.random.default_rng(poses)) if pose is None else tuple(map(float, pose))
        if not valid_pose(self.pose):
            raise ValueError("Invalid (x, y, yaw) or pen would overlap paper")
        m = self.model = S.build_model(grip=None, tool="pen")
        if m.nu != 34 or not math.isclose(SUBSTEPS * m.opt.timestep, self.dt):
            raise ValueError("Unexpected DexWriting model or timestep")
        d = self.data = mj.MjData(m)
        self._q = np.array([m.joint(j).qposadr[0] for j in JOINTS])
        self._v = np.array([m.joint(j).dofadr[0] for j in JOINTS])
        self._arm = self._v[:ARM]
        self._pq = int(m.jnt_qposadr[m.body("pen").jntadr[0]])
        self._nib = m.geom("pen_nib").id
        self._paper = m.geom("paper").id
        self._table = m.geom("table").id
        self._tip = m.site("pen_tip").id
        self._pen = set(np.flatnonzero(m.geom_bodyid == m.body("pen").id))
        self._fingers = {g for g in range(m.ngeom)
                         if m.geom(g).name.startswith(("thumb_", "index_", "middle_", "ring_", "pinky_"))}
        self._force = np.zeros(6)
        self._limits = np.array([S.JOINT_RANGE[j] for j in JOINTS[:ARM]]).T
        self.max_vel = np.array([S.MAX_VEL[j] for j in JOINTS])
        self.max_torque = m.actuator_forcerange[:, 1].copy()
        self._motor = np.zeros(34)

        mj.mj_resetDataKeyframe(m, d, 0)
        d.qpos[self._q[ARM + len(S.WRIST_JOINTS):]] = 0.0
        d.ctrl[:] = d.qpos[self._q]
        self._target = d.ctrl[:ARM].copy()
        x, y, yaw = self.pose
        d.qpos[self._pq:self._pq+3] = [x, y, S.TABLE_TOP + S.PEN_RADIUS]
        d.qpos[self._pq+3:self._pq+7] = S.pen_quat([math.cos(yaw), math.sin(yaw), 0])
        mj.mj_forward(m, d)
        self.tick = self._held = 0
        self.active = self.lifted = self.held = self._closed = False
        self.failed = ""
        self.ink_points = []
        self._sample_camera()
        self.preview = None
        try:
            from preview import Preview
            self.preview = Preview(self, record=record)
        except Exception:
            if record:  # an explicitly requested recorder must be available
                raise

    def _sample_camera(self):
        # The positive local z axis points from nib to cap.
        pen = self.data.qpos[self._pq:self._pq+7]
        direction = np.empty(3)
        mj.mju_rotVecQuat(direction, np.array([0., 0., 1.]), pen[3:])
        position = pen[:3] + self._vision.uniform(-0.001, 0.001, 3)
        direction += self._vision.uniform(-0.01, 0.01, 3)
        direction /= np.linalg.norm(direction)
        self._camera = np.concatenate((position, direction))

    def observe(self):
        """Repeated reads within one tick do not draw more camera samples."""
        d = self.data
        tau = d.actuator_force + self._motor + d.qfrc_constraint[self._v]
        limit = 4 * self.max_torque
        return dict(tick=self.tick, q=d.qpos[self._q].tolist(), dq=d.qvel[self._v].tolist(),
                    torque=np.clip(tau, -limit, limit).tolist(), pen=self._camera.tolist())

    @property
    def tip_height(self):
        """Signed metres above the sheet, from the latest integrated free joint."""
        pen = self.data.qpos[self._pq:self._pq+7]
        offset = np.empty(3)
        mj.mju_rotVecQuat(offset, self.model.site_pos[self._tip], pen[3:])
        return float(pen[2] + offset[2] - S.PAPER_TOP)

    def _contacts(self):
        m, d = self.model, self.data
        held = False
        supported = False
        force = 0.0
        for i, (a, b) in enumerate(d.contact.geom):
            if a in self._pen:
                a, b = b, a
            if b not in self._pen:
                continue
            if a == self._table or a == self._paper:
                supported = True
            if a in self._fingers and not held:
                mj.mj_contactForce(m, d, i, self._force)
                held = self._force[0] > 0
            elif a == self._paper and b == self._nib:
                mj.mj_contactForce(m, d, i, self._force)
                force += abs(self._force[0])

        self.held = bool(held)
        if held and not supported and d.qpos[self._pq + 2] > S.TABLE_TOP + 0.020:
            self._held += 1
            if self._held >= HOLD_STEPS:
                self.lifted = True
        else:
            self._held = 0

        tip = d.site_xpos[self._tip]
        if force <= 0 or tip[2] > S.PAPER_TOP + 0.002:
            return
        if not self.lifted or not held:
            self.failed = "Nib marked paper before pickup or without finger contact"
            return
        if abs(tip[0]) > 0.2 or not 0.05 <= tip[1] <= 0.35:
            return
        speed = S.INK_V_REF
        if self.ink_points:
            x, y, _, t = self.ink_points[-1]
            elapsed = d.time - t
            if 0 < elapsed < 0.05:
                speed = math.hypot(tip[0] - x, tip[1] - y) / elapsed
        width, _ = S.ink_deposit("pen", force, speed)
        self.ink_points.append((float(tip[0]), float(tip[1]), width, d.time))

    def step(self, action):
        """Advance one 10 ms control period, stopping early on failure."""
        if self.failed or self._closed or self.tick >= MAX_TICKS:
            raise RuntimeError("Episode has ended")
        a = np.asarray(action)
        if (a.shape != (34,) or a.dtype.kind not in "iuf" or not np.isfinite(a).all()
                or (a < -1).any() or (a > 1).any()):
            raise ValueError("Expected 34 finite numbers in [-1, 1]")
        self.active = self.active or bool(a.any())
        m, d = self.model, self.data
        self._target += a[:ARM] * self.max_vel[:ARM] * self.dt
        np.clip(self._target, *self._limits, out=self._target)
        for _ in range(SUBSTEPS):
            d.qfrc_applied[:] = 0
            S.compensate_arm_gravity(m, d, self._arm)
            speed = np.abs(d.qvel[self._v[ARM:]])
            factor = np.clip(1 - speed / (1.5 * self.max_vel[ARM:]), 0, 1)
            self._motor[ARM:] = a[ARM:] * (self.max_torque[ARM:] * factor)
            d.qfrc_applied[self._v[ARM:]] = self._motor[ARM:]
            d.ctrl[:ARM] = self._target
            d.ctrl[ARM:] = d.qpos[self._q[ARM:]]
            mj.mj_step(m, d)
            if d.warning.number.any() or not np.isfinite(d.qpos).all():
                self.failed = "Physics warning or nonfinite state"
                break
            self._contacts()
            if self.failed:
                break
        self.tick += 1
        self._sample_camera()
        if self.preview is not None:
            try:
                self.preview.step(self)
            except Exception:
                self.preview = None
        return self.observe()

    def finish(self):
        """Stop an early trial and publish its final preview if available."""
        if not self._closed and self.preview is not None:
            try:
                self.preview.finish(self)
            except Exception:
                self.preview = None
        self._closed = True
