"""SafePBDS arm/hand assembly with a free marker and a DexWriting work surface."""
from pathlib import Path

import mujoco as mj
import numpy as np

from . import gen_pen as P

HAND_XML = Path(__file__).resolve().parents[1] / "robot" / "panda_allegro_pbds.xml"
PEN_RADIUS, PEN_LEN, PEN_HALF = P.BODY_R, P.PEN_LEN, P.PEN_HALF
ARM_JOINTS = [f"robot-joint{i}" for i in range(1, 8)]
HAND_JOINTS = [f"robot-{name}j{i}" for name in ("ff", "mf", "rf", "th") for i in range(4)]
ALL_JOINTS = ARM_JOINTS + HAND_JOINTS
MAX_VEL = np.array([2.175] * 4 + [2.61] * 3 + [9.52] * 16)
MAX_ACC = np.array([15., 7.5, 10., 12.5, 15., 20., 20.] + [100.] * 16)
MAX_TORQUE = np.array([87.] * 4 + [12.] * 3 + [.7] * 16)
ARM_DAMPING = np.array([75., 85., 65., 58., 18., 16., 16.])
CAMERAS = ((-.433, -.125, .17), (.693, -.125, .17), (.693, -.125, .70))

# ink width [mm] as a function of the tool-paper normal force [N]
TOOLS = {
    "pen":   dict(ink_w0=1.00, ink_k=0.50, ink_max=3.00, ink_rgb=(20, 20, 90)),
}


def ink_width_mm(tool, force):
    t = TOOLS[tool]
    return float(np.clip(t["ink_w0"] + t["ink_k"] * force, 0.8, t["ink_max"]))


def ink_speed_factor(speed):
    """How much ink a unit of paper gets at this tip speed, relative to INK_V_REF.

    The tool feeds ink at a rate set by the contact, not by the distance travelled, so
    the same stroke drawn twice as fast is laid over twice the paper: deposition per unit
    length goes as (v_ref / v) ** INK_V_P. Clipped so a stall does not blot and a sprint
    does not vanish."""
    v = max(float(speed), 1e-4)
    return float(np.clip((INK_V_REF / v) ** INK_V_P, *INK_V_CLIP))


def ink_deposit(tool, force, speed):
    """(width [mm], darkness [0..1]) of the mark this tool leaves.

    Both depend on how hard and how fast the tip is moving: force widens the footprint
    (ink_k) and darkens it on the task map's force scale, speed thins and lightens it through
    ink_speed_factor. Width is the weaker of the two speed effects (INK_V_W), which is
    what a ballpoint does - it goes pale long before it goes thin."""
    s = ink_speed_factor(speed)
    w = ink_width_mm(tool, force) * (1.0 - INK_V_W + INK_V_W * s)
    # HL Lab uses only width for the binary ink mask.
    dark = np.clip(force / FORCE_MAX, 0.02, 1.0) * s
    return float(w), float(np.clip(dark, 0.01, 1.0))


FORCE_MAX = 4.0  # N
INK_V_REF = 0.05  # m/s
INK_V_P = 0.5                           # deposition per unit length ~ (INK_V_REF / v) ** INK_V_P
INK_V_CLIP = (0.45, 1.25)               # bounds on that factor: no blot when stalled, no invisible sprint
INK_V_W = 0.15                          # how much of the speed factor reaches the WIDTH (darkness takes all)
PAPER_CENTER = np.array([0.0, 0.20, 0.0])
PAPER_HALF = np.array([0.20, 0.15, 0.005])      # 40 x 30 cm sheet
PAPER_TOP = PAPER_CENTER[2] + PAPER_HALF[2]
# The sheet rests on a rectangular table, and the tool starts lying on that table
# beside it for the pick-up task. The table collides with the fingers as well as
# the tool (contype 4 / conaffinity 3) - you cannot reach through it for the pen.
TABLE_TOP = PAPER_CENTER[2] - PAPER_HALF[2]        # sheet bottom == table top
TABLE_HALF = np.array([0.42, 0.30, 0.18])
TABLE_CENTER = np.array([PAPER_CENTER[0], PAPER_CENTER[1], TABLE_TOP - TABLE_HALF[2]])
TOOL_REST_X = (0.26, 0.34)                          # beside the sheet, on the table
TOOL_REST_Y = (0.10, 0.30)
INK_RES = 512                                   # paper texture (square, covers the sheet)


def pen_quat(shaft_dir):
    """Quaternion taking the pen's local z axis to shaft_dir (tip -> back)."""
    quat = np.zeros(4)
    u = np.asarray(shaft_dir, dtype=float)
    mj.mju_quatZ2Vec(quat, u / np.linalg.norm(u))
    return quat


def _add_pen(spec, pen):
    """Contiguous cylinders and conical ferrule. Visible surfaces also collide."""
    spec.add_material(name="pen_blue", rgba=[.10, .14, .45, 1], specular=.6)
    spec.add_material(name="pen_rubber", rgba=[.1, .1, .1, 1])
    spec.add_material(name="pen_metal", rgba=[.68, .68, .72, 1], specular=.8)
    common = dict(contype=2, conaffinity=3, group=1, condim=3, friction=[.5, 0, 0],
                  density=750., solref=[.005, 1])
    for name, material, lo, hi in (("pen_geom", "pen_blue", P.GRIP_Z, P.CAP_Z),
                                   ("pen_grip_geom", "pen_rubber", P.CONE_Z, P.GRIP_Z)):
        pen.add_geom(name=name, type=mj.mjtGeom.mjGEOM_CYLINDER, material=material,
                     pos=[0, 0, (lo+hi)/2], size=[PEN_RADIUS, (hi-lo)/2, 0], **common)
    neck = P.TIP_Z + .004
    vertices = [[r*np.cos(t), r*np.sin(t), z]
                for r, z in ((P.TIP_R, neck), (PEN_RADIUS, P.CONE_Z))
                for t in np.arange(24) * (np.pi/12)]
    spec.add_mesh(name="ferrule", uservert=np.ravel(vertices).tolist())
    pen.add_geom(name="pen_cone_geom", type=mj.mjtGeom.mjGEOM_MESH,
                 meshname="ferrule", material="pen_metal", **common)
    pen.add_geom(name="pen_nib", type=mj.mjtGeom.mjGEOM_CAPSULE,
                 fromto=[0, 0, P.TIP_Z+P.TIP_R, 0, 0, neck], size=[P.TIP_R, 0, 0],
                 material="pen_metal", **common)
    pen.add_site(name="pen_tip", pos=[0, 0, P.TIP_Z], size=[.0006, 0, 0], group=4)


def _workbench(spec, table_mu, paper_mu):
    tex = spec.add_texture(name="ink_tex", type=mj.mjtTexture.mjTEXTURE_2D,
                           width=INK_RES, height=INK_RES, nchannel=3)
    tex.data = bytes([255]) * (INK_RES * INK_RES * 3)
    mat = spec.add_material(name="paper_mat", specular=0., shininess=0.)
    mat.textures[mj.mjtTextureRole.mjTEXROLE_RGB] = "ink_tex"
    spec.add_material(name="table_mat", rgba=[.55, .47, .40, 1], specular=.15)
    for name, center, half, mat, mu in (
        ("table", TABLE_CENTER, TABLE_HALF, "table_mat", table_mu),
        ("paper", PAPER_CENTER, PAPER_HALF, "paper_mat", paper_mu),
        ("mount", [0, -.25, TABLE_CENTER[2]], [.12, .12, TABLE_HALF[2]], "dark_grey", .6),
    ):
        spec.worldbody.add_geom(
            name=name, type=mj.mjtGeom.mjGEOM_BOX, pos=center, size=half, material=mat,
            contype=4, conaffinity=3, priority=2, condim=6 if name == "table" else 3,
            # 0.1 mm rolling resistance on the table only, never on a fingertip.
            friction=[mu, 0, .0001 if name == "table" else 0], solref=[.005, 1])
    for i, origin in enumerate(CAMERAS):
        forward = np.array([.13, .20, .035]) - origin
        forward /= np.linalg.norm(forward)
        right = np.cross(forward, [0., 1., 0.])
        right /= np.linalg.norm(right)
        spec.worldbody.add_camera(name=f"sensor{i}", pos=origin,
                                  xyaxes=np.r_[right, np.cross(right, forward)], fovy=65)


def build_model(grip=None, tool="pen", *, mass=.025, hand_mu=1., table_mu=.6, paper_mu=.4):
    """Normal gravity, no slip correction, no free wrist, no pen actuator."""
    if grip is not None or tool != "pen":
        raise ValueError("This scene only supports a free pen")
    spec = mj.MjSpec.from_file(str(HAND_XML))
    base = spec.body("robot-link0")
    base.pos = [0, -.25, TABLE_TOP]
    base.quat = [2**-.5, 0, 0, 2**-.5]
    spec.option.timestep = .002
    spec.option.noslip_iterations = 0
    spec.option.gravity = [0, 0, -9.81]
    # Replace the planning model's priority 100 / mu=10, including thumbtip.
    # Work surfaces have higher priority so their individual material wins.
    for g in spec.geoms:
        if g.name.endswith("-fingertip-center-collision"):
            g.contype = g.conaffinity = 0
            g.group = 3
        if g.contype or g.conaffinity:
            g.priority = 1
            g.condim = 3
            g.friction = [hand_mu, 0, 0]
    _workbench(spec, table_mu, paper_mu)
    center = [.30, .20, TABLE_TOP+PEN_RADIUS+.0005]
    quat = pen_quat([0, 1, 0])
    pen = spec.worldbody.add_body(name="pen", pos=center, quat=quat)
    pen.add_freejoint()
    _add_pen(spec, pen)
    for k in spec.keys:
        k.qpos = np.r_[k.qpos, center, quat]
    m = spec.compile()
    if [m.joint(i).name for i in range(23)] != ALL_JOINTS or not np.array_equal(
            m.actuator_trnid[:, 0], np.arange(23)):
        raise ValueError("Unexpected arm/hand joint or actuator order")
    m.vis.global_.offwidth, m.vis.global_.offheight = 768, 576
    # Retain the planning margin, within the published Allegro V4 travel.
    m.jnt_range[:23] += [.1, -.1]
    m.actuator_ctrlrange[:] = m.jnt_range[:23]
    m.actuator_ctrllimited[:] = True
    m.actuator_biasprm[:7, 2] = -ARM_DAMPING
    m.jnt_actfrclimited[:23] = True
    m.jnt_actfrcrange[:23] = np.column_stack((-MAX_TORQUE, MAX_TORQUE))
    m.actuator_forcelimited[:] = True
    m.actuator_forcerange[:] = m.jnt_actfrcrange[:23]
    bid = m.body("pen").id
    m.body_inertia[bid] *= mass / m.body_mass[bid]
    m.body_mass[bid] = mass
    mj.mj_setConst(m, mj.MjData(m))
    return m
