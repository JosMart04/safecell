"""Single-frame, in-memory palm detection and landmark estimation."""
from importlib.util import module_from_spec, spec_from_file_location
from threading import Lock
import cv2
import numpy as np

from .assets import ROOT, verify


def load(name):
    spec = spec_from_file_location(name, ROOT / (name + ".py"))
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Tracker:
    """Per-stream palm proposals. A proposal never becomes a new detection by itself."""
    def __init__(self):
        self.previous = {}
        self.next_id = 1
        self.last_capture_ms = None

    def begin(self, capture_ms):
        if self.last_capture_ms is not None and not 0 < capture_ms - self.last_capture_ms < 350:
            self.previous.clear()
        self.last_capture_ms = capture_ms

    def candidates(self, detected):
        palms = list(detected[:2])
        for points in self.previous.values():
            if len(palms) >= 2:
                break
            # Align the prior palm to the same seven points as the detector.
            key = points[[0, 5, 9, 13, 17, 1, 2]]
            if any(np.linalg.norm(p[4:6] - key[0]) < 85 for p in palms):
                continue
            lo, hi = key.min(axis=0), key.max(axis=0)
            if (hi-lo).min() >= 8:
                palms.append(np.r_[lo, hi, key.ravel(), 0.0])
        return palms

    def update(self, hands):
        remaining = self.previous.copy()
        self.previous = {}
        # Retire ambiguous tracks instead of differentiating across two hands.
        wrists = [np.asarray(h["points"][0], dtype=np.float64) for h in hands]
        if len(wrists) == 2 and np.linalg.norm(wrists[0]-wrists[1]) < 90:
            remaining.clear()
        for wrist in wrists:
            distances = sorted(np.linalg.norm(p[0]-wrist) for p in remaining.values())
            if len(distances) == 2 and distances[1]-distances[0] < 30:
                remaining.clear()
        for hand in hands:
            points = np.asarray(hand["points"], dtype=np.float64)
            costs = {i: np.linalg.norm(p[0]-points[0]) for i, p in remaining.items()}
            match = min(costs, key=costs.get) if costs else None
            if match is not None and costs[match] < 110:
                key = match
                del remaining[key]
            else:
                key = self.next_id
                self.next_id += 1
            hand["track"] = key
            self.previous[key] = points


class Detector:
    def __init__(self):
        verify()
        cv2.setNumThreads(1)
        self.lock = Lock()
        self.palm = load("mp_palmdet").MPPalmDet(
            str(ROOT / "palm_detection_mediapipe_2023feb.onnx"), scoreThreshold=0.5)
        self.pose = load("mp_handpose").MPHandPose(
            str(ROOT / "handpose_estimation_mediapipe_2023feb.onnx"), confThreshold=0.8)

    def detect(self, bgr, tracker=None, captured=0):
        if bgr.shape != (480, 640, 3) or bgr.dtype != np.uint8:
            raise ValueError("Expected a 640 by 480 BGR frame")
        tracker = tracker or Tracker()
        tracker.begin(captured)
        gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
        if gray.std() < 6 or gray.mean() < 12 or gray.mean() > 247:
            tracker.update([])
            return [], 1
        hands = []
        with self.lock:
            proposals = self.palm.infer(bgr)
            palms = tracker.candidates(proposals)
            for palm in palms:
                try:
                    result = self.pose.infer(bgr, palm.copy())
                except (cv2.error, ValueError, OverflowError):
                    continue
                if result is None or not np.isfinite(result).all():
                    continue
                xy = result[4:67].reshape(21, 3)[:, :2]
                if np.any(xy < -64) or np.any(xy > [704, 544]):
                    continue
                if any(np.linalg.norm(xy[0] - h["points"][0]) < 35 for h in hands):
                    continue
                hands.append({"points": np.rint(xy).astype(int).tolist(),
                              "confidence": round(float(result[131]), 4)})
        tracker.update(hands)
        return hands, 2 if len(hands) == len(palms) and len(proposals) <= 2 else 1


def demo_frames():
    # Fixed file path only. No video device index or network URL is accepted.
    clip = cv2.VideoCapture(str(ROOT / "mppalmdet_demo.gif"))
    try:
        while True:
            ok, frame = clip.read()
            if not ok:
                return
            yield cv2.resize(frame, (640, 480))
    finally:
        clip.release()
