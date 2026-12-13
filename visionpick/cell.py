"""Cell execution and commissioning traces. No hardware interfaces."""

from collections import Counter
import base64, cv2 as cv, numpy as np
from .camera import detect, annotate, NAMES, H, wrap
from .robot import HOME, ik, path, edge, clear, PlanningError, BLOCK
from .world import fixture, layout, frame, nearest, errors

SCENARIOS = [
    "Nominal",
    "Dim light",
    "Occluded",
    "Vacuum loss",
    "Stale reply",
    "Blocked",
    "Placement slip",
    "Camera drift",
    "Severe dimming",
]


def jpeg(im):
    return (
        "data:image/jpeg;base64,"
        + base64.b64encode(
            cv.imencode(".jpg", im, [cv.IMWRITE_JPEG_QUALITY, 88])[1]
        ).decode()
    )


class Handshake:
    def __init__(self):
        self.pending = None
        self.last = 0

    def request(self, n):
        if self.pending is not None or n <= self.last:
            raise ValueError("Invalid request")
        self.pending = n

    def accept(self, n):
        if n != self.pending or n is None:
            return False
        self.last = n
        self.pending = None
        return True


def run(seed=42, scenario="Nominal", method="best", media=True):
    if (
        scenario not in SCENARIOS
        or method not in ("best", "fixed", "medium", "direct")
        or not 0 <= seed <= 99999
    ):
        raise ValueError("Invalid setup")
    truth, cam, stats = fixture(seed)
    parts = layout(seed)
    start = [dict(p) for p in parts]
    light = (
        0.24
        if scenario == "Severe dimming"
        else 0.48
        if scenario == "Dim light"
        else 1.0
    )
    if scenario == "Camera drift":
        truth.t[0] += 13
    raw = frame(truth, parts, seed, light, scenario == "Occluded")
    found = detect(raw, cam)
    photos = [jpeg(annotate(raw, cam, found))] if media else []
    block = BLOCK.copy()
    if scenario == "Blocked":
        block[:] = [[150, -48, 0], [670, 48, 650]]
    seq = Handshake()
    events = []
    moves = []
    rows = []
    slots = Counter()
    q = ik(HOME)
    t = 0.0
    current = HOME
    fault = ""
    retries = 0
    replans = 0

    def log(k, msg):
        events.append(dict(t=round(t, 3), kind=k, text=msg))

    def advance(duration, label, goal=None, item=0):
        nonlocal t, q
        if goal is None:
            goal = q
        moves.append(
            dict(
                t=round(t, 4),
                dt=round(duration, 4),
                q0=q.tolist(),
                q1=goal.tolist(),
                stage=label,
                carry=item,
            )
        )
        q = goal
        t += duration

    def execute(route, stage, carry=0):
        for duration, points in route[2]:
            advance(duration, stage, points[-1], carry)

    log("Vision", f"{len(found)} / 6 accepted contours")
    advance(0.45, "Inspect")
    # Fixed reference fiducials are independent of the calibration fit.
    refs = np.array([[187, -330, 0], [515, -330, 0], [515, 331, 0], [187, 331, 0]])
    stats["drift_px"] = float(
        np.max(np.linalg.norm(truth.pixels(refs) - cam.pixels(refs), axis=1))
    )
    if stats["drift_px"] > 2:
        fault = "Reference drift exceeds 2 px"
    if Counter(d["name"] for d in found) != Counter(NAMES * 2):
        fault = "Incomplete lot • inspection required"
    remaining = list(found)
    verified = []
    while remaining and not fault:
        tx = len(rows) + 1

        def rank(d):
            return (np.hypot(d["x"] - current[0], d["y"] - current[1]), d["x"])

        d = min(remaining, key=rank)
        remaining.remove(d)
        pick = np.array([d["x"], d["y"], H, d["a"]])
        dest = np.array(
            [
                235.0 + 121 * NAMES.index(d["name"]),
                143.0 + 138 * slots[d["name"]],
                H,
                0.0,
            ]
        )
        obstacles = [[z["x"], z["y"]] for z in remaining] + verified
        depart = obstacles
        try:
            approach = path(current, pick, False, block, depart, method)
            transfer = path(pick, dest, True, block, obstacles, method)
            up = ik([dest[0], dest[1], 93, 0])
            retreat = edge(ik(dest), up)
            if not clear(retreat[1], False, block, obstacles):
                raise PlanningError("Retreat blocked")
        except PlanningError as ex:
            fault = str(ex)
            break
        label = transfer[1]
        if label != "Direct":
            replans += 1
        log("Plan", f"#{tx} {d['name']} / {label}")
        seq.request(tx)
        if scenario == "Stale reply" and tx == 2:
            if not seq.accept(tx - 1):
                log("Reject", "Ignored stale ACK 1")
            advance(0.45, "Wait ACK")
        if not seq.accept(tx):
            raise RuntimeError("ACK mismatch")
        advance(0.16, "ACK")
        execute(approach, "Approach")
        # Only now match the estimated contact to a physical part in the world.
        obj = nearest(parts, d)
        err, ang = errors(obj, d)
        advance(0.22, "Grip")
        if scenario == "Vacuum loss" and tx == 2:
            retries += 1
            log("Retry", "Pressure low • release and reacquire")
            advance(0.55, "Regrip")
        if err > 4 or ang > 6 or obj["y"] > 0:
            fault = "Contact outside grasp tolerance"
            break
        offset = np.array([obj["x"] - d["x"], obj["y"] - d["y"]])
        rot = np.array(
            [[np.cos(d["a"]), np.sin(d["a"])], [-np.sin(d["a"]), np.cos(d["a"])]]
        )
        delta = rot @ offset + np.random.default_rng(seed * 100 + tx).normal(0, 0.45, 2)
        if scenario == "Placement slip" and tx == 2:
            delta[0] += 12
        execute(transfer, "Transfer", obj["id"])
        obj.update(
            x=float(dest[0] + delta[0]),
            y=float(dest[1] + delta[1]),
            a=float(wrap(obj["a"] - d["a"])),
        )
        release = round(t, 4)
        advance(0.18, "Release")
        advance(retreat[0], "Retract", up)
        check = frame(truth, parts, seed + tx, light)
        seen = detect(check, cam)
        targets = [e for e in seen if e["name"] == d["name"] and e["y"] > 0]
        goal = dict(x=dest[0], y=dest[1], a=0.0)
        residual, angle = (
            errors(nearest(targets, goal), goal) if targets else (999, 999)
        )
        valid = residual <= 4 and angle <= 6
        advance(0.29, "Verify")
        if media:
            photos.append(jpeg(annotate(check, cam, seen)))
        rows.append(
            dict(
                id=obj["id"],
                tx=tx,
                name=d["name"],
                route=label,
                pick_mm=err,
                pick_deg=ang,
                place_mm=float(np.linalg.norm(delta)),
                verify_mm=residual,
                valid=valid,
                release=release,
                time=round(t, 4),
                x=obj["x"],
                y=obj["y"],
                a=obj["a"],
                target=dest[:2].tolist(),
            )
        )
        log("Pass" if valid else "Hold", f"#{tx} residual {residual:.2f} mm")
        if not valid:
            fault = "Placement verification failed"
            break
        slots[d["name"]] += 1
        verified.append([dest[0], dest[1]])
        current = np.array([dest[0], dest[1], 93, 0.0])
    if fault:
        log("Hold", fault)
    else:
        log("Done", "Lot complete")
    return dict(
        seed=seed,
        scenario=scenario,
        method=method,
        parts=start,
        stats=stats,
        detected=len(found),
        moves=moves,
        rows=rows,
        events=events,
        photos=photos,
        block=block.tolist(),
        duration=round(t, 4),
        fault=fault,
        retries=retries,
        replans=replans,
        passed=sum(r["valid"] for r in rows),
    )
