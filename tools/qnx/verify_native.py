"""Check application decisions and event order without publishing raw traces."""
import json
from pathlib import Path
import re
import subprocess

ROOT = Path("build/h2")


def verify_trace(text):
    match = re.search(r"\bpid:(\d+)\s+name:[^\n]*sc-supervisor\b", text)
    if not match:
        raise ValueError("Missing supervisor identity in kernel trace")
    pid = re.compile(rf"\bpid:{match[1]}\b")
    window = False
    proof = []
    marks = set()
    for line in text.splitlines():
        if ":EVENT:20 " in line and "SC SILENCE" in line:
            window = True
            continue
        if not window:
            continue
        if pid.search(line):
            if ":SND_MESSAGE " in line:
                raise ValueError("Message sent to supervisor during the silence window")
            for name in ("TIMER", "SND_PULSE_EXE", "REC_PULSE"):
                if ":" + name + " " in line:
                    proof.append(name)
        for code, label in ((10, "B"), (11, "A")):
            if f":EVENT:{code} " in line and f"SC {label} -> LOCKED/STALE cause=timer-pulse" in line:
                if proof[-3:] != ["TIMER", "SND_PULSE_EXE", "REC_PULSE"]:
                    raise ValueError(f"Missing kernel pulse chain before {label} lock")
                marks.add(label)
        if len(marks) == 2:
            print("PASS  Silence -> TIMER -> SND_PULSE_EXE -> REC_PULSE -> A/B stale marks")
            return
    raise ValueError("Missing silence, B or A trace mark")


def replay(rows):
    if not rows or any(r.get("id") != i for i, r in enumerate(rows, 1)):
        raise ValueError("Missing events in native recording")
    inputs = ("ms", "capture", "event", "event_session", "event_seq", "value")
    outputs = ("a", "a_reason", "b", "reason", "first", "session", "seq", "permit", "renew")
    data = str(rows[0]["limit"]) + "\n"
    data += "".join(" ".join(str(r[k]) for k in inputs) + "\n" for r in rows)
    result = subprocess.check_output(["build/host/replicate"], text=True, input=data, timeout=10)
    for r, decision in zip(rows, result.splitlines(), strict=True):
        if decision != " ".join(str(r[k]) for k in outputs):
            raise ValueError(f"Replay divergence at event {r['id']}")
    if not any(r["a"] == "RUNNING" and r["reason"] == "STALE" for r in rows):
        raise ValueError("Missing A/B divergence")
    print(f"PASS  Recomputed all {len(rows)} native decisions including first causes and renewals")


def verify():
    trace = subprocess.check_output(["traceprinter", "-f", ROOT / "session.kev"], timeout=60)
    verify_trace(trace.decode(errors="replace"))
    replay([json.loads(line) for line in (ROOT / "events.jsonl").read_text().splitlines()])


if __name__ == "__main__":
    verify()
