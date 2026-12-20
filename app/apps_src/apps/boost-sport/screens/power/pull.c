// SPDX-License-Identifier: GPL-3.0-only
// qualify engine pulls and retain the strongest measured point in each bin
#include "apps/boost-sport/screens/power/pull.h"
#include <string.h>

enum {
    START_LOAD_PERCENT = 55, HOLD_LOAD_PERCENT = 45,
    START_RISE_RPM = 150, MAX_DROP_RPM = 120, PROGRESS_RPM = 25,
    STALL_MS = 650, MIN_SPAN_RPM = 1500, MIN_BINS = 5
};

static void strongest(PowerPoint *dst, PowerPoint point)
{
    if (point.rpm && (!dst->rpm || point.value > dst->value))
        *dst = point;
}

void power_pull_end(PowerState *s)
{
    unsigned i;
    if (s->active && s->high_rpm - s->start_rpm >= MIN_SPAN_RPM && s->bins >= MIN_BINS) {
        s->last = s->live;
        s->complete = 1;
        for (i = 0; i < POWER_BINS; ++i) {
            strongest(&s->best.nm[i], s->live.nm[i]);
            strongest(&s->best.ps[i], s->live.ps[i]);
        }
    }
    memset(&s->live, 0, sizeof s->live);
    s->samples = s->bins = s->active = 0;
}

static void record(PowerState *s)
{
    unsigned i = (s->rpm - POWER_MIN_RPM) / POWER_BIN_RPM;
    PowerPoint nm = {s->rpm, s->nm}, ps = {s->rpm, s->ps};
    s->bins += !s->live.nm[i].rpm;
    strongest(&s->live.nm[i], nm);
    strongest(&s->live.ps[i], ps);
    ++s->samples;
    s->pair_rpm = s->rpm;
}

static void seed(PowerState *s)
{
    s->start_rpm = s->high_rpm = s->rise_rpm = s->rpm;
    s->rise_stamp = s->stamp;
    record(s);
}

void power_pull_point(PowerState *s)
{
    int load = s->nm * 100;
    int start = (int)s->nm_limit * START_LOAD_PERCENT;
    int hold = (int)s->nm_limit * HOLD_LOAD_PERCENT;
    int in_range = s->rpm >= POWER_MIN_RPM && s->rpm <= (int)s->rpm_limit;
    if (s->samples && (!in_range || load < (s->active ? hold : start) ||
        s->high_rpm - s->rpm > MAX_DROP_RPM || s->rpm - s->pair_rpm > POWER_LINK_RPM ||
        s->stamp - s->rise_stamp > STALL_MS || (!s->active && s->rpm < s->pair_rpm)))
        power_pull_end(s);
    if (!in_range)
        return;
    if (!s->samples) {
        if (load >= start)
            seed(s);
        return;
    }
    if (s->rpm > s->high_rpm)
        s->high_rpm = s->rpm;
    if (s->rpm - s->rise_rpm >= PROGRESS_RPM) {
        s->rise_rpm = s->rpm;
        s->rise_stamp = s->stamp;
    }
    record(s);
    if (s->samples >= 3 && s->high_rpm - s->start_rpm >= START_RISE_RPM)
        s->active = 1;
}
