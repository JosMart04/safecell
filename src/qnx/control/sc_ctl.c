#include <stdlib.h>
#include <string.h>
#include "sc_format.h"

int main(int argc, char **argv)
{
    sc_event_type_t action = SC_EV_COUNT;
    if (argc < 2 || argc > 3) return 2;
    if (strcmp(argv[1], "status") && sc_event_from_name(argv[1], &action)) return 2;
    bool response = action == SC_EV_HELP || action == SC_EV_CHECK_OK;
    if (response && argc != 3) return 2;
    bool guarded = argc == 3 && (response || action == SC_EV_RESET || action == SC_EV_START);
    if (!guarded && (action == SC_EV_SESSION) != (argc == 3)) return 2;
    int coid = name_open(SC_NAME, 0);
    if (coid == -1) {
        perror("connect");
        return 3;
    }
    status_t st;
    if (ask(coid, request(STATUS), &st)) {
        perror("status");
        return 3;
    }
    if (action != SC_EV_COUNT) {
        request_t m = request(COMMAND);
        m.session = st.session;
        m.cursor = st.generation;
        if (guarded) {
            char *end;
            uint64_t expected = strtoull(argv[2], &end, 10);
            if (*end || !expected || expected != st.generation || !st.vision) return 4;
        }
        m.value = action;
        if (action == SC_EV_SESSION) {
            char *end;
            unsigned long id = strtoul(argv[2], &end, 10);
            if (*end || id == 0 || id > UINT32_MAX) return 2;
            m.seq = id;
        }
        if (ask(coid, m, &st)) {
            perror("command");
            return 3;
        }
    }
    char buf[1536];
    format(buf, sizeof buf, &st, NULL);
    fputs(buf, stdout);
    return 0;
}
