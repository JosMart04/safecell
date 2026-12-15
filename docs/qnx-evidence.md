# Evidence of QNX use

## Trajectory and incident correlation · December 14, 2026

The [fusion regression](../tests/vision/run.py) ran on the host and the enforcing QNX 8.0.0 x86_64 guest. The SC4 cases compared raw output bytes. They cover changing hand order, replacement identities, calibration changes, tangential misses, reversals, gaps, uncertain observations and parity with SC3 geometry. Run `make test-h3` with the private environment prepared and the dashboard stopped.

The comparison uses one translated landmark skeleton every 100 ms and no inference. Four approaches begin at a projected gap of 200 px. Eight additional paths turn back at 40 or 80 px. Values describe the lead from the first cue to the known synthetic entry, in fixture time.

| Rule | 50 px/s | 100 px/s | 200 px/s | 400 px/s | Turns with a cue |
| --- | ---: | ---: | ---: | ---: | ---: |
| Current 55 px band | 1100 ms | 500 ms | 200 ms | 100 ms | 4/8 |
| 75 px band | 1500 ms | 700 ms | 300 ms | 100 ms | 4/8 |
| 95 px band | 1900 ms | 900 ms | 400 ms | 200 ms | 8/8 |
| Experimental projection | 500 ms | 500 ms | 500 ms | 300 ms | 5/8 |

The projection alerted earlier on the two faster approaches than the current band. It also alerted on one more turnaround. A proximity cue can correctly describe closeness even when there is no eventual crossing. The projection remains advisory. These fixtures cannot measure operator behavior, prediction accuracy on real video, physical response time or the effectiveness of any protective measure.

The native trace check verified a timer pulse during total silence. Reprocessing the recorded QNX rows through the dashboard distinguished missing acquisition with live heartbeats, repeated captures and total silence. The supervised integration test joined the observed crossing to a QNX stream and capture, a vision IPC trigger and a later, independently reported simulator acknowledgment. No camera pixels are stored in the incident.

One initial supervised run expired during manual arming with single-threaded inference. The guest refused the start. After limiting OpenCV to a bounded worker pool, the supervised and dual-input regressions passed on the same host with the original QNX deadline. This is a functional check with file-fed inputs. Sustained performance with two physical cameras remains open.

## Serial relay and bench rehearsal · December 13, 2026

The H4 guest ran with its second UART relayed to a pseudo-terminal instead of the simulator's private pipe. The device behind the pseudo-terminal ran the same C board core as the firmware. The [rehearsal](../tests/controller/rehearsal.py) drove the manual operator mode in the enforcing QNX 8.0.0 x86_64 guest through R1–R7 of the [LED bench guide](esp32-bench.md): steady grants, QNX and local stops, a paused guest, a frozen adapter, a board reboot, a stopped supervisor and an unplugged device. Each fault was checked in the QNX decision and in the board's own state, and the output stayed off until a new session, reset and start. It passed in three of four runs. In the first run the session 3 link had already exited when the frozen-adapter step began. That run predates the diagnostics now captured on failure, so the cause is not yet known. In the scripted demonstration mode the standard dashboard checks passed through the same relay.

This rehearses the procedure and the relay. No ESP32, LED, USB adapter or other hardware was used. Physical R1–R7 remain open.


## H4 · Virtual UART and local lease · December 13, 2026

The [controller exercise](controller.md) passed T1 through T11, local stop and F09 through F11 on QNX 8.0.0 x86_64 in simulation. The [guest adapter](../src/qnx/link/sc_link.c) ran under the restricted `sc_link_t` role. It exchanged challenge-bound samples through `/dev/ser2` and synchronous QNX IPC. The host simulator expired its output while the QEMU process was paused. An adapter exit triggered source loss through the supervisor's disconnect pulse. The test required an operator session change and separate reset and start actions.

The final simulation used the 300 ms guest setting described in the controller guide. T11 checked uninterrupted grants for one minute in this run. Earlier runs at lower thresholds tripped unexpectedly. The board core tests ran on the host and on QNX. An ESP32 target build is distinct from hardware execution. Physical tests R1 through R7 remain open.

The H4 loopback test observed real transitions between ARMED, ACTIVE and EXPIRED in the external simulation. Both scripted incidents recovered and exported. File-fed camera requests exercised the default rectangle, approach, entry, withdrawal and obstructed view without clicking **Apply zone**. The scripted test opens at most two simultaneous observation streams, matching the Workcell view. Starting several additional SSH streams together caused an observation timeout in a stress run. Physical camera performance and sound playback remain unverified.

**Open regression.** During H4, reruns of the separate H2 suite with its original 100 ms timing profile locked unexpectedly, including a case where the heartbeat policy also expired during the duplicate test. No H1 expected output, H2 safety assertion or historical result was changed. In a later session on the same host, the unchanged H2 suite passed six consecutive runs: three on an idle host and three with 12 of 16 host threads saturated by a synthetic load. The earlier locks were not reproduced. Running two TCG guests at once remains the only known trigger. Treat the item as open until a cause is found.

## H3 · Projected hand awareness and motion · December 13, 2026

The [fusion stream test](../tests/vision/run.py) executed the identical C fusion sources compiled with GCC and QNX SDP 8.0 `qcc`. The guest executable ran under `sc_netcam_t` in the enforcing QNX 8.0.0 x86_64 guest. The test compared raw output bytes and checked the expected results. The [setup guide](workcell.md) describes the hardware-free inputs.

| Input | Observed application result |
| --- | --- |
| 288 matched synthetic snapshots | Reference, approach, intersection, sustained reversal, pause, visibility loss, first cause and reset/start verified. Includes 10 crossings each way and 20 no-hand inputs |
| Invalid and repeated envelopes between valid rows | Rejection and resynchronization verified |
| Partial visibility | Uncertain observation locked the replay. A known intersection remained visible even with incomplete coverage |
| 70 frames from OpenCV Zoo | Two host ONNX models produced landmarks on 51 frames including 39 with two hands. QNX returned advisory states only. The clip has no independent ground truth |
| BENCH stream | Relative counts gave forward, paused and reverse motion, sustained reversal after three negative steps and a stale repeated capture. BENCH inputs carrying a replay action, an optical reference or an unknown mode were refused. Results stayed ADVISORY |
| Host versus guest | Byte-identical replies on all eleven streams |

The [loopback test](../tests/vision/dashboard.py) checked a full replay cycle with a changed scale, JPEG transport of the public example, the camera WebSocket fed from a local file, skipped frame counts, projected calibration and the availability of all twelve narration files. The H2 WebSocket and incident export checks also passed after integration.

No physical camera, microphone, moving hardware, emergency call or audio playback was used in these checks. The sample clip is an annotated demonstration. The detection count is not an accuracy, latency or safety estimate. Physical C5 trials, end-to-end timing, optical calibration and actual phone integration remain unverified.

## H2 · Native supervision · December 13, 2026

The [native run](native.md) was executed in two independently generated enforcing QNX OS 8.0.0 x86_64 images under QEMU TCG on WSL2. Both passed individually. Running two TCG guests at once also produced a startup freshness trip. Treat host contention as a possible fault and run the acceptance scenario with one guest. No peripherals were attached.

| Check | Verified application behavior |
| --- | --- |
| S0–S1 | LOCKED at boot, RESET enters READY and a separate START permits the session |
| S2–S3 | Stopping acquisition or repeating a capture leaves A running and locks B. Restoring fresh data alone keeps B locked |
| S4 | Both sources stop. The trace shows a supervisor timer expiry, pulse send and receive and both stale transitions, with no intervening message to the supervisor |
| S5 | Acquisition disconnect causes SOURCE_LOST. The old session fails and the new session needs RESET and START |
| S6 | Stopped status and history readers leave the decision process running |
| S7 | RESET fails to rearm during ESTOP. RELEASE, RESET and START remain separate |
| S8 | A stopped or terminated supervisor produces UNRESPONSIVE and UNKNOWN through the status resource manager |
| IPC probes | SEND and REPLY waits expire. Late replies fail. Interleaved partial reads retain independent snapshots. Invalid sizes, versions, kinds, actions, timestamps, sessions and command replays are refused |
| Renewals | Duplicate, out-of-order, wrong-session and stale captures with increasing sequence numbers cannot renew |
| Replay | A separate host process recomputed every recorded A/B decision, session, sequence, first cause, permit and renewal from event inputs |

The [typed supervisor](../src/qnx/supervisor/sc_supervisor.c) entered `sc_supervisor_t__run`. The [test script](../tools/qnx/session.sh) checked that the enforcing guest refused six actions.

| Test | Observed result |
| --- | --- |
| N1 | Registering the name under acquisition or login types failed at name registration with EINVAL. This is a registration failure, not evidence of a particular EPERM check |
| N2–N3 | Login and camera types could not connect. The supervisor denial counter stayed at zero |
| N4–N5 | Acquisition attempted a command and heartbeat attempted acquisition registration. Both reached the supervisor and failed with EPERM. Its denial counter advanced to two |
| N6 | The camera type could not open the emulated second UART |

For S4 the [trace verifier](../tools/qnx/verify_native.py) matches the process identity, operator mark 20 and decision marks 10 and 11 against kernel events. The application history is replayed by [replicate.c](../tests/integration/replicate.c). Event counts vary between runs. Expected conclusions include the following lines.

```text
PASS S2 heartbeat survives frozen acquisition, restart refused
PASS S3 duplicate stream and manual recovery
PASS S4 silence
PASS N4 N5 supervisor permission checks
PASS  Silence -> TIMER -> SND_PULSE_EXE -> REC_PULSE -> A/B stale marks
```

This is functional evidence for simulated SafeCell inputs. The private kernel trace, guest files and system measurements are excluded.

**H1 · Deterministic incident replay · December 13, 2026**

A SafeCell replay executable built with QNX SDP 8.0 ran in a QNX OS 8.0.0 x86_64 guest under QEMU TCG. The host was Ubuntu 24.04 on WSL2. The incident is synthetic. The guest computed all decisions shown below.

## Reproduce the run

Follow [guest setup](qnx-setup.md) and run `make demo-qnx`. The target rule in the [Makefile](../Makefile) compiles the two production source files with this command.

```bash
qcc -Vgcc_ntox86_64 -std=c99 -Wall -Wextra -Werror -O2 -Isrc/core \
    src/replay/sc_replay.c src/core/sc_core.c -o build/qnx/sc-replay
```

[run_guest](../tools/qnx/guest.py) checks the SSH host identity and guest architecture, copies the target executable and input CSV into the snapshot, then runs the executable there. No expected states are available to the guest. [verify-replay.sh](../tools/verification/verify-replay.sh) compares both outputs to the oracle and to each other.

## Recorded application result

```text
Verified guest  QNX 8.0.0 x86_64
Guest replay  rows=72 malformed=0  exit=0
PASS  B matched 72/72 rows across 9 cases
PASS  Exact A/B divergences (5)  replayed@100, replayed@105, replayed@106, replayed@107, invalid@100
PASS  replayed@100  A=RUNNING/OK/1  B=LOCKED/STALE/0
PASS  Host and guest CSV files are byte-identical
```

Selected rows from the guest output follow. The CSV lists B first.

```csv
case_id,t_ms,event,b_state,b_reason,b_allow,a_state,a_reason,a_allow
replayed,75,SAMPLE,RUNNING,OK,1,RUNNING,OK,1
replayed,99,HEARTBEAT,RUNNING,OK,1,RUNNING,OK,1
replayed,100,TICK,LOCKED,STALE,0,RUNNING,OK,1
replayed,105,SAMPLE,LOCKED,STALE,0,RUNNING,OK,1
replayed,106,START,LOCKED,STALE,0,RUNNING,OK,1
replayed,107,RESET,READY,OK,0,RUNNING,OK,1
replayed,108,START,RUNNING,OK,1,RUNNING,OK,1
```

| File | SHA-256 |
| --- | --- |
| Acceptance oracle | `3cc62d3906617f711ae6e4c5750c62567f9bd4d8b861423211a4aac9cffce1d0` |
| Six-column input | `3adf6e515882c64c8ad2b41c5085aeaca2d8ea57dbfc879eedba7e0c97929971` |
| Decision CSV from each run | `39c8bf2c759dd40bc30460977426c868cd794c35dcb13fd5218f64574a507882` |

## Interpretation

In [sc_core.c](../src/core/sc_core.c), `on_sample` rejects repeated sequence numbers. The shadow policy retains activity on receipt of a current-session frame. The authoritative policy requires an accepted sample. `sc_ref_age` returns the age of the relevant reference. `sc_step` evaluates expiry at the beginning of each step, even when the input is a fresh sample exactly at the deadline.

These checks exercise SafeCell logic with injected time. Native kernel timer delivery, real sensor timing, controller output and physical stopping are outside this test. Public evidence contains only application outputs and build instructions.

## Supervised simulator

The [engineering showcase](showcase.md) adds QNX observation comparisons, native sender metadata and twelve interactive fault experiments. The desktop console keeps the main run and experimental results separate. Inspect the [guest classifier](../src/core/sc_context.c), [native receive loop](../src/qnx/supervisor/sc_supervisor.c) and [isolated runner](../tools/qnx/fault_lab.py).

Follow [the supervised demonstration](supervised.md) to run a second, live-clock test. The [integration test](../tests/controller/supervised.py) uses local OpenCV Zoo pixels, verifies the QNX fusion response, and checks the recorded `ZONE_ENTRY` event against the capture ID. It reads the guest permit and simulator output independently. The crossing keeps A running while B locks. It also exercises a paused stream, missing visibility, disconnect, refusal of stale commands and explicit recovery.

## Prevention and response extension

The [motion module](../src/core/sc_motion.c) runs in two typed guest instances. SC6 computes motion from counts. SC7 joins the classified feed with hand projection. A predictive match can only withdraw the simulator permit through the dedicated observation role. The [supervisor](../src/qnx/supervisor/sc_supervisor.c) owns the 10-second response check through the same monotonic timer as vision expiry. The existing operator role accepts generation-checked HELP and CHECK_OK. The camera cannot submit either action.

Use [the file-fed verification](preventive-demo.md#evidence-checklist), [the isolated experiments](showcase.md#fault-lab) and [the response matrix](response-drill.md). A two-stream test once encountered VISION_LOST during arming and correctly refused START. Repeating without relaxing the deadline passed with both ownership orders. Treat scheduling and tracking variability as open physical validation items. A successful guest test is not a camera accuracy study.
