#!/usr/bin/env python3
"""Independent H1 oracle. Only the six input columns can leave the verifier."""

import argparse
import csv
import hashlib
import io
from pathlib import Path
import sys

ORACLE_SHA256 = "3cc62d3906617f711ae6e4c5750c62567f9bd4d8b861423211a4aac9cffce1d0"
OUTPUT_SHA256 = "39c8bf2c759dd40bc30460977426c868cd794c35dcb13fd5218f64574a507882"
INPUT = "case_id,t_ms,event,session,seq,value".split(",")
ORACLE = INPUT + ["expected_state", "expected_reason", "expected_allow"]
OUTPUT = INPUT[:3] + "b_state,b_reason,b_allow,a_state,a_reason,a_allow".split(",")
DIVERGENCES = [
    ("replayed", "100", "TICK"),
    ("replayed", "105", "SAMPLE"),
    ("replayed", "106", "START"),
    ("replayed", "107", "RESET"),
    ("invalid", "100", "TICK"),
]


def table(data, header):
    reader = csv.reader(io.StringIO(data.decode("ascii"), newline=""), strict=True)
    if next(reader, None) != header:
        raise ValueError("unexpected CSV header")
    rows = list(reader)
    if len(rows) != 72 or len({row[0] for row in rows if row}) != 9:
        raise ValueError("expected 72 rows across nine cases")
    if any(len(row) != len(header) for row in rows):
        raise ValueError("unexpected field count")
    return rows


def load_oracle(path):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != ORACLE_SHA256:
        raise ValueError("acceptance fixture changed")
    return table(data, ORACLE)


def compare(oracle, data):
    rows = table(data, OUTPUT)
    differences = []
    for number, (exp, obs) in enumerate(zip(oracle, rows), 2):
        if exp[:3] != obs[:3]:
            raise ValueError(f"line {number} event identity or order changed")
        if exp[6:] != obs[3:6]:
            raise ValueError(f"line {number} B expected {exp[6:]}, got {obs[3:6]}")
        if obs[3:6] != obs[6:]:
            differences.append(tuple(obs[:3]))
            if obs[6:] != ["RUNNING", "OK", "1"]:
                raise ValueError(f"line {number} unexpected shadow decision {obs[6:]}")
    if differences != DIVERGENCES:
        raise ValueError(f"unexpected A/B divergences {differences}")
    if hashlib.sha256(data).hexdigest() != OUTPUT_SHA256:
        raise ValueError("output bytes differ from the H1 reference")
    print("PASS  B matched 72/72 rows across 9 cases")
    print("PASS  Exact A/B divergences (5)  " + ", ".join(
        f"{case}@{t}" for case, t, _ in differences))
    print("PASS  replayed@100  A=RUNNING/OK/1  B=LOCKED/STALE/0")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("oracle", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--inputs-only", action="store_true")
    args = parser.parse_args()
    if args.inputs_only == bool(args.output):
        parser.error("specify an output CSV or --inputs-only")
    try:
        oracle = load_oracle(args.oracle)
        if args.inputs_only:
            writer = csv.writer(sys.stdout, lineterminator="\n")
            writer.writerow(INPUT)
            writer.writerows(row[:6] for row in oracle)
        else:
            compare(oracle, args.output.read_bytes())
    except (OSError, ValueError, csv.Error) as error:
        sys.exit(f"FAIL  {error}")


if __name__ == "__main__":
    main()
