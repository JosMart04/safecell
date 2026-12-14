"""Check an ESP32 running SafeCell firmware before QNX uses it. Sends polls only, never a grant.

Reports the boot notice, diagnostics, sample fields and the host-side poll round trip of this
tool. The round trip includes USB transport and this process. It is not a physical stop time.
"""
import argparse
import json
import os
from pathlib import Path
import select
import statistics
import sys
from time import monotonic, sleep

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from host.board.serial_link import describe, open_serial  # noqa: E402
from host.board.wire import STATES, Decoder, encode  # noqa: E402

SESSION = 1  # Any nonzero value. A preflight session can never be armed without an R frame.


def listen(fd, decoder, seconds, frames):
    until = monotonic() + seconds
    while (left := until - monotonic()) > 0:
        if select.select([fd], [], [], left)[0]:
            frames.extend((monotonic(), f) for f in decoder.feed(os.read(fd, 4096)))


def check(device, polls, period):
    problem = describe(device)
    if problem:
        return {"ok": False, "problems": [problem]}
    fd = open_serial(device)
    decoder, frames, problems = Decoder(), [], []
    try:
        # Opening the port may reset some boards. Wait for a boot notice or diagnostics.
        listen(fd, decoder, 2.5, frames)
        heard = sorted({f[0] for _, f in frames})
        boots = [f[1][0] for _, f in frames if f[0] == "B"]
        diag = [f[1] for _, f in frames if f[0] == "D"]
        trips, samples, missed = [], [], 0
        for challenge in range(1, polls + 1):
            sent = monotonic()
            os.write(fd, encode("Q", SESSION, challenge))
            reply = None
            while reply is None and monotonic() - sent < .5:
                if not select.select([fd], [], [], .5 - (monotonic() - sent))[0]:
                    break
                for kind, v in decoder.feed(os.read(fd, 4096)):
                    if kind == "S" and v[0] == SESSION and v[1] == challenge:
                        reply = v
                    elif kind == "D":
                        diag.append(v)
            if reply is None:
                missed += 1
            else:
                trips.append((monotonic() - sent) * 1000)
                samples.append(reply)
            sleep(max(0, period - (monotonic() - sent)))
    finally:
        os.close(fd)

    if not samples:
        problems.append("No sample replies. Check the cable, the WSL attachment, the flashed firmware and 115200 baud")
        return {"ok": False, "heard": heard, "problems": problems, "rejected_lines": decoder.rejected}
    states = sorted({STATES[s[9]] if s[9] < len(STATES) else str(s[9]) for s in samples})
    boot_ids = {s[2] for s in samples}
    seqs = [s[4] for s in samples]
    if any(s[8] for s in samples):
        problems.append("Logical output was ON without any grant. Stop and inspect the firmware")
    if len(boot_ids) > 1:
        problems.append("Board restarted during preflight")
    if any(b <= a for a, b in zip(seqs, seqs[1:])):
        problems.append("Sample sequence did not increase")
    if missed:
        problems.append(f"{missed} of {polls} polls had no reply within 500 ms")
    trips.sort()
    pick = lambda q: round(trips[min(len(trips) - 1, int(q * len(trips)))], 1)  # noqa: E731
    last = samples[-1]
    return {
        "ok": not problems,
        "heard_before_polling": heard,
        "boot_notices": len(boots),
        "states": states,
        "stop_input": last[6], "photo_input": last[7], "logical_output": last[8],
        "profile": ("Timing disabled. LED bench built without validated timing, grants impossible"
                    if "EXHAUSTED" in states else
                    "Stop asserted. Standard build, or LED bench with the stop circuit open" if last[6] else
                    "Stop released. LED bench ready for a QNX session to arm"),
        "board_rejected": diag[-1][1] if diag else None,
        "board_expiries": diag[-1][2] if diag else None,
        "host_rejected_lines": decoder.rejected,
        "polls": polls, "replies": len(samples),
        "round_trip_ms": {"min": pick(0), "median": round(statistics.median(trips), 1),
                          "p95": pick(.95), "p99": pick(.99), "max": round(trips[-1], 1)},
        "problems": problems,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=os.environ.get("SC_BOARD", "/dev/ttyUSB0"))
    parser.add_argument("--polls", type=int, default=250, choices=range(10, 3001), metavar="10..3000")
    parser.add_argument("--period-ms", type=int, default=20, choices=range(5, 1001), metavar="5..1000")
    parser.add_argument("--save", help="Optional JSON summary path under build/")
    args = parser.parse_args()
    result = check(args.port, args.polls, args.period_ms / 1000)
    print(json.dumps(result, indent=2))
    if args.save:
        out = Path(args.save).resolve()
        if ROOT / "build" not in out.parents:
            parser.error("Save summaries under build/ only")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2) + "\n")
    print("PASS  Serial preflight" if result["ok"] else "FAIL  Serial preflight", file=sys.stderr)
    sys.exit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
