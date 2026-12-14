# Controller simulation and ESP32 firmware

SafeCell is a workshop training prototype. The only supported end-to-end target here is a simulation. No COM device, external circuit or motor is required. The default ESP32 build holds stop asserted and configures no indicator pin. No real output is authorized by this project.

## Reproduce without hardware

Follow the [native prerequisites](native.md) and [vision setup](workcell.md). Prepare the private H2 enforcing policy first. Keep a single QEMU session on the configured native SSH port. Run from the repository root.

```bash
source "$HOME/qnx800/qnxsdp-env.sh"
make test-h4-host
make prepare-h4
make test-h4
export SC_DASHBOARD_PORT=8098
make dashboard-h4
```

The dashboard runs at [127.0.0.1:8098](http://127.0.0.1:8098/). Use **Session** for QNX and controller decisions, **Fault lab** for the incident timeline and **Workcell** for the independent camera advisory. In a second shell set the same port and run `make verify-workcell verify-dashboard`. Stop the verified local session with `make stop-dashboard`.

QNX runs the native supervisor, heartbeat, status resource manager, recorder, operator and UART adapter. The adapter has only sample access to the supervisor and a channel to the serial driver. The controller runs outside the VM in WSL. The virtual second UART uses a private Unix socket with no TCP listener. The test driver pauses only its own child QEMU process. This models loss of the guest while the host runs. A host power failure is outside this experiment.

The operator script deliberately repeats an old IPC sample and then suspends both sources in alternating cycles. The link stops granting renewals. The board can still be ON briefly after QNX withdraws permission. It expires its lease independently. A new source session, RESET and START are separate scripted actions. They simulate an instructor during replay. The read-only browser has no operator privileges.

## Wire version 1

ASCII with one space between fields, unsigned canonical decimal integers, a literal asterisk, two uppercase CRC-8 hex digits and LF. CRC covers the body, polynomial 0x07, initial value zero. Maximum body and checksum together are 144 bytes. Unknown versions, noncanonical values, overflow, bad checksums and extra fields are rejected. CRC detects accidental corruption. It does not authenticate a sender.

| Body | Purpose |
| --- | --- |
| `B 1 boot` | Optional firmware boot notice |
| `Q 1 session challenge` | Guest poll with local send timestamp retained in QNX |
| `S 1 session challenge boot epoch seq board_ms stop photo output state` | Sample captured for that poll |
| `R 1 session boot epoch seq` | Correlated disarm handshake |
| `P 1 session boot epoch seq` | One grant correlated to a newly accepted sample |
| `D 1 boot rejected expiries` | Optional firmware diagnostics |

The sample state is one of DISABLED, ARMED, ACTIVE, EXPIRED, STOPPED and EXHAUSTED numbered from zero. The sequence and epoch cannot roll over into a new grant. Time deltas use unsigned subtraction. The boot identifier is a best-effort nonce, with no claim of authentication or guaranteed uniqueness. The link retires the producer on a changed boot, asserted stop or local trip. The supervisor receives a disconnect pulse. The next acquisition requires a strictly higher operator session. Restarting the supervisor from scratch requires a coordinated cold restart in this lab.

The adapter bounds sample age by the original guest poll and accepts only a recent echoed challenge. It never subtracts the board and QNX clocks. The board independently dates each lease from its own sample and requires a matching session, boot, epoch and recent sample. An old revoke cannot re-arm the controller after expiry.

The local simulation uses a 20 ms poll, eight recent samples, a response age strictly below 150 ms and a 250 ms lease. The local loop also checks for a gap of 150 ms or more between ticks before consuming any queued grant. A stalled loop can only notice this when it resumes.

Early runs at 100 and 180 ms showed unexpected locks on this virtual UART workload. H4 therefore uses a separate 300 ms guest freshness setting. This trades earlier guest detection for tolerance of scheduling stalls. The logical output can expire locally before the supervisor withdraws its own permit. The H1 oracle and H2 regression profile remain at 100 ms. None of these are physical timing guarantees.

## Fault coverage

| Cases | Injection and checks |
| --- | --- |
| T1–T2 | Optical bit, board acknowledgment, explicit stop, release, reset and start |
| T3–T4 | Lost replies and total bridge interruption, local expiry, new session |
| T5–T7 | Supervisor termination, frozen adapter, controller reboot and backlog rejection |
| T8–T9 | Simulated 200 ms firmware stall and longer stall with a modeled 250 ms watchdog |
| T10–T11 | Corrupt messages in both directions and one minute with continuous logical output |
| LOCAL | Stop input latches independently of QNX |
| F09–F10 | Synthetic 20/10/5 percent battery events and announced suspension. The test driver acts as operator. No Windows power state is changed. |
| F11 | Pause the guest and confirm local expiry before resuming it |

The same portable C tests run on the host and inside QNX. A successful full run writes local functional results under `build/h4/results.json`. Keep raw logs and timing measurements private. Physical R1–R7, optical polarity, actual watchdog resets and USB transport remain untested on hardware.

## Compile only

Use an isolated shell with [ESP-IDF v5.5.2](https://github.com/espressif/esp-idf/tree/v5.5.2) for classic ESP32. The tested framework commit is `30aaf64524299d3bde422ca9a2848090d1bc5d0f`. Use a shallow checkout of that tag with only these submodules initialized in the SDK directory.

```bash
git submodule update --init --depth 1 components/heap/tlsf \
  components/bootloader/subproject/components/micro-ecc/micro-ecc \
  components/mbedtls/mbedtls components/mqtt/esp-mqtt
export IDF_SKIP_CHECK_SUBMODULES=1 IDF_COMPONENT_MANAGER=0
```

The MQTT checkout is required by CMake discovery. The application does not use MQTT. With the SDK Python environment and Xtensa tools on PATH, run `make firmware` in the SafeCell root. The application and private configuration are created in `build/esp32`. The minimal component build uses UART0, monotonic time and the [ESP-IDF task watchdog](https://docs.espressif.com/projects/esp-idf/en/release-v5.5/esp32/api-reference/system/wdts.html). It does not use Wi-Fi or Bluetooth. The real watchdog configuration differs from the simulated watchdog. A firmware stall can prevent updates until reset. An independent physical cutoff is outside this software.

The optional LED-only compile profile requires separate bench validation, reviewed pins and measured timing parameters. Both timing defaults for that profile are zero, keeping grants disabled. `make firmware-led SC_REPLY_MS=… SC_LEASE_MS=…` refuses to build without both values. No flash, USB access, physical test or relay control is part of these commands.

## Physical LED bench

The [ESP32 LED bench guide](esp32-bench.md) relays the same guest UART to a USB serial board without changing a byte. It covers wiring, the WSL USB attachment, a poll-only preflight, a manual operator mode and the R1–R7 matrix. `make test-serial` rehearses the relay, preflight and wire codec without hardware. It checks 3,000 encoded frames and 4,000 corrupted lines against the C codec and drives a pseudo-terminal board through grant, local expiry, stop and unplug. The fault suite above never runs against a physical board.
