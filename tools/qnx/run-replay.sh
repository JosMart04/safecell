#!/usr/bin/env bash
# Called by make demo-qnx after the host checks and cross-build.
set -euo pipefail
cd "$(dirname "$0")/../.."
umask 077

# Invalidate a previous successful run before attempting a fresh boot.
printf 'Incomplete guest run\n' > build/guest.sha256
python3 tools/qnx/guest.py
sha256sum src/core/sc_core.{c,h} src/replay/sc_replay.c \
    build/qnx/sc-replay build/inputs.csv build/qnx.csv build/target.txt \
    > build/guest.sha256.tmp
mv build/guest.sha256.tmp build/guest.sha256
