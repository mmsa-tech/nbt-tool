/* SPDX-License-Identifier: GPL-3.0-only */
/* The cluster (6WA) draws by itself; the head unit names areas and sends their contents: MOST function block 82,
 * "HUDTerminal". BMW's navigation makes the areas at every start and writes the next street into "ComingStreet". The
 * areas' numbers differ between cars, so they are asked for by name (function 201) and never guessed. This program
 * makes no area and changes no other: it writes into that one while no route runs.
 *
 * The head-up display shows the same text, but in one line, where the cluster has two and wraps. So the line starts
 * with LEAD spaces: the cluster puts the values into its second line, on the head-up display they stand right of its
 * edge. Seen with 6WA software 006_041: 30 spaces and more hide it there, 29 show a piece; the cluster takes 54
 * characters in UTF-16 and only 47 in Latin-1, so the longest line, 18 characters, has room up to 36 spaces. */
#include "dials.h"
#include <stdio.h>
#include <string.h>

enum { TERMINAL = 0x82, NAVIGATION = 0x52 };
enum { GET_NUMBER = 0x201, SHOW = 0x204, SWAP = 0x20E, TEXT = 0x210, POLYGON = 0x21D,
       MOVE = 0xC06, BAR = 0x227, NAV_LIST = 0xC09, GUIDANCE = 0x276 };
enum { REQUEST = 6, RESULT = 0xD, ERROR = 0x9, STATUS = 0xC };
enum { UTF16 = 0, LATIN = 1, LEAD = 33 };
/* the two questions carry a number of their own: answers to the navigation's questions are not taken for ours */
enum { HANDLE = 0x5450 };
static const char *const NAMES[2] = {"TopFrame", "ComingStreet"};

enum { ask_again_ms = 3000, no_field_after = 5, no_field_again_ms = 20000, refresh_ms = 5000, rewrite_ms = 30000,
       silent_ms = 20000, eager_rounds = 40, route_rest_ms = 20000, own_answer_ms = 8000 };

void dials_init(struct dials *d, dials_send_fn send, void *user)
{
    memset(d, 0, sizeof *d);
    d->send = send;
    d->user = user;
}

static void command(struct dials *d, unsigned long long now, unsigned fkt, const unsigned char *data, unsigned len)
{
    d->pending[d->next].fkt = (unsigned short)fkt;
    d->pending[d->next].first = data[0];
    d->pending[d->next].second = data[1];
    d->pending[d->next].at = now;
    d->next = (d->next + 1) % DIALS_PENDING;
    if (!d->unanswered) d->unanswered = now;
    d->send(TERMINAL, fkt, REQUEST, data, len, d->user);
}

static void area_byte(struct dials *d, unsigned long long now, unsigned fkt, unsigned area, unsigned value)
{
    const unsigned char b[3] = {(unsigned char)(area >> 8), (unsigned char)area, (unsigned char)value};
    command(d, now, fkt, b, 3);
}

static void ask(struct dials *d, unsigned long long now)
{
    unsigned i;
    d->asked = now;
    d->rounds++;
    for (i = 0; i < 2; i++) {
        unsigned char b[32];
        const unsigned n = (unsigned)strlen(NAMES[i]);
        b[0] = HANDLE >> 8;
        b[1] = (unsigned char)(HANDLE + i);
        b[2] = LATIN;
        memcpy(b + 3, NAMES[i], n + 1);
        command(d, now, GET_NUMBER, b, 4 + n);
    }
}

static int found(const struct dials *d) { return d->frame && d->street; }

static void forget(struct dials *d)
{
    d->frame = d->street = 0;
    d->visible = 0;
    d->unanswered = d->asked = 0;
    d->rounds = d->refused = 0;
}

/* the text is Latin-1 here; its characters have the same numbers in UTF-16 */
static void put_text(struct dials *d, unsigned long long now, const char *text)
{
    unsigned char b[5 + 2 * sizeof d->line];
    unsigned n = 3;
    b[0] = (unsigned char)(d->street >> 8);
    b[1] = (unsigned char)d->street;
    b[2] = UTF16;
    for (; *text; text++) { b[n++] = 0; b[n++] = (unsigned char)*text; }
    b[n++] = 0;
    b[n++] = 0;
    command(d, now, TEXT, b, n);
    d->taken = 0;
    d->drawn = now;
}

/* a value that cannot be right is no value */
static void words(int value, char out[8])
{
    if (value < -50 || value > 199) snprintf(out, 8, "--");
    else snprintf(out, 8, "%d\xB0", value);
}

/* "route guidance active": the cluster opens its navigation fields with it, as at the start of BMW's own route */
static void guidance(struct dials *d, int on)
{
    const unsigned char b[1] = {(unsigned char)on};
    d->send(NAVIGATION, GUIDANCE, STATUS, b, 1, d->user);
}

static void hide(struct dials *d, unsigned long long now, int route)
{
    if (!d->visible) return;
    d->visible = 0;
    /* a route needs the field: it stays open, and the route's own street is not wiped */
    if (!d->taken) put_text(d, now, " ");
    if (route) return;
    area_byte(d, now, SHOW, d->street, 0);
    guidance(d, 0);
}

static void open_field(struct dials *d, unsigned long long now)
{
    d->refreshed = now;
    area_byte(d, now, SHOW, d->frame, 1);
    area_byte(d, now, SHOW, d->street, 1);
    guidance(d, 1);
}

static void show(struct dials *d, unsigned long long now, const struct dials_input *in)
{
    char oil[8], coolant[8], line[sizeof d->line];
    words(in->oil, oil);
    words(in->coolant, coolant);
    snprintf(line, sizeof line, "%*sOil %s  H2O %s", LEAD, "", oil, coolant);
    if (!d->visible || strcmp(line, d->line) || now - d->drawn >= rewrite_ms) {
        memcpy(d->line, line, sizeof line);
        put_text(d, now, line);
    }
    /* again now and then: a warning message closes the field */
    if (!d->visible || now - d->refreshed >= refresh_ms) open_field(d, now);
    d->visible = 1;
}

void dials_receive(struct dials *d, unsigned long long now, unsigned fkt, unsigned op, const unsigned char *data,
                   unsigned len)
{
    unsigned i, ours = 0;
    if (op != RESULT && op != ERROR) return;
    if (fkt == GET_NUMBER && op == RESULT && len >= 4 && data[0] == HANDLE >> 8 && data[1] >= (HANDLE & 255) &&
        data[1] < (HANDLE & 255) + 2) {
        const unsigned which = data[1] - (HANDLE & 255), number = (unsigned)data[2] << 8 | data[3];
        if (which) d->street = number;
        else d->frame = number;
        d->unanswered = 0;
        return;
    }
    for (i = 0; i < DIALS_PENDING && !ours; i++) {
        if (d->pending[i].fkt != fkt || now - d->pending[i].at > own_answer_ms) continue;
        if (op == RESULT && len >= 2 && (data[0] != d->pending[i].first || data[1] != d->pending[i].second)) continue;
        d->pending[i].fkt = 0;
        ours = 1;
    }
    if (ours) {
        d->unanswered = 0;
        if (op != ERROR) return;
        if (fkt == GET_NUMBER) d->refused++;
        else forget(d);                                    /* the cluster started again: its areas are new */
        return;
    }
    /* somebody else draws, BMW's navigation or the phone's: a few answers within 3 s, not a single stray one */
    if (op != RESULT || (fkt != TEXT && fkt != POLYGON && fkt != SWAP && fkt != MOVE && fkt != BAR && fkt != NAV_LIST)) return;
    if (fkt == TEXT && len >= 2 && ((unsigned)data[0] << 8 | data[1]) == d->street) d->taken = 1;
    if (now - d->foreign_first > 3000) { d->foreign_first = now; d->foreign = 0; }
    if (++d->foreign >= 4) {
        d->foreign_until = now + route_rest_ms;
        d->visible = 0;                                    /* it is theirs now: nothing more is sent, not even a hide */
    }
}

void dials_step(struct dials *d, unsigned long long now, const struct dials_input *in)
{
    if (!in->on) {
        hide(d, now, in->route || now < d->foreign_until);
        d->state = DIALS_OFF;
        return;
    }
    if (in->route || now < d->foreign_until) {
        hide(d, now, 1);
        d->state = DIALS_ROUTE;
        return;
    }
    if (found(d) && d->unanswered && now - d->unanswered > silent_ms) forget(d);
    if (!found(d)) {
        const int none = d->refused >= no_field_after * 2;
        d->state = none ? DIALS_NO_FIELD : DIALS_SEARCH;
        /* the navigation makes the areas within the first two minutes; a cluster that sleeps is asked rarely */
        if (!d->asked || now - d->asked >= (none || d->rounds > eager_rounds ? no_field_again_ms : ask_again_ms))
            ask(d, now);
        return;
    }
    show(d, now, in);
    d->state = DIALS_SHOWN;
}
