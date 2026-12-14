"""Hardware-free stand-in for a USB serial board: the C simulator behind a pseudo-terminal.

Usage: python -m tests.controller.fake_board   (prints the device path, Ctrl+C to stop)
The simulator runs the same board core as the firmware. It is not evidence about an ESP32.
"""
import os
import select
import subprocess as sp
from threading import Thread

SIM = "build/h4/sc-simulator"


class FakeBoard:
    def __init__(self):
        self.master, slave = os.openpty()
        self.path = os.ttyname(slave)
        os.close(slave)  # The device under test opens the path itself.
        self.sim = sp.Popen([SIM], stdin=sp.PIPE, stdout=sp.PIPE, bufsize=0)
        self.status = {}
        self.end = False
        self.thread = Thread(target=self.run, daemon=True)
        self.thread.start()

    def command(self, text):
        """Simulator test hooks such as stop, release, boot. Never reachable from the bridge."""
        self.sim.stdin.write(b"!" + text.encode() + b"\n")

    def run(self):
        pending = incoming = b""
        try:
            while not self.end:
                ready = select.select([self.master, self.sim.stdout], [], [], .05)[0]
                if self.master in ready:
                    try:
                        incoming += os.read(self.master, 4096)
                    except OSError:  # Nobody holds the device open yet.
                        select.select([], [], [], .02)
                    while b"\n" in incoming:
                        line, incoming = incoming.split(b"\n", 1)
                        # A line starting with "!" would be a simulator command. Drop it.
                        if not line.startswith(b"!"):
                            self.sim.stdin.write(line + b"\n")
                    if len(incoming) > 4096:
                        incoming = b""
                if self.sim.stdout in ready:
                    pending += os.read(self.sim.stdout.fileno(), 4096)
                    while b"\n" in pending:
                        line, pending = pending.split(b"\n", 1)
                        if line.startswith(b"!"):
                            keys = "boot epoch session seq ack state stop photo expiries rejected".split()
                            self.status = dict(zip(keys, map(int, line[1:].split())))
                        else:
                            os.write(self.master, line + b"\n")
        except (OSError, ValueError, BrokenPipeError):
            pass

    def unplug(self):
        self.close()

    def close(self):
        if self.end:
            return
        self.end = True
        self.thread.join(timeout=1)
        os.close(self.master)
        self.sim.terminate()
        self.sim.wait(timeout=2)
        self.sim.stdin.close()
        self.sim.stdout.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


if __name__ == "__main__":
    with FakeBoard() as board:
        print(board.path, flush=True)
        try:
            board.thread.join()
        except KeyboardInterrupt:
            pass
