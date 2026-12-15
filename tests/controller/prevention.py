"""File-fed camera and fixed-mouse exercise through the running supervised guest."""
from concurrent.futures import ThreadPoolExecutor
from threading import Event
from time import sleep, monotonic
from urllib.request import Request, urlopen
import json
import struct

import cv2
from websockets.sync.client import connect

from host.vision.detector import demo_frames
from tests.controller.supervised import Camera, HOST, ORIGIN, STREAM, get, wait, stopped


def feed(ready, stop, start):
    req = Request(ORIGIN+"/api/v1/bench/pair/mouse", headers={"Sec-Fetch-Site":"same-origin"})
    with urlopen(req,timeout=5) as reply:
        token = json.load(reply)["token"]
    with connect("ws://"+HOST+"/api/v1/bench/input/mouse",origin=ORIGIN,proxy=None) as ws:
        ws.send(token)
        assert ws.recv(timeout=14) == "READY"
        count = n = 0
        while not stop.is_set():
            n += 1
            if start.is_set():
                count = max(-240,count-30)
            ws.send(json.dumps(dict(device=2,x=0,y=count,reports=n,connected=True)))
            json.loads(ws.recv(timeout=4))
            if n == 2:
                req = Request(ORIGIN+"/api/v1/bench/calibrate?axis=-2&device=2&microns=250",
                              method="POST", headers={"Origin":ORIGIN,"X-SafeCell-Motion":"fixed"})
                with urlopen(req,timeout=5) as reply:
                    assert json.load(reply)["axis"] == -2
                ready.set()
            stop.wait(.05)


class Approach(Camera):
    def __init__(self):
        super().__init__()
        frame = next(demo_frames())
        self.steps = []
        for dx in range(-150,16,12):
            affine = cv2.getRotationMatrix2D((320,240),0,1)+[[0,0,dx],[0,0,0]]
            image = cv2.resize(cv2.warpAffine(frame,affine,(640,480)),(320,240),interpolation=cv2.INTER_AREA)
            self.steps.append(cv2.cvtColor(image, cv2.COLOR_BGR2RGBA).tobytes())

    def run(self,ws):
        index = 0
        for seq in range(1,600):
            if self.done.wait(.045):
                return
            if self.view == "approach":
                index = min(index+1,len(self.steps)-1)
            ws.send(struct.pack("<II",seq,seq*60)+self.steps[index])
            self.last = json.loads(ws.recv(timeout=6))
            if self.last["pattern"]=="PAUSED_REACH":
                self.hit = self.last
                index = 0
                self.view = "tracked"


def verify():
    info = get()
    assert info["controller"]["origin"] == "SIMULATION" and info["contact"]=="DISARMED"
    assert not info["primary_camera"] and not info["permit"]
    assert not get("/bench/status").get("mouse",{}).get("active")
    ready,stop,start = Event(),Event(),Event()
    camera = Approach()
    with ThreadPoolExecutor(max_workers=2) as pool:
        mouse = pool.submit(feed,ready,stop,start)
        try:
            assert ready.wait(16)
            with connect(STREAM+"&predictive=1&band=42",origin=ORIGIN,proxy=None,compression=None) as ws:
                camera.owner = json.loads(ws.recv(timeout=12))["owner"]
                camera.phone = False
                producer = pool.submit(camera.run,ws)
                try:
                    camera.arm()
                    start.set()
                    deadline = monotonic()+5
                    while monotonic() < deadline:
                        k = ((camera.last or {}).get("workpiece") or {}).get("kinematics",{})
                        if k.get("feed")==1:
                            assert k["fixed"] and k["mm"]==60
                            break
                        sleep(.02)
                    else:
                        raise AssertionError("No paired feed pause")
                    camera.view = "approach"
                    row = stopped("PAUSED_REACH")
                    assert row["a"]=="RUNNING" and row["response"] in ("CLOSED","IDLE")
                    assert camera.hit["distance"]>0 and camera.hit["band"]==42
                    assert get()["controller"]["alarm"] == 1
                    print("PASS  Synthetic -Y mouse → QNX 60 mm pause → OpenCV projected reach → B locked before entry → alarm")
                finally:
                    camera.done.set()
                    producer.result()
        finally:
            stop.set()
            mouse.result()
    wait(lambda r,b:r["vision"]=="WAITING" and r["permit"]==0)


if __name__ == "__main__":
    verify()
