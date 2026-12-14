/* One guest process per stream. Only the simulator guard may report to QNX. */
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "sc_fusion.h"
#ifdef __QNXNTO__
#include "sc_ipc.h"

static int report(int coid, const observation_t *o, const fusion_result_t *r, uint64_t previous)
{
    request_t m = request(VISION);
    status_t reply;
    m.session = o->session;
    m.seq = o->capture;
    m.cursor = previous;
    m.value = !r->distance ? V_ENTRY :
              r->age >= SC_VISION_MS || !o->calibrated ? V_STALE :
              o->quality != VISIBLE || r->distance < 0 ? V_UNCERTAIN :
              r->distance <= SC_WARNING_PX ? V_NEAR : V_TRACKED;
    return ask(coid, m, &reply);
}
#endif

static int parse(char *line, observation_t *o)
{
    int *fields[] = {&o->mode,&o->session,&o->seq,&o->now,&o->capture,&o->captured,
        &o->quality,&o->calibrated,&o->zone_x,&o->zone_y,&o->zone_w,&o->zone_h,
        &o->mouse,&o->counts,&o->microns,&o->photo,&o->action,&o->hands};
    char *token = strtok(line, " \n");
    if (!token || strcmp(token,"SC3")) return 0;
    int count = 0;
    while ((token = strtok(NULL," \n"))) {
        char *end;
        errno = 0;
        long n = strtol(token, &end, 10);
        if (*end || errno || n < INT_MIN || n > INT_MAX) return 0;
        if (count < 18) *fields[count] = (int)n;
        else {
            int i = count - 18;
            if (i >= SC_MAX_HANDS * SC_POINTS * 2) return 0;
            point_t *p = &o->joints[i / 42][i / 2 % 21];
            if (i % 2) p->y = n;
            else p->x = n;
        }
        count++;
    }
    return o->hands >= 0 && o->hands <= SC_MAX_HANDS && count == 18 + o->hands * 42;
}

int main(int argc, char **argv)
{
    fusion_t f = {0};
#ifdef __QNXNTO__
    int coid = -1;
    uint64_t previous = 0;
    if (argc == 2 && !strcmp(argv[1], "--guard")) {
        coid = name_open(SC_NAME, 0);
        if (coid == -1) return 3;
        previous = now_ms();
        puts("READY");
        fflush(stdout);
    } else if (argc != 1) return 2;
#else
    (void)argv;
    if (argc != 1) return 2;
#endif
    char line[1024];
    while (fgets(line, sizeof line, stdin)) {
        observation_t o = {0};
        fusion_result_t r;
#ifdef __QNXNTO__
        int last = f.capture;
#endif
        if (!strchr(line, '\n')) {
            int ch;
            while ((ch = getchar()) != '\n' && ch != EOF) {}
            puts("{\"error\":\"LENGTH\"}");
        } else if (!parse(line, &o) || !sc_fuse(&f, &o, &r)) {
            puts("{\"error\":\"INVALID\"}");
        } else {
#ifdef __QNXNTO__
            if (coid != -1) {
                if (o.mode != CAMERA || o.session != 1 || o.capture <= last ||
                    report(coid, &o, &r, previous)) return 3;
                previous = now_ms();
                r.state = "SUPERVISED";
            }
#endif
            char position[24]="null", distance[24]="null";
            if (r.position_known) snprintf(position,sizeof position,"%d",r.position_um);
            if (r.distance >= 0) snprintf(distance,sizeof distance,"%d",r.distance);
            printf("{\"session\":%d,\"seq\":%d,\"capture\":%d,\"age\":%d,"
                   "\"vision\":\"%s\",\"distance\":%s,\"motion\":\"%s\","
                   "\"reference\":\"%s\",\"counts\":%d,\"position_um\":%s,"
                   "\"reverse\":%s,\"state\":\"%s\",\"first\":\"%s\",\"fault\":\"%s\"}\n",
                   o.session,o.seq,o.capture,r.age,r.vision,distance,r.motion,r.reference,
                   r.counts,position,r.reverse?"true":"false",r.state,r.first,r.fault);
        }
        fflush(stdout);
    }
    return ferror(stdin) ? 1 : 0;
}
