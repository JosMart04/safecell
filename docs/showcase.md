# SafeCell engineering showcase

Use the [supervised setup](supervised.md#run-and-verify) with an enforcing QNX image and the external ESP32 simulator. Start the console from the repository in WSL with Node 22 and the QNX SDP environment loaded.

```sh
SC_DASHBOARD_PORT=8098 make dashboard-supervised
```

Open [the local dashboard](http://127.0.0.1:8098/). Cameras start off. Nothing in this tour requires a physical device.

## Motion and view comparison

Choose **Workcell → Compare hand & workpiece motion**. A finite sequence of 120 synthetic snapshots runs through a dedicated QNX observer with no supervisor permission. The slider reviews received frames. Restart creates a new observer. The drawing is a projection with illustrative travel, without a physical scale.

| Scene | Inputs | Expected QNX advisory during the scene |
| --- | --- | --- |
| 1 | Approaching hand, positive travel, both views tracking | COORDINATED MOTION |
| 2 | Same reach, paused piece, peer reports entry | INDEPENDENT REACH and CROSS-VIEW DISAGREEMENT |
| 3 | Same reach, negative travel, peer gap 225 ms | DIVERGING MOTION and TEMPORAL MISMATCH |
| 4 | One hand near the zone for a full second, both views warn | PROLONGED PROXIMITY and CROSS-VIEW AGREEMENT |
| 5 | Moving piece, uncertain primary, tracked peer | VISIBILITY DEGRADED and PRIMARY VIEW UNCERTAIN |
| 6 | Missing mouse context and lost peer | INSUFFICIENT CONTEXT and SECONDARY VIEW LOST |

The exercise supplies a scripted peer category and mouse direction. The production path instead uses an independent QNX geometry result from each camera and the last fresh QNX mouse observation. Each view uses its own pixel rectangle. Compare categories only when the rectangles represent the same training area. Agreement cannot establish identity, depth or synchronized exposure. A missed hand can have many causes, so the interface reports uncertainty without diagnosing an occlusion.

### Observation contract

[SC5 parsing](../src/qnx/fusion/sc_fusion_main.c) keeps the 18 SC4 header integers, followed by five extra integers before the tracked hand records. The 1,023-byte limit remains. The observer accepts SC3 and SC4 too.

| Field | Values |
| --- | --- |
| Motion | 0 absent, 1 paused, 2 forward, 3 reverse |
| Mouse sequence | Positive observation ID, or 0 when absent |
| Mouse receipt gap | Milliseconds, or -1 when absent |
| Peer | 0 single camera, 1 lost, 2 uncertain, 3 tracked, 4 warning, 5 entry |
| View receipt gap | Absolute difference in host receipt times in milliseconds, or -1 for single or lost |

The [C classifier](../src/core/sc_context.c) requires two distinct mouse observations with consistent direction. A receipt gap of 200 ms or more invalidates mouse context and separates the views. A peer that ages out at 350 ms is lost. Gaps measure host receipt alignment only. Primary capture time drives dwell, which resets on a session break, repeated capture, tracking loss, hand change, multiple hands or a gap of at least 350 ms. Continuous near-zone tracking for 1,000 ms triggers the dwell label. These are demonstration parameters.

The guard computes the projection and paired rule first, reports the primary observation over IPC, then formats the activity summary. The [predictive demo](preventive-demo.md) is optional. Peer observations never renew tracking or substitute for a failed primary. Training advisories describe observed motion and do not predict intent or accident probability. The incident detail ties the context to the QNX stream and capture IDs. CSV and JSONL include the activity, view comparison and gaps. No camera pixels are exported.

## QNX Mission Control

The live console follows the main workcell, including when Fault lab runs. The [supervisor](../src/qnx/supervisor/sc_supervisor.c) records request, heartbeat, observation, timer and disconnect counts. The version 3 local ABI also carries the supervisor's startup PID and priority and the last sender PID and message priority for each accepted role. A status request can come from more than one reader. The table shows role history, not a process liveness check. Rebuild all native clients together.

The decision timeline lists changes recorded in the bounded history. A recorder row may first expose a change made between events. Use the incident trigger and sequence for causality. A timer pulse and an IPC deadline check have different trigger values. The separate board ACK and logical output come from the simulator. Missing telemetry clears the live display. Raw kernel traces and private measurements stay outside the repository.

## Fault lab

Stop both camera streams and wait for **LOCKED**, permit 0 and output OFF. On the desktop select **Fault lab → Run all** or choose an individual test. Each run uses a separate QEMU snapshot, pinned SSH identity, local ephemeral port, private UART socket and new controller simulator. Allow memory for one extra guest. The suite runs two guests sequentially. Seven reference cases isolate acquisition faults from vision expiry. Five supervised cases use a synthetic landmark producer.

| Experiment | Evidence required for PASS |
| --- | --- |
| Freeze acquisition | Suspended link, advancing heartbeat, A running, B stale and controller expired |
| Repeat capture | Growing rejection counter, no renewed grant, independent expiry |
| Drop serial link | Both directions cut, stale lock and expiry |
| Restart controller | New boot ID, disabled controller, lost producer |
| Pause virtual machine | The independent controller expires while the experiment guest is stopped |
| Freeze observer | Recorded sender, suspended recorder, timer and accepted samples advance, permit stays on |
| Run security test | Virtual UART access and unauthorized operator IPC denied, one supervisor denial counted |
| Feed pause and reach | A projected match while paused locks B at positive separation with output off and alarm on |
| Rapid reversal | Reversing feed with projected approach locks B before entry |
| Missing feed | No early stop from missing context. Observed entry still starts a check |
| Unanswered check | QNX deadline survives absent UI. Acknowledgment and a new manual request leave permit zero |
| Lose camera | After a confirmed active output the producer stops sending but stays connected. QNX reports stale vision and VISION_LOST, and the board acknowledges output off |

For source faults the script checks loss, advances the session, verifies a premature Start cannot arm the system, and issues Reset and Start separately. Operator automation acts only inside the disposable experiment. The main simulator never auto-starts. Lab results have their own scope and are kept in memory until the service restarts. Missing evidence is a failure or a blocked test. The runner aborts the remaining cases if the experiment state becomes unreliable.

Only the supervised simulator registers the lab API. The desktop action requires a loopback origin, explicit simulation header, an idle guard and a fixed case name. A single job runs at once. The server accepts no command text, device paths, VM identifiers or target addresses. Resources are bounded by a run timeout. Leave the console local.

## Reproduce the checks

With the dashboard stopped, run native regressions sequentially. The isolated runner needs the private supervised image and compiled dashboard binaries. Starting the supervised dashboard once prepares both.

```sh
make test-web test-h2 test-h3 test-h4
.venv/bin/python tools/qnx/fault_lab.py all
```

With the supervised dashboard running and no other camera clients or lab job active, run the file-fed integration checks. These tests take turns as the camera owner and can enable the simulated output. They do not open a physical camera or a serial device.

```sh
SC_DASHBOARD_PORT=8098 make verify-supervised verify-dual verify-workcell
```

[Motion tests](../tests/vision/run.py) compare native and host results with identical inputs. [Two-stream tests](../tests/controller/dual.py) cover both camera ownership orders, advisory disagreement, loss, mouse data and the OpenCV Zoo fixture. [The six-scene check](../tests/vision/dashboard.py) verifies the labels and advisory isolation. All results refer to simulation or replay, with no physical stopping claims.
