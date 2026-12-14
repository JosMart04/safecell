/* Same state machine on the host, QNX test runner and ESP32. */
#include "board.h"

void board_init(board_t *b, uint32_t boot, uint32_t response, uint32_t lease)
{
    *b = (board_t){.boot=boot, .epoch=1, .response_ms=response, .lease_ms=lease};
    if (!boot || !response || response >= lease || lease >= INT32_MAX) b->state = EXHAUSTED;
}

static void fence(board_t *b, unsigned cause)
{
    b->state = ++b->epoch ? cause : EXHAUSTED;
}

void tick(board_t *b, uint32_t now, bool stop, bool photo)
{
    b->photo = photo;
    if (b->state == EXHAUSTED) return;
    /* Detect a stalled local loop before processing queued traffic on resume. */
    if (b->state == ACTIVE &&
        (now-b->since >= b->lease_ms || now-b->last_tick >= b->response_ms)) {
        ++b->expiries;
        fence(b, EXPIRED);
    }
    b->last_tick = now;
    if (stop && !b->stop) fence(b, STOPPED);
    b->stop = stop;
}

int receive(board_t *b, uint32_t now, frame_t f, char *reply)
{
    tick(b, now, b->stop, b->photo);
    uint32_t session = f.v[0];
    if (!session || b->state == EXHAUSTED) goto rejected;
    if (f.type == 'Q' && f.v[1]) {
        if (!++b->seq) {
            b->state = EXHAUSTED;
            goto rejected;
        }
        b->recent[b->seq % SC_WINDOW] = (sample_t){b->seq, now, session, b->epoch};
        return encode(reply, (frame_t){'S', {session, f.v[1], b->boot, b->epoch, b->seq,
                                            now, b->stop, b->photo, b->state == ACTIVE, b->state}});
    }
    uint32_t seq = f.v[3];
    sample_t s = b->recent[seq % SC_WINDOW];
    if (b->stop || f.v[1] != b->boot || f.v[2] != b->epoch || s.epoch != b->epoch ||
        s.session != session || s.seq != seq || seq <= b->ack || now-s.time >= b->response_ms)
        goto rejected;
    if (f.type == 'R') {
        /* A local trip retires the whole session, even for a valid new revoke. */
        if (session < b->session || ((b->state == EXPIRED || b->state == STOPPED)
                                      && session == b->session)) goto rejected;
        if (b->state != ARMED || b->session != session) fence(b, ARMED);
        b->session = session;
    } else if (f.type == 'P' && session == b->session &&
               (b->state == ARMED || b->state == ACTIVE)) {
        b->since = s.time;
        b->state = ACTIVE;
    } else goto rejected;
    b->ack = seq;
    return 0;
rejected:
    ++b->rejected;
    return -1;
}
