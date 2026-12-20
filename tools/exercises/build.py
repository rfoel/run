"""
Animate the Mixamo Y Bot through each no-equipment exercise and export one
GLB with every exercise as a looping animation, for the 3D viewer.

  /Applications/Blender.app/Contents/MacOS/Blender -b --python tools/exercises/build.py -- \
      [--only squat,push_up] [--render /tmp/ex-previews] [--thumbs]

--thumbs also renders a small square still per exercise
(packages/web/public/exercises/<key>.png), the thumbnail shown next to each
step in the plan; tapping it opens the 3D viewer.

The model (tools/exercises/ybot.fbx, downloaded from mixamo.com: Y Bot, FBX
Binary, T-pose) stays out of git: Mixamo's license allows shipping it inside
the app, not redistributing the file.

Each exercise is a function of t in [0, 1) returning a Pose: where the hips
go and how they turn, which hands/feet are pinned (IK) and where, and FK
rotations for everything else. Rotations are given in "character space": the
rest T-pose's axes (Z up, the model facing -Y, its left hand at +X). Every
frame is solved with the IK constraints on, then baked to plain FK keys so the
GLB carries ordinary bone rotations.
"""

import math
import os
import sys
from dataclasses import dataclass, field

import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
MODEL = os.path.join(HERE, "ybot.fbx")
OUT = os.path.join(ROOT, "packages", "web", "public", "exercises", "ybot.glb")
FPS = 30

argv = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
ONLY = None
RENDER = None
RENDER_THUMBS = "--thumbs" in argv
THUMB_DIR = None  # --thumb-dir: write thumbnails elsewhere (to compare moments)
THUMB_AT_ALL = None  # --thumb-at 0.25: same moment for every exercise
THUMB_PX = 320
# Which moment of the loop shows the move best (default: halfway, the bottom
# of a squat or the top of a bridge).
THUMB_AT = {
    "cat_cow": 0.25, "lunge": 0.25, "plank": 0.0,
    "jump_squat": 0.25, "side_lunge": 0.25, "curtsy_lunge": 0.25,
    "hip_flexor_stretch": 0.2, "hamstring_stretch": 0.25, "high_knees": 0.25,
    "walking_lunge": 0.2, "calf_raise": 0.2, "jump_lunge": 0.1,
    "calf_stretch": 0.2, "skater": 0.2,
}
for i, a in enumerate(argv):
    if a == "--only":
        ONLY = set(argv[i + 1].split(","))
    if a == "--thumb-dir":
        THUMB_DIR = argv[i + 1]
    if a == "--thumb-at":
        THUMB_AT_ALL = float(argv[i + 1])
    if a == "--render":
        RENDER = argv[i + 1]

# --- math helpers -------------------------------------------------------------

X = Vector((1, 0, 0))
Y = Vector((0, 1, 0))
Z = Vector((0, 0, 1))


def rot(axis: Vector, deg: float) -> Quaternion:
    return Quaternion(axis, math.radians(deg))


def chain(*qs: Quaternion) -> Quaternion:
    """Apply left to right: chain(a, b) turns by a, then by b."""
    out = Quaternion()
    for q in qs:
        out = q @ out
    return out


def smooth(t: float) -> float:
    """0 → 1 → 0 over one loop, easing at both ends."""
    return 0.5 - 0.5 * math.cos(2 * math.pi * t)


def ease(t: float) -> float:
    """0 → 1 with ease in/out, for t in [0, 1]."""
    t = min(max(t, 0.0), 1.0)
    return 0.5 - 0.5 * math.cos(math.pi * t)


def lerp(a, b, k):
    return a + (b - a) * k


def slerp(a: Quaternion, b: Quaternion, k: float) -> Quaternion:
    """Shortest-path blend between two rotations."""
    if a.dot(b) < 0:
        b = -b
    return a.slerp(b, k)


# --- pose description ---------------------------------------------------------


@dataclass
class Pin:
    """An IK target for a hand (wrist) or foot (ankle), in world metres."""

    pos: Vector
    # Extra turn of the hand/foot from its rest orientation, character space.
    turn: Quaternion = field(default_factory=Quaternion)
    # Where the elbow/knee should point, in world metres.
    pole: Vector | None = None


@dataclass
class Pose:
    hips_pos: Vector
    # Turn of the whole body from standing, about the hips joint.
    body: Quaternion = field(default_factory=Quaternion)
    fk: dict = field(default_factory=dict)  # short bone name -> Quaternion (character space)
    pins: dict = field(default_factory=dict)  # "LeftHand" | "RightHand" | "LeftFoot" | "RightFoot" -> Pin


# --- scene setup --------------------------------------------------------------

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath=MODEL)
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
meshes = [o for o in bpy.data.objects if o.type == "MESH"]

# Bake the importer's 0.01 scale / axis turn into the data, so armature space is
# world space in metres.
bpy.ops.object.select_all(action="DESELECT")
for o in [arm, *meshes]:
    o.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
for a in list(bpy.data.actions):
    bpy.data.actions.remove(a)
if arm.animation_data:
    arm.animation_data.action = None

scene = bpy.context.scene
scene.render.fps = FPS

P = "mixamorig:"
pb = {b.name.removeprefix(P): b for b in arm.pose.bones}
rest = {n: b.bone.matrix_local.copy() for n, b in pb.items()}
for b in pb.values():
    b.rotation_mode = "QUATERNION"


def head(name: str) -> Vector:
    return rest[name].to_translation()


HIPS = head("Hips")
SHOULDER_W = head("LeftArm").x - head("RightArm").x
HIP_W = head("LeftUpLeg").x - head("RightUpLeg").x


def local(name: str, q: Quaternion) -> Quaternion:
    """A character-space turn of a bone, as its local pose rotation."""
    m = rest[name].to_3x3()
    return (m.inverted() @ q.to_matrix() @ m).to_quaternion()


def make_empty(name: str) -> bpy.types.Object:
    e = bpy.data.objects.new(name, None)
    scene.collection.objects.link(e)
    e.rotation_mode = "QUATERNION"
    return e


hips_ctl = make_empty("ctl.Hips")
c = pb["Hips"].constraints.new("COPY_TRANSFORMS")
c.target = hips_ctl

LIMBS = {
    "LeftHand": ("LeftForeArm", "LeftHand"),
    "RightHand": ("RightForeArm", "RightHand"),
    "LeftFoot": ("LeftLeg", "LeftFoot"),
    "RightFoot": ("RightLeg", "RightFoot"),
}
ctl = {}
for pin, (lower, end) in LIMBS.items():
    t = make_empty(f"ctl.{pin}")
    p = make_empty(f"pole.{pin}")
    ik = pb[lower].constraints.new("IK")
    ik.target = t
    ik.pole_target = p
    ik.chain_count = 2
    ik.use_tail = True
    cr = pb[end].constraints.new("COPY_ROTATION")
    cr.target = t
    ctl[pin] = (t, p, ik, cr)


# A slight bend in each elbow/knee to start the IK from: the T-pose limbs are
# dead straight, and a straight chain has no side to fold toward.
PRE_BEND = {
    "LeftForeArm": rot(Z, -20),
    "RightForeArm": rot(Z, 20),
    "LeftLeg": rot(X, 10),
    "RightLeg": rot(X, 10),
}


# Bones posed by default when an exercise doesn't say otherwise: the rest
# thumbs hang below the palm and would pierce the floor whenever a hand is flat.
DEFAULT_FK = {"LeftHandThumb1": rot(X, -50), "RightHandThumb1": rot(X, -50)}

# Toes bent flat on the floor when up on them (push-up, plank).
TOES = {"LeftToeBase": rot(X, -70), "RightToeBase": rot(X, -70)}
TOE_Z = 0.185  # ankle height up on the toes, foot near vertical


def set_pole_angles():
    """Pick each limb's pole angle so the elbow/knee really points at its pole."""
    for pin, (t, p, ik, cr) in ctl.items():
        lower = LIMBS[pin][0]
        upper = pb[lower].parent.name.removeprefix(P)
        # Pull the end toward the root so the limb has to bend, and put the
        # pole in front of the knee / behind the elbow.
        root = head(upper)
        end = head(LIMBS[pin][1])
        t.matrix_world = Matrix.Translation(root + (end - root) * 0.5)
        toward = Vector((0, -0.6, 0)) if "Foot" in pin else Vector((0, 0.6, 0))
        p.location = head(lower) + toward
        ik.influence = 1
        pb[lower].rotation_quaternion = local(lower, PRE_BEND[lower])
        best = None
        for deg in range(-180, 180, 15):
            ik.pole_angle = math.radians(deg)
            bpy.context.view_layer.update()
            knee = arm.matrix_world @ pb[lower].head
            d = (knee - p.location).length
            if best is None or d < best[0]:
                best = (d, deg)
        ik.pole_angle = math.radians(best[1])
        print(f"pole {pin}: {best[1]}°")


# Foot pins put the ankle (the foot bone's head); hands the wrist.
REST_PIN = {n: head(n) for n in LIMBS}


def apply(pose: Pose):
    body = pose.body
    hips_rot = body.to_matrix() @ rest["Hips"].to_3x3()
    hips_ctl.matrix_world = Matrix.Translation(pose.hips_pos) @ hips_rot.to_4x4()
    for n, b in pb.items():
        if n == "Hips":
            continue
        if n in pose.fk:
            b.rotation_quaternion = local(n, pose.fk[n])
        elif n in PRE_BEND:
            b.rotation_quaternion = local(n, PRE_BEND[n])
        elif n in DEFAULT_FK:
            b.rotation_quaternion = local(n, DEFAULT_FK[n])
        else:
            b.rotation_quaternion = Quaternion()
    for pin, (t, p, ik, cr) in ctl.items():
        spec = pose.pins.get(pin)
        on = spec is not None
        ik.influence = 1.0 if on else 0.0
        cr.influence = 1.0 if on else 0.0
        if not on:
            continue
        end = LIMBS[pin][1]
        r = spec.turn.to_matrix() @ rest[end].to_3x3()
        t.matrix_world = Matrix.Translation(spec.pos) @ r.to_4x4()
        p.location = spec.pole if spec.pole is not None else spec.pos + Vector((0, -0.6, 0.4))
    bpy.context.view_layer.update()


def body_point(pose_hips: Vector, body: Quaternion, rest_point: Vector) -> Vector:
    """Where a rest-pose point lands when the body turns about the hips."""
    return pose_hips + body @ (rest_point - HIPS)


# --- exercises ----------------------------------------------------------------
#
# Conventions: standing, the model faces -Y. Lying face down (prone) is
# body = rot(X, 90); face up (supine) is rot(X, -90).

ANKLE_Z = head("LeftFoot").z  # ankle height standing flat (~0.105)
ARMS_DOWN = {"LeftArm": rot(Y, 78), "RightArm": rot(Y, -78)}


def arms_down(extra=0.0):
    return {"LeftArm": rot(Y, 78 + extra), "RightArm": rot(Y, -78 - extra)}


def standing_feet(width=0.0, forward=0.0):
    return {
        "LeftFoot": Pin(REST_PIN["LeftFoot"] + Vector((width, forward, 0)), pole=REST_PIN["LeftFoot"] + Vector((width, -1, 0.5))),
        "RightFoot": Pin(REST_PIN["RightFoot"] + Vector((-width, forward, 0)), pole=REST_PIN["RightFoot"] + Vector((-width, -1, 0.5))),
    }


def squat(t):
    k = smooth(t)
    # Hips down ~0.42 m and back; torso leans forward as they go.
    hips = HIPS + Vector((0, 0.16 * k, -0.42 * k))
    lean = 32 * k
    body = rot(X, lean)
    fk = {
        "Spine": rot(X, -6 * k),
        "Neck": rot(X, -14 * k),
        # Arms swing straight up in front for balance as the hips drop.
        "LeftArm": slerp(rot(Y, 78), chain(rot(Z, -90), rot(X, -lean * 0.5)), k),
        "RightArm": slerp(rot(Y, -78), chain(rot(Z, 90), rot(X, -lean * 0.5)), k),
    }
    feet = {
        "LeftFoot": Pin(REST_PIN["LeftFoot"] + Vector((0.04, 0, 0)), turn=rot(Z, 12), pole=Vector((0.35, -1.0, 0.5))),
        "RightFoot": Pin(REST_PIN["RightFoot"] + Vector((-0.04, 0, 0)), turn=rot(Z, -12), pole=Vector((-0.35, -1.0, 0.5))),
    }
    return Pose(hips, body, fk, feet)


def prone(incline_deg: float, toe: Vector):
    """Body straight face-down, pivoting on the toes, head end raised by incline."""
    body = rot(X, 90 - incline_deg)
    ankle_rest = (REST_PIN["LeftFoot"] + REST_PIN["RightFoot"]) / 2
    # Keep the ankle line at `toe` (the toes are just below/behind the ankle).
    hips = toe - body @ (ankle_rest - HIPS)
    return hips, body


def push_up(t):
    k = smooth(t)
    toe = Vector((0, 0.55, TOE_Z))
    top, bottom = 24, 4
    hips, body = prone(lerp(top, bottom, k), toe)
    # Hands planted under the shoulders of the top position.
    h_top, b_top = prone(top, toe)
    hands = {}
    for side, sx in (("LeftHand", 1), ("RightHand", -1)):
        sh = body_point(h_top, b_top, head("LeftArm" if sx > 0 else "RightArm"))
        pos = Vector((sx * (SHOULDER_W / 2 + 0.08), sh.y + 0.02, 0.035))
        hands[side] = Pin(pos, turn=rot(Z, -90 * sx), pole=pos + Vector((sx * 0.5, 0.3, 0.6)))
    feet = {
        f: Pin(body_point(hips, body, REST_PIN[f]), turn=body, pole=body_point(hips, body, REST_PIN[f]) + Vector((0, -0.4, -1)))
        for f in ("LeftFoot", "RightFoot")
    }
    return Pose(hips, body, {"Neck": rot(X, -12), **TOES}, {**hands, **feet})


def incline_for(shoulder_z: float, toe: Vector) -> float:
    """The prone incline that puts the shoulders at a given height."""
    lo, hi = 0.0, 45.0
    for _ in range(30):
        mid = (lo + hi) / 2
        hips, body = prone(mid, toe)
        z = body_point(hips, body, head("LeftArm")).z
        lo, hi = (mid, hi) if z < shoulder_z else (lo, mid)
    return (lo + hi) / 2


def plank(t):
    # Forearm plank: a hold, with a slow breath so the loop isn't frozen.
    breath = 0.5 - 0.5 * math.cos(2 * math.pi * t)
    toe = Vector((0, 0.6, TOE_Z))
    # Shoulders an upper arm above the elbows, which rest on the floor.
    hips, body = prone(incline_for(0.33 + 0.006 * breath, toe), toe)
    hands = {}
    for side, sx in (("LeftHand", 1), ("RightHand", -1)):
        sh = body_point(hips, body, head("LeftArm" if sx > 0 else "RightArm"))
        # Elbow under the shoulder, forearm flat pointing forward.
        pos = Vector((sx * (SHOULDER_W / 2 - 0.02), sh.y - 0.26, 0.05))
        hands[side] = Pin(pos, turn=rot(Z, -90 * sx), pole=Vector((sx * 0.3, sh.y + 0.15, -1.0)))
    feet = {
        f: Pin(body_point(hips, body, REST_PIN[f]), turn=body, pole=body_point(hips, body, REST_PIN[f]) + Vector((0, -0.4, -1)))
        for f in ("LeftFoot", "RightFoot")
    }
    return Pose(hips, body, {"Neck": rot(X, -10), "Spine1": rot(X, 1.5 * breath), **TOES}, {**hands, **feet})


def glute_bridge(t):
    k = smooth(t)
    lift = 32 * k  # torso angle off the floor, shoulders as the pivot
    body = rot(X, -90 - lift)
    shoulder = Vector((0, 0.42, 0.12))
    sh_rest = (head("LeftArm") + head("RightArm")) / 2
    hips = shoulder - body @ (sh_rest - HIPS)
    feet = {}
    for f, sx in (("LeftFoot", 1), ("RightFoot", -1)):
        pos = Vector((sx * (HIP_W / 2 + 0.03), -0.42, ANKLE_Z))
        feet[f] = Pin(pos, pole=pos + Vector((sx * 0.1, 0.2, 1.5)))
    # Arms long by the sides, palms flat on the floor, fingers toward the feet;
    # the shoulders are the pivot, so the hands don't move as the hips rise.
    hands = {}
    for h, sx in (("LeftHand", 1), ("RightHand", -1)):
        pos = Vector((sx * 0.27, -0.10, 0.045))
        hands[h] = Pin(pos, turn=rot(Z, -90 * sx), pole=pos + Vector((sx * 0.6, 0.2, 0.3)))
    fk = {
        # Chin tucks as the hips rise, so the head stays on the floor.
        "Neck": rot(X, lift * 0.75 - 4),
        "Head": rot(X, lift * 0.25),
    }
    return Pose(hips, body, fk, {**feet, **hands})


def quadruped(spine_bend: float):
    """On hands and knees; spine_bend > 0 rounds the back (cat), < 0 arches (cow)."""
    b = spine_bend
    # The pelvis tilts with the spine: tucked under in cat, tipped in cow.
    body = rot(X, 90 - b * 0.45)
    hips = Vector((0, 0.28, 0.52))
    hands = {}
    for side, sx in (("LeftHand", 1), ("RightHand", -1)):
        sh = body_point(hips, body, head("LeftArm" if sx > 0 else "RightArm"))
        pos = Vector((sx * (SHOULDER_W / 2 + 0.02), sh.y - 0.02, 0.04))
        hands[side] = Pin(pos, turn=rot(Z, -90 * sx), pole=pos + Vector((sx * 0.2, 0.8, 0.3)))
    feet = {}
    for f, sx in (("LeftFoot", 1), ("RightFoot", -1)):
        knee = Vector((sx * HIP_W / 2, hips.y, 0.05))
        pos = knee + Vector((0, 0.40, 0.04))
        pos.z = 0.075
        # Top of the foot flat on the floor, toes pointing back, sole up.
        feet[f] = Pin(pos, turn=rot(X, 180), pole=knee + Vector((0, -0.6, -0.8)))
    fk = {
        "Spine": rot(X, b * 0.35),
        "Spine1": rot(X, b * 0.35),
        "Spine2": rot(X, b * 0.3),
        # The head follows the spine: down in cat, up in cow.
        "Neck": rot(X, b * 0.5 - 6),
        "Head": rot(X, b * 0.4),
    }
    return Pose(hips, body, fk, {**hands, **feet})


def cat_cow(t):
    # Round up (cat) on the first half, arch down (cow) on the second.
    return quadruped(28 * math.sin(2 * math.pi * t))


def lunge(t):
    # Right leg forward on the first half, left on the second.
    half = t < 0.5
    k = smooth((t % 0.5) * 2)
    front, back = ("RightFoot", "LeftFoot") if half else ("LeftFoot", "RightFoot")
    step = 0.42 * ease(min(k * 2.2, 1.0)) if k > 0 else 0.0
    hips = HIPS + Vector((0, 0.02 * k, -0.40 * k))
    sx_front = 1 if front == "LeftFoot" else -1
    feet = {
        front: Pin(REST_PIN[front] + Vector((0, -step, 0)), pole=REST_PIN[front] + Vector((sx_front * 0.1, -1.5, 0.6))),
        back: Pin(
            REST_PIN[back] + Vector((0, step * 1.05, 0.06 * k)),
            turn=rot(X, -38 * k),
            pole=REST_PIN[back] + Vector((-sx_front * 0.1, -1.0, -0.6)),
        ),
    }
    fk = {
        "LeftArm": rot(Y, 80),
        "RightArm": rot(Y, -80),
        "LeftForeArm": rot(Z, -10),
        "RightForeArm": rot(Z, 10),
    }
    return Pose(hips, Quaternion(), fk, feet)


# key -> (builder, loop seconds)
EXERCISES: dict = {
    "squat": (squat, 2.4),
    "push_up": (push_up, 2.0),
    "plank": (plank, 4.0),
    "glute_bridge": (glute_bridge, 2.4),
    "cat_cow": (cat_cow, 5.0),
    "lunge": (lunge, 4.0),
}

# Props an exercise leans on (a bench, a step, a wall): key -> boxes, each
# (centre, size) in world metres. Exported as meshes named "prop_<key>_<n>";
# the viewer shows only the current exercise's.
PROPS: dict = {}


def box(centre, size):
    return (Vector(centre), Vector(size))


# The rest of the exercises live in moves/*.py, one file per group, run in this
# namespace so they use the helpers above and add to EXERCISES / PROPS.
for f in sorted(os.listdir(os.path.join(HERE, "moves"))):
    if f.endswith(".py"):
        path = os.path.join(HERE, "moves", f)
        try:
            exec(compile(open(path).read(), path, "exec"), globals())
        except Exception as e:  # one broken group must not block the others
            if not ONLY:
                raise
            print(f"skipped {f}: {e!r}")

# --- bake ---------------------------------------------------------------------

set_pole_angles()

baked = {}
for key, (fn, secs) in EXERCISES.items():
    if ONLY and key not in ONLY:
        continue
    n = round(secs * FPS)
    frames = []
    for f in range(n + 1):
        apply(fn(f / n if f < n else 0.0))
        # Each bone's visual pose as a local (FK) transform.
        frames.append({
            name: arm.convert_space(pose_bone=b, matrix=b.matrix, from_space="POSE", to_space="LOCAL")
            for name, b in pb.items()
        })
    baked[key] = frames
    print(f"solved {key}: {n} frames")

# Constraints off: from here on the pose is plain FK keys.
for b in pb.values():
    for c in list(b.constraints):
        b.constraints.remove(c)
for o in [o for o in bpy.data.objects if o.type == "EMPTY"]:
    bpy.data.objects.remove(o)

arm.animation_data_create()
order = list(pb.keys())  # parents before children
for key, frames in baked.items():
    action = bpy.data.actions.new(key)
    arm.animation_data.action = action
    for f, mats in enumerate(frames):
        for name in order:
            b = pb[name]
            b.matrix_basis = mats[name]
            b.keyframe_insert("rotation_quaternion", frame=f, group=b.name)
            if name == "Hips":
                b.keyframe_insert("location", frame=f, group=b.name)
    track = arm.animation_data.nla_tracks.new()
    track.name = key
    track.strips.new(key, 0, action)
    arm.animation_data.action = None
    print(f"baked {key}")

for b in pb.values():
    b.location = (0, 0, 0)
    b.rotation_quaternion = Quaternion()

# --- props --------------------------------------------------------------------

prop_objs = {}
prop_mat = bpy.data.materials.new("Prop_MAT")
prop_mat.diffuse_color = (0.85, 0.85, 0.87, 1)
for key, boxes in PROPS.items():
    if key not in baked:
        continue
    for n, (centre, size) in enumerate(boxes):
        bpy.ops.mesh.primitive_cube_add(size=1, location=centre)
        o = bpy.context.active_object
        o.name = o.data.name = f"prop_{key}_{n}"
        o.scale = size
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        o.data.materials.append(prop_mat)
        prop_objs.setdefault(key, []).append(o)


def show_props(key):
    for k, objs in prop_objs.items():
        for o in objs:
            o.hide_render = k != key


# --- previews -----------------------------------------------------------------

if RENDER:
    os.makedirs(RENDER, exist_ok=True)
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.display.shading.light = "STUDIO"
    scene.display.shading.color_type = "SINGLE"
    scene.display.shading.single_color = (0.6, 0.6, 0.62)
    scene.render.resolution_x = 480
    scene.render.resolution_y = 360
    world = bpy.data.worlds.new("w")
    world.color = (1, 1, 1)
    scene.world = world
    bpy.ops.mesh.primitive_plane_add(size=6)
    cam_data = bpy.data.cameras.new("cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 3.0
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    def look(cam_pos: Vector, target: Vector):
        d = target - cam_pos
        return cam_pos, d.to_track_quat("-Z", "Y").to_euler()

    views = {
        "side": look(Vector((4, 0, 0.85)), Vector((0, 0, 0.85))),
        "front": look(Vector((2.4, -2.8, 2.0)), Vector((0, 0, 0.45))),
    }
    for key, frames in baked.items():
        track = next(t for t in arm.animation_data.nla_tracks if t.name == key)
        for t in arm.animation_data.nla_tracks:
            t.mute = t.name != key
        show_props(key)
        n = len(frames) - 1
        for vname, (loc, eul) in views.items():
            cam.location = loc
            cam.rotation_euler = eul
            for i, frac in enumerate((0, 0.25, 0.5, 0.75)):
                scene.frame_set(round(frac * n))
                scene.render.filepath = os.path.join(RENDER, f"{key}_{vname}_{i}.png")
                bpy.ops.render.render(write_still=True)
    for t in arm.animation_data.nla_tracks:
        t.mute = False
    bpy.data.objects.remove(bpy.data.objects["Plane"])

# --- export -------------------------------------------------------------------


def strip_resting_channels(path: str):
    """Drop animation channels that never leave the node's rest value.

    Blender's exporter writes translation, rotation and scale for all 65 bones
    in every clip; most never move (fingers, bone offsets, scale). A missing
    channel leaves the bone at rest in three.js, so this is lossless and cuts
    the file roughly in half. Then repack the binary buffer.
    """
    import array
    import json
    import struct

    data = open(path, "rb").read()
    jlen = struct.unpack_from("<I", data, 12)[0]
    gl = json.loads(data[20 : 20 + jlen])
    bin_start = 20 + jlen + 8
    blob = data[bin_start : bin_start + struct.unpack_from("<I", data, 20 + jlen)[0]]
    acc, views = gl["accessors"], gl["bufferViews"]
    width = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}

    def floats(i):
        a = acc[i]
        v = views[a["bufferView"]]
        start = v.get("byteOffset", 0) + a.get("byteOffset", 0)
        n = a["count"] * width[a["type"]]
        return array.array("f", blob[start : start + 4 * n])

    rest_of = {"translation": [0, 0, 0], "rotation": [0, 0, 0, 1], "scale": [1, 1, 1]}
    for anim in gl["animations"]:
        keep = []
        for ch in anim["channels"]:
            node = gl["nodes"][ch["target"]["node"]]
            path_ = ch["target"]["path"]
            rest_v = node.get(path_, rest_of[path_])
            vals = floats(anim["samplers"][ch["sampler"]]["output"])
            w = len(rest_v)
            still = all(abs(vals[i] - rest_v[i % w]) < 1e-4 for i in range(len(vals)))
            if path_ == "rotation" and not still:  # q and -q are the same turn
                still = all(abs(vals[i] + rest_v[i % w]) < 1e-4 for i in range(len(vals)))
            if not still:
                keep.append(ch)
        used = sorted({c["sampler"] for c in keep})
        remap = {old: new for new, old in enumerate(used)}
        anim["samplers"] = [anim["samplers"][i] for i in used]
        for c in keep:
            c["sampler"] = remap[c["sampler"]]
        anim["channels"] = keep

    # Accessors still referenced, then the buffer views they (and images) use.
    refs = set()
    for m in gl.get("meshes", []):
        for pr in m["primitives"]:
            refs.update(pr["attributes"].values())
            if "indices" in pr:
                refs.add(pr["indices"])
            for t in pr.get("targets", []):
                refs.update(t.values())
    for sk in gl.get("skins", []):
        if "inverseBindMatrices" in sk:
            refs.add(sk["inverseBindMatrices"])
    for anim in gl["animations"]:
        for sm in anim["samplers"]:
            refs.update((sm["input"], sm["output"]))
    acc_ids = sorted(refs)
    acc_map = {old: new for new, old in enumerate(acc_ids)}
    view_ids = sorted({acc[i]["bufferView"] for i in acc_ids} | {im["bufferView"] for im in gl.get("images", []) if "bufferView" in im})
    view_map = {old: new for new, old in enumerate(view_ids)}
    out = bytearray()
    new_views = []
    for i in view_ids:
        v = dict(views[i])
        start = v.get("byteOffset", 0)
        chunk = blob[start : start + v["byteLength"]]
        while len(out) % 4:
            out.append(0)
        v["byteOffset"] = len(out)
        out += chunk
        new_views.append(v)
    while len(out) % 4:
        out.append(0)
    new_acc = []
    for i in acc_ids:
        a = dict(acc[i])
        a["bufferView"] = view_map[a["bufferView"]]
        new_acc.append(a)
    for m in gl.get("meshes", []):
        for pr in m["primitives"]:
            pr["attributes"] = {k: acc_map[v] for k, v in pr["attributes"].items()}
            if "indices" in pr:
                pr["indices"] = acc_map[pr["indices"]]
            pr["targets"] = [{k: acc_map[v] for k, v in t.items()} for t in pr.get("targets", [])] or None
            if pr["targets"] is None:
                del pr["targets"]
    for sk in gl.get("skins", []):
        if "inverseBindMatrices" in sk:
            sk["inverseBindMatrices"] = acc_map[sk["inverseBindMatrices"]]
    for anim in gl["animations"]:
        for sm in anim["samplers"]:
            sm["input"], sm["output"] = acc_map[sm["input"]], acc_map[sm["output"]]
    for im in gl.get("images", []):
        if "bufferView" in im:
            im["bufferView"] = view_map[im["bufferView"]]
    gl["accessors"], gl["bufferViews"] = new_acc, new_views
    gl["buffers"] = [{"byteLength": len(out)}]

    js = json.dumps(gl, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(out)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, total))
        f.write(struct.pack("<II", len(js), 0x4E4F534A) + js)
        f.write(struct.pack("<II", len(out), 0x004E4942) + bytes(out))



if not ONLY:
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for o in [arm, *meshes, *(o for objs in prop_objs.values() for o in objs)]:
        o.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=OUT,
        export_format="GLB",
        use_selection=True,
        export_animations=True,
        export_animation_mode="NLA_TRACKS",
        export_force_sampling=False,  # every frame is already keyed
        # Drops keys a straight line through their neighbours already gives
        # (holds, fingers that never move): most of the size of 57 clips.
        export_optimize_animation_size=True,
        export_frame_step=1,
        export_morph=False,
        export_materials="EXPORT",
        export_yup=True,
    )
    strip_resting_channels(OUT)
    print(f"exported {OUT} ({os.path.getsize(OUT) // 1024} KB)")

# --- thumbnails ---------------------------------------------------------------

if RENDER_THUMBS:
    scene.render.engine = "BLENDER_WORKBENCH"
    sh = scene.display.shading
    sh.light = "STUDIO"
    sh.color_type = "SINGLE"
    sh.single_color = (0.58, 0.58, 0.6)
    sh.show_cavity = True
    scene.render.resolution_x = THUMB_PX
    scene.render.resolution_y = THUMB_PX
    scene.render.resolution_percentage = 100
    scene.render.film_transparent = False
    world = bpy.data.worlds.new("thumb")
    world.color = (1, 1, 1)
    scene.world = world
    scene.view_settings.view_transform = "Standard"
    cam_data = bpy.data.cameras.new("thumb")
    cam_data.type = "ORTHO"
    cam = bpy.data.objects.new("thumb", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    # Front-right and a little above, like the viewer's starting camera.
    view = Vector((0.62, -0.78, 0.42)).normalized()
    cam.rotation_euler = (-view).to_track_quat("-Z", "Y").to_euler()
    basis = cam.rotation_euler.to_matrix()  # matrix_world isn't updated yet
    right = basis @ Vector((1, 0, 0))
    up = basis @ Vector((0, 1, 0))

    def corners(frame: int, key: str):
        scene.frame_set(frame)
        dg = bpy.context.evaluated_depsgraph_get()
        for m in meshes:
            ev = m.evaluated_get(dg)
            me = ev.to_mesh()
            for v in list(me.vertices)[::7]:
                yield ev.matrix_world @ v.co
            ev.to_mesh_clear()

    for key, frames in baked.items():
        for t in arm.animation_data.nla_tracks:
            t.mute = t.name != key
        show_props(key)
        n = len(frames) - 1
        # Frame the body itself, in the camera's plane (a wall would dwarf it).
        at = round((THUMB_AT_ALL if THUMB_AT_ALL is not None else THUMB_AT.get(key, 0.5)) * n)
        pts = list(corners(at, key))
        xs = [p.dot(right) for p in pts]
        ys = [p.dot(up) for p in pts]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        cam_data.ortho_scale = max(max(xs) - min(xs), max(ys) - min(ys)) * 1.12
        centre = right * cx + up * cy
        cam.location = centre + view * 6
        scene.frame_set(at)
        out = os.path.join(THUMB_DIR or os.path.dirname(OUT), f"{key}.png")
        scene.render.image_settings.file_format = "PNG"
        scene.render.image_settings.color_mode = "RGB"
        scene.render.image_settings.compression = 100
        scene.render.filepath = out
        bpy.ops.render.render(write_still=True)
        print(f"thumb {out} ({os.path.getsize(out) // 1024} KB)")
    for t in arm.animation_data.nla_tracks:
        t.mute = False
