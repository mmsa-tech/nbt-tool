// SPDX-License-Identifier: GPL-3.0-only
// check timestamp pairing, pull qualification and the per-bin results
#include "apps/boost-sport/screens/power/replay.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>
#include <string.h>

static void pairing(void)
{
    PowerState s;
    power_init(&s, 8500, 830);
    assert(s.rpm_limit == 8000 && s.nm_limit == 600 && s.ps_limit == 600);
    power_sample(&s, 0, 7023, 0, SPORT_RPM);
    power_sample(&s, 220, 0, 500, SPORT_NM);
    assert(s.live_ps && s.ps == 500 && s.samples == 1);
    power_sample(&s, 220, 9999, 1000, BOTH);
    power_sample(&s, 219, 9999, 1000, BOTH);
    assert(s.rpm == 7023 && s.ps == 500 && s.samples == 1);
    power_sample(&s, 221, 0, 600, SPORT_NM);
    assert(!s.live_ps && s.valid == SPORT_NM && s.pending == SPORT_NM);
    power_sample(&s, 442, 4000, 0, SPORT_RPM);
    assert(!s.live_ps && s.valid == SPORT_RPM);
    power_sample(&s, 550, 0, -250, SPORT_NM);
    assert(s.live_ps && s.ps == -142);
    power_sample(&s, 650, INT_MAX, INT_MIN, BOTH);
    assert(!s.live_ps && !s.valid && !s.pending);
    power_sample(&s, 800, 7000, 500, BOTH);
    power_sample(&s, 1020, 0, 0, 0);
    assert(s.live_ps && s.ps == 498);
    power_sample(&s, 1021, 0, 0, 0);
    assert(!s.live_ps && !s.valid && !s.pending);
    power_sample(&s, 1070, 0, 0, BOTH);
    assert(s.live_ps && s.ps == 0);
}

static void recorded_replay(void)
{
    PowerState s;
    PowerCurve first, best;
    unsigned bin = (3180 - POWER_MIN_RPM) / POWER_BIN_RPM;
    power_init(&s, 8000, 600);
    play(&s, 0, MID_PULL, 0);
    assert(s.active && !s.complete && s.bins > 8 && s.live.nm[bin].value == 562);
    power_init(&s, 8000, 600);
    play(&s, 0, FULL_PULL, 0);
    assert(!s.active && s.complete && s.last.nm[bin].rpm == 3180);
    assert(s.last.ps[(6150 - POWER_MIN_RPM) / POWER_BIN_RPM].value == 440);
    assert(!memcmp(&s.last, &s.best, sizeof s.last));
    first = s.last;
    play(&s, 6000, FULL_PULL, 45);
    assert(s.last.nm[bin].value == 517 && s.best.nm[bin].value == 562);
    assert(!memcmp(&first, &s.best, sizeof first));
    play(&s, 12000, FULL_PULL, -30);
    best = s.best;
    assert(s.last.nm[bin].value == 592 && s.best.nm[bin].value == 592);
    assert(s.best.ps[bin].value > first.ps[bin].value);
    power_sample(&s, 18000, 3000, 530, BOTH);
    power_sample(&s, 18191, 3120, 520, BOTH);
    power_sample(&s, 18401, 3250, 510, BOTH);
    assert(s.active);
    power_sample(&s, 18952, 0, 0, 0);
    assert(!s.active && !s.samples && s.last.nm[bin].value == 592);
    assert(!memcmp(&s.best, &best, sizeof best));
}

static void pull_boundaries(void)
{
    PowerState s;
    unsigned i;
    power_init(&s, 6000, 500);
    for (i = 0; i < 10; ++i)
        power_sample(&s, i * 200, 2000 + i * 200, 274, BOTH);
    assert(!s.active && !s.samples);
    for (i = 0; i <= 6; ++i)
        power_sample(&s, 2000 + i * 200, 2250 + i * 250, i < 3 ? 275 : 225, BOTH);
    assert(s.active && s.bins == 7);
    power_sample(&s, 3400, 3630, 240, BOTH);
    assert(s.active);
    power_sample(&s, 3600, 3629, 240, BOTH);
    assert(!s.active && s.complete && !s.samples);
    power_sample(&s, 3800, 4500, 390, BOTH);
    power_sample(&s, 4000, 4630, 390, BOTH);
    power_sample(&s, 4200, 4730, 390, BOTH);
    assert(s.active);
    for (i = 1; i <= 4; ++i)
        power_sample(&s, 4200 + i * 200, 4730, 390, BOTH);
    assert(!s.active && s.complete);
    power_sample(&s, 5200, 2000, 390, BOTH);
    assert(!s.active && s.bins == 1);
    power_sample(&s, 5400, 3000, 390, BOTH);
    assert(!s.active && s.bins == 1 && s.start_rpm == 3000);
    power_sample(&s, 5600, 6100, 390, BOTH);
    assert(!s.samples);
}

static void independent_maxima(void)
{
    PowerState s;
    unsigned bin = (3000 - POWER_MIN_RPM) / POWER_BIN_RPM;
    int rpm;
    power_init(&s, 8000, 600);
    for (rpm = 2500; rpm <= 4500; rpm += 250) {
        power_sample(&s, (uint64_t)(rpm - 2500), rpm, 500, BOTH);
        if (rpm == 3000)
            power_sample(&s, 650, 3200, 480, BOTH);
    }
    power_sample(&s, 2200, 4500, 120, BOTH);
    assert(s.complete);
    assert(s.last.nm[bin].value == 500 && s.last.nm[bin].rpm == 3000);
    assert(s.last.ps[bin].value == 219 && s.last.ps[bin].rpm == 3200);
    assert(s.best.nm[bin].rpm == 3000 && s.best.ps[bin].rpm == 3200);
}

int main(void)
{
    pairing();
    recorded_replay();
    pull_boundaries();
    independent_maxima();
    puts("Power pairing and pull checks passed");
    return 0;
}
