/*
 * SafeCell decision core (lab prototype).
 *
 * Pure C99, no OS calls: the caller injects time (milliseconds, monotonic, wrap-safe).
 * The same code runs in the host replay tool, in the QNX replay tool and inside the
 * QNX supervisor process with a real CLOCK_MONOTONIC.
 *
 * Mode B ("freshness") is the SafeCell rule: permission depends on the age of the last
 * *accepted* sample (current session, strictly increasing seq).
 * Mode A ("heartbeat only") is a control used for comparison: any heartbeat or any sample
 * frame of the current session keeps it alive, regardless of seq. Mode A must never drive
 * a physical output.
 */
#ifndef SC_CORE_H
#define SC_CORE_H

#include <stdbool.h>
#include <stdint.h>

typedef enum { SC_LOCKED = 0, SC_READY, SC_RUNNING } sc_state_t;

typedef enum {
    SC_R_OK = 0,
    SC_R_BOOT,
    SC_R_STALE,
    SC_R_ESTOP,
    SC_R_REVERSE,
    SC_R_SOURCE_LOST,
    SC_R_SESSION,
    SC_R_ZONE_ENTRY,
    SC_R_VISION_LOST,
    SC_R_PAUSED_REACH, SC_R_REVERSAL_REACH, SC_R_HELP
} sc_reason_t;

typedef enum {
    SC_EV_SAMPLE = 0,
    SC_EV_HEARTBEAT,
    SC_EV_TICK,
    SC_EV_RESET,
    SC_EV_START,
    SC_EV_ESTOP,
    SC_EV_RELEASE,
    SC_EV_REVERSE,
    SC_EV_SOURCE_LOST,
    SC_EV_SESSION,
    SC_EV_BAD_FRAME,
    SC_EV_UI_DOWN,
    SC_EV_ZONE_ENTRY,
    SC_EV_VISION_LOST,
    SC_EV_PAUSED_REACH, SC_EV_REVERSAL_REACH,
    SC_EV_HELP, SC_EV_CHECK_OK, SC_EV_NO_REPLY,
    SC_EV_COUNT
} sc_event_type_t;

typedef enum { SC_MODE_A_HEARTBEAT = 0, SC_MODE_B_FRESHNESS } sc_mode_t;

typedef struct {
    sc_event_type_t type;
    uint32_t session; /* SAMPLE, SESSION */
    uint32_t seq;     /* SAMPLE */
    int32_t value;    /* SAMPLE */
} sc_event_t;

typedef struct {
    sc_state_t state;
    sc_reason_t reason;
    bool allow;
    bool changed; /* state or reason changed during this step */
} sc_output_t;

typedef struct {
    uint32_t accepted;
    uint32_t rejected_session;
    uint32_t rejected_seq;
    uint32_t rejected_source;
    uint32_t stale_trips;
} sc_counters_t;

typedef struct {
    sc_mode_t mode;
    uint32_t stale_ms;

    sc_state_t state;
    sc_reason_t reason;
    sc_reason_t first_cause; /* cause of the first lock after the last RUNNING */

    uint32_t session;
    bool has_sample;
    uint32_t last_sample_ms;
    uint32_t last_seq;
    int32_t last_value;

    bool has_alive; /* mode A reference */
    uint32_t last_alive_ms;

    bool has_heartbeat; /* informational in mode B */
    uint32_t last_heartbeat_ms;

    bool estop_active;
    bool source_lost;

    sc_counters_t cnt;
} sc_core_t;

#define SC_DEFAULT_STALE_MS 100u

void sc_init(sc_core_t *c, sc_mode_t mode, uint32_t stale_ms);
sc_output_t sc_step(sc_core_t *c, const sc_event_t *ev, uint32_t now_ms);

/* Age in ms of the reference that governs freshness for this mode; UINT32_MAX if none. */
uint32_t sc_ref_age(const sc_core_t *c, uint32_t now_ms);

const char *sc_state_name(sc_state_t s);
const char *sc_reason_name(sc_reason_t r);
const char *sc_event_name(sc_event_type_t e);
int sc_event_from_name(const char *name, sc_event_type_t *out); /* 0 on success */

#endif
