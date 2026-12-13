# Simulation acceptance plan

Use the default seed 42. Run each check independently. Save the JSON trace after changing the scenario and running it. The export includes the entire computed lot even when playback is paused.

| Exercise | Expected behavior |
|---|---|
| Nominal | Six verified units in distinct slots, 36.99 simulated seconds |
| Dim light | Six detections at 48% intensity |
| Severe dimming | Incomplete lot, no motion |
| Occluded | Missing contour, lot held |
| Vacuum loss | Job 2 logs a single retry and adds 0.55 s |
| Stale reply | Old acknowledgement rejected, six unique results |
| Placement slip | First placement passes, second fails and processing stops |
| Blocked | No admissible path, no pick |
| Camera drift | Reference displacement exceeds 2 pixels, no motion |

## PLC reference exercise

The Structured Text block in plc/FB_VisionPick.st is independent of the Python application. Its syntax was parsed using blark 0.8.3. Vendor compilation, deployment and equivalence are untested. Use an isolated simulator only. The Python cell models the request and acknowledgement subset. The ST exercise adds completion, verification and timeout states.

1. In a simulated 20 ms cyclic task, keep replies low, set PoseValid and PathValid, choose a positive increasing JobID and pulse StartPulse for one scan.
2. Confirm Request and State 10. Present a stale AckID, then the matching ID with Ack high. Only the matching ID advances to State 20.
3. Present Done with matching DoneID before VerificationReady. At State 30 send matching VerificationID with VerificationReady and PlacementOK. Accepted pulses once and GoodCount increases once.
4. In State 40 clear the three reply levels before another start. Withhold ACK, Done, verification or return to zero to try the 1, 20, 2 and 2 second timeouts respectively.
5. Fault codes 1 and 2 identify invalid prerequisites and non-increasing IDs. Codes 3–7 cover ACK timeout, completion timeout, failed placement, verification timeout and reply-clear timeout. Code 99 indicates an invalid state. Reset requires cleared replies and a separate start. A retry uses a fresh ID.

## Interview walkthrough

Show the same lot with two planning policies. Explain which portions of the motion change and why a fixed high lift can exceed a joint limit. Display the raw pose sample and compare the camera residual with the simulated placement error. Inject drift, then a slip, to distinguish pre-motion rejection from post-motion verification. Finish by explaining why ideal check points and a simplified contact model cannot establish physical accuracy.

A strong personal extension is to capture an independent set of labeled bench images under varied lighting, estimate the camera extrinsics from measured correspondences and run image_lab.py without a robot. Reserve separate layouts for testing. Report detection misses, yaw ambiguity, false acceptance and errors by lighting condition.
