"""Unit tests for telemetry loss, history and operator recovery."""
import unittest
from unittest.mock import patch

from host.api.server import Monitor, consume


def row(i, ms, state="RUNNING", event="TICK", rejected=0):
    return dict(id=i, ms=ms, a="RUNNING", b=state, sample=20, heartbeat=10,
                permit=int(state == "RUNNING"), event=event, first="STALE",
                reason="STALE" if state == "LOCKED" else "OK", session=1,
                limit=100, rejected=rejected)


class TestMonitor(unittest.TestCase):
    def setUp(self):
        self.m = Monitor()

    def test_timeout_and_disconnect(self):
        with patch("host.api.server.monotonic", return_value=42):
            self.m.ingest(row(1, 0))
            self.assertEqual(self.m.snapshot()["permit"], 1)
        with patch("host.api.server.monotonic", return_value=43):
            self.assertEqual(self.m.snapshot()["permit"], "UNKNOWN")
            self.assertIsNone(self.m.snapshot()["current"])
            self.assertEqual(self.m.snapshot()["last_ms"], 0)
        self.m.ingest(row(2, 10))
        self.m.ingest({"error": "UNRESPONSIVE"})
        self.assertFalse(self.m.snapshot()["connected"])

    def test_truncated_ssh_tail(self):
        self.m.ingest(row(1, 0))
        consume([b'{"id":2,"reason":"INCOM'], self.m)
        self.assertEqual(self.m.snapshot()["permit"], "UNKNOWN")
        self.assertFalse(self.m.snapshot()["incidents"])

    def test_capture_and_recovery(self):
        for r in (row(1, 0), dict(row(2, 40, event="SAMPLE", rejected=1),seq=8,event_seq=8,renew=0),
                  row(3, 100, "LOCKED", rejected=1), row(4, 120, "LOCKED", "SAMPLE"),
                  row(5, 3800, "READY", "RESET")):
            self.m.ingest(r)
        self.assertFalse(self.m.detail(3)["recovered"])
        self.m.ingest(row(6, 4600, event="START"))
        self.m.ingest(row(7, 5200))
        detail = self.m.detail(3)
        self.assertEqual(detail["name"], "Frozen capture")
        self.assertTrue(detail["recovered"])
        self.assertEqual(len(detail["rows"]), 6)

    def test_manual_recovery_after_post_roll(self):
        m = Monitor(supervised=True)
        m.ingest(row(1, 10))
        m.ingest(dict(row(2, 30, "LOCKED", "ZONE_ENTRY"), first="ZONE_ENTRY", reason="ZONE_ENTRY"))
        m.ingest(row(3, 6000, "LOCKED"))
        m.ingest(row(4, 7900, "READY", "RESET"))
        self.assertFalse(m.detail(2)["recovered"])
        m.ingest(row(5, 9000, event="START"))
        capture = m.detail(2)
        self.assertTrue(capture["recovered"])
        self.assertEqual(capture["first"], "ZONE_ENTRY")
        self.assertEqual(capture["profile"], "SUPERVISED")
        self.assertEqual([r["id"] for r in capture["rows"]], [1, 2, 4, 5])

    def test_late_heartbeat_expiry_and_gaps(self):
        self.m.ingest(row(1, 0))
        self.m.ingest(dict(row(2, 100, "LOCKED"), sample=100, heartbeat=90))
        self.assertEqual(self.m.detail(2)["name"], "Missing acquisition")
        self.m.ingest(dict(row(3, 110, "LOCKED"), sample=110, heartbeat=100))
        self.assertEqual(self.m.detail(2)["name"], "Total silence")
        self.m.ingest({"gap": 12})
        self.assertEqual(self.m.snapshot()["gaps"], 12)
        self.assertEqual(self.m.snapshot()["permit"], "UNKNOWN")

    def test_missing_acquisition_with_live_heartbeat(self):
        self.m.ingest(row(1, 0, event="SAMPLE"))
        self.m.ingest(row(2, 50, event="HEARTBEAT"))
        self.m.ingest(row(3, 99, event="HEARTBEAT"))
        self.m.ingest(dict(row(4, 100, "LOCKED"), sample=100, heartbeat=1))
        self.m.ingest(dict(row(5, 199, "LOCKED", "HEARTBEAT"), sample=199, heartbeat=0))
        self.assertEqual(self.m.detail(4)["name"], "Missing acquisition")

    def test_stream_reuse_delayed_observation_and_ack(self):
        from firmware.simulator.bridge import Bridge, ARMED, ACTIVE, EXPIRED
        board = Bridge(None, None)
        m = Monitor(board, supervised=True)
        def obs(stream):
            return dict(vision_stream=stream, capture=1, captured_ms=0, vision="ZONE ENTRY",
                        distance=0, quality="VISIBLE", zone=[1,2,30,40], hands=[], skipped=0,
                        prediction=dict(trend="UNCERTAIN", eta_ms=None), image="DO NOT SAVE")
        m.observe("phone", obs(1))
        m.ingest(dict(row(1, 0), accepted=1))
        m.ingest(dict(row(2, 20, "LOCKED", "ZONE_ENTRY"), accepted=1, first="ZONE_ENTRY",
                      reason="ZONE_ENTRY", vision_stream=2, vision_capture=1, trigger="VISION_IPC"))
        self.assertIsNone(m.detail(2)["camera"])
        m.observe("laptop", obs(2))
        m.ingest(dict(row(3, 30, "LOCKED", "SAMPLE"), accepted=2, seq=5, event_seq=5))
        board.record(dict(session=2, boot=1, epoch=2, ack=5, state=ACTIVE))
        m.ingest(dict(row(4, 40, "LOCKED"), accepted=2))
        self.assertIsNone(m.detail(2)["rows"][2]["board_ack"])
        board.record(dict(session=1, boot=1, epoch=2, ack=5, state=ARMED))
        m.ingest(dict(row(5, 50, "LOCKED"), accepted=2))
        detail = m.detail(2)
        self.assertEqual(detail["camera"], "laptop")
        self.assertEqual(detail["trigger"], "VISION_IPC")
        self.assertNotIn("image", detail["observations"]["2:1"])
        self.assertEqual(detail["rows"][2]["board_output"], 0)
        self.assertEqual(detail["rows"][2]["board_ack"], 5)
        board.record(dict(session=2, boot=1, epoch=3, ack=5, state=EXPIRED))
        self.assertEqual(board.feedback(2,5)["board_later"], "EXPIRED")
        self.assertEqual(board.feedback(2,5)["board_state"], "ACTIVE")


if __name__ == "__main__":
    unittest.main()
