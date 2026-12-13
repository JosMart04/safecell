# SafeCell

**What happens when a sensor process is alive, but its data is dead?**

[Run the QNX demo](#run-the-qnx-demo) · [Inspect the evidence](docs/qnx-evidence.md) · [Review the tests](docs/testing.md) · [MIT license](LICENSE)

SafeCell is a workshop training demonstrator for the QNX Global Hackathon 2026, Robotics & Medical. An instructor can replay a failed acquisition, see exactly when permission was withdrawn, and show why recovery requires two deliberate actions.

**H1 · Deterministic replay** runs the same C99 decision engine on a Linux host and inside QNX OS 8.0 on QEMU. The clock is simulated. The program has no physical outputs and requires no sensors.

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

Only the executable and input columns reach the guest. Every new case initializes two independent contexts. Within a case, file order breaks ties between equal timestamps. The replay engine never consults the expected decisions.

The [nine scenarios](tests/fixtures/acceptance.csv) cover startup, periodic input, replayed samples, deadline boundaries, silence, malformed acquisition events, manual stops, reconnection and reversal. See [testing and the CSV contract](docs/testing.md) for negative tests and custom inputs.

## Project timeline and limitations

The team created the decision core and scenarios in December 2026. H1 packages the original core with stricter input handling, independent regression checks and a reproducible QNX runner. [Design history](docs/decisions/0001-replay.md) records what was retained and why.

This release covers deterministic incident replay. Autonomous kernel pulses, native IPC supervision, security policy integration, a dashboard, camera inference, sensor fusion and physical controller validation belong to subsequent milestones. All H1 events, including `TICK`, are file inputs. SafeCell is an educational prototype. It must never be used to protect people or operate machinery.

## Third-party dependencies and license

The original SafeCell work is available under the [MIT license](LICENSE). [Third-party notices](THIRD_PARTY_NOTICES.md) describe the external build and runtime requirements. Obtain the QNX tools and images directly from QNX under your own license.
