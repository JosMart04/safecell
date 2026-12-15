# Teaching a reach on an inert bench

This is a simulator-only extension. Keep the real tool, motor, relay and serial board disconnected. Use a loose inert prop, an empty table or the file-fed tests. The virtual zone is an image rectangle. Neither view can establish physical separation. No full-body or posture inference runs here.

Try the [3D box rehearsal](box-rehearsal.md) for a steady pass, two anticipatory examples and a direct crossing.

## Setup for a two-view recording

1. Run the [supervised simulator](supervised.md) on port 8098. Confirm the active profile, QNX connection, locked state, permit zero and simulated output off. Leave the private call adapter off for tests.
2. Start the side laptop view first for the initial trial. Start the USB phone as the overhead observer. Reverse this order in a separate trial to compare actual coverage. Check each camera label. Only the owner accepts Reset and Start. No automatic handover or synchronized stereo reconstruction is assumed.
3. On **each camera's own page**, choose **Zone**. Drag the white rectangle, drag its corners, use **Set with two taps**, edit numerical fields or focus the draft and use arrows. Shift moves ten pixels. Set the warning band between 10 and 180 px. The red area stays active while editing. Undo keeps twenty drafts. Cancel discards changes and Restore defaults edits the draft. **Apply zone** reconnects the stream and interrupts supervision. Recheck after moving the camera. Browser storage is keyed by device, capture dimensions and screen orientation. Rotation ends the stream. Device IDs can change when permissions are reset.
4. With the rear camera open on the USB phone, check torch support and exposure. An open QNX response requests the light automatically. Use Switch off to override it or use ambient light if unavailable. The phone streams its preview to the local dashboard. An observer cannot silently take over.
5. Start the Windows Raw Input agent from the repository with `python tools/windows/bench.py mouse --seconds 300 --device N` for the known device index, or omit the device option and move only the inert workpiece first. Attach the dedicated mouse rigidly with the sensor facing the moving surface. **Capture mouse** in the browser is for relative movement practice only. It cannot isolate devices.
6. Open **Calibrate a fixed USB mouse**. Enter the measured straight travel. Mark start, move the piece forward, mark end, then slide it back to the start and confirm. The dashboard estimates signed X or Y and scale from both passes. It rejects fewer than 50 counts of forward travel, over 20% off-axis excursion at the endpoints, over 10% return mismatch or a scale outside 1–1000 µm/count. Repeat with a ruler and a different distance. The readout is relative to the calibration session, without a physical origin. Recalibrate after reconnecting. Surface slip and optical dropout can look like a pause.
7. Enable **Predictive stop** while locked, then show a tracked hand outside both bands, Reset and Start. With the inert piece moving, pause it and continue a deliberate reach toward the virtual rectangle. Compare against withdrawing the hand or moving parallel. Repeat with a synthetic reversal in Fault lab. Never simulate kickback with a powered tool.
8. In **Incidents**, inspect the projected ray, distance, input identity, motion, first cause, and controller feedback. The alarm indicator is a separate 1.5 s simulated pulse on leaving ACTIVE. Logical OFF does not prove physical rotation has stopped.

## Engineering decisions and wire formats

The [evidence map](prevention-traceability.md) separates known incidents from proposed proxies. The editor follows [Mandel's control, memory and consistency principles](https://theomandel.com/resources/golden-rules-of-user-interface-design/), [Nielsen's visibility, recovery and error prevention heuristics](https://www.nngroup.com/articles/ten-usability-heuristics/) and [W3C alternatives to dragging](https://www.w3.org/WAI/WCAG22/Understanding/dragging-movements.html). A manual zone preserves user control under different perspectives. UI conformance and user performance require separate evaluation.

* SC6 extends the SC3 BENCH header with lateral counts, a fixed-calibration bit and report counter. Along-axis counts are signed by the calibrated direction. The host identifies the device and applies the coordinate convention. The QNX observer computes signed speed from count increments and receipt intervals, smoothed speed with an 80 ms time constant, finite-difference acceleration, jerk, lateral movement and events. This measures receipt-time motion, without an independent timestamp on each optical report. Duplicate counts do not establish that the surface is stationary. A receipt gap of 200 ms clears the history. Session changes discard the old origin. The browser pointer remains uncalibrated. Metrics from an uncalibrated scale are not physical measurements.
* SC7 extends SC5 with band, simulation intervention flag and feed classification. A value of 0 is no qualifying evidence, 1 is recent pause and 2 is rapid reversal. SI-derived thresholds below are hypotheses in [sc_motion.c](../src/core/sc_motion.c). They come from the development fixture. They are not published safety standards.
* Feed at or above 20 mm/s followed within three seconds by at least 150 ms near rest (at most 3 mm/s) permits a pause classification. Reversal requires at least 55 mm/s in the opposite direction within 250 ms of forward motion. The event persists under compatible motion for less than 300 ms. Lateral speed of at least 25 mm/s and more than half the axial speed suppresses both rules and clears their history. A stop following at least 50 mm/s and changes at or above 1000 mm/s² are diagnostic. They cannot independently stop the exercise.
* Both predictive rules support one or two visible hands. They require two projected intersections of the same tracked hand on distinct camera samples with distinct motion sequence numbers. The frame interval must be below 250 ms. The paired mouse receipt gap plus current processing age must stay below 200 ms. A pause must be present on both observations. A fresh reversal can qualify on the second projection. SC7 runs before VISION IPC. Observed entry takes precedence. A stale guard cannot grant authority. A peer view is diagnostic. Loss of optional feed removes predictive context while the regular supervised geometry and freshness policy continue.
* All predictive stops are simulation-only. The default toggle is off. The two event names are PAUSED_REACH and REVERSAL_REACH. Neither starts an injury check. A subsequent red observation in an already locked exercise is not evidence of injury. Manual **Request help** remains available.

## Evidence checklist

With all cameras and input agents off, use separate invocations in the same shell after starting the server.

```sh
export SC_DASHBOARD_PORT=8098
make verify-supervised
make verify-dual
.venv/bin/python -m tests.controller.prevention
make verify-workcell
```

The prevention test translates an OpenCV Zoo image and emits synthetic negative-Y mouse counts. A known scale makes 240 counts correspond to a 60 mm **synthetic** displacement. The test verifies paired QNX inference metadata, a projected stop strictly before entry, shadow A running and simulated alarm active. The fixture controls image timestamps. It cannot measure real anticipation. The separate Fault lab tests inject landmarks and classified feed directly. The two preventive fixtures trigger at a 40 px gap. This is an observed fixture value, not a general lead-time guarantee. Keep omitted, late, or false alerts in the evaluation.
