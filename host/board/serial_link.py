"""Relay the guest's second UART to a USB serial port and observe it passively.

The relay forwards bytes unchanged in both directions. It never creates, delays on purpose,
repeats or extends a grant, and it has no fault injection. After any transport error it stops
and stays stopped. A new run is an explicit operator decision.
"""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import select
import socket
import stat
import struct
import termios
from threading import Thread
from time import monotonic

from host.board.wire import STATES, Decoder

BAUD = termios.B115200


def open_serial(path):
    """Open a tty raw at 115200 8N1 without flow control. Leave DTR and RTS released."""
    info = os.stat(path)
    if not stat.S_ISCHR(info.st_mode):
        raise ValueError(f"{path} is not a character device")
    fd = os.open(path, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        iflag, oflag, cflag, lflag, _, _, cc = termios.tcgetattr(fd)
        iflag &= ~(termios.IGNBRK | termios.BRKINT | termios.PARMRK | termios.ISTRIP | termios.INLCR |
                   termios.IGNCR | termios.ICRNL | termios.IXON | termios.IXOFF | termios.IXANY)
        oflag &= ~termios.OPOST
        lflag &= ~(termios.ECHO | termios.ECHONL | termios.ICANON | termios.ISIG | termios.IEXTEN)
        cflag &= ~(termios.CSIZE | termios.PARENB | termios.CSTOPB | termios.CRTSCTS | termios.HUPCL)
        cflag |= termios.CS8 | termios.CREAD | termios.CLOCAL
        cc[termios.VMIN], cc[termios.VTIME] = 0, 0
        termios.tcsetattr(fd, termios.TCSANOW, [iflag, oflag, cflag, lflag, BAUD, BAUD, cc])
        try:
            # On the DevKit auto-reset circuit, both lines released means "run".
            lines = struct.pack("I", termios.TIOCM_DTR | termios.TIOCM_RTS)
            fcntl.ioctl(fd, termios.TIOCMBIC, lines)
        except OSError:
            pass  # A pseudo-terminal used in tests has no modem lines.
        termios.tcflush(fd, termios.TCIOFLUSH)
        # CLOCAL is set, so blocking writes cannot wait for a carrier. Reads follow select().
        fcntl.fcntl(fd, fcntl.F_SETFL, fcntl.fcntl(fd, fcntl.F_GETFL) & ~os.O_NONBLOCK)
        return fd
    except BaseException:
        os.close(fd)
        raise


class Tap:
    """Board view reconstructed from frames already on the wire. Unknown stays unknown."""

    def __init__(self):
        self.board = Decoder()
        self.guest = Decoder()
        self.row = {}
        self.updated = None
        self.boots = []
        self.grants = 0

    def from_board(self, data, now):
        for kind, v in self.board.feed(data):
            if kind == "S":
                self.row.update(session=v[0], boot=v[2], epoch=v[3], seq=v[4], board_ms=v[5],
                                stop=v[6], photo=v[7], output=v[8], state=v[9])
                self.updated = now
            elif kind == "D":
                self.row.update(boot=v[0], rejected=v[1], expiries=v[2])
            elif kind == "B":
                self.boots.append(v[0])
                self.row.update(boot=v[0])

    def from_guest(self, data):
        for kind, v in self.guest.feed(data):
            if kind == "P":
                self.grants += 1
                self.row["ack"] = v[3]  # Last grant sequence forwarded. Acceptance is the board's decision.


class SerialBridge:
    """Same snapshot interface as the simulator bridge, without its test controls."""
    origin = "SERIAL"

    def __init__(self, uart, serial_fd):
        self.uart, self.fd = uart, serial_fd
        self.tap = Tap()
        self.error = None
        self.end = False

    def snapshot(self):
        tap, row = self.tap, self.tap.row
        if self.error or tap.updated is None or monotonic() - tap.updated >= .35:
            return None
        state = row["state"]
        return {"boot": row["boot"], "epoch": row["epoch"], "session": row["session"],
                "seq": row["seq"], "ack": row.get("ack", 0), "state": STATES[state] if state < len(STATES) else "UNKNOWN",
                "stop": row["stop"], "photo": row["photo"], "expiries": row.get("expiries"),
                "rejected": row.get("rejected"), "logical_output": row["output"],
                "origin": self.origin, "rotation": "UNKNOWN", "relay": "UNKNOWN",
                "boots_seen": len(tap.boots)}

    def relay(self):
        try:
            while not self.end:
                ready = select.select([self.uart, self.fd], [], [], .05)[0]
                if self.uart in ready:
                    data = self.uart.recv(4096)
                    if not data:
                        raise ConnectionError("Guest UART closed")
                    self.tap.from_guest(data)
                    view = memoryview(data)
                    while view:
                        view = view[os.write(self.fd, view):]
                if self.fd in ready:
                    data = os.read(self.fd, 4096)
                    if not data:
                        raise ConnectionError("Serial device closed")
                    self.tap.from_board(data, monotonic())
                    self.uart.sendall(data)
        except Exception as error:  # Report once. Never reopen automatically.
            self.error = error


@contextmanager
def serial_bridge(uart, device):
    fd = open_serial(device)
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.connect(str(uart))
            b = SerialBridge(s, fd)
            thread = Thread(target=b.relay, daemon=True)
            thread.start()
            try:
                yield b
            finally:
                b.end = True
                thread.join(timeout=1)
    finally:
        os.close(fd)


def describe(device):
    """Short, non-identifying readiness check used by the preflight tool."""
    path = Path(device)
    if not path.exists():
        return f"{device} not found. Attach the board to WSL first (see docs/esp32-bench.md)"
    if not os.access(path, os.R_OK | os.W_OK):
        return f"No read/write access to {device}. Add your user to the dialout group and log in again"
    return None
