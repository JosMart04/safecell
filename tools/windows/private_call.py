"""One attended, opt-in exercise on an authorized Android USB phone. No emergency routes."""
import argparse
import hashlib
import json
from http.client import HTTPConnection
from pathlib import Path
import re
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


def report(run, state, incident=0):
    if state not in ("PREPARED", "ARMED", "DRILL_READY"):
        print(state, flush=True)
    dest = STATE / "private-call.json"
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(run=run, state=state, incident=incident, time=time())))
    tmp.replace(dest)


def confirm_private_call(index, suffix):
    """A local Windows prompt is mandatory for attended screen preparation."""
    import ctypes
    message = (f"Place one REAL test call on the USB phone to private contact {index} "
               f"ending in {suffix}?\n\nConfirm the recipient has agreed, the phone is unlocked "
               "and you accept possible carrier charges. This is not an emergency service. "
               "No means cancel. There is no automatic retry.")
    return ctypes.windll.user32.MessageBoxW(None, message, "SafeCell | Confirm one private test call",
                                           0x04 | 0x100 | 0x30 | 0x40000) == 6


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prepare", action="store_true", help="Require an explicit Windows confirmation after HELP")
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
    stop = monotonic()+(900 if args.prepare else 120)
    while monotonic() < stop:
        frame = status()
        if frame["run_id"] != run or not frame["connected"] or frame.get("lab_running"):
            break
        if eligible(frame,run,row["id"]):
            incident = frame["current"]["response_id"]
            if not number:
                report(run,"SIMULATED",incident)
                return
            if args.prepare:
                report(run,"CONFIRM",incident)
                prompt_at = monotonic()
                if not confirm_private_call(args.contact,number[-2:]) or monotonic()-prompt_at > 45:
                    report(run,"CANCELLED",incident)
                    return
            if not claim(STATE,run,incident):
                return
            # Re-read after claiming. A closed or replaced incident cannot be dispatched.
            current = status()
            if (not eligible(current,run,row["id"]) or current["current"]["response_id"] != incident
                    or monotonic() >= stop):
                break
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
