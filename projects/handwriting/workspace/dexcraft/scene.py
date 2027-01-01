# Adapted from DexWriting (Apache-2.0) for HL Lab. Only the free ballpoint pen scene is included.
import json
import os

import mujoco
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
HAND_XML = os.path.join(os.path.dirname(HERE), "dex_hand", "dex_hand_ur5e.xml")
HAND_JSON = os.path.join(os.path.dirname(HERE), "dex_hand", "dex_hand.json")
from . import gen_pen as P       # pen dimensions + visual meshes (assets/pen_*.stl)

PEN_RADIUS = P.GRIP_R            # where the fingers hold it (rubber grip)
PEN_LEN = P.PEN_LEN
PEN_HALF = P.PEN_HALF
PEN_DENSITY = 1100.0             # ~8.5 g pen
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
FINGERS = ["thumb", "index", "middle", "ring", "pinky"]
PAPER_FRICTION = [0.4, 0.005, 0.0001]   # pen-on-paper sliding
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

# friction = [slide, torsion, roll]. Torsion and roll are LENGTHS in MuJoCo: the
# torque a contact can carry is friction[i] * normal_force, so they encode the size
# of the contact patch the point contact stands for. Physically, torsional friction
# over a Hertzian patch of radius a is mu*(3*pi/16)*a, and the rolling-resistance arm
# is a small fraction of a. From the measured penetrations (pad 1.45 mm on a 2.63 mm
# sphere -> a = 2.8 mm; capsule 1.09 mm on 4.51 mm -> a = 3.1 mm) that gives ~0.002.
# Values an order of magnitude larger would hold the grip up partly by a torsional
# stiction that a real 3 mm contact patch cannot provide.
CONTACT = dict(condim=6, friction=[1.2, 0.0022, 0.00063], solref=[0.005, 1])
PAD_CONTACT = dict(condim=6, friction=[1.2, 0.0020, 0.00055], solref=[0.009, 1])
GRASP_FINGERS = ["thumb", "index", "middle"]

with open(HAND_JSON, encoding="utf-8") as file:
    HAND_SPEC = json.load(file)
HAND_JOINTS = [j["name"] for j in HAND_SPEC["joints"] if j["group"] == "hand"]
WRIST_JOINTS = [j["name"] for j in HAND_SPEC["joints"] if j["group"] == "wrist"]
ARM_JOINTS = [j["name"] for j in HAND_SPEC["joints"] if j["group"] == "arm"]
ALL_JOINTS = ARM_JOINTS + WRIST_JOINTS + HAND_JOINTS          # = actuator order
ACTUATOR_OF = {j["name"]: j["actuator"] for j in HAND_SPEC["joints"]}
JOINT_RANGE = {j["name"]: (np.deg2rad(j["range_deg"]) if "range_deg" in j else np.array(j["range"]))
               for j in HAND_SPEC["joints"]}
MAX_VEL = {j["name"]: j["max_vel"] for j in HAND_SPEC["joints"]}
ARM_HOME = np.array([j["home"] for j in HAND_SPEC["joints"] if j["group"] == "arm"])
ARM_BASE_XML = np.array([0.0, -0.42, -0.05])
ARM_BASE_POS = ARM_BASE_XML + np.array([0.0, -0.40, 0.0])


def pen_quat(shaft_dir):
    """Quaternion taking the pen's local z axis to shaft_dir (tip -> back)."""
    u = np.asarray(shaft_dir, float)
    u = u / np.linalg.norm(u)
    a = np.array([0.0, 0.0, 1.0])
    v = np.cross(a, u)
    s = np.linalg.norm(v)
    q = np.zeros(4)
    mujoco.mju_axisAngle2Quat(q, v / max(s, 1e-9), np.arctan2(s, a @ u))
    return q



def build_model(grip=None, pen_density=PEN_DENSITY, pad_solref=None, tool="pen"):
    """Build the unassisted table scene using the original DexWriting collision model."""
    if grip is not None or tool != "pen":
        raise ValueError("This scene only supports a free pen")
    spec = mujoco.MjSpec.from_file(HAND_XML)
    spec.body("base").pos = ARM_BASE_POS.tolist()
    spec.option.noslip_iterations = 5        # kills static-friction creep of the held pen
    spec.option.cone = mujoco.mjtCone.mjCONE_ELLIPTIC
    # soft fingertip pads on the grasp-finger capsules, regular contact elsewhere
    for g in spec.geoms:
        if (g.name.endswith("_geom") or "_pad" in g.name) and any(g.name.startswith(f) for f in GRASP_FINGERS):
            g.condim = PAD_CONTACT["condim"]
            g.friction[:] = PAD_CONTACT["friction"]
            g.solref[:2] = pad_solref or PAD_CONTACT["solref"]
        elif g.name.endswith("_geom"):
            g.condim = CONTACT["condim"]
            g.friction[:] = CONTACT["friction"]
            g.solref[:2] = CONTACT["solref"]
    # paper: a white box with a paintable texture on top, pen-only collision
    tex = spec.add_texture(name="ink_tex", type=mujoco.mjtTexture.mjTEXTURE_2D,
                           width=INK_RES, height=INK_RES, nchannel=3)
    tex.data = np.full(INK_RES * INK_RES * 3, 255, dtype=np.uint8).tobytes()
    mat = spec.add_material(name="paper_mat", specular=0.0, shininess=0.0, reflectance=0.0)
    spec.add_material(name="pen_blue", rgba=[0.10, 0.14, 0.45, 1], specular=0.6, shininess=0.7)
    spec.add_material(name="pen_rubber", rgba=[0.08, 0.08, 0.08, 1], specular=0.1, shininess=0.1)
    spec.add_material(name="pen_metal", rgba=[0.80, 0.80, 0.82, 1], specular=0.9, shininess=0.9)
    spec.add_material(name="bamboo", rgba=[0.72, 0.55, 0.32, 1], specular=0.3, shininess=0.3)
    spec.add_material(name="hair", rgba=[0.08, 0.07, 0.06, 1], specular=0.1, shininess=0.1)
    mat.textures[mujoco.mjtTextureRole.mjTEXROLE_RGB] = "ink_tex"
    paper = spec.worldbody.add_geom(
        name="paper", type=mujoco.mjtGeom.mjGEOM_BOX, pos=PAPER_CENTER.tolist(),
        size=PAPER_HALF.tolist(), material="paper_mat", contype=4, conaffinity=2,
        priority=1, condim=3, friction=PAPER_FRICTION, solref=[0.005, 1])   # priority: paper sets mu
    spec.add_material(name="table_mat", rgba=[0.55, 0.47, 0.40, 1], specular=0.15, shininess=0.2)
    spec.worldbody.add_geom(
        name="table", type=mujoco.mjtGeom.mjGEOM_BOX, pos=TABLE_CENTER.tolist(),
        size=TABLE_HALF.tolist(), material="table_mat", contype=4, conaffinity=3,
        condim=3, friction=[0.6, 0.005, 0.0001], solref=[0.005, 1])
    spec.worldbody.add_geom(
        name="paper_frame", type=mujoco.mjtGeom.mjGEOM_BOX,
        pos=(PAPER_CENTER - [0, 0, 0.0015]).tolist(), size=(PAPER_HALF + [0.01, 0.01, -0.001]).tolist(),
        rgba=[0.55, 0.55, 0.6, 1], contype=0, conaffinity=0)
    center = np.array([np.mean(TOOL_REST_X), np.mean(TOOL_REST_Y), TABLE_TOP + PEN_RADIUS])
    quat = pen_quat([0, 1, 0])
    pen = spec.worldbody.add_body(name="pen", pos=center.tolist(), quat=quat.tolist())
    pen.add_freejoint()
    _add_pen(spec, pen, pen_density)
    # cameras for the vision track (fixed rig cameras + a wrist camera on the forearm cuff)
    spec.worldbody.add_camera(name="top", pos=[0.0, 0.20, 0.75], xyaxes=[1, 0, 0, 0, 1, 0], fovy=45)
    spec.worldbody.add_camera(name="side", pos=[0.55, 0.20, 0.30], xyaxes=[0, 1, 0, -0.45, 0, 0.9], fovy=45)
    spec.worldbody.add_camera(name="front", pos=[0.0, 0.75, 0.35], xyaxes=[-1, 0, 0, 0, -0.5, 0.85], fovy=45)
    # wrist camera: on the back of the hand (hand_base frame: +y distal, +z dorsal),
    # offset to the thumb side so the pen tip is not hidden by the hand; aimed at the tip region
    cam_pos = np.array([-0.075, -0.03, 0.075])
    look = np.array([-0.01, 0.17, -0.07]) - cam_pos
    z_cam = -look / np.linalg.norm(look)
    x_cam = np.cross(np.array([0, 0, 1.0]), z_cam)
    x_cam /= np.linalg.norm(x_cam)
    y_cam = np.cross(z_cam, x_cam)
    spec.body("hand_base").add_camera(name="wrist", pos=cam_pos.tolist(),
                                      xyaxes=np.concatenate([x_cam, y_cam]).tolist(), fovy=75)
    # same-finger mcp-dip never truly collide
    for f in GRASP_FINGERS:
        spec.add_exclude(bodyname1=f"{f}_mcp", bodyname2=f"{f}_dip")
    # extend the arm's home keyframe with the pen's free joint (pos, quat)
    for k in spec.keys:
        k.qpos = np.concatenate([np.asarray(k.qpos), center, quat]).tolist()
    return spec.compile()


def _add_pen(spec, pen, pen_density):
    # collision: body + rubber grip capsules (fingers hold these), cone, ball tip
    pen.add_geom(name="pen_geom", type=mujoco.mjtGeom.mjGEOM_CAPSULE,
                 fromto=[0, 0, P.GRIP_Z, 0, 0, P.CAP_Z], size=[P.BODY_R, 0, 0],
                 density=pen_density, contype=2, conaffinity=3,
                 rgba=[0.12, 0.12, 0.55, 0.3], group=3, condim=6, friction=[1.5, 0.05, 0.002],
                 solref=[0.005, 1])
    pen.add_geom(name="pen_grip_geom", type=mujoco.mjtGeom.mjGEOM_CAPSULE,
                 fromto=[0, 0, P.CONE_Z + 0.003, 0, 0, P.GRIP_Z - 0.003], size=[P.GRIP_R, 0, 0],
                 density=pen_density, contype=2, conaffinity=3,
                 rgba=[0.1, 0.1, 0.1, 0.3], group=3, condim=6, friction=[1.8, 0.08, 0.003],
                 solref=[0.005, 1])
    pen.add_geom(name="pen_cone_geom", type=mujoco.mjtGeom.mjGEOM_CAPSULE,
                 fromto=[0, 0, P.TIP_Z + 0.005, 0, 0, P.CONE_Z - 0.002], size=[0.0022, 0, 0],
                 density=pen_density, contype=2, conaffinity=2,
                 rgba=[0.7, 0.7, 0.7, 0.3], group=3, condim=3, friction=[0.4, 0.005, 0.0001],
                 solref=[0.005, 1])
    pen.add_geom(name="pen_nib", type=mujoco.mjtGeom.mjGEOM_CAPSULE,
                 fromto=[0, 0, P.TIP_Z + P.TIP_R, 0, 0, P.TIP_Z + 0.004], size=[P.TIP_R, 0, 0],
                 density=pen_density, contype=2, conaffinity=2,
                 rgba=[0.05, 0.05, 0.05, 1], group=3, condim=3, friction=[0.4, 0.005, 0.0001],
                 solref=[0.005, 1])
    pen.add_site(name="pen_tip", pos=[0, 0, P.TIP_Z], size=[0.0015, 0, 0])   # ball tip
    # visual: revolved meshes + clip
    for name, mat in (("pen_body", "pen_blue"), ("pen_grip", "pen_rubber"), ("pen_cone", "pen_metal")):
        spec.add_mesh(name=name, file=os.path.join(P.ASSETS, name + ".stl"))
        pen.add_geom(name=name + "_vis", type=mujoco.mjtGeom.mjGEOM_MESH, meshname=name,
                     material=mat, contype=0, conaffinity=0, density=0, group=1)
    pen.add_geom(name="pen_clip_vis", type=mujoco.mjtGeom.mjGEOM_BOX,
                 pos=[P.BODY_R + 0.0012, 0, P.CAP_Z - 0.022], size=[0.0008, 0.0025, 0.022],
                 material="pen_metal", contype=0, conaffinity=0, density=0, group=1)


def names(model, objtype):
    n = {mujoco.mjtObj.mjOBJ_JOINT: model.njnt, mujoco.mjtObj.mjOBJ_ACTUATOR: model.nu,
         mujoco.mjtObj.mjOBJ_GEOM: model.ngeom, mujoco.mjtObj.mjOBJ_BODY: model.nbody}[objtype]
    return [mujoco.mj_id2name(model, objtype, i) for i in range(n)]


def fingertip_geoms(model, finger):
    """Every collision geom on `finger`'s distal phalanx.

    With soft pads the tip is a thin core capsule plus a grid of pad spheres, and
    the pads are what actually touch the tool, so anything that counts fingertip
    contact has to look at the whole body, not just `<finger>_dip_geom`."""
    bid = mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_BODY, f"{finger}_dip")
    return {g for g in range(model.ngeom) if model.geom_bodyid[g] == bid}


def arm_dofs(model):
    jn = names(model, mujoco.mjtObj.mjOBJ_JOINT)
    return np.array([model.jnt_dofadr[jn.index(j)] for j in ARM_JOINTS])


def compensate_arm_gravity(model, data, dofs):
    """Real arms run gravity compensation in their joint controllers; emulate
    it so the position servos see no gravity load (call before each mj_step)."""
    data.qfrc_applied[dofs] = data.qfrc_bias[dofs]


def reset_home(model, data):
    """Keyframe 'home': arm above the sheet, hand open; everything else zero."""
    mujoco.mj_resetDataKeyframe(model, data, 0)
    mujoco.mj_forward(model, data)


def pen_joint(model):
    jid = int(np.where(model.jnt_type == mujoco.mjtJoint.mjJNT_FREE)[0][0])
    return model.jnt_qposadr[jid], model.jnt_dofadr[jid]
