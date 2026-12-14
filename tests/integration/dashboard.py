"""Check an already running local SafeCell simulation over HTTP and WebSocket."""
import csv
from io import StringIO
import json
import os
import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from websockets.sync.client import connect

host = "127.0.0.1:" + os.getenv("SC_DASHBOARD_PORT", "8088")
url = "http://" + host


def get(path):
    with urlopen(url + "/api/v1/" + path, timeout=5) as response:
        return response.read().decode()


ORIGIN = os.getenv("SC_EXPECT_ORIGIN", "SIMULATION")
# The simulator reports its internal state. A serial relay only sees samples on the wire, so
# while a fault stops polling the board is UNKNOWN, never a frozen ACTIVE.
EXPECTED = {"ACTIVE", "EXPIRED", "ARMED"} if ORIGIN == "SIMULATION" else {"ACTIVE", "ARMED", "UNKNOWN"}

with connect("ws://" + host + "/api/v1/telemetry", origin=url, proxy=None) as client:
    start = time.monotonic()
    states = set()
    while time.monotonic() - start < 60:
        status = json.loads(client.recv(timeout=4))
        board = status.get("controller")
        if board:
            assert board["origin"] == ORIGIN and board["relay"] == board["rotation"] == "UNKNOWN"
            assert board["logical_output"] == int(board["state"] == "ACTIVE")
            if board["state"] == "ACTIVE":
                assert board["ack"] > 0
            states.add(board["state"])
        elif status.get("has_controller") and status["connected"]:
            states.add("UNKNOWN")
        # The API is newest first. Keep the latest example of each fault
        # so the next lock cannot evict our selection during export.
        ready = {i["name"]: i for i in reversed(status["incidents"]) if i["recovered"]}
        evidence = not status.get("has_controller") or EXPECTED <= states
        if status["connected"] and evidence and {"Frozen capture", "Total silence"} <= ready.keys():
            break
    else:
        raise SystemExit("Timed out waiting for both QNX incident recoveries")
    assert json.loads(client.recv(timeout=4))["current"]["id"] > status["current"]["id"]
print("PASS  WebSocket progress and both recovered scenarios")
if states and ORIGIN == "SIMULATION":
    print("PASS  Independent controller acknowledgment, expiry and re-arm")
elif states:
    print("PASS  Serial board acknowledgment and re-arm, reported unknown while unpolled")

assert json.loads(get("status"))["connected"]
assert len(json.loads(get("sources"))) == len(json.loads(get("scenarios"))) == 2
assert json.loads(get("incidents"))
for name, item in ready.items():
    path = "incidents/" + str(item["id"])
    detail = json.loads(get(path))
    rows = detail["rows"]
    lock = next(r for r in rows if r["id"] == item["id"])
    assert lock["permit"] == 0 and lock["first"] == "STALE" and lock["b"] == "LOCKED"
    if name == "Frozen capture":
        assert lock["a"] == "RUNNING"
    if name == "Total silence":
        assert any(r["a"] == r["b"] == "LOCKED" for r in rows if r["id"] >= lock["id"])
    actions = [r["event"] for r in rows if r["id"] > lock["id"] and r["event"] in ("RESET", "START")]
    assert actions[:2] == ["RESET", "START"]
    csv_rows = list(csv.DictReader(StringIO(get(path + "/export?format=csv"))))
    jsonl = [json.loads(line) for line in get(path + "/export").splitlines()]
    assert jsonl[0]["incident"]["id"] == item["id"]
    assert jsonl[1:1+len(rows)] == rows
    assert [int(r["id"]) for r in csv_rows[:len(rows)]] == [r["id"] for r in rows]
    print(f"PASS  {name} lock, recovery, JSONL and CSV")
try:
    urlopen(Request(url + "/api/v1/status", method="POST"), timeout=5)
except HTTPError as exc:
    assert exc.code == 405
else:
    raise AssertionError("Expected read-only endpoint")
print("PASS  Read-only status endpoint")
