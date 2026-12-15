"""Two simultaneous feeds with actual OpenCV and QNX, without camera access."""
from base64 import b64decode
import json
from time import monotonic, sleep
from urllib.request import Request, urlopen

from websockets.sync.client import connect
from tests.controller.supervised import Camera, HOST, ORIGIN, action, get, stopped, wait


def check_example():
    with connect("ws://"+HOST+"/api/v1/workcell/vision?source=clip", origin=ORIGIN,
                 proxy=None, compression=None) as clip:
        frame = json.loads(clip.recv(timeout=15))
        assert frame["origin"] == "CLIP" and frame["processor"] == "QNX"
        assert frame["state"] == "ADVISORY" and not frame["vision_stream"]
        assert frame["prediction"]["eta_ms"] is None and b64decode(frame["image"]).startswith(b"\xff\xd8")
        assert not get()["primary_camera"] and get()["permit"] == 0
    print("PASS  OpenCV Zoo example is advisory, with no supervisory stream or permit")


def check_mouse(laptop):
    req = Request(ORIGIN+"/api/v1/bench/pair/mouse", headers={"Sec-Fetch-Site": "same-origin"})
    with urlopen(req, timeout=5) as reply:
        token = json.load(reply)["token"]
    with connect("ws://"+HOST+"/api/v1/bench/input/mouse", origin=ORIGIN, proxy=None) as mouse:
        mouse.send(token)
        assert mouse.recv(timeout=14) == "READY"
        for n,(x,expected) in enumerate([(0,"PAUSED"),(19,"FORWARD"),(19,"PAUSED"),(-5,"REVERSE")]):
            mouse.send(json.dumps(dict(device=0, x=x, y=1, reports=n, connected=True)))
            assert json.loads(mouse.recv(timeout=3))["motion"] == expected
        until = monotonic() + 3
        while monotonic() < until:
            motion = (laptop.last or {}).get("workpiece")
            if motion and motion["x"] == -5:
                assert motion["receive_gap_ms"] < 200
                assert laptop.last["context"]["mouse_gap_ms"] == motion["receive_gap_ms"]
                break
            mouse.send(json.dumps(dict(device=0, x=-5, y=1, reports=4, connected=True)))
            mouse.recv(timeout=3)
            sleep(.05)
        else:
            raise AssertionError("Missing read-only QNX mouse context")
        assert get()["permit"] == 1 and get()["primary_camera"] == "laptop"
    print("PASS  QNX processed relative mouse travel alongside two feeds without changing authority")


def preview(view, label=None):
    until = monotonic() + 8
    while monotonic() < until:
        view.send("NEXT")
        item = json.loads(view.recv(timeout=3))
        assert "owner" not in item
        if label is None and not item["online"]:
            return
        frame = item.get("frame")
        if frame and frame["vision"] == label:
            assert "owner" not in frame and b64decode(frame["image"]).startswith(b"\xff\xd8")
            assert frame["processor"] == "QNX" and len(frame["hands"][0]["points"]) == 21
            return frame
    raise AssertionError("No matching USB preview")


def expect_view(camera, label):
    until = monotonic() + 5
    while monotonic() < until:
        if (camera.last or {}).get("context", {}).get("views") == label:
            return
        sleep(.02)
    raise AssertionError((label, (camera.last or {}).get("context")))


def verify():
    initial = get()
    assert initial["profile"] == "SUPERVISED" and not initial["primary_camera"]
    assert not initial["permit"] and initial["controller"]["origin"] == "SIMULATION"
    check_example()
    with connect("ws://" + HOST + "/api/v1/supervised/phone-view", origin=ORIGIN,
                 proxy=None, compression=None) as view:
        preview(view)
        laptop, phone = Camera(), Camera()
        with laptop.stream(), phone.stream(phone=True):
            assert laptop.owner and not phone.owner
            assert preview(view, "HAND TRACKED")["state"] == "ADVISORY"
            expect_view(laptop, "BOTH VIEWS TRACKING")
            laptop.arm()
            check_mouse(laptop)
            phone.view = "entry"
            assert preview(view, "ZONE ENTRY")["state"] == "ADVISORY"
            expect_view(laptop, "CROSS-VIEW DISAGREEMENT")
            assert get()["primary_camera"] == "laptop"
            row = wait(lambda r,b: r["vision"] == "TRACKED" and r["permit"] and b["logical_output"])
            action("RESET", row, phone.owner, 403, True)
            phone.view = "pause"
            sleep(.5)
            preview(view)
            expect_view(laptop, "SECONDARY VIEW LOST")
            assert get()["permit"] == 1
            laptop.view = "entry"
            stopped("ZONE_ENTRY")
            print("PASS  Laptop supervises, USB advisory entry and stale image isolated")
        preview(view)
        wait(lambda r,b: r["vision"] == "WAITING")
        phone, laptop = Camera(), Camera()
        with phone.stream(phone=True), laptop.stream():
            assert phone.owner and not laptop.owner
            assert preview(view, "HAND TRACKED")["state"] == "SUPERVISED"
            phone.arm()
            laptop.view = "entry"
            until = monotonic()+6
            while monotonic() < until and (not laptop.last or laptop.last["vision"] != "ZONE ENTRY"):
                sleep(.05)
            assert laptop.last["vision"] == "ZONE ENTRY" and get()["permit"] == 1
            expect_view(phone, "CROSS-VIEW DISAGREEMENT")
            phone.view = "entry"
            assert preview(view, "ZONE ENTRY")["state"] == "SUPERVISED"
            stopped("ZONE_ENTRY")
            assert get()["incidents"][0]["camera"] == "phone"
            phone.arm()
            phone.done.set()
            stopped("VISION_LOST")
            assert get()["primary_camera"] == "phone" and not laptop.owner
            print("PASS  USB supervises, laptop advisory isolated, no automatic takeover on silence")
        wait(lambda r,b: r["vision"] == "WAITING")
        preview(view)
        print("PASS  Both camera channels released, preview cleared, simulator OFF")


if __name__ == "__main__":
    verify()
