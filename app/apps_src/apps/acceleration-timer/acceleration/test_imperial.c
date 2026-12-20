// SPDX-License-Identifier: GPL-3.0-only
// check the imperial runs: 0-60 and 60-130 mph from km/h samples and the quarter mile from a standstill
#include "apps/acceleration-timer/acceleration/acceleration.h"
#include <assert.h>
#include <stdio.h>

static void stand(AccelerationState *state, uint64_t base_ms)
{
    unsigned ms;
    for (ms = 0; ms <= 1000; ms += 200)
        acceleration_sample(state, base_ms + ms, 0, 1);
    assert(state->armed);
}

static void switching(void)
{
    AccelerationState state = {.seen = 0};
    unsigned lower, upper;
    stand(&state, 0);
    acceleration_sample(&state, 1200, 50, 1);
    acceleration_sample(&state, 1400, 102, 1);
    assert(state.runs[ACC_LAUNCH].last_ms);
    acceleration_units(&state, 1);
    assert(!state.runs[ACC_LAUNCH].last_ms && state.runs[ACC_LAUNCH].phase == ACC_WAITING);
    assert(state.imperial && state.kmh == 102 && state.speed == 634);
    assert(acceleration_view(&state, &lower, &upper) == ACC_LAUNCH && lower == 0 && upper == 600);
    assert(acceleration_goal(&state, ACC_QUARTER)->distance && acceleration_goal(&state, ACC_100_200)->upper == 1300);
    acceleration_units(&state, 1);
    assert(state.speed == 634);
}

// 60 mph is 96.56 km/h and 130 mph is 209.21 km/h
static void speeds(void)
{
    AccelerationState state = {.seen = 0};
    AccelerationRun *launch = &state.runs[ACC_LAUNCH], *rolling = &state.runs[ACC_100_200];
    acceleration_units(&state, 1);
    stand(&state, 0);
    acceleration_sample(&state, 1200, 40, 1);
    acceleration_sample(&state, 1400, 90, 1);
    acceleration_sample(&state, 1600, 100, 1);
    assert(launch->phase == ACC_DONE && launch->last_ms == 532 && launch->trace[launch->count - 1].speed == 600);
    assert(rolling->phase == ACC_RUNNING && rolling->start_ms == 1532);
    acceleration_sample(&state, 1800, 150, 1);
    acceleration_sample(&state, 2000, 205, 1);
    acceleration_sample(&state, 2200, 215, 1);
    assert(rolling->phase == ACC_DONE && rolling->last_ms == 552);
}

// 4 km/h more every 200 ms from rest, 5.56 m/s2: 402.336 m in about 12.0 s at about 241 km/h
static void quarter(void)
{
    AccelerationState state = {.seen = 0};
    AccelerationRun *run = &state.runs[ACC_QUARTER];
    unsigned ms;
    acceleration_units(&state, 1);
    stand(&state, 0);
    for (ms = 1200; run->phase == ACC_RUNNING || ms == 1200; ms += 200)
        acceleration_sample(&state, ms, (ms - 1000) / 50, 1);
    assert(run->phase == ACC_DONE && run->distance_mm >= ACC_QUARTER_MM);
    assert(run->last_ms == 12035 && run->trace[run->count - 1].speed == 1495);
    stand(&state, 20000);
    acceleration_sample(&state, 21200, 30, 1);
    acceleration_sample(&state, 21400, 20, 1);
    assert(run->phase == ACC_ABORTED && run->reason == ACC_SLOWING && run->last_ms == 12035);
}

int main(void)
{
    switching();
    speeds();
    quarter();
    puts("acceleration: imperial checks passed");
    return 0;
}
