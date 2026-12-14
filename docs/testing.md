# Replay tests and input contract

## Scenarios

| Case | Expected behavior |
| --- | --- |
| `boot` | Start is blocked until an accepted sample, reset and start |
| `stable` | Fresh periodic data keeps permission. Loss of an observer has no effect |
| `replayed` | A duplicate leaves the accepted sample age unchanged. B locks at the deadline |
| `deadline` | Expiry takes precedence over a same-time sample or start |
| `silence` | Both references expire when neither activity nor data arrives |
| `invalid` | Corrupt frames, an old sequence and another session cannot refresh B |
| `manual` | Releasing a stop requires a subsequent reset and start |
| `reconnect` | Source loss blocks samples until a session event, fresh data and manual recovery |
| `motion` | A supplied reversal event locks the exercise until manual recovery |

The deadline is 100 synthetic milliseconds. No host or guest wall clock enters the calculation. The core implements wrap-safe unsigned age arithmetic. The CSV reader expects nondecreasing time inside a case. Clock wrap is tested directly through the C API.

## Input format

Use unquoted ASCII with exactly six comma-separated fields and LF or CRLF endings. The exact header is optional. Keep each case in a contiguous block and use a new case ID to reset the two decision contexts. Equal timestamps preserve input order. A record fits in 511 bytes excluding LF.

```csv
case_id,t_ms,event,session,seq,value
training,0,SAMPLE,1,1,42
training,1,RESET,,,
training,2,START,,,
training,75,SAMPLE,1,1,42
training,99,HEARTBEAT,,,
training,100,TICK,,,
```

- Case IDs use 1–63 ASCII letters, digits, hyphens or underscores.
- Time, session and sequence are unsigned decimal 32-bit values. Sample values are signed decimal 32-bit integers.
- `SAMPLE` and `BAD_FRAME` carry all three data fields. The latter simulates a rejected frame.
- `SESSION` carries a positive session ID followed by two empty fields.
- `HEARTBEAT`, `TICK`, `RESET`, `START`, `ESTOP`, `RELEASE`, `REVERSE`, `SOURCE_LOST` and `UI_DOWN` use three empty data fields.

Run a six-column custom file with `build/host/sc-replay events.csv` or pipe it to `build/host/sc-replay` after `make build-host`. The tool exits with 0 on success, 1 for invalid input and 2 for usage or I/O failure. Discard partial output after an error.

## Verification

`make test-host` checks the frozen fixture hash before projecting its first six fields into `build/inputs.csv`. The replay reader rejects the nine-column oracle itself. The independent Python verifier checks every row's identity, B's state, reason and permission, the exact ordered A/B differences, and the final reference digest. Changing expected answers to fit a software change invalidates the test.

[Reader and comparator tests](../tests/test_replay.py) exercise bad headers, field counts, integer ranges, trailing bytes, embedded NULs, timestamp regression, case resets, output tampering and changes to the oracle. [Core tests](../tests/core_test.c) cover the counter boundary, duplicate samples, expiry and preservation of the original incident cause.

`make demo-qnx` produces a fresh target result. `make verify-replay` rechecks the saved inputs, source and target binary digests, guest output, and the equality of both result files. It cannot establish that a new guest run took place. Use the full demo for independent reproduction.

## Sensor bench and serial checks

These run without QNX, a camera, a mouse or a board.

| Command | What it checks |
| --- | --- |
| `make test-h3-host` | Adds a BENCH stream to the fusion suite. Relative counts give forward, paused and reverse motion, three negative steps flag sustained reversal, a repeated capture expires, and BENCH can never carry a replay action or an optical reference. Under `make test-h3` the same bytes are compared with the QNX build |
| `make test-web` | [Bench input contract](../tests/integration/test_bench.py) with the host-built fusion core. Opt-in only, GET-only routes, a private key file, per-channel tokens, foreign origins, malformed mouse packets, one client per channel, expiry of a silent source after 500 ms, the STOP control and camera frame identity and size |
| `make test-serial` | [Serial relay](../tests/controller/test_serial.py). The Python wire codec agrees with the C codec on 3,000 frames and 4,000 corrupted lines. A pseudo-terminal board passes a poll-only preflight, then the relay forwards a grant, the board expires alone, refuses a late grant, latches stop and reports an unplugged device |

Individual results remain under the ignored `build/` directory. Never commit console output, raw traces, machine images or credentials.
