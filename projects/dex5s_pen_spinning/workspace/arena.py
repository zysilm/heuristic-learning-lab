"""NumPy / CPU port. No reward or reference actions. One independent RNG per drop."""
from contextlib import contextmanager
from pathlib import Path
import mujoco as mj
import numpy as np

PLANT = Path(__file__).resolve().parent / "plant"


def shaft(q):
    w, x, y, z = np.moveaxis(q[..., 25:29], -1, 0)
    return np.stack((1-2*(y*y+z*z), 2*(x*y+w*z), 2*(x*z-w*y)), -1)


def release(rng):
    p = rng.uniform([-.115, -.015, .35], [-.085, .015, .65])
    yaw, pitch = rng.uniform([-180., -10.], [180., 10.])
    a, b = np.deg2rad([yaw, -pitch]) * .5
    u, v, x, z = np.cos(a), np.sin(a), np.cos(b), np.sin(b)
    return np.r_[np.zeros(22), p, u*x, -v*z, u*z, v*x]


def camera(d, palm, rng):
    def wobble(limit):
        axis = rng.normal(size=3)
        quat, mat = np.empty(4), np.empty(9)
        mj.mju_axisAngle2Quat(quat, axis/np.linalg.norm(axis), rng.uniform(-limit,limit))
        mj.mju_quat2Mat(mat,quat)
        return mat.reshape(3,3)

    R = d.xmat[palm].reshape(3,3)
    offset = rng.uniform(-.008,.008,3)
    bias = wobble(.05)
    p = (d.qpos[22:25]-d.xpos[palm]) @ R + offset + rng.uniform(-.002,.002,3)
    n = wobble(.015) @ bias @ (shaft(d.qpos) @ R)
    return np.r_[.25*np.tanh(4*p), n]


class World:
    def __init__(self,n,plant,iterations,seed):
        if n < 1:
            raise ValueError("n must be positive")
        self.n, self.samples = n, 0
        self.rng = np.random.default_rng(seed)
        m = self.cpu = self.model = mj.MjModel.from_binary_path(str(plant/'scene.mjb'))
        if iterations is not None:
            m.opt.iterations = iterations
        self.palm, = [i for i in range(m.nbody) if m.body(i).name.endswith('right_palm_link')]
        self.data = [mj.MjData(m) for _ in range(n)]
        self.low,self.high = m.jnt_range[:22].T.copy()
        self.q,self.v = np.empty((n,29)),np.empty((n,28))
        self.flags = np.zeros(n,dtype=bool)
        with np.load(plant/'friction.npz') as f:
            self.static,self.base,self.speed = f['static'],f['kinetic'],f['speed'].item()
        self.span = self.static - self.base
        self.reset(seed=seed)

    def reset(self,q=None,*,seed=None):
        """seed sets consecutive drop IDs. Without seed, draw new IDs."""
        if q is not None:
            q = np.asarray(q,float).copy()
            if q.shape != self.q.shape or not np.isfinite(q).all():
                raise ValueError("expected finite (n,29) positions")
        self.seeds = (self.rng.integers(0,2**62,size=self.n) if seed is None
                      else np.arange(self.n)+seed)
        self.flags.fill(False)
        self.v.fill(0)
        obs = []
        for i,d in enumerate(self.data):
            rng = np.random.default_rng(int(self.seeds[i]))
            mj.mj_resetData(self.cpu,d)
            self.cpu.dof_frictionloss[:22] = self.static
            initial = release(rng)
            d.qpos[:] = initial if q is None else q[i]
            d.qvel[:] = 0
            d.ctrl[:] = 0
            mj.mj_forward(self.cpu,d)
            self.q[i] = d.qpos
            obs.append(camera(d,self.palm,rng))
        self.eye = np.asarray(obs,np.float32)
        return self.eye.copy()

    def step(self,target,*,record=None):
        """Run 20 ms. Optional record(i,d) receives each 5 ms post-step state."""
        target = np.asarray(target,float)
        if target.shape != (self.n,22) or not np.isfinite(target).all():
            raise ValueError("expected finite (n,22) target angles")
        m = self.cpu
        for i,d in enumerate(self.data):
            d.ctrl[::2] = target[i]
            for _ in range(4):
                m.dof_frictionloss[:22] = self.base + self.span*np.exp(-((d.qvel[:22]/self.speed)**2))
                mj.mj_step(m,d)
                if d.warning.number.any():
                    self.flags[i] = True
                if record is not None:
                    record(i,d)
            self.q[i],self.v[i] = d.qpos,d.qvel
        self.samples += self.n
        return self.q


@contextmanager
def world(n,plant=PLANT,iterations=None,*,seed=None):
    yield World(n,Path(plant),iterations,seed)


# Only instrument the local development copy. The evaluator uses the original module.
_preview = Path(__file__).resolve().parent / ".hl-preview"
if _preview.is_dir():
    try:
        from _observer import Observer as _Observer
        mj = _Observer(mj, _preview)
    except ImportError:
        pass
