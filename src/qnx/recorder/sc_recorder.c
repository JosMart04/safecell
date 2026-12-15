/* A slow pipe only stalls this reader. Each page carries its gap count. */
#include <string.h>
#include <unistd.h>
#include "sc_format.h"

int main(int argc, char **argv)
{
    bool follow = argc == 2 && !strcmp(argv[1], "--follow");
    int coid = name_open(SC_NAME, 0);
    if (coid == -1) return 3;
    uint64_t cursor = 0;
    do {
        page_t page;
        request_t m = request(HISTORY);
        m.cursor = cursor;
        if (exchange(coid, &m, sizeof m, &page, sizeof page)) {
            if (!follow || errno != ETIMEDOUT) return 3;
            puts("{\"error\":\"UNRESPONSIVE\"}");
        } else {
            if (page.skipped) printf("{\"gap\":%u}\n", page.skipped);
            for (uint32_t i = 0; i < page.count; ++i) {
                const record_t *r = &page.rows[i];
                char buf[1536];
                int len = format(buf, sizeof buf, &r->status, r);
                if (len < 0 || (size_t)len >= sizeof buf) return 4;
                fputs(buf, stdout);
                cursor = r->status.id;
            }
            if (page.count == SC_PAGE) continue;
            if (!follow) break;
        }
        fflush(stdout);
        usleep(80000);
    } while (true);
    return 0;
}
