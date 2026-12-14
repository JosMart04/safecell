/* Geometry and transport identity are evaluated in the guest, never in the UI. */
#include "sc_fusion.h"
#include <math.h>
#include <stdlib.h>
#include <string.h>

static const unsigned char links[][2] = {
    {0,1},{1,2},{2,3},{3,4},{0,5},{5,6},{6,7},{7,8},{5,9},{9,10},
    {10,11},{11,12},{9,13},{13,14},{14,15},{15,16},{13,17},{17,18},
    {18,19},{19,20},{17,0}
};

static double nearest(point_t p, point_t a, point_t b)
{
    double dx = b.x - a.x, dy = b.y - a.y;
    double length = dx * dx + dy * dy;
    double k = length ? ((p.x - a.x) * dx + (p.y - a.y) * dy) / length : 0;
    k = fmin(1, fmax(0, k));
    return hypot(p.x - a.x - k * dx, p.y - a.y - k * dy);
}

static int cross(point_t a, point_t b, point_t p)
{
    return (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x);
}

static bool opposed(int a, int b)
{
    return (a < 0 && b > 0) || (a > 0 && b < 0);
}

static double segment(point_t a, point_t b, point_t c, point_t d)
{
    if (opposed(cross(a,b,c), cross(a,b,d)) && opposed(cross(c,d,a), cross(c,d,b))) return 0;
    return fmin(fmin(nearest(a,c,d), nearest(b,c,d)), fmin(nearest(c,a,b), nearest(d,a,b)));
}

static int separation(const observation_t *o)
{
    int x = o->zone_x, y = o->zone_y, right = x + o->zone_w, bottom = y + o->zone_h;
    point_t corners[4] = {{x,y},{right,y},{right,bottom},{x,bottom}};
    double best = 2000;
    for (int h = 0; h < o->hands; h++) {
        const point_t *hand = o->joints[h];
        for (unsigned i = 0; i < sizeof links / sizeof links[0]; i++) {
            point_t a = hand[links[i][0]], b = hand[links[i][1]];
            if (a.x >= x && a.x <= right && a.y >= y && a.y <= bottom) return 0;
            for (int j = 0; j < 4; j++)
                best = fmin(best, segment(a, b, corners[j], corners[(j + 1) % 4]));
        }
    }
    return (int)ceil(best);
}

static bool valid(const observation_t *o)
{
    if (o->mode < REPLAY || o->mode > BENCH || o->session < 1 || o->seq < 1 ||
        o->now < 0 || o->capture < 1 || o->captured < 0 || o->captured > o->now ||
        o->quality < DISCONNECTED || o->quality > VISIBLE ||
        o->hands < 0 || o->hands > SC_MAX_HANDS ||
        o->calibrated < 0 || o->calibrated > 1 ||
        o->zone_x < 0 || o->zone_x > 639 || o->zone_y < 0 || o->zone_y > 479 ||
        o->zone_w < 1 || o->zone_w > 640 - o->zone_x ||
        o->zone_h < 1 || o->zone_h > 480 - o->zone_y ||
        o->counts < -1000000 || o->counts > 1000000 ||
        o->microns < 1 || o->microns > 1000 || o->mouse < 0 || o->mouse > 1 ||
        o->photo < -1 || o->photo > 1 || o->action < NONE || o->action > START ||
        (o->mode != REPLAY && (o->action || o->photo != -1 ||
                               (o->mouse && o->mode != BENCH)))) return false;
    for (int h = 0; h < o->hands; h++)
        for (int i = 0; i < SC_POINTS; i++) {
            point_t p = o->joints[h][i];
            if (p.x < -64 || p.x > 704 || p.y < -64 || p.y > 544) return false;
        }
    return true;
}

static void workpiece(fusion_t *f, const observation_t *o, fusion_result_t *r)
{
    int dx = o->counts - f->previous;
    f->previous = o->counts;
    if (o->mouse && dx < 0 && f->reverse_steps < 3) f->reverse_steps++;
    if (!o->mouse || dx >= 0) f->reverse_steps = 0;
    if (!o->mouse || o->photo < 0) {
        f->referenced = false;
        f->photo = -1;
        f->edge_count = 0;
    } else {
        if (dx) f->direction = dx > 0 ? 1 : -1;
        /* Confirm the edge twice, retaining the count at the first observation.
         * A reverse crossing cannot establish a new origin. */
        if (o->photo != f->candidate || !f->edge_count) {
            f->candidate = o->photo;
            f->edge_position = o->counts;
            f->edge_count = 1;
        } else if (f->edge_count == 1) {
            f->edge_count = 2;
            if (f->photo == 0 && o->photo == 1 && f->direction > 0) {
                if (f->referenced && abs(f->edge_position - f->origin) > 40) {
                    f->conflict = true;
                    f->referenced = false;
                } else if (!f->conflict) {
                    f->origin = f->edge_position;
                    f->referenced = true;
                }
            }
            f->photo = o->photo;
        }
    }
    r->counts = o->counts;
    r->motion = !o->mouse ? "UNAVAILABLE" : dx < 0 ? "REVERSE" : dx > 0 ? "FORWARD" : "PAUSED";
    r->reverse = f->reverse_steps >= 3;
    r->reference = f->conflict ? "INCOHERENT" : o->photo < 0 || !o->mouse ? "UNAVAILABLE" :
                   f->referenced ? "VALID" : "WAITING";
    r->position_known = f->referenced;
    r->position_um = (o->counts - f->origin) * o->microns;
}

bool sc_fuse(fusion_t *f, const observation_t *o, fusion_result_t *r)
{
    if (!valid(o) || o->session < f->session) return false;
    if (o->session != f->session) {
        *f = (fusion_t){.session=o->session, .mode=o->mode, .previous=o->counts, .photo=-1,
                        .scale=o->microns, .state="LOCKED", .first="BOOT"};
    }
    if (o->seq <= f->seq || o->now < f->time || o->mode != f->mode || f->scale != o->microns ||
        o->capture < f->capture || o->captured < f->captured ||
        (f->seq && (o->capture == f->capture) != (o->captured == f->captured))) return false;
    f->seq = o->seq;
    f->time = o->now;
    f->capture = o->capture;
    f->captured = o->captured;
    *r = (fusion_result_t){.distance=-1, .age=o->now-o->captured, .fault="NONE"};
    workpiece(f, o, r);
    if (o->quality == DISCONNECTED) r->vision = "VISION UNAVAILABLE";
    else if (r->age >= SC_VISION_MS) r->vision = "VISION STALE";
    else if (!o->calibrated) r->vision = "CALIBRATION REQUIRED";
    else if (!o->hands) r->vision = o->quality == UNCERTAIN ? "VISIBILITY UNCERTAIN" : "NO HAND DETECTED";
    else {
        r->distance = separation(o);
        /* A second uncertain palm must not hide a known zone intersection. */
        r->vision = !r->distance ? "ZONE ENTRY" : r->distance <= SC_WARNING_PX ? "PROXIMITY WARNING" :
                    o->quality == UNCERTAIN ? "VISIBILITY UNCERTAIN" : "HAND TRACKED";
    }
    /* Replay has its own state. The simulator guard reports observations by
     * IPC and leaves all actual permit decisions to the QNX supervisor. */
    if (o->mode != REPLAY) {
        r->state = "ADVISORY";
        r->first = "NONE";
        return true;
    }
    if (f->conflict) r->fault = "INCOHERENT";
    else if (r->distance < 0) r->fault = "VISION_LOST";
    else if (r->distance <= SC_WARNING_PX) r->fault = "PROXIMITY";
    else if (o->quality != VISIBLE) r->fault = "VISION_LOST";
    else if (r->reverse) r->fault = "REVERSE";
    else if (!r->position_known) r->fault = "NO_REFERENCE";
    if (strcmp(r->fault, "NONE")) {
        if (strcmp(f->state, "LOCKED")) f->first = r->fault;
        f->state = "LOCKED";
    } else if (o->action == RESET && !strcmp(f->state, "LOCKED")) {
        f->state = "READY";
    } else if (o->action == START && !strcmp(f->state, "READY")) {
        f->state = "RUNNING";
        f->first = "NONE";
    }
    r->state = f->state;
    r->first = f->first;
    return true;
}
