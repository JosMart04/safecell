"""Two live views, one QNX guard, and one operator for the simulator only."""
import asyncio
from base64 import b64encode
from hmac import compare_digest
from secrets import token_hex
from time import monotonic

import cv2
from fastapi import HTTPException, Request, WebSocket, WebSocketDisconnect

from host.api.bench import local
from host.api.workcell import guest, visual, zone_from


def is_phone(ws):
    # The USB reverse tunnel preserves the phone browser's loopback port.
    # This is a routing label only. Both origins need the same local checks.
    return ws.headers.get("host", "").endswith(":8139")


def thumbnail(frame):
    ok, jpeg = cv2.imencode(".jpg", cv2.resize(frame, (320, 240)),
                            [cv2.IMWRITE_JPEG_QUALITY, 79])
    if not ok:
        raise ValueError("Preview encoding failed")
    return b64encode(jpeg).decode("ascii")


class Supervised:
    def __init__(self, fusion, operator, lab=None, relink=None):
        self.manual_call_id = None
        self.relink = relink
        self.restoring = False
        self.relink_failed = False
        self.sockets = set()
        self.lab = lab
        self.fusion = fusion
        self.operator = operator
        self.owner = None
        self.pending = False
        self.primary = None
        self.connected = set()
        self.phone = None
        self.peer = None
        self.had_peer = False

    def observe_peer(self, row, start):
        # Keep one categorical QNX result. No peer pixels or device timestamps
        # enter the primary stream. A lost hand is not proof of occlusion.
        level = {"HAND TRACKED": 3, "PROXIMITY WARNING": 4, "ZONE ENTRY": 5}.get(row["vision"], 2)
        self.peer = (start, level if row["quality"] == "VISIBLE" else 2)
        self.had_peer = True

    def pair(self, start, motion):
        direction = motion and {"PAUSED": 1, "FORWARD": 2, "REVERSE": 3}.get(motion["direction"])
        mouse = (direction, motion["seq"], motion["receive_gap_ms"]) if direction else (0, 0, -1)
        if not self.peer:
            return (*mouse, int(self.had_peer), -1)
        stamp, level = self.peer
        gap = round(abs(start-stamp)*1000)
        if monotonic()-stamp >= .35:
            return (*mouse, 1, -1)
        return (*mouse, level, gap)

    def publish_phone(self, frame, row, started):
        # Only the latest frame is retained. A slow viewer never delays the guard.
        self.phone = (frame, row, started)

    def recoverable(self, snapshot):
        r = snapshot.get("current") or {}
        b = snapshot.get("controller") or {}
        return bool(self.relink and not (self.lab and self.lab.running)
                    and snapshot.get("profile")=="SUPERVISED" and snapshot.get("connected")
                    and b.get("origin")=="SIMULATION" and b.get("logical_output")==0
                    and r.get("b")=="LOCKED" and r.get("permit")==0
                    and r.get("response") in ("IDLE","CLOSED")
                    and (r.get("lost") or (r.get("reason")=="SESSION" and r.get("sample") is None)))

    async def watch_link(self, monitor):
        # One bounded recovery per outage. A failed attempt requires the operator.
        while True:
            await asyncio.sleep(.5)
            if self.pending or self.relink_failed:
                continue
            snapshot = monitor.snapshot()
            if self.recoverable(snapshot):
                try:
                    await self.restore_link(monitor, snapshot["current"]["generation"])
                except HTTPException as error:
                    print("Simulator recovery paused:", error.detail, flush=True)

    async def restore_link(self, monitor, generation):
        snapshot = monitor.snapshot()
        if self.pending or not self.recoverable(snapshot) or snapshot["current"]["generation"]!=generation:
            raise HTTPException(409, "Wait for a locked simulator with a closed response")
        original = snapshot["current"]
        new_session = int(bool(original["lost"]))
        session = original["session"] + new_session
        self.pending = self.restoring = True
        self.relink_failed = False
        proc = None
        try:
            if not 1 <= session <= 2147483647:
                raise HTTPException(409, "Start a new simulator instance")
            # Release the old camera IPC sessions. The browser retains the local
            # tracks and the two roles. Never accept a sample from the old owner.
            if self.sockets:
                await asyncio.wait_for(asyncio.gather(
                    *(ws.close(code=1012) for ws in tuple(self.sockets)), return_exceptions=True), 3)
            for _ in range(50):
                snapshot = monitor.snapshot()
                r = snapshot.get("current") or {}
                if not self.connected and not self.owner and r.get("vision")=="WAITING":
                    break
                await asyncio.sleep(.1)
            if (not self.recoverable(snapshot) or self.connected or self.owner or r.get("vision")!="WAITING"
                    or r.get("session")!=original["session"] or r.get("lost")!=original["lost"]):
                raise HTTPException(409, "Waiting for previous vision and controller sessions to retire")
            proc = await asyncio.create_subprocess_exec(*self.relink, str(session), str(new_session),
                                                        stdout=asyncio.subprocess.DEVNULL)
            result = await asyncio.wait_for(proc.wait(), 8)
            if not result:
                for _ in range(50):
                    await asyncio.sleep(.1)
                    frame = monitor.snapshot()
                    r, b = frame.get("current") or {}, frame.get("controller") or {}
                    if (frame.get("connected") and r.get("session")==session and r.get("b")=="LOCKED"
                            and r.get("permit")==0 and not r.get("lost") and r.get("sample") is not None
                            and r["sample"] < r["limit"] and b.get("origin")=="SIMULATION"
                            and b.get("session")==session and b.get("state")=="ARMED"
                            and b.get("logical_output")==0):
                        print("Simulator link verified, locked session",session,flush=True)
                        return {"session":session, "permit":0}
            raise HTTPException(409,"No fresh controller acknowledgement. Check session status.")
        except (OSError, asyncio.TimeoutError) as exc:
            self.relink_failed = True
            raise HTTPException(409, "Could not verify controller recovery. Retry from the laptop.") from exc
        except HTTPException:
            self.relink_failed = True
            raise
        finally:
            if proc and proc.returncode is None:
                try:
                    proc.kill()
                except ProcessLookupError:
                    pass
                await proc.wait()
            self.restoring = self.pending = False

    def attach(self, app, detector, monitor, observer, advisory_detector, recent_motion=None):
        if self.lab:
            self.lab.attach(app, self, monitor)

        @app.websocket("/api/v1/supervised/phone-view")
        async def phone_view(ws: WebSocket):
            if not local(ws) or is_phone(ws):
                return await ws.close(code=1008)
            await ws.accept()
            sent = None
            try:
                while True:
                    # The viewer requests the next frame after rendering the last one.
                    if await asyncio.wait_for(ws.receive_text(), 10) != "NEXT":
                        return await ws.close(code=1008)
                    sample = self.phone
                    message = {"primary": self.primary, "online": False}
                    if sample and monotonic() - sample[2] < .35:
                        if sent != sample[2]:
                            image = await asyncio.to_thread(thumbnail, sample[0])
                            if self.phone and monotonic() - sample[2] < .35:
                                message["frame"] = {**sample[1], "image": image}
                                sent = sample[2]
                        message["online"] = bool(self.phone and monotonic() - sample[2] < .35)
                    if not message["online"]:
                        message.pop("frame", None)
                        sent = None
                    await ws.send_json(message)
                    sample = message = None
                    await asyncio.sleep(.07)
            except (asyncio.TimeoutError, WebSocketDisconnect, RuntimeError, OSError, cv2.error):
                pass

        @app.websocket("/api/v1/supervised/camera")
        async def camera(ws: WebSocket):
            channel = "phone" if is_phone(ws) else "laptop"
            role = ws.query_params.get("role", "auto")
            if (not local(ws) or self.restoring or (self.lab and self.lab.running)
                    or channel in self.connected or ws.query_params.get("source") != "camera"
                    or set(ws.query_params) - {"source", "zone", "role", "band", "predictive", "exercise"}
                    or ws.query_params.get("exercise") not in (None,"workcell")
                    or role not in ("auto", "view")):
                return await ws.close(code=1008)
            try:
                zone_from(ws.query_params)
            except ValueError:
                return await ws.close(code=1008)
            guarded = role == "auto" and self.owner is None
            self.connected.add(channel)
            self.sockets.add(ws)
            if guarded:
                self.primary = channel
                self.owner = token_hex(24)
                self.had_peer = self.peer is not None
            try:
                await ws.accept()
                async with guest(self.fusion if guarded else observer, guarded=guarded) as send:
                    await ws.send_json({"ready": True, "owner": self.owner if guarded else "",
                                        "channel": channel, "primary": self.primary})
                    current = monitor.snapshot().get("current") or {}
                    await visual(ws, send, detector if guarded else advisory_detector, guarded=guarded,
                                 session=current.get("session", 1) if guarded else 1,
                                 publish=self.publish_phone if channel == "phone" else None,
                                 secondary=not guarded,
                                 pair=self.pair if guarded else None,
                                 peer=self.observe_peer if not guarded else None,
                                 recent_motion=recent_motion if guarded else None,
                                 record=(lambda row: monitor.observe(channel, {
                                     **row, "workcell":ws.query_params.get("exercise")=="workcell"
                                 })) if guarded else None)
            except (WebSocketDisconnect, ValueError, OSError, EOFError, KeyError, RuntimeError,
                    asyncio.TimeoutError, cv2.error):
                pass
            finally:
                self.connected.discard(channel)
                self.sockets.discard(ws)
                if channel == "phone":
                    self.phone = None
                if guarded:
                    self.owner = self.primary = None
                else:
                    self.peer = None
                try:
                    await ws.close()
                except (RuntimeError, OSError, WebSocketDisconnect):
                    pass

        @app.post("/api/v1/simulator/relink/{generation}")
        async def restore(request: Request, generation: int):
            if not local(request) or is_phone(request) or request.headers.get("x-safecell-relink") != "simulation":
                raise HTTPException(403, "Use the local simulator console")
            return await self.restore_link(monitor, generation)

        @app.post("/api/v1/supervised/{action}/{generation}")
        async def operate(request: Request, action: str, generation: int):
            response = action in ("HELP", "CHECK_OK")
            if response:
                if not local(request) or request.headers.get("x-safecell-response") != "exercise":
                    raise HTTPException(403, "Use this exercise window")
            elif (not local(request) or not self.owner or is_phone(request) != (self.primary == "phone") or
                    not compare_digest(request.headers.get("x-safecell-owner", "").encode(),
                                       self.owner.encode())):
                raise HTTPException(403, "Use the active camera tab")
            expected = {"RESET": "LOCKED", "START": "READY"}.get(action)
            if expected is None and not response:
                raise HTTPException(400, "Unsupported action")
            snapshot = monitor.snapshot()
            row = snapshot["current"]
            controller = snapshot["controller"]
            if (self.pending or not row or not controller or controller["origin"] != "SIMULATION"
                    or row["generation"] != generation or (self.lab and self.lab.running)
                    or (not response and (row["b"] != expected or row["vision"] != "TRACKED"))):
                raise HTTPException(409, "Wait for tracking and check the current decision")
            self.pending = True
            try:
                # Only a fixed action and an integer from current telemetry cross the SSH pipe.
                proc = await asyncio.create_subprocess_exec(
                    *self.operator, action, str(generation), stdout=asyncio.subprocess.DEVNULL)
                try:
                    code = await asyncio.wait_for(proc.wait(), 3)
                except asyncio.TimeoutError:
                    proc.kill()
                    await proc.wait()
                    raise HTTPException(504, "Operator timed out. Inspect QNX before retrying")
                if code:
                    raise HTTPException(409, "QNX refused the action. Check tracking and the permit")
                if (action=="HELP" and not is_phone(request) and row.get("response") in ("IDLE","CLOSED")
                        and request.headers.get("x-safecell-call")=="auto"):
                    for _ in range(20):
                        updated=monitor.snapshot()["current"] or {}
                        if (updated.get("response")=="HELP" and updated["response_id"]>row["id"]):
                            self.manual_call_id=updated["response_id"]
                            break
                        await asyncio.sleep(.05)
                return {"accepted": action}
            finally:
                self.pending = False
