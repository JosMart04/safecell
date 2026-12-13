#!/usr/bin/env bash
# Recheck recorded evidence offline. This script never starts QEMU.
set -euo pipefail
cd "$(dirname "$0")/../.."
if [[ ! -f build/guest.sha256 ]] || ! sha256sum --check --status build/guest.sha256; then
    echo "Missing, incomplete or stale guest evidence. Run make demo-qnx." >&2
    exit 1
fi
oracle=tests/fixtures/acceptance.csv
python3 tests/compare.py "$oracle" --inputs-only | cmp - build/inputs.csv
for result in host qnx; do
    echo "Checking $result"
    python3 tests/compare.py "$oracle" "build/$result.csv"
done
cmp build/host.csv build/qnx.csv
echo "PASS  Host and guest CSV files are byte-identical"
sha256sum build/host.csv build/qnx.csv
echo
echo "REPLAY  |  $(cat build/target.txt)  |  synthetic clock  |  physical outputs disabled"
echo "Case: replayed"
awk -F, '
    BEGIN {printf "%6s  %-11s  %-20s  %s\n", "ms", "Event", "A / shadow", "B / authority"}
    $1 == "replayed" {
        printf "%6s  %-11s  %-20s  %s\n", $2, $3, $7 "/" $8 "/" $9, $4 "/" $5 "/" $6
    }
' build/qnx.csv
echo "The repeated sample at 75 ms leaves B with its last valid sample at 0 ms."
echo "The heartbeat at 99 ms keeps A running. B locks at 100 ms."
echo "A fresh sample alone cannot restart B. RESET at 107 ms precedes START at 108 ms."
