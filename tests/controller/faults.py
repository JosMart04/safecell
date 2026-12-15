"""Run against a private snapshot. All signals target processes created by this test."""
import json
from pathlib import Path
import select
import signal
import subprocess as sp
from time import sleep

from firmware.simulator.bridge import ACTIVE, ARMED, DISABLED, EXPIRED, STOPPED, bridge
from host.health.power import Action, classify

REPORT = Path("build/h4/results.json")


class Guest:
    def __init__(self, proc):
        self.proc = proc

    def run(self, command):
        self.proc.stdin.write((command + "\n").encode())
        self.proc.stdin.flush()
        if not select.select([self.proc.stdout], [], [], 8)[0]:
            raise TimeoutError(command)
        result = self.proc.stdout.readline().decode().strip()
        if not result:
            raise RuntimeError("Guest command failed: " + command)
        return result

    def status(self, command="status", **expected):
        row = json.loads(self.run("on -T sc_operator_t ./sc-ctl " + command))
        if any(row[k] != v for k, v in expected.items()):
            raise AssertionError(f"{command} expected {expected}, got {row}")
        return row

    def start(self, supervised=False):
        self.session = 1
        guard = " --supervised" if supervised else ""
        self.run(f"on -T sc_supervisor_t -p 20 ./sc-supervisor -S 300{guard} </dev/null >supervisor.log 2>&1 & "
                 "supervisor=$!; sleep 0.5; grep 'sc_supervisor_t -> sc_supervisor_t__run' supervisor.log")
        self.status(permit=0, reason="BOOT")

    def attach(self, board):
        self.run(f"on -T sc_link_t -p 15 ./sc-link {self.session} </dev/null >link.log 2>&1 & link=$!; echo $link")
        try:
            board.wait(state=ARMED, session=self.session)
        except AssertionError:
            print(self.run("cat link.log; echo end"), flush=True)
            raise

    def arm(self, board):
        self.status("START", permit=0)
        self.status("RESET", b="READY", permit=0)
        board.wait(state=ARMED)
        self.status("START", b="RUNNING", permit=1)
        board.wait(state=ACTIVE)
        sleep(.12)
        board.wait(state=ACTIVE)
        self.status(permit=1)

    def recover(self, board):
        sleep(.25)
        self.status(permit=0, lost=1)
        self.session += 1
        self.status("SESSION " + str(self.session), permit=0)
        self.attach(board)
        self.arm(board)


def exercise(g, b, vm):
    rows = []

    def passed(case, condition):
        rows.append(dict(id=case, check=condition, verdict="PASS"))
        print(f"PASS  {case}  {condition}", flush=True)

    print(g.run("./sc-board-test"))
    g.start()
    g.run("on -T sc_heartbeat_t -p 15 ./sc-heartbeat </dev/null >hb.log 2>&1 & echo $!")
    g.attach(b)
    g.arm(b)
    b.command("photo")
    b.wait(photo=1)
    sample = b.row["seq"]
    sleep(.16)
    assert b.row["ack"] > sample
    passed("T1", "Correlated permits, optical input and logical output")
    g.status("ESTOP", permit=0)
    b.wait(state=ARMED)
    g.status("RELEASE", permit=0)
    g.arm(b)
    passed("T2", "Stop, revoke, release, reset and separate start")

    for failure, case in (("mute", "T3"), ("cut", "T4")):
        b.fault = failure
        b.wait(state=EXPIRED)
        if failure == "cut":
            sleep(.35)
            g.status(permit=0, first="STALE")
        b.fault = ""
        g.recover(b)
        passed(case, "Return path loss" if failure == "mute" else "Bridge loss and manual recovery")

    g.run("kill -STOP $link; echo stopped")
    b.wait(state=EXPIRED)
    sleep(.35)
    g.status(permit=0, first="STALE")
    g.run("kill -CONT $link; echo resumed")
    g.recover(b)
    passed("T6", "Frozen adapter and delayed UART traffic")

    for command, case in (("boot", "T7"), ("long", "T9")):
        boot = b.row["boot"]
        b.command(command)
        b.wait(boot=boot+1, state=DISABLED)
        g.recover(b)
        passed(case, "Controller reboot" if command == "boot" else "Simulated watchdog reset")

    b.command("short")
    b.wait(state=EXPIRED)
    g.recover(b)
    passed("T8", "Short firmware stall and manual recovery")

    b.fault = "bad-samples"
    sleep(1)
    assert b.dropped > 0
    g.status(permit=1)
    rejects = b.row["rejected"]
    b.fault = "bad-replies"
    b.wait(state=EXPIRED)
    assert b.row["rejected"] > rejects
    b.fault = ""
    g.recover(b)
    passed("T10", "Corrupt samples and rejected corrupt permits")

    b.command("stop")
    b.wait(state=STOPPED)
    b.command("release")
    b.wait(stop=0, state=STOPPED)
    g.recover(b)
    passed("LOCAL", "Local stop remains latched after release")

    # The harness plays the authorized operator for synthetic power events.
    for level, expected in [(21, Action.NORMAL), (20, Action.WARN),
                            (10, Action.TRIP), (5, Action.CRITICAL)]:
        action = classify(level, False)
        assert action == expected
        if action in (Action.TRIP, Action.CRITICAL):
            g.status("ESTOP", permit=0)
            b.wait(state=ARMED)
        else:
            g.status(permit=1)
    assert classify(5, True) == Action.NORMAL
    g.status(permit=0)
    g.status("RELEASE", permit=0)
    g.arm(b)
    passed("F09", "Synthetic low battery, escalation and explicit recovery")
    if classify(80, True, suspending=True) == Action.RETIRE:
        g.run("kill -TERM $link; echo retired")
    b.wait(state=EXPIRED)
    g.recover(b)
    passed("F10", "Simulated suspend retires the old acquisition session")

    vm.send_signal(signal.SIGSTOP)
    try:
        b.wait(state=EXPIRED)
    finally:
        vm.send_signal(signal.SIGCONT)
    g.recover(b)
    passed("F11", "VM paused while the independent controller clock continues")

    g.run("kill -KILL $supervisor; echo terminated")
    b.wait(state=EXPIRED)
    sleep(.3)
    g.start()
    # Start a fresh pair of simulated endpoints after loss of the authority.
    g.run("on -T sc_heartbeat_t -p 15 ./sc-heartbeat </dev/null >hb.log 2>&1 & echo $!")
    b.command("boot")
    b.wait(state=DISABLED)
    g.attach(b)
    g.arm(b)
    passed("T5", "Supervisor termination, lease expiry and cold restart")

    first = b.row["ack"]
    b.monitor = True
    sleep(60)
    assert not b.missed and b.row["ack"] > first, (b.row, g.status())
    g.status(permit=1)
    passed("T11", "One minute of uninterrupted simulated grants")
    return rows


def verify(ssh, vm, uart):
    with bridge(uart) as b, sp.Popen([*ssh, "cd /tmp/safecell && sh"],
                                     stdin=sp.PIPE, stdout=sp.PIPE, bufsize=0) as proc:
        try:
            rows = exercise(Guest(proc), b, vm)
            out = REPORT.with_suffix(".tmp")
            out.write_text(json.dumps({"origin": "SIMULATION", "cases": rows}))
            out.replace(REPORT)
        finally:
            proc.terminate()
