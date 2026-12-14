# SafeCell

**What happens when a sensor process is alive, but its data is dead?**

[Open the QNX console](#native-qnx-console) · [Run the replay](#run-the-qnx-demo) · [Inspect the evidence](docs/qnx-evidence.md) · [MIT license](LICENSE)

SafeCell is a workshop training demonstrator for the QNX Global Hackathon 2026, Robotics & Medical. An instructor can replay a failed acquisition, see exactly when permission was withdrawn, and show why recovery requires two deliberate actions.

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

## Native QNX console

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

**Workcell** opens on a prerecorded OpenCV Zoo example. The independent side view shows a scripted approach, reversal, frozen capture, lost visibility and recovery. **Enable camera** requests video only and enables projected alerts and local warning tones. **Zone** adjusts the active rectangle. Keep the camera off for a fully hardware-free run. **First aid → Start practice drill** is a local exercise with citations and optional spoken prompts. The app cannot dispatch help.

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
| Hand and workpiece observations | [OpenCV adapter](host/vision/detector.py), [guest input reader](src/qnx/fusion/sc_fusion_main.c), [C fusion rules](src/core/sc_fusion.c) and [guest equivalence tests](tests/vision/run.py) |
| Native supervisor | [QNX IPC and pulses](src/qnx/supervisor/sc_supervisor.c), [role policy](src/qnx/security/safecell.pol) and [kernel trace verification](tools/qnx/verify_native.py) |
| Observer isolation | [Read-only resource manager](src/qnx/statusfs/sc_statusfs.c), [history consumer](src/qnx/recorder/sc_recorder.c) and [local dashboard service](host/api/server.py) |
| Fault injection | [Guest scenario](tools/qnx/session.sh) and [IPC probes](tests/integration/sc_probe.c) |
| Target compilation | [Makefile](Makefile) uses `qcc -Vgcc_ntox86_64 -std=c99` |
| Execution inside QNX | [Guest runner](tools/qnx/guest.py) verifies the OS, transfers two files and invokes `./sc-replay inputs.csv` |
| Decision logic | [sc_step](src/core/sc_core.c) evaluates expiry before each event. [replay](src/replay/sc_replay.c) feeds both policies the same timestamp |
| Verification | [Independent comparator](tests/compare.py) checks the ordered output. [Evidence](docs/qnx-evidence.md) records the target result and file digest |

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

H2 integrates the team's QNX isolation, trace and IPC experiments. [Integration decisions](docs/decisions/0002-native.md) explain which parts changed. All H1 events, including `TICK`, are file inputs. H2 uses simulated sources and real QNX timer pulses. H3 adds inference and fusion with file-based and synthetic tests. Physical optical calibration, webcam accuracy, ESP32 integration and operator trials remain open. SafeCell is an educational prototype. It must never be used to protect people or operate machinery.

## Third-party dependencies and license

The original SafeCell work is available under the [MIT license](LICENSE). [Third-party notices](THIRD_PARTY_NOTICES.md) describe the external build and runtime requirements. Obtain the QNX tools and images directly from QNX under your own license.
