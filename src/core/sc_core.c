/* SafeCell decision core (lab prototype). See sc_core.h. */
#include "sc_core.h"

#include <string.h>

static const char *const state_names[] = {"LOCKED", "READY", "RUNNING"};
static const char *const reason_names[] = {"OK", "BOOT", "STALE", "ESTOP", "REVERSE", "SOURCE_LOST",
                                          "SESSION", "ZONE_ENTRY", "VISION_LOST", "PAUSED_REACH", "REVERSAL_REACH", "HELP"};
static const char *const event_names[SC_EV_COUNT] = {
    "SAMPLE", "HEARTBEAT", "TICK", "RESET", "START", "ESTOP",
    "RELEASE", "REVERSE", "SOURCE_LOST", "SESSION", "BAD_FRAME", "UI_DOWN",
    "ZONE_ENTRY", "VISION_LOST", "PAUSED_REACH", "REVERSAL_REACH", "HELP", "CHECK_OK", "NO_REPLY"};

const char *sc_state_name(sc_state_t s) { return (unsigned)s < 3u ? state_names[s] : "?"; }
const char *sc_reason_name(sc_reason_t r) {
    return (unsigned)r < sizeof reason_names / sizeof *reason_names ? reason_names[r] : "?";
}
const char *sc_event_name(sc_event_type_t e) { return (unsigned)e < SC_EV_COUNT ? event_names[e] : "?"; }

int sc_event_from_name(const char *name, sc_event_type_t *out)
{
    for (int i = 0; i < SC_EV_COUNT; i++) {
        if (strcmp(name, event_names[i]) == 0) {
            *out = (sc_event_type_t)i;
            return 0;
        }
    }
    return -1;
}

void sc_init(sc_core_t *c, sc_mode_t mode, uint32_t stale_ms)
{
    memset(c, 0, sizeof(*c));
    c->mode = mode;
    c->stale_ms = stale_ms ? stale_ms : SC_DEFAULT_STALE_MS;
    c->state = SC_LOCKED;
    c->reason = SC_R_BOOT;
    c->first_cause = SC_R_BOOT;
    c->session = 1;
}

uint32_t sc_ref_age(const sc_core_t *c, uint32_t now_ms)
{
    if (c->mode == SC_MODE_B_FRESHNESS) {
        return c->has_sample ? (uint32_t)(now_ms - c->last_sample_ms) : UINT32_MAX;
    }
    return c->has_alive ? (uint32_t)(now_ms - c->last_alive_ms) : UINT32_MAX;
}

static bool is_fresh(const sc_core_t *c, uint32_t now_ms)
{
    return sc_ref_age(c, now_ms) < c->stale_ms;
}

static void lock(sc_core_t *c, sc_reason_t why)
{
    if (c->state != SC_LOCKED) {
        c->first_cause = why;
    }
    c->state = SC_LOCKED;
    c->reason = why;
}

static void on_sample(sc_core_t *c, const sc_event_t *ev, uint32_t now_ms)
{
    if (c->source_lost) {
        c->cnt.rejected_source++;
        return;
    }
    if (ev->session != c->session) {
        c->cnt.rejected_session++;
        return;
    }
    /* Mode A only checks that the frame arrived for this session. */
    c->has_alive = true;
    c->last_alive_ms = now_ms;

    /* last_seq starts at 0 per session, so seq 0, duplicates and older frames are all rejected. */
    if (ev->seq <= c->last_seq) {
        c->cnt.rejected_seq++;
        return;
    }
    c->has_sample = true;
    c->last_sample_ms = now_ms;
    c->last_seq = ev->seq;
    c->last_value = ev->value;
    c->cnt.accepted++;
}

sc_output_t sc_step(sc_core_t *c, const sc_event_t *ev, uint32_t now_ms)
{
    const sc_state_t s0 = c->state;
    const sc_reason_t r0 = c->reason;

    /* Rule 3: expiry is evaluated before the event and wins over a sample arriving now. */
    if ((c->state == SC_READY || c->state == SC_RUNNING) && !is_fresh(c, now_ms)) {
        lock(c, SC_R_STALE);
        c->cnt.stale_trips++;
    }

    switch (ev->type) {
    case SC_EV_SAMPLE:
        on_sample(c, ev, now_ms);
        break;
    case SC_EV_HEARTBEAT:
        c->has_heartbeat = true;
        c->last_heartbeat_ms = now_ms;
        if (c->mode == SC_MODE_A_HEARTBEAT) {
            c->has_alive = true;
            c->last_alive_ms = now_ms;
        }
        break;
    case SC_EV_RESET:
        if (c->state == SC_LOCKED && !c->estop_active && !c->source_lost && is_fresh(c, now_ms)) {
            c->state = SC_READY;
            c->reason = SC_R_OK;
        }
        break;
    case SC_EV_START:
        if (c->state == SC_READY) {
            c->state = SC_RUNNING;
            c->reason = SC_R_OK;
        }
        break;
    case SC_EV_ESTOP:
        c->estop_active = true;
        lock(c, SC_R_ESTOP);
        break;
    case SC_EV_RELEASE:
        c->estop_active = false; /* releasing never re-arms by itself */
        break;
    case SC_EV_REVERSE:
        lock(c, SC_R_REVERSE);
        break;
    case SC_EV_CHECK_OK:
    case SC_EV_NO_REPLY:
        break;
    case SC_EV_HELP:
        if (c->state != SC_LOCKED) lock(c, SC_R_HELP);
        break;
    case SC_EV_PAUSED_REACH:
    case SC_EV_REVERSAL_REACH:
    case SC_EV_ZONE_ENTRY:
    case SC_EV_VISION_LOST:
        /* A remains a heartbeat-only comparison. Preserve an earlier lock. */
        if (c->mode == SC_MODE_B_FRESHNESS && c->state != SC_LOCKED)
            lock(c, ev->type == SC_EV_PAUSED_REACH ? SC_R_PAUSED_REACH :
                    ev->type == SC_EV_REVERSAL_REACH ? SC_R_REVERSAL_REACH :
                    ev->type == SC_EV_ZONE_ENTRY ? SC_R_ZONE_ENTRY : SC_R_VISION_LOST);
        break;
    case SC_EV_SOURCE_LOST:
        c->source_lost = true;
        lock(c, SC_R_SOURCE_LOST);
        break;
    case SC_EV_SESSION:
        c->session = ev->session;
        c->has_sample = false;
        c->last_seq = 0;
        c->has_alive = false;
        c->source_lost = false; /* a new explicit session is the only way back */
        lock(c, SC_R_SESSION);
        break;
    case SC_EV_TICK:
    case SC_EV_BAD_FRAME:
    case SC_EV_UI_DOWN:
    default:
        break;
    }

    sc_output_t out;
    out.state = c->state;
    out.reason = c->reason;
    out.allow = (c->state == SC_RUNNING);
    out.changed = (c->state != s0) || (c->reason != r0);
    return out;
}
