"""Two simultaneous feeds with actual OpenCV and QNX, without camera access."""
from base64 import b64decode
import json
from time import monotonic, sleep

from websockets.sync.client import connect
from tests.controller.supervised import Camera, HOST, ORIGIN, action, get, stopped, wait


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


def verify():
    initial = get()
    assert initial["profile"] == "SUPERVISED" and not initial["primary_camera"]
    assert not initial["permit"] and initial["controller"]["origin"] == "SIMULATION"
    with connect("ws://" + HOST + "/api/v1/supervised/phone-view", origin=ORIGIN,
                 proxy=None, compression=None) as view:
        preview(view)
        laptop, phone = Camera(), Camera()
        with laptop.stream(), phone.stream(phone=True):
            assert laptop.owner and not phone.owner
            assert preview(view, "HAND TRACKED")["state"] == "ADVISORY"
            laptop.arm()
            phone.view = "entry"
            assert preview(view, "ZONE ENTRY")["state"] == "ADVISORY"
            assert get()["primary_camera"] == "laptop"
            row = wait(lambda r,b: r["vision"] == "TRACKED" and r["permit"] and b["logical_output"])
            action("RESET", row, phone.owner, 403, True)
            phone.view = "pause"
            sleep(.5)
            preview(view)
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
            phone.view = "entry"
            assert preview(view, "ZONE ENTRY")["state"] == "SUPERVISED"
            stopped("ZONE_ENTRY")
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
