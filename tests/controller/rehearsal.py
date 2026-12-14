"""Dry run of the manual ESP32 bench through QNX: `make rehearse-esp32`.

Boots the enforcing H4 guest with the serial relay in manual mode, then plays docs/esp32-bench.md
R1–R7 with the operator CLI against the C board core behind a pseudo-terminal. Each step checks
the QNX decision and the board's own state, and that nothing relights before reset and start.
No hardware is opened. A pass rehearses the procedure. It is not evidence about an ESP32.
"""
import json
import os
from pathlib import Path
import signal
import subprocess as sp
import sys
from time import monotonic, sleep
from urllib.request import urlopen

from tests.controller.fake_board import FakeBoard

PORT = os.getenv("SC_DASHBOARD_PORT", "8098")
LOG = Path("build/h4/rehearsal.log")
DISABLED, ARMED, ACTIVE, EXPIRED, STOPPED = range(5)


def status():
    with urlopen(f"http://127.0.0.1:{PORT}/api/v1/status", timeout=3) as r:
        return json.loads(r.read())


class Rehearsal:
    def __init__(self, board):
        self.board = board

    def check(self, label, test, limit=15):
        until, last = monotonic() + limit, None
        while monotonic() < until:
            try:
                last = status()
            except OSError:
                sleep(.3)
                continue
            if test(last.get("current") or {}, last.get("controller") or {}, self.board.status):
                print("PASS ", label, flush=True)
                return last
            sleep(.1)
        view = {"qnx": (last or {}).get("current"), "relay": (last or {}).get("controller"),
                "board": self.board.status}
        raise AssertionError(f"{label}: {json.dumps(view)[:600]}")

    def dark(self, label, seconds=1.5):
        """The output must stay off until the operator recovers."""
        until = monotonic() + seconds
        while monotonic() < until:
            if self.board.status.get("state") == ACTIVE:
                raise AssertionError(f"{label}: output relit without reset and start")
            sleep(.02)
        print("PASS ", label, flush=True)

    @staticmethod
    def op(*args):
        r = sp.run([sys.executable, "tools/esp32/operate.py", *map(str, args)],
                   stdout=sp.PIPE, stderr=sp.STDOUT, text=True, timeout=40)
        if r.returncode:
            raise AssertionError(f"operate {' '.join(map(str, args))}: {r.stdout.strip()}")

    def arm(self, session, label):
        if session > 1:
            self.op("session", session)
        self.op("link", session)
        self.op("reset")
        self.op("start")
        self.check(label, lambda c, b, raw: raw.get("state") == ACTIVE and raw.get("session") == session
                   and c.get("permit") == 1 and b.get("logical_output") == 1)

    def run(self):
        self.check("Guest locked at boot, no board traffic before a link",
                   lambda c, b, raw: c.get("b") == "LOCKED" and not b and raw.get("seq") == 0, 180)
        self.op("link", 1)
        # While B is locked the link sends the correlated disarm handshake. ARMED means output off.
        self.check("Board polled through the relay, output off",
                   lambda c, b, raw: b.get("state") in ("DISABLED", "ARMED") and b.get("logical_output") == 0
                   and b.get("origin") == "SERIAL")
        self.op("reset")
        self.op("start")
        self.check("Grant reaches the board", lambda c, b, raw: raw.get("state") == ACTIVE and c.get("permit") == 1)
        start, expiries = monotonic(), self.board.status["expiries"]
        while monotonic() - start < 20:
            assert self.board.status["state"] == ACTIVE, "R1 output dropped"
            assert status()["current"]["b"] == "RUNNING", "R1 permit dropped"
            sleep(.25)
        assert self.board.status["expiries"] == expiries
        print("PASS  R1  20 s steady output, no expiry", flush=True)

        self.op("estop")
        self.check("R2a QNX stop disarms the board",
                   lambda c, b, raw: c.get("b") == "LOCKED" and raw.get("state") == ARMED)
        self.dark("R2a stays dark while stopped")
        self.op("release")
        self.op("reset")
        self.op("start")
        self.check("R2a recovered by release, reset and start",
                   lambda c, b, raw: raw.get("state") == ACTIVE and c.get("permit") == 1)

        self.board.command("stop")
        self.check("R2b local stop latches and retires the link",
                   lambda c, b, raw: raw.get("state") == STOPPED and c.get("b") == "LOCKED")
        self.board.command("release")
        self.dark("R2b stays dark after the button is released")
        self.arm(2, "R2b recovered with session 2")

        expiries = self.board.status["expiries"]
        self.op("pause-guest", 2)
        self.check("R3 board expired on its own clock while QNX was paused",
                   lambda c, b, raw: raw.get("expiries", 0) > expiries and raw.get("state") != ACTIVE
                   and c.get("b") == "LOCKED", 20)
        self.dark("R3 stays dark after the guest resumes")
        self.arm(3, "R3 recovered with session 3")

        expiries = self.board.status["expiries"]
        self.op("freeze-link")
        self.check("R4 frozen adapter: board expires, B locks",
                   lambda c, b, raw: raw.get("expiries", 0) > expiries and c.get("b") == "LOCKED")
        self.dark("R4 stays dark")
        self.op("stop-link")
        self.arm(4, "R4 recovered with session 4")

        boot = self.board.status["boot"]
        self.board.command("boot")
        self.check("R6 board reboot retires the link",
                   lambda c, b, raw: raw.get("boot") != boot and c.get("b") == "LOCKED")
        self.dark("R6 stays dark after reboot")
        self.arm(5, "R6 recovered with session 5")

        expiries = self.board.status["expiries"]
        self.op("stop-supervisor")
        self.check("R5 supervisor stopped: board expires alone",
                   lambda c, b, raw: raw.get("expiries", 0) > expiries and raw.get("state") != ACTIVE, 20)
        self.dark("R5 stays dark without a supervisor")

        self.board.unplug()
        sleep(1)
        assert status()["controller"] is None
        print("PASS  R7  Unplugged device reported lost and never reopened", flush=True)


def main():
    if os.system(f"ss -ltn | grep -q ':{PORT} '") == 0:
        sys.exit(f"Port {PORT} is busy. Stop the running dashboard first")
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with FakeBoard() as board, LOG.open("w") as log:
        dash = sp.Popen([".venv/bin/python", "tools/qnx/controller.py", "--serve", "--board", board.path,
                         "--manual"], stdout=log, stderr=sp.STDOUT, start_new_session=True,
                        env={**os.environ, "SC_DASHBOARD_PORT": PORT})
        try:
            Rehearsal(board).run()
            print("PASS  Manual LED bench rehearsal through QNX and the serial relay", flush=True)
        except AssertionError as error:
            diag = sp.run([sys.executable, "tools/esp32/operate.py", "diag"], stdout=sp.PIPE,
                          stderr=sp.STDOUT, text=True, timeout=40).stdout
            sys.exit(f"FAIL  {error}. See {LOG}\nGuest diagnostics:\n{diag}")
        finally:
            os.killpg(dash.pid, signal.SIGTERM)
            try:
                dash.wait(timeout=30)
            except sp.TimeoutExpired:
                os.killpg(dash.pid, signal.SIGKILL)


if __name__ == "__main__":
    main()
