#ifndef SC_MOTION_H
#define SC_MOTION_H
#include <stddef.h>
#include "sc_prediction.h"
#include "sc_context.h"

typedef struct {
    int session, last, start, along, cross, samples, forward, rest, reversal, noise;
    double v, a, smooth;
} motion_t;

typedef struct {
    int session, last, track, capture, sequence, pattern;
} reach_t;

void sc_motion(motion_t *m, const observation_t *o, char *out, size_t size);
int sc_reach(reach_t *h, const observation_t *o, prediction_t p, context_input_t i);
#endif
