#include "sc_context.h"
#include <string.h>

enum { ABSENT, PAUSED, FORWARD, REVERSE };
enum { SINGLE, LOST, OBSCURED, TRACKED, NEAR_ZONE, INSIDE };
enum { MAX_PAIR_MS = 200, DWELL_MS = 1000 };

bool sc_context_valid(context_input_t i)
{
    return i.motion >= ABSENT && i.motion <= REVERSE &&
        (i.motion ? i.sequence > 0 && i.gap >= 0 && i.gap <= 60000 :
                    i.sequence == 0 && i.gap == -1) &&
        i.view >= SINGLE && i.view <= INSIDE &&
        (i.view <= LOST ? i.skew == -1 : i.skew >= 0 && i.skew <= 60000);
}

static const char *compare_views(int primary, context_input_t i)
{
    if (i.view == SINGLE) return "PRIMARY ONLY";
    if (i.view == LOST || i.skew >= SC_VISION_MS) return "SECONDARY VIEW LOST";
    if (i.skew >= MAX_PAIR_MS) return "TEMPORAL MISMATCH";
    if (i.view == OBSCURED) return "SECONDARY VIEW UNCERTAIN";
    if (primary == OBSCURED) return "PRIMARY VIEW UNCERTAIN";
    if (i.view != primary) return "CROSS-VIEW DISAGREEMENT";
    return primary == TRACKED ? "BOTH VIEWS TRACKING" : "CROSS-VIEW AGREEMENT";
}

context_result_t sc_context(context_history_t *h, const observation_t *o,
                            const fusion_result_t *r, prediction_t p, context_input_t i)
{
    bool fresh = o->session != h->session || o->capture > h->capture;
    bool visible = fresh && r->age < SC_VISION_MS && o->quality == VISIBLE && r->distance >= 0;
    int primary = !visible ? OBSCURED : !r->distance ? INSIDE :
                  r->distance <= SC_WARNING_PX ? NEAR_ZONE : TRACKED;
    context_result_t out = {"INSUFFICIENT CONTEXT", compare_views(primary, i), 0};
    if (!fresh || o->session != h->session || o->captured - h->stamp >= SC_VISION_MS)
        *h = (context_history_t){.session=o->session, .near_since=-1};
    h->capture = o->capture;
    h->stamp = o->captured;

    /* Only count continuous proximity of one identified hand. With two
     * hands the minimum separation alone cannot identify the nearest one. */
    if (primary != NEAR_ZONE || o->hands != 1) h->near_since = -1;
    else {
        if (h->near_since < 0 || h->track != o->track[0]) h->near_since = o->captured;
        h->track = o->track[0];
        out.dwell = o->captured - h->near_since;
    }
    if (!fresh || !i.motion || i.gap >= MAX_PAIR_MS || i.sequence < h->sequence ||
        (i.sequence == h->sequence && i.motion != h->motion)) {
        h->motion = h->sequence = h->stable = 0;
    } else if (i.sequence > h->sequence) {
        h->stable = i.motion == h->motion ? 2 : 1;
        h->sequence = i.sequence;
        h->motion = i.motion;
    }
    if (out.dwell >= DWELL_MS) out.activity = "PROLONGED PROXIMITY";
    else if (h->stable == 2) {
        if (!visible && h->motion != PAUSED) out.activity = "VISIBILITY DEGRADED";
        else if (visible && (!strcmp(p.trend,"APPROACHING") || !strcmp(p.trend,"PREDICTED ENTRY")))
            out.activity = h->motion == FORWARD ? "COORDINATED MOTION" :
                           h->motion == REVERSE ? "DIVERGING MOTION" : "INDEPENDENT REACH";
        else if (visible) out.activity = "OBSERVING";
    }
    return out;
}
