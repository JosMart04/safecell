/* Local QNX x86_64 ABI. Each request has one canonical length. */
#ifndef SC_IPC_H
#define SC_IPC_H

#include <errno.h>
#include <stdint.h>
#include <sys/dispatch.h>
#include <sys/neutrino.h>
#include <time.h>
#include "sc_core.h"

#define SC_NAME "safecell"
#define SC_STATUS_PATH "/dev/safecell/status"
#define SC_VERSION 3
#define SC_TIMEOUT_MS 80u
#define SC_PAGE 32
#define SC_HISTORY 8192
#define SC_TICK (_PULSE_CODE_MINAVAIL + 1)

enum { REGISTER = _IO_MAX + 1, SAMPLE, HEARTBEAT, COMMAND, STATUS, HISTORY, VISION };
enum { V_OFF, V_WAIT, V_TRACKED, V_NEAR, V_ENTRY, V_UNCERTAIN, V_STALE, V_REACH, V_REVERSAL };
enum { R_IDLE, R_CHECK, R_HELP, R_TIMEOUT, R_CLOSED };
enum { SELF, INPUT, BEAT, EYE, OPERATOR, READER, RESOURCE, ROLE_COUNT };
typedef struct { int32_t pid; int16_t priority; } last_sender_t;

typedef struct {
    uint16_t type, version;
    uint32_t session, seq;
    int32_t value;
    uint64_t time_ms, cursor;
} request_t;

typedef struct {
    uint64_t id, time_ms;
    uint32_t session, seq, sample_age, heartbeat_age, limit;
    uint32_t accepted, rejected, denied, malformed, ticks, lost;
    uint8_t a, b, reason_a, reason, first, stop, renew, source_lost;
    uint64_t generation, response_id, deadline;
    uint32_t response;
    uint32_t vision, vision_capture, vision_stream;
    uint32_t requests, heartbeats, observations, detachments;
    last_sender_t sender[ROLE_COUNT];
} status_t;

enum trigger { INPUT_EVENT, IPC_CHECK, TIMER_PULSE, DISCONNECT_PULSE, VISION_IPC, OTHER_PULSE };
typedef struct {
    status_t status;
    sc_event_t event;
    uint64_t capture_ms;
    enum trigger trigger;
} record_t;

typedef struct {
    uint32_t count, skipped;
    record_t rows[SC_PAGE];
} page_t;

static inline uint64_t now_ms(void)
{
    struct timespec t;
    clock_gettime(CLOCK_MONOTONIC, &t);
    return (uint64_t)t.tv_sec * 1000 + t.tv_nsec / 1000000;
}

static inline request_t request(uint16_t type)
{
    return (request_t){.type = type, .version = SC_VERSION, .time_ms = now_ms()};
}

/* No automatic retries for commands or samples. Discard late replies. */
static inline int exchange(int coid, const void *m, size_t len, void *out, size_t size)
{
    uint64_t ns = SC_TIMEOUT_MS * 1000000ull;
    uint64_t start = now_ms();
    if (TimerTimeout(CLOCK_MONOTONIC, _NTO_TIMEOUT_SEND | _NTO_TIMEOUT_REPLY,
                     NULL, &ns, NULL) == -1) return -1;
    int rc = MsgSend(coid, m, len, out, size);
    if (rc == -1) return -1;
    if (now_ms() - start >= SC_TIMEOUT_MS) {
        errno = ETIMEDOUT;
        return -1;
    }
    if (rc != (int)size) {
        errno = EPROTO;
        return -1;
    }
    return 0;
}

static inline int ask(int coid, request_t m, status_t *out)
{
    return exchange(coid, &m, sizeof m, out, sizeof *out);
}
#endif
