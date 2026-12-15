# Supervised camera demonstration

This is an opt-in exercise with a simulated ESP32. A dedicated QNX image supports simultaneous laptop and USB phone views. One camera at a time supervises the permit. Physical serial devices and the scripted board exercise are excluded. The browser starts with video off. Keep the practice area free of machinery.

## Run and verify

For a hardware-free tour of the current dashboard see [Motion comparison, Mission Control and Fault lab](showcase.md). The primary uses SC7, which adds the warning band, opt-in prediction flag and feed class to SC5. Cameras retain independent rectangles. The observer supports SC4 and SC7. The public clip uses SC4. See the [inert bench walkthrough](preventive-demo.md).

1. Follow the [native setup](native.md), including `make vision-install` and `make prepare-h2`. Load the SDP environment and use Node 22. Stop any existing SafeCell dashboard before changing profiles.
2. Run `SC_DASHBOARD_PORT=8098 make dashboard-supervised` in the repository. The first run builds a separate private enforcing image in `build/h4/supervised`.
3. Open [Workcell](http://127.0.0.1:8098/) in a desktop browser. Select **Enable camera**, show an open hand outside the yellow band and wait for **HAND TRACKED**. Use your other hand to select **Reset** and **Start** separately. Keep the tracked hand visible. The board state **ARMED** means it has accepted a revocation and its logical output is off.
4. Move toward the rectangle. Yellow warns while tracking remains valid. Red causes **ZONE_ENTRY**. Look for **LOCKED**, **QNX PERMIT 0** and **OUTPUT OFF**. The controller status arrives independently of the QNX decision.
5. Complete the [response check](response-drill.md) if shown. Return the hand to the tracked region outside both bands. Only a new **Reset** and **Start** restore the simulated output. **Incidents** retains the first cause and the observation ID. After the five-second post-roll, only response and manual recovery actions are appended to the incident.
6. Stop the camera. Closing the stream also locks an active session. Changing camera or applying a different zone reconnects the stream. After controller session loss, close any response check and stop both camera streams. Choose **Reconnect simulator** on the laptop. Wait for a fresh controller acknowledgment, then enable the primary camera again. The new source session stays locked until manual Reset and Start. See [rehearsal and recovery](box-rehearsal.md). Use `make stop-dashboard` to stop this instance.

For a device-free verification, leave all camera tabs inactive and run `SC_DASHBOARD_PORT=8098 make verify-supervised` in another shell. It submits translated images from the pinned OpenCV Zoo example using the browser binary frame format. It exercises inference, QNX IPC, operator commands, the virtual UART, simulator feedback and incident recovery. It leaves the session locked. Browser permissions, a live user's tracking quality and physical response remain outside the test.

## Two cameras on the laptop

1. Start the dashboard on port 8098 and open [Workcell on the laptop](http://127.0.0.1:8098/). Reserve 8139 for the USB phone. With a single authorized Android device attached, run `adb -d reverse --no-rebind tcp:8139 tcp:8098` in Windows. If the mapping already exists, check `adb -d reverse --list` and reuse the matching entry.
2. Open `http://127.0.0.1:8139/` in Chrome on the phone. Keep it in the foreground. The phone requests the rear camera by default. Its video appears on the local laptop dashboard while streaming. The laptop video stays on the laptop.
3. Select **Enable camera** on the device that should control the simulated permit. Wait for **Supervised**, then enable the other camera. The laptop shows both images and separate QNX overlays. **Advisory** can warn but cannot withdraw or renew the permit. Use **Reset** and **Start** on the supervised device only.
4. To switch, stop the supervised camera, wait for the lock, and select **Use for supervision** on the other device. Verify its new label, then reset and start manually. A disconnected primary never promotes a running advisory stream.
5. Stop both cameras and remove the mapping with `adb -d reverse --remove tcp:8139` after testing.

For automated coverage run `SC_DASHBOARD_PORT=8098 make verify-dual` with both cameras off. The test uses two independent file-fed streams and reproduces the USB browser origin on loopback. It checks both role assignments, advisory crossings, stale preview removal and supervision loss.

## Trajectory and incident evidence

When the supervised stream receives a frame, it can attach the latest mouse observation already processed by a separate QNX instance. This advisory context is omitted when disconnected or when the host receipt gap reaches 200 ms. The gap is measured on the host and cannot establish synchronized sensor capture. The incident view and exports keep the association. **Side view & 3D replay** opens a separate scripted exercise on demand. It never drives the supervisor.

The laptop's **Workpiece mouse** is always available in this simulator profile. **Capture mouse** requests pointer lock. Press **Esc** to stop. The optional Windows Raw Input agent in [the bench guide](usb-camera.md) can isolate one mouse on port 8098. Only the mouse bench channel is exposed here. The two cameras use the supervised page directly. Mouse X/Y counts have no calibrated absolute origin and its QNX BENCH process cannot post a VISION event. **Play example clip** uses a separate advisory CLIP process. The sample cannot own controls. Stop the example before measuring live capture cadence.

SC3 remains supported. SC4 retains the 18 integer header fields and adds a positive, distinct host track ID immediately before each hand's 42 coordinates. Each QNX process keeps two previous snapshots. The experimental [predictor](../src/core/sc_prediction.c) uses the current and two previous positions of the same landmark, at least 60 ms of history, at least 5 px of closing motion and two decreasing distances. A line clipped against both axes must reach the rectangle within 500 ms. The earliest matching point supplies the dashed ray. Increasing separation indicates withdrawal. Other observations may be steady or uncertain. The measured intersection still checks full hand segments.

The estimate is a local extrapolation at capture time. It ignores subsequent changes of direction, camera perspective, depth and processing delay. Occlusion, poor associations, movement of the camera and tracking jitter can all invalidate it. New streams, calibration changes, tracking gaps of at least 350 ms, repeated captures and uncertain visibility invalidate continuity. A drop in one track does not hide a measured intersection by another. The default profile keeps prediction advisory. Opt-in predictive stops send a paired risk category to the supervisor, never a positive grant. No physical lead time or accuracy has been established.

The host sets a bounded OpenCV worker count before serving requests. Set `SC_VISION_THREADS=1` to use one worker. The default is at most four and at most half of available CPUs, rounded down with a minimum of one. The QNX freshness deadline is independent of this setting.

The incident detail joins camera facts by QNX stream and capture ID within the current run. These are stream labels, not proof of a live scene. A camera input can also be a file-fed test. The vision cursor in a native record is a prior QNX time bound. It is not a camera clock. `trigger` identifies the actual supervisor path, including timer checks, incoming IPC and disconnect pulses. The simulator reports its accepted sequence and logical state separately. An ACK attaches only to an accepted sample with the same session and sequence. A later local expiry is distinct from accepting a revoke. An unmatched row stays unknown. Serial relay output has no simulated ACK history.

The browser scrubs the recorded rows and reconstructs the landmarks without storing pixels. You can step from lock to the first matched output-off sample and then to manual recovery. Rows outside the five-second post-roll are counted when recovery actions are appended. JSONL stores a keyed map of observations in the incident header. CSV includes the frame key, channel, trend, projected time and matched controller columns. History is bounded, in memory, and cleared on restart. H2's independent recomputation test remains separate.

## Boundaries and failure behavior

The server accepts one same-origin camera socket per loopback endpoint. Port 8139 identifies the phone view for routing. Only the supervised stream receives the temporary operator token. The dashboard sends **Reset** and **Start** with the current generation. The typed QNX operator checks the generation again before IPC. Ordinary clips, replays, advisory cameras and bench views cannot act as the camera owner.

Each camera uses its own tracker. A separate OpenCV model instance keeps the supervised stream independent of the advisory model lock. Advisory inference is paced to about seven frames per second at most. Only the latest matched phone image and overlay are retained in memory for the laptop preview. The preview drops stale images. The display channel never passes an operator token or submits observations.

The host runs the two OpenCV models. Only landmark coordinates and observation metadata reach QNX over a pinned SSH channel. A [dedicated QNX role](../src/qnx/security/vision.pol) runs `sc-fusion --guard` and has only the custom observation permission. It cannot submit board samples or operator commands. Standard fusion observers retain their existing restrictions.

The [supervisor](../src/qnx/supervisor/sc_supervisor.c) binds the first observation to its sender connection and process. A recognized zone intersection locks policy B immediately. A remains the heartbeat comparison. Each new tracked observation must have a greater capture ID. The next capture is requested after the previous QNX reply. The previous guest timestamp bounds the round trip in a single clock domain. Lost or uncertain tracking cannot extend that deadline. A monotonic pulse or incoming IPC check locks the session after the 350 ms vision window expires. A camera disconnect pulse also invalidates the stream. Board sample freshness is checked independently.

The [UART process](../src/qnx/link/sc_link.c) returns a correlated revocation on the next accepted board sample. The [simulator](../firmware/simulator/bridge.py) also expires its local lease if communication stops. These are training parameters. A single camera measures a projected 2D overlap and can miss hands. The application cannot authenticate the scene, rule out a replayed image with fresh metadata, certify a safe area or establish a physical stopping time.

## Why a crossing may be silent

Reset prepares the exercise. Wait for READY, select Start and verify RUNNING and permit 1 before the hand approaches. For an injury drill, leave the optional predictive stop off and use an inert desk. A red crossing from READY still locks the simulator, without starting an injury check. A tracking timeout from RUNNING also locks it without inferring a crossing. The session panel reports the distinction. Use the supervisor's own camera and move an open hand slowly enough to remain visible.

A confirmed crossing from RUNNING opens the automatic ten-second check. The local response voice may require a browser gesture. Use **Replay voice** if needed. A response timeout does not place a call. See [the separate phone confirmation](response-drill.md). The incident summary field `previous_b` preserves the state immediately before the lock. The latest first cause remains visible after closing a response check until recovery.
