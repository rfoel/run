# Lower-body exercises. Exec'd in build.py's namespace (see the loader there).

THIGH = head("LeftUpLeg").z - head("LeftLeg").z  # ~0.41
SHIN = head("LeftLeg").z - head("LeftFoot").z  # ~0.42
HIP_JOINT_Z = head("LeftUpLeg").z  # ~0.93
# Ankle relative to the ball of the foot, standing flat: rising onto the toes
# turns this about the ball.
BALL_TO_ANKLE = head("LeftFoot") - head("LeftToeBase")


def keyed(u, keys):
    """Ease between (time, value) keys; u in [keys[0][0], keys[-1][0]]."""
    for (u0, a), (u1, b) in zip(keys, keys[1:]):
        if u <= u1:
            k = ease((u - u0) / (u1 - u0)) if u1 > u0 else 1.0
            if isinstance(a, Quaternion):
                return slerp(a, b, k)
            return lerp(a, b, k)
    return keys[-1][1]


def side_sign(foot: str) -> int:
    return 1 if foot.startswith("Left") else -1


def other(foot: str) -> str:
    return "RightFoot" if foot == "LeftFoot" else "LeftFoot"


def foot_pin(pos, turn=None, knee_dir=Vector((0, -1, 0.5)), sx=1, out=0.1):
    turn = turn if turn is not None else Quaternion()
    return Pin(pos, turn=turn, pole=pos + knee_dir + Vector((sx * out, 0, 0)))


def tiptoe(ball: Vector, deg: float):
    """Ankle position and foot turn when the heel rises deg about the ball."""
    q = rot(X, deg)
    return ball + q @ BALL_TO_ANKLE, q


def arms_forward(k, lean=0.0):
    """Arms from hanging (k=0) to straight out in front (k=1)."""
    return {
        "LeftArm": slerp(rot(Y, 78), chain(rot(Z, -90), rot(X, -lean * 0.5)), k),
        "RightArm": slerp(rot(Y, -78), chain(rot(Z, 90), rot(X, -lean * 0.5)), k),
    }


def hands_on_hips(hips, body=None):
    """IK pins putting the wrists on the sides of the pelvis, elbows out."""
    body = body if body is not None else Quaternion()
    pins = {}
    for h, sx in (("LeftHand", 1), ("RightHand", -1)):
        pos = body_point(hips, body, Vector((sx * 0.20, 0.0, HIPS.z + 0.07)))
        pins[h] = Pin(pos, turn=chain(rot(Y, 80 * sx), rot(Z, -60 * sx), body), pole=pos + body @ Vector((sx * 0.8, 0.15, 0.1)))
    return pins


# --- squats -------------------------------------------------------------------


def sumo_squat(t):
    k = smooth(t)
    hips = HIPS + Vector((0, 0.06 * k, -0.36 * k))
    lean = 14 * k
    fk = {
        "Spine": rot(X, -4 * k),
        "Neck": rot(X, -8 * k),
        **arms_forward(0.85 * k + 0.15 * 0, lean),
    }
    feet = {}
    for f in ("LeftFoot", "RightFoot"):
        sx = side_sign(f)
        pos = REST_PIN[f] + Vector((sx * 0.20, 0, 0))
        # Toes out ~35°, knees tracking over them.
        feet[f] = Pin(pos, turn=rot(Z, 35 * sx), pole=pos + Vector((sx * 0.9, -0.9, 0.5)))
    return Pose(hips, rot(X, lean), fk, feet)


def jump_squat(t):
    # Dip, drive up into the air, land soft.
    if t < 0.5:
        depth, air = 0.38 * math.sin(math.pi * t / 0.5) ** 1.3, 0.0
    elif t < 0.78:
        depth, air = 0.0, 0.22 * math.sin(math.pi * (t - 0.5) / 0.28)
    else:
        depth, air = 0.10 * math.sin(math.pi * (t - 0.78) / 0.22), 0.0
    k = depth / 0.38
    lean = 30 * k
    hips = HIPS + Vector((0, 0.14 * k, -depth + air))
    fly = air / 0.22
    fk = {
        "Spine": rot(X, -6 * k),
        "Neck": rot(X, -12 * k),
        # Arms back on the dip, swung up through the jump.
        "LeftArm": slerp(rot(Y, 78), chain(rot(Z, -90), rot(Y, -35)), fly) if fly > 0 else slerp(rot(Y, 78), chain(rot(Y, 70), rot(Z, 35)), k),
        "RightArm": slerp(rot(Y, -78), chain(rot(Z, 90), rot(Y, 35)), fly) if fly > 0 else slerp(rot(Y, -78), chain(rot(Y, -70), rot(Z, -35)), k),
    }
    feet = {}
    for f in ("LeftFoot", "RightFoot"):
        sx = side_sign(f)
        base = REST_PIN[f] + Vector((sx * 0.03, 0, air))
        feet[f] = Pin(base, turn=chain(rot(Z, 10 * sx), rot(X, 70 * air)), pole=base + Vector((sx * 0.3, -1.0, 0.5)))
    return Pose(hips, rot(X, lean), fk, feet)


def pistol_squat(t):
    k = smooth(t)
    lean = 34 * k
    hips = HIPS + Vector((-0.06, 0.20 * k, -0.56 * k))
    stance = "RightFoot"
    pos = REST_PIN[stance] + Vector((0.03, 0, 0))
    feet = {stance: Pin(pos, turn=rot(Z, -5), pole=pos + Vector((-0.1, -1.0, 0.5)))}
    # Free leg straight out in front; it comes up as the hips go down.
    fk = {
        "LeftUpLeg": rot(X, -(18 + 64 * k) - lean),
        "LeftLeg": Quaternion(),
        "LeftFoot": rot(X, -10),
        "Spine": rot(X, -4 * k),
        "Neck": rot(X, -12 * k),
        **arms_forward(0.3 + 0.7 * k, lean),
    }
    return Pose(hips, rot(X, lean), fk, feet)


WALL_Y = 0.26  # wall face, behind the back


def wall_sit(t):
    breath = smooth(t)
    # Thighs level, shins vertical, back flat on the wall.
    hips = Vector((0, WALL_Y - 0.13, HIP_JOINT_Z - THIGH - 0.02 + (HIPS.z - HIP_JOINT_Z) + 0.005 * breath))
    feet = {}
    for f in ("LeftFoot", "RightFoot"):
        sx = side_sign(f)
        pos = Vector((sx * (HIP_W / 2 + 0.04), hips.y - THIGH, ANKLE_Z))
        feet[f] = Pin(pos, turn=rot(Z, 6 * sx), pole=pos + Vector((sx * 0.1, -1.0, 0.6)))
    fk = {"Spine1": rot(X, 1.5 * breath)}
    # Arms hang along the wall.
    fk.update({"LeftArm": rot(Y, 76), "RightArm": rot(Y, -76), "LeftForeArm": rot(Z, -15), "RightForeArm": rot(Z, 15)})
    return Pose(hips, Quaternion(), fk, feet)


PROPS["wall_sit"] = [box((0, WALL_Y + 0.05, 1.1), (1.6, 0.1, 2.2))]


# --- lunges -------------------------------------------------------------------

SPLIT_FRONT, SPLIT_BACK = 0.42, 0.44


TOE_FLAT = {}  # foot -> heel-rise degrees, set by split_feet for the toe FK


def toes_flat():
    out = {f.replace("Foot", "ToeBase"): rot(X, -d) for f, d in TOE_FLAT.items()}
    TOE_FLAT.clear()
    return out


def split_feet(front, front_y, back_y, heel_k, lift=0.0, lift_foot=None):
    """Front foot flat at front_y, back foot up on its toes at back_y."""
    feet = {}
    sxf = side_sign(front)
    fpos = REST_PIN[front] + Vector((0, front_y, 0))
    if lift_foot == front:
        fpos.z += lift
    feet[front] = Pin(fpos, pole=fpos + Vector((sxf * 0.1, -1.5, 0.6)))
    b = other(front)
    ball = head(b.replace("Foot", "ToeBase")) + Vector((0, back_y, 0))
    ankle, q = tiptoe(ball, 40 * heel_k)
    TOE_FLAT[b] = 40 * heel_k
    if lift_foot == b:
        ankle = ankle + Vector((0, 0, lift))
    feet[b] = Pin(ankle, turn=q, pole=ankle + Vector((-sxf * 0.1, -1.0, -0.6)))
    return feet


def arms_swing(front, k):
    # Arms relaxed by the sides, a touch out for balance.
    return {
        "LeftArm": rot(Y, 80),
        "RightArm": rot(Y, -80),
        "LeftForeArm": rot(Z, -10),
        "RightForeArm": rot(Z, 10),
    }


def walking_lunge(t):
    # In place: each half sinks into a lunge, rises, then the back leg swings
    # through to become the next front leg (the old front slides back).
    half = t < 0.5
    u = (t % 0.5) * 2
    front = "RightFoot" if half else "LeftFoot"
    back = other(front)
    sink = keyed(u, [(0, 0.0), (0.4, 1.0), (0.62, 0.0), (1, 0.0)])
    swing = keyed(u, [(0, 0.0), (0.62, 0.0), (1, 1.0)])
    drop = 0.12 + 0.28 * sink
    hips = HIPS + Vector((0, 0.02, -drop))
    if swing == 0:
        feet = split_feet(front, -SPLIT_FRONT, SPLIT_BACK, 0.4 + 0.6 * sink)
    else:
        # Back foot travels forward through the air; front slides back to
        # where the back foot was, rising onto its toes.
        lift = 0.16 * math.sin(math.pi * swing)
        fy = lerp(-SPLIT_FRONT, SPLIT_BACK, swing)
        by = lerp(SPLIT_BACK, -SPLIT_FRONT, swing)
        sxb = side_sign(back)
        bpos = REST_PIN[back] + Vector((0, by, lift))
        feet = {back: Pin(bpos, turn=rot(X, 20 * math.sin(math.pi * swing)), pole=bpos + Vector((sxb * 0.1, -1.5, 0.6)))}
        ball = head(front.replace("Foot", "ToeBase")) + Vector((0, fy, 0))
        ankle, q = tiptoe(ball, 40 * swing * 0.4)
        TOE_FLAT[front] = 40 * swing * 0.4
        sxf = side_sign(front)
        feet[front] = Pin(ankle, turn=q, pole=ankle + Vector((sxf * 0.1, -1.0, -0.6 * swing + 0.4 * (1 - swing))))
    fk = arms_swing(front, sink)
    fk["Spine"] = rot(X, -3 * sink)
    fk.update(toes_flat())
    return Pose(hips, Quaternion(), fk, feet)


def side_lunge(t):
    half = t < 0.5
    k = smooth((t % 0.5) * 2)
    step = "LeftFoot" if half else "RightFoot"
    sx = side_sign(step)
    width = 0.62 * k
    hips = HIPS + Vector((sx * width * 0.85, 0.10 * k, -0.24 * k))
    lean = 30 * k
    feet = {}
    spos = REST_PIN[step] + Vector((sx * width, 0, 0))
    feet[step] = Pin(spos, turn=rot(Z, 20 * sx * k), pole=spos + Vector((sx * 0.4, -1.0, 0.5)))
    o = other(step)
    opos = REST_PIN[o]
    feet[o] = Pin(opos, turn=rot(Z, -8 * sx * k), pole=opos + Vector((0, -1.0, 0.4)))
    fk = {
        "Spine": rot(X, -4 * k),
        "Neck": rot(X, -12 * k),
        **arms_forward(0.9 * k, lean),
    }
    return Pose(hips, rot(X, lean), fk, feet)


def curtsy_lunge(t):
    half = t < 0.5
    k = smooth((t % 0.5) * 2)
    back = "RightFoot" if half else "LeftFoot"
    front = other(back)
    sxb = side_sign(back)
    # Back foot steps behind and across, past the front foot.
    cross = Vector((-sxb * 0.30, 0.40, 0)) * ease(min(k * 1.8, 1.0))
    hips = HIPS + Vector((-sxb * 0.06 * k, 0.06 * k, -0.34 * k))
    feet = {}
    fpos = REST_PIN[front]
    feet[front] = Pin(fpos, turn=rot(Z, 8 * side_sign(front) * k), pole=fpos + Vector((side_sign(front) * 0.15, -1.5, 0.6)))
    ball = head(back.replace("Foot", "ToeBase")) + cross
    ankle, q = tiptoe(ball, 45 * k)
    TOE_FLAT[back] = 45 * k
    feet[back] = Pin(ankle, turn=chain(rot(Z, -sxb * 25 * k), q), pole=ankle + Vector((-sxb * 0.4, -1.0, -0.4)))
    # Hips square to the front: only a small turn toward the crossing leg.
    body = chain(rot(X, 8 * k), rot(Z, sxb * 8 * k))
    return Pose(hips, body, toes_flat(), {**feet, **hands_on_hips(hips, body)})


def jump_lunge(t):
    # Lunge (right front) → jump, switch in the air → lunge (left front) → ...
    half = t < 0.5
    u = (t % 0.5) * 2
    front = "RightFoot" if half else "LeftFoot"
    back = other(front)
    rise = keyed(u, [(0, 1.0), (0.3, 0.15), (0.65, 0.15), (1, 1.0)])  # 1 = bottom
    air = 0.18 * math.sin(math.pi * (u - 0.3) / 0.35) if 0.3 < u < 0.65 else 0.0
    sw = keyed(u, [(0, 0.0), (0.32, 0.0), (0.63, 1.0), (1, 1.0)])
    hips = HIPS + Vector((0, 0.02, -0.12 - 0.26 * rise + air))
    # front foot moves back, back foot moves forward
    fy = lerp(-SPLIT_FRONT, SPLIT_BACK, sw)
    by = lerp(SPLIT_BACK, -SPLIT_FRONT, sw)
    feet = {}
    for f, y, becomes_back in ((front, fy, sw), (back, by, 1 - sw)):
        sx = side_sign(f)
        ball = head(f.replace("Foot", "ToeBase")) + Vector((0, y, air))
        deg = 40 * becomes_back * (0.5 + 0.5 * rise)
        ankle, q = tiptoe(ball, deg)
        TOE_FLAT[f] = deg
        if air > 0:
            ankle = REST_PIN[f] + Vector((0, y, air))
            q = rot(X, 15)
            TOE_FLAT[f] = 0
        bent = becomes_back
        pole = ankle + Vector((sx * 0.1, -1.2, lerp(0.6, -0.6, bent)))
        feet[f] = Pin(ankle, turn=q, pole=pole)
    fk = arms_swing(front, rise)
    fk["Spine"] = rot(X, -3 * rise)
    fk.update(toes_flat())
    return Pose(hips, Quaternion(), fk, feet)


STEP_H = 0.40
STEP_Y = -0.42


def step_up(t):
    half = t < 0.5
    u = (t % 0.5) * 2
    lead = "RightFoot" if half else "LeftFoot"
    trail = other(lead)
    sxl, sxt = side_sign(lead), side_sign(trail)
    # Lead foot onto the step, drive up, trail foot joins; then step back down
    # trail first, lead last.
    lead_on = keyed(u, [(0, 0.0), (0.18, 1.0), (0.82, 1.0), (1.0, 0.0)])
    trail_on = keyed(u, [(0, 0.0), (0.32, 0.0), (0.5, 1.0), (0.6, 1.0), (0.78, 0.0), (1, 0.0)])
    up = keyed(u, [(0, 0.0), (0.18, 0.0), (0.46, 1.0), (0.64, 1.0), (0.82, 0.0), (1, 0.0)])
    lean = keyed(u, [(0, 0.0), (0.18, 14.0), (0.46, 2.0), (0.64, 2.0), (0.82, 10.0), (1, 0.0)])

    def place(f, on):
        base = REST_PIN[f] + Vector((0, STEP_Y * on, STEP_H * on))
        arc = 0.14 * math.sin(math.pi * on) if 0 < on < 1 else 0.0
        return base + Vector((0, 0, arc))

    hips = HIPS + Vector((0, STEP_Y * up + 0.05 * (lead_on - up), STEP_H * up - 0.05 * lead_on * (1 - up)))
    feet = {
        lead: Pin(place(lead, lead_on), pole=place(lead, lead_on) + Vector((sxl * 0.1, -1.0, 0.6))),
        trail: Pin(place(trail, trail_on), pole=place(trail, trail_on) + Vector((sxt * 0.1, -1.0, 0.6))),
    }
    fk = {
        "LeftArm": rot(Y, 80),
        "RightArm": rot(Y, -80),
        "LeftForeArm": rot(Z, -12),
        "RightForeArm": rot(Z, 12),
    }
    return Pose(hips, rot(X, lean), fk, feet)


PROPS["step_up"] = [box((0, STEP_Y, STEP_H / 2), (0.7, 0.42, STEP_H))]


# --- bridges ------------------------------------------------------------------


def single_leg_glute_bridge(t):
    pose = glute_bridge(t)
    lift = 32 * smooth(t)
    # Left leg straight, lifted, its thigh in line with the right one.
    pose.pins.pop("LeftFoot")
    pose.fk["LeftUpLeg"] = rot(X, -(28 - lift * 0.6))
    pose.fk["LeftLeg"] = Quaternion()
    pose.fk["LeftFoot"] = rot(X, 10)
    # Narrow the planted foot to under the hip.
    r = pose.pins["RightFoot"]
    r.pos = r.pos + Vector((0.04, 0, 0))
    return pose


# --- calves -------------------------------------------------------------------


def calf_curve(t):
    # Up quick, hold a second, down slow.
    return keyed(t, [(0, 0.0), (0.22, 1.0), (0.5, 1.0), (0.95, 0.0), (1, 0.0)])


def calf_raise(t):
    k = calf_curve(t)
    deg = 38 * k
    ankle_rise = tiptoe(head("LeftToeBase"), deg)[0].z - ANKLE_Z
    hips = HIPS + Vector((0, -0.01 * k, ankle_rise))
    feet = {}
    for f in ("LeftFoot", "RightFoot"):
        ankle, q = tiptoe(head(f.replace("Foot", "ToeBase")), deg)
        feet[f] = Pin(ankle, turn=q, pole=ankle + Vector((side_sign(f) * 0.1, -1.0, 0.5)))
    # Toes stay flat on the floor while the heel rises.
    fk = {"LeftToeBase": rot(X, -deg), "RightToeBase": rot(X, -deg)}
    return Pose(hips, Quaternion(), fk, {**feet, **hands_on_hips(hips)})


WALL_X = -0.62  # a wall on the right, for balance


def single_leg_calf_raise(t):
    k = calf_curve(t)
    deg = 38 * k
    stance = "RightFoot"
    ankle, q = tiptoe(head("RightToeBase"), deg)
    rise = ankle.z - ANKLE_Z
    hips = HIPS + Vector((-0.05, -0.01 * k, rise))
    feet = {stance: Pin(ankle, turn=q, pole=ankle + Vector((-0.1, -1.0, 0.5)))}
    hand = Vector((WALL_X + 0.06, 0.0, 1.30))
    hands = {"RightHand": Pin(hand, turn=rot(Y, 90), pole=hand + Vector((0.2, 0.6, -0.4)))}
    fk = {
        # Free foot tucked behind, knee bent.
        "LeftUpLeg": rot(X, -8),
        "LeftLeg": rot(X, 75),
        "LeftFoot": rot(X, 20),
        "RightToeBase": rot(X, -deg),
        "LeftArm": rot(Y, 76),
        "LeftForeArm": rot(Z, -12),
        "Spine": rot(Y, 3),
    }
    return Pose(hips, rot(Y, -3), fk, {**feet, **hands})


PROPS["single_leg_calf_raise"] = [box((WALL_X - 0.05, 0, 1.1), (0.1, 1.6, 2.2))]


# --- side lying / all fours ----------------------------------------------------


def side_leg_raise(t):
    k = smooth(t)
    # Lying on the left side, head toward +X, facing -Y.
    # Shoulders are wider than hips: the trunk tilts up a little toward the
    # head so the bottom shoulder rests on the floor, not in it.
    body = rot(Y, 82)
    hips = Vector((-0.05, 0.0, 0.19))
    fk = {
        # Bottom leg bent for a base.
        "LeftUpLeg": chain(rot(X, -45), rot(Y, 9)),
        "LeftLeg": rot(X, 90),
        # Top leg straight, lifted, toes forward.
        "RightUpLeg": rot(Y, 42 * k + 10),
        "RightLeg": Quaternion(),
        # Bottom arm under the head, top hand on the floor in front.
        "LeftArm": rot(Y, -88),
        "LeftForeArm": rot(Z, -20),
        "Neck": rot(Y, -8),
    }
    sh = body_point(hips, body, head("RightArm"))
    hand = Vector((sh.x - 0.12, -0.30, 0.04))
    pins = {"RightHand": Pin(hand, turn=rot(Z, 90), pole=hand + Vector((0, 0.3, 0.9)))}
    return Pose(hips, body, fk, pins)


def fire_hydrant(t):
    half = t < 0.5
    k = smooth((t % 0.5) * 2)
    pose = quadruped(0.0)
    leg = "LeftFoot" if half else "RightFoot"
    sx = side_sign(leg)
    side = "Left" if half else "Right"
    pose.pins.pop(leg)
    # Thigh down, shin back along the floor; then the bent leg swings out to
    # the side about the body's long axis.
    pose.fk[f"{side}UpLeg"] = chain(rot(X, -88), rot(Z, sx * 70 * k))
    pose.fk[f"{side}Leg"] = rot(X, 92)
    pose.fk[f"{side}Foot"] = rot(X, 40)
    return pose


EXERCISES.update({
    "sumo_squat": (sumo_squat, 2.6),
    "jump_squat": (jump_squat, 1.8),
    "pistol_squat": (pistol_squat, 3.2),
    "wall_sit": (wall_sit, 4.0),
    "walking_lunge": (walking_lunge, 4.4),
    "side_lunge": (side_lunge, 4.0),
    "curtsy_lunge": (curtsy_lunge, 4.0),
    "jump_lunge": (jump_lunge, 2.4),
    "step_up": (step_up, 5.0),
    "single_leg_glute_bridge": (single_leg_glute_bridge, 2.6),
    "calf_raise": (calf_raise, 2.6),
    "single_leg_calf_raise": (single_leg_calf_raise, 2.6),
    "side_leg_raise": (side_leg_raise, 2.6),
    "fire_hydrant": (fire_hydrant, 3.2),
})
