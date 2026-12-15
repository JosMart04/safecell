"""Short, explicit Windows tests. Only frame counters and classifications reach stdout."""
import argparse
import hashlib
import hmac
import json
from pathlib import Path
import queue
import struct
import subprocess as sp
import sys
from threading import Thread
from time import monotonic, sleep

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "build/h4/winlib"))
from websockets.sync.client import connect
from websockets.exceptions import ConnectionClosed

URL = "127.0.0.1:8098"
PORT = "tcp:8139"


def token(name):
    secret = (ROOT / "build/h4/bench.key").read_bytes()
    return hmac.new(secret, name.encode(), hashlib.sha256).hexdigest()


def adb(*args):
    result = sp.run(["adb", "-d", *args], stdout=sp.PIPE, stderr=sp.PIPE, timeout=15)
    if result.returncode:
        raise RuntimeError("Check the authorized USB device and cable")
    return result.stdout.decode(errors="replace")


def phone(seconds):
    if adb("get-state").strip() != "device":
        raise RuntimeError("USB device unavailable")
    if PORT in adb("reverse", "--list").split():
        raise RuntimeError("Device port already in use")
    adb("reverse", "--no-rebind", PORT, "tcp:8098")
    try:
        address = "http://127.0.0.1:8139/usb.html#" + token("phone")
        launch = adb("shell", "am", "start", "-W", "-a", "android.intent.action.VIEW",
                     "-d", address, "-p", "com.android.chrome")
        if "Status: ok" not in launch:
            raise RuntimeError("Unable to launch the Android browser")
        print("USB paired. Allow camera on the phone. The page will stop after five minutes.", flush=True)
        sleep(seconds)
    finally:
        try:
            adb("reverse", "--remove", PORT)
        except RuntimeError:
            print("USB device disconnected")


def read(stream, name, frames):
    index = 0
    while True:
        data = stream.read(320*240*4) if name == "acer" else stream.readline()
        if not data or (name == "acer" and len(data) != 320*240*4):
            return
        index += 1
        if frames.full():
            try:
                frames.get_nowait()
            except queue.Empty:
                pass
        frames.put((index, monotonic(), data))


def test(args):
    name = args.source
    if name == "phone":
        return phone(args.seconds)
    if name == "mouse":
        command = [sys.executable, "-u", str(ROOT / "host/motion/raw_input.py"),
                   "--seconds", str(args.seconds), "--device", str(args.device)]
    else:
        command = ["ffmpeg", "-nostdin", "-loglevel", "error", "-f", "dshow",
                   "-pixel_format", "yuyv422", "-video_size", "640x480", "-framerate", "30",
                   "-i", "video=" + args.camera, "-an", "-t", str(args.seconds),
                   "-vf", "fps=15,scale=320:240", "-pix_fmt", "rgba", "-f", "rawvideo", "pipe:1"]
    with connect(f"ws://{URL}/api/v1/bench/input/{name}", origin="http://"+URL,
                 proxy=None, compression=None, close_timeout=1) as ws:
        ws.send(token(name))
        if ws.recv(timeout=18) != "READY":
            raise RuntimeError("QNX not ready")
        frames = queue.Queue(maxsize=1)
        with sp.Popen(command, stdout=sp.PIPE, creationflags=sp.CREATE_NO_WINDOW) as child:
            try:
                Thread(target=read, args=(child.stdout, name, frames), daemon=True).start()
                start = monotonic()
                selected = args.device
                sent = 0
                while monotonic()-start < args.seconds:
                    try:
                        index, at, data = frames.get(timeout=2)
                    except queue.Empty:
                        if child.poll() is not None or monotonic()-start > 8:
                            break
                        continue
                    if monotonic()-at >= (.15 if name == 'mouse' else .35):
                        continue
                    if name == "mouse":
                        devices = json.loads(data)
                        if not devices:
                            raise RuntimeError("No relative mouse connected")
                        if not selected:
                            selected = next((r["id"] for r in devices if r["reports"]), 0)
                            if selected:
                                print(f"Locked to mouse {selected} for this test", flush=True)
                        row = next((r for r in devices if r["id"] == selected), None)
                        if selected and row is None:
                            raise RuntimeError("Selected mouse is missing. Reconnect and recalibrate.")
                        if row is None:
                            # Keep the channel alive while waiting for deliberate movement.
                            row = dict(id=0, x=0, y=0, reports=0, connected=False)
                        packet = json.dumps({"device": row.pop("id"), **row})
                    else:
                        packet = struct.pack("<II", index, max(0, round((at-start)*1000))) + data
                    ws.send(packet)
                    response = json.loads(ws.recv(timeout=4))
                    if response["capture"] != index and name == "acer":
                        raise RuntimeError("Capture mismatch")
                    sent += 1
                    if sent == 1:
                        print(f"{name} connected to QNX", flush=True)
                if not sent:
                    raise RuntimeError("No input was acquired")
                print(f"{name} completed with {sent} matched observations", flush=True)
            except ConnectionClosed:
                print("Bench stream stopped")
            finally:
                if child.poll() is None:
                    child.terminate()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", choices=("acer", "mouse", "phone"))
    parser.add_argument("--seconds", type=int, default=300, choices=range(1, 901), metavar="1..900")
    parser.add_argument("--device", type=int, default=0)
    parser.add_argument("--camera", default="ACER HD User Facing")
    test(parser.parse_args())
