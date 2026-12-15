"""Two independent observation streams. The only guest traffic is integer metadata."""
import asyncio
from base64 import b64encode
from contextlib import asynccontextmanager
import json
import os
import struct
from time import monotonic

import cv2
from fastapi import WebSocket, WebSocketDisconnect, HTTPException
import numpy as np

from host.vision.detector import Detector, Tracker, demo_frames
from host.vision.observations import Observation, comparison, exercise, DEFAULT_ZONE, LENGTH

WIDTH, HEIGHT = 640, 480
FRAME_BYTES = WIDTH * HEIGHT * 4 + 8
SMALL_FRAME_BYTES = WIDTH * HEIGHT + 8


@asynccontextmanager
async def guest(command, guarded=False):
    process = await asyncio.create_subprocess_exec(
        *command, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, limit=4096)
    try:
        if guarded and await asyncio.wait_for(process.stdout.readline(), 12) != b"READY\n":
            raise ValueError("Guard unavailable")
        async def send(obs):
            process.stdin.write(obs.encode())
            await process.stdin.drain()
            # Opening the pinned SSH channel can take longer than a steady-state reply.
            result = json.loads(await asyncio.wait_for(process.stdout.readline(), 12 if obs.seq == 1 else 2))
            if (result.get("session"), result.get("seq"), result.get("capture")) != (
                    obs.session, obs.seq, obs.capture):
                raise ValueError("Unmatched QNX reply")
            return {**result, "hands": obs.hands, "zone": obs.zone, "photo": obs.photo,
                    "quality": ("UNAVAILABLE", "UNCERTAIN", "VISIBLE")[obs.quality],
                    "captured_ms": obs.captured, "schema_version": 3 if obs.context else 2 if obs.tracked else 1,
                    "processor": "QNX", "origin": ("REPLAY", "CLIP", "CAMERA", "BENCH")[obs.mode]}
        yield send
    finally:
        process.stdin.close()
        try:
            await asyncio.wait_for(process.wait(), 2)
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()


def zone_from(query):
    xs = tuple(int(v) for v in query.get("zone", ",".join(map(str, DEFAULT_ZONE))).split(","))
    if len(xs) != 4 or min(xs) < 0 or min(xs[2:]) < 10 or xs[0]+xs[2] > WIDTH or xs[1]+xs[3] > HEIGHT:
        raise ValueError("Invalid projected zone")
    return xs


async def compare(socket, send):
    # A single finite run in the unprivileged observer process. SC5 uses
    # camera geometry but its inputs here are generated, including the peer.
    for trial in range(6):
        for step in range(20):
            started = monotonic()
            obs = comparison(trial, step)
            row = await send(obs)
            if row["state"] != "ADVISORY" or row["vision_stream"]:
                raise ValueError("Expected observer isolation")
            row.update(origin="REPLAY", step=step, length=20,
                       motion=("UNAVAILABLE","PAUSED","FORWARD","REVERSE")[obs.context[0]])
            await socket.send_json(row)
            await asyncio.sleep(max(0, .1 - (monotonic()-started)))
    await socket.close()


async def replay(socket, send):
    scale = int(socket.query_params.get("scale", "250"))
    session = 1
    while True:
        for step in range(LENGTH):
            started = monotonic()
            obs = exercise(step, session, scale)
            result = await send(obs)
            result.update(step=step, length=LENGTH, action=("NONE", "RESET", "START")[obs.action])
            await socket.send_json(result)
            await asyncio.sleep(max(0, 0.1 - (monotonic() - started)))
        session += 1


def infer(detector, tracker, frame, clip, timestamp):
    hands, quality = detector.detect(frame, tracker, timestamp)
    image = None
    if clip:
        # Only the public fixture is compressed for transport to the page.
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if not ok:
            raise ValueError("Fixture encoding failed")
        image = b64encode(buf).decode("ascii")
    return hands, quality, image


async def visual(socket, send, detector, guarded=False, publish=None, secondary=False,
                 record=None, recent_motion=None, pair=None, peer=None, session=1):
    zone = zone_from(socket.query_params)
    band = int(socket.query_params.get("band", "55"))
    predictive = int(socket.query_params.get("predictive", "0"))
    if not 10 <= band <= 180 or predictive not in (0, 1):
        raise ValueError("Invalid preview settings")
    mode = socket.query_params.get("source")
    if mode not in ("clip", "camera") or (guarded and mode != "camera"):
        raise ValueError("Unsupported source")
    clip = mode == "clip"
    # A validated pixel rectangle is sufficient for an advisory. No physical scale is implied.
    calibrated = int(clip or socket.query_params.get("calibrated", "1") == "1")
    frames = demo_frames() if clip else None
    tracker = Tracker()
    since = monotonic()
    seq = previous = last_observed = 0
    last_capture = -1
    try:
        while True:
            seq += 1
            if clip:
                frame = next(frames, None)
                if frame is None:
                    frames = demo_frames()
                    tracker.previous.clear()
                    frame = next(frames)
                capture = seq
                timestamp = int((monotonic()-since)*1000)
            else:
                data = await asyncio.wait_for(socket.receive_bytes(), timeout=8)
                if len(data) not in (FRAME_BYTES, SMALL_FRAME_BYTES):
                    raise ValueError("Invalid frame size")
                capture, timestamp = struct.unpack_from("<II", data)
                if capture <= previous or timestamp <= last_capture:
                    raise ValueError("Non-increasing capture ID or timestamp")
                divisor = 2 if len(data) == SMALL_FRAME_BYTES else 1
                pixels = np.frombuffer(data, np.uint8, offset=8).reshape(HEIGHT//divisor, WIDTH//divisor, 4)
                frame = cv2.cvtColor(pixels, cv2.COLOR_RGBA2BGR)
                if divisor == 2:
                    frame = cv2.resize(frame, (WIDTH, HEIGHT))
            start = monotonic()
            motion = recent_motion() if recent_motion else None
            hands, quality, image = await asyncio.to_thread(infer, detector, tracker, frame, clip, timestamp)
            elapsed = round((monotonic()-start)*1000)
            last_observed = max(last_observed, timestamp+elapsed)
            last_capture = timestamp
            obs = Observation(session, seq, last_observed, capture, timestamp, hands,
                              mode=1 if clip else 2, quality=quality, calibrated=calibrated,
                              zone=zone, photo=-1, mouse=0, tracked=True,
                              context=pair(start, motion) if pair else None)
            if not clip and (guarded or band != 55):
                if obs.context is None:
                    obs.context = (0, 0, -1, 0, -1)
                feed = motion.get("kinematics", {}).get("feed", 0) if motion else 0
                obs.extension = (band, predictive if guarded else 0, feed)
            result = await send(obs)
            if guarded and result["state"] != "SUPERVISED":
                raise ValueError("QNX supervision unavailable")
            result.update(image=image, skipped=capture-previous-1 if previous else 0)
            if peer:
                peer(result, start)
            if record:
                result["workpiece"] = motion
                record(result)
            if publish:
                publish(frame, result, start)
            if secondary:
                # Pace the advisory camera before requesting its next capture.
                await asyncio.sleep(max(0, .15 - (monotonic()-start)))
            await socket.send_json(result)
            previous = capture
            if clip:
                await asyncio.sleep(max(0, .1-(monotonic()-start)))
    finally:
        if frames is not None:
            frames.close()


def attach(app, command, guard=None, monitor=None):
    detector = Detector()
    from host.api.bench import attach_bench
    recent_motion = attach_bench(app, command, detector, guest, mouse_only=guard is not None)
    if guard:
        # Keep advisory and replay traffic off the guard's model lock. Construct
        # both CPU models before starting any inference workers.
        guard.attach(app, Detector(), monitor, command, detector, recent_motion)
    # OpenCV's thread count is process-wide. Set it once, before any worker
    # starts, leaving CPU capacity for QEMU and the independent controller.
    available = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1
    cv2.setNumThreads(max(1, min(4, available // 2, int(os.getenv("SC_VISION_THREADS", "4")))))
    slots = asyncio.Semaphore(8)
    lessons = None
    lesson_lock = asyncio.Lock()

    @app.get("/api/v1/rehearsal")
    async def rehearsal():
        nonlocal lessons
        async with lesson_lock:
            if lessons is None:
                from host.vision.rehearsal import build
                try:
                    lessons = await build(command)
                except (ValueError, OSError, asyncio.TimeoutError) as exc:
                    raise HTTPException(503,"QNX rehearsal unavailable") from exc
            return lessons

    @app.websocket("/api/v1/workcell/{channel}")
    async def stream(socket: WebSocket, channel: str):
        if (socket.headers.get("origin") != "http://" + socket.headers["host"] or
                channel not in ("replay", "vision", "comparison") or slots.locked()):
            await socket.close(code=1008)
            return
        await socket.accept()
        async with slots:
            try:
                async with guest(command) as send:
                    if channel == "replay":
                        await replay(socket, send)
                    elif channel == "comparison":
                        await compare(socket, send)
                    else:
                        await visual(socket, send, detector)
            except WebSocketDisconnect:
                pass
            except (ValueError, OSError, EOFError, KeyError, asyncio.TimeoutError, cv2.error):
                await socket.close(code=1011, reason="Observation stream unavailable")
