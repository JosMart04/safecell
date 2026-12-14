"""Operator actions for the manual LED bench (`make dashboard-esp32 SC_MANUAL=1`).

Each call sends one whitelisted action to the running enforcing guest over the pinned SSH key.
The browser cannot issue these. Nothing here retries, re-arms or restarts automatically.
"""
import argparse
import os
from pathlib import Path
import signal
import subprocess as sp
import sys
from time import sleep

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/qnx"))
from guest import DEST, ssh_options  # noqa: E402
from native import PORT, REMOTE, key_path  # noqa: E402

GUEST = ("link", "session", "reset", "start", "estop", "release", "status", "diag",
         "freeze-link", "stop-link", "stop-supervisor")
NUMBERED = ("link", "session")


def guest(action, number=None):
    hosts = ROOT / "build/h4/enforcing/known_hosts"
    if not hosts.is_file():
        raise SystemExit("Start the H4 dashboard first")
    ssh = ["ssh", "-T", *ssh_options(hosts, key_path()), "-p", str(PORT), DEST]
    words = ["sh", "session.sh", "op", action] + ([str(number)] if number else [])
    result = sp.run([*ssh, f"cd {REMOTE} && " + " ".join(words)], timeout=20,
                    stdout=sp.PIPE, stderr=sp.STDOUT, text=True)
    print(result.stdout.strip())
    return result.returncode


def qemu():
    """Find only this project's H4 guest, verified by name and image folder."""
    image = str(ROOT / "build/h4/enforcing/output")
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        try:
            args = (proc / "cmdline").read_bytes().split(b"\0")
            if proc.stat().st_uid != os.getuid():
                continue
        except OSError:
            continue
        text = [a.decode(errors="replace") for a in args]
        if text and text[0].endswith("qemu-system-x86_64") and "safecell-native" in text and \
                any(a.startswith(image) for a in text):
            return int(proc.name)
    raise SystemExit("No verified SafeCell H4 guest is running")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=[*GUEST, "pause-guest"])
    parser.add_argument("number", nargs="?", type=int,
                        help="Session for link and session. Seconds (1-5) for pause-guest")
    args = parser.parse_args()
    if args.action in NUMBERED and not (args.number and 0 < args.number < 2**32):
        parser.error(f"{args.action} needs a positive session number")
    if args.action == "pause-guest":
        seconds = args.number or 2
        if not 1 <= seconds <= 5:
            parser.error("Pause the guest for 1 to 5 seconds")
        pid = qemu()
        os.kill(pid, signal.SIGSTOP)
        try:
            print(f"Guest paused for {seconds} s. The board must expire on its own clock.", flush=True)
            sleep(seconds)
        finally:
            os.kill(pid, signal.SIGCONT)
        print("Guest resumed. Expect SOURCE_LOST or STALE. Recover with a new session, reset and start.")
        return 0
    return guest(args.action, args.number if args.action in NUMBERED else None)


if __name__ == "__main__":
    sys.exit(main())
