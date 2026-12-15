"""Hardware-free H3 regression. Send identical snapshots to GCC and qcc builds."""
from dataclasses import replace
import json
import subprocess

import numpy as np

from host.vision.detector import Detector, Tracker, demo_frames
from host.vision.observations import Observation, exercise, LENGTH

HOST = ["build/host/sc-fusion"]


def predictions(process):
    def frame(i, points, **kw):
        hands = [{"track": t, "points": [[x,y]]*21} for t,x,y in points]
        return replace(Observation(1,i+1,100*i,i+1,100*i,hands,mode=2,mouse=0,
                                   photo=-1,tracked=True), **kw)

    def run(frames):
        return process(b"".join(f.encode() for f in frames))

    toward = [frame(i, [(1,290+i*20,240)]) for i in range(8)]
    seen = run(toward)
    assert seen[2]["prediction"]["eta_ms"] == 500
    assert seen[2]["prediction"]["ray"] == [330,240,430,240]
    assert seen[-1]["vision"] == "ZONE ENTRY" and seen[-1]["prediction"]["eta_ms"] is None
    assert all(r["state"] == "ADVISORY" for r in seen)
    # Compare the same points under both protocols. Prediction never changes observed geometry.
    legacy = run([replace(f,tracked=False) for f in toward])
    assert all(all(r[k] == v for k,v in old.items()) for r,old in zip(seen,legacy))
    for direction, label in enumerate(("INDEPENDENT REACH", "COORDINATED MOTION", "DIVERGING MOTION"), 1):
        paired = run([replace(f, context=(direction, f.seq, 50, 3, 100)) for f in toward])
        assert paired[2]["context"]["activity"] == label
        assert paired[2]["context"]["views"] == "BOTH VIEWS TRACKING"
        assert paired[-1]["context"]["views"] == "CROSS-VIEW DISAGREEMENT"
        assert all(all(r[k] == v for k,v in old.items()) for r,old in zip(paired,seen))
    near = [replace(frame(i, [(7,400,240)]), context=(0,0,-1,4,10)) for i in range(11)]
    dwell = run(near)
    assert dwell[-1]["context"]["activity"] == "PROLONGED PROXIMITY"
    assert dwell[-1]["context"]["views"] == "CROSS-VIEW AGREEMENT"
    assert dwell[-2]["context"]["activity"] == "INSUFFICIENT CONTEXT"
    assert run(near[:5]+near[9:])[-1]["context"]["dwell_ms"] == 100
    for peer, gap, label in [(0,-1,"PRIMARY ONLY"), (1,-1,"SECONDARY VIEW LOST"),
                             (3,200,"TEMPORAL MISMATCH"), (3,350,"SECONDARY VIEW LOST")]:
        obs = [replace(f, context=(2,1,10,peer,gap)) for f in toward[:3]]
        result = run(obs)[-1]["context"]
        assert result["views"] == label and result["activity"] == "INSUFFICIENT CONTEXT"
    lost = run([replace(f, hands=[], context=(2,f.seq,10,3,100)) for f in toward[:3]])[-1]
    assert lost["context"]["activity"] == "VISIBILITY DEGRADED"
    assert lost["context"]["views"] == "PRIMARY VIEW UNCERTAIN"
    assert run([replace(toward[0],context=(0,0,-1,9,0))]) == [{"error":"INVALID"}]
    print("PASS  SC5 motion, dwell, gaps, mismatched views and unchanged primary decisions")
    tangential = [frame(i, [(1,330+i*20,190)]) for i in range(5)]
    assert all(r["prediction"]["eta_ms"] is None for r in run(tangential))
    swapped = [frame(i, [(1,290+i*20,240),(2,570+i*10,225)][::(-1 if i%2 else 1)]) for i in range(3)]
    both = run(swapped)[-1]["prediction"]
    assert both["track"] == 1 and both["eta_ms"] == 500
    for changed in (frame(2,[(3,330,240)]),replace(toward[2],quality=1),
                    replace(toward[2],zone=(431,204,105,156)),replace(toward[2],session=2),
                    replace(toward[2],captured=450,now=450),replace(toward[2],now=550),
                    replace(toward[1],seq=3,now=200)):
        assert run(toward[:2]+[changed])[-1]["prediction"]["eta_ms"] is None
    for xs,trend in [([377]*3,"STEADY"),([377,367,357],"WITHDRAWING"),
                     ([357,367,377,367],"UNCERTAIN"),([220,230,240],"APPROACHING")]:
        row = run([frame(i,[(1,x,240)]) for i,x in enumerate(xs)])[-1]
        assert row["prediction"]["trend"] == trend and row["prediction"]["eta_ms"] is None
    assert all("error" in r for r in run([frame(0,[(0,11,33)]),frame(1,[(2,10,30),(2,42,69)])]))
    print("PASS  SC4 trajectory, two identities, tangential miss, reversal, gaps, uncertainty and SC3 parity")


def compare_warnings(process):
    """Synthetic capture times only. Test the shipped C predictor on complete hand skeletons."""
    variants = (55, 75, 95, "projection")
    base = exercise(24).hands[0]["points"]
    right = max(x for x,y in base)
    cases, inputs = [], []
    for speed in (50,100,200,400):
        for turn in (0,40,80):
            distances = list(range(200,turn-1,-speed//10))
            if turn:
                distances.extend(distances[-2::-1])
            cases.append((speed,turn,distances))
            for i,gap in enumerate(distances):
                hand = dict(track=1,points=[[x+430-gap-right,y] for x,y in base])
                inputs.append(Observation(len(cases),i+1,i*100,i+1,i*100,[hand],
                                          mode=2,mouse=0,photo=-1,tracked=True))
    rows = process(b"".join(o.encode() for o in inputs))
    assert len(rows) == len(inputs)
    warnings = [0]*4
    margins = {}
    for speed,turn,distances in cases:
        trial, rows = rows[:len(distances)],rows[len(distances):]
        assert [r["distance"] for r in trial] == distances
        first = [next((i for i,r in enumerate(trial) if r["distance"] > 0 and
                       (r["prediction"]["eta_ms"] is not None if rule == "projection"
                        else r["distance"] <= rule)),None) for rule in variants]
        if turn:
            for j,idx in enumerate(first):
                warnings[j] += idx is not None
        else:
            margins[speed] = [(len(trial)-1-i)*100 if i is not None else None for i in first]
    assert margins == {50:[1100,1500,1900,500],100:[500,700,900,500],
                       200:[200,300,400,500],400:[100,100,200,300]}, margins
    assert warnings == [4,4,8,5], warnings
    print("PASS  Synthetic lead (ms) at 55/75/95 px and projection, by speed (px/s)", margins)
    print("PASS  Warnings in eight non-crossing turns, same rule order", warnings)


def cases():
    frames = [exercise(i) for i in range(LENGTH)]
    sample = exercise(20, 2)
    # Both endpoints outside, one finger crossing the full width of the zone.
    crossing = [[240, 250] for _ in range(21)]
    crossing[8] = [620, 250]
    frames.extend([
        replace(sample, hands=sample.hands + [{"points": crossing}]),
        replace(exercise(21, 2), calibrated=0),
        replace(exercise(22, 2), quality=0),
        replace(exercise(23, 2), mouse=0),
    ])
    # A backwards edge cannot set a second origin. A contradictory
    # forward reference after a completed edge invalidates position.
    for i, (level, count) in enumerate([(0,0),(0,2),(1,4),(1,6),(0,100),(0,90),
                                       (1,80),(1,70),(0,60),(0,55),(1,100),(1,110)]):
        frames.append(replace(exercise(i, 3), counts=count, photo=level))
    for i in range(10):
        frames.append(replace(exercise(i, 4), hands=sample.hands))
    frames.extend([replace(exercise(10, 4), capture=10, captured=900, now=1250),
                   replace(exercise(11, 4), capture=12, captured=910, now=1300)])
    # Ten projected crossings in each direction. No camera performance claim.
    for trial in range(20):
        for i in range(5):
            x = 280 + (i if trial % 2 == 0 else 4-i) * 55
            frames.append(replace(exercise(i, 5+trial), hands=[{"points": [[x,254]]*21}]))
    for i in range(20):
        frames.append(replace(exercise(i, 25), hands=[]))
    return frames


def prevention(process):
    # SC6 is the independent mouse stream. No camera frame can manufacture a feed event.
    rows = []
    for session, counts in enumerate(([0,20,40,60,60,60,60,60], [0,20,40,60,40],
                                        [0,20,40,60,40], [0,20,40,60,40]), 1):
        for i, n in enumerate(counts):
            rows.append(Observation(session,i+1,i*50,i+1,i*50,[],mode=3,counts=n,
                                    photo=-1,quality=0,extension=(i*40 if session==4 else 0,int(session!=3),i)))
    out = [r["kinematics"] for r in process(b"".join(o.encode() for o in rows))]
    assert out[4]["event"] == "ABRUPT STOP" and out[7]["feed"] == 1
    assert out[12]["feed"] == 2 and out[12]["mm"] == 10
    assert out[17]["feed"] == 0 and out[22]["event"] == "LATERAL DRIFT"
    assert out[22]["feed"] == 0
    rows = []
    def path(seq, xs, feed=1, y=245, gap=10, band=55):
        for i, x in enumerate(xs,1):
            hand = {"track":1, "points":[[x,y]]*21}
            rows.append(Observation(seq,i,100*i,i,100*i,[hand],mode=2,mouse=0,photo=-1,
                                    tracked=True,context=(3 if feed==2 else 1,i,gap,0,-1),
                                    extension=(band,1,feed)))
    path(1,[340,360,380,400])
    path(2,[340,360,380,360])
    path(3,[340,360,380,400],y=160)
    path(4,[340,360,380,400],2)
    path(5,[400,380,360,340],2)
    path(6,[340,360,380,400],gap=200)
    path(7,[340,360,380,400],feed=0,band=20)
    path(8,[340,360,380,400],band=181)
    out = process(b"".join(o.encode() for o in rows))
    assert [r["pattern"] for r in out[:28]].count("PAUSED_REACH") == 1
    assert out[3]["pattern"] == "PAUSED_REACH" and out[3]["distance"] == 30
    assert all(out[i]["prediction"] == out[4+i]["prediction"] for i in range(3))
    assert out[15]["pattern"] == "REVERSAL_REACH"
    assert sum(r["pattern"] != "NONE" for r in out[:28]) == 2
    assert out[27]["vision"] == "HAND TRACKED" and all("error" in r for r in out[28:])
    print("PASS  F12–F19 projected reach, turn, tangent, reversal, stale feed, calibration and lateral noise")


def verify(guest=None):
    def process(payload):
        data = subprocess.check_output(HOST, input=payload, timeout=10)
        if guest:
            actual = subprocess.check_output(guest, input=payload, timeout=45)
            if actual != data:
                raise ValueError("Guest fusion output differs from the host")
        return [json.loads(line) for line in data.splitlines()]

    snapshots = cases()
    rows = process(b"".join(x.encode() for x in snapshots))
    assert len(rows) == len(snapshots) and not any("error" in r for r in rows)
    assert rows[5]["position_um"] is None and rows[11]["position_um"] == 6000
    assert rows[18]["state"] == "RUNNING" and rows[48]["first"] == "PROXIMITY"
    assert rows[48]["vision"] == "ZONE ENTRY" and rows[68]["reverse"]
    assert rows[70]["reference"] == "VALID" and rows[70]["first"] == "PROXIMITY"
    assert rows[89]["state"] == "RUNNING" and rows[100]["first"] == "VISION_LOST"
    assert rows[100]["vision"] == "VISION STALE" and rows[108]["state"] == "LOCKED"
    assert rows[121]["vision"] == "VISIBILITY UNCERTAIN" and rows[137]["state"] == "RUNNING"
    assert rows[140]["distance"] == 0 and rows[141]["vision"] == "CALIBRATION REQUIRED"
    assert rows[142]["vision"] == "VISION UNAVAILABLE" and rows[143]["position_um"] is None
    assert rows[151]["position_um"] == 16500 and rows[155]["reference"] == "INCOHERENT"
    assert all(r["vision"] == "HAND TRACKED" for r in rows[156:166])
    assert all(r["vision"] == "VISION STALE" for r in rows[166:168])
    for i in range(20):
        crossings = rows[168+5*i:173+5*i]
        if i % 2:
            crossings.reverse()
        assert [r["distance"] for r in crossings] == [150,95,40,0,0]
    assert all(r["vision"] == "NO HAND DETECTED" for r in rows[-20:])
    print(f"PASS  {len(rows)} fusion snapshots, two hands, 20 crossings, 20 negatives and recovery")

    first = exercise(0)
    valid = first.encode()
    bad = [valid, b"SC2 0\n", b"SC3 1\n", b"x"*1200+b"\n",
           replace(exercise(1), captured=200).encode(),
           replace(exercise(1), capture=1).encode(),
           replace(exercise(1), mode=2).encode(),
           replace(exercise(1), zone=(-1, 0, 10, 10)).encode()]
    rejected = process(valid+b"".join(bad)+exercise(1).encode())
    assert len(rejected) == 10 and all("error" in r for r in rejected[1:-1])
    assert rejected[-1]["seq"] == 2
    partial = [replace(exercise(i), quality=1) for i in (20,48)]
    uncertain, contact = process(b"".join(x.encode() for x in partial))
    assert uncertain["fault"] == "VISION_LOST" and contact["vision"] == "ZONE ENTRY"
    print("PASS  Replay, identity, timestamps, mode, geometry, framing and resynchronization")

    # BENCH: relative mouse counts and camera geometry, advisory only, never a replay action.
    touch = exercise(48).hands
    bench = [Observation(9, i+1, i*50, i+1, i*50, touch if i == 2 else [], mode=3, counts=c, photo=-1)
             for i, c in enumerate([0, 10, 20, 20, 15, 10, 5, 0, 8])]
    bench += [Observation(9, 10, 500, 10, 500, [], mode=3, mouse=0, photo=-1),
              Observation(9, 11, 900, 10, 500, touch, mode=3, mouse=0, photo=-1)]
    out = process(b"".join(o.encode() for o in bench))
    assert all(r["state"] == "ADVISORY" and r["first"] == "NONE" for r in out)
    assert all(r["reference"] == "UNAVAILABLE" and r["position_um"] is None for r in out)
    assert [r["motion"] for r in out] == ["PAUSED", "FORWARD", "FORWARD", "PAUSED", "REVERSE", "REVERSE",
                                          "REVERSE", "REVERSE", "FORWARD", "UNAVAILABLE", "UNAVAILABLE"]
    assert [r["reverse"] for r in out] == [False]*6 + [True, True] + [False]*3
    assert out[2]["vision"] == "ZONE ENTRY" and out[-1]["vision"] == "VISION STALE"
    refused = [replace(bench[0], session=10, action=1), replace(bench[0], session=11, photo=0),
               replace(bench[0], session=12, photo=1), replace(bench[0], session=13, mode=2),
               replace(bench[0], session=14, mode=1), replace(bench[0], session=15, mode=4)]
    for item in refused:
        assert "error" in process(item.encode())[0], item
    print("PASS  BENCH relative motion, sustained reversal, stale capture and refused authority")

    detector = Detector()
    clip = []
    tracker = Tracker()
    for i, frame in enumerate(demo_frames(), start=1):
        hands, quality = detector.detect(frame, tracker, 100*i)
        assert all(len(hand["points"]) == 21 and hand["confidence"] >= .8 for hand in hands)
        clip.append(Observation(1, i, i*100, i, i*100, hands, mode=1, mouse=0, photo=-1, quality=quality))
    assert len(clip) == 70 and any(len(o.hands) == 2 for o in clip)
    assert detector.detect(np.zeros((480,640,3), np.uint8), tracker, 7100) == ([], 1)
    assert not tracker.previous
    assert any(o.hands and n.hands and o.hands[0]["track"] == n.hands[0]["track"]
               for o,n in zip(clip,clip[1:]))
    outputs = process(b"".join(o.encode() for o in clip))
    assert all(r["state"] == "ADVISORY" and r["position_um"] is None for r in outputs)
    assert any(r["vision"] == "ZONE ENTRY" for r in outputs)
    assert any(r["vision"] == "NO HAND DETECTED" for r in outputs)
    print(f"PASS  OpenCV Zoo clip, {sum(bool(o.hands) for o in clip)}/70 frames with landmarks")
    predictions(process)
    compare_warnings(process)
    prevention(process)
    if guest:
        print("PASS  Host and QNX outputs are byte-identical across fusion streams")


if __name__ == "__main__":
    verify()
