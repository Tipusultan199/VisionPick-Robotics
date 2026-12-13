"""Six revolute axes. Analytic elbow-up solution for downward planar grasps."""

import numpy as np

BASE, L1, L2, TOOL = 148.0, 345.0, 305.0, 110.0
LIMIT = np.radians(
    [[-145, 145], [-15, 145], [-160, -8], [-180, 180], [10, 179], [-210, 210]]
)
V = np.radians([110, 95, 110, 160, 130, 210])
A = np.radians([220, 190, 220, 320, 260, 420])
BLOCK = np.array([[300, -32, 0], [440, 32, 158]], float)
HOME = np.array([270.0, -120, 178, 0])


class PlanningError(ValueError):
    pass


def rz(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def ry(a):
    c, s = np.cos(a), np.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def fk(q):
    a, b, c, u, v, w = q
    p = np.array([0, 0, BASE])
    e = p + rz(a) @ ry(-b) @ np.array([L1, 0, 0])
    R = rz(a) @ ry(-b - c)
    wrist = e + R @ np.array([L2, 0, 0])
    R = R @ rz(u) @ ry(v) @ rz(w)
    return wrist + TOOL * R[:, 2], R


def ik(p):
    x, y, z, yaw = p
    a = np.arctan2(y, x)
    r = np.hypot(x, y)
    h = z + TOOL - BASE
    cos_c = (r * r + h * h - L1 * L1 - L2 * L2) / (2 * L1 * L2)
    if abs(cos_c) > 1:
        raise PlanningError("Outside reach")
    c = -np.arccos(cos_c)
    b = np.arctan2(h, r) - np.arctan2(L2 * np.sin(c), L1 + L2 * np.cos(c))
    q = np.array([a, b, c, 0, np.pi + b + c, a - yaw])
    if np.any(q < LIMIT[:, 0]) or np.any(q > LIMIT[:, 1]):
        raise PlanningError("Joint limit")
    return q


def geometry(q):
    # Batched FK on the q4=0 branch used by this planner.
    a, b, c, u, v, w = q.T
    assert np.all(u == 0)

    def offset(r, h):
        return np.column_stack([r * np.cos(a), r * np.sin(a), h])

    shoulder = np.broadcast_to([0.0, 0.0, BASE], (len(a), 3))
    elbow = shoulder + offset(L1 * np.cos(b), L1 * np.sin(b))
    wrist = elbow + offset(L2 * np.cos(b + c), L2 * np.sin(b + c))
    tcp = wrist + offset(TOOL * np.sin(v - b - c), TOOL * np.cos(v - b - c))
    return np.stack([shoulder, elbow, wrist, tcp], axis=1)


def edge(a, b):
    dq = np.abs(b - a)
    # Bounds for quintic smoothstep with zero endpoint velocity and acceleration.
    duration = max(
        0.12, float(np.max(1.875 * dq / V)), float(np.max(np.sqrt(5.774 * dq / A)))
    )
    n = max(2, int(np.ceil(duration / 0.02)))
    t = np.linspace(0, 1, n + 1)[:, None]
    return n * 0.02, a + (b - a) * (t**3 * (10 - 15 * t + 6 * t * t))


def clear(q, loaded=False, block=BLOCK, others=()):
    links = geometry(q)
    tip = links[:, 3]
    if np.min(tip[:, 2]) < (31.999 if loaded else 0):
        return False
    if np.min(links[:, :3, 2]) < 30:
        return False
    # Exact line vs expanded AABB for each sampled configuration.
    starts = links[:, :3, :]
    delta = links[:, 1:, :] - starts
    inv = 1 / np.where(abs(delta) < 1e-10, 1e-10, delta)
    margin = np.array([31, 28, 19])[:, None]
    a = (block[0] - margin - starts) * inv
    b = (block[1] + margin - starts) * inv
    if np.any(
        np.maximum(0, np.minimum(a, b).max(2)) <= np.minimum(1, np.maximum(a, b).min(2))
    ):
        return False
    if loaded and np.any(
        np.all(
            (tip >= block[0] - [34, 34, 0]) & (tip <= block[1] + [34, 34, 35]), axis=1
        )
    ):
        return False
    low = tip[tip[:, 2] < (69 if loaded else 36)]
    if len(others) and len(low):
        if np.any(
            np.linalg.norm(low[:, None, :2] - np.asarray(others)[None, :, :], axis=2)
            < (66 if loaded else 47)
        ):
            return False
    return True


def path(p1, p2, loaded=False, block=BLOCK, others=(), method="best"):
    start, end = ik(p1), ik(p2)
    candidates = [("Direct", [])]
    for z in [100.0, 211.0, 253.0]:
        candidates.append(
            ("Lift " + str(int(z)), [[*p1[:2], z, p1[3]], [*p2[:2], z, p2[3]]])
        )
    candidates.append(
        (
            "Bypass",
            [
                [*p1[:2], 110, p1[3]],
                [205, -95, 110, 0],
                [205, 95, 110, 0],
                [*p2[:2], 110, p2[3]],
            ],
        )
    )
    options = []
    for label, waypoints in candidates:
        if method == "direct" and label != "Direct":
            continue
        if method == "fixed" and label != "Lift 253":
            continue
        if method == "medium" and label != "Lift 211":
            continue
        try:
            qs = [start] + [ik(p) for p in waypoints] + [end]
        except PlanningError:
            continue
        edges = [edge(a, b) for a, b in zip(qs, qs[1:])]
        cost = sum(t for t, _ in edges)
        options.append((cost, label, edges))
    for cost, label, edges in sorted(options, key=lambda x: x[0]):
        if clear(np.concatenate([q for _, q in edges]), loaded, block, others):
            return cost, label, edges
    raise PlanningError("No admissible route")
