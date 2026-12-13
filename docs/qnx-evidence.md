# Evidence of QNX use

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
