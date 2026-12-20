# Full body and mobility: burpees, jumps, running in place, stretches.
# Exec'd by build.py in its namespace (Pose, Pin, rot, chain, smooth, ...).

FB_ARM = (head("LeftHand") - head("LeftArm")).length  # shoulder to wrist
FB_SH = {1: head("LeftArm"), -1: head("RightArm")}
FB_HAND = {1: "LeftHand", -1: "RightHand"}
FB_FOOT = {1: "LeftFoot", -1: "RightFoot"}


def fb_blend(a: Pose, b: Pose, k: float) -> Pose:
    """In-between of two poses that pin the same limbs."""
    fk = {}
    for n in set(a.fk) | set(b.fk):
        rest_q = PRE_BEND.get(n, Quaternion())
        fk[n] = slerp(a.fk.get(n, rest_q), b.fk.get(n, rest_q), k)
    pins = {}
    for n in set(a.pins) | set(b.pins):
        pa, pz = a.pins.get(n), b.pins.get(n)
        if pa is None or pz is None:
            pins[n] = pa or pz
            continue
        dflt = Vector((0, -0.6, 0.4))
        pole_a = pa.pole if pa.pole is not None else pa.pos + dflt
        pole_b = pz.pole if pz.pole is not None else pz.pos + dflt
        pins[n] = Pin(pa.pos.lerp(pz.pos, k), slerp(pa.turn, pz.turn, k), pole_a.lerp(pole_b, k))
    return Pose(a.hips_pos.lerp(b.hips_pos, k), slerp(a.body, b.body, k), fk, pins)


def fb_timeline(t: float, keys):
    """keys: [(time, Pose)], from 0 to 1 with the last pose equal to the first."""
    for (t0, p0), (t1, p1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            u = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
            return fb_blend(p0, p1, ease(u)), u, t0
    return keys[0][1], 0.0, 0.0


def fb_lift(pose: Pose, pins, dz: float):
    """Raise some pins (a hop), keeping their poles alongside."""
    for n in pins:
        p = pose.pins[n]
        pose.pins[n] = Pin(p.pos + Vector((0, 0, dz)), p.turn, (p.pole + Vector((0, 0, dz))) if p.pole is not None else None)


def fb_yaw(pose: Pose, deg: float) -> Pose:
    """The same pose turned about the vertical through the origin."""
    r = rot(Z, deg)
    pins = {
        n: Pin(r @ p.pos, chain(p.turn, r), (r @ p.pole) if p.pole is not None else None)
        for n, p in pose.pins.items()
    }
    return Pose(r @ pose.hips_pos, chain(pose.body, r), pose.fk, pins)


# --- limb placements ------------------------------------------------------------


def fb_hand_hang(hips, body, sx, out=0.07, fwd=0.0):
    """Arm hanging by the side, palm in."""
    sh = body_point(hips, body, FB_SH[sx])
    pos = sh + body @ Vector((sx * out, fwd, -FB_ARM * 0.95))
    return Pin(pos, chain(rot(Y, 90 * sx), body), sh + body @ Vector((sx * 0.15, 0.6, -0.3)))


def fb_hand_up(hips, body, sx, out=0.18):
    """Arm straight overhead."""
    sh = body_point(hips, body, FB_SH[sx])
    pos = sh + body @ Vector((sx * out, -0.03, FB_ARM * 0.95))
    return Pin(pos, chain(rot(Y, -90 * sx), body), sh + body @ Vector((sx * 0.4, 0.5, 0.3)))


def fb_hand_floor(x, y, sx):
    pos = Vector((x, y, 0.035))
    return Pin(pos, turn=rot(Z, -90 * sx), pole=pos + Vector((sx * 0.5, 0.3, 0.6)))


def fb_hand_hip(hips, body, sx):
    """Hand resting on the hip, elbow out."""
    pos = body_point(hips, body, Vector((sx * 0.17, 0.0, HIPS.z + 0.02)))
    return Pin(pos, chain(rot(Y, 90 * sx), body), pos + body @ Vector((sx * 0.8, 0.2, 0.3)))


def fb_foot(pos, sx, turn=None, knee_out=0.1):
    """A foot pin with the knee pointing forward."""
    return Pin(pos, turn or Quaternion(), pos + Vector((sx * knee_out, -1.0, 0.5)))


def fb_foot_rest(sx, dx=0.0, dy=0.0, dz=0.0, turn=None):
    return fb_foot(REST_PIN[FB_FOOT[sx]] + Vector((sx * dx, dy, dz)), sx, turn)


def fb_plank_feet(hips, body):
    feet = {}
    for f in ("LeftFoot", "RightFoot"):
        pos = body_point(hips, body, REST_PIN[f])
        feet[f] = Pin(pos, turn=body, pole=pos + Vector((0, -0.4, -1)))
    return feet


# --- burpee / squat thrust --------------------------------------------------------

FB_HAND_Y = -0.32  # where the hands land, in front of the feet
FB_HAND_X = SHOULDER_W / 2 + 0.08


def fb_stand(arms="hang", hips_dz=0.0, lean=0.0, feet_dz=0.0, toes=0.0):
    hips = HIPS + Vector((0, 0.10 * lean / 30, hips_dz))
    body = rot(X, lean)
    pins = {}
    for sx in (1, -1):
        pins[FB_HAND[sx]] = (fb_hand_up if arms == "up" else fb_hand_hang)(hips, body, sx)
        pins[FB_FOOT[sx]] = fb_foot_rest(sx, dz=feet_dz, turn=rot(X, toes))
    return Pose(hips, body, {"Neck": rot(X, -lean * 0.4)}, pins)


def fb_crouch():
    """Squatting with both hands on the floor in front of the feet."""
    lean = 62
    body = rot(X, lean)
    hips = Vector((0, 0.20, 0.50))
    pins = {}
    for sx in (1, -1):
        pins[FB_HAND[sx]] = fb_hand_floor(sx * FB_HAND_X, FB_HAND_Y, sx)
        pins[FB_FOOT[sx]] = fb_foot_rest(sx, dx=0.03, dy=0.02)
    fk = {"Spine": rot(X, 10), "Spine1": rot(X, 10), "Spine2": rot(X, 8), "Neck": rot(X, -25)}
    return Pose(hips, body, fk, pins)


def fb_plank(incline):
    """High plank with the hands at FB_HAND_Y (shoulders over them at the top)."""
    top = 24
    hips0, body0 = prone(top, Vector((0, 0, TOE_Z)))
    sh_y = body_point(hips0, body0, head("LeftArm")).y
    toe = Vector((0, FB_HAND_Y - 0.02 - sh_y, TOE_Z))
    hips, body = prone(incline, toe)
    pins = fb_plank_feet(hips, body)
    for sx in (1, -1):
        pins[FB_HAND[sx]] = fb_hand_floor(sx * FB_HAND_X, FB_HAND_Y, sx)
    return Pose(hips, body, {"Neck": rot(X, -12), **TOES}, pins)


def fb_hop_feet(pose, u, height=0.12):
    """Feet off the floor mid-transition (jumping them back or in)."""
    fb_lift(pose, ("LeftFoot", "RightFoot"), height * math.sin(math.pi * u))
    return pose


def fb_arc_hands(pose, u, out):
    """Swing the hands out to the sides mid-move so they don't cut through the body."""
    a = math.sin(math.pi * u)
    for sx in (1, -1):
        p = pose.pins[FB_HAND[sx]]
        d = Vector((sx * out * a, -0.5 * out * a, 0))
        pose.pins[FB_HAND[sx]] = Pin(p.pos + d, p.turn, p.pole + d if p.pole is not None else None)


FB_STAND = fb_stand()
FB_CROUCH = fb_crouch()
FB_PLANK = fb_plank(24)
FB_PLANK_DOWN = fb_plank(4)
FB_DIP = fb_stand(hips_dz=-0.22, lean=25)
FB_DIP.fk.update({"Spine": rot(X, 5)})
FB_AIR = fb_stand(arms="up", hips_dz=0.30, feet_dz=0.30, toes=25)
FB_LAND = fb_stand(hips_dz=-0.12, lean=12)


def burpee(t):
    keys = [
        (0.00, FB_STAND),
        (0.12, FB_CROUCH),
        (0.24, FB_PLANK),
        (0.34, FB_PLANK_DOWN),
        (0.44, FB_PLANK),
        (0.56, FB_CROUCH),
        (0.68, FB_DIP),
        (0.78, FB_AIR),
        (0.90, FB_LAND),
        (1.00, FB_STAND),
    ]
    pose, u, t0 = fb_timeline(t, keys)
    if t0 in (0.12, 0.44):  # feet jump back / in
        fb_hop_feet(pose, u)
    if t0 in (0.68, 0.78, 0.0, 0.56):  # arms swing around, not through the body
        fb_arc_hands(pose, u, out=0.35 if t0 in (0.68, 0.78) else 0.12)
    return pose


def squat_thrust(t):
    keys = [
        (0.00, FB_STAND),
        (0.20, FB_CROUCH),
        (0.38, FB_PLANK),
        (0.55, FB_PLANK),
        (0.73, FB_CROUCH),
        (1.00, FB_STAND),
    ]
    pose, u, t0 = fb_timeline(t, keys)
    if t0 in (0.20, 0.55):
        fb_hop_feet(pose, u)
    if t0 in (0.0, 0.73):
        fb_arc_hands(pose, u, out=0.12)
    return pose


# --- jumps ---------------------------------------------------------------------


def jumping_jack(t):
    k = smooth(t)  # 0 closed, 1 open
    hop = 0.07 * math.sin(2 * math.pi * t) ** 2  # airborne while switching
    w = 0.26 * k
    hips = HIPS + Vector((0, 0, -0.05 * k - 0.02 + hop))
    feet = {FB_FOOT[sx]: fb_foot_rest(sx, dx=w, dz=hop, turn=rot(Z, 8 * sx * k), ) for sx in (1, -1)}
    for sx in (1, -1):
        feet[FB_FOOT[sx]].pole = feet[FB_FOOT[sx]].pos + Vector((sx * 0.4, -1.0, 0.5))
    a = lerp(80, -75, k)  # arms from the sides to overhead, out to the sides
    fk = {
        "LeftArm": rot(Y, a),
        "RightArm": rot(Y, -a),
        "LeftForeArm": rot(Z, -8),
        "RightForeArm": rot(Z, 8),
    }
    return Pose(hips, Quaternion(), fk, feet)


def squat_jack(t):
    k = smooth(t)
    hop = 0.06 * math.sin(2 * math.pi * t) ** 2
    w = 0.24 * k
    lean = 22
    body = rot(X, lean)
    hips = HIPS + Vector((0, 0.10, -0.30 - 0.06 * k + hop))
    pins = {}
    for sx in (1, -1):
        f = fb_foot_rest(sx, dx=0.04 + w, dz=hop, turn=rot(Z, 15 * sx))
        f.pole = f.pos + Vector((sx * 0.5, -1.0, 0.5))
        pins[FB_FOOT[sx]] = f
        # Hands together in front of the chest.
        pos = body_point(hips, body, Vector((sx * 0.06, -0.30, 1.28)))
        pins[FB_HAND[sx]] = Pin(pos, chain(rot(Z, -90 * sx), rot(Y, 90 * sx), rot(X, -20)), pos + Vector((sx * 0.6, 0.3, -0.4)))
    return Pose(hips, body, {"Neck": rot(X, -15)}, pins)


def star_jump(t):
    # Crouch at t=0, take off at 0.25, star at 0.5, land at 0.75, crouch again.
    if t < 0.25:
        c, air = 1 - ease(t / 0.25), 0.0
    elif t < 0.75:
        c, air = 0.0, math.sin(math.pi * (t - 0.25) / 0.5)
    else:
        c, air = ease((t - 0.75) / 0.25), 0.0
    h = 0.32 * air
    lean = 30 * c
    body = rot(X, lean)
    hips = HIPS + Vector((0, 0.13 * c, -0.36 * c + h - 0.07 * air))
    feet = {}
    for sx in (1, -1):
        f = fb_foot_rest(sx, dx=0.03 + 0.32 * air, dz=h + 0.02 * air, turn=chain(rot(X, 30 * air), rot(Y, -12 * sx * air)))
        f.pole = f.pos + Vector((sx * 0.6 * air + sx * 0.1, -1.0, 0.5))
        feet[FB_FOOT[sx]] = f
    # Arms down and back in the crouch, up and out like a star in the air.
    a = lerp(70, -45, air)
    fk = {
        "LeftArm": chain(rot(Y, a), rot(Z, 25 * c)),
        "RightArm": chain(rot(Y, -a), rot(Z, -25 * c)),
        "Neck": rot(X, -10 * c),
    }
    return Pose(hips, body, fk, feet)


def skater(t):
    # Land on the left leg (out to +X) at t=0, bound across to the right at 0.5.
    def side(s):
        """Balanced on one leg out to side s, the other crossed behind."""
        stance, free = FB_FOOT[s], FB_FOOT[-s]
        x = s * 0.40
        lean = 32
        body = chain(rot(X, lean), rot(Z, -s * 12))
        hips = Vector((x - s * 0.04, 0.10, HIPS.z - 0.26))
        pins = {
            stance: fb_foot(Vector((x + s * 0.08, 0.0, ANKLE_Z)), s),
            # Crossed behind the stance leg, toes just off the floor.
            free: Pin(Vector((x + s * 0.20, 0.38, ANKLE_Z + 0.10)), rot(X, 35), Vector((x - s * 0.3, -1.0, 0.2))),
        }
        fk = {
            # Arms swing across the body toward the stance side.
            FB_HAND[s].replace("Hand", "Arm"): chain(rot(Y, s * 70), rot(Z, s * 45)),
            FB_HAND[-s].replace("Hand", "Arm"): chain(rot(Y, -s * 70), rot(Z, s * 40)),
            "Neck": rot(X, -20),
        }
        return Pose(hips, body, fk, pins)

    left, right = side(1), side(-1)
    # Hold each landing for 40% of the half, then bound across.
    if t < 0.5:
        a, b, u = left, right, (t / 0.5)
    else:
        a, b, u = right, left, ((t - 0.5) / 0.5)
    k = ease((u - 0.4) / 0.6) if u > 0.4 else 0.0
    pose = fb_blend(a, b, k)
    air = math.sin(math.pi * k)
    pose.hips_pos = pose.hips_pos + Vector((0, 0, 0.16 * air))
    fb_lift(pose, ("LeftFoot", "RightFoot"), 0.16 * air)
    return pose


def high_knees(t):
    # Left knee up on the first half, right on the second.
    hips = HIPS + Vector((0, 0.02, -0.03 + 0.03 * abs(math.sin(2 * math.pi * t))))
    pins = {}
    fk = {"Neck": rot(X, -4)}
    for sx, phase in ((1, 0.0), (-1, 0.5)):
        u = (t - phase) % 1.0
        lift = math.sin(math.pi * u * 2) if u < 0.5 else 0.0  # 0 → 1 → 0 over its half
        hip_j = hips + (head(FB_FOOT[sx].replace("Foot", "UpLeg")) - HIPS)
        # Knee rises to hip height in front; the foot hangs under it.
        knee = hip_j + Vector((0, -0.40 * lift, -0.41 * (1 - lift)))
        pos = Vector((hip_j.x, lerp(REST_PIN[FB_FOOT[sx]].y, knee.y + 0.08, lift), lerp(ANKLE_Z, knee.z - 0.40, lift)))
        pins[FB_FOOT[sx]] = Pin(pos, rot(X, 25 * lift), knee + Vector((0, -0.6, 0.2)))
        # The opposite arm drives forward with the knee, elbow bent.
        arm_fwd = math.sin(2 * math.pi * (t - phase))
        name = "LeftArm" if sx > 0 else "RightArm"
        fk[name] = chain(rot(Y, sx * 80), rot(X, -40 * -arm_fwd))
        fk[name.replace("Arm", "ForeArm")] = rot(Z, -sx * 80)
    return Pose(hips, rot(X, 4), fk, pins)


# --- mobility ------------------------------------------------------------------

FB_WALL_X = -0.62  # wall to the right for leg swings (the viewer looks from the left-front)


def leg_swings(t):
    # Right hand on the wall; the left leg swings forward/back, then across.
    hips = HIPS + Vector((-0.05, 0, 0.01))
    pins = {
        "RightFoot": fb_foot_rest(-1),
        "RightHand": Pin(Vector((FB_WALL_X + 0.06, 0.0, 1.30)), rot(Y, 90), Vector((FB_WALL_X + 0.2, 0.6, 1.0))),
    }
    if t < 0.5:
        a = math.sin(2 * math.pi * 2 * t)  # two swings
        thigh = rot(X, -55 * a if a > 0 else -40 * a)
        knee = rot(X, 25 + 15 * max(0.0, a))  # bent enough to clear the floor
    else:
        a = math.sin(2 * math.pi * 2 * (t - 0.5))
        thigh = chain(rot(Y, -40 * a), rot(X, -10 * abs(a)))
        knee = rot(X, 25)
    fk = {
        "LeftUpLeg": thigh,
        "LeftLeg": knee,
        # Undo the knee's pitch at the ankle so the toes don't scrape the floor.
        "LeftFoot": knee.inverted(),
        "LeftArm": rot(Y, 55),
        "Spine": rot(X, -3),
    }
    return Pose(hips, Quaternion(), fk, pins)


def arm_circles(t):
    # Small circles growing and shrinking, forward then backward.
    half = 0 if t < 0.5 else 1
    u = (t % 0.5) * 2
    r = 6 + 10 * math.sin(math.pi * u)
    phi = (1 if half == 0 else -1) * 2 * math.pi * 3 * u
    e, d = 8 + r * math.sin(phi), r * math.cos(phi)
    fk = {
        "LeftArm": chain(rot(Y, e), rot(Z, -d)),
        "RightArm": chain(rot(Y, -e), rot(Z, d)),
    }
    return Pose(HIPS.copy(), Quaternion(), fk, {FB_FOOT[sx]: fb_foot_rest(sx, dx=0.05) for sx in (1, -1)})


def fb_stand_hands_hips():
    hips = HIPS.copy()
    pins = {FB_HAND[sx]: fb_hand_hip(hips, Quaternion(), sx) for sx in (1, -1)}
    pins.update({FB_FOOT[sx]: fb_foot_rest(sx) for sx in (1, -1)})
    return Pose(hips, Quaternion(), {}, pins)


def fb_kneel(front: int, push: float):
    """Half kneeling: foot `front` forward flat, the other knee on the floor."""
    back = -front
    knee_y = 0.22
    hips = Vector((0, knee_y - 0.04 - 0.13 * push, 0.56 - 0.04 * push))
    body = rot(X, -4 * push)  # tall chest, pelvis pushed through
    pins = {
        FB_FOOT[front]: fb_foot(Vector((front * 0.12, -0.34, ANKLE_Z)), front),
        # Back shin on the floor, toes tucked under.
        FB_FOOT[back]: Pin(
            Vector((back * 0.11, knee_y + 0.38, 0.16)),
            rot(X, -55),
            Vector((back * 0.11, knee_y - 0.3, -1.0)),
        ),
    }
    for sx in (1, -1):
        pins[FB_HAND[sx]] = fb_hand_hip(hips, body, sx)
    return Pose(hips, body, {"Neck": rot(X, -3)}, pins)


def hip_flexor_stretch(t):
    stand = fb_stand_hands_hips()
    # Each side: kneel down, pulse the hips forward twice, stand, switch.
    def side(front, u):
        if u < 0.2:
            return fb_blend(stand, fb_kneel(front, 0), ease(u / 0.2))
        if u < 0.8:
            return fb_kneel(front, smooth((u - 0.2) / 0.6 * 2 % 1.0))  # two pulses
        return fb_blend(fb_kneel(front, 0), stand, ease((u - 0.8) / 0.2))

    return side(-1, t * 2) if t < 0.5 else side(1, (t - 0.5) * 2)


def fb_hamstring(front: int, deep: float):
    back = -front
    lean = 38 + 10 * deep
    body = rot(X, lean)
    hips = Vector((0, 0.16, 0.90))
    front_pos = Vector((front * 0.11, -0.42, ANKLE_Z + 0.02))
    pins = {
        # Heel down, toes up, leg long.
        FB_FOOT[front]: Pin(front_pos, rot(X, -30), front_pos + Vector((0, -0.6, 1.2))),
        FB_FOOT[back]: fb_foot(Vector((back * 0.11, 0.12, ANKLE_Z)), back),
    }
    # Both hands rest on the front thigh, just above the knee.
    hip_j = body_point(hips, body, head(FB_FOOT[front].replace("Foot", "UpLeg")))
    on_thigh = hip_j.lerp(front_pos, 0.55) + Vector((0, 0, 0.07))
    for sx in (1, -1):
        pos = on_thigh + Vector((sx * 0.05, 0, 0))
        pins[FB_HAND[sx]] = Pin(pos, chain(rot(Z, -90 * sx), rot(X, 40)), pos + Vector((sx * 0.6, 0.2, 0.5)))
    fk = {"Spine": rot(X, -4), "Neck": rot(X, -20)}
    return Pose(hips, body, fk, pins)


def hamstring_stretch(t):
    stand = fb_stand()

    def side(front, u):
        if u < 0.2:
            return fb_blend(stand, fb_hamstring(front, 0), ease(u / 0.2))
        if u < 0.8:
            return fb_hamstring(front, smooth((u - 0.2) / 0.6))
        return fb_blend(fb_hamstring(front, 0), stand, ease((u - 0.8) / 0.2))

    return side(-1, t * 2) if t < 0.5 else side(1, (t - 0.5) * 2)


FB_WALL_Y = -0.82  # wall in front for the calf stretch


def fb_calf(back: int, deep: float):
    front = -back
    lean = 14 + 6 * deep
    body = rot(X, lean)
    hips = Vector((0, 0.02 - 0.05 * deep, 0.93))
    pins = {
        FB_FOOT[front]: fb_foot(Vector((front * 0.11, -0.28, ANKLE_Z)), front),
        # Back leg long, heel down.
        FB_FOOT[back]: Pin(Vector((back * 0.11, 0.48, ANKLE_Z)), Quaternion(), Vector((back * 0.11, -0.6, 1.4))),
    }
    for sx in (1, -1):
        pos = Vector((sx * 0.24, FB_WALL_Y + 0.08, 1.30))
        pins[FB_HAND[sx]] = Pin(pos, chain(rot(Y, -90 * sx), rot(Z, -90 * sx)), pos + Vector((sx * 0.6, 0.4, -0.5)))
    return Pose(hips, body, {"Neck": rot(X, -8)}, pins)


def fb_calf_stand():
    """Standing at the wall, hands on it."""
    hips = HIPS + Vector((0, -0.05, -0.01))
    body = rot(X, 6)
    pins = {FB_FOOT[sx]: fb_foot_rest(sx) for sx in (1, -1)}
    for sx in (1, -1):
        pos = Vector((sx * 0.24, FB_WALL_Y + 0.08, 1.30))
        pins[FB_HAND[sx]] = Pin(pos, chain(rot(Y, -90 * sx), rot(Z, -90 * sx)), pos + Vector((sx * 0.6, 0.4, -0.5)))
    return Pose(hips, body, {}, pins)


def calf_stretch(t):
    stand = fb_calf_stand()

    def side(back, u):
        if u < 0.2:
            return fb_blend(stand, fb_calf(back, 0), ease(u / 0.2))
        if u < 0.8:
            return fb_calf(back, smooth((u - 0.2) / 0.6))
        return fb_blend(fb_calf(back, 0), stand, ease((u - 0.8) / 0.2))

    # Facing a wall off to the side, so the camera sees the body, not the wall.
    pose = side(-1, t * 2) if t < 0.5 else side(1, (t - 0.5) * 2)
    return fb_yaw(pose, -90)


def pigeon_stretch(t):
    # Right shin across in front, left leg long behind; fold over and breathe.
    k = smooth(t)
    lean = 52 + 16 * k
    body = chain(rot(X, lean), rot(Z, 6))
    hips = Vector((-0.05, 0.05, 0.33 - 0.02 * k))
    pins = {
        # Front shin across the body, foot near the left hip, on its outer edge.
        "RightFoot": Pin(Vector((0.20, -0.34, 0.10)), chain(rot(Z, -80), rot(Y, 60)), Vector((-0.8, -0.6, 0.2))),
        # Back leg straight behind, top of the foot on the floor.
        "LeftFoot": Pin(Vector((0.14, 0.88, 0.095)), rot(X, 180), Vector((0.14, 0.4, -1.0))),
    }
    for sx in (1, -1):
        pos = Vector((sx * 0.20, -0.68 - 0.08 * k, 0.04))
        pins[FB_HAND[sx]] = Pin(pos, rot(Z, -90 * sx), Vector((sx * 0.25, -0.1, -1.0)))
    fk = {"Spine": rot(X, 8 * k), "Spine1": rot(X, 8 * k), "Neck": rot(X, -15)}
    return Pose(hips, body, fk, pins)


EXERCISES.update({
    "burpee": (burpee, 4.0),
    "squat_thrust": (squat_thrust, 3.0),
    "jumping_jack": (jumping_jack, 1.0),
    "squat_jack": (squat_jack, 1.2),
    "star_jump": (star_jump, 1.6),
    "skater": (skater, 2.0),
    "high_knees": (high_knees, 0.7),
    "leg_swings": (leg_swings, 4.0),
    "arm_circles": (arm_circles, 6.0),
    "hip_flexor_stretch": (hip_flexor_stretch, 12.0),
    "hamstring_stretch": (hamstring_stretch, 10.0),
    "calf_stretch": (calf_stretch, 10.0),
    "pigeon_stretch": (pigeon_stretch, 6.0),
})

PROPS["leg_swings"] = [box((FB_WALL_X - 0.05, 0, 1.0), (0.1, 1.4, 2.0))]
PROPS["calf_stretch"] = [box((FB_WALL_Y - 0.05, 0, 1.0), (0.1, 1.6, 2.0))]
