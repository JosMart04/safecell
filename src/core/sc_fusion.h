#ifndef SC_FUSION_H
#define SC_FUSION_H
#include <stdbool.h>
#include <stdint.h>

enum { REPLAY, CLIP, CAMERA, BENCH };
enum { DISCONNECTED, UNCERTAIN, VISIBLE };
enum { NONE, RESET, START };
enum { SC_POINTS = 21, SC_MAX_HANDS = 2, SC_VISION_MS = 350, SC_WARNING_PX = 55 };
typedef struct { int x, y; } point_t;
typedef struct {
    int mode, session, seq, now, capture, captured, quality;
    int calibrated, zone_x, zone_y, zone_w, zone_h;
    int band, intervention, feed, lateral, fixed, reports;
    int mouse, counts, microns, photo, action, hands;
    int track[SC_MAX_HANDS];
    bool tracked;
    point_t joints[SC_MAX_HANDS][SC_POINTS];
} observation_t;

static inline int sc_band(const observation_t *o) { return o->band ? o->band : SC_WARNING_PX; }

typedef struct {
    int session, seq, time, mode, capture, captured;
    int previous, origin, direction, reverse_steps, scale;
    int photo, candidate, edge_count, edge_position;
    bool referenced, conflict;
    const char *state, *first;
} fusion_t;

typedef struct {
    const char *vision, *motion, *reference, *state, *first, *fault;
    int distance, age, counts, position_um;
    bool position_known, reverse;
} fusion_result_t;

/* Process matched snapshots in a single clock domain. No physical output. */
bool sc_fuse(fusion_t *f, const observation_t *o, fusion_result_t *out);
#endif
