"""Inert training scenes. All coordinates and counts are synthetic."""
import asyncio
import json

from host.vision.observations import Observation

NAMES = ("control", "pause", "reverse", "entry")
ZONE = (420, 218, 91, 120)
BAND = 45
# Wrist, thumb, index, middle, ring and little finger in an overhead image.
# The thumb of the lower hand faces the opposite hand.
HAND = [(0,0), (23,-18),(42,-33),(59,-40),(76,-44),
        (63,-23),(90,-25),(109,-25),(126,-25),
        (67,-6),(98,-6),(118,-5),(135,-4),
        (64,11),(91,14),(109,17),(124,18),
        (56,27),(77,32),(92,36),(105,40)]


def smooth(t, a, b):
    d = min(1,max(0,(t-a)/(b-a)))
    return d*d*(3-2*d)


def pose(name, t):
    # The exercise maps 2 pixels per mm along the guide. No metric camera depth.
    advance = round(120 * min(1,max(0,(t-1200)/2000)))
    backward = round(44*smooth(t,3200,3450)) if name=="reverse" else 0
    reach = 0
    if name=="pause":
        reach = 93*smooth(t,3700,4380)
    if name=="reverse":
        reach = 94*smooth(t,3050,3700)
    if name=="entry":
        reach = 136*smooth(t,3700,4700)
    retreat = smooth(t,5000,6200)
    # Start with both hands on the trailing half. Only the upper hand follows
    # the brief reverse. The lower hand continues along a separate trajectory.
    upper = round(55+advance-backward-77*retreat)
    lower = round(62+advance+reach*(1-retreat)-(77+backward)*retreat)
    hands = [dict(track=k+1, points=[[u+x,v+sign*y] for x,y in HAND])
             for k,(u,v,sign) in enumerate(((upper,179,-1),(lower,281,1)))]
    return advance-backward,hands


def batch():
    for session,name in enumerate(NAMES,1):
        for i,t in enumerate(range(0,6801,50),1):
            travel,hands = pose(name,t)
            mouse = Observation(session,i,t,i,t,[],mode=3,quality=0,counts=travel*2,
                                photo=-1,extension=(0,1,i))
            yield name,mouse,hands


def decode(raw, inputs):
    rows = [json.loads(line) for line in raw.splitlines()]
    if len(rows)!=len(inputs):
        raise ValueError("Incomplete lesson")
    for obs,r in zip(inputs,rows):
        if (r.get("session"),r.get("seq"),r.get("capture")) != (obs.session,obs.seq,obs.capture):
            raise ValueError("Invalid lesson frame")
    return rows


async def build(command):
    async def process(inputs, lesson=False):
        proc = await asyncio.create_subprocess_exec(*command, *(["--lesson"] if lesson else []),
                        stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE)
        try:
            output,_ = await asyncio.wait_for(proc.communicate(b"".join(o.encode() for o in inputs)),30)
        finally:
            if proc.returncode is None:
                proc.kill()
                await proc.wait()
        if proc.returncode:
            raise ValueError("Lesson processor unavailable")
        return decode(output,inputs)

    scenes = {n:[] for n in NAMES}
    frames = list(batch())
    motion = await process([mouse for _,mouse,_ in frames])
    camera = []
    for (name,mouse,hands),r in zip(frames,motion):
        direction = {"PAUSED":1,"FORWARD":2,"REVERSE":3}[r["motion"]]
        camera.append(Observation(mouse.session,mouse.seq,mouse.now,mouse.capture,mouse.now,
                     hands,mode=2,photo=-1,mouse=0,zone=ZONE,tracked=True,
                     context=(direction,mouse.seq,0,0,-1),
                     extension=(BAND,int(name!="entry"),r["kinematics"]["feed"])))
    decisions = await process(camera,True)
    for (name,mouse,hands),r,view in zip(frames,motion,decisions):
        if view["vision_stream"] or view["state"]!="ADVISORY":
            raise ValueError("Unexpected control path")
        scenes[name].append(dict(ms=mouse.now,counts=mouse.counts,
            wrists=[h["points"][0][0] for h in hands], motion=r["kinematics"]["event"],
            speed=r["kinematics"].get("speed"),feed=r["kinematics"]["feed"],
            distance=view["distance"],vision=view["vision"],ray=view["prediction"]["ray"],
            pattern=view["pattern"],**view["lesson"]))
    return dict(zone=ZONE,band=BAND,hand=HAND,scenes=scenes)


if __name__ == "__main__":
    # Supplemental offline lesson for the built web app, always labelled as host data.
    print(json.dumps(asyncio.run(build(["build/host/sc-fusion"])), separators=(",", ":")))
