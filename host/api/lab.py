"""Fixed simulator experiments. No device, shell command or path in the request."""
import asyncio
import json
import os
import signal
import sys

from fastapi import HTTPException, Request
from host.api.bench import local

CASES = {
    "freeze": ("Freeze acquisition", "Heartbeat A runs while stale data locks B."),
    "camera": ("Lose camera", "Tracking expires and the simulated output turns off."),
    "reach": ("Feed pause and reach", "A projected hand path plus paused feed can lock B before entry."),
    "reversal": ("Rapid reversal", "A projected reach during reversing motion interrupts the simulator."),
    "control": ("Missing feed", "Unpaired motion cannot produce an early stop. Entry still locks B."),
    "response": ("Unanswered check", "The QNX deadline expires without a browser. No phone is contacted."),
    "repeat": ("Repeat capture", "Duplicates are rejected and never renew a permit."),
    "serial": ("Drop serial link", "The controller lease expires without new grants."),
    "restart": ("Restart controller", "The boot ID changes and QNX loses the producer."),
    "pause": ("Pause virtual machine", "The simulator expires while its QNX guest is paused."),
    "observer": ("Freeze observer", "The recorder stalls while acquisition keeps advancing."),
    "policy": ("Run security test", "QNX denies UART access and an unauthorized command."),
}


class FaultLab:
    def __init__(self):
        self.running = None
        self.results = {}
        self.task = None

    def attach(self, app, guard, monitor):
        @app.get("/api/v1/lab")
        async def status():
            return {"running": self.running, "cases": [
                dict(id=k, title=t, expected=e, **self.results.get(k, {"verdict": "NOT RUN"}))
                for k, (t,e) in CASES.items()]}

        @app.post("/api/v1/lab/{case}", status_code=202)
        async def launch(case: str, request: Request):
            if (not local(request) or request.headers["host"].endswith(":8139")
                    or request.headers.get("x-safecell-lab") != "simulation"):
                raise HTTPException(403, "Use the local simulator dashboard")
            if case not in CASES and case != "all":
                raise HTTPException(404, "Unknown experiment")
            frame = monitor.snapshot()
            board = frame["controller"] or {}
            if (self.running or guard.connected or guard.pending or frame["permit"] != 0
                    or board.get("origin") != "SIMULATION" or board.get("logical_output") != 0
                    or (frame["current"] or {}).get("b") != "LOCKED"):
                raise HTTPException(409, "Wait for a locked idle simulator and stop both camera streams")
            self.running = case
            self.task = asyncio.create_task(self.run(case))
            return {"accepted": case}

    async def run(self, case):
        keys = list(CASES) if case == "all" else [case]
        for key in keys:
            self.results[key] = {"verdict": "QUEUED"}
        proc = None
        try:
            proc = await asyncio.create_subprocess_exec(
                sys.executable, "-u", "tools/qnx/fault_lab.py", case,
                stdout=asyncio.subprocess.PIPE, start_new_session=True)
            async with asyncio.timeout(420 if case == "all" else 210):
                async for line in proc.stdout:
                    if line.startswith(b"LAB "):
                        event = json.loads(line[4:])
                        name = event.pop("id")
                        if name in keys:
                            self.results[name] = event
                await proc.wait()
        except (OSError, ValueError, TimeoutError):
            pass
        finally:
            if proc and proc.returncode is None:
                # A private session contains only this runner and its disposable children.
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                await proc.wait()
            for key in keys:
                if self.results[key]["verdict"] not in ("PASS", "FAIL"):
                    self.results[key] = dict(verdict="BLOCKED", observed="No complete evidence. Check the local runner log.")
            self.running = None
