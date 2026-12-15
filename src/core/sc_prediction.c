/* Experimental 2D prediction in capture time. Observed geometry always wins. */
#include "sc_prediction.h"
#include <math.h>
#include <stdlib.h>

enum { HORIZON = 500, MIN_SPAN = 60, MIN_TRAVEL = 5 };

static int index_of(const observation_t *o, int track)
{
    for (int i = 0; i < o->hands; ++i)
        if (o->track[i] == track) return i;
    return -1;
}

static int gap_to_box(point_t p, const observation_t *o)
{
    int x = p.x < o->zone_x ? o->zone_x-p.x : p.x > o->zone_x+o->zone_w ?
            p.x-o->zone_x-o->zone_w : 0;
    int y = p.y < o->zone_y ? o->zone_y-p.y : p.y > o->zone_y+o->zone_h ?
            p.y-o->zone_y-o->zone_h : 0;
    return (int)ceil(hypot(x,y));
}

/* Clip a moving point against both axis intervals. Tangential misses
 * cannot become projected entries just because the distance decreased. */
static bool interval(int p, double v, int lo, int hi, double *in, double *out)
{
    if (!v) return p >= lo && p <= hi;
    double a = (lo-p)/v, b = (hi-p)/v;
    *in = fmax(*in, fmin(a,b));
    *out = fmin(*out, fmax(a,b));
    return *in <= *out;
}

static bool continuous(const observation_t *a, const observation_t *b)
{
    return a->session == b->session && a->mode == b->mode &&
           a->zone_x == b->zone_x && a->zone_y == b->zone_y &&
           a->zone_w == b->zone_w && a->zone_h == b->zone_h &&
           a->capture < b->capture && b->captured > a->captured &&
           b->captured - a->captured < SC_VISION_MS;
}

prediction_t sc_predict(trend_history_t *h, const observation_t *o,
                        const fusion_result_t *r)
{
    prediction_t p = {.trend="UNCERTAIN", .reason="HISTORY", .eta=-1, .gap=-1};
    if (h->size && h->previous.session != o->session) h->size = 0;
    if (h->size)
        p.gap = o->captured - h->previous.captured;
    if (r->distance <= 0 || o->quality != VISIBLE || !o->tracked) {
        h->size = 0;
        p.reason = r->distance == 0 ? "OBSERVED_ENTRY" : "VISIBILITY";
        return p;
    }
    if (h->size && !continuous(&h->previous, o)) {
        h->size = 0;
        p.reason = "DISCONTINUITY";
    }
    if (h->size == 2) {
        const observation_t *a = &h->older, *b = &h->previous;
        int span = o->captured - a->captured;
        int best = 2000;
        bool unresolved = false;
        for (int i = 0; i < o->hands; ++i) {
            int id = o->track[i], j = index_of(a,id), k = index_of(b,id);
            if (j < 0 || k < 0 || span < MIN_SPAN) {
                unresolved = true;
                continue;
            }
            for (int n = 0; n < SC_POINTS; ++n) {
                point_t u = a->joints[j][n], v = b->joints[k][n], w = o->joints[i][n];
                int first = gap_to_box(u,o), mid = gap_to_box(v,o), last = gap_to_box(w,o);
                bool closing = first > mid && mid > last && first-last >= MIN_TRAVEL;
                bool leaving = first < mid && mid < last && last-first >= MIN_TRAVEL;
                if (p.eta < 0 && last < best) {
                    best = last;
                    p.track = id;
                    p.trend = closing ? "APPROACHING" : leaving ? "WITHDRAWING" :
                              abs(first-mid)+abs(mid-last) < MIN_TRAVEL ? "STEADY" : "UNCERTAIN";
                    p.reason = closing ? "NO_INTERSECTION" : leaving ? "OPENING" : "NO_STABLE_CLOSURE";
                }
                if (!closing) continue;
                double dx = (double)(w.x-u.x)/span, dy = (double)(w.y-u.y)/span;
                if ((v.x-u.x)*(w.x-v.x)+(v.y-u.y)*(w.y-v.y) <= 0) continue;
                double t = 0, end = HORIZON;
                if (!interval(w.x,dx,o->zone_x,o->zone_x+o->zone_w,&t,&end) ||
                    !interval(w.y,dy,o->zone_y,o->zone_y+o->zone_h,&t,&end)) continue;
                int eta = (int)ceil(t);
                if (p.eta >= 0 && eta >= p.eta) continue;
                p.eta = eta;
                p.track = id;
                p.trend = "PREDICTED ENTRY";
                p.reason = "PROJECTED_POINT";
                p.start = w;
                p.end = (point_t){(int)lround(w.x+dx*t), (int)lround(w.y+dy*t)};
            }
        }
        if (unresolved && p.eta < 0) {
            p.track = 0;
            p.trend = "UNCERTAIN";
            p.reason = span < MIN_SPAN ? "SHORT_SPAN" : "TRACK_CHANGE";
        }
    }
    h->older = h->previous;
    h->previous = *o;
    if (h->size < 2) ++h->size;
    return p;
}
