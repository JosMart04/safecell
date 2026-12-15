#include "board.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>

static board_t b;
static char buf[SC_LINE];

static frame_t sample(uint32_t now, uint32_t session)
{
    int n = receive(&b, now, (frame_t){'Q', {session, 17}}, buf);
    assert(n > 0);
    line_t line = {0};
    frame_t f;
    for (int i=0; i<n; i++) assert(decode(&line, buf[i], &f) == (i == n-1));
    assert(f.type == 'S' && f.v[5] == now && f.v[1] == 17 && f.v[7] == b.photo);
    return (frame_t){'P', {session, f.v[2], f.v[3], f.v[4]}};
}

static void arm(uint32_t now, uint32_t session)
{
    frame_t r = sample(now, session);
    r.type = 'R';
    assert(receive(&b, now, r, buf) == 0 && b.state == ARMED);
}

int main(void)
{
    board_init(&b, 1, SC_RESPONSE, SC_LEASE);
    assert(!b.alarm);
    assert(receive(&b, 0, sample(0,1), buf) < 0 && b.state == DISABLED);
    arm(1,1);
    frame_t a = sample(2,1);
    assert(receive(&b, 152, a, buf) < 0 && b.state == ARMED);
    frame_t p = sample(155,1);
    assert(!receive(&b, 304, p, buf) && b.state == ACTIVE);
    assert(receive(&b, 304, p, buf) < 0);
    frame_t old = sample(399,1);
    old.type = 'R';
    tick(&b,404,false,true);
    assert(b.state == ACTIVE);
    assert(receive(&b,405,old,buf) < 0 && b.state == EXPIRED);
    old = sample(406,1);
    old.type = 'R';
    assert(b.alarm);
    board_t copy = b;
    tick(&copy, 1905, false, false);
    assert(!copy.alarm);
    assert(receive(&b,407,old,buf) < 0);
    arm(408,2);
    p = sample(409,2);
    ++p.v[1];
    assert(receive(&b,410,p,buf) < 0);
    for (int i=0; i<SC_WINDOW; i++) sample(411+i,2);
    --p.v[1];
    assert(receive(&b,421,p,buf) < 0);
    assert(receive(&b,422,sample(422,1),buf) < 0);
    assert(!receive(&b,423,sample(423,2),buf));
    tick(&b,424,true,false);
    assert(b.state == STOPPED && receive(&b,425,sample(425,2),buf) < 0);
    tick(&b,426,false,false);
    arm(427,3);
    p = sample(428,3);
    board_init(&b, 2, SC_RESPONSE, SC_LEASE);
    assert(receive(&b,430,p,buf) < 0);
    arm(UINT32_MAX-2,1);
    assert(!receive(&b,0,sample(UINT32_MAX-1,1),buf));
    tick(&b,120,false,false);
    tick(&b,248,false,false);
    assert(b.state == EXPIRED);
    arm(249,2);
    assert(!receive(&b,250,sample(250,2),buf));
    tick(&b,400,false,false);
    assert(b.state == EXPIRED);
    b.seq = UINT32_MAX;
    assert(receive(&b,250,(frame_t){'Q',{1,1}},buf) < 0 && b.state == EXHAUSTED);
    board_init(&b, 1, 0, 0);
    assert(b.state == EXHAUSTED);

    line_t line = {0};
    frame_t f;
    int n = encode(buf,p);
    buf[2] ^= 1;
    for (int i=0; i<n; i++) assert(decode(&line,buf[i],&f) == (i==n-1?-1:0));
    for (int i=0; i<300; i++) assert(!decode(&line,'0',&f));
    assert(decode(&line,'\n',&f) < 0);
    assert(!encode(buf,(frame_t){'X',{0}}));
    puts("PASS controller frames, age, session, stop, replay, expiry, wrap and exhaustion");
}
