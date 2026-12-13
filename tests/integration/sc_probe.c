/* Test-only clients. No test hooks are compiled into the supervisor. */
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <stdlib.h>
#include <string.h>
#include <sys/trace.h>
#include <unistd.h>
#include "sc_ipc.h"
#include <stdio.h>

#define CHECK(expr) do { if (!(expr)) { \
    fprintf(stderr, "check failed at line %d, errno=%d\n", __LINE__, errno); return 1; \
} } while (0)

static int chid;
static void *stall(void *arg)
{
    (void)arg;
    request_t rx;
    int id = MsgReceive(chid, &rx, sizeof rx, NULL);
    if (id == -1) return NULL;
    usleep(300000);
    if (MsgReply(id, 0, NULL, 0) != -1) return NULL;
    return &chid;
}

static int deadlines(void)
{
    chid = ChannelCreate(_NTO_CHF_PRIVATE);
    CHECK(chid != -1);
    int coid = ConnectAttach(0, 0, chid, _NTO_SIDE_CHANNEL, 0);
    CHECK(coid != -1);
    status_t st;
    CHECK(ask(coid, request(STATUS), &st) && errno == ETIMEDOUT);
    pthread_t thread;
    CHECK(!pthread_create(&thread, NULL, stall, NULL));
    CHECK(ask(coid, request(STATUS), &st) && errno == ETIMEDOUT);
    void *result;
    CHECK(!pthread_join(thread, &result) && result);
    puts("PASS SEND and REPLY deadlines, late reply rejected");
    return 0;
}

static int readers(void)
{
    char a[1024] = {0}, b[1024] = {0};
    int first = open(SC_STATUS_PATH, O_RDONLY);
    CHECK(first >= 0 && read(first, a, 1) == 1);
    usleep(100000);
    int second = open(SC_STATUS_PATH, O_RDONLY);
    CHECK(second >= 0 && read(second, b, sizeof b - 1) > 0);
    CHECK(read(first, a + 1, sizeof a - 2) > 0);
    CHECK(!strncmp(a, "{\"id\":", 6) && !strncmp(b, "{\"id\":", 6));
    CHECK(strtoull(a + 6, NULL, 10) < strtoull(b + 6, NULL, 10));
    puts("PASS interleaved status reads");
    return 0;
}

static int contract(int c)
{
    status_t st;
    request_t m = request(STATUS);
    char data[sizeof m + 1] = {0};
    memcpy(data, &m, sizeof m);
    CHECK(exchange(c, data, sizeof m - 1, &st, sizeof st) && errno == EMSGSIZE);
    CHECK(exchange(c, data, sizeof data, &st, sizeof st) && errno == EMSGSIZE);
    CHECK(exchange(c, data, sizeof m, &st, 1) && errno == EMSGSIZE);
    m.version++;
    CHECK(ask(c, m, &st) && errno == EPROTO);
    CHECK(ask(c, request(HISTORY + 1), &st) && errno == EPROTO);
    CHECK(!ask(c, request(STATUS), &st));
    m = request(COMMAND);
    m.cursor = st.generation;
    m.session = st.session;
    m.value = SC_EV_TICK;
    CHECK(ask(c, m, &st) && errno == EINVAL);
    m.value = SC_EV_SAMPLE;
    CHECK(ask(c, m, &st) && errno == EINVAL);
    m.value = SC_EV_RELEASE;
    m.session++;
    CHECK(ask(c, m, &st) && errno == ESTALE);
    m.session--;
    m.time_ms -= 500;
    CHECK(ask(c, m, &st) && errno == ETIMEDOUT);
    m.time_ms = now_ms();
    CHECK(!ask(c, m, &st));
    CHECK(ask(c, m, &st) && errno == ESTALE);
    puts("PASS IPC length, version, kind, whitelist, session, deadline and replay");
    return 0;
}

static int samples(int c)
{
    status_t st;
    request_t m = request(REGISTER);
    m.session = 1;
    CHECK(!ask(c, m, &st));
    m.type = SAMPLE;
    m.seq = 5;
    for (int i = 0; i < 200; i++) {
        m.time_ms = now_ms();
        ++m.seq;
        CHECK(!ask(c, m, &st));
        if (st.renew) break;
        usleep(20000);
    }
    CHECK(st.renew && st.b == SC_RUNNING);
    CHECK(!ask(c, m, &st) && !st.renew && st.b == SC_RUNNING);
    --m.seq;
    CHECK(!ask(c, m, &st) && !st.renew);
    m.seq += 2;
    ++m.session;
    CHECK(!ask(c, m, &st) && !st.renew);
    --m.session;
    for (int i = 0; i < 20; ++i) {
        ++m.seq;
        m.time_ms = now_ms() - 500;
        CHECK(!ask(c, m, &st) && !st.renew);
        usleep(10000);
    }
    CHECK(st.b == SC_LOCKED && st.reason == SC_R_STALE && st.a == SC_RUNNING);
    puts("PASS no renewal for duplicates, older sequence, wrong session or stale captures");
    return 0;
}

int main(int argc, char **argv)
{
    if (argc != 2) return 2;
    if (!strcmp(argv[1], "idle")) return 0;
    if (!strcmp(argv[1], "mark"))
        return TraceEvent(_NTO_TRACE_INSERTUSRSTREVENT, 20, "SC SILENCE") == -1;
    if (!strcmp(argv[1], "serial")) {
        CHECK(open("/dev/ser2", O_RDONLY | O_NONBLOCK) == -1 && errno == EPERM);
        puts("UART access refused (EPERM)");
        return 0;
    }
    if (!strcmp(argv[1], "name")) {
        CHECK(!name_attach(NULL, SC_NAME, 0) && (errno == EINVAL || errno == EPERM));
        printf("registration refused (%s)\n", strerror(errno));
        return 0;
    }
    if (!strcmp(argv[1], "deadlines")) return deadlines();
    if (!strcmp(argv[1], "readers")) return readers();
    int c = name_open(SC_NAME, 0);
    CHECK(c != -1);
    if (!strcmp(argv[1], "samples")) return samples(c);
    if (!strcmp(argv[1], "contract")) return contract(c);
    if (!strcmp(argv[1], "denied")) {
        status_t st;
        CHECK(ask(c, request(COMMAND), &st) && errno == EPERM);
        puts("command refused (EPERM)");
        return 0;
    }
    return 2;
}
