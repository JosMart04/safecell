#ifndef SC_CONTEXT_H
#define SC_CONTEXT_H
#include "sc_prediction.h"

/* Optional evidence from two independent observers. Gaps refer to host
 * receipts. Device clocks and image coordinates are never shared. */
typedef struct { int motion, sequence, gap, view, skew; } context_input_t;
typedef struct {
    int session, capture, stamp, motion, sequence, stable, near_since, track;
} context_history_t;
typedef struct { const char *activity, *views; int dwell; } context_result_t;

bool sc_context_valid(context_input_t i);
context_result_t sc_context(context_history_t *h, const observation_t *o,
                            const fusion_result_t *r, prediction_t p, context_input_t i);
#endif
