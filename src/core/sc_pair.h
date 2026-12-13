/* H2 events use the same monotonic clock for capture and delivery.
 * The immutable H1 core still checks expiry before accepting an event. */
#ifndef SC_PAIR_H
#define SC_PAIR_H
#include "sc_core.h"

typedef struct {
    sc_core_t a, b;
    uint64_t capture;
} pair_t;

static inline void pair_init(pair_t *p, uint32_t limit)
{
    sc_init(&p->a, SC_MODE_A_HEARTBEAT, limit);
    sc_init(&p->b, SC_MODE_B_FRESHNESS, limit);
    p->capture = 0;
}

static inline bool pair_step(pair_t *p, sc_event_t event, uint64_t time_ms, uint64_t captured)
{
    uint32_t before = p->b.cnt.accepted;
    /* New transport IDs cannot freshen an old capture. Deliver a bad
     * frame to both policies so any pending expiry still runs first. */
    if (event.type == SC_EV_SAMPLE &&
        (!captured || captured > time_ms || time_ms - captured >= p->b.stale_ms ||
         (p->b.has_sample && captured < p->capture) ||
         (p->b.has_sample && captured == p->capture && event.seq > p->b.last_seq))) {
        event.type = SC_EV_BAD_FRAME;
    }
    sc_step(&p->b, &event, (uint32_t)time_ms);
    sc_step(&p->a, &event, (uint32_t)time_ms);
    if (before == p->b.cnt.accepted) return false;
    p->capture = captured;
    p->a.last_sample_ms = p->b.last_sample_ms = (uint32_t)captured;
    return true;
}
#endif
