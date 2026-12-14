"""Python mirror of firmware/common/wire.c for host tools.

Wire version 1: ASCII fields, CRC-8 (polynomial 0x07, initial zero) over the body and LF.
The CRC detects accidental corruption. It does not authenticate a sender.
"""

FIELDS = {"Q": 2, "S": 10, "P": 4, "R": 4, "B": 1, "D": 3}
STATES = ("DISABLED", "ARMED", "ACTIVE", "EXPIRED", "STOPPED", "EXHAUSTED")
LINE = 144  # Longest accepted line, excluding LF. Matches SC_LINE.


def crc(body: bytes) -> int:
    c = 0
    for byte in body:
        c ^= byte
        for _ in range(8):
            c = ((c << 1) ^ (7 if c & 128 else 0)) & 255
    return c


def encode(kind: str, *values: int) -> bytes:
    if FIELDS.get(kind) != len(values) or any(not 0 <= v <= 0xFFFFFFFF for v in values):
        raise ValueError("Invalid frame")
    body = " ".join([kind, "1", *map(str, values)]).encode("ascii")
    return body + b"*%02X\n" % crc(body)


def parse(text: bytes):
    """Return (kind, values) for one line without LF, or None. Same rules as wire.c."""
    if not 8 <= len(text) <= LINE or text[1:4] != b" 1 " or text[-3:-2] != b"*":
        return None
    kind = chr(text[0])
    count = FIELDS.get(kind)
    if not count or text[-2:] != b"%02X" % crc(text[:-3]):
        return None
    parts = text[3:-3].split(b" ")
    if parts[0] or len(parts) != count + 1:
        return None
    values = []
    for part in parts[1:]:
        if not part.isdigit() or (len(part) > 1 and part[:1] == b"0"):
            return None
        value = int(part)
        if value > 0xFFFFFFFF:
            return None
        values.append(value)
    return kind, tuple(values)


class Decoder:
    """Byte-at-a-time framing with the firmware's discard rules."""

    def __init__(self):
        self.text = bytearray()
        self.discard = False
        self.rejected = 0

    def feed(self, data: bytes):
        frames = []
        for byte in data:
            if byte != 10:
                if byte < 32 or byte > 126 or len(self.text) == LINE:
                    self.discard = True
                else:
                    self.text.append(byte)
                continue
            frame = None if self.discard else parse(bytes(self.text))
            self.text.clear()
            self.discard = False
            if frame is None:
                self.rejected += 1
            else:
                frames.append(frame)
        return frames
