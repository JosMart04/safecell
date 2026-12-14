/* Additional checks outside the frozen acceptance fixture. */
#include <assert.h>
#include <stdint.h>
#include <stdio.h>

#include "sc_core.h"

static sc_output_t event(sc_core_t *c, sc_event_type_t type, uint32_t t, uint32_t seq)
{
    sc_event_t ev = {.type = type, .session = 1, .seq = seq, .value = 42};
    return sc_step(c, &ev, t);
}

int main(void)
{
    sc_core_t b;
    sc_init(&b, SC_MODE_B_FRESHNESS, 100);
    assert(sc_ref_age(&b, 0) == UINT32_MAX);
    uint32_t start = UINT32_MAX - 50;
    event(&b, SC_EV_SAMPLE, start, 1);
    event(&b, SC_EV_RESET, start + 1, 0);
    assert(event(&b, SC_EV_START, start + 2, 0).allow);
    assert(event(&b, SC_EV_SAMPLE, start + 90, 1).allow);
    assert(b.cnt.rejected_seq == 1 && sc_ref_age(&b, start + 90) == 90);
    assert(event(&b, SC_EV_HEARTBEAT, start + 99, 0).allow);
    /* Expiry wins over an otherwise valid sample at the exact boundary. */
    assert(event(&b, SC_EV_SAMPLE, start + 100, 2).reason == SC_R_STALE);
    assert(b.cnt.stale_trips == 1 && b.cnt.accepted == 2);
    event(&b, SC_EV_SOURCE_LOST, start + 101, 0);
    assert(b.reason == SC_R_SOURCE_LOST && b.first_cause == SC_R_STALE);
    assert(event(&b, SC_EV_ESTOP, start + 102, 0).reason == SC_R_ESTOP);
    assert(b.first_cause == SC_R_STALE);
    event(&b, SC_EV_RELEASE, start + 103, 0);
    assert(event(&b, SC_EV_RESET, start + 104, 0).state == SC_LOCKED);
    puts("PASS  Clock wrap, expiry precedence and first cause");
    sc_core_t a;
    sc_init(&a, SC_MODE_A_HEARTBEAT, 100);
    sc_init(&b, SC_MODE_B_FRESHNESS, 100);
    sc_core_t *pair[] = {&a, &b};
    for (int i = 0; i < 2; ++i) {
        event(pair[i], SC_EV_SAMPLE, 0, 1);
        event(pair[i], SC_EV_RESET, 1, 0);
        assert(event(pair[i], SC_EV_START, 2, 0).allow);
        event(pair[i], SC_EV_ZONE_ENTRY, 3, 42);
    }
    assert(a.state == SC_RUNNING && b.state == SC_LOCKED && b.first_cause == SC_R_ZONE_ENTRY);
    event(&b, SC_EV_VISION_LOST, 4, 42);
    assert(b.first_cause == SC_R_ZONE_ENTRY && !event(&b, SC_EV_START, 5, 0).allow);
    event(&b, SC_EV_RESET, 6, 0);
    assert(event(&b, SC_EV_VISION_LOST, 7, 43).reason == SC_R_VISION_LOST);
    event(&b, SC_EV_RESET, 8, 0);
    assert(event(&b, SC_EV_ZONE_ENTRY, 100, 44).reason == SC_R_STALE);
    puts("PASS  Vision locks B, preserves first cause and respects sample expiry");
    return 0;
}
