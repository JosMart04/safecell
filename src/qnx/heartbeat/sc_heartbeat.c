#include <unistd.h>
#include "sc_ipc.h"

int main(void)
{
    int coid = name_open(SC_NAME, 0);
    if (coid == -1) return 3;
    for (;;) {
        status_t st;
        if (ask(coid, request(HEARTBEAT), &st)) {
            if (errno != ETIMEDOUT && errno != EINTR) return 3;
        } else if (st.renew) return 4;
        usleep(20000);
    }
}
