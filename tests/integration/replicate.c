/* Independent process. Receive only the native inputs, emit both decisions. */
#include <inttypes.h>
#include <stdio.h>
#include <string.h>
#include "sc_pair.h"

int main(void)
{
    pair_t pair;
    uint32_t limit;
    if (scanf("%" SCNu32, &limit) != 1 || !limit) return 2;
    pair_init(&pair, limit);
    char event[32];
    sc_event_t ev;
    uint64_t ms, capture;
    while (scanf("%" SCNu64 " %" SCNu64 " %31s %" SCNu32 " %" SCNu32 " %" SCNd32,
                 &ms, &capture, event, &ev.session, &ev.seq, &ev.value) == 6) {
        if (!strcmp(event, "IPC_CHECK")) ev.type = SC_EV_TICK;
        else if (sc_event_from_name(event, &ev.type)) return 2;
        bool fresh = pair_step(&pair, ev, ms, capture);
        printf("%s %s %s %s %s %u %u %d %d\n",
               sc_state_name(pair.a.state), sc_reason_name(pair.a.reason),
               sc_state_name(pair.b.state), sc_reason_name(pair.b.reason),
               sc_reason_name(pair.b.first_cause), pair.b.session, pair.b.last_seq,
               pair.b.state == SC_RUNNING, fresh && pair.b.state == SC_RUNNING);
    }
    return feof(stdin) ? 0 : 2;
}
