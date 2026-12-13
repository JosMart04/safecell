/* Synthetic captures only. USR1 freezes the capture ID, USR2 restores it. */
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>
#include "sc_ipc.h"

static volatile sig_atomic_t frozen;

static void mode(int sig)
{
    frozen = sig == SIGUSR1;
}

int main(int argc, char **argv)
{
    uint32_t session = argc == 2 ? strtoul(argv[1], NULL, 10) : 1;
    if (argc > 2 || !session) return 2;
    signal(SIGUSR1, mode);
    signal(SIGUSR2, mode);
    int coid = name_open(SC_NAME, 0);
    if (coid == -1) {
        perror("connect");
        return 3;
    }
    status_t reply;
    request_t m = request(REGISTER);
    m.session = session;
    if (ask(coid, m, &reply)) {
        perror("register");
        return 3;
    }
    m.type = SAMPLE;
    m.value = 42;
    for (;;) {
        if (!frozen || !m.seq) {
            ++m.seq;
            m.time_ms = now_ms();
        }
        if (ask(coid, m, &reply)) {
            if (errno != ETIMEDOUT && errno != EINTR) return 3;
        } else if (reply.renew && (reply.session != session ||
                                   reply.seq != m.seq || reply.b != SC_RUNNING)) {
            return 4;
        }
        usleep(20000);
    }
}
