# Workcell, vision and first aid

This guide describes the reference profile. The optional [supervised simulator](supervised.md) uses a separate QNX observation role and lets camera detections withdraw simulated permission.

H3 runs as a hardware-free exercise. The two panels on the Workcell screen intentionally show different inputs. The camera panel processes pixels. The side view plays a coordinated synthetic exercise. Both use the same projection code inside QNX.

## Setup

Use the [native setup guide](native.md) for the licensed QNX environment and SSH key. The tested host is Ubuntu 24.04 x86_64 under WSL2 with Python 3.12 and Node 22. Run the following commands from the repository root.

```bash
source "$HOME/qnx800/qnxsdp-env.sh"
make vision-install
make test-web
make test-h3-host
# Run make prepare-h2 once if the private image pair has not been built.
make test-h3
make dashboard
```

The [asset manifest](../host/vision/assets.py) downloads two ONNX models, two upstream Python adapters and the OpenCV Zoo palm example from a pinned revision. Each file is verified before use. Do not substitute arbitrary Python files. `make vision-install` uses the distribution's eSpeak NG if installed. On Ubuntu x86_64 the alternative is to download and unpack the distribution packages into `build/h3/speech`. No root privileges are needed. The [renderer](../tools/build/narration.py) creates local English audio under `web/dist`. These files are disposable and never pushed to GitHub.

Open [localhost](http://127.0.0.1:8088/). If Windows has a stale WSL forwarding entry, choose an unused port with `export SC_DASHBOARD_PORT=8098` before starting the dashboard, and use [the alternate loopback URL](http://127.0.0.1:8098/). Use the same environment setting in a second shell for `make verify-workcell verify-dashboard`. A running H2 dashboard must be stopped before starting a new guest. `make stop-dashboard` stops just the identified session.

## Camera and privacy

- The default 70-frame prerecorded example already contains the upstream palm detector's annotations and FPS text. These embedded markings are part of the source. SafeCell draws its own connected landmarks and projected zone, and labels the source PRERECORDED. No physical input is required.
- **Enable camera** asks the browser for a user-facing camera with a preferred resolution of 640 × 480 at 30 FPS and audio disabled. Select the laptop camera in the browser if several devices are available. Use a browser with local camera access and video frame callbacks. The preview stays mounted during navigation and becomes a smaller monitor away from Workcell. Stop the camera explicitly or close the page. A device permission denial leaves the example available.
- The default pixel zone is active immediately. An amber warning band defaults to 55 px. Select Zone to adjust it on live inputs. Entry into the red rectangle triggers a stronger alert. A recent alert stays visible for 700 ms after a crossing. **Mute** silences local tones. The prerecorded clip is always silent. Here the feed is advisory. The separate supervised simulator has [additional rules](preventive-demo.md).
- Use **Zone** to edit the dashed white draft. The active red projection remains in force until **Apply zone**. The preview and inference use the same centered 4:3 crop. This is a projected training overlay with no physical depth or stopping-distance estimate. [USB camera feasibility](usb-camera.md) explains optional video sources.
- Browser video stays at its negotiated resolution. Analysis sends one 320 × 240 RGBA frame at a time with no WebSocket deflate. The adapter restores the 640 × 480 model coordinate space. This reduces raw pixel bytes by 75 percent. Fine details may be lost. Round trip measures browser submission to matched response. It excludes camera acquisition and rendering. Replies at or beyond 350 ms are discarded.
- The browser displays the MediaStream directly. A single outstanding inference request samples the most recent presented frame. The browser sends uncompressed pixels to the loopback API and discards stale results. Frames are processed in memory. Only the public clip is encoded for display by the API. Camera frames never reach QNX, the recorder, disk or a remote inference service. The browser can suspend a hidden tab. The preview is advisory and can lag a moving hand.
- The [host adapter](../host/vision/detector.py) runs OpenCV DNN on the CPU, then estimates 21 joints for at most two hands. Each stream has its own recent wrist and palm proposals. A previous palm can propose a crop when detection drops out. The pose model must validate it again on the current image. A low-contrast frame clears tracks. A lack of detections never establishes that the zone is safe.

## QNX data path

```text
Browser preview ── latest local frame ── OpenCV palm and pose ──┐
OpenCV Zoo clip ── local file decoder ── OpenCV palm and pose ──┤
Scripted mouse, photoeye and annotated joints ──────────────────┤
                                                       separate streams
                                                               │
WSL host ── pinned SSH ── QNX sc-fusion ── JSON reply ── local WebSocket
```

The [bridge](../host/api/workcell.py) uses separate authenticated SSH pipes for replay and camera streams. It starts a native `sc-fusion` process in the existing restricted `sc_netcam_t` observation role at requested priority 12. This role has no connection to the permit authority or virtual UART. This reuses H2's enforcing image and avoids a new guest network listener. QNX parses bounded integer metadata and returns a decision for the matching session, sequence and capture. The host serves that result. No browser input can issue a supervisor command.

The SC3 input is one ASCII line with a maximum of 1,023 bytes including newline. The [encoder](../host/vision/observations.py) and [reader](../src/qnx/fusion/sc_fusion_main.c) use this order.

```text
SC3 mode session sequence now_ms capture_id captured_ms quality calibrated x y w h mouse counts microns_per_count photo action hand_count [x0 y0 ... x20 y20]...
```

Each stream uses a single relative time domain. The clip and camera report source time plus the host processing duration. No absolute host clock is subtracted from guest time. The browser separately rejects camera round trips of 350 ms or more. Replay injects source time. The C code rejects decreasing identities, repeated sequences, inconsistent capture identities, invalid lengths or coordinates, future timestamps and mode or scale changes within a session.

| Input | Meaning |
| --- | --- |
| mode | 0 synthetic replay, 1 prerecorded clip, 2 browser camera |
| quality | 0 disconnected, 1 uncertain, 2 visible |
| zone | calibrated flag and rectangle in projected 640 × 480 pixels |
| motion | connection flag, signed cumulative counts, micrometers per count and photoelectric level. Level −1 is unavailable |
| action | 0 none, 1 reset, 2 start. Restricted to the replay script |

The [fusion core](../src/core/sc_fusion.c) checks each finger and palm segment against the rectangle. Intersections produce ZONE ENTRY. Separations up to 55 pixels produce PROXIMITY WARNING. The 350 ms vision budget and geometric threshold are exercise parameters. A partial observation cannot conceal an observed intersection. A frozen capture expires even if transport sequences keep advancing.

The photoelectric reference requires two matching observations. It uses the count at the first rising-edge observation. A reverse crossing cannot reset the origin. Three negative increments flag sustained reversal. A contradictory new reference invalidates absolute position. The replay scale of 250 µm per count is illustrative and can be changed under **Calibrate**. The initial board position is unknown until the reference is established.

The **Supervised replay** state is a separate educational latch inside QNX. It can lock on lost observations, proximity, reverse travel or inconsistency. Its first cause persists through the incident. Only a scripted reset and start can restore RUNNING. Video observations always return ADVISORY. The H2 supervisor remains the only permit authority and continues its independent fault cycle on **Session**.

## First aid guide

First aid is an optional training aid for Lima, Peru. In a real emergency call SAMU at **106** immediately using a phone and follow the dispatcher. Do not wait for SafeCell. [Peru Ministry of Health, SAMU](https://www.gob.pe/1013-solicitar-atencion-medida-en-caso-de-emergencia.samu).

**First aid → Start practice drill** starts a labeled rehearsal and offers no dialing link. The distinct emergency confirmation reveals a user-operated `tel:106` link. It requests the device dialer. Desktop systems may have no compatible handler. The app cannot place a background call, detect a connection or confirm an ambulance dispatch. No calls are triggered from sensor state, search, playback or testing.

The local assistant ranks short example questions by token similarity, then asks the user to choose a matching topic. It limits responses to [fixed, cited English guidance](../web/src/guide.json), offers a fallback on ambiguous input and never assigns a diagnosis. Search stays in the page. The guide never listens to a microphone, requests location or stores health information. Narration starts after confirmation when enabled. It uses prerecorded local prompts or a local browser voice when available. A text-only path remains usable without audio.

The guide cites [MINSA on scene safety and reporting](https://www.gob.pe/16784), [WHO and ICRC Basic Emergency Care, PDF page 180](https://hlh.who.int/docs/librariesprovider4/clinical-care/who-icrc-basic-emergency-care.pdf#page=180), [American Red Cross first aid](https://www.redcross.org/take-a-class/first-aid/performing-first-aid/first-aid-steps), [severe bleeding](https://www.redcross.org/take-a-class/resources/learn-first-aid/bleeding-life-threatening-external) and [MedlinePlus on traumatic amputation](https://medlineplus.gov/ency/article/000006.htm). These are external references. No clinical validation or institutional endorsement is claimed. Clinical review and an authorized emergency communications integration are separate future work.
