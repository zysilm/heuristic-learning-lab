"""One continuous tabletop episode, using the assembled Panda + Allegro model."""
import math

import mujoco as mj
import numpy as np

from dexcraft import scene as S
from quality import Quality

JOINTS = tuple(S.ALL_JOINTS)
ARM = 7
MAX_TICKS = 6000
SUBSTEPS = 5
CAMERA_PERIOD = 10
CAMERA_DELAY = 2
FINGERS = {"ff": "index", "mf": "middle", "rf": "ring", "th": "thumb"}
# Visual meshes, mount and work surfaces. Exclude collision proxies (group 3).
VISIBLE = np.array([1, 1, 1, 0, 0, 0], dtype=np.uint8)


def valid_pose(pose):
    """Table pose in metres and radians, excluding initial paper overlaps."""
    x, y, yaw = pose
    return (0.26 <= x <= 0.34 and 0.1 <= y <= 0.3 and -math.pi <= yaw <= math.pi
            and x >= .2 + S.PEN_HALF * abs(math.cos(yaw)) + S.PEN_RADIUS)


def sample_pose(rng):
    while True:
        pose = tuple(rng.uniform([.26, .1, -math.pi], [.34, .3, math.pi]))
        if valid_pose(pose):
            return pose


class World:
    """Independent episode. Only observe() and step() results go to policies."""
    dt = .01

    def __init__(self, seed=0, pose=None, record=False):
        poses, vision, physical = np.random.SeedSequence(seed).spawn(3)
        self._vision = np.random.default_rng(vision)
        self.pose = sample_pose(np.random.default_rng(poses)) if pose is None else tuple(map(float, pose))
        if not valid_pose(self.pose):
            raise ValueError("Invalid (x, y, yaw) or pen would overlap paper")
        # These are engineering sensitivity ranges, not measured properties.
        rng = np.random.default_rng(physical)
        self.params = dict(mass=rng.uniform(.020, .030), hand_mu=rng.uniform(.5, 1.2),
                           table_mu=rng.uniform(.45, .75), paper_mu=rng.uniform(.3, .5))
        self._compensation = rng.uniform(.95, 1.)
        m = self.model = S.build_model(**self.params)
        if m.nu != 23 or not math.isclose(SUBSTEPS * m.opt.timestep, self.dt):
            raise ValueError("Unexpected Panda + Allegro model or timestep")
        d = self.data = mj.MjData(m)
        self._q, self._v = m.jnt_qposadr[:23], m.jnt_dofadr[:23]
        self._body = m.body("pen").id
        self._pq = int(m.jnt_qposadr[m.body("pen").jntadr[0]])
        self._nib, self._paper, self._table = (m.geom(g).id for g in ("pen_nib", "paper", "table"))
        self._tip = m.site("pen_tip").id
        self._pen = set(np.flatnonzero(m.geom_bodyid == self._body))
        self.finger_ids = {
            g: name for g, bid in enumerate(m.geom_bodyid) for key, name in FINGERS.items()
            if m.geom_contype[g] and m.body(bid).name.startswith(f"robot-{key}_")
        }
        self._fingers = set(self.finger_ids)
        self._force = np.zeros(6)
        self._limits = m.jnt_range[:23].T
        self.max_vel = S.MAX_VEL.copy()
        self.max_torque = S.MAX_TORQUE.copy()
        self._kp = m.actuator_gainprm[:, 0]
        self._ref_vel = np.zeros(23)
        self._max_change = S.MAX_ACC * m.opt.timestep
        self._overspeed = np.zeros(23, dtype=int)
        self._last_tau = np.zeros(ARM)
        self.home = m.key_qpos[0, :23].copy()
        self.home.flags.writeable = False
        self._target = self.home.copy()

        mj.mj_resetDataKeyframe(m, d, 0)
        x, y, yaw = self.pose
        d.qpos[self._pq:self._pq+3] = [x, y, S.TABLE_TOP + S.PEN_RADIUS + .0005]
        d.qpos[self._pq+3:self._pq+7] = S.pen_quat([math.cos(yaw), math.sin(yaw), 0])
        mj.mj_forward(m, d)
        # Let the marker settle from a 0.5 mm gap without editing its state.
        for _ in range(100):
            self._integrate()
        if d.warning.number.any() or not np.isfinite(d.qpos).all():
            raise RuntimeError("Physics failure while settling")
        d.time = 0.
        mj.mj_forward(m, d)
        self.tick = self._held = 0
        self.active = self.lifted = self.held = self._closed = False
        self.failed = ""
        self.ink_points = []
        self.quality = Quality(self)
        self._camera = self._sample_camera()
        self._pending = None
        self.preview = None
        try:
            from preview import Preview
            self.preview = Preview(self, record=record)
        except Exception:
            if record:
                raise

    def _integrate(self):
        # Feed-forward and feedback share one position servo and torque budget.
        # Nothing applies forces directly to the joints or to the free marker.
        m, d = self.model, self.data
        cmd = self._target + self._compensation * d.qfrc_bias[:23] / self._kp
        np.clip(cmd, *self._limits, out=d.ctrl)
        # Limit Panda motor torque slew to 1000 Nm/s, including bias compensation.
        delta = 1000 * m.opt.timestep
        m.actuator_forcerange[:ARM, 0] = np.maximum(-self.max_torque[:ARM], self._last_tau - delta)
        m.actuator_forcerange[:ARM, 1] = np.minimum(self.max_torque[:ARM], self._last_tau + delta)
        mj.mj_step(m, d)
        self._last_tau[:] = d.qfrc_actuator[:ARM]

    def _visible(self, point):
        """Line of sight from any fixed camera to a pen landmark."""
        m, d = self.model, self.data
        for i, origin in enumerate(d.cam_xpos):
            ray = point - origin
            x, y, z = d.cam_xmat[i].reshape(3, 3).T @ ray
            if -z * math.tan(math.radians(m.cam_fovy[i] / 2)) < max(abs(x), abs(y)):
                continue
            distance = np.linalg.norm(ray)
            hit = mj.mj_ray(m, d, origin, ray / distance, VISIBLE, True, self._body, None)
            if hit < 0 or hit >= distance:
                return True
        return False

    def _sample_camera(self):
        # A visibility-gated noisy pose proxy, not a rendered image estimator.
        # Ignore the pen's own geometry when testing its two axial landmarks.
        d = self.data
        pos = d.xpos[self._body]
        axis = d.xmat[self._body].reshape(3, 3)[:, 2]
        if not (self._visible(pos - .06 * axis) and self._visible(pos + .06 * axis)):
            return None
        direction = axis + self._vision.uniform(-.01, .01, 3)
        position = pos + self._vision.uniform(-.001, .001, 3)
        return self.tick, np.r_[position, direction / np.linalg.norm(direction)]

    def observe(self):
        """Read the current encoders and latest delivered frame. No privileged forces."""
        d = self.data
        stamp, pen = self._camera if self._camera is not None else (None, None)
        return dict(tick=self.tick, q=d.qpos[self._q].tolist(), dq=d.qvel[self._v].tolist(),
                    pen_tick=stamp, pen=None if pen is None else pen.tolist())

    @property
    def tip_height(self):
        """Signed metres above the sheet, from the latest integrated free joint."""
        pen = self.data.qpos[self._pq:self._pq+7]
        offset = np.empty(3)
        mj.mju_rotVecQuat(offset, self.model.site_pos[self._tip], pen[3:])
        return float(pen[2] + offset[2] - S.PAPER_TOP)

    def _advance_reference(self, goal):
        """Discrete trapezoidal profile with bounded acceleration, including reversals."""
        dt = self.model.opt.timestep
        dv = self._max_change
        error = goal - self._target
        # Brake to rest in n steps. The distances form an arithmetic series
        # dt * (n * speed - dv * n * (n - 1) / 2). Invert for the next speed.
        distance = np.abs(error) / dt
        n = np.maximum(1, np.ceil((np.sqrt(1 + 8 * distance / dv) - 1) / 2))
        speed = distance / n + dv * (n - 1) / 2
        desired = np.sign(error) * np.minimum(speed, self.max_vel)
        self._ref_vel += np.clip(desired - self._ref_vel, -dv, dv)
        self._target += dt * self._ref_vel
        np.clip(self._target, *self._limits, out=self._target)

    def step(self, action):
        """Track 23 absolute joint angles (rad) for one 10 ms control period."""
        if self.failed or self._closed or self.tick >= MAX_TICKS:
            raise RuntimeError("Episode has ended")
        a = np.asarray(action)
        if a.shape != (23,) or a.dtype.kind not in "iuf" or not np.isfinite(a).all():
            raise ValueError("Expected 23 finite target joint angles in radians")
        lo, hi = self._limits
        if (a < lo).any() or (a > hi).any():
            raise ValueError("Joint position command outside model limits (rad)")
        self.active = self.active or not np.array_equal(a, self.home)
        m, d = self.model, self.data
        for _ in range(SUBSTEPS):
            self._advance_reference(a)
            self._integrate()
            if d.warning.number.any() or not np.isfinite(d.qpos).all():
                self.failed = "Physics warning or nonfinite state"
                break
            if d.qpos[self._pq + 2] < S.TABLE_TOP - .1:
                self.failed = "Pen fell from the table"
                break
            if ((d.qpos[:23] < self._limits[0] - .05).any()
                    or (d.qpos[:23] > self._limits[1] + .05).any()):
                self.failed = "Joint travel exceeded"
                break
            speed = np.abs(d.qvel[:23]) / self.max_vel
            self._overspeed = np.where(speed > 1.1, self._overspeed + 1, 0)
            if (speed > 1.5).any() or (self._overspeed >= 20).any():
                self.failed = "Joint overspeed"
                break
            self.quality.update(self)
            if self.failed:
                break
        self.tick += 1
        if self.tick % CAMERA_PERIOD == 0:
            # mj_step leaves derived transforms at the pre-integration pose.
            mj.mj_forward(m, d)
            self._pending = self._sample_camera()
        elif self.tick % CAMERA_PERIOD == CAMERA_DELAY and self.tick >= CAMERA_PERIOD:
            self._camera = self._pending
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
