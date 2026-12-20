// SPDX-License-Identifier: GPL-3.0-only
// check sample timing, discontinuities, trace retention and recorded replay
#include "apps/acceleration-timer/acceleration/acceleration.h"
#include <assert.h>
#include <inttypes.h>
#include <stdio.h>

static void stand(AccelerationState *state, uint64_t base_ms)
{
    unsigned ms;
    for (ms = 0; ms <= 1000; ms += 200) {
        acceleration_sample(state, base_ms + ms, 0, 1);
        assert(state->armed == (ms == 1000));
    }
}

static void crossings(void)
{
    AccelerationState state = {.seen = 0};
    AccelerationRun *launch = &state.runs[ACC_LAUNCH];
    AccelerationRun *rolling = &state.runs[ACC_100_200];
    AccelerationRun *passing = &state.runs[ACC_80_120];
    stand(&state, 0);
    acceleration_sample(&state, 1200, 18, 1);
    acceleration_sample(&state, 1400, 60, 1);
    acceleration_sample(&state, 1570, 99, 1);
    assert(launch->phase == ACC_RUNNING && launch->start_ms == 1000 && launch->elapsed_ms == 570);
    assert(passing->start_ms == 1487 && !passing->last_ms);
    acceleration_sample(&state, 1800, 103, 1);
    assert(launch->last_ms == 628 && launch->best_ms == 628 && launch->new_best);
    assert(launch->trace[0].speed == 0 && launch->trace[launch->count - 1].speed == 1000);
    acceleration_sample(&state, 2060, 123, 1);
    assert(passing->last_ms == 534 && rolling->phase == ACC_RUNNING);
    acceleration_sample(&state, 2300, 146, 1);
    acceleration_sample(&state, 2530, 190, 1);
    acceleration_sample(&state, 2780, 210, 1);
    assert(rolling->phase == ACC_DONE && rolling->last_ms == 1027);
    stand(&state, 3000);
    acceleration_sample(&state, 4200, 26, 1);
    acceleration_sample(&state, 4410, 58, 1);
    acceleration_sample(&state, 4600, 90, 1);
    acceleration_sample(&state, 4810, 100, 1);
    assert(launch->last_ms == 810 && launch->best_ms == 628 && !launch->new_best);
    acceleration_sample(&state, 4990, 86, 1);
    assert(passing->phase == ACC_ABORTED && passing->last_ms == 534);
    assert(rolling->phase == ACC_ABORTED && rolling->last_ms == 1027);
}

static void interruptions(void)
{
    AccelerationState state = {.seen = 0};
    AccelerationRun *run = &state.runs[ACC_80_120];
    acceleration_sample(&state, 0, 76, 1);
    acceleration_sample(&state, 650, 90, 1);
    assert(run->phase == ACC_RUNNING && run->start_ms == 186);
    acceleration_sample(&state, 650, 120, 1);
    acceleration_sample(&state, 640, 130, 1);
    acceleration_expire(&state, 1300);
    assert(state.kmh == 90 && run->phase == ACC_RUNNING);
    acceleration_expire(&state, 1301);
    assert(!state.valid && run->reason == ACC_GAP && !run->last_ms);
    acceleration_sample(&state, 1320, 120, 1);
    assert(run->phase == ACC_ABORTED);
    acceleration_sample(&state, 1500, 79, 1);
    acceleration_sample(&state, 1700, 80, 1);
    assert(run->phase == ACC_RUNNING && run->count == 1);
    acceleration_sample(&state, 1900, 90, 0);
    assert(run->reason == ACC_MISSING && !state.valid);
    acceleration_sample(&state, 2100, 79, 1);
    acceleration_sample(&state, 2300, 80, 1);
    acceleration_sample(&state, 2500, 351, 1);
    assert(run->reason == ACC_RANGE && !state.valid);
    acceleration_sample(&state, 2700, -1, 1);
    assert(!state.valid);
    acceleration_sample(&state, 2900, 78, 1);
    acceleration_sample(&state, 3100, 86, 1);
    acceleration_sample(&state, 3300, 84, 1);
    assert(run->phase == ACC_RUNNING);
    acceleration_sample(&state, 3500, 82, 1);
    assert(run->phase == ACC_ABORTED && run->reason == ACC_SLOWING);
}

static void plateaus_and_limit(void)
{
    const uint64_t base_ms = UINT64_MAX - 130000;
    AccelerationState state = {.seen = 0};
    AccelerationRun *run = &state.runs[ACC_LAUNCH];
    unsigned ms, i;
    acceleration_sample(&state, base_ms - 650, 0, 1);
    acceleration_sample(&state, base_ms, 1, 1);
    assert(run->phase == ACC_WAITING);
    stand(&state, base_ms + 200);
    for (ms = 1400; ms <= 3400; ms += 200)
        acceleration_sample(&state, base_ms + ms, 1, 1);
    assert(run->phase == ACC_ABORTED && run->reason == ACC_STALLED);
    state = (AccelerationState){.seen = 0};
    stand(&state, base_ms);
    for (ms = 1200; ms <= 121200; ms += 200)
        acceleration_sample(&state, base_ms + ms, 1 + (ms - 1200) / 1400, 1);
    assert(run->phase == ACC_ABORTED && run->reason == ACC_TIMEOUT);
    assert(run->stride_ms > 150 && run->count <= ACC_TRACE_POINTS && run->trace[0].elapsed_ms == 0);
    assert(run->trace[run->count - 1].elapsed_ms == 120000 && run->elapsed_ms == 120000);
    for (i = 1; i < run->count; ++i)
        assert(run->trace[i].elapsed_ms > run->trace[i - 1].elapsed_ms);
}

static void restart_launch(void)
{
    AccelerationState state = {.seen = 0};
    AccelerationRun *run = &state.runs[ACC_LAUNCH];
    stand(&state, 0);
    acceleration_sample(&state, 1200, 2, 1);
    stand(&state, 1400);
    assert(run->phase == ACC_ABORTED && run->reason == ACC_SLOWING);
    acceleration_sample(&state, 2600, 4, 1);
    assert(run->phase == ACC_RUNNING && run->start_ms == 2400);
}

static void replay(void)
{
    AccelerationState state = {.seen = 0};
    AccelerationRun *run = &state.runs[ACC_80_120];
    uint64_t stamp_ms;
    int kmh;
    unsigned n = 0;
    while (scanf("%" SCNu64 " %d", &stamp_ms, &kmh) == 2) {
        acceleration_sample(&state, stamp_ms, kmh, 1);
        if (stamp_ms == 1009)
            assert(state.armed);
        if (stamp_ms == 122456)
            assert(run->phase == ACC_RUNNING && run->start_ms == 122356);
        if (stamp_ms == 124515)
            assert(run->phase == ACC_ABORTED && run->reason == ACC_SLOWING && run->peak == 870);
        ++n;
    }
    if (!n) return;
    assert(n == 1320 && state.valid && state.kmh == 0 && !state.armed);
    assert(!state.runs[ACC_LAUNCH].last_ms && !state.runs[ACC_100_200].last_ms && !run->last_ms);
}

int main(void)
{
    crossings();
    interruptions();
    plateaus_and_limit();
    restart_launch();
    replay();
    puts("acceleration: logic checks passed");
    return 0;
}
