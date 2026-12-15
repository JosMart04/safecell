/* One guest process per stream. Only the simulator guard may report to QNX. */
#include <errno.h>
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "sc_fusion.h"
#include "sc_prediction.h"
#include "sc_motion.h"
#include "sc_pair.h"
#ifdef __QNXNTO__
#include "sc_ipc.h"

static int report(int coid, const observation_t *o, const fusion_result_t *r, uint64_t previous,
                  uint32_t *stream, int pattern)
{
    request_t m = request(VISION);
    status_t reply;
    m.session = o->session;
    m.seq = o->capture;
    m.cursor = previous;
    m.value = !r->distance ? V_ENTRY :
              r->age >= SC_VISION_MS || !o->calibrated ? V_STALE :
              o->quality != VISIBLE || r->distance < 0 ? V_UNCERTAIN :
              o->intervention && pattern ? (pattern == 1 ? V_REACH : V_REVERSAL) :
              r->distance <= sc_band(o) ? V_NEAR : V_TRACKED;
    if (ask(coid, m, &reply)) return -1;
    *stream = reply.vision_stream;
    return 0;
}
#endif

static int parse(char *line, observation_t *o, context_input_t *aux, bool *paired)
{
    int *fields[] = {&o->mode,&o->session,&o->seq,&o->now,&o->capture,&o->captured,
        &o->quality,&o->calibrated,&o->zone_x,&o->zone_y,&o->zone_w,&o->zone_h,
        &o->mouse,&o->counts,&o->microns,&o->photo,&o->action,&o->hands,
        &aux->motion,&aux->sequence,&aux->gap,&aux->view,&aux->skew,
        &o->band,&o->intervention,&o->feed};
    char *token = strtok(line, " \n");
    if (!token) return 0;
    bool bench = !strcmp(token,"SC6"), extended = !strcmp(token,"SC7");
    if (bench) {
        fields[18]=&o->lateral; fields[19]=&o->fixed; fields[20]=&o->reports;
    }
    *paired = extended || !strcmp(token,"SC5");
    int header = extended ? 26 : bench ? 21 : *paired ? 23 : 18;
    o->tracked = *paired || !strcmp(token,"SC4");
    if (!bench && !o->tracked && strcmp(token,"SC3")) return 0;
    if (bench) o->fixed = -1;
    int stride = o->tracked ? 43 : 42;
    int count = 0;
    while ((token = strtok(NULL," \n"))) {
        char *end;
        errno = 0;
        long n = strtol(token, &end, 10);
        if (*end || errno || n < INT_MIN || n > INT_MAX) return 0;
        if (count < header) *fields[count] = (int)n;
        else {
            int hand = (count - header)/stride;
            int i = (count - header)%stride - (int)o->tracked;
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
    return o->hands >= 0 && o->hands <= SC_MAX_HANDS && count == header + o->hands * stride &&
           (!bench || (o->mode == BENCH && !o->hands && o->fixed >= 0 && o->fixed <= 1 &&
             o->lateral >= -1000000 && o->lateral <= 1000000 && o->reports >= 0)) &&
           (!extended || (o->band >= 10 && o->band <= 180 && o->intervention >= 0 &&
             o->intervention <= 1 && o->feed >= 0 && o->feed <= 2 && (!o->feed || aux->motion))) &&
           (!*paired || (o->mode == CAMERA && sc_context_valid(*aux)));
}

/* Synthetic lesson clock. This process has no supervisor connection. */
static void lesson_frame(pair_t *pair, const observation_t *o, const fusion_result_t *r,
                         int pattern, char *out, size_t capacity)
{
    uint64_t now = (uint64_t)o->now+1;
    if (o->seq == 1) pair_init(pair,300);
    pair_step(pair,(sc_event_t){SC_EV_SAMPLE,1,o->seq,0},now,now);
    sc_event_type_t event = SC_EV_TICK;
    if (r->distance == 0) event = SC_EV_ZONE_ENTRY;
    else if (r->distance < 0 || o->quality != VISIBLE) event = SC_EV_VISION_LOST;
    else if (pattern && o->intervention)
        event = pattern == 1 ? SC_EV_PAUSED_REACH : SC_EV_REVERSAL_REACH;
    else if (r->distance > sc_band(o)) {
        if (o->now == 500 && pair->b.state == SC_LOCKED) event = SC_EV_RESET;
        if (o->now == 1000 && pair->b.state == SC_READY) event = SC_EV_START;
    }
    pair_step(pair,(sc_event_t){.type=event},now,0);
    snprintf(out,capacity,",\"lesson\":{\"a\":\"%s\",\"b\":\"%s\",\"permit\":%d,"
             "\"event\":\"%s\",\"first\":\"%s\"}",sc_state_name(pair->a.state),
             sc_state_name(pair->b.state),pair->b.state==SC_RUNNING,sc_event_name(event),
             sc_reason_name(pair->b.first_cause));
}

int main(int argc, char **argv)
{
    bool lesson = argc == 2 && !strcmp(argv[1],"--lesson");
    pair_t exercise;
    pair_init(&exercise,300);
    fusion_t f = {0};
    motion_t motion = {0};
    reach_t reach = {0};
    trend_history_t history = {0};
    context_history_t context = {0};
#ifdef __QNXNTO__
    int coid = -1;
    uint64_t previous = 0;
    if (argc == 2 && !strcmp(argv[1], "--guard")) {
        coid = name_open(SC_NAME, 0);
        if (coid == -1) return 3;
        previous = now_ms();
        puts("READY");
        fflush(stdout);
    } else if (argc != 1 && !lesson) return 2;
#else
    (void)argv;
    if (argc != 1 && !lesson) return 2;
#endif
    char line[1024];
    while (fgets(line, sizeof line, stdin)) {
        observation_t o = {.fixed=-1};
        context_input_t aux = {0};
        bool paired = false;
        fusion_result_t r;
#ifdef __QNXNTO__
        int last = f.capture;
#endif
        if (!strchr(line, '\n')) {
            int ch;
            while ((ch = getchar()) != '\n' && ch != EOF) {}
            puts("{\"error\":\"LENGTH\"}");
        } else if (!parse(line, &o, &aux, &paired) || (lesson && !o.band) || !sc_fuse(&f, &o, &r)) {
            puts("{\"error\":\"INVALID\"}");
        } else {
            uint32_t stream = 0;
            prediction_t p = sc_predict(&history, &o, &r);
            int pattern = sc_reach(&reach, &o, p, aux);
            char metrics[350]="";
            if (o.fixed >= 0) sc_motion(&motion,&o,metrics,sizeof metrics);
            if (o.band) snprintf(metrics,sizeof metrics,",\"band\":%d,\"predictive\":%d,\"pattern\":\"%s\"",
                                o.band,o.intervention,pattern==1?"PAUSED_REACH":pattern==2?"REVERSAL_REACH":"NONE");
#ifdef __QNXNTO__
            if (coid != -1) {
                if (o.mode != CAMERA || o.capture <= last ||
                    report(coid, &o, &r, previous, &stream, pattern)) return 3;
                previous = now_ms();
                r.state = "SUPERVISED";
            }
#endif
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
            char detail[380]="";
            if (paired) {
                context_result_t c = sc_context(&context, &o, &r, p, aux);
                snprintf(detail,sizeof detail,",\"context\":{\"activity\":\"%s\",\"views\":\"%s\","
                         "\"dwell_ms\":%d,\"view_gap_ms\":%d,\"mouse_gap_ms\":%d,\"peer\":%d}",
                         c.activity,c.views,c.dwell,aux.skew,aux.gap,aux.view);
            } else context = (context_history_t){0};
            if (lesson) {
                size_t length = strlen(detail);
                lesson_frame(&exercise,&o,&r,pattern,detail+length,sizeof detail-length);
            }
            char position[24]="null", distance[24]="null";
            if (r.position_known) snprintf(position,sizeof position,"%d",r.position_um);
            if (r.distance >= 0) snprintf(distance,sizeof distance,"%d",r.distance);
            printf("{\"session\":%d,\"seq\":%d,\"capture\":%d,\"age\":%d,"
                   "\"vision\":\"%s\",\"distance\":%s,\"motion\":\"%s\","
                   "\"reference\":\"%s\",\"counts\":%d,\"position_um\":%s,"
                   "\"reverse\":%s,\"state\":\"%s\",\"first\":\"%s\",\"fault\":\"%s\"%s%s%s}\n",
                   o.session,o.seq,o.capture,r.age,r.vision,distance,r.motion,r.reference,
                   r.counts,position,r.reverse?"true":"false",r.state,r.first,r.fault,extra,detail,metrics);
        }
        fflush(stdout);
    }
    return ferror(stdin) ? 1 : 0;
}
