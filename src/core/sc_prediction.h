#ifndef SC_PREDICTION_H
#define SC_PREDICTION_H
#include "sc_fusion.h"

/* Per-stream, bounded observation history. No permit or supervisor state. */
typedef struct {
    observation_t previous, older;
    int size;
} trend_history_t;

typedef struct {
    const char *trend, *reason;
    int track, gap, eta;
    point_t start, end;
} prediction_t;

prediction_t sc_predict(trend_history_t *history, const observation_t *o,
                        const fusion_result_t *r);
#endif
