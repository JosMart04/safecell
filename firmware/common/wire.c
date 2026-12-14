/* CRC-8 with polynomial 0x07 and initial remainder zero. No authentication. */
#include "board.h"
#include <stdio.h>
#include <string.h>

static int fields(char type)
{
    switch (type) {
    case 'Q': return 2;
    case 'S': return 10;
    case 'P': case 'R': return 4;
    case 'B': return 1;
    case 'D': return 3;
    default: return 0;
    }
}

static uint8_t crc(const char *p, size_t n)
{
    uint8_t c = 0;
    while (n--) {
        c ^= (uint8_t)*p++;
        for (int i = 0; i < 8; ++i)
            c = (uint8_t)((c << 1) ^ ((c & 128) ? 7 : 0));
    }
    return c;
}

int encode(char *out, frame_t f)
{
    int n = fields(f.type);
    if (!n) return 0;
    int k = snprintf(out, SC_LINE, "%c 1", f.type);
    for (int i = 0; i < n; i++)
        k += snprintf(out+k, SC_LINE-k, " %lu", (unsigned long)f.v[i]);
    return k + snprintf(out+k, SC_LINE-k, "*%02X\n", (unsigned)crc(out, k));
}

static int parse(char *p, size_t n, frame_t *f)
{
    static const char hex[] = "0123456789ABCDEF";
    if (n < 8 || !fields(*p) || memcmp(p+1, " 1 ", 3) || p[n-3] != '*') return -1;
    uint8_t c = crc(p, n-3);
    if (p[n-2] != hex[c >> 4] || p[n-1] != hex[c & 15]) return -1;
    char *end = p+n-3;
    *f = (frame_t){.type = *p};
    p += 3;
    for (int i = 0; i < fields(f->type); i++) {
        if (p >= end || *p++ != ' ' || p == end || *p < '0' || *p > '9') return -1;
        if (*p == '0' && p+1 < end && p[1] != ' ') return -1;
        uint32_t x = 0;
        while (p < end && *p >= '0' && *p <= '9') {
            unsigned digit = (unsigned)(*p++ - '0');
            if (x > (UINT32_MAX-digit)/10) return -1;
            x = x*10 + digit;
        }
        f->v[i] = x;
    }
    return p == end ? 1 : -1;
}

int decode(line_t *line, char byte, frame_t *out)
{
    if (byte != '\n') {
        if (byte < 32 || byte > 126 || line->used == SC_LINE) line->discard = true;
        else line->text[line->used++] = byte;
        return 0;
    }
    int result = line->discard ? -1 : parse(line->text, line->used, out);
    line->used = 0;
    line->discard = false;
    return result;
}
