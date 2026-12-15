/* Q2 role enforcement and privilege transition, with Q1 decision marks.
 * Only this process owns the B decision. The history writer never waits
 * for a reader, allocates memory or writes to a file in the receive loop. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <signal.h>
#include <sched.h>
#include <secpol/secpol.h>
#include <sys/trace.h>
#include "sc_ipc.h"
#include "sc_pair.h"
#include "sc_fusion.h"

static pair_t pair;
static status_t state;
static record_t ring[SC_HISTORY];
static int source = -1;
static pid_t producer;
static secpol_permission_t *sample, *heartbeat, *command, *observe;
static secpol_permission_t *observation;
static int camera = -1;
static pid_t camera_pid;
static uint64_t vision_until;

static bool is_type(const char *expected)
{
    const char *name = secpol_get_type_name(NULL, secpol_type_id());
    return name && strcmp(name, expected) == 0;
}

static bool protect(void)
{
    if (!secpol_open(NULL, SECPOL_USE_AS_DEFAULT) && errno != EBUSY) return false;
    if (!is_type("sc_supervisor_t")) return false;
    sample = secpol_get_permission(NULL, "safecell", "sample", 0);
    heartbeat = secpol_get_permission(NULL, "safecell", "heartbeat", 0);
    command = secpol_get_permission(NULL, "safecell", "command", 0);
    observe = secpol_get_permission(NULL, "safecell", "observe", 0);
    if (state.vision != V_OFF) {
        observation = secpol_get_permission(NULL, "safecell", "observation", 0);
        if (!observation) return false;
    }
    return sample && heartbeat && command && observe &&
           secpol_transition_type(NULL, NULL, 0) == 0 && is_type("sc_supervisor_t__run");
}

static secpol_permission_t *permission(uint16_t type)
{
    switch (type) {
    case REGISTER: case SAMPLE: return sample;
    case HEARTBEAT: return heartbeat;
    case COMMAND: return command;
    case VISION: return observation;
    case STATUS: case HISTORY: return observe;
    default: return NULL;
    }
}

static void mark(int code, const sc_core_t *c, const char *cause)
{
    char label[112];
    snprintf(label, sizeof label, "SC %c -> %s/%s cause=%s", code == 10 ? 'B' : 'A',
             sc_state_name(c->state), sc_reason_name(c->reason), cause);
    TraceEvent(_NTO_TRACE_INSERTUSRSTREVENT, code, label);
}

static void refresh(uint64_t now)
{
    const sc_core_t *b = &pair.b;
    state.time_ms = now;
    state.a = pair.a.state;
    state.b = b->state;
    state.reason_a = pair.a.reason;
    state.reason = b->reason;
    state.first = b->first_cause;
    state.stop = b->estop_active;
    state.source_lost = b->source_lost;
    state.session = b->session;
    state.seq = b->last_seq;
    state.sample_age = sc_ref_age(b, (uint32_t)now);
    state.heartbeat_age = b->has_heartbeat ? (uint32_t)now - b->last_heartbeat_ms : UINT32_MAX;
    state.accepted = b->cnt.accepted;
    state.renew = 0;
}

static void feed(sc_event_t ev, uint64_t now, uint64_t capture, enum trigger trigger)
{
    /* Ticks from the native timer and checks triggered by incoming IPC
     * have the same core semantics but distinct evidence. */
    const char *cause = trigger == IPC_CHECK ? "ipc-check" :
        trigger == TIMER_PULSE ? "timer-pulse" : sc_event_name(ev.type);
    bool accepted = pair_step(&pair, ev, now, capture);
    if (state.b != pair.b.state || state.reason != pair.b.reason) {
        ++state.generation;
        mark(10, &pair.b, cause);
    }
    if (state.a != pair.a.state || state.reason_a != pair.a.reason) mark(11, &pair.a, cause);
    /* No external I/O here. The independent UI may disappear during a check. */
    if (ev.type == SC_EV_ZONE_ENTRY && state.b == SC_RUNNING &&
        pair.b.reason == SC_R_ZONE_ENTRY && state.response != R_CHECK) {
        state.response = R_CHECK;
        state.response_id = state.id + 1;
        state.deadline = now + 10000;
    } else if (ev.type == SC_EV_HELP) {
        if (state.response != R_CHECK) state.response_id = state.id + 1;
        state.response = R_HELP;
        state.deadline = 0;
    } else if (ev.type == SC_EV_CHECK_OK || ev.type == SC_EV_NO_REPLY) {
        state.response = ev.type == SC_EV_CHECK_OK ? R_CLOSED : R_TIMEOUT;
        state.deadline = 0;
    }
    refresh(now);
    if (ev.type == SC_EV_SAMPLE && !accepted) ++state.rejected;
    state.renew = accepted && state.b == SC_RUNNING;
    ++state.id;
    ring[(state.id - 1) % SC_HISTORY] = (record_t){state, ev, capture, trigger};
}

/* Only a fresh tracked hand outside the warning band admits a manual reset or start.
 * A brief missed detection cannot extend the last observation's deadline. */
static void expire_vision(uint64_t now, enum trigger trigger)
{
    if (state.response == R_CHECK && now >= state.deadline) {
        ++state.generation;
        feed((sc_event_t){.type=SC_EV_NO_REPLY}, now, 0, trigger);
    }
    if (vision_until && now >= vision_until) {
        vision_until = 0;
        state.vision = V_STALE;
        if (pair.b.state != SC_LOCKED)
            feed((sc_event_t){SC_EV_VISION_LOST, state.session, state.vision_capture, V_STALE}, now, 0, trigger);
    }
}

static int vision_input(request_t m, struct _msg_info *info, uint64_t now)
{
    if (m.session != state.session || !m.seq || m.value < V_TRACKED || m.value > V_REVERSAL ||
        !m.cursor || m.cursor > m.time_ms) return EINVAL;
    if (camera == -1) {
        if (state.vision_stream == UINT32_MAX) return EOVERFLOW;
        ++state.vision_stream;
        camera = info->scoid;
        camera_pid = info->pid;
        ++state.generation;
    }
    if (camera != info->scoid || camera_pid != info->pid) return EBUSY;
    if (m.seq <= state.vision_capture) return ESTALE;
    state.vision_capture = m.seq;
    state.vision = m.value;
    if (m.value == V_ENTRY) {
        vision_until = 0;
        if (pair.b.state != SC_LOCKED)
            feed((sc_event_t){SC_EV_ZONE_ENTRY, m.session, m.seq, m.value}, now, m.cursor, VISION_IPC);
    } else if (now - m.cursor >= SC_VISION_MS || m.value == V_STALE) {
        state.vision = V_STALE;
        vision_until = 0;
        if (pair.b.state != SC_LOCKED)
            feed((sc_event_t){SC_EV_VISION_LOST, m.session, m.seq, m.value}, now, m.cursor, VISION_IPC);
    } else if (m.value == V_REACH || m.value == V_REVERSAL) {
        vision_until = 0;
        if (pair.b.state != SC_LOCKED)
            feed((sc_event_t){m.value == V_REACH ? SC_EV_PAUSED_REACH : SC_EV_REVERSAL_REACH,
                              m.session, m.seq, m.value}, now, m.cursor, VISION_IPC);
    } else if (m.value == V_TRACKED || m.value == V_NEAR) {
        /* The previous QNX reply precedes acquisition of this frame. */
        vision_until = m.cursor + SC_VISION_MS;
    }
    return EOK;
}

static bool operator_action(int32_t action)
{
    return action == SC_EV_HELP || action == SC_EV_CHECK_OK ||
           action == SC_EV_RESET || action == SC_EV_START || action == SC_EV_ESTOP ||
           action == SC_EV_RELEASE || action == SC_EV_SESSION;
}

/* Kernel-supplied metadata from a successful request. No process polling
 * or additional messages in the receive loop. These are last-seen IDs. */
static void note(int index, const struct _msg_info *info)
{
    state.sender[index] = (last_sender_t){info->pid, info->priority};
}

static int handle(request_t m, struct _msg_info *info, uint64_t now)
{
    secpol_permission_t *need = permission(m.type);
    if (!need || m.version != SC_VERSION) return EPROTO;
    if (secpol_check_permission(info, secpol_type_id(), need) != 0) {
        ++state.denied;
        return EPERM;
    }
    if (m.type != SAMPLE && (!m.time_ms || m.time_ms > now ||
                              now - m.time_ms >= SC_TIMEOUT_MS)) return ETIMEDOUT;
    if (m.type == VISION) {
        int result = vision_input(m, info, now);
        if (result == EOK) {
            note(EYE, info);
            ++state.observations;
        }
        return result;
    }
    if (m.type != SAMPLE && m.type != COMMAND && (m.value || m.seq)) return EINVAL;
    if (m.type != COMMAND && m.type != HISTORY && m.cursor) return EINVAL;
    if (m.type != SAMPLE && m.type != COMMAND && m.type != REGISTER && m.session) return EINVAL;

    switch (m.type) {
    case REGISTER:
        if (m.session != state.session || state.source_lost) return ESTALE;
        if (source != -1) return EBUSY;
        source = info->scoid;
        producer = info->pid;
        break;
    case SAMPLE:
        if (info->scoid != source || info->pid != producer) return EPERM;
        if (!m.seq) return EINVAL;
        note(INPUT, info);
        feed((sc_event_t){SC_EV_SAMPLE, m.session, m.seq, m.value}, now, m.time_ms, INPUT_EVENT);
        break;
    case HEARTBEAT:
        note(BEAT, info);
        ++state.heartbeats;
        feed((sc_event_t){.type = SC_EV_HEARTBEAT}, now, 0, INPUT_EVENT);
        break;
    case COMMAND:
        if (!operator_action(m.value)) return EINVAL;
        if (m.session != state.session || m.cursor != state.generation) return ESTALE;
        bool open = state.response != R_IDLE && state.response != R_CLOSED;
        if ((m.value == SC_EV_HELP || m.value == SC_EV_CHECK_OK) &&
            (!observation || (m.value == SC_EV_CHECK_OK ? !open :
             (state.response == R_HELP || state.response == R_TIMEOUT)))) return EINVAL;
        if (open && (m.value == SC_EV_RESET || m.value == SC_EV_START)) return EAGAIN;
        if (observation && (m.value == SC_EV_RESET || m.value == SC_EV_START) &&
            (state.vision != V_TRACKED || !vision_until || source == -1 ||
             sc_ref_age(&pair.b, now) >= state.limit ||
             pair.b.state != (m.value == SC_EV_RESET ? SC_LOCKED : SC_READY))) return EAGAIN;
        if (m.value == SC_EV_SESSION) {
            if (source != -1 || !state.source_lost || m.seq <= state.session) return EINVAL;
        } else if (m.seq) return EINVAL;
        note(OPERATOR, info);
        ++state.generation;
        feed((sc_event_t){.type = m.value, .session = m.seq}, now, 0, INPUT_EVENT);
        break;
    case HISTORY:
        if (m.cursor > state.id) return ERANGE;
        note(READER, info);
        break;
    case STATUS:
        note(RESOURCE, info);
        break;
    }
    return EOK;
}

static void history(int rcvid, uint64_t cursor)
{
    page_t page = {0};
    if (state.id - cursor > SC_HISTORY) {
        page.skipped = state.id - cursor - SC_HISTORY;
        cursor = state.id - SC_HISTORY;
    }
    while (cursor < state.id && page.count < SC_PAGE) {
        page.rows[page.count++] = ring[cursor++ % SC_HISTORY];
    }
    MsgReply(rcvid, sizeof page, &page, sizeof page);
}

static void serve(int chid)
{
    for (;;) {
        union { request_t m; struct _pulse pulse; uint16_t type; } rx = {0};
        struct _msg_info info;
        int rcvid = MsgReceive(chid, &rx, sizeof rx, &info);
        uint64_t now = now_ms();
        if (rcvid == -1) {
            if (errno == EINTR) continue;
            return;
        }
        if (!rcvid) {
            expire_vision(now, rx.pulse.code == SC_TICK ? TIMER_PULSE : OTHER_PULSE);
            if (rx.pulse.code == SC_TICK) {
                ++state.ticks;
                feed((sc_event_t){.type = SC_EV_TICK}, now, 0, TIMER_PULSE);
            } else if (rx.pulse.code == _PULSE_CODE_DISCONNECT) {
                ++state.detachments;
                if (camera == rx.pulse.scoid) {
                    camera = -1;
                    ++state.generation;
                    state.vision = V_WAIT;
                    vision_until = 0;
                    if (pair.b.state != SC_LOCKED)
                        feed((sc_event_t){SC_EV_VISION_LOST, state.session, state.vision_capture, V_WAIT}, now, 0, DISCONNECT_PULSE);
                    state.vision_capture = 0;
                }
                if (source == rx.pulse.scoid) {
                    source = -1;
                    ++state.lost;
                    feed((sc_event_t){.type = SC_EV_SOURCE_LOST}, now, 0, DISCONNECT_PULSE);
                }
                ConnectDetach(rx.pulse.scoid);
            }
            continue;
        }
        if (rx.type == _IO_CONNECT) {
            MsgReply(rcvid, EOK, NULL, 0);
            continue;
        }
        ssize_t reply = rx.type == HISTORY ? sizeof(page_t) : sizeof(status_t);
        ++state.requests;
        if (info.msglen != sizeof(request_t) || info.srcmsglen != sizeof(request_t) ||
            info.dstmsglen != reply) {
            ++state.malformed;
            MsgError(rcvid, EMSGSIZE);
            continue;
        }
        /* A query must never return an expired permit, even if a pulse is pending. */
        expire_vision(now, IPC_CHECK);
        if ((pair.b.state != SC_LOCKED && sc_ref_age(&pair.b, now) >= state.limit) ||
            (pair.a.state != SC_LOCKED && sc_ref_age(&pair.a, now) >= state.limit)) {
            feed((sc_event_t){.type = SC_EV_TICK}, now, 0, IPC_CHECK);
        }
        refresh(now);
        int error = handle(rx.m, &info, now);
        if (error) {
            if (error == EPROTO || error == EINVAL) ++state.malformed;
            MsgError(rcvid, error);
        } else if (rx.type == HISTORY) {
            history(rcvid, rx.m.cursor);
        } else {
            MsgReply(rcvid, sizeof state, &state, sizeof state);
        }
    }
}

int main(int argc, char **argv)
{
    long limit = SC_DEFAULT_STALE_MS;
    if (argc == 4 && !strcmp(argv[3], "--supervised")) {
        state.vision = V_WAIT;
        --argc;
    }
    if (argc == 3 && !strcmp(argv[1], "-S")) {
        char *end;
        limit = strtol(argv[2], &end, 10);
        if (*end || limit < 10 || limit > 60000) return 2;
    } else if (argc != 1) return 2;
    pair_init(&pair, limit);
    state.limit = limit;
    state.generation = now_ms();
    struct sched_param param;
    if (sched_getparam(0, &param) == -1) return 1;
    state.sender[SELF] = (last_sender_t){getpid(), param.sched_priority};
    refresh(now_ms());

    /* Omitting _NTO_CHF_UNBLOCK lets a sender time out independently even
     * when the receiver has already taken its request and then stalls. */
    int chid = ChannelCreate(_NTO_CHF_DISCONNECT | _NTO_CHF_COID_DISCONNECT);
    dispatch_t *dpp = chid == -1 ? NULL : dispatch_create_channel(chid, 0);
    if (!dpp || !name_attach(dpp, SC_NAME, 0)) {
        perror("channel registration");
        return 1;
    }
    int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    struct sigevent pulse;
    SIGEV_PULSE_INIT(&pulse, coid, 25, SC_TICK, 0);
    struct itimerspec interval = {{0, 10000000}, {0, 10000000}};
    timer_t timer;
    if (coid == -1 || timer_create(CLOCK_MONOTONIC, &pulse, &timer) == -1 ||
        timer_settime(timer, 0, &interval, NULL) == -1) {
        perror("monotonic timer");
        return 1;
    }
    if (!protect()) {
        fputs("Required SafeCell policy or transition unavailable\n", stderr);
        return 1;
    }
    puts("sc_supervisor_t -> sc_supervisor_t__run");
    fflush(stdout);
    serve(chid);
    return 1;
}
