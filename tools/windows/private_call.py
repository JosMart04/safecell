"""Private training calls on an authorized Android USB phone. No emergency routes."""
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


PAIR = ROOT/"local/phone-device.sha256"


def usb_serial():
    """One authorized USB device. Do not disclose the identifier to the dashboard."""
    try:
        proc = sp.run(["adb","-d","get-serialno"],capture_output=True,timeout=2)
        value = proc.stdout.strip().decode("ascii")
        if not proc.returncode and re.fullmatch(r"[A-Za-z0-9_.-]{3,100}",value) and value!="unknown":
            return value
    except (OSError,sp.TimeoutExpired,UnicodeError):
        pass
    return ""


def paired_serial():
    serial = usb_serial()
    if serial and hashlib.sha256(serial.encode()).hexdigest()==PAIR.read_text().strip():
        return serial
    return ""


def camera_tunnel(serial):
    """Restore the USB camera path without replacing any existing mapping."""
    try:
        proc = sp.run(["adb","-s",serial,"reverse","--no-rebind","tcp:8139","tcp:8098"],
                      capture_output=True,timeout=2)
        if proc.returncode:
            routes = sp.run(["adb","-s",serial,"reverse","--list"],capture_output=True,timeout=2)
            if not any(line.split()[-2:]==[b"tcp:8139",b"tcp:8098"] for line in routes.stdout.splitlines()):
                print("USB camera tunnel unavailable. Check port 8139.",flush=True)
    except (OSError,sp.TimeoutExpired):
        print("USB camera tunnel unavailable.",flush=True)


def enroll():
    contacts((ROOT/"local/.env").read_text(encoding="utf-8-sig"))
    serial = usb_serial()
    if not serial:
        raise ValueError("Connect one authorized USB phone")
    # Explicit local enrollment is the only way to enable automatic launch.
    PAIR.write_text(hashlib.sha256(serial.encode()).hexdigest()+"\n",encoding="ascii")
    print("Paired for supervised demonstrations. No call placed.")


def serve_phone(run, number):
    """Bound to this dashboard process. Only fresh, attended sessions can arm."""
    failures = 0
    while failures < 12:
        try:
            frame = status()
            if frame.get("run_id")!=run or frame.get("profile")!="SUPERVISED":
                return
            if frame.get("contact","DISARMED")!="DISARMED":
                return
            if frame.get("connected") and frame.get("current"):
                return automatic(frame,number,seconds=None)
        except (OSError,ValueError):
            pass
        failures += 1
        sleep(1)


def android(number, serial=None):
    if not re.fullmatch(r"\+519[0-9]{8}", number):
        raise ValueError("Refusing destination")
    # Send the allowlisted digits over stdin. Never print the phone's activity output.
    command = "am start -W -a android.intent.action.CALL -d tel:" + number + "\n"
    target = ["-s", serial] if serial else ["-d"]
    result = sp.run(["adb", *target, "shell", "sh"], input=command.encode("ascii"),
                    stdout=sp.PIPE, stderr=sp.PIPE, timeout=10)
    return ("REQUEST_SENT" if not result.returncode and b"Status: ok" in result.stdout and
            b"Error" not in result.stdout + result.stderr else "UNAVAILABLE")


def report(run, state, incident=0, **extra):
    if not extra.get("automatic") and state not in ("PREPARED", "ARMED", "DRILL_READY", "CONFIRM"):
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


def interrupted(frame):
    """Missing board telemetry is distinct from a change to physical hardware."""
    board = frame.get("controller") or {}
    row = frame.get("current") or {}
    return (not board or not row or row.get("lost") or frame.get("relinking")
            or board.get("state") in ("EXPIRED","EXHAUSTED","STOPPED")
            or (row.get("reason")=="SESSION" and row.get("sample") is None))


def auto_target(frame, run, baseline):
    """Only a new QNX incident tied to the supervised workcell can dispatch."""
    row = frame.get("current") or {}
    if (interrupted(frame) or frame.get("run_id") != run or not frame.get("connected") or frame.get("lab_running")
            or frame.get("profile") != "SUPERVISED" or frame.get("age_ms",9999) >= 600
            or (frame.get("controller") or {}).get("origin") != "SIMULATION"
            or row.get("b") != "LOCKED" or row.get("permit") != 0):
        return 0
    incident = row.get("response_id",0)
    if incident <= baseline:
        return 0
    if row.get("response") == "HELP" and frame.get("manual_call_id") == incident:
        return incident
    items = frame.get("incidents") or []
    if row.get("response") not in ("NO_REPLY","HELP") or not items:
        return 0
    event = items[0]
    if (event.get("id") != incident or event.get("session") != row.get("session")
            or event.get("run_id") != run or event.get("previous_b") != "RUNNING"
            or event.get("cause") != "ZONE_ENTRY" or event.get("trigger") != "VISION_IPC"
            or event.get("camera") not in ("laptop","phone") or event.get("workcell") is not True):
        return 0
    # QNX owns the response deadline. A crossing is only a check. Require
    # a subsequent explicit HELP or the guest's actual NO_REPLY transition.
    transition = next((e for e in frame.get("timeline",[])
                       if e.get("event")==row["response"] and e["id"]>incident),None)
    if (not transition or not event["ms"] <= transition["ms"] <= row["ms"]
            or row["ms"]-transition["ms"] >= 2000):
        return 0
    return incident


def automatic(initial, number, seconds=3600):
    """Pre-authorized private exercise. No user interaction in the incident path."""
    run = initial["run_id"]
    baseline = initial["current"]["id"]
    token = token_hex(16)
    cancel = STATE/("stop-"+token)
    persistent = seconds is None
    deadline = None if persistent else monotonic()+seconds
    synchronized = not persistent
    serial = ""
    next_probe = 0.0
    last_frame = monotonic()
    last_attempt = -100.0
    outcome = ""
    last_update = -100.0
    previous = None
    sent_context = None
    resume_before = None
    ready = "AUTO_READY" if number else "AUTO_SIM"
    def live():
        return (persistent or monotonic()<deadline) and not cancel.exists() and (not persistent or PAIR.is_file())
    def emit(state, incident):
        window = {"persistent":True} if persistent else {"expires":time()+max(0,deadline-monotonic())}
        report(run,state,incident,automatic=token,**window)
    try:
        while live():
            try:
                frame = status()
            except (OSError,ValueError):
                if not persistent or monotonic()-last_frame>12:
                    break
                synchronized = False
                sleep(.35)
                continue
            last_frame = monotonic()
            if frame["run_id"] != run or frame.get("profile") != "SUPERVISED":
                print("Exercise changed", flush=True)
                break
            if persistent and not frame["connected"]:
                synchronized = False
                sleep(.25)
                continue
            # A short dashboard stall after a completed dispatch may hide the
            # receipt. Wait only for that same receipt, never for a new target.
            if not frame["connected"]:
                if (not sent_context or frame.get("current") is not None
                        or frame.get("controller") is not None or frame.get("lab_running")
                        or frame.get("gaps") != sent_context[0] or frame.get("age_ms") is None):
                    print("Telemetry lost", flush=True)
                    break
                if resume_before is None:
                    resume_before = monotonic()+3
                    print("Waiting for the same call receipt", flush=True)
                if monotonic() >= resume_before:
                    print("Receipt recovery expired", flush=True)
                    break
                sleep(.12)
                continue
            if persistent and not frame.get("controller"):
                # A stale simulator snapshot is deliberately null. Keep the
                # listener alive, invalidate eligibility and never queue a call.
                synchronized = False
                if previous != ("LINK_WAIT",0) or monotonic()-last_update >= .5:
                    emit("LINK_WAIT",0)
                    previous = ("LINK_WAIT",0)
                    last_update = monotonic()
                sleep(.2)
                continue
            if (frame.get("controller") or {}).get("origin") != "SIMULATION":
                print("Simulator unavailable", flush=True)
                break
            row = frame.get("current") or {}
            context = (frame.get("gaps"), row.get("session"), row.get("response_id"), row.get("response"))
            if resume_before is not None:
                if (monotonic() >= resume_before or not live() or context != sent_context
                        or frame.get("lab_running") or frame.get("age_ms",9999) >= 600
                        or row.get("b") != "LOCKED" or row.get("permit") != 0):
                    print("Receipt changed or expired", flush=True)
                    break
                resume_before = None
                previous = None
            if persistent:
                if monotonic() >= next_probe:
                    observed = paired_serial()
                    if observed and not serial:
                        camera_tunnel(observed)
                    serial = observed
                    next_probe = monotonic()+2
                if interrupted(frame) or not serial or frame.get("lab_running") or frame.get("age_ms",9999)>=600:
                    synchronized = False
                elif (row.get("response") in ("IDLE","CLOSED") and
                      row.get("b")=="LOCKED" and row.get("permit")==0):
                    if not synchronized:
                        baseline = max(baseline,row["id"])
                    synchronized = True
            incident = auto_target(frame,run,baseline) if synchronized else 0
            if incident and live():
                recent = monotonic()-last_attempt < 30
                if recent:
                    outcome = "COOLDOWN"
                elif not claim(STATE,run,incident):
                    outcome = "ALREADY_HANDLED"
                else:
                    # Never reuse a positive decision after a close, a run change
                    # or a lab start, including while the claim was being written.
                    if persistent:
                        serial = paired_serial()
                    try:
                        current = status()
                    except (OSError,ValueError):
                        current = {}
                    if persistent and not serial:
                        outcome = "UNAVAILABLE"
                        synchronized = False
                    elif auto_target(current,run,baseline)!=incident or not live():
                        outcome = "CANCELLED"
                    elif not number:
                        outcome = "SIMULATED"
                    else:
                        emit("DIALING",incident)
                        last_attempt = monotonic()
                        try:
                            outcome = android(number,serial) if persistent else android(number)
                        except (OSError,sp.TimeoutExpired):
                            outcome = "UNAVAILABLE"
                baseline = incident
            active = (outcome and row.get("response_id")==baseline
                      and row.get("response") in ("CHECK","HELP","NO_REPLY"))
            state = outcome if active else ("COOLDOWN" if monotonic()-last_attempt<30 else ready)
            if persistent and not synchronized and not active:
                state = "LINK_WAIT" if interrupted(frame) else "USB_WAIT" if not serial else "WAIT_CLOSED"
            sent_context = context if state=="REQUEST_SENT" else None
            pair = (state,baseline if active else 0)
            if pair != previous:
                print(state,flush=True)
            if pair != previous or monotonic()-last_update >= .5:
                emit(*pair)
                previous = pair
                last_update = monotonic()
            sleep(.12)
    finally:
        report(run,"DISARMED")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--pair",action="store_true",help="Remember the connected USB phone for future supervised demos")
    mode.add_argument("--service",metavar="RUN",help="Watch this supervised dashboard until it exits")
    mode.add_argument("--auto",action="store_true",help="Start paired private calls for the current dashboard")
    mode.add_argument("--auto-drill",action="store_true",help="Exercise automatic decisions without contacting Android")
    mode.add_argument("--prepare", action="store_true", help="Confirm one test call on the local dashboard after HELP")
    mode.add_argument("--arm", action="store_true", help="Allow one real private attempt after explicit confirmation")
    parser.add_argument("--contact", type=int, choices=(1,2,3), default=1)
    args = parser.parse_args()
    number = None
    if (args.auto or args.prepare or args.service or args.pair) and sys.platform != "win32":
        sys.exit("Private phone pairing and dashboard integration require Windows")
    if args.pair:
        return enroll()
    if args.arm or args.prepare or args.auto or args.service:
        values = contacts((ROOT/"local/.env").read_text(encoding="utf-8-sig"))
        number = values[args.contact-1]
        if args.arm and input(f"Confirm consent, unlocked USB phone and contact {args.contact} ending {number[-2:]}. "
                 "Type ARM to allow one real call for two minutes: ") != "ARM":
            return
    if args.service or args.auto:
        if not PAIR.is_file():
            sys.exit("Run with --pair to enroll the authorized USB phone first.")
        # Byte-range locks fail on some WSL network shares. Windows owns the
        # handle and releases it automatically even if the process is killed.
        import ctypes as ct
        from ctypes import wintypes as wt
        kernel = ct.WinDLL("kernel32",use_last_error=True)
        kernel.CreateMutexW.argtypes = [wt.LPVOID,wt.BOOL,wt.LPCWSTR]
        kernel.CreateMutexW.restype = wt.HANDLE
        kernel.CloseHandle.argtypes = [wt.HANDLE]
        ct.set_last_error(0)
        owner = kernel.CreateMutexW(None,False,r"Local\SafeCell.PrivatePhone.8098")
        if not owner:
            raise OSError("Phone ownership unavailable")
        try:
            if ct.get_last_error()==183:
                sys.exit("Another private phone adapter is running.")
            return serve_phone(args.service or status()["run_id"],number)
        finally:
            kernel.CloseHandle(owner)
    initial = status()
    run = initial["run_id"]
    row = initial.get("current") or {}
    if initial.get("profile") != "SUPERVISED" or row.get("response") not in ("CLOSED", "IDLE"):
        raise ValueError("Start from an idle exercise")
    if initial.get("contact","DISARMED") != "DISARMED":
        raise ValueError("Another phone adapter is active")
    if args.auto_drill:
        if row.get("b")!="LOCKED" or row.get("permit")!=0 or initial.get("lab_running"):
            raise ValueError("Begin with an idle locked simulator")
        return automatic(initial,number)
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
