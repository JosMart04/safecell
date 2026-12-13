# Native QNX simulation

SafeCell H2 is a local training exercise. The guest uses the QNX monotonic clock, kernel messages, a timer, trace events and security types. The sources and operator are scripted. The permit is a software decision only. The dashboard and the independent verification process run on the host.

## Private installation

Use Ubuntu 24.04 on Linux or WSL2. Install a licensed QNX SDP 8.0 for Linux with the x86_64 target, QEMU image builder, security policy tools and trace tools. Provide GCC, GNU Make, Bash, QEMU x86_64 with TCG, OpenSSH, Python 3.12 with venv and pip, Node 22.12+ and npm. The tested browser build used Node 22 and npm 10. The initial package installation requires network access. Running the demo uses loopback only.

Run from the repository root. H2 reads only the client key setting from the [H1 configuration](qnx-setup.md) and creates its own images. If you already have that key and its matching `.pub` file, skip the key generation. Otherwise use a new private directory and keep the exported setting in the same shell.

```bash
source "$HOME/qnx800/qnxsdp-env.sh"
umask 077
export SC_VM_KEY="$(mktemp -d "$HOME/safecell-key.XXXXXXXX")/guest"
ssh-keygen -q -t ed25519 -N '' -f "$SC_VM_KEY"
```

Keep the key outside the checkout and use it only with this training guest. For later shells, export the same absolute path or place a JSON object with a single `SC_VM_KEY` setting in `local/guest.json`. Preserve existing H1 settings if present.

```bash
make vision-install
make test-web
make prepare-h2
make test-h2
make test-h3
make dashboard
```

- `make vision-install` installs [pinned Python packages](../host/api/requirements.txt) into the project virtual environment, uses [npm ci](../web/package-lock.json) and verifies the OpenCV Zoo assets. On Ubuntu x86_64 it can extract eSpeak NG under the ignored build tree. See [H3 setup](workcell.md). `make test-web` type checks, builds the static UI and tests monitor behavior.
- `make prepare-h2` cross-compiles the applications and generates two disposable development images under ignored `build/h2/`. It runs only legitimate role operations in a learning guest. It checks the generated SafeCell rules against [the reviewed application fragment](../src/qnx/security/safecell.pol), then adds [the diagnostic type](../src/qnx/security/tracing.pol) and builds an enforcing image. The generator may report the stock dumper attempting to open its log streams. The runner ignores only these two boot messages. It never grants extra permissions to the dumper.
- `make test-h2` boots the enforcing image, runs the test matrix, captures the kernel trace and replays the entire event history through the shared decision code. The verifier fails on missing history, mismatched decisions, a missing A/B split or an incomplete silence trace. Read [the evidence](qnx-evidence.md).
- `make dashboard` starts a new enforcing snapshot. Open [the local console](http://127.0.0.1:8088/) in Windows or Linux. The operator automatically cycles through frozen capture and total silence. Allow a full cycle for both recoveries. Each cycle explicitly issues RESET and START after acquisition resumes. There is no automatic rearm in the supervisor.
- From a second shell in the same checkout run `make verify-dashboard`. It waits for both recoveries and checks the endpoints, read-only behavior and export contents.
- Stop with Ctrl+C or `make stop-dashboard`. The latter checks the exact command line and working directory of the recorded process before signaling it. The launcher stops only the QEMU process it owns.

Use one VM at a time. An overloaded host can starve the virtual CPUs long enough to trigger a real freshness violation inside the guest. A test that expects RUNNING must then fail. Do not enlarge the freshness threshold to hide a failure. Stop other emulation workloads and inspect the failed stage. Use `SC_NATIVE_PORT` to change the loopback SSH port from 2223 and `SC_DASHBOARD_PORT` to change HTTP from 8088. Use the same port overrides in the verification shell.

Each boot uses a VMDK snapshot and a pinned host identity taken from the matching local image build. QEMU user networking is restricted. The second virtual UART ends in a null backend. No COM bridge, camera, USB passthrough or output device is used. Keep all generated keys, complete policies, VM files, private console logs, event streams and kernel traces local. To rebuild the images after a policy change, stop the demo and move the private `build/h2` directory aside. The launcher never rebuilds an existing enforcing image.

## What to inspect

| Guest component | Responsibility |
| --- | --- |
| [sc-supervisor](../src/qnx/supervisor/sc_supervisor.c) | Owns both policies, grants permission through B, timestamps events and holds an 8,192-record circular history |
| [sc-acq](../src/qnx/acquisition/sc_acq.c) and [sc-heartbeat](../src/qnx/heartbeat/sc_heartbeat.c) | Produce independent, simulated source messages |
| [sc-ctl](../src/qnx/control/sc_ctl.c) | Sends a session-bound action with a current command generation |
| [sc-statusfs](../src/qnx/statusfs/sc_statusfs.c) | Exposes a separate immutable JSON snapshot per open at `/dev/safecell/status` |
| [sc-recorder](../src/qnx/recorder/sc_recorder.c) | Reads bounded pages through IPC and streams JSON lines over verified SSH |
| [sc-probe](../tests/integration/sc_probe.c) | Injects invalid requests, tests deadlines and inserts the silence marker |

The [session script](../tools/qnx/session.sh) uses `on -T` to launch typed processes. Startup priorities are 20 for the supervisor, 25 for its timer pulse, 15 for both producers and 10 for the two observers. The normal QNX message priority inheritance mechanism remains enabled. The current priority in `pidin` can reflect the last received message or pulse. H2 does not establish a scheduling bound or a full priority inversion test.

## Console and evidence

The browser has no command channel. A WebSocket updates the Session view. The line chart plots sample age in amber and heartbeat age in green. Values above 200 ms are clipped on the graph. The readouts and exports retain the values. The last eight incidents remain in memory. Each contains up to ten seconds before a lock and five seconds after it, subject to available history. An in-progress capture reflects only events received so far. Reopen the incident after recovery to include later actions.

Use **Fault lab** to load a recovered incident, then step by event or scrub the timeline. **Incidents** includes pending locks. **Diagnostics** displays application counters and the requested priorities. **About** links to the MIT license, source and bundled notices. Browser replay walks the recorded states. The separate `make test-h2` verifier actually recomputes the decisions from the full run.

| Loopback API | Purpose |
| --- | --- |
| GET `/api/v1/status` and `/api/v1/sources` | Decision, ages, origin and availability |
| GET `/api/v1/incidents` and `/api/v1/incidents/{id}` | Summaries and full event window |
| GET `/api/v1/incidents/{id}/export?format=jsonl` | One incident header followed by one JSON object per event |
| GET `/api/v1/incidents/{id}/export?format=csv` | Tabular history with run and origin |
| GET `/api/v1/scenarios` | Descriptions of both scripted faults |
| WS `/api/v1/telemetry` | Read-only snapshots |

The monitor withdraws a favorable display on stream failure or after one second without an update. The browser also clears the live decision after a lost WebSocket or a local timeout. Historical recordings stay labeled REPLAY. This is a display timeout. The guest independently expires its decision at the configured sample age.
