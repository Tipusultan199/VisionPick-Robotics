"""Synthetic fixture, imaging and physical outcome oracle. Imported only by the simulator."""

import numpy as np
import cv2 as cv
from .camera import Camera, H, COLORS, NAMES, calibrate, wrap


def fixture(seed):
    rng = np.random.default_rng(seed + 30000)
    # Camera optical axis points down. Image right is +Y, image down is +X.
    R = cv.Rodrigues(np.array([0.065, -0.045, 0.022]))[0] @ np.array(
        [[0.0, 1, 0], [1, 0, 0], [0, 0, -1]]
    )
    center = np.array([355.0, 0.0, 960.0])
    truth = Camera(cv.Rodrigues(R)[0], -R @ center)
    xyz = np.array(
        [
            [x, y, z]
            for x in (110, 270, 430, 590)
            for y in (-380, -130, 130, 380)
            for z in (0, 90)
        ],
        float,
    )
    uv = truth.pixels(xyz) + rng.normal(0, 0.18, (len(xyz), 2))
    uv[2] += [17, -12]
    estimate, stats = calibrate(xyz, uv)
    hold = np.c_[rng.uniform(175, 540, 40), rng.uniform(-350, 350, 40), np.full(40, H)]
    error = estimate.plane(truth.pixels(hold)) - hold[:, :2]
    stats["check_mm"] = float(np.sqrt(np.mean(np.sum(error**2, axis=1))))
    return truth, estimate, stats


def layout(seed):
    rng = np.random.default_rng(seed)
    names = rng.permutation(NAMES * 2)
    return [
        dict(
            id=i + 1,
            name=str(names[i]),
            x=float(x + rng.uniform(-20, 20)),
            y=float(y + rng.uniform(-18, 18)),
            a=float(rng.uniform(-1.55, 1.55)),
        )
        for i, (x, y) in enumerate(
            ((x, y) for x in [235, 356, 477] for y in [-282, -139])
        )
    ]


def frame(cam, parts, seed, light=1.0, occlude=False):
    rng = np.random.default_rng(seed + 1000)
    out = np.full((720, 960, 3), (53, 46, 39), np.uint8)

    def polygon(points, color):
        cv.fillConvexPoly(
            out, cam.pixels(points).round().astype(np.int32), color, cv.LINE_AA
        )

    for y0, y1 in [(-365, -67), (67, 365)]:
        polygon([[159, y0, 0], [553, y0, 0], [553, y1, 0], [159, y1, 0]], (89, 81, 71))
    for x in range(175, 550, 25):
        for y in range(-350, 351, 25):
            cv.circle(
                out,
                tuple(cam.pixels([[x, y, 0]])[0].astype(int)),
                1,
                (125, 116, 105),
                -1,
            )
    for p in parts:
        a = p["a"]
        corners = np.array([[-27, -16], [27, -16], [27, 16], [-27, 16]]) @ np.array(
            [[np.cos(a), np.sin(a)], [-np.sin(a), np.cos(a)]]
        ) + [p["x"], p["y"]]
        polygon(np.c_[corners + 4, np.zeros(4)], (39, 34, 30))
        polygon(np.c_[corners, np.full(4, H)], COLORS[p["name"]])
    if occlude:
        p = parts[0]
        u, v = cam.pixels([[p["x"], p["y"], H]])[0].astype(int)
        cv.rectangle(out, (u - 40, v - 40), (u + 40, v + 40), (86, 85, 82), -1)
    noise = rng.normal(0, 2, (720, 960, 1)).astype("float32")
    return cv.GaussianBlur(
        np.clip(out.astype("float32") * light + noise, 0, 255).astype("uint8"),
        (3, 3),
        0.68,
    )


def nearest(parts, p):
    return min(parts, key=lambda q: np.hypot(q["x"] - p["x"], q["y"] - p["y"]))


def errors(p, q):
    return float(np.hypot(p["x"] - q["x"], p["y"] - q["y"])), float(
        abs(np.degrees(wrap(p["a"] - q["a"])))
    )
