/* Poll a virtual UART. A sample must echo a recent QNX challenge to bound
 * its age without subtracting independent clocks. No cached permits. */
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <termios.h>
#include <unistd.h>
#include "sc_ipc.h"
#include "board.h"

static volatile sig_atomic_t frozen;
static void freeze_capture(int sig)
{
    (void)sig;
    frozen = 1;
}

static int open_uart(void)
{
    int fd = open("/dev/ser2", O_RDWR | O_NOCTTY | O_NONBLOCK);
    struct termios t;
    if (fd < 0 || tcgetattr(fd, &t)) return -1;
    cfmakeraw(&t);
    t.c_iflag &= ~(tcflag_t)(IXON | IXOFF | IXANY);
    if (cfsetispeed(&t, B115200) || cfsetospeed(&t, B115200) ||
        tcsetattr(fd, TCSANOW, &t) || tcflush(fd, TCIOFLUSH)) return -1;
    return fd;
}

static int send_line(int fd, frame_t f)
{
    char out[SC_LINE];
    int len = encode(out, f);
    return len && write(fd, out, len) == len ? 0 : -1;
}

int main(int argc, char **argv)
{
    char *end;
    if (argc != 2) return 2;
    unsigned long arg = strtoul(argv[1], &end, 10);
    if (!arg || arg > UINT32_MAX || *end) return 2;
    uint32_t session = (uint32_t)arg;
    signal(SIGUSR1, freeze_capture);
    int fd = open_uart();
    if (fd == -1) { perror("virtual UART"); return 2; }
    int coid = name_open(SC_NAME, 0);
    request_t m = request(REGISTER);
    status_t reply;
    m.session = session;
    if (coid < 0 || ask(coid, m, &reply)) { perror("register"); return 3; }

    line_t line = {0};
    uint64_t sent[SC_WINDOW] = {0}, next = 0;
    uint32_t challenge = 0, echoed = 0, boot = 0, epoch = 0, seq = 0;
    for (;;) {
        if (frozen) {
            /* Scripted fault. Repeat the very same IPC input, never a UART grant. */
            if (m.type == SAMPLE && ask(coid, m, &reply) && errno != ETIMEDOUT) return 3;
            usleep(SC_PERIOD * 1000);
            continue;
        }
        uint64_t now = now_ms();
        if (now >= next) {
            if (!++challenge || send_line(fd, (frame_t){'Q', {session, challenge}})) break;
            sent[challenge % SC_WINDOW] = now;
            next = now + SC_PERIOD;
        }
        char bytes[1024];
        int len = read(fd, bytes, sizeof bytes);
        if (len < 0 && errno != EAGAIN && errno != EINTR) { perror("UART read"); break; }
        frame_t f, latest = {0};
        for (int i = 0; i < len; ++i) {
            if (decode(&line, bytes[i], &f) != 1 || f.type != 'S') continue;
            uint32_t *v = f.v;
            if (v[0] != session || v[1] <= echoed || v[1] > challenge ||
                challenge-v[1] >= SC_WINDOW || !v[2] || !v[3] || !v[4] ||
                v[6] > 1 || v[7] > 1 || v[8] != (v[9] == ACTIVE) || v[9] >= EXHAUSTED)
                continue;
            /* A reboot, stop or local expiry retires this producer connection.
             * The supervisor gets the kernel disconnect pulse on exit. */
            if ((boot && boot != v[2]) || v[6] ||
                (epoch && epoch != v[3] && (v[9] == EXPIRED || v[9] == STOPPED))) {
                puts("Controller fault. New operator session required.");
                return 4;
            }
            if (v[4] <= seq) continue;
            boot = v[2]; epoch = v[3]; seq = v[4]; echoed = v[1];
            latest = f;
        }
        if (!latest.type) { usleep(3000); continue; }
        m.type = SAMPLE;
        m.time_ms = sent[echoed % SC_WINDOW];
        if (now_ms() - m.time_ms >= reply.limit) continue;
        m.seq = seq;
        m.value = (int32_t)(latest.v[7] | (latest.v[8] << 1));
        if (ask(coid, m, &reply)) {
            if (errno == ETIMEDOUT || errno == EINTR) continue;
            return 3;
        }
        if (reply.session != session || reply.seq != seq || now_ms()-m.time_ms >= reply.limit)
            continue;
        /* A rejected sample cannot act as a fresh disarming handshake. */
        if (reply.b == SC_RUNNING && !reply.renew) continue;
        char kind = reply.b == SC_RUNNING && reply.renew ? 'P' : 'R';
        if (send_line(fd, (frame_t){kind, {session, boot, epoch, seq}})) break;
        /* No more responses are outstanding. Let the guest sleep until the next poll. */
        now = now_ms();
        if (echoed == challenge && now < next) usleep((unsigned)((next-now)*1000));
    }
    return 3;
}
