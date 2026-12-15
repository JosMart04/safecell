# SafeCell

**What happens when a sensor process is alive, but its data is dead?**

[See the flows](#what-you-can-see) · [Try the supervised camera](#supervised-camera-demonstration) · [Open the QNX console](#native-qnx-console) · [Run the replay](#run-the-qnx-demo) · [Inspect the evidence](docs/qnx-evidence.md) · [MIT license](LICENSE)

SafeCell is a workshop training demonstrator for the QNX Global Hackathon 2026, Robotics & Medical. It follows one exercise through three stages. It warns before a hand reaches a virtual hazard, withdraws permission when the hand crosses it, and guides the people nearby afterwards. QNX OS 8.0 owns every decision. An instructor can replay each one, see exactly when permission was withdrawn, and show why recovery requires two deliberate actions.

**Supervised camera demo** lets you trigger an incident with your hand. OpenCV finds hand landmarks on the host. QNX OS 8.0 checks the projected red zone, withdraws the permit on entry and records the first cause. An independent ESP32 simulator reports its own output over a virtual serial link. You can also [verify the entire path with recorded images](#verify-without-a-camera).

![SafeCell warns, stops and asks about injuries](docs/media/warn-cross-stop.gif)

*A real hand enters the yellow band and gets a warning. Crossing red makes QNX withdraw the permit and open the injury check. The box is an inert prop.*

## What you can see

| Stage | What happens | Who decides | Where to look |
| --- | --- | --- | --- |
| **1 · Prevent** | A yellow band warns while the permit stays on. Two experimental patterns, a paused or reversing workpiece while the hand keeps reaching, can stop the exercise before entry. | `sc-fusion` in QNX | Workcell, 3D rehearsal, motion comparison |
| **2 · Detect and stop** | A hand enters the red zone. Policy B locks, the permit drops to 0 and the controller reports its own output off. Stale or lost data has the same result. | `sc-supervisor` in QNX | Workcell, Session, Fault lab |
| **3 · Respond** | A full screen asks **Are you injured?** for ten seconds. The answers are I'm OK, Yes, or silence. First aid steps play with pictures. One private contact can be called. | QNX monotonic deadline | Response screen, First aid |
| **4 · Recover** | Nothing restarts alone. A person closes the check, shows a hand outside both bands, then selects Reset and Start. | Operator commands checked by QNX | Workcell |
| **5 · Explain** | Every lock keeps its first cause, the matched hand landmarks, the QNX trigger and the controller reply. No camera image is stored. | Read-only QNX recorder | Incidents, Mission Control |

| | |
| --- | --- |
| ![Predictive stop before entry](docs/media/paused-reach.gif)<br>Prevention: the workpiece stops but the hand keeps reaching. QNX locks before the red zone. Simulated camera and mouse input. | ![QNX injury check](docs/media/injury-check.png)<br>After a crossing, QNX asks "Are you injured?" and keeps the ten-second deadline. The browser only displays it. |
| ![Animated first aid guide](docs/media/first-aid-guide.gif)<br>If nobody answers, the spoken guide shows one picture per first aid sentence, with linked sources. Contact simulated, shown at 3x. | ![Incident evidence](docs/media/incident-evidence.png)<br>Every lock can be replayed: first cause, hand landmarks, QNX trigger and controller reply. Numbers only, no camera image. |

The simulated hand in these images comes from the OpenCV Zoo sample (Apache-2.0). See the [notices](THIRD_PARTY_NOTICES.md).

The whole tour runs in simulation. The USB indicator bench has its own [hardware handoff](docs/hardware-handoff.md) and is demonstrated separately. No physical result is claimed here.

## What runs where

| Component | Responsibility in the supervised profile |
| --- | --- |
| Browser and host | Capture video on request, run the palm and hand models locally and send landmark coordinates and metadata to QNX. |
| QEMU | Run the QNX x86_64 guest and provide its virtual UART. |
| QNX OS 8.0 | Run `sc-fusion --guard`, enforce IPC permissions, evaluate deadlines with monotonic timer pulses and authorize each board sample through policy B. |
| ESP32 simulator outside QEMU | Apply correlated grants and revocations, expire its own lease and report the logical output independently. |

The supervised profile is **simulator only**. No physical board, relay or motor is required. The phone view streams over the local USB tunnel. Optional incident clips stay on each recording device. The training overlay measures projected overlap in pixels and cannot establish a physical stopping distance.

## Prevention and response exercise

Use the [inert bench walkthrough](docs/preventive-demo.md) for camera-specific zone editing, signed USB mouse calibration, and two experimental reach patterns. [The evidence map](docs/prevention-traceability.md) connects the documented incidents to the code, controls and limitations. [The response exercise](docs/response-drill.md) explains the QNX deadline, offline guidance and optional attended private phone test. The public build requires no speech API key.

A supervised red crossing from RUNNING starts the spoken guide immediately. In the [opt-in automatic exercise](docs/response-drill.md#automatic-exercise), Windows requests a real call to the consenting private contact only on **Yes, call now** or the QNX **NO_REPLY** event after ten seconds. **I'm OK** cancels the pending call. The simulation-only adapter exercises this flow without a phone. No emergency service is dialed automatically. A full-screen view shows the QNX deadline, both answers and an animated picture for each first aid sentence. It only presents the QNX state. Minimizing it never answers the check.

Read the [implementation handoff](docs/implementation-handoff.md) for paired USB operation, local clips, narration and the response UI. The [hardware handoff](docs/hardware-handoff.md) includes an electrical diagram and bench acceptance checklist. For automated camera tests on a paired installation, start the server with `SC_PHONE=off` and verify DISARMED.

If the simulated controller link is lost, the output stays off and the dashboard makes one automatic attempt to open a new controller session. The exercise still needs a separate Reset and Start. [The recovery rules](docs/implementation-handoff.md#recovery-update--read-before-taking-over) list every condition.

## Project milestones

**H5.9 · Response screen and link recovery** present the QNX injury check on one screen, with the QNX deadline, both answers, one picture per first aid sentence and a protocol track built from QNX events. A lost controller session recovers without restarting the exercise.

**H5.3–H5.8 · Prevention and response** add an adjustable warning band, trajectory plus feed context, opt-in simulator stops, a QNX injury check, a separate alarm indicator and four supervised fault experiments. Early stops are training hypotheses. They never establish an injury or call an emergency service.

**H5.1 · Motion and view comparison** adds a [six-scene QNX advisory replay](docs/showcase.md#motion-and-view-comparison). In Workcell, choose **Compare hand & workpiece motion**. Watch the same reach alongside forward travel, a pause and a reversal. Two connected cameras can compare projected zone classifications. Only the primary camera can withdraw the simulated permit.

**H5.2 · QNX Mission Control and Fault lab** exposes native IPC counters, last-seen client IDs and priorities, decision events, and independent controller feedback. With cameras off, select **Fault lab → Run all** to run [twelve isolated experiments](docs/showcase.md#fault-lab). The tests boot disposable QNX guests with separate simulated controllers. No camera or USB device is required.

![Twelve isolated experiments](docs/media/fault-lab.gif)

*Fault lab breaks SafeCell twelve ways in disposable QNX guests: frozen data, cut serial link, paused VM and more. Sped up.*

**H3 · Hand awareness and sensor fusion** runs two OpenCV hand models locally. A separate QNX process measures projected separation and reconstructs workpiece motion from simulated mouse and photoelectric inputs. The [workcell guide](docs/workcell.md) distinguishes the video feed, supervised side-view replay and the independent first aid training guide.

**H4 · Independent controller** connects a QNX UART process to a separate ESP32 simulator. The [controller guide](docs/controller.md) covers the firmware build, failure cases and local dashboard. The portable C controller runs outside the VM and expires its own grants, even if the guest stops running. The [ESP32 LED bench guide](docs/esp32-bench.md) relays the same UART to a USB board for a desk test with one indicator LED.

**H2 · Native QNX simulation** runs a supervisor, acquisition process, heartbeat, operator and read-only observers on QNX OS 8.0 under QEMU. Stop both sources and a monotonic timer still withdraws permission. Inspect the incident in a local browser, replay the decisions and export the evidence. No physical hardware or cloud inference service is required.

**H1 · Deterministic replay** runs the same C99 decision engine with an injected clock on the host and in QNX. Its nine scenarios provide a repeatable baseline.

## The problem

At 75 ms an acquisition process resends sample 1. At 99 ms a heartbeat arrives. The process appears healthy, yet its last accepted measurement is still the one from 0 ms. Both policies receive exactly the same events.

| Synthetic time | Input | A · Heartbeat only | B · Data freshness |
| ---: | --- | --- | --- |
| 0 ms | Sample 1 | Locked | Locked |
| 1 → 2 ms | Reset, then start | Running | Running |
| 75 ms | Duplicate sample 1 | Running | Running |
| 99 ms | Heartbeat | Running | Running |
| **100 ms** | **Tick** | **Running · 1** | **Locked · stale · 0** |
| 105 ms | Fresh sample 2 | Running | Locked |
| 106 ms | Premature start | Running | Locked |
| 107 ms | Reset | Running | Ready · 0 |
| 108 ms | Start | Running | Running · 1 |

A is the shadow comparison. B is the decision under test. The numbers above describe a training scenario with an injected clock. They have no physical stopping-time interpretation.

## Quick start

Use a Linux shell, including Ubuntu 24.04 under WSL2. The host tests use GCC, GNU Make, Bash and Python 3.10+ with its standard library.

```bash
git clone https://github.com/JosMart04/safecell.git
cd safecell
make test-host
```

This verifies the input fixture, exercises the C reader and compares every decision with the frozen oracle. The full results are in `build/host.csv`.

## Supervised camera demonstration

Complete the [private QNX setup](docs/native.md#private-installation) through `make vision-install` and `make prepare-h2`. Use the same private guest key and a shell with Node 22.12+ and the QNX SDP environment. Run only one dashboard at a time. If the reference dashboard is running, stop it with `make stop-dashboard` before switching profiles.

```bash
source "$HOME/qnx800/qnxsdp-env.sh"
SC_DASHBOARD_PORT=8098 make dashboard-supervised
```

The first launch builds a separate private QNX image with an enforcing security policy. Open [Workcell on localhost](http://127.0.0.1:8098/) and check for **SUPERVISED** and **QNX connected**. The camera starts off.

**Try the inputs without arming the simulator**

- **Play example clip** runs the local Apache-2.0 OpenCV Zoo example through the two models and QNX geometry. Stop the clip or select **Enable camera** to switch to a live input. The example has no control privileges.
- **Workpiece mouse → Capture mouse** on the laptop sends relative motion to a separate QNX observer. Move in both directions and press **Esc** to release. The mouse remains available with both cameras. Browser input combines pointing devices.
- **QNX trajectory** shows an experimental, advisory projection over at most 500 ms of image motion. A dashed line indicates a possible intersection. The estimate is relative to capture time, has no physical scale and cannot trigger a stop alone. With Predictive stop enabled, a projected approach and a qualifying fixed-sensor pause or reversal can withdraw the simulated permit.
- **[3D rehearsal](docs/box-rehearsal.md)** shows two hands, a box and a fixed optical mouse from three angles. Pause on the QNX decision or step through the four synthetic scenes. The replay has no device or phone authority.
- **Incidents → Decision evidence** reconstructs the selected hand landmarks and zone, the QNX trigger and independently matched simulator acknowledgments. Export JSONL to retain the observations without camera images. See [interpretation and limits](docs/supervised.md#trajectory-and-incident-evidence).

1. Select **Enable camera** on the device that should supervise the session. Show an open hand outside the yellow band until **HAND TRACKED** appears.
2. Keep the hand visible. Select **Reset**, wait for **READY**, then select **Start**. Confirm both **QNX PERMIT 1** and **OUTPUT ON**.
3. Move through yellow and into red. Compare the QNX decision with the simulator's independently reported output.
4. Answer the exercise check with **I'm OK** or close it after the timeout. Open **Incidents** to inspect the first cause and capture ID. Return to **Workcell**, move the hand back outside both bands and repeat **Reset** and **Start**.

| Observation during a running session | QNX policy B | ESP32 simulator |
| --- | --- | --- |
| Hand reaches yellow with valid tracking and no predictive trip | Warning, permit 1 | ON |
| Paused or rapidly reversing feed plus a projected reach, optional predictive demo | PAUSED_REACH or REVERSAL_REACH, permit 0 | OFF and brief alarm |
| Hand enters the red rectangle | `ZONE_ENTRY`, permit 0 | OFF after revocation |
| Tracking expires or the camera disconnects | `VISION_LOST`, permit 0 | OFF after revocation or lease expiry |
| Hand returns after a lock | Locked until manual recovery | OFF |

Policy A remains a heartbeat-only comparison. Only B can authorize a renewal. The [profile guide](docs/supervised.md) explains the 350 ms vision window, disconnect handling and recovery. This application setting provides no guarantee of physical response time.

### Laptop and USB phone together

With the dashboard on port 8098, connect an authorized Android phone over USB. In Windows run `adb -d reverse --no-rebind tcp:8139 tcp:8098`. Open `http://127.0.0.1:8139/` on the phone and [Workcell](http://127.0.0.1:8098/) on the laptop. Enable the desired **Supervised** camera first, then the **Advisory** camera. Both appear on the laptop with independent hand overlays. Only the supervised device can reset or start the simulator. See [two-camera setup and switching](docs/supervised.md#two-cameras-on-the-laptop).

### Verify without a camera

Leave the supervised dashboard running with the camera off. In a second terminal at the repository root, run the following command.

```bash
SC_DASHBOARD_PORT=8098 make verify-supervised
SC_DASHBOARD_PORT=8098 make verify-dual
```

The [integration test](tests/controller/supervised.py) sends OpenCV Zoo example frames through the browser's binary input format. It checks the yellow warning, red entry, permit withdrawal, controller feedback, first cause, paused frames, lost visibility, camera disconnect and manual recovery. It also checks that a second camera owner and stale commands are rejected. The test leaves the simulator locked with its output off. It does not measure live camera accuracy.

## Native QNX console

The reference profiles below run scripted faults. Their camera feeds are advisory. Use [the supervised profile](#supervised-camera-demonstration) for camera-driven permit withdrawal.

Use Ubuntu 24.04 or WSL2, your licensed QNX SDP 8.0, QEMU, OpenSSH, Python 3.12 with venv, Node 22 and npm. Follow the [H2 setup and test guide](docs/native.md) for the private guest key and prerequisites. Start in the repository root.

```bash
source "$HOME/qnx800/qnxsdp-env.sh"
make vision-install
make prepare-h2   # once per private image pair
make test-h2
make test-h3
make dashboard
```

Open [127.0.0.1:8088](http://127.0.0.1:8088/). Wait for **Frozen capture**, then choose **Fault lab → Frozen capture → Review capture**. The cursor starts at the lock. Step from **Last renewal** to **Lock**, **New sample**, **Reset** and **Restart**. Try **Total silence** to compare the decisions when both sources pause. The scripted operator sends separate commands in QNX. Browser playback never controls the supervisor.

**Workcell** opens on a prerecorded OpenCV Zoo example. The independent side view shows a scripted approach, reversal, frozen capture, lost visibility and recovery. **Enable camera** requests video only and enables projected alerts and local warning tones. **Zone** adjusts the active rectangle. Keep the camera off for a fully hardware-free run. **First aid → Start practice drill** is a local exercise with citations and optional spoken prompts. The standalone guide cannot contact emergency services.

To include the H4 controller, stop the previous dashboard and run the following after H2 setup and vision installation.

```bash
make test-h4
export SC_DASHBOARD_PORT=8098
make dashboard-h4
```

Open [SafeCell on loopback](http://127.0.0.1:8098/) and select **Session**. The ESP32 simulator card separates the QNX permit, acknowledgment and logical output. Relay contact and rotation remain unknown. The optional [physical input bench](docs/usb-camera.md) supports a USB phone camera, a laptop feed and relative mouse counts. Start it with `SC_BENCH=1` and choose **Workcell → Sensor bench**. The laptop camera and the mouse start from the page. The phone needs one `adb reverse` command, shown on the page.

Choose **Workcell → 3D table** for an interactive view of the QNX exercise. Drag or use the arrow keys to orbit and zoom. **Pause view** freezes the buffered events on a colored timeline of QNX states that you can step through. A frozen capture keeps its last landmarks in grey. The display uses illustrative depth. It does not estimate physical depth or simulate mechanical stopping. Hidden tabs release their example streams. A live camera keeps running.

Run `make verify-workcell verify-dashboard` in a second terminal to check the streams, both recoveries and both export formats. Use Ctrl+C or `make stop-dashboard` to stop the simulation.

## Run the QNX demo

Use your own licensed [QNX SDP 8.0 installation](https://www.qnx.com/developers/docs/qnxeverywhere/introduction.html), QEMU x86_64, OpenSSH client tools and a **private copy** of a QNX image. Follow the [one-time VM setup](docs/qnx-setup.md) to create the copy and pin its SSH identity.

```bash
source "$HOME/qnx800/qnxsdp-env.sh"
make check-env
make demo-qnx
```

One command builds both executables, runs the host checks, starts an isolated snapshot, verifies the guest, runs the QNX binary and stops that VM. The last table comes from the guest CSV. Expect these lines.

```text
Verified guest  QNX 8.0.0 x86_64
Guest replay  rows=72 malformed=0  exit=0
PASS  B matched 72/72 rows across 9 cases
PASS  Exact A/B divergences (5)  replayed@100, replayed@105, replayed@106, replayed@107, invalid@100
PASS  replayed@100  A=RUNNING/OK/1  B=LOCKED/STALE/0
PASS  Host and guest CSV files are byte-identical
```

Use `make build-qnx` to cross-compile without booting. Use `make verify-replay` to recheck the recorded files offline without starting QEMU.

## Evidence of QNX use

| What to inspect | Where to look |
| --- | --- |
| Supervised crossing and recovery | [Observation-only role](src/qnx/security/vision.pol), [guest fusion](src/qnx/fusion/sc_fusion_main.c), [supervisor](src/qnx/supervisor/sc_supervisor.c), [UART link](src/qnx/link/sc_link.c) and [end-to-end verification](tests/controller/supervised.py) |
| Hand and workpiece observations | [OpenCV adapter](host/vision/detector.py), [guest input reader](src/qnx/fusion/sc_fusion_main.c), [C fusion rules](src/core/sc_fusion.c) and [guest equivalence tests](tests/vision/run.py) |
| Prevention patterns | [Feed pause and reversal](src/core/sc_motion.c), [projected reach](src/core/sc_prediction.c), [view agreement](src/core/sc_context.c) and [the paired camera and mouse test](tests/controller/prevention.py) |
| Injury check and deadline | `R_CHECK` and `expire_vision` in [the supervisor](src/qnx/supervisor/sc_supervisor.c) use a QNX pulse or the next IPC request. [The automatic test](tests/controller/automatic.py) covers cancel, accept and silence |
| Isolated fault experiments | [Twelve cases](tools/qnx/fault_lab.py) in disposable QNX guests and [their assertions](tests/controller/faults.py) |
| Native supervisor | [QNX IPC and pulses](src/qnx/supervisor/sc_supervisor.c), [role policy](src/qnx/security/safecell.pol) and [kernel trace verification](tools/qnx/verify_native.py) |
| Observer isolation | [Read-only resource manager](src/qnx/statusfs/sc_statusfs.c), [history consumer](src/qnx/recorder/sc_recorder.c) and [local dashboard service](host/api/server.py) |
| Fault injection | [Guest scenario](tools/qnx/session.sh) and [IPC probes](tests/integration/sc_probe.c) |
| Target compilation | [Makefile](Makefile) uses `qcc -Vgcc_ntox86_64 -std=c99` |
| Execution inside QNX | [Guest runner](tools/qnx/guest.py) verifies the OS, transfers two files and invokes `./sc-replay inputs.csv` |
| Decision logic | [sc_step](src/core/sc_core.c) evaluates expiry before each event. [replay](src/replay/sc_replay.c) feeds both policies the same timestamp |
| Verification | [Independent comparator](tests/compare.py) checks the ordered output. [Evidence](docs/qnx-evidence.md) records the target result and file digest |

### Output from the target

Native processes in the supervised guest, from `uname -a` and `pidin -F "%a %N %p %J"`. A state of `RECEIVE` means the server is blocked waiting for a message.

```text
QNX noname 8.0.0 2026/10/30-09:10:05EDT x86pc x86_64
  815126 sc-supervisor       15r RECEIVE
  839703 sc-statusfs         10r RECEIVE
  839704 sc-heartbeat        15r NANOSLEEP
  909337 sc-link             15r NANOSLEEP
  909338 sc-recorder         10r NANOSLEEP
 5029918 sc-fusion           12r REPLY
```

Decisions recorded during one attended laptop camera crossing. Shadow policy A keeps running on the heartbeat. Policy B locks on the vision message, and the unanswered check closes on the QNX deadline. `ms` is guest uptime.

```text
ms       event       trigger      A        B        permit  response
2378850  TICK        TIMER_PULSE  RUNNING  RUNNING  1       CLOSED
2378856  ZONE_ENTRY  VISION_IPC   RUNNING  LOCKED   0       CHECK
2388859  NO_REPLY    IPC_CHECK    RUNNING  LOCKED   0       NO_REPLY
2415341  CHECK_OK    IPC          RUNNING  LOCKED   0       CLOSED
```

The displayed priority can change while a server handles a client message, because QNX message passing carries the sender's priority.

## Architecture and reproducibility

```text
                    Host
  acceptance.csv ── six input columns ─┬─ GCC executable  ── host.csv ─┐
         │                             │                                │
         │                             └─ QNX executable  ── qnx.csv ──┤
         │                                  inside QEMU                 │
         └──── expected decisions ──────────────────────────────── verifier
```

For H1, only the executable and input columns reach the guest. Every new case initializes two independent contexts. Within a case, file order breaks ties between equal timestamps. The replay engine never consults the expected decisions.

The [nine scenarios](tests/fixtures/acceptance.csv) cover startup, periodic input, replayed samples, deadline boundaries, silence, malformed acquisition events, manual stops, reconnection and reversal. See [testing and the CSV contract](docs/testing.md) for negative tests and custom inputs.

## Project timeline and limitations

The team created the decision core and scenarios in December 2026. H1 packages the original core with stricter input handling, independent regression checks and a reproducible QNX runner. [Design history](docs/decisions/0001-replay.md) records what was retained and why.

H2 integrates the team's QNX isolation, trace and IPC experiments. [Integration decisions](docs/decisions/0002-native.md) explain which parts changed. All H1 events, including `TICK`, are file inputs. H2 uses simulated sources and real QNX timer pulses. H3 adds inference and fusion. H4 adds the independent controller and fault tests. The supervised profile connects these components in a camera-driven exercise with a simulated output. H5 adds prevention patterns, the injury check, the private contact exercise, link recovery and the response screen.

Physical optical calibration, webcam accuracy, physical ESP32 validation and operator trials remain open. SafeCell is an educational prototype. It must never be used to protect people or operate machinery.

## Team

- Josue Martines · [@JosMart04](https://github.com/JosMart04)
- Pedro Yanyachi · [@PedroYP](https://github.com/PedroYP)

## Third-party dependencies and license

The original SafeCell work is available under the [MIT license](LICENSE). [Third-party notices](THIRD_PARTY_NOTICES.md) describe the external build and runtime requirements. Obtain the QNX tools and images directly from QNX under your own license.
