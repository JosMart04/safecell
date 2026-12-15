"""QNX automatic incident test. Real phone adapters must be absent."""
from contextlib import contextmanager
import subprocess
import sys
from time import monotonic, sleep
from urllib.request import Request, urlopen
from unittest.mock import patch

from tests.controller import supervised as sc


def wait_contact(state):
    end = monotonic()+12
    while monotonic()<end:
        frame = sc.get()
        if frame["contact"] == state:
            return frame
        sleep(.1)
    raise AssertionError((state,frame["contact"]))


@contextmanager
def simulated_adapter():
    initial = sc.get()
    assert initial["profile"]=="SUPERVISED" and not initial["primary_camera"]
    assert initial["current"]["response"] in ("IDLE","CLOSED")
    assert initial["contact"]=="DISARMED" and initial["permit"]==0
    proc=subprocess.Popen([sys.executable,"tools/windows/private_call.py","--auto-drill"])
    try:
        token=wait_contact("AUTO_SIM")["contact_challenge"]
        assert token
        yield token
    finally:
        if proc.poll() is None:
            if sc.get()["contact"] in ("AUTO_SIM","SIMULATED"):
                request=Request(sc.API+"/private-test/0/stop", method="POST",
                                headers={"Origin":sc.ORIGIN,"X-SafeCell-Test":token})
                with urlopen(request,timeout=4) as response:
                    assert response.status==200
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.terminate()
                proc.wait(timeout=3)
        wait_contact("DISARMED")


def verify():
    with simulated_adapter() as token:
        # Ordinary scripted clients do not carry the workcell routing label.
        for labelled in (False,True):
            camera=sc.Camera()
            url=sc.STREAM+("&exercise=workcell" if labelled else "")
            assert sc.get()["contact_challenge"]==token and sc.get()["contact"]=="AUTO_SIM"
            with patch.object(sc,"STREAM",url),camera.stream():
                camera.arm()
                camera.view="entry"
                lock=sc.stopped("ZONE_ENTRY")
                assert lock["response"]=="CHECK" and lock["permit"]==0
                if labelled:
                    data=wait_contact("SIMULATED")
                    assert data["current"]["response"]=="CHECK"
                    assert data["incidents"][0]["workcell"] is True
                    assert data["current"]["response_id"]==lock["id"] or data["incidents"][0]["id"]==lock["response_id"]
                    print("PASS  New QNX crossing dispatched in CHECK before timeout, with no prompt")
                    sc.wait(lambda r,b:r["response"]=="NO_REPLY",timeout=14)
                    assert sc.get()["contact"]=="SIMULATED"
                    print("PASS  NO_REPLY retains the same result without a second dispatch")
                else:
                    sleep(.6)
                    assert sc.get()["contact"]=="AUTO_SIM"
                    print("PASS  Unlabelled test crossing cannot initiate an automatic call")
                camera.view="tracked"
                settled=sc.wait(lambda r,b:r["vision"]=="TRACKED")
                sc.action("CHECK_OK",settled,camera.owner)
                sc.wait(lambda r,b:r["response"]=="CLOSED")
                wait_contact("AUTO_SIM")
            sc.wait(lambda r,b:r["vision"]=="WAITING")
    print("PASS  Stop auto calls leaves the exercise locked and the adapter disabled")


if __name__=="__main__":
    verify()
