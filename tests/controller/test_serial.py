"""Serial path checks without hardware: codec conformance, preflight and the USB relay.

Build first with `make test-serial`. The board is the C simulator behind a pseudo-terminal.
"""
import ctypes as c
import random
import socket
import tempfile
import unittest
from pathlib import Path
from time import monotonic, sleep

from host.board import wire
from host.board.serial_link import serial_bridge
from tests.controller.fake_board import FakeBoard
from tools.esp32.preflight import check

LIB = Path("build/host/libscwire.so")


class Frame(c.Structure):
    _fields_ = [("type", c.c_char), ("v", c.c_uint32 * 10)]


class Line(c.Structure):
    _fields_ = [("text", c.c_char * wire.LINE), ("used", c.c_size_t), ("discard", c.c_bool)]


class Codec(unittest.TestCase):
    """The Python tools must accept exactly what the firmware and QNX adapter accept."""

    @classmethod
    def setUpClass(cls):
        cls.c = c.CDLL(str(LIB.resolve()))
        cls.c.encode.argtypes = [c.POINTER(c.c_char), Frame]
        cls.c.decode.argtypes = [c.POINTER(Line), c.c_char, c.POINTER(Frame)]

    def c_encode(self, kind, values):
        out = c.create_string_buffer(wire.LINE + 8)
        f = Frame(kind.encode(), (c.c_uint32 * 10)(*values))
        size = self.c.encode(out, f)
        return out.raw[:size]

    def c_decode(self, data):
        line, frame, found = Line(), Frame(), []
        for byte in data:
            r = self.c.decode(c.byref(line), bytes([byte]), c.byref(frame))
            if r == 1:
                kind = frame.type.decode()
                found.append((kind, tuple(frame.v[:wire.FIELDS[kind]])))
            elif r < 0:
                found.append(None)
        return found

    def py_decode(self, data):
        d = wire.Decoder()
        found = d.feed(data)
        # Represent rejections the same way as the C helper, in order.
        return found, d.rejected

    def test_encode_matches(self):
        rng = random.Random(7)
        edges = [0, 1, 9, 10, 4294967295]
        for _ in range(3000):
            kind = rng.choice(list(wire.FIELDS))
            values = [rng.choice(edges + [rng.getrandbits(32)]) for _ in range(wire.FIELDS[kind])]
            frame = wire.encode(kind, *values)
            self.assertEqual(frame, self.c_encode(kind, values))
            self.assertEqual(self.c_decode(frame), [(kind, tuple(values))])

    def test_mutations_agree(self):
        rng = random.Random(11)
        samples = [wire.encode("S", *[rng.getrandbits(16) for _ in range(10)]),
                   wire.encode("P", 3, 4, 5, 6), wire.encode("Q", 1, 2), wire.encode("D", 1, 0, 0)]
        extra = [b"S 1 1 2*00\n", b"P 1 01 2 3 4*58\n", b"Q 2 1 2*FF\n", b"q 1 1 2*1B\n",
                 b"P 1 1 2 3 4*5a\n", b"Q 1 4294967296 1*00\n", b"\r\n", b"\n", b"B 1  1*00\n",
                 b"X" * 200 + b"\n", b"ets Jun  8 2016 00:22:57\r\n"]
        for case in extra + samples:
            self.check(case)
        for _ in range(4000):
            data = bytearray(rng.choice(samples))
            for _ in range(rng.randint(1, 3)):
                at = rng.randrange(len(data))
                op = rng.random()
                if op < .4:
                    data[at] = rng.randrange(256)
                elif op < .7:
                    data.insert(at, rng.choice(b" 0123456789*\r\nAPQ"))
                elif len(data) > 1:
                    del data[at]
            self.check(bytes(data) + b"\n")

    def check(self, data):
        expected = self.c_decode(data)
        frames, rejected = self.py_decode(data)
        self.assertEqual(frames, [f for f in expected if f], data)
        self.assertEqual(rejected, expected.count(None), data)


class Guest:
    """Plays the QNX adapter's side of wire version 1 against the relay."""

    def __init__(self, conn):
        self.conn, self.decoder, self.challenge = conn, wire.Decoder(), 0
        conn.settimeout(.5)

    def poll(self, session):
        self.challenge += 1
        self.conn.sendall(wire.encode("Q", session, self.challenge))
        until = monotonic() + .5
        while monotonic() < until:
            for kind, v in self.decoder.feed(self.conn.recv(4096)):
                if kind == "S" and v[1] == self.challenge:
                    return v
        raise AssertionError("No sample through the relay")

    def send(self, kind, sample):
        self.conn.sendall(wire.encode(kind, sample[0], sample[2], sample[3], sample[4]))


class Relay(unittest.TestCase):

    def test_preflight_polls_without_granting(self):
        with FakeBoard() as board:
            result = check(board.path, 40, .02)
            self.assertTrue(result["ok"], result)
            self.assertEqual(result["states"], ["DISABLED"])
            self.assertEqual((result["logical_output"], result["stop_input"]), (0, 0))
            self.assertEqual(result["replies"], 40)
            board.command("stop")
            sleep(.1)
            result = check(board.path, 10, .02)
            self.assertEqual((result["states"], result["stop_input"]), (["STOPPED"], 1))
        self.assertIn("not found", check(board.path, 10, .02)["problems"][0])

    def test_relay_grant_expiry_stop_and_unplug(self):
        with tempfile.TemporaryDirectory() as temp, FakeBoard() as board:
            path = Path(temp) / "uart"
            with socket.socket(socket.AF_UNIX) as server:
                server.bind(str(path))
                server.listen(1)
                with serial_bridge(path, board.path) as bridge:
                    conn, _ = server.accept()
                    guest = Guest(conn)
                    self.assertIsNone(bridge.snapshot())
                    guest.send("R", guest.poll(5))
                    for _ in range(15):  # About 300 ms of renewals at the 20 ms period.
                        guest.send("P", guest.poll(5))
                        sleep(.02)
                    view = bridge.snapshot()
                    self.assertEqual((view["state"], view["logical_output"], view["origin"]),
                                     ("ACTIVE", 1, "SERIAL"))
                    self.assertEqual((view["relay"], view["rotation"]), ("UNKNOWN", "UNKNOWN"))
                    self.assertEqual(bridge.tap.grants, 15)
                    self.assertGreater(view["ack"], 0)
                    for _ in range(20):  # Keep polling, stop granting. The board expires alone.
                        sample = guest.poll(5)
                        sleep(.02)
                    self.assertEqual(wire.STATES[sample[9]], "EXPIRED")
                    self.assertEqual((bridge.snapshot()["state"], bridge.snapshot()["logical_output"]),
                                     ("EXPIRED", 0))
                    guest.send("P", sample)  # A late grant cannot re-arm an expired lease.
                    self.assertEqual(wire.STATES[guest.poll(5)[9]], "EXPIRED")
                    board.command("stop")
                    sleep(.05)
                    self.assertEqual(guest.poll(5)[6], 1)
                    board.unplug()
                    sleep(.2)
                    self.assertIsNotNone(bridge.error)
                    self.assertIsNone(bridge.snapshot())
                    conn.close()


if __name__ == "__main__":
    unittest.main()
