/* SPDX-License-Identifier: GPL-3.0-only */
/* the decisions against a played cluster: areas by name, the line's text, silence while a route runs */
#include "dials.h"
#include <stdio.h>
#include <string.h>

static int failed, count[0x1000], guided, shown[64], texts, answer = 1, exist = 1;
static unsigned long long now = 1000;
static struct dials d;
static char text[128];
static struct { unsigned fkt, op, len; unsigned char b[8]; } queue[512];
static int queued;

static void check(const char *what, int ok) { printf("%-66s %s\n", what, ok ? "OK" : "FAIL"); failed += !ok; }

static void reply(unsigned fkt, unsigned op, const unsigned char *b, unsigned len)
{
    if (queued == 512) return;
    queue[queued].fkt = fkt; queue[queued].op = op; queue[queued].len = len > 8 ? 8 : len;
    memcpy(queue[queued++].b, b, len > 8 ? 8 : len);
}

static int send(unsigned fblock, unsigned fkt, unsigned op, const unsigned char *b, unsigned len, void *user)
{
    const unsigned area = len > 1 ? b[0] << 8 | b[1] : 0;
    (void)user;
    count[fkt]++;
    if (fblock == 0x52) { guided = b[0]; check("guidance is a status", fkt == 0x276 && op == 0xC && len == 1); return 0; }
    if (!answer) return 0;
    if (fkt == 0x201) {
        unsigned char r[4] = {b[0], b[1], 0, 0};
        r[3] = !strcmp((const char *)b + 3, "TopFrame") ? 1 : 14;
        if (exist) reply(fkt, 0xD, r, 4); else reply(fkt, 0x9, (const unsigned char *)"\7\1", 2);
        return 0;
    }
    if (area != 1 && area != 14) check("only our two areas", 0);
    if (fkt == 0x204) shown[area] = b[2];
    if (fkt == 0x210) {
        unsigned i, n = 0;
        texts++;
        for (i = 3; i + 1 < len; i += 2) { if (b[i]) check("Latin letters", 0); text[n++] = (char)b[i + 1]; }
        if (area != 14 || b[2] || i != len || text[n - 1] || strlen(text) + 1 != n || n > 55 || len > 128)
            check("whole text, not longer than the cluster takes", 0);
    } else if (fkt != 0x204) check("only text and visibility", 0);
    reply(fkt, 0xD, b, len);
    return 0;
}

static void run(int ms, struct dials_input in)
{
    int i, k;
    for (i = 0; i < ms; i += 250) {
        dials_step(&d, now, &in);
        for (k = 0; k < queued; k++) dials_receive(&d, now + 50, queue[k].fkt, queue[k].op, queue[k].b, queue[k].len);
        queued = 0;
        now += 250;
    }
}

int main(void)
{
    struct dials_input in = {1, 0, 102, 95};
    int before, i;
    dials_init(&d, send, 0);
    exist = 0;
    run(4000, in);
    check("no areas yet: searching, nothing drawn", d.state == DIALS_SEARCH && !count[0x210] && !count[0x276]);
    run(20000, in);
    check("still none: said so", d.state == DIALS_NO_FIELD);
    exist = 1;
    run(25000, in);
    check("found by name later, shown", d.state == DIALS_SHOWN && d.street == 14 && shown[1]);
    check("field open", shown[14] == 1 && guided == 1);
    check("the line: 33 spaces for the head-up display, then the values",
          strspn(text, " ") == 33 && !strcmp(text + 33, "Oil 102\xB0  H2O 95\xB0"));
    before = texts;
    run(4000, in);
    check("same values: nothing is written", texts == before);
    in.oil = in.coolant = 199;
    run(500, in);
    before = texts;
    in.oil = 103;
    in.coolant = 95;
    run(500, in);
    check("new value: written once", texts == before + 1 && strstr(text, "Oil 103"));
    in.oil = NO_VALUE;
    run(500, in);
    check("no value: dashes", !strcmp(text + 33, "Oil --  H2O 95\xB0"));
    before = count[0x276];
    run(11000, in);
    check("field opened again every 5 s", count[0x276] - before == 2);
    in.route = 1;
    run(500, in);
    check("route: blank, and its field left open", shown[14] && !strcmp(text, " ") && guided == 1 && d.state == DIALS_ROUTE);
    in.route = 0;
    run(500, in);
    check("route over: back", shown[14] == 1 && strstr(text, "H2O 95") && d.state == DIALS_SHOWN);
    {
        static const unsigned char street[4] = {0, 14, 1, 0};
        dials_receive(&d, now, 0x210, 0xD, street, 4);
        before = texts;
        in.route = 1;
        run(500, in);
        check("the route wrote its street first: not wiped", texts == before && d.state == DIALS_ROUTE);
        in.route = 0;
        run(500, in);
    }
    {
        static const unsigned char foreign[3] = {0, 14, 99};
        int sent;
        dials_receive(&d, now, 0x21D, 0xD, foreign, 3);
        run(4000, in);
        check("a stray answer changes nothing", d.state == DIALS_SHOWN);
        for (i = 0; i < 200; i++) dials_receive(&d, now, 0x21D, 0xD, foreign, 3);
        sent = count[0x204] + count[0x210] + count[0x276];
        run(15000, in);
        check("the navigation draws: silent at once", d.state == DIALS_ROUTE &&
              sent == count[0x204] + count[0x210] + count[0x276]);
        run(10000, in);
        check("20 s after its last drawing: back", d.state == DIALS_SHOWN);
    }
    answer = 0;
    run(30000, in);
    check("cluster silent: searching again", d.state == DIALS_SEARCH && !d.frame);
    answer = 1;
    run(4000, in);
    check("cluster back: shown", d.state == DIALS_SHOWN);
    dials_receive(&d, now, 0x204, 0x9, (const unsigned char *)"\7\1", 2);
    in.on = 0;
    run(500, in);
    in.on = 1;
    run(4000, in);
    in.on = 0;
    run(500, in);
    check("off: hidden and closed", !shown[14] && !strcmp(text, " ") && guided == 0 && d.state == DIALS_OFF);
    before = 0;
    for (i = 0; i < 0x1000; i++) before += count[i];
    run(60000, in);
    for (i = 0; i < 0x1000; i++) before -= count[i];
    check("off: nothing is sent", before == 0);
    printf("%d failed\n", failed);
    return failed != 0;
}
