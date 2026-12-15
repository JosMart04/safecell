/* Host simulator. stdin carries test commands. The harness forwards UART
 * bytes over a private Unix socket and never opens a physical port. */
#include "board.h"
#include <stdio.h>
#include <string.h>
#include <time.h>
#include <unistd.h>
#include <poll.h>

static uint32_t local_ms(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (uint32_t)((uint64_t)ts.tv_sec * 1000 + ts.tv_nsec / 1000000);
}

static void report(board_t *b)
{
    printf("!%u %u %u %u %u %u %u %u %u %u %u\n", b->boot, b->epoch, b->session,
           b->seq, b->ack, b->state, b->stop, b->photo, b->expiries, b->rejected, b->alarm);
}

int main(void)
{
    board_t b;
    uint32_t boot = 1, until = 0, hang = 0, last = 0;
    bool stop = false, photo = false;
    char input[SC_LINE], reply[SC_LINE];
    size_t used = 0;
    line_t parser = {0};
    frame_t f;
    struct pollfd fd = {STDIN_FILENO, POLLIN, 0};
    setvbuf(stdout, NULL, _IOLBF, 0);
    board_init(&b, boot, SC_RESPONSE, SC_LEASE);
    for (;;) {
        uint32_t now = local_ms();
        unsigned before = b.state;
        if (hang && (int32_t)(now-until) >= 0) {
            if (hang >= 250) board_init(&b, ++boot, SC_RESPONSE, SC_LEASE);
            hang = 0;
        }
        if (!hang) tick(&b, now, stop, photo);
        if (b.state != before || now-last >= 20) { report(&b); last = now; }
        if (poll(&fd, 1, 2) <= 0) continue;
        char bytes[512];
        ssize_t n = read(STDIN_FILENO, bytes, sizeof bytes);
        if (n <= 0) return 0;
        for (ssize_t i = 0; i < n; ++i) {
            char c = bytes[i];
            if (c != '\n') {
                if (used < SC_LINE) input[used++] = c;
                continue;
            }
            if (used == SC_LINE) { used = 0; ++b.rejected; continue; }
            input[used] = 0;
            used = 0;
            if (hang) continue;
            now = local_ms();
            if (!strcmp(input, "!boot")) board_init(&b, ++boot, SC_RESPONSE, SC_LEASE);
            else if (!strcmp(input, "!stop")) stop = true;
            else if (!strcmp(input, "!release")) stop = false;
            else if (!strcmp(input, "!photo")) photo = !photo;
            else if (!strcmp(input, "!short") || !strcmp(input, "!long")) {
                hang = input[1] == 's' ? 200 : 400;
                until = now + (hang < 250 ? hang : 250);
            } else {
                for (size_t k = 0; input[k]; ++k) decode(&parser, input[k], &f);
                if (decode(&parser, '\n', &f) != 1) ++b.rejected;
                else if (receive(&b, now, f, reply) > 0) fputs(reply, stdout);
            }
            tick(&b, now, stop, photo);
            report(&b);
        }
    }
}
