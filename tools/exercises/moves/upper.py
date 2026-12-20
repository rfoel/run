# Prone and upper-body moves: push-up variations, dips, planks, crawls.
# Exec'd by build.py in its namespace (Pose, Pin, rot, prone, body_point, ...).

ARM = (head("LeftHand") - head("LeftArm")).length  # shoulder to wrist, ~0.55
UPLEG_MID = (head("LeftUpLeg") + head("RightUpLeg")) / 2
KNEE_MID = (head("LeftLeg") + head("RightLeg")) / 2
ANKLE_MID = (REST_PIN["LeftFoot"] + REST_PIN["RightFoot"]) / 2
HIP_TO_ANKLE = (UPLEG_MID - ANKLE_MID).length
SHIN = (head("LeftFoot") - head("LeftLeg")).length
SIDES = (("LeftHand", "LeftArm", 1), ("RightHand", "RightArm", -1))
FEET = (("LeftFoot", 1), ("RightFoot", -1))
HAND_Z = 0.045  # wrist height with the palm flat (the thumb hangs a little lower)
# TOE_Z and TOES come from build.py.


def shoulders(hips, body):
    return {h: body_point(hips, body, head(a)) for h, a, _ in SIDES}


def solve(fn, target_z, lo=0.0, hi=80.0, bone="LeftArm"):
    """Bisect a pose's single angle so a bone's head sits at target_z (z rises with the angle)."""
    for _ in range(32):
        mid = (lo + hi) / 2
        hips, body = fn(mid)
        z = body_point(hips, body, head(bone)).z
        lo, hi = (mid, hi) if z < target_z else (lo, mid)
    return (lo + hi) / 2


def finger_turn(sx, out=0.0):
    """Hand flat on the floor, fingers forward (-Y), turned `out` degrees outward."""
    return rot(Z, sx * (-90 + out))


def toe_feet(hips, body):
    return {
        f: Pin(body_point(hips, body, REST_PIN[f]), turn=body, pole=body_point(hips, body, REST_PIN[f]) + Vector((0, -0.4, -1)))
        for f, _ in FEET
    }


def reach_z(hand_z, dx=0.0, dy=0.0):
    """Shoulder height with the arm nearly straight down to a hand offset by dx, dy."""
    return hand_z + 0.97 * math.sqrt(max(ARM**2 - dx**2 - dy**2, 0.01))


# --- push-up family -------------------------------------------------------------


def push_family(toe, hand_dx=0.08, hand_dy=0.02, hand_z=HAND_Z, out=0.0, bottom_clear=0.17, pivot=prone, elbow=None, lo=0.0, hi=80.0):
    """Builds k -> (hips, body, hands) for a push-up whose hands stay planted under
    the top position's shoulders (offset by hand_dx outward / hand_dy toward the feet)."""
    top = solve(lambda a: pivot(a, toe), reach_z(hand_z, hand_dx, hand_dy), lo, hi)
    bottom = solve(lambda a: pivot(a, toe), hand_z + bottom_clear, lo, hi)
    h_top, b_top = pivot(top, toe)
    sh_top = shoulders(h_top, b_top)
    hands = {}
    for side, _, sx in SIDES:
        pos = Vector((sx * (SHOULDER_W / 2 + hand_dx), sh_top[side].y + hand_dy, hand_z))
        pole = pos + (elbow(sx) if elbow else Vector((sx * 0.5, 0.3, 0.6)))
        hands[side] = Pin(pos, turn=finger_turn(sx, out), pole=pole)

    def at(k):
        hips, body = pivot(lerp(top, bottom, k), toe)
        return hips, body, dict(hands)

    return at


def kneeling(incline_deg, knee):
    """Body straight from head to knees, face down, pivoting on the knees."""
    body = rot(X, 90 - incline_deg)
    return knee - body @ (KNEE_MID - HIPS), body


def kneel_feet(hips, body, shin_up=40.0):
    feet = {}
    for f, sx in FEET:
        k = body_point(hips, body, head("LeftLeg" if sx > 0 else "RightLeg"))
        a = math.radians(shin_up)
        pos = k + Vector((0, SHIN * math.cos(a), SHIN * math.sin(a)))
        feet[f] = Pin(pos, turn=rot(X, 180 + shin_up), pole=k + Vector((0, -0.3, -1)))
    return feet


NECK_DOWN = {"Neck": rot(X, -12), **TOES}

_knee = push_family(Vector((0, 0.32, 0.07)), pivot=kneeling, bottom_clear=0.21)


def knee_push_up(t):
    hips, body, hands = _knee(smooth(t))
    return Pose(hips, body, NECK_DOWN, {**hands, **kneel_feet(hips, body)})


BENCH_H = 0.45
_incline_toe = Vector((0, 0.75, TOE_Z + 0.02))
_incline = push_family(_incline_toe, hand_z=BENCH_H + HAND_Z, bottom_clear=0.2)
_inc_hand_y = _incline(0)[2]["LeftHand"].pos.y


def incline_push_up(t):
    hips, body, hands = _incline(smooth(t))
    return Pose(hips, body, NECK_DOWN, {**hands, **toe_feet(hips, body)})


_wide = push_family(Vector((0, 0.55, TOE_Z)), hand_dx=0.30, out=35, elbow=lambda sx: Vector((sx * 0.8, 0.0, 0.5)))


def wide_push_up(t):
    hips, body, hands = _wide(smooth(t))
    return Pose(hips, body, NECK_DOWN, {**hands, **toe_feet(hips, body)})


_diamond = push_family(
    Vector((0, 0.55, TOE_Z)),
    hand_dx=-(SHOULDER_W / 2) + 0.06,
    hand_dy=0.12,
    out=-50,
    bottom_clear=0.2,
    elbow=lambda sx: Vector((sx * 0.35, 0.8, 0.5)),
)


def diamond_push_up(t):
    hips, body, hands = _diamond(smooth(t))
    return Pose(hips, body, NECK_DOWN, {**hands, **toe_feet(hips, body)})


_std = push_family(Vector((0, 0.55, TOE_Z)))


def tap_hand(hips, body, side, sx, floor_pin, u):
    """Lifts a hand off the floor to touch the opposite shoulder, u = 0 → 1."""
    other = "RightArm" if sx > 0 else "LeftArm"
    sh = body_point(hips, body, head(other))
    # The front of the other shoulder (its outer side, from below).
    target = sh + Vector((-sx * 0.05, 0.04, -0.07))
    pos = floor_pin.pos.lerp(target, u)
    own = body_point(hips, body, head("LeftArm" if sx > 0 else "RightArm"))
    pole = own + Vector((sx * 0.6, 0.15, -0.2))
    turn = slerp(floor_pin.turn, chain(rot(Z, -90 * sx), rot(Y, 70 * sx)), u)
    return Pin(pos, turn=turn, pole=floor_pin.pole.lerp(pole, min(u * 3, 1)))


def shoulder_tap_push_up(t):
    # One rep on the first half, then a tap with each hand at the top.
    k = smooth(t * 2) if t < 0.5 else 0.0
    hips, body, hands = _std(k)
    if t >= 0.5:
        u = (t - 0.5) * 4
        side = "LeftHand" if u < 1 else "RightHand"
        sx = 1 if u < 1 else -1
        hands[side] = tap_hand(hips, body, side, sx, hands[side], smooth(u % 1))
    return Pose(hips, body, NECK_DOWN, {**hands, **toe_feet(hips, body)})


def plank_shoulder_tap(t):
    hips, body, hands = _std(0.0)
    sx = 1 if t < 0.5 else -1
    side = "LeftHand" if sx > 0 else "RightHand"
    hands[side] = tap_hand(hips, body, side, sx, hands[side], smooth((t % 0.5) * 2))
    return Pose(hips, body, NECK_DOWN, {**hands, **toe_feet(hips, body)})


def mountain_climber(t):
    hips, body, hands = _std(0.0)
    feet = toe_feet(hips, body)
    sx = 1 if t < 0.5 else -1
    side = "Left" if sx > 0 else "Right"
    u = smooth((t % 0.5) * 2)
    fk = {"Neck": rot(X, -14), **TOES}
    if u > 0.02:
        # The driving leg is FK (an IK target that close to the hip flips the
        # knee): thigh toward the chest, knee folded, foot off the floor.
        del feet[f"{side}Foot"]
        fk[f"{side}UpLeg"] = rot(X, -125 * u)
        fk[f"{side}Leg"] = rot(X, 10 + 130 * ease(u * 2))  # knee folds first
        fk[f"{side}Foot"] = rot(X, -60 * u)  # pointed, toes trailing back
        fk[f"{side}ToeBase"] = rot(X, -70 * (1 - u))
    # Hips rise a touch as the knee drives in.
    hips = hips + Vector((0, 0, 0.06 * u))
    return Pose(hips, body, fk, {**hands, **feet})


# --- pike push-up ---------------------------------------------------------------


def pike_body(hips, torso):
    """Hips high; torso tipped `torso` degrees from upright toward the floor."""
    return hips, rot(X, torso)


_pike_top_hips = Vector((0, 0.0, 0.76))
_pike_top_body = rot(X, 128)
_pike_sh = body_point(_pike_top_hips, _pike_top_body, head("LeftArm"))
_pike_hand_y = _pike_sh.y - math.sqrt(max((0.96 * ARM) ** 2 - (_pike_sh.z - HAND_Z) ** 2, 0.0))
_pike_feet = {}
for _f, _sx in FEET:
    _hj = body_point(_pike_top_hips, _pike_top_body, head("LeftUpLeg" if _sx > 0 else "RightUpLeg"))
    _dz = _hj.z - 0.17
    _pike_feet[_f] = Vector((_sx * (HIP_W / 2 + 0.03), _hj.y + math.sqrt(max((0.99 * HIP_TO_ANKLE) ** 2 - _dz**2, 0.0)), 0.17))


def pike_push_up(t):
    k = smooth(t)
    hips = _pike_top_hips + Vector((0, -0.10 * k, -0.07 * k))
    body = rot(X, 128 + 20 * k)
    hands = {}
    for side, _, sx in SIDES:
        pos = Vector((sx * (SHOULDER_W / 2 + 0.06), _pike_hand_y, HAND_Z))
        hands[side] = Pin(pos, turn=finger_turn(sx, 10), pole=pos + Vector((sx * 0.6, 0.2, 0.5)))
    feet = {}
    for f, sx in FEET:
        hj = body_point(hips, body, head("LeftUpLeg" if sx > 0 else "RightUpLeg"))
        feet[f] = Pin(_pike_feet[f], turn=rot(X, 40), pole=hj + Vector((0, -1, 0.2)))
    toes = {"LeftToeBase": rot(X, -40), "RightToeBase": rot(X, -40)}
    return Pose(hips, body, {"Neck": rot(X, -8), **toes}, {**hands, **feet})


# --- bench dip ------------------------------------------------------------------

DIP_EDGE_Y = 0.12  # the bench's front edge, behind the hips


def bench_dip(t):
    k = smooth(t)
    hips = Vector((0, DIP_EDGE_Y - 0.21, lerp(0.54, 0.24, k)))
    body = rot(X, lerp(4, 10, k))
    hands = {}
    for side, _, sx in SIDES:
        pos = Vector((sx * (SHOULDER_W / 2 - 0.02), DIP_EDGE_Y + 0.04, BENCH_H + HAND_Z))
        hands[side] = Pin(pos, turn=finger_turn(sx), pole=pos + Vector((sx * 0.15, 1.0, 0.3)))
    feet = {}
    for f, sx in FEET:
        pos = Vector((sx * (HIP_W / 2 + 0.02), -0.62, ANKLE_Z))
        feet[f] = Pin(pos, pole=pos + Vector((sx * 0.1, 0.2, 1.5)))
    return Pose(hips, body, {"Neck": rot(X, -4)}, {**hands, **feet})


# --- superman -------------------------------------------------------------------


def superman(t):
    # Lift, hold a moment at the top, lower.
    k = ease(min(1.0, smooth(t) * 1.35))
    body = rot(X, 90)
    hips = Vector((0, 0.15, 0.14 + 0.01 * k))
    fk = {
        # Arms straight overhead (ahead), palms down; lift off the floor.
        "LeftArm": chain(rot(Y, -78), rot(Z, -90), rot(X, -5 - 18 * k)),
        "RightArm": chain(rot(Y, 78), rot(Z, 90), rot(X, -5 - 18 * k)),
        "LeftForeArm": Quaternion(),
        "RightForeArm": Quaternion(),
        "Spine": rot(X, -7 * k),
        "Spine1": rot(X, -8 * k),
        "Spine2": rot(X, -8 * k),
        "Neck": rot(X, -6 * k),
        "LeftUpLeg": rot(X, 3 + 14 * k),
        "RightUpLeg": rot(X, 3 + 14 * k),
        "LeftLeg": Quaternion(),
        "RightLeg": Quaternion(),
        "LeftFoot": rot(X, 55),
        "RightFoot": rot(X, 55),
    }
    return Pose(hips, body, fk, {})


# --- side plank -----------------------------------------------------------------


def side_lying(incline_deg, ankle):
    """On the left side (head toward +X, facing -Y), pivoting on the lower ankle."""
    body = rot(Y, 90 - incline_deg)
    return ankle - body @ (REST_PIN["LeftFoot"] - HIPS), body


_side_ankle = Vector((-0.75, 0.0, 0.095))
_side_inc = solve(lambda a: side_lying(a, _side_ankle), 0.36)


def side_plank(t):
    breath = smooth(t)
    hips, body = side_lying(_side_inc + 0.6 * breath, _side_ankle)
    sh = body_point(hips, body, head("LeftArm"))
    # Forearm on the floor pointing forward, elbow under the shoulder.
    pos = Vector((sh.x + 0.02, sh.y - 0.25, 0.05))
    hand = Pin(pos, turn=rot(Z, -90), pole=Vector((sh.x + 0.15, sh.y + 0.15, -1.0)))
    feet = {
        f: Pin(body_point(hips, body, REST_PIN[f]), turn=body, pole=body_point(hips, body, REST_PIN[f]) + body @ Vector((0, -1, 0.3)))
        for f, _ in FEET
    }
    fk = {
        # Top arm straight up to the ceiling.
        "RightArm": rot(Z, 0),
        "RightForeArm": Quaternion(),
        "Spine1": rot(Y, -1.0 * breath),
        "Neck": rot(Y, -6),
    }
    return Pose(hips, body, fk, {"LeftHand": hand, **feet})


# --- bear crawl -----------------------------------------------------------------

BEAR_HIPS = Vector((0, 0.30, 0.575))
BEAR_BODY = rot(X, 98)


def step_cycle(p, amp=0.07, lift=0.06, swing=0.3):
    """In-place walking: (dy, dz) of a limb at phase p; swings forward, slides back."""
    p %= 1.0
    if p < swing:
        s = p / swing
        return lerp(amp, -amp, ease(s)), lift * math.sin(math.pi * s)
    s = (p - swing) / (1 - swing)
    return lerp(-amp, amp, s), 0.0


def bear_crawl(t):
    hips = BEAR_HIPS + Vector((0, 0, 0.012 * math.cos(4 * math.pi * t)))
    body = BEAR_BODY
    sh = shoulders(BEAR_HIPS, body)
    phase = {"LeftHand": 0.0, "RightFoot": 0.0, "RightHand": 0.5, "LeftFoot": 0.5}
    pins = {}
    for side, _, sx in SIDES:
        dy, dz = step_cycle(t + phase[side])
        pos = Vector((sx * (SHOULDER_W / 2 + 0.03), sh[side].y + dy, HAND_Z + dz))
        pins[side] = Pin(pos, turn=finger_turn(sx), pole=pos + Vector((sx * 0.2, 0.8, 0.3)))
    for f, sx in FEET:
        dy, dz = step_cycle(t + phase[f])
        hj = body_point(BEAR_HIPS, body, head("LeftUpLeg" if sx > 0 else "RightUpLeg"))
        pos = Vector((sx * (HIP_W / 2 + 0.02), hj.y + 0.40 + dy, TOE_Z + 0.01 + dz))
        pins[f] = Pin(pos, turn=rot(X, 80), pole=hj + Vector((sx * 0.1, -0.6, -1.0)))
    fk = {"Neck": rot(X, -20), **TOES}
    return Pose(hips, body, fk, pins)


# --- inchworm -------------------------------------------------------------------

_iw_toe = Vector((0, ANKLE_MID.y - 0.10, TOE_Z))
_iw_plank_inc = solve(lambda a: prone(a, _iw_toe), reach_z(HAND_Z, 0.08, 0.02))
_iw_plank_hips, _iw_plank_body = prone(_iw_plank_inc, _iw_toe)
_iw_plank_hj = body_point(_iw_plank_hips, _iw_plank_body, UPLEG_MID)
_iw_phi_end = math.degrees(math.atan2(_iw_plank_hj.z - _iw_toe.z, _iw_toe.y - _iw_plank_hj.y))
_iw_theta_end = 90 - _iw_plank_inc
_iw_plank_sh = shoulders(_iw_plank_hips, _iw_plank_body)
FOLD_THETA = 150


def inchworm_body(fold, walk):
    """fold 0→1: stand to forward fold; walk 0→1: fold to plank."""
    theta = lerp(0, FOLD_THETA, ease(fold)) if walk <= 0 else lerp(FOLD_THETA, _iw_theta_end, walk)
    phi = lerp(90, 93, ease(fold)) if walk <= 0 else lerp(93, _iw_phi_end, walk)
    ankle = ANKLE_MID.lerp(_iw_toe, walk)
    legs = HIP_TO_ANKLE * (1 - 0.03 * math.sin(math.pi * min(1, fold + walk)))  # soft knees mid-way
    a = math.radians(phi)
    body = rot(X, theta)
    hj = ankle + Vector((0, -legs * math.cos(a), legs * math.sin(a)))
    hips = hj + body @ (HIPS - UPLEG_MID)
    return hips, body, ankle


def _hang(hips, body):
    out = {}
    for side, _, sx in SIDES:
        sh = body_point(hips, body, head("LeftArm" if sx > 0 else "RightArm"))
        drop = min(ARM * 0.97, sh.z - HAND_Z)
        out[side] = Vector((sh.x + sx * 0.02, sh.y, sh.z - drop))
    return out


_iw_fold_hands = _hang(*inchworm_body(1.0, 0.0)[:2])


def hand_steps(w, lead):
    """Each hand walks in 3 steps; the right hand steps half a step after the left."""
    n = 3
    x = w * n - (0.5 if not lead else 0.0)
    i = math.floor(x)
    s = x - i
    move = ease(min(s * 2, 1.0))  # step in the first half of each slot
    prog = (min(max(i, 0), n) + (move if 0 <= i < n else 0)) / n
    lift = 0.05 * math.sin(math.pi * min(s * 2, 1.0)) if 0 <= i < n else 0.0
    return min(prog, 1.0), lift


def inchworm(t):
    u = t * 2 if t < 0.5 else (1 - t) * 2  # out and back, mirrored
    fold = min(u / 0.3, 1.0)
    w_raw = min(max((u - 0.3) / 0.6, 0.0), 1.0)
    progs = {}
    for side, _, sx in SIDES:
        # Stretch the walk so the trailing hand finishes too.
        progs[side] = hand_steps(w_raw * (1 + 0.5 / 3), lead=sx > 0)
    w = (progs["LeftHand"][0] + progs["RightHand"][0]) / 2
    hips, body, ankle = inchworm_body(fold, w if w_raw > 0 else 0.0)
    pins = {}
    if w_raw <= 0:
        hang = _hang(hips, body)
    for side, _, sx in SIDES:
        if w_raw <= 0:
            pos = hang[side]
        else:
            p, lift = progs[side]
            end = Vector((sx * (SHOULDER_W / 2 + 0.08), _iw_plank_sh[side].y + 0.02, HAND_Z))
            pos = _iw_fold_hands[side].lerp(end, p) + Vector((0, 0, lift))
        pole = body_point(hips, body, head("LeftArm" if sx > 0 else "RightArm")) + body @ Vector((sx * 0.3, 0.6, 0))
        turn = slerp(rot(Z, 0), finger_turn(sx), min(1.0, fold * 1.5)) if w_raw <= 0 else finger_turn(sx)
        if w_raw <= 0 and fold < 0.6:
            turn = Quaternion()
        pins[side] = Pin(pos, turn=turn, pole=pole)
    foot_turn = slerp(Quaternion(), _iw_plank_body, w)
    for f, sx in FEET:
        pos = Vector((REST_PIN[f].x, ankle.y, ankle.z))
        pins[f] = Pin(pos, turn=foot_turn, pole=pos + Vector((0, -1, 0.5)))
    spine = 10 * math.sin(math.pi * min(1.0, fold + w * 0.0)) * (1 - w)
    fk = {
        "Spine": rot(X, spine),
        "Spine1": rot(X, spine),
        "Neck": rot(X, -10 * w),
        # Up onto bent toes as the body lowers into the plank.
        "LeftToeBase": rot(X, -70 * min(1.0, w * 2)),
        "RightToeBase": rot(X, -70 * min(1.0, w * 2)),
    }
    return Pose(hips, body, fk, pins)


# Thumbs in line with the palm: at rest they hang below it, through the floor
# whenever a hand is flat.
THUMBS = {"LeftHandThumb1": rot(X, -50), "RightHandThumb1": rot(X, -50)}


def with_thumbs(fn):
    def pose(t):
        p = fn(t)
        p.fk = {**THUMBS, **p.fk}
        return p

    return pose


EXERCISES.update({
    "knee_push_up": (with_thumbs(knee_push_up), 2.2),
    "incline_push_up": (with_thumbs(incline_push_up), 2.2),
    "wide_push_up": (with_thumbs(wide_push_up), 2.2),
    "diamond_push_up": (with_thumbs(diamond_push_up), 2.2),
    "pike_push_up": (with_thumbs(pike_push_up), 2.4),
    "shoulder_tap_push_up": (with_thumbs(shoulder_tap_push_up), 4.0),
    "bench_dip": (with_thumbs(bench_dip), 2.2),
    "superman": (with_thumbs(superman), 3.0),
    "plank_shoulder_tap": (with_thumbs(plank_shoulder_tap), 2.4),
    "side_plank": (with_thumbs(side_plank), 4.0),
    "mountain_climber": (with_thumbs(mountain_climber), 1.2),
    "bear_crawl": (with_thumbs(bear_crawl), 2.0),
    "inchworm": (with_thumbs(inchworm), 9.0),
})

PROPS["incline_push_up"] = [box((0, _inc_hand_y - 0.20, BENCH_H / 2), (1.1, 0.48, BENCH_H))]
PROPS["bench_dip"] = [box((0, DIP_EDGE_Y + 0.22, BENCH_H / 2), (0.75, 0.44, BENCH_H))]
