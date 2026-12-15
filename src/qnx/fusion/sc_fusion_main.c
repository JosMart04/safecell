/* One guest process per stream. Only the simulator guard may report to QNX. */
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "sc_fusion.h"
#include "sc_prediction.h"
#ifdef __QNXNTO__
#include "sc_ipc.h"

static int report(int coid, const observation_t *o, const fusion_result_t *r, uint64_t previous,
                  uint32_t *stream)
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
    if (ask(coid, m, &reply)) return -1;
    *stream = reply.vision_stream;
    return 0;
}
#endif

static int parse(char *line, observation_t *o)
{
    int *fields[] = {&o->mode,&o->session,&o->seq,&o->now,&o->capture,&o->captured,
        &o->quality,&o->calibrated,&o->zone_x,&o->zone_y,&o->zone_w,&o->zone_h,
        &o->mouse,&o->counts,&o->microns,&o->photo,&o->action,&o->hands};
    char *token = strtok(line, " \n");
    if (!token) return 0;
    o->tracked = !strcmp(token,"SC4");
    if (!o->tracked && strcmp(token,"SC3")) return 0;
    int stride = o->tracked ? 43 : 42;
    int count = 0;
    while ((token = strtok(NULL," \n"))) {
        char *end;
        errno = 0;
        long n = strtol(token, &end, 10);
        if (*end || errno || n < INT_MIN || n > INT_MAX) return 0;
        if (count < 18) *fields[count] = (int)n;
        else {
            int hand = (count - 18)/stride;
            int i = (count - 18)%stride - (int)o->tracked;
            if (hand >= SC_MAX_HANDS) return 0;
            if (i < 0) {
                if (n < 1 || (hand && n == o->track[0])) return 0;
                o->track[hand] = (int)n;
            } else {
                point_t *p = &o->joints[hand][i/2];
                if (i % 2) p->y = n;
                else p->x = n;
            }
        }
        count++;
    }
    return o->hands >= 0 && o->hands <= SC_MAX_HANDS && count == 18 + o->hands * stride;
}

int main(int argc, char **argv)
{
    fusion_t f = {0};
    trend_history_t history = {0};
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
            uint32_t stream = 0;
#ifdef __QNXNTO__
            if (coid != -1) {
                if (o.mode != CAMERA || o.session != 1 || o.capture <= last ||
                    report(coid, &o, &r, previous, &stream)) return 3;
                previous = now_ms();
                r.state = "SUPERVISED";
            }
#endif
            /* Never feed predictions back to report() or the permit core. */
            prediction_t p = sc_predict(&history, &o, &r);
            char extra[320]="", eta[24]="null", ray[70]="null";
            if (o.tracked) {
                if (p.eta >= 0) {
                    snprintf(eta,sizeof eta,"%d",p.eta);
                    snprintf(ray,sizeof ray,"[%d,%d,%d,%d]",p.start.x,p.start.y,p.end.x,p.end.y);
                }
                snprintf(extra,sizeof extra,",\"vision_stream\":%u,\"prediction\":{\"trend\":\"%s\","
                         "\"reason\":\"%s\",\"track\":%d,\"gap_ms\":%d,\"eta_ms\":%s,\"ray\":%s}",
                         stream,p.trend,p.reason,p.track,p.gap,eta,ray);
            }
            char position[24]="null", distance[24]="null";
            if (r.position_known) snprintf(position,sizeof position,"%d",r.position_um);
            if (r.distance >= 0) snprintf(distance,sizeof distance,"%d",r.distance);
            printf("{\"session\":%d,\"seq\":%d,\"capture\":%d,\"age\":%d,"
                   "\"vision\":\"%s\",\"distance\":%s,\"motion\":\"%s\","
                   "\"reference\":\"%s\",\"counts\":%d,\"position_um\":%s,"
                   "\"reverse\":%s,\"state\":\"%s\",\"first\":\"%s\",\"fault\":\"%s\"%s}\n",
                   o.session,o.seq,o.capture,r.age,r.vision,distance,r.motion,r.reference,
                   r.counts,position,r.reverse?"true":"false",r.state,r.first,r.fault,extra);
        }
        fflush(stdout);
    }
    return ferror(stdin) ? 1 : 0;
}
