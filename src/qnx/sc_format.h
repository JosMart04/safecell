#ifndef SC_FORMAT_H
#define SC_FORMAT_H
#include <stdio.h>
#include <inttypes.h>
#include "sc_ipc.h"

/* One JSON object per line. Null means that the source has no reference. */
static inline int format(char *buf, size_t size, const status_t *s, const record_t *r)
{
    char sample[16] = "null", hb[16] = "null";
    static const char *const vision[] = {"OFF", "WAITING", "TRACKED", "WARNING", "ENTRY", "UNCERTAIN", "STALE", "PAUSED_REACH", "REVERSAL_REACH"};
    static const char *const response[] = {"IDLE", "CHECK", "HELP", "NO_REPLY", "CLOSED"};
    static const char *const triggers[] = {"IPC", "IPC_CHECK", "TIMER_PULSE", "DISCONNECT_PULSE", "VISION_IPC", "OTHER_PULSE"};
    if (s->sample_age != UINT32_MAX) snprintf(sample, sizeof sample, "%u", s->sample_age);
    if (s->heartbeat_age != UINT32_MAX) snprintf(hb, sizeof hb, "%u", s->heartbeat_age);
    return snprintf(buf, size,
        "{\"id\":%" PRIu64 ",\"ms\":%" PRIu64 ",\"session\":%u,\"seq\":%u,"
        "\"a\":\"%s\",\"a_reason\":\"%s\",\"b\":\"%s\",\"reason\":\"%s\","
        "\"first\":\"%s\",\"permit\":%d,\"renew\":%u,\"stop\":%u,\"lost\":%u,"
        "\"sample\":%s,\"heartbeat\":%s,\"limit\":%u,\"accepted\":%u,\"rejected\":%u,"
        "\"denied\":%u,\"malformed\":%u,\"ticks\":%u,\"disconnects\":%u,"
        "\"event\":\"%s\",\"event_session\":%u,\"event_seq\":%u,\"value\":%d,"
        "\"capture\":%" PRIu64 ",\"generation\":%" PRIu64 ",\"vision\":\"%s\",\"vision_capture\":%u,"
        "\"vision_stream\":%u,\"trigger\":\"%s\","
        "\"response\":\"%s\",\"response_id\":%" PRIu64 ",\"deadline\":%" PRIu64 ","
        "\"requests\":%u,\"heartbeats\":%u,\"observations\":%u,\"detachments\":%u,"
        "\"senders\":[[%d,%d],[%d,%d],[%d,%d],[%d,%d],[%d,%d],[%d,%d],[%d,%d]]}\n",
        s->id, s->time_ms, s->session, s->seq, sc_state_name(s->a), sc_reason_name(s->reason_a),
        sc_state_name(s->b), sc_reason_name(s->reason), sc_reason_name(s->first),
        s->b == SC_RUNNING, s->renew, s->stop, s->source_lost, sample, hb, s->limit,
        s->accepted, s->rejected, s->denied, s->malformed, s->ticks, s->lost,
        r ? (r->trigger == IPC_CHECK && r->event.type == SC_EV_TICK ? "IPC_CHECK" :
             sc_event_name(r->event.type)) : "STATUS",
        r ? r->event.session : 0,
        r ? r->event.seq : 0, r ? r->event.value : 0, r ? r->capture_ms : 0,
        s->generation, vision[s->vision], s->vision_capture, s->vision_stream,
        r ? triggers[r->trigger] : "STATUS",
        response[s->response], s->response_id, s->deadline,
        s->requests, s->heartbeats, s->observations, s->detachments,
        s->sender[SELF].pid, s->sender[SELF].priority,
        s->sender[INPUT].pid, s->sender[INPUT].priority,
        s->sender[BEAT].pid, s->sender[BEAT].priority,
        s->sender[EYE].pid, s->sender[EYE].priority,
        s->sender[OPERATOR].pid, s->sender[OPERATOR].priority,
        s->sender[READER].pid, s->sender[READER].priority,
        s->sender[RESOURCE].pid, s->sender[RESOURCE].priority);
}
#endif
