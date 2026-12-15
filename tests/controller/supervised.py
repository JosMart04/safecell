"""Exercise the simulator with actual OpenCV inference, without opening any device."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
import json
import os
import socket
import struct
from threading import Event
from time import monotonic, sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import cv2
from websockets.sync.client import connect
from websockets.exceptions import InvalidStatus

from host.vision.detector import demo_frames

HOST = "127.0.0.1:" + os.getenv("SC_DASHBOARD_PORT", "8088")
ORIGIN = "http://" + HOST
API = ORIGIN + "/api/v1"
STREAM = "ws://" + HOST + "/api/v1/supervised/camera?source=camera"
PHONE = "127.0.0.1:8139"


def get(path="/status"):
    with urlopen(API + path, timeout=4) as response:
        return json.load(response)


def wait(check, timeout=6):
    end = monotonic() + timeout
    while monotonic() < end:
        status = get()
        r, b = status["current"], status["controller"]
        if r and b and check(r, b):
            return r
        sleep(.035)
    raise AssertionError((r, b))


def action(name, row, owner, expected=200, phone=False):
    path = f"/supervised/{name}/{row['generation']}"
    host = PHONE if phone else HOST
    req = Request(API + path, method="POST", headers={"Host": host, "Origin": "http://"+host,
                                                     "X-SafeCell-Owner": owner})
    if name in ("HELP", "CHECK_OK"):
        req.add_header("X-SafeCell-Response", "exercise")
    try:
        with urlopen(req, timeout=6) as response:
            code = response.status
    except HTTPError as e:
        code = e.code
    assert code == expected, (name, code, expected, get()["current"])


class Camera:
    def __init__(self):
        frame = next(demo_frames())
        self.buffers = {}
        for name, dx in (("tracked", -150), ("near", -40), ("entry", 15)):
            transform = cv2.getRotationMatrix2D((320, 240), 0, 1) + [[0, 0, dx], [0, 0, 0]]
            shifted = cv2.warpAffine(frame, transform, (640, 480))
            pixels = cv2.resize(shifted, (320, 240), interpolation=cv2.INTER_AREA)
            self.buffers[name] = cv2.cvtColor(pixels, cv2.COLOR_BGR2RGBA).tobytes()
        self.buffers["blank"] = bytes(320*240*4)
        self.view = "tracked"
        self.last = None
        self.done = Event()

    def run(self, ws):
        start = monotonic()
        seq = 0
        while not self.done.wait(.025):
            key = self.view
            if key == "pause":
                continue
            seq += 1
            ws.send(struct.pack("<II", seq, round(1000*(monotonic()-start))) + self.buffers[key])
            row = json.loads(ws.recv(timeout=6))
            assert row["capture"] == seq and row["processor"] == "QNX"
            assert row["state"] == ("SUPERVISED" if self.owner else "ADVISORY") and row["image"] is None
            self.last = row

    @contextmanager
    def stream(self, phone=False):
        # Reproduce the Host and Origin of the ADB tunnel over a loopback socket.
        self.phone = phone
        host = PHONE if phone else HOST
        with socket.create_connection(("127.0.0.1", int(HOST.split(":")[1]))) as sock, \
                connect(STREAM.replace(HOST, host), origin="http://"+host, sock=sock,
                        proxy=None, compression=None) as ws:
            opened = json.loads(ws.recv(timeout=12))
            assert opened["channel"] == ("phone" if phone else "laptop")
            self.owner = opened["owner"]
            with ThreadPoolExecutor(max_workers=1) as pool:
                thread = pool.submit(self.run, ws)
                try:
                    yield
                finally:
                    self.done.set()
                    thread.result()

    def arm(self):
        self.view = "tracked"
        row = wait(lambda r,b: r["vision"] == "TRACKED" and r["b"] == "LOCKED"
                   and not r["permit"] and not b["logical_output"])
        if row["response"] in ("CHECK", "HELP", "NO_REPLY"):
            action("RESET", row, self.owner, 409, self.phone)
            action("CHECK_OK", row, self.owner, phone=self.phone)
            action("CHECK_OK", row, self.owner, 409, self.phone)
            row = wait(lambda r,b: r["response"] == "CLOSED" and not r["permit"])
        action("START", row, self.owner, 409, self.phone)
        action("RESET", row, self.owner, phone=self.phone)
        ready = wait(lambda r,b: r["b"] == "READY" and not b["logical_output"])
        action("START", row, self.owner, 409, self.phone)
        action("START", ready, self.owner, phone=self.phone)
        wait(lambda r,b: r["b"] == "RUNNING" and r["permit"] and b["logical_output"]
             and b["state"] == "ACTIVE" and b["ack"] > 0)


def stopped(reason):
    return wait(lambda r,b: r["b"] == "LOCKED" and r["first"] == reason
                and not r["permit"] and not b["logical_output"] and b["state"] == "ARMED")


def verify():
    status = get()
    assert status["profile"] == "SUPERVISED" and status["controller"]["origin"] == "SIMULATION"
    assert status["current"]["vision"] == "WAITING" and status["permit"] == 0
    def refuse_lab(case, expected, origin=ORIGIN, marker="simulation"):
        req = Request(API + "/lab/" + case, method="POST",
                      headers={"Origin": origin, "X-SafeCell-Lab": marker})
        try:
            with urlopen(req, timeout=5):
                raise AssertionError("Unexpected lab access")
        except HTTPError as error:
            assert error.code == expected, error
    assert len(get("/lab")["cases"]) == 12
    refuse_lab("policy", 403, origin="https://example.invalid")
    refuse_lab("policy", 403, marker="")
    refuse_lab("unknown", 404)
    def refused(endpoint, origin=ORIGIN):
        try:
            with connect(endpoint, origin=origin, proxy=None):
                raise AssertionError("Unexpected camera accepted")
        except InvalidStatus as error:
            assert error.response.status_code == 403
    refused(STREAM.replace("source=camera", "source=clip"))
    refused(STREAM, "https://example.invalid")
    camera = Camera()
    with camera.stream():
        row = wait(lambda r,b: r["vision"] == "TRACKED")
        refuse_lab("all", 409)
        print("PASS  Fault lab rejects other origins, missing marker, unknown cases and a busy camera")
        action("RESET", row, "wrong owner", 403)
        action("ESTOP", row, camera.owner, 400)
        refused(STREAM)
        # A tracked entry from READY locks without suggesting an injury.
        action("RESET", row, camera.owner)
        wait(lambda r,b: r["b"]=="READY" and not r["permit"])
        camera.view = "entry"
        early = stopped("ZONE_ENTRY")
        assert early["response"] in ("IDLE","CLOSED")
        assert get()["incidents"][0]["previous_b"] == "READY"
        print("PASS  Red crossing from READY locks without an injury check")
        camera.arm()
        print("PASS  Exclusive owner, manual RESET / START, stale action refused, simulated output ON")
        camera.view = "near"
        wait(lambda r,b: r["vision"] == "WARNING" and r["permit"] and b["logical_output"])
        camera.view = "entry"
        row = stopped("ZONE_ENTRY")
        assert row["response"] == "CHECK" and row["deadline"] > row["ms"]
        assert get()["incidents"][0]["previous_b"] == "RUNNING"
        print("PASS  Red crossing from RUNNING opens an automatic injury check")
        assert row["a"] == "RUNNING" and row["vision"] == "ENTRY"
        assert camera.last["vision"] == "ZONE ENTRY"
        action("RESET", row, camera.owner, 409)
        incident = get()["incidents"][0]
        detail = get("/incidents/" + str(incident["id"]))
        event = next(r for r in detail["rows"] if r["id"] == incident["id"])
        assert event["event"] == "ZONE_ENTRY" and event["event_seq"] == event["vision_capture"] > 0
        assert detail["profile"] == "SUPERVISED" and detail["first"] == "ZONE_ENTRY"
        assert detail["camera"] == "laptop" and detail["trigger"] == "VISION_IPC"
        fact = detail["observations"][event["frame_key"]]
        assert fact["capture"] == event["vision_capture"] and fact["vision"] == "ZONE ENTRY"
        assert fact["hands"] and "image" not in fact
        assert fact["context"]["views"] == event["views"] == "PRIMARY ONLY"
        assert event["activity"] == fact["context"]["activity"]
        assert event["observations"] and event["requests"] > event["observations"]
        assert all(pid and priority for pid, priority in event["senders"][:6])
        assert any(item["id"] == event["id"] for item in get()["timeline"])
        print("PASS  Mission Control sender metadata, incident context and timeline")
        print("PASS  Amber warning stays ON, red entry -> B LOCKED / permit 0 / ESP32 output OFF")
        camera.view = "tracked"
        sleep(.65)
        assert stopped("ZONE_ENTRY")["vision"] == "TRACKED"
        camera.arm()
        detail = get("/incidents/" + str(incident["id"]))
        assert detail["recovered"]
        assert any(r["board_ack"] == r["seq"] and r["board_output"] == 0 and r["board_state"] == "ARMED"
                   for r in detail["rows"] if r["id"] > incident["id"] and r["event"] == "SAMPLE")
        print("PASS  Historical landmarks, QNX stream and decision trigger, correlated simulator ACK")
        print("PASS  First cause and frame retained, no automatic restart, explicit recovery")
        for mode in ("pause", "blank"):
            camera.view = mode
            stopped("VISION_LOST")
            camera.arm()
            print("PASS  Vision loss (" + mode + "), independent lock and manual recovery")
    stopped("VISION_LOST")
    wait(lambda r,b: r["vision"] == "WAITING")
    print("PASS  Camera disconnect. Guest locked, ESP32 simulator OFF")


if __name__ == "__main__":
    verify()
