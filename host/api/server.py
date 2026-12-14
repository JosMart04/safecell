"""Local instructor console. Only the supervised simulator enables manual actions."""
import asyncio
from collections import deque
import csv
from io import StringIO
import json
import os
from secrets import token_hex
import subprocess
from threading import Lock, Thread
from time import monotonic

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware
import uvicorn

API = "/api/v1"
SCENARIOS = [
    {"name": "Frozen capture", "detail": "The acquisition process repeats a capture while heartbeats continue."},
    {"name": "Total silence", "detail": "Both sources stop. The monotonic timer continues to run."},
]
TIMEOUT = 1.0


class Monitor:
    def __init__(self, board=None, supervised=False):
        self.board = board
        self.profile = "SUPERVISED" if supervised else "REFERENCE"
        self.lock = Lock()
        self.run = token_hex(6)
        self.events = deque(maxlen=4096)
        self.incidents = deque(maxlen=8)
        self.updated = None
        self.gaps = 0

    def ingest(self, event):
        with self.lock:
            if "error" in event or "gap" in event:
                self.gaps += event.get("gap", 0)
                self.updated = None
                self.events.clear()
                return
            prev = self.events[-1] if self.events else None
            if prev and (event["id"] != prev["id"] + 1 or event["ms"] < prev["ms"]):
                self.gaps += max(1, event["id"] - prev["id"] - 1)
                self.events.clear()
                prev = None
            self.events.append(event)
            self.updated = monotonic()
            ms = event["ms"]
            if prev and prev["b"] != "LOCKED" and event["b"] == "LOCKED":
                # A can expire a pulse later during silence. Identify the
                # repeated input from actual rejected samples before B locks.
                repeated = any(r["rejected"] < event["rejected"] and ms-r["ms"] < 300
                               for r in reversed(self.events))
                self.incidents.appendleft({
                    "id": event["id"], "ms": ms, "first": event["first"],
                    "session": event["session"], "limit": event["limit"], "gaps": self.gaps,
                    "cause": event["event"], "recovered": False,
                    "name": ("Frozen capture" if repeated else "Total silence")
                    if event["reason"] == "STALE" else
                    {"ZONE_ENTRY": "Zone entry", "VISION_LOST": "Tracking lost"}.get(
                        event["reason"], event["reason"]),
                    "rows": [r for r in self.events if ms - r["ms"] <= 10000],
                })
            for incident in self.incidents:
                # A manual restart may take longer than the five-second post-roll.
                manual = (self.profile == "SUPERVISED" and not incident["recovered"]
                          and event["event"] in ("RESET", "START"))
                if (manual or ms - incident["ms"] <= 5000) and event["id"] > incident["id"]:
                    if len(incident["rows"]) < 6144:
                        incident["rows"].append(event)
                    else:
                        incident["gaps"] += 1
                    if event["event"] == "START" and event["b"] == "RUNNING":
                        incident["recovered"] = True

    def summary(self, item):
        return {"run_id": self.run, "version": "0.4.0", "origin": "SIMULATED",
                "profile": self.profile, **{k: v for k, v in item.items() if k != "rows"}}

    def snapshot(self):
        with self.lock:
            age = monotonic() - self.updated if self.updated is not None else None
            online = bool(self.events and age is not None and age < TIMEOUT)
            latest = self.events[-1] if online else None
            chart = []
            recent = []
            if latest:
                for row in reversed(self.events):
                    if latest["ms"] - row["ms"] > 8000:
                        break
                    if not chart or chart[-1][0] - row["ms"] >= 40:
                        chart.append([row["ms"], row["sample"], row["heartbeat"]])
                    if len(recent) < 6 and row["event"] in ("START", "RESET", "SESSION", "RELEASE", "ESTOP"):
                        recent.append([row["ms"], row["event"], row["b"]])
            return {"run_id": self.run, "mode": "SIMULATION", "origin": "SIMULATED",
                    "profile": self.profile,
                    "has_controller": self.board is not None,
                    "controller": self.board.snapshot() if self.board and online else None,
                    "connected": online, "age_ms": int(age * 1000) if age is not None else None,
                    "last_ms": self.events[-1]["ms"] if self.events else None,
                    "current": latest, "permit": latest["permit"] if online else "UNKNOWN",
                    "chart": chart[::-1], "gaps": self.gaps, "actions": recent,
                    "incidents": [self.summary(i) for i in self.incidents]}

    def detail(self, number):
        with self.lock:
            for item in self.incidents:
                if item["id"] == number:
                    return {**self.summary(item), "rows": list(item["rows"])}
        raise HTTPException(404, "Capture unavailable or expired")


def application(monitor, static=True, observer=None, guard=None):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.get(API + "/status")
    def status():
        return {**monitor.snapshot(), "primary_camera": guard.primary if guard else None}

    @app.get(API + "/sources")
    def sources():
        row = monitor.snapshot()["current"]
        return [{"source": kind, "origin": "SIMULATED", "age_ms": row[kind] if row else None,
                 "state": "UNKNOWN" if not row or row[kind] is None else
                          "STALE" if row[kind] >= row["limit"] else "FRESH"}
                for kind in ("sample", "heartbeat")]

    @app.get(API + "/scenarios")
    def scenarios():
        if guard:
            return [
                {"name": "Zone entry", "detail": "A tracked hand enters the red zone."},
                {"name": "Tracking lost", "detail": "The last usable vision observation expires."},
            ]
        return SCENARIOS

    @app.get(API + "/incidents")
    def incidents():
        return monitor.snapshot()["incidents"]

    @app.get(API + "/incidents/{number}")
    def detail(number: int):
        return monitor.detail(number)

    @app.get(API + "/incidents/{number}/export")
    def export(number: int, format: str = "jsonl"):
        item = monitor.detail(number)
        rows = item.pop("rows")
        result = StringIO()
        if format == "csv":
            writer = csv.DictWriter(result, fieldnames=["run_id", "origin", *rows[0]])
            writer.writeheader()
            for row in rows:
                writer.writerow({"run_id": item["run_id"], "origin": item["origin"], **row})
            mime = "text/csv"
        elif format == "jsonl":
            result.write(json.dumps({"incident": item}) + "\n")
            for row in rows:
                result.write(json.dumps(row) + "\n")
            mime = "application/x-ndjson"
        else:
            raise HTTPException(400, "Choose jsonl or csv")
        return Response(result.getvalue(), media_type=mime,
                        headers={"Content-Disposition": f'attachment; filename="incident-{number}.{format}"'})

    @app.websocket(API + "/telemetry")
    async def telemetry(socket: WebSocket):
        if socket.headers.get("origin") not in (None, "http://" + socket.headers["host"]):
            await socket.close(code=1008)
            return
        await socket.accept()
        try:
            while True:
                await socket.send_json({**monitor.snapshot(), "primary_camera": guard.primary if guard else None})
                await asyncio.sleep(0.2)
        except (WebSocketDisconnect, OSError):
            pass

    if observer:
        from host.api.workcell import attach
        attach(app, observer, guard, monitor)
    if static:
        app.mount("/", StaticFiles(directory="web/dist", html=True), name="dashboard")
    return app


def consume(stream, monitor):
    try:
        for line in stream:
            monitor.ingest(json.loads(line))
    finally:
        monitor.ingest({"error": "DISCONNECTED"})


def serve(cmd, observer, board=None, guard=None):
    monitor = Monitor(board, guard is not None)
    port = int(os.getenv("SC_DASHBOARD_PORT", "8088"))
    app = application(monitor, observer=observer, guard=guard)
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True) as client:
        Thread(target=consume, args=(client.stdout, monitor), daemon=True).start()
        try:
            print(f"SafeCell simulation  http://127.0.0.1:{port}/", flush=True)
            uvicorn.run(app, host="127.0.0.1", port=port, access_log=False, proxy_headers=False,
                        lifespan="off", ws_max_size=1300000, ws_max_queue=1,
                        ws_per_message_deflate=False)
        finally:
            client.terminate()
            try:
                client.wait(timeout=4)
            except subprocess.TimeoutExpired:
                client.kill()
