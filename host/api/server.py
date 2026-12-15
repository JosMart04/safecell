"""Local instructor console. Only the supervised simulator enables manual actions."""
import asyncio
from contextlib import asynccontextmanager, suppress
from collections import OrderedDict, deque
import csv
from io import StringIO
import json
import os
import re
from secrets import token_hex
import subprocess
from threading import Lock, Thread
from time import monotonic, time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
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
EMPTY_ACK = dict(board_ack=None, board_boot=None, board_epoch=None,
                 board_state=None, board_output=None, board_later=None)


def incident_name(event, recent):
    reason = event["reason"]
    if reason != "STALE":
        return {"PAUSED_REACH": "Hand approaching during a feed pause",
                "REVERSAL_REACH": "Hand approaching during a rapid reversal", "HELP": "Manual request",
                "ZONE_ENTRY": "Zone entry", "VISION_LOST": "Tracking lost",
                "SOURCE_LOST": "Source disconnected"}.get(reason, reason.replace("_", " ").title())
    # A rejection counter alone can also mean a corrupt or delayed sample.
    for r in reversed(recent):
        if event["ms"] - r["ms"] > event["limit"]:
            break
        if (r["event"] == "SAMPLE" and r.get("event_seq", 0) and
                r["event_seq"] == r.get("seq") and r.get("renew") == 0 and r["b"] == "RUNNING"):
            return "Frozen capture"
    if event["sample"] is None or event["sample"] < event["limit"] or event["heartbeat"] is None:
        return "Undetermined"
    return "Missing acquisition" if event["heartbeat"] < event["limit"] else "Total silence"


class Monitor:
    def __init__(self, board=None, supervised=False):
        self.board = board
        self.profile = "SUPERVISED" if supervised else "REFERENCE"
        self.lock = Lock()
        self.run = token_hex(6)
        self.events = deque(maxlen=4096)
        self.timeline = deque(maxlen=10)
        self.incidents = deque(maxlen=8)
        self.updated = None
        self.gaps = 0
        self.frames = OrderedDict()
        self.pending = deque(maxlen=64)
        self.feedback = getattr(board, "feedback", None)

    def frame_slot(self, stream, capture):
        slot = self.frames.setdefault((stream, capture), {})
        if len(self.frames) > 1024:
            self.frames.popitem(last=False)
        return slot

    def observe(self, channel, row):
        # Camera and recorder SSH replies can arrive in either order. A new
        # QNX stream ID prevents capture-number reuse across reconnects.
        with self.lock:
            slot = self.frame_slot(row["vision_stream"], row["capture"])
            slot.update(channel=channel, workcell=row.get("workcell") is True, pattern=row.get("pattern"), predictive=row.get("predictive"),
                        band=row.get("band"), workpiece=row.get("workpiece"), context=row.get("context"), **{k: row[k] for k in (
                "capture", "captured_ms", "vision", "distance", "quality", "zone",
                "hands", "prediction", "skipped")})

    def annotate(self, event, prev):
        row = dict(event, _frame=None, _feedback=None)
        if event.get("vision_stream") and event.get("vision_capture"):
            row["_frame"] = self.frame_slot(event["vision_stream"], event["vision_capture"])
        if self.feedback:
            if (prev and event["event"] == "SAMPLE" and event["accepted"] > prev["accepted"]
                    and event["event_seq"] == event["seq"]):
                self.pending.append(row)
            for waiting in list(self.pending):
                ack = self.feedback(waiting["session"], waiting["seq"])
                if ack or event["ms"] - waiting["ms"] > 1000:
                    waiting["_feedback"] = ack
                    self.pending.remove(waiting)
        return row

    def ingest(self, event):
        with self.lock:
            if "error" in event or "gap" in event:
                self.gaps += event.get("gap", 1)
                for item in self.incidents:
                    if not item["recovered"]:
                        item["gaps"] += event.get("gap", 1)
                self.updated = None
                self.events.clear()
                self.timeline.clear()
                return
            prev = self.events[-1] if self.events else None
            if prev and (event["id"] != prev["id"] + 1 or event["ms"] < prev["ms"]):
                self.gaps += max(1, event["id"] - prev["id"] - 1)
                self.events.clear()
                self.timeline.clear()
                prev = None
            event = self.annotate(event, prev)
            if (not prev or any(prev.get(k) != event.get(k) for k in
                                ("b", "reason", "a", "vision", "response", "rejected", "denied", "malformed", "lost"))
                    or event["event"] in ("START", "RESET", "SESSION", "RELEASE", "ESTOP")):
                self.timeline.appendleft({k: event.get(k) for k in (
                    "id", "ms", "trigger", "event", "a", "b", "reason", "permit", "vision")})
            self.events.append(event)
            self.updated = monotonic()
            ms = event["ms"]
            if prev and prev["b"] != "LOCKED" and event["b"] == "LOCKED":
                self.incidents.appendleft({
                    "id": event["id"], "ms": ms, "first": event["first"],
                    "session": event["session"], "limit": event["limit"], "gaps": self.gaps,
                    "cause": event["event"], "recovered": False, "previous_b": prev["b"],
                    "name": incident_name(event, self.events),
                    "trigger": event.get("trigger", event["event"]),
                    "omitted": 0,
                    "_lock": event,
                    "rows": [r for r in self.events if ms - r["ms"] <= 10000],
                })
            for incident in self.incidents:
                # Both producers may have stopped together but expire a tick apart.
                lock = incident["_lock"]
                if (incident["name"] == "Missing acquisition" and 0 < ms-lock["ms"] <= lock["limit"]
                        and event["session"] == lock["session"] and event["heartbeat"] is not None
                        and event["heartbeat"] >= lock["limit"] and event["sample"] is not None
                        and event["sample"] >= lock["limit"] and event["b"] == "LOCKED"
                        and event["heartbeat"] >= lock["heartbeat"] + ms-lock["ms"]):
                    incident["name"] = "Total silence"
                # A manual restart may take longer than the five-second post-roll.
                manual = (self.profile == "SUPERVISED" and not incident["recovered"]
                          and (event["event"] in ("RESET", "START") or
                               (event["event"] in ("CHECK_OK", "HELP", "NO_REPLY")
                                and event.get("response_id") == lock.get("response_id"))))
                if (manual or ms - incident["ms"] <= 5000) and event["id"] > incident["id"]:
                    if len(incident["rows"]) < 6144:
                        if manual:
                            incident["omitted"] += max(0, event["id"]-incident["rows"][-1]["id"]-1)
                        incident["rows"].append(event)
                    else:
                        incident["gaps"] += 1
                    if event["event"] == "START" and event["b"] == "RUNNING":
                        incident["recovered"] = True

    def summary(self, item):
        frame = item["_lock"]["_frame"] or {}
        return {"run_id": self.run, "version": "0.4.0",
                "origin": "MIXED" if self.profile == "SUPERVISED" or (self.board and not self.feedback) else "SIMULATED",
                "camera": frame.get("channel"), "workcell": frame.get("workcell",False), "decision_source": "QNX",
                "controller_origin": "SIMULATOR" if self.feedback else "SERIAL" if self.board else "NONE",
                "profile": self.profile, **{k: v for k, v in item.items() if k not in ("rows", "_lock")}}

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
            current_frame = (latest.get("_frame") or {}) if latest and latest.get("vision") not in (
                "STALE", "WAITING", "OFF") else {}
            return {"run_id": self.run, "mode": "SIMULATION",
                    "fusion": current_frame.get("context"), "pattern": current_frame.get("pattern"),
                    "timeline": list(self.timeline) if online else [],
                    "origin": "MIXED" if self.profile == "SUPERVISED" or (self.board and not self.feedback) else "SIMULATED",
                    "profile": self.profile,
                    "has_controller": self.board is not None,
                    "controller": self.board.snapshot() if self.board and online else None,
                    "connected": online, "age_ms": int(age * 1000) if age is not None else None,
                    "last_ms": self.events[-1]["ms"] if self.events else None,
                    "current": {k:v for k,v in latest.items() if not k.startswith("_")} if latest else None,
                    "permit": latest["permit"] if online else "UNKNOWN",
                    "chart": chart[::-1], "gaps": self.gaps, "actions": recent,
                    "incidents": [self.summary(i) for i in self.incidents]}

    def detail(self, number):
        with self.lock:
            for item in self.incidents:
                if item["id"] == number:
                    frames, rows = {}, []
                    for original in item["rows"]:
                        row = original.copy()
                        frame = row.pop("_frame")
                        row.update(row.pop("_feedback") or EMPTY_ACK)
                        key = f"{row['vision_stream']}:{row['vision_capture']}" if frame else None
                        if frame:
                            frames[key] = frame.copy()
                        motion = (frame or {}).get("workpiece") or {}
                        context = (frame or {}).get("context") or {}
                        row.update(frame_key=key, camera=frame["channel"] if frame else None,
                                   activity=context.get("activity"), views=context.get("views"),
                                   view_gap_ms=context.get("view_gap_ms"), dwell_ms=context.get("dwell_ms"),
                                   pattern=(frame or {}).get("pattern"), predictive=(frame or {}).get("predictive"),
                                   warning_px=(frame or {}).get("band"), mouse_y=motion.get("y"),
                                   feed_event=motion.get("kinematics",{}).get("event"),
                                   feed_speed=motion.get("kinematics",{}).get("speed"),
                                   mouse_x=motion.get("x"), mouse_direction=motion.get("direction"),
                                   mouse_receive_gap_ms=motion.get("receive_gap_ms"),
                                   trend=frame["prediction"]["trend"] if frame else None,
                                   eta_ms=frame["prediction"]["eta_ms"] if frame else None)
                        rows.append(row)
                    return {**self.summary(item), "observations": frames, "rows": rows}
        raise HTTPException(404, "Capture unavailable or expired")


CALL_FOLDER = Path("build/h4")


def contact_state(frame):
    """Short-lived phone status. No phone number or name crosses this boundary."""
    try:
        data = json.loads((CALL_FOLDER/"private-call.json").read_text())
        now = time()
        elapsed = now - data["time"]
        state = data["state"]
        if frame["run_id"] != data["run"] or not frame["connected"] or elapsed < 0:
            return "DISARMED", None, 0
        if data.get("automatic"):
            token = data["automatic"]
            persistent = data.get("persistent") is True
            remaining = 0 if persistent else data["expires"]-now
            row = frame.get("current") or {}
            matching = (row.get("response") in ("CHECK","HELP","NO_REPLY")
                        and data["incident"] == row.get("response_id"))
            waiting = state in ("AUTO_READY","AUTO_SIM","COOLDOWN","USB_WAIT","WAIT_CLOSED","LINK_WAIT") and not data["incident"]
            if (isinstance(token,str) and re.fullmatch("[0-9a-f]{32}",token) and (persistent or 0<remaining<=3601)
                    and elapsed < (12 if state=="DIALING" else 2)
                    and (waiting or (matching and state in ("DIALING","REQUEST_SENT","SIMULATED","UNAVAILABLE",
                                                           "ALREADY_HANDLED","COOLDOWN","CANCELLED")))):
                return state,token,0 if persistent else max(1,int(remaining+.999))
            return "DISARMED",None,0
        if state in ("PREPARED", "ARMED", "DRILL_READY") and elapsed < 2:
            return state, None, 0
        row = frame.get("current") or {}
        if row.get("response") == "HELP" and data["incident"] == row["response_id"]:
            if state == "CONFIRM":
                challenge = data["challenge"]
                remaining = data["expires"] - now
                if (isinstance(challenge,str) and re.fullmatch("[0-9a-f]{32}",challenge)
                        and 0 < remaining <= 45 and elapsed < 2):
                    return state, challenge, max(1,int(remaining+.999))
                return "EXPIRED", None, 0
            if state in ("REQUEST_SENT","SIMULATED","UNAVAILABLE","CANCELLED","EXPIRED","DIALING") and elapsed < 300:
                return state, None, 0
    except (ValueError, KeyError, TypeError, OSError):
        pass
    return "DISARMED", None, 0


def call_state(frame):
    return contact_state(frame)[0]


def record_choice(frame, incident, challenge, choice):
    """One decision per incident-bound prompt on the local laptop."""
    row = frame.get("current") or {}
    state, active, _ = contact_state(frame)
    if (state != "CONFIRM" or not active or active != challenge or choice not in ("approve", "cancel")
            or frame.get("lab_running") or frame.get("age_ms",9999) >= 600
            or frame.get("profile") != "SUPERVISED" or row.get("response_id") != incident
            or (frame.get("controller") or {}).get("origin") != "SIMULATION"
            or row.get("b") != "LOCKED" or row.get("permit") != 0):
        raise HTTPException(409, "The private call prompt changed or expired")
    # Exclusive creation also rejects a second tab or a delayed double click.
    try:
        with (CALL_FOLDER/("choice-"+active)).open("x",encoding="ascii") as out:
            out.write(choice)
    except FileExistsError as exc:
        raise HTTPException(409, "This choice was already recorded") from exc
    except OSError as exc:
        raise HTTPException(503, "Cannot deliver the choice") from exc
    return {"accepted":True}


def application(monitor, static=True, observer=None, guard=None):
    @asynccontextmanager
    async def lifecycle(app):
        task = asyncio.create_task(guard.watch_link(monitor)) if getattr(guard, "relink", None) else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifecycle)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    def live_frame():
        lab = getattr(guard, "lab", None)
        frame = monitor.snapshot()
        contact,challenge,seconds = contact_state(frame) if guard else ("DISARMED", None, 0)
        return {**frame, "contact": contact, "contact_challenge": challenge, "contact_seconds": seconds,
                "primary_camera": guard.primary if guard else None,
                "manual_call_id": getattr(guard,"manual_call_id",None),
                "relinking": bool(getattr(guard,"restoring",False)),
                "relink_failed": bool(getattr(guard,"relink_failed",False)),
                "lab_running": bool(lab and lab.running)}

    if guard:
        @app.post(API + "/private-test/{incident}/{choice}")
        async def private_choice(incident: int, choice: str, request: Request):
            host = request.headers.get("host","")
            if (host not in ("127.0.0.1:8098","localhost:8098")
                    or request.headers.get("origin") != "http://" + host
                    or not request.headers.get("x-safecell-test")):
                raise HTTPException(403, "Confirm from the local laptop")
            frame = live_frame()
            token = frame["contact_challenge"]
            if (choice=="stop" and incident==0 and token and frame["contact"]!="CONFIRM"
                    and request.headers["x-safecell-test"]==token):
                (CALL_FOLDER/("stop-"+token)).touch()
                return {"accepted":True}
            return record_choice(frame, incident, request.headers["x-safecell-test"], choice)

    @app.get(API + "/status")
    def status():
        return live_frame()

    @app.get(API + "/sources")
    def sources():
        row = monitor.snapshot()["current"]
        return [{"source": kind, "origin": ("SERIAL" if kind == "sample" and monitor.board and not monitor.feedback
                                            else "SIMULATED"), "age_ms": row[kind] if row else None,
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
                await socket.send_json(live_frame())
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
            # SSH termination may split the final JSONL record. The disconnect
            # below invalidates telemetry without publishing a partial decision.
            if not line.endswith(b"\n" if isinstance(line, bytes) else "\n"):
                break
            monitor.ingest(json.loads(line))
    finally:
        monitor.ingest({"error": "DISCONNECTED"})


def launch_phone(run):
    """Opt-in only. WSL interop starts the adapter as the current Windows user."""
    if os.getenv("SC_PHONE")=="off" or not Path("local/phone-device.sha256").is_file():
        return
    try:
        script = subprocess.check_output(["wslpath","-w",str(Path("tools/windows/private_call.py").resolve())],
                                         text=True,timeout=3).strip()
        # No phone, contact or key is sent through the process command line.
        return subprocess.Popen(["python.exe","-B",script,"--service",run],stdin=subprocess.DEVNULL)
    except (OSError,subprocess.SubprocessError):
        print("Private phone unavailable. Check WSL interop or run the Windows adapter manually.",flush=True)


def serve(cmd, observer, board=None, guard=None):
    monitor = Monitor(board, guard is not None)
    port = int(os.getenv("SC_DASHBOARD_PORT", "8088"))
    app = application(monitor, observer=observer, guard=guard)
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True) as client:
        Thread(target=consume, args=(client.stdout, monitor), daemon=True).start()
        phone = launch_phone(monitor.run) if guard and port==8098 else None
        try:
            print(f"SafeCell simulation  http://127.0.0.1:{port}/", flush=True)
            uvicorn.run(app, host="127.0.0.1", port=port, access_log=False, proxy_headers=False,
                        lifespan="on", ws_max_size=1300000, ws_max_queue=1,
                        ws_per_message_deflate=False)
        finally:
            if phone is not None and phone.poll() is None:
                phone.terminate()
            client.terminate()
            try:
                client.wait(timeout=4)
            except subprocess.TimeoutExpired:
                client.kill()
