"""Run fixed QNX experiments without access to the dashboard UART or VM."""
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import signal
import socket
import subprocess as sp
import sys
from tempfile import TemporaryDirectory
from threading import Event
from time import sleep

from guest import DEST, configuration, snapshot, ssh_options, wait_for_guest
from native import REMOTE, deploy, key_path

sys.path.insert(0, str(Path.cwd()))
from firmware.simulator.bridge import ACTIVE, ARMED, DISABLED, EXPIRED, bridge
from host.api.lab import CASES
from host.vision.observations import Observation
from tests.controller.faults import Guest


def emit(case, verdict, observed):
    print("LAB " + json.dumps(dict(id=case, verdict=verdict, observed=observed)), flush=True)


def require(ok, reason):
    if not ok:
        raise AssertionError(reason)


@contextmanager
def isolated(camera):
    folder = Path("build/h4/supervised").resolve()
    pub = folder / "local/misc_files/ssh_host_ed25519_key.pub"
    with TemporaryDirectory(dir=folder.parent) as temp:
        root = Path(temp)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        pin = root / "known_hosts"
        pin.write_text(f"[127.0.0.1]:{port} " + " ".join(pub.read_text().split()[:2]) + "\n")
        os.environ.update(SC_VM_IMAGE_DIR=str(folder / "output"), SC_VM_KNOWN_HOSTS=str(pin),
                          SC_VM_PORT=str(port), SC_VM_KEY=str(key_path()))
        disk, hosts, key, port = configuration()
        opts = ssh_options(hosts, key)
        ssh = ["ssh", "-T", *opts, "-p", str(port), DEST]
        with snapshot(disk, port, native=True, uart=root/"uart", logs=root) as vm:
            print("Verified guest", wait_for_guest(vm, ssh), flush=True)
            deploy(ssh, ["scp", "-O", *opts, "-P", str(port)])
            with bridge(root/"uart") as board, sp.Popen(
                    [*ssh, f"cd {REMOTE} && sh"], stdin=sp.PIPE, stdout=sp.PIPE, bufsize=0) as proc:
                g = Guest(proc)
                try:
                    g.start(supervised=camera)
                    g.run("on -T sc_heartbeat_t -p 15 ./sc-heartbeat </dev/null >hb.log 2>&1 & echo $!")
                    g.attach(board)
                    if not camera:
                        g.arm(board)
                    yield g, board, vm, ssh
                finally:
                    proc.terminate()


def track(stream, ready, stop, session=1):
    # Keep observing during operator IPC. Only the requested injection should
    # stop acquisition, even when process creation in TCG takes several frames.
    for seq in range(1, 601):
        hand = {"track": 1, "points": [[100,240]]*21}
        obs = Observation(session, seq, seq*50, seq, seq*50, [hand], mode=2, mouse=0,
                          photo=-1, tracked=True, context=(0,0,-1,0,-1))
        row = json.loads(stream.run(obs.encode().decode().strip()))
        require(row["state"] == "SUPERVISED" and row["vision"] == "HAND TRACKED",
                "Synthetic vision was not accepted")
        if seq >= 5:
            ready.set()
        if stop.wait(.05):
            return seq
    raise TimeoutError("No injection requested")


def lose_camera(g, board, ssh, case):
    with sp.Popen([*ssh, f"cd {REMOTE} && on -T sc_guard_t -p 12 ./sc-fusion --guard"],
                  stdin=sp.PIPE, stdout=sp.PIPE, bufsize=0) as proc:
        try:
            require(proc.stdout.readline() == b"READY\n", "Guard did not connect")
            ready, stop = Event(), Event()
            with ThreadPoolExecutor(max_workers=1) as pool:
                producer = pool.submit(track, Guest(proc), ready, stop, g.session)
                try:
                    require(ready.wait(8), "Guard not ready")
                    g.status("RESET", b="READY", vision="TRACKED")
                    g.status("START", b="RUNNING", permit=1)
                    board.wait(state=ACTIVE)
                    g.status(b="RUNNING", vision="TRACKED", permit=1)
                finally:
                    stop.set()
                count = producer.result()
            if case != "camera":
                stream = Guest(proc)
                def submit(x, i, feed):
                    capture = count+i
                    hand = {"track":2, "points":[[x,240]]*21}
                    mouse = (3 if feed == 2 else 1, capture, 10) if feed else (0,0,-1)
                    pair = [hand]
                    if feed:
                        pair.insert(0, {"track":1, "points":[[100,160]]*21})
                    obs = Observation(g.session,capture,capture*50,capture,capture*50,pair,mode=2,
                                      mouse=0,photo=-1,tracked=True,context=(*mouse,0,-1),
                                      extension=(55,1,feed))
                    return json.loads(stream.run(obs.encode().decode().strip()))
                feed = {"reach":1,"reversal":2}.get(case,0)
                for i,x in enumerate((330,350,370,390),1):
                    row = submit(x,i,feed)
                    if i < 4:
                        require(row["pattern"]=="NONE","Premature pattern")
                    sleep(.05)
                if feed:
                    reason = "PAUSED_REACH" if feed == 1 else "REVERSAL_REACH"
                    require(row["pattern"] == reason and row["distance"] == 40, "Projection mismatch")
                    g.status(b="LOCKED",permit=0,first=reason,response="IDLE")
                    board.wait(state=ARMED, alarm=1)
                    return f"{reason} at 40 px · no entry · permit 0 · output OFF · alarm ON"
                require(row["pattern"]=="NONE","Missing feed produced a pattern")
                g.status(b="RUNNING",permit=1)
                submit(440,5,0)
                check = g.status(b="LOCKED",first="ZONE_ENTRY",response="CHECK",permit=0)
                board.wait(state=ARMED)
                if case == "response":
                    sleep(10.25)
                    after = g.status(response="NO_REPLY", permit=0, first="ZONE_ENTRY")
                    require(after["ms"] >= check["deadline"] and after["response_id"]==check["response_id"],
                            "Wrong response window")
                    check = after
                closed = g.status("CHECK_OK "+str(check["generation"]), response="CLOSED", permit=0)
                if case == "response":
                    manual = g.status("HELP "+str(closed["generation"]),response="HELP",permit=0)
                    require(manual["response_id"] > check["response_id"],"Manual incident ID reused")
                    g.status("CHECK_OK "+str(manual["generation"]), response="CLOSED", permit=0)
                return ("QNX deadline → NO_REPLY · acknowledged · still locked" if case=="response" else
                        "Missing feed → no projection lock · observed entry → CHECK · output OFF")
            # Keep the guard connected but silent to rule out a disconnect pulse.
            sleep(.55)
            row = g.status(b="LOCKED", permit=0, first="VISION_LOST", vision="STALE")
            board.wait(state=ARMED)
            require(proc.poll() is None and row["observations"] == count, "Unexpected guard exit")
            return f"{count} synthetic observations → STALE · VISION_LOST · permit 0 · output OFF"
        finally:
            proc.terminate()


def exercise(case, g, b, vm, ssh):
    if case in GUARDED:
        return lose_camera(g, b, ssh, case)
    before = g.status(b="RUNNING", permit=1)
    b.wait(state=ACTIVE)
    if case == "observer":
        g.run("on -T sc_recorder_t -p 10 ./sc-recorder --follow </dev/null >/dev/null 2>&1 & "
              "reader=$!; sleep 0.35; echo $reader")
        start = g.status(permit=1)
        require(start["senders"][5][0] > 0, "Recorder has not read history")
        try:
            require(g.run("kill -STOP $reader && echo stopped || echo failed") == "stopped", "No recorder")
            sleep(.55)
            row = g.status(b="RUNNING", permit=1)
            b.wait(state=ACTIVE)
            require(row["accepted"] > start["accepted"] and row["ticks"] > start["ticks"],
                    "Acquisition or timer stalled")
        finally:
            g.run("kill -CONT $reader; kill -TERM $reader; echo released")
        return f"Recorder suspended · accepted {start['accepted']} → {row['accepted']} · permit 1"
    if case == "policy":
        uart = g.run("on -T sc_netcam_t ./sc-probe serial || echo failed")
        command = g.run("on -T sc_acq_t ./sc-probe denied || echo failed")
        require("EPERM" in uart and "EPERM" in command, "Expected two permission refusals")
        g.status(denied=before["denied"]+1, permit=1)
        return "UART EPERM · command EPERM · supervisor denials +1 · permit 1"
    if case == "pause":
        vm.send_signal(signal.SIGSTOP)
        try:
            b.wait(state=EXPIRED)
        finally:
            vm.send_signal(signal.SIGCONT)
        observed = "Controller EXPIRED while the guest was suspended"
    elif case == "restart":
        boot = b.row["boot"]
        b.command("boot")
        b.wait(boot=boot+1, state=DISABLED)
        observed = f"Boot {boot} → {boot+1} · DISABLED"
    else:
        if case == "serial":
            b.fault = "cut"
        elif case in ("freeze", "repeat"):
            sig = "STOP" if case == "freeze" else "USR1"
            require(g.run(f"kill -{sig} $link && echo sent || echo failed") == "sent", "No link")
        else:
            raise ValueError("Unknown experiment")
        try:
            b.wait(state=EXPIRED)
            sleep(.35)
            row = g.status(a="RUNNING", b="LOCKED", permit=0, first="STALE")
            require(row["heartbeats"] > before["heartbeats"], "Heartbeat stalled")
            observed = "A RUNNING · B STALE · EXPIRED"
            if case == "repeat":
                require(row["rejected"] > before["rejected"], "Duplicate was not rejected")
                observed += f" · {row['rejected']-before['rejected']} rejected"
        finally:
            b.fault = ""
            if case == "freeze":
                g.run("kill -CONT $link; echo resumed")
            if case == "repeat":
                g.run("kill -TERM $link; echo retired")
    g.recover(b)
    return observed + f" · recovered via session {g.session}, Reset, Start"


GUARDED = {"camera", "reach", "reversal", "control", "response"}


def run(selected):
    # Separate the guarded experiment so vision cannot explain any acquisition lock.
    for camera in (False, True):
        keys = [k for k in CASES if selected in ("all", k) and (k in GUARDED) == camera]
        if not keys:
            continue
        emit(keys[0], "BOOTING", "Starting a private QNX snapshot and a fresh simulator")
        with isolated(camera) as runtime:
            for case in keys:
                emit(case, "RUNNING", "Checking the guest and controller")
                try:
                    observed = exercise(case, *runtime)
                except Exception:
                    emit(case, "FAIL", "Expected evidence missing. Inspect the local console.")
                    raise
                emit(case, "PASS", observed)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in (*CASES, "all"):
        sys.exit("Choose one experiment or all")
    run(sys.argv[1])
