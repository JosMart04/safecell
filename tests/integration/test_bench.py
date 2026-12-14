"""BENCH input contract without devices or QNX: host-built sc-fusion stands in for the guest."""
from contextlib import contextmanager
import hashlib
import hmac
import json
import os
from pathlib import Path
import socket
import struct
import tempfile
from threading import Thread
from time import monotonic, sleep
import unittest
from unittest import mock
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from fastapi import FastAPI
import uvicorn
from websockets.exceptions import ConnectionClosed, InvalidStatus
from websockets.sync.client import connect

from host.api.bench import attach_bench
from host.api.workcell import guest

FUSION = ["build/host/sc-fusion"]


class Blind:
    """Camera detector stand-in. The bench contract is independent of the models."""
    def detect(self, image, tracker, ms):
        return [], 2


class Bench(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        if not Path(FUSION[0]).exists():
            raise unittest.SkipTest("Run make build/host/sc-fusion first")
        cls.temp = tempfile.TemporaryDirectory()
        cls.key = Path(cls.temp.name) / "bench.key"
        app = FastAPI()
        with mock.patch.dict(os.environ, {"SC_BENCH": "1"}):
            attach_bench(app, FUSION, Blind(), guest, key_file=cls.key)
        cls.routes = [(r.path, getattr(r, "methods", None)) for r in app.routes]
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        cls.host = "127.0.0.1:%d" % sock.getsockname()[1]
        cls.server = uvicorn.Server(uvicorn.Config(app, log_level="error", lifespan="off"))
        cls.thread = Thread(target=cls.server.run, kwargs={"sockets": [sock]}, daemon=True)
        cls.thread.start()
        while not cls.server.started:
            sleep(.01)

    @classmethod
    def tearDownClass(cls):
        cls.server.should_exit = True
        cls.thread.join(timeout=5)
        cls.temp.cleanup()

    def token(self, name):
        return hmac.new(self.key.read_bytes(), name.encode(), hashlib.sha256).hexdigest()

    @contextmanager
    def open(self, name, proof=None, origin=None):
        with connect(f"ws://{self.host}/api/v1/bench/input/{name}", origin=origin or "http://" + self.host,
                     proxy=None, open_timeout=5) as ws:
            ws.send(proof or self.token(name))
            yield ws

    def status(self):
        with urlopen(f"http://{self.host}/api/v1/bench/status", timeout=5) as r:
            return json.loads(r.read())

    def wait_inactive(self, name, limit=3):
        until = monotonic() + limit
        while monotonic() < until:
            if not self.status().get(name, {}).get("active"):
                return
            sleep(.05)
        self.fail(f"{name} stayed active")

    def move(self, ws, x, reports=1, **extra):
        ws.send(json.dumps({"device": 1, "x": x, "y": 0, "reports": reports, "connected": True, **extra}))
        return json.loads(ws.recv(timeout=5))

    def test_disabled_without_opt_in(self):
        app = FastAPI()
        with mock.patch.dict(os.environ, {"SC_BENCH": "0"}):
            attach_bench(app, FUSION, Blind(), guest, key_file=self.key.with_name("unused"))
        self.assertFalse(any("bench" in getattr(r, "path", "") for r in app.routes))
        self.assertFalse(self.key.with_name("unused").exists())

    def test_no_write_routes_and_private_key(self):
        for path, methods in self.routes:
            if "bench" in path and methods:
                self.assertEqual(methods, {"GET"}, path)
        self.assertEqual(self.key.stat().st_mode & 0o777, 0o600)

    def test_pairing_only_for_the_local_page(self):
        def pair(name, headers):
            request = Request(f"http://{self.host}/api/v1/bench/pair/{name}", headers=headers)
            with urlopen(request, timeout=5) as r:
                return json.loads(r.read())
        same = {"Sec-Fetch-Site": "same-origin"}
        self.assertEqual(pair("acer", same)["token"], self.token("acer"))
        self.assertNotEqual(pair("mouse", same)["token"], self.token("acer"))
        refused = [("acer", {}), ("acer", {"Sec-Fetch-Site": "cross-site"}),
                   ("acer", {"Sec-Fetch-Site": "same-site"}), ("relay", same),
                   ("acer", {**same, "Host": "rebound.example:8098"})]
        for name, headers in refused:
            with self.assertRaises(HTTPError, msg=(name, headers)) as caught:
                pair(name, headers)
            self.assertIn(caught.exception.code, (403, 404))

    def test_rejects_bad_token_and_foreign_origin(self):
        with self.open("mouse", proof="0" * 64) as ws:
            with self.assertRaises(ConnectionClosed) as caught:
                ws.recv(timeout=5)
        self.assertEqual(caught.exception.rcvd.code, 1008)
        with self.open("phone", proof=self.token("acer")) as ws:  # A token is bound to its channel.
            with self.assertRaises(ConnectionClosed):
                ws.recv(timeout=5)
        with self.assertRaises((InvalidStatus, ConnectionClosed)):
            with self.open("mouse", origin="http://attacker.example") as ws:
                ws.recv(timeout=5)
        with self.assertRaises((InvalidStatus, ConnectionClosed)):
            with self.open("relay") as ws:
                ws.recv(timeout=5)

    def test_mouse_contract_expiry_and_advisory_only(self):
        with self.open("mouse") as ws:
            self.assertEqual(ws.recv(timeout=15), "READY")
            replies = [self.move(ws, x, reports=i + 1) for i, x in enumerate([0, 40, 80, 60, 40, 20])]
            self.assertEqual([r["motion"] for r in replies],
                             ["PAUSED", "FORWARD", "FORWARD", "REVERSE", "REVERSE", "REVERSE"])
            self.assertTrue(self.status()["mouse"]["active"])
            with connect(f"ws://{self.host}/api/v1/bench/view", origin="http://" + self.host,
                         proxy=None) as view:
                row = json.loads(view.recv(timeout=5))["mouse"]
            self.assertEqual((row["state"], row["origin"], row["processor"]), ("ADVISORY", "BENCH", "QNX"))
            self.assertEqual((row["reference"], row["position_um"]), ("UNAVAILABLE", None))
            self.assertTrue(row["reverse"])
            # Holding the socket open without data must not keep the source fresh.
            sleep(.6)
            self.assertFalse(self.status()["mouse"]["active"])
            with self.assertRaises(ConnectionClosed):  # Server closes after three silent seconds.
                ws.recv(timeout=6)
        counters = self.status()["mouse"]
        self.assertEqual((counters["samples"], counters["forward"], counters["reverse"], counters["reports"]),
                         (6, 2, 3, 6))

    def test_invalid_packets_close_the_stream(self):
        bad = [{"device": 1, "x": 1, "y": 0, "reports": 1, "connected": True, "button": 1},
               {"device": 1, "x": 1.5, "y": 0, "reports": 1, "connected": True},
               {"device": 1, "x": 2000000, "y": 0, "reports": 1, "connected": True},
               {"device": True, "x": 1, "y": 0, "reports": 1, "connected": True},
               {"device": 1, "x": 1, "y": 0, "reports": -1, "connected": True},
               {"device": 1, "x": 1, "y": 0, "reports": 1, "connected": 1}]
        for packet in bad:
            with self.open("mouse") as ws:
                self.assertEqual(ws.recv(timeout=15), "READY")
                ws.send(json.dumps(packet))
                with self.assertRaises(ConnectionClosed, msg=packet):
                    ws.recv(timeout=5)
            self.wait_inactive("mouse")

    def test_single_client_per_channel_and_reconnect(self):
        with self.open("mouse") as first:
            self.assertEqual(first.recv(timeout=15), "READY")
            with self.open("mouse") as second:
                with self.assertRaises(ConnectionClosed) as caught:
                    second.recv(timeout=5)
                self.assertEqual(caught.exception.rcvd.code, 1008)
            self.move(first, 5)
        with self.open("mouse") as again:  # A clean disconnect frees the channel.
            self.assertEqual(again.recv(timeout=15), "READY")

    def test_view_stop_closes_inputs(self):
        with self.open("mouse") as ws:
            self.assertEqual(ws.recv(timeout=15), "READY")
            self.move(ws, 1)
            with connect(f"ws://{self.host}/api/v1/bench/view", origin="http://" + self.host,
                         proxy=None) as view:
                view.recv(timeout=5)
                view.send("STOP")
                with self.assertRaises(ConnectionClosed):
                    for _ in range(50):
                        ws.recv(timeout=5)
        self.wait_inactive("mouse")

    def test_camera_frame_contract(self):
        frame = bytes(320 * 240 * 4)
        with self.open("acer") as ws:
            self.assertEqual(ws.recv(timeout=15), "READY")
            ws.send(struct.pack("<II", 1, 10) + frame)
            reply = json.loads(ws.recv(timeout=10))
            self.assertEqual((reply["capture"], reply["vision"]), (1, "NO HAND DETECTED"))
            ws.send(struct.pack("<II", 1, 20) + frame)  # A repeated capture identity is refused.
            with self.assertRaises(ConnectionClosed):
                ws.recv(timeout=5)
        with self.open("acer") as ws:
            self.assertEqual(ws.recv(timeout=15), "READY")
            ws.send(struct.pack("<II", 1, 10) + frame[:-4])  # Wrong size.
            with self.assertRaises(ConnectionClosed):
                ws.recv(timeout=5)
        self.wait_inactive("acer")
        with self.assertRaises(HTTPError):
            urlopen(f"http://{self.host}/api/v1/bench/input/acer", timeout=5)


if __name__ == "__main__":
    unittest.main()
