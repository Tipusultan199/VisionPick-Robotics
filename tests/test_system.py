import unittest, tempfile
import numpy as np
from visionpick.camera import calibrate, detect, wrap
from visionpick.robot import fk, ik, rz, ry, geometry, edge, clear, PlanningError, A, V
from visionpick.world import fixture, frame, layout
from visionpick.cell import run, Handshake
from image_lab import measure


class CameraTests(unittest.TestCase):
    def test_projection_and_inlier_rejection(self):
        real, c, report = fixture(17)
        self.assertEqual(report["inliers"], 31)
        self.assertLess(report["check_mm"], 0.5)
        xyz = np.array([[240, 160, 32], [390, -300, 32]])
        np.testing.assert_allclose(real.plane(real.pixels(xyz)), xyz[:, :2], atol=0.001)

    def test_planar_data_refused(self):
        with self.assertRaises(ValueError):
            calibrate(np.zeros((9, 3)), np.zeros((9, 2)))

    def test_shape(self):
        _, c, _ = fixture(7)
        with self.assertRaises(AssertionError):
            detect(np.zeros((720, 960), np.uint8), c)

    def test_detectors(self):
        real, c, _ = fixture(23)
        for gain in (0.48, 1.0):
            parts = detect(frame(real, layout(23), 23, gain), c)
            self.assertEqual(len(parts), 6)
            self.assertTrue(
                all(-355 < p["y"] < -70 and 180 < p["x"] < 540 for p in parts)
            )

    def test_offline_input(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(
                len(measure("samples/lot.png", "samples/calibration.json", d)["parts"]),
                6,
            )

    def test_period(self):
        self.assertAlmostEqual(wrap(1.3 + np.pi), 1.3)


class MotionTests(unittest.TestCase):
    def test_forward_inverse(self):
        rng = np.random.default_rng(821)
        for _ in range(150):
            p = rng.uniform([215, -300, 32, -1.5], [490, 300, 155, 1.5])
            q = ik(p)
            pos, R = fk(q)
            np.testing.assert_allclose(pos, p[:3], atol=1e-8)
            np.testing.assert_allclose(R, rz(p[3]) @ ry(np.pi), atol=1e-8)
            np.testing.assert_allclose(geometry(q[None])[0, -1], pos, atol=1e-8)

    def test_unreachable(self):
        with self.assertRaises(PlanningError):
            ik([700, 10, 20, 0])

    def test_collision(self):
        a, b = ik([330, -155, 32, 0]), ik([330, 155, 32, 0])
        _, q = edge(a, b)
        self.assertFalse(clear(q, True))

    def test_dynamics_limits(self):
        a, b = ik([330, -155, 32, 0]), ik([330, 155, 32, 0])
        dt, q = edge(a, b)
        vel = np.diff(q, axis=0) / 0.02
        self.assertTrue(np.all(abs(vel) <= V + 1e-6))
        self.assertTrue(np.all(abs(np.diff(vel, axis=0) / 0.02) <= A + 1e-6))
        self.assertAlmostEqual(dt, 0.02 * (len(q) - 1))

    def test_planned_edges(self):
        r = run(media=False)
        for m in r["moves"]:
            if m["q0"] == m["q1"]:
                continue
            dt, q = edge(np.array(m["q0"]), np.array(m["q1"]))
            self.assertTrue(clear(q, bool(m["carry"])))
            self.assertAlmostEqual(dt, m["dt"])


class CellTests(unittest.TestCase):
    def test_transaction(self):
        h = Handshake()
        h.request(1)
        self.assertFalse(h.accept(0))
        self.assertTrue(h.accept(1))
        self.assertFalse(h.accept(1))
        with self.assertRaises(ValueError):
            h.request(1)

    def test_counter_and_slots(self):
        r = run(media=False)
        self.assertEqual(r["passed"], 6)
        self.assertEqual(len({tuple(p["target"]) for p in r["rows"]}), 6)
        self.assertEqual(len({p["id"] for p in r["rows"]}), 6)

    def test_abstain(self):
        for s in ["Camera drift", "Occluded", "Blocked", "Severe dimming"]:
            r = run(42, s, media=False)
            self.assertTrue(r["fault"])
            self.assertFalse(any(m["q0"] != m["q1"] for m in r["moves"]))

    def test_recovery(self):
        for s in ["Vacuum loss", "Stale reply"]:
            r = run(42, s, media=False)
            self.assertEqual(r["passed"], 6)
            self.assertTrue(any(e["kind"] in ["Retry", "Reject"] for e in r["events"]))

    def test_slip(self):
        r = run(42, "Placement slip", media=False)
        self.assertEqual(r["passed"], 1)
        self.assertEqual(len(r["rows"]), 2)
        self.assertGreater(r["rows"][-1]["verify_mm"], 4)

    def test_paired(self):
        a, b = [run(42, method=m, media=False) for m in ["best", "medium"]]
        self.assertEqual(a["parts"], b["parts"])
        self.assertEqual(a["passed"], b["passed"])
        self.assertLess(a["duration"], b["duration"])

    def test_repeatability(self):
        self.assertEqual(run(1, media=False), run(1, media=False))
