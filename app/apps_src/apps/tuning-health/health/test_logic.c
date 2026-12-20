// SPDX-License-Identifier: GPL-3.0-only
// verify decoding, reply age, missing readings and the request schedule
#include "apps/tuning-health/health/health.h"
#include <assert.h>
#include <limits.h>
#include <stdio.h>

static void reply(HealthState *state, unsigned did, unsigned raw, uint64_t stamp_ms)
{
    unsigned char payload[] = {raw >> 8, raw & 255};
    assert(health_reply(state, did, payload, 2, stamp_ms));
}

static void examples(void)
{
    HealthState state = {.now_ms = 0};
    reply(&state, 0x4201, 25600, 13);
    reply(&state, 0x4205, 28160, 381);
    reply(&state, 0x4ab0, 57600, 702);
    HealthComparison boost = health_compare(&state, HEALTH_BOOST);
    assert(boost.actual == 120 && boost.target == 125 && boost.difference == -5 && boost.paired);
    assert(state.values[HEALTH_BOOST].units == 56320 && !boost.saturated);
    reply(&state, 0x58ef, 36000, 1003);
    reply(&state, 0x4ac4, 38000, 1310);
    HealthComparison rail = health_compare(&state, HEALTH_RAIL);
    assert(rail.actual == 180 && rail.target == 190 && rail.difference == -10 && rail.paired);
    reply(&state, 0x582c, 3441, 1661);
    reply(&state, 0x5816, 3400, 2059);
    HealthComparison lambda = health_compare(&state, HEALTH_LAMBDA);
    assert(lambda.actual == 84 && lambda.target == 83 && lambda.difference == 1 && lambda.paired);
    assert(health_reply(&state, 0x580f, (unsigned char[]){120}, 1, 2374));
    assert(health_temperature(&state, HEALTH_CHARGE) == 42);
    assert(health_reply(&state, 0x580f, (unsigned char[]){0}, 1, 2670));
    assert(health_temperature(&state, HEALTH_CHARGE) == -48);
    assert(health_reply(&state, 0x580f, (unsigned char[]){255}, 1, 2973));
    assert(state.values[HEALTH_CHARGE].units == 573 && health_temperature(&state, HEALTH_CHARGE) == 143);
}

static void schedule(void)
{
    HealthState state = {.now_ms = 0};
    unsigned i;
    assert(health_due(&state, 1) == 255);
    for (i = 0; i < HEALTH_OIL; ++i) {
        unsigned char data[2] = {0};
        assert(health_reply(&state, health_did(i), data, i == HEALTH_CHARGE ? 1 : 2, 100));
    }
    assert(health_due(&state, 1749) == 60);
    assert(health_due(&state, 1750) == 63);
    assert(health_due(&state, 3100) == 127);
    assert(health_due(&state, 10100) == 255);
}

static void refusal(void)
{
    HealthState state = {.now_ms = 0};
    const unsigned char pair[] = {0, 0};
    health_missing(&state, 0x4201, 0);
    health_missing(&state, 0x4201, 7);
    assert(!health_reply(&state, 0x4201, pair, 1, 10));
    assert(!health_reply(&state, 0x580f, pair, 2, 10));
    assert(!health_reply(&state, 0x4201, 0, 2, 10));
    reply(&state, 0x4201, 25600, 11);
    health_missing(&state, 0x4201, 23);
    assert(health_status(&state, HEALTH_AMBIENT) == HEALTH_FRESH);
    health_missing(&state, 0x4201, 47);
    health_missing(&state, 0x4201, 83);
    assert(health_status(&state, HEALTH_AMBIENT) == HEALTH_REFUSED);
    assert(!health_reply(&state, 0x4201, pair, 2, 91));
    assert(health_due(&state, 10100) == 127);
}

static void gaps(void)
{
    HealthState state = {.now_ms = 0};
    SportData cds = {.oil = -40, .coolant = 200, .valid = SPORT_OIL | SPORT_COOLANT};
    health_sample(&state, &cds, 60);
    reply(&state, 0x4205, 28160, 72);
    reply(&state, 0x4ab0, 65535, 672);
    HealthComparison boost = health_compare(&state, HEALTH_BOOST);
    assert(boost.actual_status == HEALTH_STALE && boost.paired && boost.saturated && boost.difference == -36);
    reply(&state, 0x4ab0, 65535, 673);
    assert(!health_compare(&state, HEALTH_BOOST).paired);
    health_sample(&state, 0, 3060);
    assert(health_status(&state, HEALTH_OIL) == HEALTH_FRESH);
    health_sample(&state, 0, 3061);
    assert(health_status(&state, HEALTH_OIL) == HEALTH_STALE);
    cds.oil = INT_MAX;
    cds.valid = SPORT_OIL;
    health_sample(&state, &cds, 3901);
    assert(health_status(&state, HEALTH_OIL) == HEALTH_STALE);
    assert(health_status(&state, HEALTH_COOLANT) == HEALTH_STALE);
    reply(&state, 0x4205, 65535, 3905);
    reply(&state, 0x4ab0, 65535, 4051);
    reply(&state, 0x4201, 25600, 4213);
    boost = health_compare(&state, HEALTH_BOOST);
    assert(boost.actual == 412 && boost.target == 156 && boost.difference == 256);
    health_sample(&state, 0, 8905);
    assert(health_compare(&state, HEALTH_BOOST).paired);
    health_sample(&state, 0, 8906);
    assert(!health_compare(&state, HEALTH_BOOST).paired);
    assert(health_status(&state, HEALTH_BOOST_TARGET) == HEALTH_FRESH);
}

// zeros of the right size keep the schedule but never pass for a healthy engine
static void zeros(void)
{
    HealthState state = {.now_ms = 0};
    unsigned i;
    for (i = 0; i < HEALTH_CHARGE; ++i)
        reply(&state, health_did(i), 0, 100 + 30 * i);
    reply(&state, 0x4201, 0, 400);
    for (i = HEALTH_BOOST; i <= HEALTH_LAMBDA; i += 2) {
        const HealthComparison c = health_compare(&state, (enum HealthChannel)i);
        assert(c.paired == (i == HEALTH_RAIL) && !c.outside_tolerance);
    }
    assert(health_status(&state, HEALTH_AMBIENT) == HEALTH_STALE && health_due(&state, 401) == 124);
    reply(&state, 0x4201, 65535, 402);
    assert(health_status(&state, HEALTH_AMBIENT) == HEALTH_STALE);
    reply(&state, 0x4201, 25600, 403);
    assert(health_status(&state, HEALTH_AMBIENT) == HEALTH_FRESH);
}

static void recorded_oil(void)
{
    HealthState state = {.now_ms = 0};
    const unsigned char frame[] = {0x62, 0x44, 0x02, 0x00, 0xba};
    SportData cds = {.oil = 92, .valid = SPORT_OIL};
    health_sample(&state, &cds, 199);
    assert(!health_reply(&state, frame[1] * 256 + frame[2], frame + 3, 2, 402));
    assert(health_temperature(&state, HEALTH_OIL) == 92 && state.values[HEALTH_OIL].stamp_ms == 199);
}

int main(void)
{
    examples();
    schedule();
    refusal();
    gaps();
    recorded_oil();
    zeros();
    puts("Health logic: decoding, schedule, refusal, CDS routing and age checks passed");
    return 0;
}
