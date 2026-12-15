# Rehearse a pass with a cardboard box

Open [3D rehearsal](http://127.0.0.1:8098/#rehearsal) or choose **Workcell → 3D rehearsal**. The scene requires no devices. Use an empty desk, a soft empty box and a ruler for a physical comparison. Keep machinery and actuators disconnected. Never throw the box or recreate an ejection.

## Follow the hands

Select **Overhead** with the movement from left to right, **Angled** to see the box, or **Side** for the mouse. Drag the model to rotate. Teal L is the left hand on the far half. Gold R is the right hand nearer the fixed mouse. Set playback to 0.5× or use the two 50 ms steps. The red time button jumps to the first permit withdrawal. **Pause at lock** freezes there. Press **Play** again to continue the motion. Select **Setup** to repeat. A white dashed line shows an extrapolation to the virtual boundary.

The synthetic geometry starts with both hands resting on the trailing half. Use these times as choreography, never as latency measurements. Each scene starts locked, applies a scripted reset at 0.50 s and starts at 1.00 s. Move the box and both hands right from 1.20 s to 3.20 s over a measured 60 mm. From 5.00 s withdraw both hands together.

| Scene | Change after the common start | Expected decision in the fixture |
| --- | --- | --- |
| Steady pass | Pause the hands and box together. | B stays running after Start. |
| Pause & reach | Hold the box with the left hand. At 3.70 s slide only the right hand forward about 46 mm on the lid. Stop short of red. | PAUSED_REACH at 4.00 s with 65 px remaining. |
| Reverse & reach | From 3.05 s slide the right hand forward independently. At 3.20 s use the left hand to pull the box back 22 mm over 0.25 s. Keep it on the desk. | REVERSAL_REACH at 3.30 s with 72 px remaining. |
| Zone entry | Turn prediction off in the real exercise. Keep the box still and move the right fingertips across the virtual line. | ZONE_ENTRY at 4.40 s, gap 0 px. |

The replay runs the decision core on a separate clock. It never sends operator commands, operates the other simulator, opens an injury check or requests a call. Live monitoring can continue in another tab. Return to Workcell for a real camera exercise and the separate response drill.

## From rehearsal to the camera

1. Fix the camera overhead. Leave margin to the right of a full normal pass. Start that camera first if it should supervise. Use **Zone** on its own device and **Apply zone**. Choose a red box across the projected path of the lower hand. Ensure a normal pass finishes outside yellow. Test this before trying any special gesture. A secondary view cannot veto the primary.
2. Tape a dedicated mouse on its side with its optical window facing the moving wall of the box. Keep the same textured surface in view throughout the pass. Check the count increments. A smooth, reflective or distant surface may fail. Try a strip of matte textured paper and a straight guide. Do not let the trailing edge pass the optical window. The camera tracks hands. The mouse reports relative motion of any surface it can see. Neither identifies wood.
3. In Windows PowerShell from the repository, run `python tools/windows/bench.py mouse --seconds 900`. Move only the box first, or specify `--device N`. Use a separate pointer for controls. **Capture mouse** is advisory. In **Workpiece mouse → Calibrate a fixed USB mouse**, enter the actual distance in mm. For this exercise enter **60**. Mark the start, move to 60 mm, mark the end, move back to zero, then confirm the return. Require **Fixed**, a nonzero device, increasing reports, forward on the pass and reverse on return. Repeat at a second known length. Recalibrate after disconnect or remounting.
4. Enable **Predictive stop · simulator only** on the supervising device while locked. Keep hands visible outside both bands until HAND TRACKED, then select **Reset**, followed by **Start**. Try the steady pass first. Confirm the mouse gives a steady positive speed and travel near 60 mm. Repeat the gestures separately. Use **Incidents** for the recorded first cause. The early stop needs fresh, paired mouse and camera samples. A second hand may hold the box while the tracked approaching hand supplies both projections.
5. For the voice exercise use a separate fresh run with prediction off. Enter the virtual red area from RUNNING. A 10 s QNX check asks about injury. **I'm OK** closes the check. Silence requests local assistance. Neither sends a phone call. See the [attended phone procedure](response-drill.md). Close the check and repeat Reset and Start when ready. A preventive stop alone does not infer injury.

## Recovery

A normal lock is latched. With an open check, end the check first. If **Controller** is missing and the link has expired, keep the cameras open. A locked simulator with output off attempts one transport recovery after the check closes. Use **Reconnect simulator** on the laptop if recovery pauses. The new QNX source session requires a fresh acknowledgment. It cannot reset or start the exercise. Check all four conditions again. If the link is healthy, leave the camera running and show an unobscured hand outside both colors. Use the tab marked Supervised. Changing the zone or camera breaks continuity.

## Verification and limits

[The generator](../host/vision/rehearsal.py) builds two 21-point hands and synthetic counts at 20 Hz. The first pass through [sc-fusion](../src/qnx/fusion/sc_fusion_main.c) derives kinematics. The second uses SC7, projection, paired motion and the shared A/B core under `--lesson`. There is no guard connection in this mode. The display interpolates geometry between logged samples and keeps decisions discrete. The 0.25 mm/count scale and two image units/mm belong to this fixture. The height and perspective are illustrative. The label **QNX 8 replay** denotes a cached batch from the guest. **Host replay** denotes a fallback built from the same C sources. Neither label measures live vision.

Run `make test-web test-h3-host`. With the supervised dashboard running on 8098, run `.venv/bin/python -m tests.controller.box_rehearsal`. It compares all 548 frames against host output and the fallback, then uses a separate private QNX snapshot to retire the link, reconnect, reject a premature start, submit synthetic observations for both hands and verify the simulated alarm and output. The independent IPC checks use different coordinates and a 40 px gap. See [thresholds and controls](preventive-demo.md) and [evidence limits](prevention-traceability.md).
