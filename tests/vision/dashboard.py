"""Exercise the loopback dashboard without accessing a camera, mic or telephone."""
import base64
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
import json
import os
import struct
from urllib.request import urlopen
import wave

import cv2
from websockets.sync.client import connect
from host.vision.detector import demo_frames

host = "127.0.0.1:" + os.getenv("SC_DASHBOARD_PORT", "8088")
url = "http://" + host


def channel(route):
    return connect("ws://" + host + "/api/v1/workcell/" + route, origin=url, proxy=None,
                   open_timeout=10, close_timeout=5)


def replay():
    seen = []
    with channel("replay?scale=300") as ws:
        for i in range(140):
            item = json.loads(ws.recv(timeout=8))
            assert item["processor"] == "QNX" and item["step"] == i
            seen.append(item)
        assert seen[11]["position_um"] == 7200
        assert seen[18]["state"] == "RUNNING"
        assert seen[48]["first"] == "PROXIMITY" and seen[48]["state"] == "LOCKED"
        assert seen[70]["reverse"] and seen[100]["vision"] == "VISION STALE"
        assert seen[121]["vision"] == "VISIBILITY UNCERTAIN"
        assert seen[137]["state"] == "RUNNING"
    print("PASS  Calibrated QNX side view, faults and recovery")


def clip():
    with channel("vision?source=clip") as ws:
        rows = [json.loads(ws.recv(timeout=10)) for _ in range(10)]
        for r in rows:
            assert r["origin"] == "CLIP" and r["state"] == "ADVISORY"
            assert base64.b64decode(r["image"]).startswith(b"\xff\xd8")
        assert any(r["hands"] for r in rows)
    print("PASS  Public clip, OpenCV landmarks and QNX advisory metadata")


def camera_fixture():
    # Same binary contract as the browser, populated from a file only.
    frame = next(demo_frames())
    buffer = cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA).tobytes()
    for calibration in [0, 1]:
        with channel(f"vision?source=camera&calibrated={calibration}&zone=300,180,100,180") as ws:
            for i in (1, 4):
                ws.send(struct.pack("<II", i, i*200)+buffer)
                item = json.loads(ws.recv(timeout=10))
                assert item["origin"] == "CAMERA" and item["image"] is None
                assert len(item["hands"][0]["points"]) == 21
                assert item["vision"] == ("ZONE ENTRY" if calibration else "CALIBRATION REQUIRED")
                assert item["state"] == "ADVISORY" and item["capture"] == i
                if i == 4:
                    assert item["skipped"] == 2
    print("PASS  File-fed camera transport, zone calibration, skipped frames and no image echo")


def camera_alerts():
    # The real camera begins with no calibration parameter. Exercise an
    # approach and a crossing by moving the fixture in the image plane.
    frame = next(demo_frames())
    seen = set()
    with channel("vision?source=camera") as ws:
        for i, offset in enumerate((0, -120, -95, -70, -45, -20, 0, 20), start=1):
            shifted = cv2.warpAffine(frame, cv2.getRotationMatrix2D((320,240), 0, 1)
                                     + [[0,0,offset], [0,0,0]], (640,480))
            pixels = cv2.resize(shifted, (320,240), interpolation=cv2.INTER_AREA)
            ws.send(struct.pack("<II", i, i*200)+cv2.cvtColor(pixels, cv2.COLOR_BGR2RGBA).tobytes())
            row = json.loads(ws.recv(timeout=10))
            assert row["origin"] == "CAMERA" and row["processor"] == "QNX"
            assert row["state"] == "ADVISORY" and row["vision"] != "CALIBRATION REQUIRED"
            if i == 1:
                assert row["vision"] == "ZONE ENTRY", row["vision"]
            seen.add(row["vision"])
        assert {"ZONE ENTRY", "PROXIMITY WARNING", "HAND TRACKED"} <= seen, seen
        ws.send(struct.pack("<II", 9, 1800) + bytes(320*240*4))
        row = json.loads(ws.recv(timeout=10))
        assert row["vision"] == "VISIBILITY UNCERTAIN" and not row["hands"]
    print("PASS  Default camera zone, approach, entry, withdrawal and obscured view")


def comparison():
    with channel("comparison") as ws:
        rows = [json.loads(ws.recv(timeout=10)) for _ in range(120)]
    assert all(r["state"]=="ADVISORY" and r["origin"]=="REPLAY" and r["processor"]=="QNX"
               and not r["vision_stream"] for r in rows)
    assert [rows[i]["context"]["activity"] for i in range(12,120,20)] == [
        "COORDINATED MOTION","INDEPENDENT REACH","DIVERGING MOTION","PROLONGED PROXIMITY",
        "VISIBILITY DEGRADED","INSUFFICIENT CONTEXT"]
    assert [rows[i]["context"]["views"] for i in range(12,120,20)] == [
        "BOTH VIEWS TRACKING","CROSS-VIEW DISAGREEMENT","TEMPORAL MISMATCH",
        "CROSS-VIEW AGREEMENT","PRIMARY VIEW UNCERTAIN","SECONDARY VIEW LOST"]
    print("PASS  Six synthetic motion and view comparisons, QNX advisory only")


def guide():
    for key in ("bleeding", "safety", "part", "breathing", "dispatch", "support"):
        for mode in ("drill", "help"):
            with urlopen(url + f"/audio/{mode}-{key}.wav", timeout=4) as response:
                data = response.read()
            with wave.open(BytesIO(data)) as audio:
                assert audio.getnframes() > audio.getframerate()
    print("PASS  12 offline audio files served without playback")


with ThreadPoolExecutor(max_workers=2) as pool:
    jobs = [pool.submit(fn) for fn in (replay, clip, camera_fixture, camera_alerts, guide, comparison)]
    for job in jobs:
        job.result()
