"""Exercise the actual C reader and challenge the independent comparator."""

import csv
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from compare import compare, load_oracle

HOST = Path("build/host/sc-replay")
FIXTURE = Path("tests/fixtures/acceptance.csv")
INPUT = Path("build/inputs.csv")
OUTPUT = Path("build/host.csv")


def run(data):
    return subprocess.run([HOST], input=data, capture_output=True, timeout=5)


class ReplayTests(unittest.TestCase):
    def test_input_is_blind(self):
        with FIXTURE.open() as f, INPUT.open() as g:
            self.assertEqual([row[:6] for row in csv.reader(f)], list(csv.reader(g)))
        self.assertEqual(run(FIXTURE.read_bytes()).returncode, 1)
        proc = run(INPUT.read_bytes())
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stdout, OUTPUT.read_bytes())
        self.assertEqual(proc.stderr, b"rows=72 malformed=0\n")

    def test_invalid_inputs(self):
        for row in [
            b"", b"\n", b"case_id,t_ms,event,session,seq,value\n",
            b",0,TICK,,,", b"case_id,fake,header,,,", b"x,0,TICK,,",
            b"x,0,TICK,,,,", b"x,0,TICK,,,0", b"x,0,INVALID,,,",
            b"x,0,SAMPLE,1,,42", b"x,4,SAMPLE,1,1,42,LOCKED,BOOT,0",
            b"x,0,SESSION,0,,", b"x,0,SESSION,,,", b"x,-1,TICK,,,",
            b"x,4294967296,TICK,,,", b"x, 1,TICK,,,", b"x,1,SAMPLE,-1,1,0",
            b"x,1,SAMPLE,1,4294967296,0", b"x,1,SAMPLE,1,1,12junk",
            b"x,1,SAMPLE,1,1,2147483648", b"x,1,SAMPLE,1,1,-2147483649",
            b"x,1,SAMPLE,1,1,-", b"x,0,TICK,,,\0,hidden",
            b"x,3,TICK,,,\nx,2,START,,,", b"x,1,START,,,\rhidden",
            b"x" * 64 + b",0,TICK,,,", b"x" * 1024 + b",0,TICK,,,",
        ]:
            with self.subTest(data=row[:80]):
                self.assertEqual(run(row).returncode, 1)

    def test_equal_times_and_case_reset(self):
        data = (b"x,5,SAMPLE,1,1,-2147483648\r\nx,5,RESET,,,\r\n"
                b"x,5,START,,,\r\ny,0,SAMPLE,1,1,2147483647")
        proc = run(data)
        self.assertEqual(proc.returncode, 0)
        self.assertIn(b"x,5,START,RUNNING,OK,1,RUNNING,OK,1\n", proc.stdout)
        self.assertTrue(proc.stdout.endswith(b"y,0,SAMPLE,LOCKED,BOOT,0,LOCKED,BOOT,0\n"))

    def test_reject_changed_oracle(self):
        with tempfile.TemporaryDirectory() as tmp:
            changed = Path(tmp) / "changed.csv"
            changed.write_bytes(FIXTURE.read_bytes().replace(b"BOOT", b"TEST", 1))
            p = subprocess.run([sys.executable, "tests/compare.py", changed, "--inputs-only"],
                               capture_output=True, timeout=5)
            self.assertNotEqual(p.returncode, 0)
            self.assertFalse(p.stdout)

    def test_comparator_detects_tampering(self):
        oracle = load_oracle(FIXTURE)
        data = OUTPUT.read_bytes()
        for changed in [
            data.replace(b"invalid,100,TICK,LOCKED,STALE,0,RUNNING,OK,1",
                         b"invalid,100,TICK,LOCKED,STALE,0,LOCKED,STALE,0"),
            data.replace(b"replayed,107,RESET,READY,OK,0", b"replayed,107,RESET,READY,OK,1"),
            data.replace(b"manual,4,RESET", b"manual,3,RESET"),
            data.replace(b"LOCKED,BOOT,0\n", b"LOCKED,STALE,0\n", 1),
            data + b"\n",
            data.rstrip(),
        ]:
            self.assertNotEqual(data, changed)
            with self.assertRaises(ValueError):
                compare(oracle, changed)


if __name__ == "__main__":
    unittest.main(verbosity=2)
