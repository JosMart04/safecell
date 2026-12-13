"""Acquire immutable OpenCV Zoo assets. No local camera is opened here."""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

REVISION = "48b10fa505aeb51fbd127fc60a5c660040e823b7"
ROOT = Path("build/h3/vision")
PALM = "palm_detection_mediapipe/"
POSE = "handpose_estimation_mediapipe/"
# The license for both models and the reference pre/postprocessors is Apache-2.0.
ASSETS = {
    PALM+"mp_palmdet.py": "f06ce44a9b77e12b49d72416388829fd1a481ffe7a516d914e5a8c6ca50710be",
    POSE+"mp_handpose.py": "7d67bfc645f8807496af26b8f393e084d72113cf5293a520b0e9905e9a331aa5",
    PALM+"palm_detection_mediapipe_2023feb.onnx": "78ff51c38496b7fc8b8ebdb6cc8c1abb02fa6c38427c6848254cdaba57fcce7c",
    POSE+"handpose_estimation_mediapipe_2023feb.onnx": "db0898ae717b76b075d9bf563af315b29562e11f8df5027a1ef07b02bef6d81c",
    PALM+"example_outputs/mppalmdet_demo.gif": "e4a6e6ff306117f575807ea05bf06c67190bf16fe2d315873acd0824a678dfaf",
}


def verify(fetch=False):
    for name, digest in ASSETS.items():
        target = ROOT / Path(name).name
        if not target.exists() and fetch:
            ROOT.mkdir(parents=True, exist_ok=True)
            base = "raw.githubusercontent.com" if name.endswith(".py") else "media.githubusercontent.com/media"
            url = f"https://{base}/opencv/opencv_zoo/{REVISION}/models/{name}"
            print("Downloading", target.name, flush=True)
            with urlopen(url, timeout=60) as response:
                data = response.read(8 * 1024 * 1024)
            if sha256(data).hexdigest() != digest:
                raise ValueError(f"Untrusted asset {name}")
            target.write_bytes(data)
        if not target.is_file() or sha256(target.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Missing or modified {name}. Check the file and run make vision-install")


if __name__ == "__main__":
    verify(fetch=True)
    print("PASS  OpenCV Zoo assets verified")
