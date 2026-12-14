"""Unit tests for telemetry loss, history and operator recovery."""
import unittest
from unittest.mock import patch

from host.api.server import Monitor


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

    def test_capture_and_recovery(self):
        for r in (row(1, 0), row(2, 40, event="SAMPLE", rejected=1),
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
        self.m.ingest(row(2, 100, "LOCKED"))
        self.assertEqual(self.m.detail(2)["name"], "Total silence")
        self.m.ingest({"gap": 12})
        self.assertEqual(self.m.snapshot()["gaps"], 12)
        self.assertEqual(self.m.snapshot()["permit"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
