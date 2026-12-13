/*
 * Replay one contiguous case at a time in file order. Each row supplies the
 * same event and synthetic clock reading to both evaluations. No device I/O.
 */
#include <errno.h>
#include <inttypes.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "sc_core.h"

#define INPUT_HEADER "case_id,t_ms,event,session,seq,value"
#define OUTPUT_HEADER "case_id,t_ms,event,b_state,b_reason,b_allow,a_state,a_reason,a_allow"
#define MAX_LINE 512
#define MAX_ID 63

/* Read a bounded ASCII record, rejecting embedded NULs and partial records. */
static int read_line(FILE *in, char *line)
{
    size_t n = 0;
    int ch;
    while ((ch = fgetc(in)) != EOF && ch != '\n') {
        if (ch == 0 || n >= MAX_LINE - 1)
            return -1;
        line[n++] = (char)ch;
    }
    if (ch == EOF && n == 0)
        return 0;
    if (ch == '\n' && n && line[n - 1] == '\r')
        n--;
    line[n] = '\0';
    return 1;
}

static int decimal(const char *s)
{
    return *s && strspn(s, "0123456789") == strlen(s);
}

static int parse_u32(const char *s, uint32_t *out)
{
    if (!decimal(s))
        return 0;
    errno = 0;
    uintmax_t v = strtoumax(s, NULL, 10);
    if (errno || v > UINT32_MAX)
        return 0;
    *out = (uint32_t)v;
    return 1;
}

static int parse_i32(const char *s, int32_t *out)
{
    if (!decimal(*s == '-' ? s + 1 : s))
        return 0;
    errno = 0;
    intmax_t v = strtoimax(s, NULL, 10);
    if (errno || v < INT32_MIN || v > INT32_MAX)
        return 0;
    *out = (int32_t)v;
    return 1;
}

/* Replace exactly five separators. Reject extra fields, including answers. */
static int parse_row(char *line, uint32_t *t, sc_event_t *ev)
{
    char *f[6] = {line};
    for (size_t i = 1; i < 6; i++) {
        char *sep = strchr(f[i - 1], ',');
        if (!sep)
            return 0;
        *sep = '\0';
        f[i] = sep + 1;
    }
    static const char allowed[] = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-";
    size_t len = strlen(f[0]);
    if (!len || len > MAX_ID || strspn(f[0], allowed) != len || strchr(f[5], ',') ||
        !parse_u32(f[1], t) || sc_event_from_name(f[2], &ev->type) != 0)
        return 0;

    switch (ev->type) {
    case SC_EV_SESSION:
        return parse_u32(f[3], &ev->session) && ev->session && !*f[4] && !*f[5];
    case SC_EV_SAMPLE:
    case SC_EV_BAD_FRAME:
        return parse_u32(f[3], &ev->session) && parse_u32(f[4], &ev->seq) &&
               parse_i32(f[5], &ev->value);
    default:
        return !*f[3] && !*f[4] && !*f[5];
    }
}

static int replay(FILE *in)
{
    char line[MAX_LINE], current_case[MAX_ID + 1] = "";
    sc_core_t b, a;
    size_t lineno = 0, rows = 0;
    uint32_t last_t = 0;

    if (puts(OUTPUT_HEADER) == EOF)
        return 2;
    for (;;) {
        int status = read_line(in, line);
        if (ferror(in))
            return 2;
        if (status == 0)
            break;
        lineno++;
        if (status > 0 && lineno == 1 && strcmp(line, INPUT_HEADER) == 0)
            continue;

        sc_event_t ev = {0};
        uint32_t t;
        if (status < 0 || !parse_row(line, &t, &ev) ||
            (strcmp(current_case, line) == 0 && t < last_t)) {
            fprintf(stderr, "line %zu: invalid input or backward clock\n", lineno);
            return 1;
        }
        if (strcmp(current_case, line) != 0) {
            strcpy(current_case, line); /* parse_row checked the ID length */
            sc_init(&b, SC_MODE_B_FRESHNESS, SC_DEFAULT_STALE_MS);
            sc_init(&a, SC_MODE_A_HEARTBEAT, SC_DEFAULT_STALE_MS);
        }
        last_t = t;
        sc_output_t ob = sc_step(&b, &ev, t);
        sc_output_t oa = sc_step(&a, &ev, t);
        if (printf("%s,%" PRIu32 ",%s,%s,%s,%d,%s,%s,%d\n", current_case, t,
                   sc_event_name(ev.type), sc_state_name(ob.state), sc_reason_name(ob.reason),
                   ob.allow, sc_state_name(oa.state), sc_reason_name(oa.reason), oa.allow) < 0)
            return 2;
        rows++;
    }
    if (!rows) {
        fprintf(stderr, "no input events\n");
        return 1;
    }
    if (fflush(stdout) == EOF)
        return 2;
    fprintf(stderr, "rows=%zu malformed=0\n", rows);
    return 0;
}

int main(int argc, char **argv)
{
    if (argc > 2) {
        fprintf(stderr, "usage: sc-replay [inputs.csv]\n");
        return 2;
    }
    FILE *in = argc == 1 ? stdin : fopen(argv[1], "rb");
    if (!in) {
        perror(argv[1]);
        return 2;
    }
    int result = replay(in);
    if (in != stdin && fclose(in) != 0)
        return 2;
    return result;
}
