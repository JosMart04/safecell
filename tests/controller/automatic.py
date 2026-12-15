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
        # Reuse the same camera for consecutive incidents, as in a live exercise.
        for labelled, cases in ((False, ("scripted",)), (True, ("cancel", "accept", "timeout"))):
            camera=sc.Camera()
            url=sc.STREAM+("&exercise=workcell" if labelled else "")
            assert sc.get()["contact_challenge"]==token and sc.get()["contact"]=="AUTO_SIM"
            with patch.object(sc,"STREAM",url),camera.stream():
                sc.wait(lambda r,b:r["vision"]=="TRACKED" and r["vision_capture"]>=5,timeout=12)
                for case in cases:
                    camera.arm()
                    camera.view="entry"
                    lock=sc.stopped("ZONE_ENTRY")
                    assert lock["response"]=="CHECK" and lock["permit"]==0
                    data=sc.get()
                    assert data["incidents"][0]["workcell"] is labelled
                    assert data["incidents"][0]["id"]==lock["response_id"]
                    sleep(.55)
                    assert sc.get()["contact"]=="AUTO_SIM"
                    if case=="cancel":
                        sc.action("CHECK_OK",lock,camera.owner)
                        sc.wait(lambda r,b:r["response"]=="CLOSED")
                        sleep(.45)
                        assert sc.get()["contact"]=="AUTO_SIM"
                        print("PASS  I'm OK closes the check without dispatch")
                    elif case=="timeout":
                        while True:
                            frame=sc.get()
                            row=frame["current"]
                            assert row["ms"]<lock["deadline"]+3500
                            if row["response"]=="NO_REPLY":
                                assert row["ms"]>=lock["deadline"]
                                break
                            assert row["response"]=="CHECK" and frame["contact"]=="AUTO_SIM"
                            sleep(.12)
                        data=wait_contact("SIMULATED")
                        assert data["current"]["response_id"]==lock["response_id"]
                        print("PASS  No dispatch in CHECK, automatic dispatch after QNX NO_REPLY")
                    else:
                        sc.action("HELP",lock,camera.owner)
                        early=sc.wait(lambda r,b:r["response"]=="HELP")
                        assert early["ms"]<lock["deadline"]
                        if case=="accept":
                            data=wait_contact("SIMULATED")
                            assert data["current"]["response_id"]==lock["response_id"]
                            assert data["current"]["ms"]<lock["deadline"]
                            print("PASS  Yes triggers one dispatch before timeout")
                        else:
                            sleep(.65)
                            assert sc.get()["contact"]=="AUTO_SIM"
                            print("PASS  Unlabelled test client cannot initiate an automatic call")
                    camera.view="tracked"
                    settled=sc.wait(lambda r,b:r["vision"]=="TRACKED")
                    if case!="cancel":
                        sc.action("CHECK_OK",settled,camera.owner)
                    sc.wait(lambda r,b:r["response"]=="CLOSED")
                    wait_contact("AUTO_SIM")
            sc.wait(lambda r,b:r["vision"]=="WAITING")
    print("PASS  Stop auto calls leaves the exercise locked and the adapter disabled")


if __name__=="__main__":
    verify()
