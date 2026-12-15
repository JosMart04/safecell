/* SPDX-License-Identifier: MIT */
#ifndef SC_BOARD_H
#define SC_BOARD_H
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>

enum { SC_LINE = 144, SC_WINDOW = 8, SC_PERIOD = 20, SC_RESPONSE = 150, SC_LEASE = 250 };
enum { DISABLED, ARMED, ACTIVE, EXPIRED, STOPPED, EXHAUSTED };
typedef struct { char text[SC_LINE]; size_t used; bool discard; } line_t;
typedef struct { char type; uint32_t v[10]; } frame_t;
typedef struct { uint32_t seq, time, session, epoch; } sample_t;
typedef struct {
    uint32_t boot, epoch, seq, session, ack, since, rejected, expiries;
    uint32_t response_ms, lease_ms, last_tick;
    unsigned state;
    bool stop, photo, was_active, alarm;
    uint32_t alarm_since;
    sample_t recent[SC_WINDOW];
} board_t;

int encode(char *out, frame_t frame);
int decode(line_t *line, char byte, frame_t *out);
void board_init(board_t *b, uint32_t boot, uint32_t response, uint32_t lease);
void tick(board_t *b, uint32_t now, bool stop, bool photo);
int receive(board_t *b, uint32_t now, frame_t input, char *reply);
#endif
