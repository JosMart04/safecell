"""One attended, opt-in exercise on an authorized Android USB phone. No emergency routes."""
import argparse
import hashlib
import json
from http.client import HTTPConnection
from pathlib import Path
import re
from secrets import token_hex
import subprocess as sp
import sys
from time import monotonic, sleep, time

ROOT = Path(__file__).resolve().parents[2]
STATE = ROOT / "build/h4"
ENABLED = ("HELP",)


def contacts(text):
    entries = {}
    for line in text.splitlines():
        k, _, v = line.partition("=")
        if k.strip() in ("SC_PRIVATE_CALL", "SC_PRIVATE_CONTACTS"):
            entries[k.strip()] = v.strip().strip("\"'")
    values = [s.strip() for s in entries.get("SC_PRIVATE_CONTACTS", "").split(",")]
    if (entries.get("SC_PRIVATE_CALL") != "1" or not 1 <= len(values) <= 3 or
            len(set(values)) != len(values) or any(not re.fullmatch(r"\+519[0-9]{8}", s) for s in values)):
        raise ValueError("Use one to three consenting Peruvian mobile contacts")
    return values


def status():
    conn = HTTPConnection("127.0.0.1", 8098, timeout=2)
    try:
        conn.request("GET", "/api/v1/status")
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("Dashboard unavailable")
        return json.loads(response.read(131072))
    finally:
        conn.close()


def eligible(frame, run, baseline):
    r = frame.get("current") or {}
    return (frame.get("run_id") == run and frame.get("connected") and not frame.get("lab_running")
            and frame.get("profile") == "SUPERVISED" and frame.get("age_ms", 9999) < 600
            and (frame.get("controller") or {}).get("origin") == "SIMULATION"
            and r.get("b") == "LOCKED" and r.get("permit") == 0
            and r.get("response") in ENABLED and r.get("response_id", 0) > baseline)


def claim(directory, run, incident):
    key = hashlib.sha256(f"{run}/{incident}".encode()).hexdigest()
    try:
        (directory / ("attempt-" + key)).touch(exist_ok=False)
        return True
    except FileExistsError:
        return False


def android(number):
    if not re.fullmatch(r"\+519[0-9]{8}", number):
        raise ValueError("Refusing destination")
    # Send the allowlisted digits over stdin. Never print the phone's activity output.
    command = "am start -W -a android.intent.action.CALL -d tel:" + number + "\n"
    result = sp.run(["adb", "-d", "shell", "sh"], input=command.encode("ascii"),
                    stdout=sp.PIPE, stderr=sp.PIPE, timeout=10)
    return ("REQUEST_SENT" if not result.returncode and b"Status: ok" in result.stdout and
            b"Error" not in result.stdout + result.stderr else "UNAVAILABLE")


def report(run, state, incident=0, **extra):
    if state not in ("PREPARED", "ARMED", "DRILL_READY", "CONFIRM"):
        print(state, flush=True)
    dest = STATE / "private-call.json"
    tmp = dest.with_suffix(".tmp")
    # Use the shared filesystem clock for the WSL reader. A small Windows
    # clock lead otherwise makes fresh heartbeats look dated in the future.
    # The actual approval window stays bounded by the producer's monotonic clock.
    tmp.write_bytes(b"{}")
    stamp = tmp.stat().st_mtime
    if "expires" in extra:
        extra["expires"] = stamp + max(0, extra["expires"]-time())
    tmp.write_text(json.dumps(dict(run=run, state=state, incident=incident, time=stamp, **extra)))
    for attempt in range(5):
        try:
            tmp.replace(dest)
            return
        except PermissionError:
            if attempt==4:
                raise
            sleep(.04)


def confirm_private_call(run, incident, baseline, stop):
    """Ask the current laptop dashboard. A hidden desktop window cannot block this loop."""
    challenge = token_hex(16)
    decision = STATE / ("choice-"+challenge)
    remaining = min(stop-monotonic(),45)
    deadline = monotonic()+remaining
    expires = time()+remaining
    while monotonic() < deadline:
        frame = status()
        if (not eligible(frame,run,baseline) or frame["current"]["response_id"] != incident):
            return "CANCELLED"
        if decision.exists():
            choice = decision.read_text(encoding="ascii")
            if choice and monotonic() < deadline and time() < expires:
                return "APPROVED" if choice=="approve" else "CANCELLED"
        report(run,"CONFIRM",incident,challenge=challenge,expires=expires)
        sleep(.3)
    return "EXPIRED"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare", action="store_true", help="Confirm one test call on the local dashboard after HELP")
    mode.add_argument("--arm", action="store_true", help="Allow one real private attempt after explicit confirmation")
    parser.add_argument("--contact", type=int, choices=(1,2,3), default=1)
    args = parser.parse_args()
    number = None
    if args.prepare and sys.platform != "win32":
        sys.exit("On-screen confirmation requires Windows")
    if args.arm or args.prepare:
        values = contacts((ROOT/"local/.env").read_text(encoding="utf-8-sig"))
        number = values[args.contact-1]
        if args.arm and input(f"Confirm consent, unlocked USB phone and contact {args.contact} ending {number[-2:]}. "
                 "Type ARM to allow one real call for two minutes: ") != "ARM":
            return
    initial = status()
    run = initial["run_id"]
    row = initial.get("current") or {}
    if initial.get("profile") != "SUPERVISED" or row.get("response") not in ("CLOSED", "IDLE"):
        raise ValueError("Start from an idle exercise")
    baseline = row["id"]
    stop = monotonic()+(900 if args.prepare else 120)
    while monotonic() < stop:
        frame = status()
        if frame["run_id"] != run or not frame["connected"] or frame.get("lab_running"):
            break
        if eligible(frame,run,baseline):
            incident = frame["current"]["response_id"]
            if not number:
                report(run,"SIMULATED",incident)
                return
            if args.prepare:
                result = confirm_private_call(run, incident, baseline, stop)
                if result != "APPROVED":
                    report(run,result,incident)
                    baseline = incident
                    # Never re-offer this incident. A new explicit HELP may open
                    # a new prompt after the instructor closes the old check.
                    while monotonic() < stop:
                        active = status()
                        if active["run_id"] != run or not active["connected"] or active.get("lab_running"):
                            return
                        latest = active.get("current") or {}
                        if latest.get("response_id") != incident or latest.get("response") != "HELP":
                            break
                        sleep(.4)
                    continue
            if not claim(STATE,run,incident):
                return
            # Re-read after claiming. A closed or replaced incident cannot be dispatched.
            current = status()
            if (not eligible(current,run,baseline) or current["current"]["response_id"] != incident
                    or monotonic() >= stop):
                break
            report(run,"DIALING",incident)
            try:
                result = android(number)
            except (OSError,sp.TimeoutExpired):
                result = "UNAVAILABLE"
            report(run,result,incident)
            return
        report(run,"PREPARED" if args.prepare else "ARMED" if number else "DRILL_READY")
        sleep(.45)
    report(run,"DISARMED")


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, IndexError, TypeError, ValueError, EOFError):
        sys.exit("Call adapter stopped. Verify local consent settings and dashboard. No automatic retry.")
