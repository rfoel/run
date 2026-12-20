# Core / abs exercises. Exec'd in build.py's namespace (see the loader there):
# uses its helpers and adds to EXERCISES.
#
# Lying face up (supine) is body = rot(X, -90): the head toward +Y, the face to
# the ceiling. In that frame a hip flexion (rot(X, -a) on an UpLeg) lifts the
# leg off the floor, a spine flexion (rot(X, +a)) lifts the shoulders, and an
# arm turned "forward" (as if standing) points at the ceiling.

import numpy as np

SUPINE = rot(X, -90)
TORSO = {"Hips", "Spine", "Spine1", "Spine2", "LeftShoulder", "RightShoulder", "Neck", "Head"}
SEAT = {"Hips", "LeftUpLeg", "RightUpLeg"}

_dominant = {}


def _dominant_bones(mesh_obj):
    """Each vertex's most-weighted bone (short name), cached per mesh."""
    if mesh_obj.name not in _dominant:
        names = {g.index: g.name.removeprefix(P) for g in mesh_obj.vertex_groups}
        out = []
        for v in mesh_obj.data.vertices:
            best = max(v.groups, key=lambda g: g.weight, default=None)
            out.append(names.get(best.group) if best else None)
        _dominant[mesh_obj.name] = np.array(out, dtype=object)
    return _dominant[mesh_obj.name]


def lowest(parts=None) -> float:
    """Lowest z of the posed surface, optionally only where `parts` bones lead."""
    dg = bpy.context.evaluated_depsgraph_get()
    low = math.inf
    for m in meshes:
        ev = m.evaluated_get(dg)
        me = ev.to_mesh()
        co = np.empty(len(me.vertices) * 3)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        mw = np.array(ev.matrix_world)
        z = co @ mw[2, :3] + mw[2, 3]
        if parts is not None:
            z = z[np.isin(_dominant_bones(m), list(parts))]
        if len(z):
            low = min(low, float(z.min()))
        ev.to_mesh_clear()
    return low


def ground(pose, parts=None, move_pins=True, floor=0.0):
    """Shift the pose down/up so its lowest point (of `parts`) touches the floor."""
    apply(pose)
    dz = floor - lowest(parts)
    d = Vector((0, 0, dz))
    pose.hips_pos = pose.hips_pos + d
    if move_pins:
        for pin in pose.pins.values():
            pin.pos = pin.pos + d
            if pin.pole is not None:
                pin.pole = pin.pole + d
    apply(pose)  # leave the scene posed as returned, for follow-up reads
    return pose


def bone_point(name: str, rest_point: Vector) -> Vector:
    """Where a rest-pose point carried by a bone is in the current (applied) pose."""
    m = arm.matrix_world @ pb[name].matrix @ rest[name].inverted()
    return m @ rest_point


def bone_turn(name: str) -> Quaternion:
    """A bone's current turn from rest, character space."""
    return (pb[name].matrix.to_3x3() @ rest[name].to_3x3().inverted()).to_quaternion()


def hands_behind_head(pose):
    """Pin both hands to the back of the (already applied) head, elbows wide."""
    turn = bone_turn("Head")
    spine = bone_turn("Spine2")
    for side, sx in (("LeftHand", 1), ("RightHand", -1)):
        pos = bone_point("Head", Vector((sx * 0.07, 0.11, 1.65)))
        sh = bone_point("Spine2", head("LeftArm" if sx > 0 else "RightArm"))
        pole = sh + spine @ Vector((sx * 0.8, 0.1, 0.1))
        pose.pins[side] = Pin(pos, turn=turn @ chain(rot(Z, 180), rot(X, -90)), pole=pole)
    return pose


def knees_up_feet(pose, y=-0.40):
    """Feet flat on the floor, knees bent up (like the glute bridge)."""
    for f, sx in (("LeftFoot", 1), ("RightFoot", -1)):
        pos = Vector((sx * (HIP_W / 2 + 0.03), y, ANKLE_Z))
        pose.pins[f] = Pin(pos, pole=pos + Vector((sx * 0.1, 0.2, 1.5)))
    return pose


def leg(side: str, hip_flex: float, knee: float = 3.0, out: float = 0.0):
    """FK for a leg: hip flexion, knee bend, and a little turn out (degrees)."""
    sx = 1 if side == "Left" else -1
    return {
        f"{side}UpLeg": chain(rot(Y, -sx * out), rot(X, -hip_flex)),
        f"{side}Leg": rot(X, knee),
    }


ARMS_BY_SIDES = {"LeftArm": rot(Y, 82), "RightArm": rot(Y, -82)}
# Arms straight overhead (lying: along the floor past the head), lifted a bit.
def arms_overhead(lift=0.0):
    return {"LeftArm": chain(rot(Y, -88), rot(X, lift)), "RightArm": chain(rot(Y, 88), rot(X, lift))}


def arms_forward(down=0.0):
    """Arms straight out in front of the chest, `down` degrees toward the belly."""
    return {"LeftArm": chain(rot(Z, -88), rot(X, down)), "RightArm": chain(rot(Z, 88), rot(X, down))}


def curl(deg: float, twist: float = 0.0):
    """Spine flexion spread over the three spine bones, with an optional twist."""
    return {
        "Spine": chain(rot(Z, twist * 0.25), rot(X, deg * 0.3)),
        "Spine1": chain(rot(Z, twist * 0.35), rot(X, deg * 0.35)),
        "Spine2": chain(rot(Z, twist * 0.4), rot(X, deg * 0.35)),
    }


# --- the moves ----------------------------------------------------------------


def crunch(t):
    k = smooth(t)
    fk = {**curl(34 * k), "Neck": rot(X, 6 + 8 * k), **arms_down()}
    pose = knees_up_feet(Pose(Vector((0, 0, 0.12)), SUPINE, fk, {}))
    ground(pose, TORSO, move_pins=False)
    return hands_behind_head(pose)


def bicycle_crunch(t):
    s = math.sin(2 * math.pi * t)  # > 0: left knee in, right elbow to it
    a = (1 + s) / 2
    fk = {
        **curl(30, twist=34 * s),
        "Neck": rot(X, 12),
        **leg("Left", lerp(28, 98, a), lerp(4, 115, a)),
        **leg("Right", lerp(28, 98, 1 - a), lerp(4, 115, 1 - a)),
    }
    pose = ground(Pose(Vector((0, 0, 0.12)), SUPINE, fk, {}))
    hands_behind_head(pose)
    return ground(pose)


def reverse_crunch(t):
    k = smooth(t)
    # The pelvis rolls up off the floor, bringing the knees to the chest, while
    # the upper back stays down.
    r = 34 * k
    fk = {
        "Spine": rot(X, r * 0.55),
        "Spine1": rot(X, r * 0.35),
        "Spine2": rot(X, r * 0.1),
        "Neck": rot(X, 8),
        **leg("Left", 80 + 25 * k, 100),
        **leg("Right", 80 + 25 * k, 100),
        **ARMS_BY_SIDES,
    }
    return ground(Pose(Vector((0, 0, 0.12)), rot(X, -90 - r), fk, {}))


def flutter_kicks(t):
    s = math.sin(2 * math.pi * t)
    fk = {
        **curl(10),
        "Neck": rot(X, 12),
        **leg("Left", 16 + 11 * s),
        **leg("Right", 16 - 11 * s),
        **ARMS_BY_SIDES,
    }
    return ground(Pose(Vector((0, 0, 0.12)), SUPINE, fk, {}))


def hollow_rock(t):
    s = math.sin(2 * math.pi * t)
    fk = {
        **curl(18),
        "Neck": rot(X, 10),
        **leg("Left", 26),
        **leg("Right", 26),
        **arms_overhead(-18),
    }
    # The whole banana rocks head-end and feet-end, rolling along the back.
    return ground(Pose(Vector((0, 0, 0.12)), rot(X, -90 + 13 * s), fk, {}))


def sit_up(t):
    k = smooth(t)
    up = 58 * k
    fk = {
        **curl(30 * k),
        "Neck": rot(X, 8 * k),
        "LeftArm": slerp(rot(Y, 82), chain(rot(Z, -88), rot(X, 25)), k),
        "RightArm": slerp(rot(Y, -82), chain(rot(Z, 88), rot(X, 25)), k),
    }
    pose = knees_up_feet(Pose(Vector((0, 0, 0.12)), rot(X, -90 + up), fk, {}), y=-0.42)
    return ground(pose, SEAT, move_pins=False)


def v_up(t):
    k = smooth(t)
    lift = 42 * k  # torso off the floor
    fk = {
        **curl(26 * k),
        "Neck": rot(X, 6 * k),
        **leg("Left", lift + 62 * k),
        **leg("Right", lift + 62 * k),
        "LeftArm": slerp(arms_overhead(-6)["LeftArm"], chain(rot(Z, -88), rot(X, 58)), k),
        "RightArm": slerp(arms_overhead(-6)["RightArm"], chain(rot(Z, 88), rot(X, 58)), k),
    }
    return ground(Pose(Vector((0, 0, 0.12)), rot(X, -90 + lift), fk, {}))


def russian_twist(t):
    s = math.sin(2 * math.pi * t)
    tw = 50 * s
    fk = {
        **curl(14, twist=tw),
        "Neck": rot(Z, tw * 0.25),
        **leg("Left", 100, 95),
        **leg("Right", 100, 95),
    }
    pose = ground(Pose(Vector((0, 0, 0.12)), rot(X, -90 + 48), fk, {}))
    # Hands clasped in front of the belly, carried side to side by the turn.
    turn = bone_turn("Spine2")
    for side, sx in (("LeftHand", 1), ("RightHand", -1)):
        pos = bone_point("Spine2", Vector((sx * 0.035, -0.30, 1.24)))
        sh = bone_point("Spine2", head("LeftArm" if sx > 0 else "RightArm"))
        grip = chain(rot(Z, -90 * sx), rot(Y, 90 * sx))
        pose.pins[side] = Pin(pos, turn=turn @ grip, pole=sh + turn @ Vector((sx * 0.6, 0.1, -0.5)))
    return ground(pose)


def leg_raise(t):
    k = smooth(t)
    fk = {
        "Neck": rot(X, 8),
        **leg("Left", lerp(10, 88, k)),
        **leg("Right", lerp(10, 88, k)),
        **ARMS_BY_SIDES,
    }
    return ground(Pose(Vector((0, 0, 0.12)), SUPINE, fk, {}), TORSO)


def dead_bug(t):
    # Right arm + left leg reach out on the first half, the other pair on the second.
    first = t < 0.5
    k = smooth((t % 0.5) * 2)
    up = {"Left": rot(Z, -90), "Right": rot(Z, 90)}
    over = {"Left": chain(rot(Y, -88), rot(X, -10)), "Right": chain(rot(Y, 88), rot(X, -10))}
    arm_out, leg_out = ("Right", "Left") if first else ("Left", "Right")
    fk = {"Neck": rot(X, 8)}
    for side in ("Left", "Right"):
        a = k if side == arm_out else 0.0
        fk[f"{side}Arm"] = slerp(up[side], over[side], a)
        l = k if side == leg_out else 0.0
        fk.update(leg(side, lerp(90, 14, l), lerp(90, 4, l)))
    return ground(Pose(Vector((0, 0, 0.12)), SUPINE, fk, {}), TORSO)


def bird_dog(t):
    # Right arm + left leg on the first half, then the other pair; each reaches
    # out, holds, and comes back.
    first = t < 0.5
    u = (t % 0.5) * 2
    k = ease(u / 0.3) if u < 0.3 else (1.0 if u < 0.7 else ease((1 - u) / 0.3))
    pose = quadruped(0)
    hips, body = pose.hips_pos, pose.body
    arm_side, leg_side = ("Right", "Left") if first else ("Left", "Right")
    sx = 1 if arm_side == "Left" else -1
    hand = pose.pins[f"{arm_side}Hand"]
    sh = body_point(hips, body, head(f"{arm_side}Arm"))
    reach = Vector((sx * 0.12, sh.y - 0.56, sh.z + 0.02))
    hand.pos = hand.pos.lerp(reach, k)
    hand.pole = hand.pole.lerp(reach + Vector((sx * 0.3, 0.2, 1.0)), k)
    lx = 1 if leg_side == "Left" else -1
    foot = pose.pins[f"{leg_side}Foot"]
    hip = body_point(hips, body, head(f"{leg_side}UpLeg"))
    back = Vector((lx * 0.1, hip.y + 0.86, hip.z + 0.03))
    foot.pos = foot.pos.lerp(back, k)
    foot.turn = slerp(foot.turn, rot(X, 90), k)
    foot.pole = foot.pole.lerp(back + Vector((0, -0.2, -1.0)), k)
    pose.fk["Neck"] = rot(X, -6 - 10 * k)
    return pose


EXERCISES.update({
    "crunch": (crunch, 2.4),
    "bicycle_crunch": (bicycle_crunch, 2.4),
    "reverse_crunch": (reverse_crunch, 2.4),
    "flutter_kicks": (flutter_kicks, 1.2),
    "hollow_rock": (hollow_rock, 2.0),
    "sit_up": (sit_up, 3.0),
    "v_up": (v_up, 2.6),
    "russian_twist": (russian_twist, 2.8),
    "leg_raise": (leg_raise, 3.2),
    "dead_bug": (dead_bug, 4.0),
    "bird_dog": (bird_dog, 6.0),
})
