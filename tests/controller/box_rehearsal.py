"""Check the offline lesson, guest results and isolated controller recovery."""
import asyncio
import json
from pathlib import Path
import subprocess as sp
import sys
from time import sleep
from urllib.request import urlopen

from host.vision.rehearsal import build

sys.path.insert(0, str(Path("tools/qnx").resolve()))
from fault_lab import ARMED, REMOTE, isolated, lose_camera


def scenes():
    host = asyncio.run(build(["build/host/sc-fusion"]))
    with urlopen("http://127.0.0.1:8098/api/v1/rehearsal", timeout=65) as res:
        qnx = json.load(res)
    assert qnx == json.loads(json.dumps(host)) == json.loads(Path("web/dist/lesson-host.json").read_text())
    stops = dict(control=[], pause=[(4000,"PAUSED_REACH",65)],
                 reverse=[(3300,"REVERSAL_REACH",72)], entry=[(4400,"ZONE_ENTRY",0)])
    for name,rows in qnx["scenes"].items():
        assert len(rows)==137 and rows[20]["permit"]==1
        assert [(r["ms"],r["first"],r["distance"]) for r in rows[21:] if not r["permit"]
                and rows[r["ms"]//50-1]["permit"]] == stops[name]
        if name != "entry":
            assert all(r["distance"]>0 for r in rows)
        if stops[name]:
            assert all(r["b"]=="LOCKED" and not r["permit"] and r["a"]=="RUNNING"
                       for r in rows if r["ms"]>=stops[name][0][0])
    print("PASS  548 frames · QNX, host and fallback", flush=True)


def recovery():
    with isolated(True) as (g, board, _, ssh):
        g.run("on -T sc_statusfs_t -p 10 ./sc-statusfs </dev/null >status.log 2>&1 & echo $!")
        sleep(.5)
        g.run("kill -TERM $link; echo stopped")
        sleep(.5)
        g.status(permit=0, lost=1, b="LOCKED")
        result = sp.run([*ssh, f"cd {REMOTE} && sh session.sh relink 2 1"], capture_output=True, timeout=10)
        assert not result.returncode, (result.stdout, result.stderr)
        g.session = 2
        board.wait(state=ARMED, session=2)
        g.status(session=2, lost=0, permit=0, b="LOCKED")
        rejected = g.run("on -T sc_operator_t ./sc-ctl START 2>&1")
        assert "Resource temporarily unavailable" in rejected, rejected
        g.status(permit=0, b="LOCKED")
        print("PASS  New session, no automatic reset or start", flush=True)
        print("PASS ", lose_camera(g,board,ssh,"reach"), flush=True)
        sleep(.4)
        print("PASS ", lose_camera(g,board,ssh,"reversal"), flush=True)


if __name__ == "__main__":
    scenes()
    recovery()
