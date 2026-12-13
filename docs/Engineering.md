# Engineering design and audit guide

## Architecture and data boundaries

| Module | Responsibility | Interface |
|---|---|---|
| world.py | Sample lot, render synthetic frames and score outcomes | True poses remain inside simulation and scoring |
| camera.py | Estimate camera extrinsics and detect parts | 3D jig points, image pixels, BGR array |
| robot.py | Inverse/forward kinematics, timing and sampled path checks | Base-frame poses and joint vectors |
| cell.py | Match requests, execute moves, simulate grip and verification | Ordered moves, decision events, images and results |
| app.py and web/ | Local HTTP endpoint and Three.js trace viewer | GET /simulate?seed=42&scenario=Nominal&method=best |
| image_lab.py | Offline calibrated-image measurement | JSON calibration, image file, JSON poses and overlay |
| plc/FB_VisionPick.st | Separate request and result supervisor example | Boolean levels, positive transaction IDs, 20 ms task |

The planner receives measured poses, nominal slot centers and known fixture dimensions. Initial synthetic part coordinates are used for rendering and later contact assessment. The simulator maps a selected target to the nearest physical part after approach. This is a simplified contact model. No learned model, dataset split or training step is involved. The initial lot is static. The system keeps its original detections for remaining objects and uses new frames only to verify completed placements. It cannot track a moving conveyor.

## Frames, calibration and image processing

- Robot base axes use millimetres. Z points up. Negative Y is the source tray. Angles in controller JSON are radians. The screen and error columns show degrees. Joint arrays have shape (samples, 6) and link arrays have shape (samples, 4, 3).
- Images have shape (720, 960, 3) in uint8 BGR order. Points are (u, v) in pixels. A pixel at (u, v) is accessed as image[v, u]. The browser maps base coordinates (x,y,z) to Three.js (y,z,x).
- A fixed overhead camera has known intrinsics and distortion. Estimate the base-to-camera transformation Xc = R Xb + t with PnP RANSAC and iterative refinement. The simulator supplies 32 noisy jig correspondences at two heights with one injected outlier. Require at least 80% consensus and inlier reprojection RMSE at most 0.8 pixels.
- Independent check RMSE uses 40 additional synthetic points on the 32 mm top plane. Their projected test pixels are ideal. This checks geometry and understates real-world uncertainty. The drift gate uses four simulated reference positions with a 2 pixel limit. No physical hand-eye jig, fiducial extraction or intrinsic calibration is claimed.
- Undistort contour pixels. Transform rays into the base frame using R transpose. Intersect with Z = 32 mm using camera center C = −Rᵀt. Reject rays behind the camera.
- HSV windows and a morphological opening isolate three colors. A minimum-area rectangle in base coordinates gives the center, long axis and yaw modulo 180 degrees. Accept contours with sufficient fill, area and measured dimensions. The task assumes two parts per class. A count mismatch prevents motion.
- To try another offline image, run python image_lab.py --image sample.png --config calibration.json --output measured. Match the supplied schema, pixel resolution, 54 × 32 mm part dimensions, 32 mm top height and color windows. Supply your own camera matrix, distortion and at least eight noncoplanar base-to-pixel pairs. An uncalibrated phone image is insufficient.

## Kinematics and time scaling

The shoulder center is 148 mm above the base. Upper arm, forearm and tool lengths are 345, 305 and 110 mm. The rotation chain is Rz(q1) Ry(-q2-q3) Rz(q4) Ry(q5) Rz(q6). A planar target has rotation Rz(yaw) Ry(pi). The analytic elbow-up branch fixes q4 = 0, takes the negative arccosine solution for q3 and sets q5 = pi + q2 + q3 and q6 = q1 - yaw. The model has six revolute joints but the task uses a constrained top-down pose family. It is not a general six-degree-of-freedom solver.

Edges use s(u) = 10u³ − 15u⁴ + 6u⁵ on normalized time. The duration is the largest required by any joint using the velocity factor 1.875 and acceleration factor 5.774, rounded up to 20 ms. Each waypoint has zero end speed and acceleration. The planner tries direct travel, lift heights of 100, 211 and 253 mm and a lateral bypass. It chooses the shortest-duration feasible candidate per segment, with nearest-source ordering and a common retreat. Fixed policies use the same sequence, timing limits and checks, including their approach moves.

At each sampled configuration the controller checks three link segments against an expanded fixture box, floor bounds, a payload envelope and nearby part centers at low height. It assumes a rigid grasp with bounded offset. Sampled checks may miss between-sample contact. Full self-collision, housings, cables, tray lips, continuous collision checking, dynamics, motor torque, compliance and braking are absent. Direct-only fails in this fixture because the low path intersects the obstacle. The browser line shows the tool center path, not a validated clearance volume.

## Outcome and fault models

Grip acceptance requires modeled pose errors at most 4 mm and 6 degrees. Release propagates grasp offset and independent simulated Gaussian position variation with 0.45 mm standard deviation per axis. The post-placement check uses the nearest matching color on the destination side and requires a residual at most 4 mm and 6 degrees. A 12 mm slip is injected in the second job of Placement slip. Vacuum loss inserts one successful recovery with a fixed delay. Stale reply injects the previous acknowledgement before a valid one. Neither behavior is a learned recovery policy. No network or physical pressure sensor is used.

The benchmark records simulated motion and fixed task delays. It excludes actual Python computation and camera latency. The paired interval resamples 40 scene-level differences 5,000 times using seed 291. Performance is conditional on the known color ranges, constrained part spacing, fixed camera intrinsics, simplified glare-free images and placement model. There are 280 runs across seven conditions but only 40 independent layouts. Do not present the runs as independent physical trials.
