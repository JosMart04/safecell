"""Opt-in, bounded desk tests. No recordings, actuator access or remote inference."""
import asyncio
import base64
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import struct
from time import monotonic

import cv2
from fastapi import HTTPException, Request, WebSocket, WebSocketDisconnect
import numpy as np

from host.vision.detector import Tracker
from host.vision.observations import Observation

CHANNELS = ("acer", "phone", "mouse")
KEY = Path("build/h4/bench.key")


def render(detector, tracker, data, ms):
    frame = np.frombuffer(data, np.uint8, offset=8).reshape(240, 320, 4)
    image = cv2.cvtColor(frame, cv2.COLOR_RGBA2BGR)
    hands, quality = detector.detect(cv2.resize(image, (640, 480)), tracker, ms)
    ok, photo = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 78])
    if not ok:
        raise ValueError("Image unavailable")
    return hands, quality, base64.b64encode(photo).decode("ascii")


def local(ws):
    host = ws.headers.get("host", "")
    return host.split(":")[0] in ("127.0.0.1", "localhost") and ws.headers.get("origin") == "http://" + host


def same_page(request):
    """Only a page served by this loopback dashboard may read a pairing token.

    The Host check refuses DNS rebinding and Sec-Fetch-Site refuses other sites in the browser.
    A local process running as this user can already read the key file, so it gains nothing.
    """
    host = request.headers.get("host", "")
    return (host.split(":")[0] in ("127.0.0.1", "localhost") and
            request.headers.get("sec-fetch-site") == "same-origin")


def mouse_row(row):
    if not isinstance(row, dict) or set(row) != {"device", "x", "y", "reports", "connected"}:
        raise ValueError("Invalid motion packet")
    if any(type(row[k]) is not int or abs(row[k]) > 1000000 for k in ("x", "y", "reports", "device")):
        raise ValueError("Invalid motion count")
    if not 0 <= row["device"] <= 255 or row["reports"] < 0 or type(row["connected"]) is not bool:
        raise ValueError("Invalid device")
    return row


def attach_bench(app, command, detector, guest, key_file=KEY, *, mouse_only=False):
    if not mouse_only and os.environ.get("SC_BENCH") != "1":
        return
    channels = ("mouse",) if mouse_only else CHANNELS
    key = secrets.token_hex(32)
    key_file.parent.mkdir(exist_ok=True, parents=True)
    key_file.unlink(missing_ok=True)
    with key_file.open("x") as out:
        os.fchmod(out.fileno(), 0o600)
        out.write(key)

    latest, updated, stats, clients = {}, {}, {}, {}

    mount = {"axis": 1, "microns": 250, "device": 0, "session": 2}

    async def calibrate(request: Request, axis: int, microns: int, device: int):
        if not local(request) or request.headers.get("x-safecell-motion") != "fixed":
            raise HTTPException(403, "Local calibration required")
        row = current("mouse")
        if (not row or not row["input"]["connected"] or not 1 <= device <= 255
                or device != row["input"]["device"] or abs(axis) not in (1, 2)
                or not 1 <= microns <= 1000):
            raise HTTPException(409, "Verify the fixed Raw Input mouse and travel")
        mount.update(axis=axis, microns=microns, device=device, session=mount["session"]+1)
        latest.pop("mouse", None)
        return dict(mount)

    if mouse_only:
        app.post("/api/v1/bench/calibrate")(calibrate)

    def current(name):
        if name in clients and monotonic() - updated.get(name, 0) < (.2 if name == "mouse" else .5):
            return latest.get(name)
        return None

    def snapshot():
        return {k: {"active": bool(current(k)), **v} for k, v in stats.items()}

    def recent_motion():
        row = current("mouse")
        if not row or not row["input"]["connected"]:
            return None
        gap = round(1000 * (monotonic() - updated["mouse"]))
        if gap >= 200:
            return None
        return {"x": row["input"]["x"], "y": row["input"]["y"],
                "seq": row["seq"], "direction": row["motion"], "receive_gap_ms": gap,
                "kinematics": row.get("kinematics", {})}

    @app.get("/api/v1/bench/status")
    async def summary():
        return snapshot()

    @app.get("/api/v1/bench/pair/{name}")
    async def pair(name: str, request: Request):
        # Lets the dashboard and the USB phone page start a channel without the Windows agents.
        if name not in channels or not same_page(request):
            raise HTTPException(403, "Open this from the local SafeCell page")
        return {"channel": name,
                "token": hmac.new(key.encode(), name.encode(), hashlib.sha256).hexdigest()}

    @app.websocket("/api/v1/bench/view")
    async def view(ws: WebSocket):
        if not local(ws):
            return await ws.close(code=1008)
        await ws.accept()
        try:
            while True:
                await ws.send_json({k: current(k) for k in channels})
                try:
                    message = await asyncio.wait_for(ws.receive_text(), .095)
                    if message == "STOP":
                        for stream in list(clients.values()):
                            await stream.close(code=1000)
                except asyncio.TimeoutError:
                    pass
        except (WebSocketDisconnect, OSError, RuntimeError):
            pass

    @app.websocket("/api/v1/bench/input/{name}")
    async def input_stream(ws: WebSocket, name: str):
        if name not in channels or not local(ws):
            return await ws.close(code=1008)
        await ws.accept()
        expected = hmac.new(key.encode(), name.encode(), hashlib.sha256).hexdigest()
        try:
            proof = await asyncio.wait_for(ws.receive_text(), 5)
            if not secrets.compare_digest(proof, expected) or name in clients:
                return await ws.close(code=1008)
            clients[name] = ws
            stats[name] = counters = dict(samples=0, tracked=0, near=0, entry=0, stale=0,
                                         uncertain=0, forward=0, reverse=0, reports=0)
            async with guest(command) as send:
                # Warm up the typed SSH channel before asking for the first pixel.
                await send(Observation(1, 1, 0, 1, 0, [], mode=3, quality=0, mouse=0, photo=-1))
                await ws.send_text("READY")
                start = monotonic()
                tracker = Tracker()
                seq = capture = observed = 0
                stamp = -1
                last_device = last_reports = 0
                if name == "mouse":
                    mount.update(device=0, axis=1, microns=250, session=mount["session"]+1)
                while monotonic() - start < 900:
                    seq += 1
                    before = monotonic()
                    picture = None
                    if name == "mouse":
                        motion = mouse_row(await asyncio.wait_for(ws.receive_json(), 3))
                        if last_device != motion["device"] or motion["reports"] < last_reports or not motion["connected"]:
                            mount.update(device=0, axis=1, microns=250, session=mount["session"]+1)
                        last_device, last_reports = motion["device"], motion["reports"]
                        before = monotonic()
                        ms = max(stamp+1, int((monotonic()-start)*1000))
                        identity = seq
                        hands, quality = [], 0
                    else:
                        data = await asyncio.wait_for(ws.receive_bytes(), 10)
                        if len(data) != 320*240*4 + 8:
                            raise ValueError("Invalid camera packet")
                        identity, ms = struct.unpack_from("<II", data)
                        if not capture < identity <= 2147483647 or not stamp < ms < 2147000000:
                            raise ValueError("Old frame")
                        before = monotonic()
                        hands, quality, picture = await asyncio.to_thread(render, detector, tracker, data, ms)
                        motion = (current("mouse") or {}).get("input")
                    stamp, capture = ms, identity
                    observed = max(observed, ms+round((monotonic()-before)*1000))
                    present = bool(motion and motion["connected"])
                    obs = Observation(2, seq, observed, capture, ms, hands, mode=3, quality=quality,
                                      counts=motion["x"] if present else 0, mouse=int(present), photo=-1)
                    settings = None
                    if name == "mouse":
                        settings = dict(mount)
                        axis = settings["axis"]
                        x, y = motion["x"], motion["y"]
                        along, lateral = (x,y) if abs(axis) == 1 else (y,x)
                        obs.counts = (along if axis > 0 else -along) if present else 0
                        obs.microns = settings["microns"]
                        obs.session = settings["session"]
                        obs.extension = (lateral, int(bool(present and settings["device"])), motion["reports"])
                    row = await send(obs)
                    if settings:
                        if settings != mount or monotonic()-before >= .2:
                            latest.pop(name, None)
                            await ws.send_json({"capture": capture, "vision": row["vision"], "motion": "UNAVAILABLE"})
                            continue
                        row["mount"] = settings
                    if name != "mouse" and monotonic()-before >= .35:
                        row.update(hands=[], vision="VISION STALE", distance=None)
                    label = row["vision"]
                    counters["samples"] += 1
                    counters["tracked"] += bool(row["hands"])
                    counters["near"] += label == "PROXIMITY WARNING"
                    counters["entry"] += label == "ZONE ENTRY"
                    counters["stale"] += label == "VISION STALE"
                    counters["uncertain"] += row["quality"] == "UNCERTAIN"
                    counters["forward"] += row["motion"] == "FORWARD"
                    counters["reverse"] += row["motion"] == "REVERSE"
                    if present:
                        counters["reports"] = motion["reports"]
                    latest[name] = {**row, "image": picture, "input": motion, "stats": counters}
                    updated[name] = before if name == "mouse" else monotonic()
                    await ws.send_json({"capture": capture, "vision": label, "motion": row["motion"]})
        except (asyncio.TimeoutError, KeyError, TypeError, ValueError, RuntimeError, OSError, WebSocketDisconnect, cv2.error):
            pass
        finally:
            if clients.get(name) is ws:
                clients.pop(name)
                latest.pop(name, None)
            try:
                await ws.close()
            except (WebSocketDisconnect, RuntimeError, OSError):
                pass

    return recent_motion
