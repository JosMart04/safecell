# SafeCell implementation handoff

**Start here.** The response screen described below is implemented. Preserve the QNX decision path and its incident identity. Keep project text, code, tests, commits and demo assets in English. This project is an inert training demonstrator. It does not detect injury, deliver medical care or control a cutting machine.

## Recovery update · Read before taking over

The previous intermittent failure was a retired source (SOURCE_LOST, simulator EXPIRED) with a camera socket still open. A separate missing simulator snapshot made the Windows companion exit. The first recorded incident cause can still read ZONE_ENTRY even when the current blocking condition is a lost source.

- [Supervised transport](../host/api/supervised.py) gets one automatic attempt per outage only after the response is closed or idle, the simulated output is confirmed off, QNX is locked with permit zero, and no lab or command is running. It releases old streams, rechecks the conditions and waits for an acknowledged source session. A failed attempt leaves a manual retry button. Do not add RESET or START to this path.
- [Workcell](../web/src/Workcell.tsx) retains the video tracks and suspends the observation sockets. Wait for relinking=false before reopening. The old camera token must fail. Recheck tracking before attempting Reset. A manual response in progress has priority over transport recovery.
- LINK_WAIT is a paused private companion. The listener survives absent controller snapshots. After loss, a fresh locked session with a closed check is needed before future calls. No missed calls are replayed. Never weaken the origin or guest deadline checks. Real hardware, shutdown and operator stop remain separate cases.
- Verified with a simulated phone and an open file-fed camera. A deliberate 850 ms pause of the disposable QEMU process produced a local controller expiry. A new QNX session stayed locked, rejected the previous owner, accepted explicit Reset and Start and handled the next crossing. The subsequent automatic response suite passed. The original field stall's underlying scheduling cause was not established. No new real call was placed to test this fix.

## Run the next session

Use the local checkout, including its ignored toolchains and private configuration. Check `git status -sb` and `git log -10 --oneline` before modifying it. A public checkout may lack local commits. Never replace the workspace with an older remote or copy secrets into a prompt. For a clean environment start with [QNX setup](qnx-setup.md), [native build](native.md), [controller](controller.md) and [supervised demo](supervised.md).

```bash
cd ~/qnx-hackathon/safecell
source ~/qnx800/qnxsdp-env.sh
# This workstation uses Node 22.24.0 under nvm.
export PATH="$HOME/.nvm/versions/node/v22.24.0/bin:$PATH"
export SC_DASHBOARD_PORT=8098
make dashboard-supervised
```

Use [the laptop dashboard](http://127.0.0.1:8098/) and Chrome on the Galaxy at `http://127.0.0.1:8139/`. Refresh both after rebuilding. One QEMU guest at a time. To replace a running backend first wait for an idle, locked session, save required evidence, stop both cameras, then use `make stop-dashboard`. A restart clears in-memory history. Frontend-only changes can use `make test-web` followed by a hard refresh. Save any local clips first.

1. Confirm USB debugging is authorized on the powered phone. The paired Windows companion selects the first consenting private test contact. Read [the call procedure](response-drill.md) before testing. No public service is called by the app. No call is needed to test the UI.
2. Start the laptop camera first. Check that it says Supervised. Then open the rear phone camera for the second view. Keep Chrome visible. Align each zone independently. The laptop controls Reset and Start in this arrangement. A phone with the screen locked may still originate a call on this tested handset, but camera and torch availability require separate verification.
3. Recording is an explicit choice on each screen. Only enable it with everyone's consent. Keep the work surface inert. Leave Predictive stop off for the injury-check scenario. Show a tracked open hand away from both bands. Reset to READY, Start to RUNNING and permit 1. Cross the virtual red zone on the supervising feed.
4. Expect simulated permission 0, CHECK, immediate guidance and a ten-second choice. Choose **I'm OK** to cancel. **Yes, call now** requests immediate private help in automatic mode. Silence triggers NO_REPLY. **Call private contact now** outside a check also requests a real call. The adapter allows one attempt per incident and has a 30-second cooldown across calls. Never operate these controls in unattended tests with a paired companion.
5. Close check after guidance. Save and discard each clip on its originating device. Wait for Automatic private call before another demonstration. If Android switched to its dialer, return to Chrome and restore the second view. Recovery always requires separate Reset and Start.

## Component contract for the overlay

| Owner | File | Contract |
|---|---|---|
| Supervisor | [sc_supervisor.c](../src/qnx/supervisor/sc_supervisor.c) | A confirmed entry from RUNNING latches LOCKED and CHECK. The monotonic deadline belongs to QNX. Its native pulse or incoming work can expire it. A predictive stop, READY crossing or lost tracking does not imply an injury. |
| Observation | [server.py](../host/api/server.py), [supervised.py](../host/api/supervised.py) | `/api/v1/telemetry` and `/api/v1/status` carry the current snapshot, history, camera attribution and phone state. Use the event stream for UI. Never send a request simply because a timer animation reached zero. |
| Call | [private_call.py](../tools/windows/private_call.py) | Launches outside QNX. Uses baseline, run, session, workcell origin, actual response transition, freshness, one local claim and a paired USB identity. The explicit private call route uses a dedicated manual incident ID. No browser component receives a phone number. |
| Response | [Response.tsx](../web/src/Response.tsx), [EmergencyOverlay.tsx](../web/src/EmergencyOverlay.tsx) | The panel owns the incident key, the actions and the single audio element. The overlay only presents them. Keep one mounted response panel near the top of [main.tsx](../web/src/main.tsx). Keep the existing action handlers, headers, generations, consent branches and status reporting. Retain the independent manual [first aid view](../web/src/Assistance.tsx). |
| Pictures | [narration.ts](../web/src/narration.ts), [ResponseScene.tsx](../web/src/ResponseScene.tsx) | One drawn picture per reviewed sentence. The position comes from the audible clock of the existing player. Without sound the pictures advance at reading pace. If guide.json changes, update the picture list. The browser check fails on a mismatch. |
| Device controls | [deviceControls.ts](../web/src/deviceControls.ts) | The camera owner publishes its preview, recording, clip and torch controls. The modal repeats them because the page behind it is inert. No track is reopened. |
| Narration | [useResponseVoice.ts](../web/src/useResponseVoice.ts) | Pass the stable incident key, manual reading flag and phone flag. Mount its audio ref once. Use index, state, active, toggle and select. The hook handles one narration per origin with Web Locks, local fallback, cleanup and a four-second pause. The states are idle, playing, pause, elsewhere, blocked and done. |
| Content | [guide.json](../web/src/guide.json), [assistance.ts](../web/src/assistance.ts) | Render title, text and linked references for the current topic. Sequence is safety, bleeding, part, support. Conditional guidance is not a diagnosis. Reuse reviewed text. Keep private studio assets outside Git. |
| Camera effects | [responseEffects.ts](../web/src/responseEffects.ts), [IncidentMedia.tsx](../web/src/IncidentMedia.tsx) | A single response key combines the run and QNX response ID. Valid only on connected, supervised, simulated, locked, permit-zero snapshots in CHECK, HELP or NO_REPLY outside Fault lab. A phase change within that key must never restart recording, guidance or torch. The same preview remains mounted during navigation. |
| Physical bench | [hardware-handoff.md](hardware-handoff.md) | Separate USB indicator profile. No automatic bridging of camera decisions to physical outputs. |

### Non-negotiable UI behavior

- Display the actual QNX state and remaining `max(0, ceil((deadline - ms)/1000))` during CHECK. Never subtract browser time from guest time. A delayed frame is not authorization. Preserve the first cause, permit and incident ID.
- Keep cancellation and explicit help visible above the fold during CHECK. Distinguish real private, simulation, cooldown, USB unavailable and local-only modes. Never relabel REQUEST_SENT as ringing, answered or emergency services dispatched.
- Use a single overlay with meaningful focus order, large touch targets and Escape behavior that never sends HELP or CHECK_OK implicitly. Restore focus when closed. Animate the visual explanation from the current narration index. Respect reduced motion. Keep pause, replay, skip, captions, references and manual help available without a microphone.
- Keep CHECK, HELP and NO_REPLY on the same component instance. Do not mount a second voice player in an animation, a mirror preview or a modal. Do not restart narration in response to 200 ms telemetry updates. Keep secondary phone audio muted by default. The response hook pauses warning tones during the drill through Workcell. A second browser profile, another hostname or a separate device is outside the scope of a single Web Lock.
- Keep `Preview` and the local video track alive when showing the overlay. Do not reopen the camera. Surface recording activity and a stop action. Allow review or a shortcut back to the clip, with no automatic upload. If a device cannot record or light its torch, keep voice, private call state and cancellation available.
- Ignore screenshots that show the old one-hour limit, the old Windows popup, immediate dialing on crossing or D26 as a relay output. None describes the current automatic demonstration.

### Response screen

The screen opens on an open QNX response and uses the native modal dialog. Yellow asks, green guides and dark reports the state. The countdown shows guest time only. Focus starts on the question, and the answers accept a click 0.45 s after opening, so a key or click already in progress cannot answer the check. Escape and Minimize return to the compact card with every control. A minimized incident stays minimized, and the next one opens again. The First aid page and the 3D rehearsal keep the compact card.

The track at the bottom repeats the incident row, the permit, the response event with its trigger and the adapter status. It never infers an answer or a dispatch. If telemetry drops, the screen keeps the first aid steps and the voice, marks the status unknown and disables the actions. It closes when QNX reports a closed check or another run.

### Timing and privacy limits

The local recorder uses the existing video track alone, targets 650 kbit/s and stops on closure, manual cancellation, loss of telemetry, camera end or the eight-second timer. The browser may defer timers in the background. A four-MiB chunk budget rejects oversized recordings. The single unsaved clip blocks further captures until discarded. No microphone, pre-roll, server archive or automatic file download. Each filename contains the run, response ID and device role. The same ID permits correlation, not frame-level synchronization.

The phone requests the torch on the existing rear track during an open response and releases the automatic request at closure or after 90 seconds. An operator can switch it off. A previously manual light remains under manual control. Camera use by Android or the phone dialer can change availability. These optional browser consumers are independent of QNX IPC and cannot renew a permit. See [MediaRecorder](https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder), [W3C image capture constraints](https://www.w3.org/TR/image-capture/), [camera resource limits](https://developer.android.com/reference/android/hardware/camera2/CameraManager#setTorchMode(java.lang.String,%20boolean)) and [Web Locks](https://developer.mozilla.org/en-US/docs/Web/API/LockManager/request).

## Safe verification

```bash
# Offline checks
make test-web
make test-h4-host
make test-media-browser
# Visit http://127.0.0.1:8196/ and http://127.0.0.1:8196/overlay.html until DONE.
# The second page also shows every picture. Stop the test server with Ctrl+C.
```

For a QNX regression use a separate clean launch with real calls disabled. Close the existing session first. Do not aim automated workcell frames at a real adapter.

```bash
SC_PHONE=off SC_DASHBOARD_PORT=8098 make dashboard-supervised
# In another WSL terminal after checking DISARMED and no camera owners
SC_DASHBOARD_PORT=8098 .venv/bin/python -m tests.controller.link_recovery
SC_DASHBOARD_PORT=8098 .venv/bin/python -m tests.controller.automatic
```

Return to a normal supervised launch after the tests. In Windows use `adb -d get-state` to check the phone. A second authorized USB device, changed serial, missing ADB or unauthorized debugging prevents pairing. When the automatic launch is active do not start a second companion. The named Windows mutex protects the automatic instance. SC_PHONE=off suppresses automatic launch. Stop any already running real companion before testing. A missing voice can be caused by autoplay policy. Try Replay voice. A missing question requires checking previous_b, camera ownership, first cause and actual red entry.

### Evidence at handoff

| Evidence | Scope |
|---|---|
| 40 Python integration tests and two local guide tests passed | Includes simulated USB replacement, an elapsed time greater than one hour, temporary telemetry failure and duplicate handling. The long duration uses a controlled clock. |
| Ten browser assertions passed | Two simultaneous synthetic video streams, independent browser recording and decoding, two React response panels, mocked speech completion and mocked torch constraints. No physical camera was used. |
| 28 response screen assertions passed | Mock QNX frames in Edge. Deadline, focus, Escape, lost link, minimized state, request headers and one picture per sentence. No request leaves the page. |
| Response screen observed against the QNX guest | The automatic suite ran with file-fed camera frames and a simulated phone while a separate browser read the screen. The displayed sequence ended in NO_REPLY on TIMER_PULSE at +10.0 s. No real call was enabled. |
| Supervised QNX automatic suite passed | Unlabelled client rejection, cancellation, early HELP, unanswered CHECK, stop and disarm. Simulated phone and controller. |
| Windows companion started with the paired Galaxy | Local status AUTO_READY with no hourly timeout and USB mapping present. The running log also showed AUTO_READY → USB_WAIT → AUTO_READY without restarting. Previous attended tests verified ringing after the deadline and continuous voice. No new real call was made during this revision. |
| Host controller suite and four serial tests passed | Pseudo-terminal only. The optional indicator profile compiled for ESP32. |
| Outstanding physical evidence | Torch availability and actual light on this Galaxy with Chrome open, two clips through the dialer transition, current voice pacing heard on the target laptop, a controlled USB unplug and replug while observing the status, and all bench acceptance rows. |

## Suggested next task

Check the response screen on the Galaxy in Chrome and listen to the narration on the target laptop. Demonstrate cancellation first, then a simulated timeout with narration and recording enabled. Keep the existing phone contract and QNX code untouched. Review the [prevention evidence](prevention-traceability.md), [response drill](response-drill.md) and [bench boundary](hardware-handoff.md) before editing assertions in the video. Do not release private logs, contact settings, generated studio audio, SDK content or unreviewed footage.
