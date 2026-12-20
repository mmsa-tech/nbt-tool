// SPDX-License-Identifier: GPL-3.0-only
// pair independently timestamped engine readings and calculate metric horsepower
#include "apps/boost-sport/screens/power/pull.h"
#include <string.h>

enum { PAIR_MS = 220, PS_DIVISOR_TIMES_TWO = 14047, PS_TICK_RANGE = 100 };

void power_init(PowerState *s, unsigned rpm_limit, unsigned nm_limit)
{
    const unsigned step = 2 * PS_DIVISOR_TIMES_TWO * PS_TICK_RANGE;
    memset(s, 0, sizeof *s);
    if (rpm_limit < 6000 || rpm_limit > 9000 || rpm_limit % 1000)
        rpm_limit = 8000;
    switch (nm_limit) {
    case 500: case 600: case 640: case 700: case 750: case 800: case 900: case 1000:
        break;
    default:
        nm_limit = 600;
    }
    s->rpm_limit = rpm_limit;
    s->nm_limit = nm_limit;
    s->ps_limit = (rpm_limit * nm_limit * 3 + step - 1) / step * PS_TICK_RANGE;
}

static void expire(PowerState *s, uint64_t stamp)
{
    if (stamp - s->rpm_stamp > PAIR_MS)
        s->valid &= ~SPORT_RPM;
    if (stamp - s->nm_stamp > PAIR_MS)
        s->valid &= ~SPORT_NM;
    if (s->valid != (SPORT_RPM | SPORT_NM))
        s->live_ps = 0;
    if (s->samples && stamp - s->pair_stamp > POWER_GAP_MS)
        power_pull_end(s);
}

static void reading(PowerState *s, unsigned bit, int in_range)
{
    s->live_ps = 0;
    if (in_range) {
        s->valid |= bit;
        s->pending |= bit;
    } else {
        s->valid &= ~bit;
    }
}

static int horsepower(int rpm, int nm)
{
    int product = rpm * nm * 2;
    int half = PS_DIVISOR_TIMES_TWO / 2;
    return (product + (product < 0 ? -half : half)) / PS_DIVISOR_TIMES_TWO;
}

void power_sample(PowerState *s, uint64_t stamp, int rpm, int nm, unsigned valid)
{
    const unsigned pair = SPORT_RPM | SPORT_NM;
    if (s->seen && stamp <= s->stamp)
        return;
    s->stamp = stamp;
    s->seen = 1;
    expire(s, stamp);
    if (valid & SPORT_RPM) {
        reading(s, SPORT_RPM, rpm >= 0 && rpm <= 9999);
        s->rpm = rpm;
        s->rpm_stamp = stamp;
    }
    if (valid & SPORT_NM) {
        reading(s, SPORT_NM, nm >= -999 && nm <= 2000);
        s->nm = nm;
        s->nm_stamp = stamp;
    }
    s->pending &= s->valid;
    if (s->pending == pair) {
        s->pending = 0;
        s->live_ps = 1;
        s->ps = horsepower(s->rpm, s->nm);
        power_pull_point(s);
        s->pair_stamp = stamp;
    }
}
