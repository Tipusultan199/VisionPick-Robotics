"""Eye-to-hand camera. Millimetres in robot base coordinates, pixels (u,v) in images."""

import cv2 as cv
import numpy as np

K = np.array([[940.0, 0, 480], [0, 940.0, 360], [0, 0, 1]])
D = np.array([-0.09, 0.025, 0.0005, -0.0003, 0.0])
H = 32.0
COLORS = {"Azure": (227, 143, 34), "Amber": (26, 154, 245), "Mint": (119, 193, 20)}
NAMES = list(COLORS)


def wrap(a):
    return (a + np.pi / 2) % np.pi - np.pi / 2


class Camera:
    def __init__(self, r, t, k=K, d=D):
        self.r = np.array(r, float).reshape(3, 1)
        self.t = np.array(t, float).reshape(3, 1)
        self.R = cv.Rodrigues(self.r)[0]
        self.k, self.d = k, d
        self.center = (-self.R.T @ self.t).ravel()

    def pixels(self, xyz):
        return cv.projectPoints(
            np.asarray(xyz, float).reshape(-1, 3), self.r, self.t, self.k, self.d
        )[0].reshape(-1, 2)

    def plane(self, uv, z=H):
        xy = cv.undistortPoints(
            np.asarray(uv, float).reshape(-1, 1, 2), self.k, self.d
        ).reshape(-1, 2)
        rays = np.c_[xy, np.ones(len(xy))] @ self.R
        depth = (z - self.center[2]) / rays[:, 2]
        if np.any(depth <= 0):
            raise ValueError("Plane behind camera")
        return (self.center + rays * depth[:, None])[:, :2]


def calibrate(xyz, uv, k=K, d=D):
    xyz, uv = np.asarray(xyz, float), np.asarray(uv, float)
    if (
        len(xyz) < 8
        or xyz.shape != (len(uv), 3)
        or uv.shape != (len(xyz), 2)
        or np.linalg.matrix_rank(xyz - xyz.mean(0)) < 3
    ):
        raise ValueError("Supply at least eight noncoplanar 3D to 2D correspondences")
    ok, r, t, inliers = cv.solvePnPRansac(
        xyz,
        uv,
        k,
        d,
        reprojectionError=1.5,
        iterationsCount=150,
        flags=cv.SOLVEPNP_EPNP,
    )
    if not ok or len(inliers) < 0.8 * len(xyz):
        raise ValueError("Insufficient calibration consensus")
    ids = inliers.ravel()
    r, t = cv.solvePnPRefineLM(xyz[ids], uv[ids], k, d, r, t)
    cam = Camera(r, t, k, d)
    rmse = np.sqrt(np.mean(np.sum((cam.pixels(xyz[ids]) - uv[ids]) ** 2, axis=1)))
    if rmse > 0.8 or cam.center[2] < H:
        raise ValueError("Calibration rejected")
    return cam, dict(inliers=len(ids), fit_px=float(rmse))


def detect(image, cam):
    """No part list or simulator metadata accepted here."""
    assert image.ndim == 3 and image.shape[2] == 3 and image.dtype == np.uint8
    hsv = cv.cvtColor(image, cv.COLOR_BGR2HSV)
    found = []
    for name, (lo, hi) in zip(NAMES, [(93, 122), (10, 28), (58, 85)]):
        mask = cv.inRange(hsv, (lo, 105, 48), (hi, 255, 255))
        mask = cv.morphologyEx(mask, cv.MORPH_OPEN, np.ones((3, 3), np.uint8))
        for contour in cv.findContours(mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[
            0
        ]:
            if cv.contourArea(contour) < 300:
                continue
            pts = cam.plane(contour.reshape(-1, 2)).astype("float32")
            rect = cv.minAreaRect(pts)
            (x, y), (w, h), _ = rect
            lengths = sorted([w, h])
            fill = cv.contourArea(pts) / max(1, w * h)
            if not (27 < lengths[0] < 38 and 48 < lengths[1] < 61 and fill > 0.88):
                continue
            box = cv.boxPoints(rect)
            edges = np.roll(box, -1, axis=0) - box
            dx, dy = edges[np.argmax(np.linalg.norm(edges, axis=1))]
            found.append(
                dict(
                    name=name,
                    x=x,
                    y=y,
                    a=float(wrap(np.arctan2(float(dy), float(dx)))),
                    fill=round(fill, 3),
                )
            )
    return found


def annotate(frame, cam, found):
    out = frame.copy()
    for p in found:
        x, y, a = p["x"], p["y"], p["a"]
        uv = (
            cam.pixels([[x, y, H], [x + 22 * np.cos(a), y + 22 * np.sin(a), H]])
            .round()
            .astype(int)
        )
        u, v = uv[0]
        cv.circle(out, (u, v), 33, (227, 251, 254), 1, cv.LINE_AA)
        cv.arrowedLine(out, tuple(uv[0]), tuple(uv[1]), (255, 255, 255), 2, cv.LINE_AA)
        cv.putText(
            out,
            p["name"].upper(),
            (u - 28, v - 38),
            cv.FONT_HERSHEY_SIMPLEX,
            0.44,
            (243, 250, 255),
            1,
            cv.LINE_AA,
        )
    return out
