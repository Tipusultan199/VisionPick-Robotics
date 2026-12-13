# VisionPick Robotics
### How much cycle time can a vision-guided sorting cell save by choosing the transfer height for each pick?

![Operator screen showing robot motion, overhead image, joints, event log and placements](docs/overview.png)

[30-second demonstration](VisionPick-demo.mp4) · [Engineering notes](docs/Engineering.md) · [Commissioning exercises](docs/Commissioning.md) · [Results](results/summary.json)

VisionPick is a software simulation of an eye-to-hand camera and a six-revolute-joint robot sorting six rectangular parts by color. An OpenCV pipeline estimates positions and yaw from synthetic images. The planner checks a finite set of joint-space trajectories before each pick. A second image verifies placement before the controller counts the unit. The browser visualizes computed traces and can export a complete job as JSON.

## Run it

**Quick preview.** Open VisionPick.html from disk in Chrome or Edge. No installation or internet is needed. The preview contains 36 precomputed traces for seed 42. Select a scenario and planner, then click **Load trace**. Drag the timeline to review a failure. WebGL 2 is needed for the 3D view.

**Windows development version.** Extract all files into a writable folder. Install Python 3.12 and double-click Start.bat. The launcher creates a virtual environment and downloads NumPy and OpenCV on the first run. Keep the terminal open. Use http://127.0.0.1:8842/ to generate new scenes. Stop the server with Ctrl+C. If needed, run these commands in PowerShell from the extracted project folder.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

**Linux or macOS.** Use python3.12 -m venv .venv, activate it with source .venv/bin/activate, then run python -m pip install -r requirements.txt and python app.py. The server listens only on IPv4 loopback. A run is computed before playback, so the speed selector affects display time only.

## Try these exercises

1. Keep seed 42 and run Fastest feasible. Change the planner to Fixed lift 211 mm and compare simulated durations for the same lot.
2. Inject Placement slip. Watch the second part miss its slot, then inspect the event log and exported trace. The failed placement does not increment the verified count.
3. Select Camera drift or Occluded. The controller should hold the lot before movement.
4. Run Stale reply and Vacuum loss. Review the ignored transaction ID and the single modeled regrip. Use Blocked to test an infeasible transfer.
5. In the Python app choose a new seed between 0 and 99999. Change the fixture height in visionpick/robot.py, update the corresponding visual geometry if needed and repeat the paired benchmark.

## Benchmark

Forty synthetic lots per condition, seeds 1000–1039. Each lot contains six parts. The same scenes are reused across planners. Failed lots count toward completion statistics. Durations in this table include only fully completed lots.

| Condition | Planner | Lots complete | Verified units | Mean simulated seconds per complete lot |
|---|---|---:|---:|---:|
| Nominal | Fastest feasible | 40/40 | 240/240 | 37.80 |
| Nominal | Fixed 211 mm | 40/40 | 240/240 | 42.14 |
| Nominal | Fixed 253 mm | 38/40 | 235/240 | 44.65 |
| Nominal | Direct only | 0/40 | 0/240 | — |
| 48% intensity | Fastest feasible | 40/40 | 240/240 | 37.81 |
| 24% intensity | Fastest feasible | 0/40 | 0/240 | — |
| One part fully hidden | Fastest feasible | 0/40 | 0/240 | — |

On the 40 paired nominal lots, choosing a feasible path per segment reduced mean simulated time by **4.35 s per lot (10.3%)** relative to the fixed 211 mm planner. The paired bootstrap 95% interval for the time saved was 4.10–4.59 seconds. The nominal 95th percentile of position error was 0.56 mm at detection and 1.30 mm after simulated placement. The simulator knows the true part poses for scoring. These numbers describe this generator and timing model only.

Severe dimming and occlusion caused inspection holds. They represent lost production availability, even though the controller correctly withheld motion. Direct-only is a negative control. The two fixed-lift policies are the relevant comparisons. The planner is neither globally optimal nor guaranteed to find every valid path.

## Reproduce and inspect

Run these inside the activated Python environment.

| Command | Output |
|---|---|
| python -m unittest discover -s tests -v | 18 tests including FK/IK, rejection logic, motion limits and scenario checks |
| python image_lab.py | Calibrates from a sample JSON and measures a PNG, producing measured/poses.json and overlay.jpg |
| python benchmark.py | Rebuilds results/lots.csv, picks.csv and summary.json with 280 simulated lot runs |
| python portable.py | Rebuilds the offline HTML viewer, including 36 playback traces |
| python tests/browser.py | Browser checks and overview screenshot. Requires Playwright and Chromium |
| python app.py --no-browser | Local interactive server without auto-launch |

The core was tested using Python 3.12, NumPy 2.3.5 and opencv-python-headless 5.1.0.95 on Linux. Browser checks used Chromium. Windows startup and the included GitHub Actions workflow have not been executed on their target platforms.

## Scope

This project uses a generic kinematic robot, synthetic planar parts and a simulated transaction handshake. No industrial controller, ROS driver, production camera or real manipulator is connected. The Structured Text file is a separate reference. The 3D scene is for visualization. It cannot validate clearance on physical machinery. The bundled Three.js 0.170.0 license is in web/THREE-LICENSE.txt.
