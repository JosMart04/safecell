/* Experimental fixed optical sensor. All thresholds in mm, seconds and ms. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include "sc_motion.h"

void sc_motion(motion_t *m, const observation_t *o, char *out, size_t size)
{
    int t = o->captured;
    if (!o->mouse || m->session != o->session || t <= m->last ||
        t-m->last >= 200 || o->now-t >= 200) {
        *m = (motion_t){.session=o->mouse && o->now-t < 200 ? o->session : 0,
                        .last=t, .start=o->counts, .along=o->counts, .cross=o->lateral,
                        .reversal=-1, .rest=-1, .forward=-1};
        snprintf(out,size,",\"kinematics\":{\"event\":\"%s\",\"feed\":0}",
                 o->mouse ? "WARMING UP" : "DISCONNECTED");
        return;
    }
    int dt = t-m->last;
    double v = (double)(o->counts-m->along)*o->microns/dt;
    double vy = (double)(o->lateral-m->cross)*o->microns/dt;
    double a = (v-m->v)*1000/dt;
    double j = (a-m->a)*1000/dt;
    int feed = 0;
    bool lateral = fabs(vy) >= 25 && fabs(vy) > fabs(v)*0.5;
    if (lateral) m->noise = 3;
    else if (m->noise) --m->noise;
    if (m->noise) m->forward = m->rest = m->reversal = -1;
    else if (v >= 20) {
        m->forward = t;
        m->reversal = -1;
    } else if (v <= -55 && m->forward >= 0 && t-m->forward <= 250) {
        m->reversal = t;
        m->forward = -1;
    }
    if (fabs(v) > 3 || m->noise) m->rest = -1;
    else if (m->rest < 0) m->rest = t;
    if (o->fixed && !m->noise && m->samples >= 2) {
        if (m->reversal >= 0 && t-m->reversal < 300) feed = 2;
        else if (m->forward >= 0 && t-m->forward <= 3000 &&
                 m->rest >= 0 && t-m->rest >= 150) feed = 1;
    }
    const char *event = m->noise ? "LATERAL DRIFT" : feed == 2 ? "RAPID REVERSAL" :
        fabs(m->v) >= 50 && fabs(v) <= 3 ? "ABRUPT STOP" :
        m->samples && fabs(a) >= 1000 ? "SUDDEN CHANGE" :
        fabs(v) <= 3 ? "PAUSED" : v > 0 ? "FORWARD" : "REVERSE";
    m->smooth += (v-m->smooth)*dt/(80+dt);
    snprintf(out,size,",\"kinematics\":{\"event\":\"%s\",\"feed\":%d,\"fixed\":%d,"
             "\"mm\":%.2f,\"speed\":%.2f,\"lateral\":%.2f,\"accel\":%.1f,\"jerk\":%.1f,\"dt\":%d}",
             event,feed,o->fixed,(o->counts-m->start)*o->microns/1000.0,m->smooth,vy,
             m->samples ? a : 0,m->samples >= 2 ? j : 0,dt);
    m->last=t; m->v=v; m->a=a; m->along=o->counts; m->cross=o->lateral;
    ++m->samples;
}

/* Require two distinct projections and fresh paired motion for a predictive trip.
 * A brief reversal is latched by the independent mouse stream. */
int sc_reach(reach_t *h, const observation_t *o, prediction_t p, context_input_t i)
{
    bool valid = o->feed && i.motion && i.gap >= 0 && i.gap < 200 &&
                 o->now-o->captured < 200-i.gap && p.eta > 0 && p.track > 0 && o->hands >= 1 &&
                 (o->feed == 2 || i.motion == 1);
    int pattern = valid && h->session == o->session && h->track == p.track &&
        o->capture > h->capture && o->captured > h->last && o->captured-h->last < 250 &&
        i.sequence > h->sequence && (h->pattern == o->feed || o->feed == 2) ? o->feed : 0;
    *h = (reach_t){o->session,o->captured,p.eta > 0 ? p.track : 0,o->capture,i.sequence,
                   valid ? o->feed : 0};
    return pattern;
}
