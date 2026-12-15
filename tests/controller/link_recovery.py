"""Exercise a retired QNX source with an open camera socket and a simulated phone."""
import os
from pathlib import Path
import signal
from time import monotonic, sleep
from websockets.exceptions import ConnectionClosed

from tests.controller import supervised as sc
from tests.controller.automatic import simulated_adapter


def guest_pid():
    """Only the disposable, supervised VM started with real calls disabled."""
    kernel = str(Path("build/h4/supervised/output/ifs.bin").resolve()).encode()
    matches = []
    for folder in Path("/proc").iterdir():
        if not folder.name.isdigit():
            continue
        try:
            args = (folder/"cmdline").read_bytes().split(b"\0")
            if (folder.stat().st_uid==os.getuid() and args[0].endswith(b"qemu-system-x86_64")
                    and b"safecell-native" in args and kernel in args
                    and b"SC_PHONE=off" in (folder/"environ").read_bytes().split(b"\0")):
                matches.append(int(folder.name))
        except OSError:
            continue
    if len(matches)!=1:
        raise SystemExit("Start exactly one supervised simulator with SC_PHONE=off")
    return matches[0]


def verify():
    pid = guest_pid()
    first = sc.get()
    assert first["controller"]["origin"]=="SIMULATION" and first["controller"]["state"]=="ARMED"
    session = first["current"]["session"]
    with simulated_adapter():
        camera = sc.Camera()
        try:
            with camera.stream():
                camera.arm()
                assert sc.get()["contact"]=="AUTO_SIM"
                # Stop transmitting new frames but keep the old socket open.
                camera.view = "pause"
                try:
                    os.kill(pid,signal.SIGSTOP)
                    sleep(.85)
                finally:
                    os.kill(pid,signal.SIGCONT)
                sc.wait(lambda r,b:r["session"]>session,timeout=20)
        except ConnectionClosed as e:
            if not e.rcvd or e.rcvd.code!=1012:
                raise
        sc.wait(lambda r,b:r["session"]==session+1 and not r["lost"] and r["b"]=="LOCKED"
                and not r["permit"] and r["sample"] is not None and r["sample"]<r["limit"]
                and b["session"]==session+1 and b["state"]=="ARMED" and not b["logical_output"],timeout=20)
        # New samples may arrive before session.sh finishes its verification.
        # Wait for the same relinking flag used by the browser before reconnecting.
        end=monotonic()+10
        while sc.get()["relinking"] and monotonic()<end:
            sleep(.1)
        final=sc.get()
        assert not final["relinking"] and not final["relink_failed"]
        assert final["controller"]["expiries"]>first["controller"]["expiries"]
        print("PASS  Local expiry, camera release and automatic session replacement with permit zero")
        new_camera = sc.Camera()
        with new_camera.stream():
            row = sc.wait(lambda r,b:r["vision"]=="TRACKED" and r["session"]==session+1,timeout=12)
            assert row["b"]=="LOCKED" and not row["permit"]
            sc.action("RESET",row,camera.owner,403)
            new_camera.arm()
            new_camera.view = "entry"
            lock = sc.stopped("ZONE_ENTRY")
            assert lock["response"]=="CHECK"
            sc.action("CHECK_OK",lock,new_camera.owner)
            sc.wait(lambda r,b:r["response"]=="CLOSED" and not r["permit"] and not b["logical_output"])
        print("PASS  Old owner rejected, explicit Reset and Start restored, new crossing and cancellation")


if __name__=="__main__":
    verify()
