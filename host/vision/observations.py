"""SC3 matched sensor snapshots. All ages are relative to a single source clock."""
from dataclasses import dataclass

DEFAULT_ZONE = (430, 204, 105, 156)
LENGTH = 140
# Wrist, thumb, index, middle, ring, little finger. Hand-labelled side projection.
SKELETON = [(0, 0), (28, 0), (45, 15), (54, 37), (58, 56),
            (60, -6), (82, 5), (104, 21), (122, 41),
            (64, -21), (91, -14), (115, 1), (133, 24),
            (61, -34), (87, -31), (108, -20), (124, 0),
            (51, -46), (74, -48), (91, -42), (106, -30)]


@dataclass
class Observation:
    session: int
    seq: int
    now: int
    capture: int
    captured: int
    hands: list
    mode: int = 0
    quality: int = 2
    calibrated: int = 1
    zone: tuple = DEFAULT_ZONE
    mouse: int = 1
    counts: int = 0
    microns: int = 250
    photo: int = 0
    action: int = 0
    tracked: bool = False
    context: tuple | None = None

    extension: tuple | None = None

    def encode(self):
        fields = [self.mode, self.session, self.seq, self.now, self.capture, self.captured,
                  self.quality, self.calibrated, *self.zone, self.mouse, self.counts,
                  self.microns, self.photo, self.action, len(self.hands)]
        if self.context is not None:
            if not self.tracked or self.mode != 2 or len(self.context) != 5:
                raise ValueError("Expected five camera context fields")
            fields.extend(self.context)
        if self.extension is not None:
            if len(self.extension) != 3 or (self.mode == 2 and self.context is None):
                raise ValueError("Missing motion or camera configuration")
            fields.extend(self.extension)
        for hand in self.hands:
            if self.tracked:
                fields.append(hand["track"])
            fields.extend(n for xy in hand["points"] for n in xy)
        prefix = "SC5 " if self.context is not None else "SC4 " if self.tracked else "SC3 "
        if self.extension is not None:
            prefix = {3: "SC6 ", 2: "SC7 "}[self.mode]
        line = prefix + " ".join(map(str, fields)) + "\n"
        if len(line) > 1023:
            raise ValueError("Oversized snapshot")
        return line.encode("ascii")


def comparison(trial, step):
    """Repeated 2D approach with different scripted motion and view metadata."""
    if not 0 <= trial < 6 or not 0 <= step < 20:
        raise ValueError("Invalid comparison step")
    x = 267 if trial == 3 else 107+8*step
    hands = [] if trial == 4 else [dict(track=1, points=[[x+dx,240+dy] for dx,dy in SKELETON])]
    direction = (2,1,3,1,2,0)[trial]
    motion = (direction,step+1,30) if direction else (0,0,-1)
    # The peer is a synthetic category in its own view, never a second image.
    level, gap = ((3,70),(5,90),(3,225),(4,60),(3,40),(1,-1))[trial]
    return Observation(trial+1, step+1, step*100, step+1, step*100, hands,
                       mode=2, mouse=0, photo=-1, tracked=True, quality=1 if trial==4 else 2,
                       context=(*motion,level,gap))


def exercise(step, session=1, scale=250):
    if not 0 <= step < LENGTH or not 1 <= scale <= 1000:
        raise ValueError("Invalid replay settings")
    travel = min(step, 60) - 10 - max(0, min(step, 82) - 65)
    counts = travel * 24
    reach = max(0, min(1, (step - 24) / 25, (64 - step) / 12))
    wrist = (round(105 + 248 * reach), round(185 + 82 * reach))
    hand = {"points": [[wrist[0]+x, wrist[1]+y] for x, y in SKELETON]}
    capture = 96 if 96 <= step <= 107 else step
    quality = 1 if 121 <= step <= 129 else 2
    hands = [] if step in range(121, 133) else [hand]
    action = 1 if step in (14, 85, 110, 134) else 2 if step in (18, 89, 113, 137) else 0
    return Observation(session, step+1, step*100, capture+1, capture*100, hands,
                       quality=quality, counts=counts, photo=int(counts >= 0),
                       microns=scale, action=action)
