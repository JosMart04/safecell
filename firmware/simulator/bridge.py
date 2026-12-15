"""Test-only serial bridge. The simulator uses a separate monotonic clock."""
from contextlib import contextmanager
from collections import OrderedDict
import os
import select
import socket
import subprocess as sp
from threading import Lock, Thread
from time import monotonic, sleep

DISABLED, ARMED, ACTIVE, EXPIRED, STOPPED = range(5)
KEYS = "boot epoch session seq ack state stop photo expiries rejected alarm".split()
STATES = ["DISABLED", "ARMED", "ACTIVE", "EXPIRED", "STOPPED", "EXHAUSTED"]


class Bridge:
    """Relay only framed bytes to the C process. Faults never change its state directly."""
    def __init__(self, uart, sim):
        self.uart, self.sim = uart, sim
        self.row = {}
        self.fault = ""
        self.dropped = 0
        self.missed = False
        self.monitor = False
        self.error = None
        self.end = False
        self.updated = 0
        self.history = OrderedDict()
        self.history_lock = Lock()

    def record(self, row):
        """Preserve the actual simulator reply for an accepted grant or revoke."""
        if not row["ack"] or not row["session"]:
            return
        key = row["session"], row["ack"]
        with self.history_lock:
            previous = self.history.get(key)
            if previous is None and row["state"] in (ACTIVE, ARMED):
                self.history[key] = dict(board_ack=row["ack"], board_boot=row["boot"],
                                         board_epoch=row["epoch"], board_state=STATES[row["state"]],
                                         board_output=int(row["state"] == ACTIVE), board_later=None)
                if len(self.history) > 2048:
                    self.history.popitem(last=False)
            elif previous and previous["board_boot"] == row["boot"] and row["state"] in (EXPIRED, STOPPED):
                previous["board_later"] = STATES[row["state"]]

    def feedback(self, session, seq):
        with self.history_lock:
            return self.history.get((session, seq))

    def snapshot(self):
        row = self.row
        if not row or self.error or monotonic()-self.updated >= .35:
            return None
        return {**row, "state": STATES[row["state"]], "logical_output": int(row["state"] == ACTIVE),
                "origin": "SIMULATION", "rotation": "UNKNOWN", "relay": "UNKNOWN"}

    def command(self, text):
        self.sim.stdin.write(b"!" + text.encode() + b"\n")

    def relay(self):
        try:
            pending = outgoing = b""
            while not self.end:
                ready = select.select([self.uart, self.sim.stdout], [], [], .05)[0]
                if self.uart in ready:
                    data = self.uart.recv(4096)
                    if not data:
                        return
                    pending += data
                    if len(pending) > 8192:
                        raise ValueError("UART framing lost")
                    while b"\n" in pending:
                        line, pending = pending.split(b"\n", 1)
                        if self.fault == "cut":
                            continue
                        if line.startswith((b"P ", b"R ")):
                            if self.fault == "mute":
                                continue
                            if self.fault == "bad-replies":
                                line = b"X" + line[1:]
                        self.sim.stdin.write(line+b"\n")
                if self.sim.stdout in ready:
                    data = os.read(self.sim.stdout.fileno(), 4096)
                    if not data:
                        return
                    outgoing += data
                    while b"\n" in outgoing:
                        line, outgoing = outgoing.split(b"\n", 1)
                        if line.startswith(b"!"):
                            r = dict(zip(KEYS, map(int, line[1:].split()), strict=True))
                            if self.monitor and r["state"] != ACTIVE:
                                self.missed = True
                            self.record(r)
                            self.row = r
                            self.updated = monotonic()
                        elif self.fault != "cut":
                            if self.fault == "bad-samples" and int(line.split()[6]) % 10 == 0:
                                self.dropped += 1
                                line = b"Z"+line[1:]
                            self.uart.sendall(line+b"\n")
                    if len(outgoing) > 180:
                        raise ValueError("Bad simulator framing")
        except Exception as error:
            self.error = error

    def wait(self, **values):
        until = monotonic()+3
        while monotonic() < until:
            if self.error:
                raise self.error
            if all(self.row.get(k) == v for k, v in values.items()):
                return
            sleep(.01)
        raise AssertionError(f"Expected {values}, board reported {self.row}")


@contextmanager
def bridge(path):
    with socket.socket(socket.AF_UNIX) as s, sp.Popen(["build/h4/sc-simulator"],
            stdin=sp.PIPE, stdout=sp.PIPE, bufsize=0) as sim:
        s.connect(str(path))
        b = Bridge(s, sim)
        thread = Thread(target=b.relay, daemon=True)
        thread.start()
        try:
            b.wait(state=DISABLED)
            yield b
        finally:
            b.end = True
            thread.join(timeout=1)
            sim.terminate()
