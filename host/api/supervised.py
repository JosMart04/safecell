"""Single camera owner and two generation-bound actions for the simulator only."""
import asyncio
from hmac import compare_digest
from secrets import token_hex

import cv2
from fastapi import HTTPException, Request, WebSocket, WebSocketDisconnect

from host.api.bench import local
from host.api.workcell import guest, visual, zone_from


class Supervised:
    def __init__(self, fusion, operator):
        self.fusion = fusion
        self.operator = operator
        self.owner = None
        self.pending = False

    def attach(self, app, detector, monitor):
        @app.websocket("/api/v1/supervised/camera")
        async def camera(ws: WebSocket):
            if (not local(ws) or self.owner or ws.query_params.get("source") != "camera"
                    or set(ws.query_params) - {"source", "zone"}):
                return await ws.close(code=1008)
            try:
                zone_from(ws.query_params)
            except ValueError:
                return await ws.close(code=1008)
            self.owner = token_hex(24)
            try:
                await ws.accept()
                async with guest(self.fusion, guarded=True) as send:
                    await ws.send_json({"ready": True, "owner": self.owner})
                    await visual(ws, send, detector, guarded=True)
            except (WebSocketDisconnect, ValueError, OSError, EOFError, KeyError, RuntimeError,
                    asyncio.TimeoutError, cv2.error):
                pass
            finally:
                self.owner = None
                try:
                    await ws.close()
                except (RuntimeError, OSError, WebSocketDisconnect):
                    pass

        @app.post("/api/v1/supervised/{action}/{generation}")
        async def operate(request: Request, action: str, generation: int):
            if (not local(request) or not self.owner or
                    not compare_digest(request.headers.get("x-safecell-owner", "").encode(),
                                       self.owner.encode())):
                raise HTTPException(403, "Use the active camera tab")
            expected = {"RESET": "LOCKED", "START": "READY"}.get(action)
            if expected is None:
                raise HTTPException(400, "Unsupported action")
            snapshot = monitor.snapshot()
            row = snapshot["current"]
            controller = snapshot["controller"]
            if (self.pending or not row or not controller or controller["origin"] != "SIMULATION"
                    or row["generation"] != generation or row["b"] != expected
                    or row["vision"] != "TRACKED"):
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
                return {"accepted": action}
            finally:
                self.pending = False
