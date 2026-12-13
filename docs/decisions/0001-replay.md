# 0001 · Make the first incident reproducible without hardware

**Accepted · December 13, 2026**

The team developed and tested a C99 decision engine, a CSV scenario set and native QNX experiments during the hackathon. This first product release isolates the reproducible part so another person can inspect the decision rules before using a bench.

## Provenance

| Product artifact | Team experiment | Integration |
| --- | --- | --- |
| `src/core/sc_core.c` and `sc_core.h` | L2 core | Preserved byte for byte |
| `tests/fixtures/acceptance.csv` | Acceptance scenarios | Preserved byte for byte |
| `src/replay/sc_replay.c` | L2 replay | Bounded records, exact column count, range and time checks |
| `tests/compare.py` | L2 comparison | Pinned oracle, six-column projection, complete divergence list and digest checks |
| `tools/qnx/guest.py` | L1 VM lifecycle | New standalone launcher with strict host identity and owned process lifetime |
| Make targets, tests, verification and documentation | H1 integration | New |

Core source digest (SHA-256) — `84cf6a3dbf86dca54a4a0e2e28b52baf6bb29388bf5fbdaaae9b9390ba331514`

Core header digest (SHA-256) — `3a18765cf22ff5f81b69097c6853ff5bd339e302c76cbc7706920e295cd727ed`

## Consequences

The deterministic test does not depend on scheduling, network timing or sensor availability. It measures the result of an ordered stream of events. The explicit `TICK` row must remain visible in the replay.

A separate native integration will start from the Q2 policy-aware supervisor, restore Q1 transition markers and adapt the L5 link. Its tests must demonstrate autonomous expiry during silence, isolated observers and fresh per-sample authorization. The replay results cannot establish those properties.
