# Supervised camera demonstration

This is an opt-in exercise with a simulated ESP32. It uses a dedicated QNX image and a single browser camera stream. Physical serial devices and the scripted board exercise are excluded. The browser starts with video off. Keep the practice area free of machinery.

## Run and verify

1. Follow the [native setup](native.md), including `make vision-install` and `make prepare-h2`. Load the SDP environment and use Node 22. Stop any existing SafeCell dashboard before changing profiles.
2. Run `SC_DASHBOARD_PORT=8098 make dashboard-supervised` in the repository. The first run builds a separate private enforcing image in `build/h4/supervised`.
3. Open [Workcell](http://127.0.0.1:8098/) in a desktop browser. Select **Enable camera**, show an open hand outside the yellow band and wait for **HAND TRACKED**. Use your other hand to select **Reset** and **Start** separately. Keep the tracked hand visible. The board state **ARMED** means it has accepted a revocation and its logical output is off.
4. Move toward the rectangle. Yellow warns while tracking remains valid. Red causes **ZONE_ENTRY**. Look for **LOCKED**, **QNX PERMIT 0** and **OUTPUT OFF**. The controller status arrives independently of the QNX decision.
5. Return the hand to the tracked region outside both bands. Only a new **Reset** and **Start** restore the simulated output. **Incidents** retains the first cause and the observation ID. After the five-second post-roll, only manual recovery actions are appended to the incident.
6. Stop the camera. Closing the stream also locks an active session. Changing camera or applying a different zone reconnects the stream. Restart the dashboard after controller session loss. Use `make stop-dashboard` to stop this instance.

For a device-free verification, leave all camera tabs inactive and run `SC_DASHBOARD_PORT=8098 make verify-supervised` in another shell. It submits translated images from the pinned OpenCV Zoo example using the browser binary frame format. It exercises inference, QNX IPC, operator commands, the virtual UART, simulator feedback and incident recovery. It leaves the session locked. Browser permissions, a live user's tracking quality and physical response remain outside the test.

## Boundaries and failure behavior

The server accepts one same-origin supervised camera socket on loopback. Only that stream receives the temporary operator token. The only dashboard actions are **Reset** and **Start** with the current generation. The typed QNX operator checks the generation again before IPC. Ordinary clips, replays and bench views cannot act as the camera owner.

The host runs the two OpenCV models. Only landmark coordinates and observation metadata reach QNX over a pinned SSH channel. A [dedicated QNX role](../src/qnx/security/vision.pol) runs `sc-fusion --guard` and has only the custom observation permission. It cannot submit board samples or operator commands. Standard fusion observers retain their existing restrictions.

The [supervisor](../src/qnx/supervisor/sc_supervisor.c) binds the first observation to its sender connection and process. A recognized zone intersection locks policy B immediately. A remains the heartbeat comparison. Each new tracked observation must have a greater capture ID. The next capture is requested after the previous QNX reply. The previous guest timestamp bounds the round trip in a single clock domain. Lost or uncertain tracking cannot extend that deadline. A monotonic pulse or incoming IPC check locks the session after the 350 ms vision window expires. A camera disconnect pulse also invalidates the stream. Board sample freshness is checked independently.

The [UART process](../src/qnx/link/sc_link.c) returns a correlated revocation on the next accepted board sample. The [simulator](../firmware/simulator/bridge.py) also expires its local lease if communication stops. These are training parameters. A single camera measures a projected 2D overlap and can miss hands. The application cannot authenticate the scene, rule out a replayed image with fresh metadata, certify a safe area or establish a physical stopping time.
