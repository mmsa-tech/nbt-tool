// SPDX-License-Identifier: GPL-3.0-only
// where a run crosses its line: a speed between two samples, or the quarter mile's distance
#include "apps/acceleration-timer/acceleration/acceleration.h"

uint64_t acceleration_crossing(const AccelerationState *state, uint64_t stamp_ms, unsigned speed, unsigned target)
{
    unsigned span = speed - state->speed;
    unsigned span_ms = stamp_ms - state->sample_ms;
    return state->sample_ms + (span_ms * (target - state->speed) + span / 2) / span;
}

// the distance since the last sample at the mean of both speeds, in mm: km/h are mm per 3.6 ms
static unsigned travelled(const AccelerationState *state, uint64_t stamp_ms, unsigned kmh)
{
    return (unsigned)((uint64_t)(state->kmh + kmh) * (stamp_ms - state->sample_ms) * 5 / 36);
}

int acceleration_finish(const AccelerationState *state, AccelerationRun *run, const AccelerationGoal *goal,
                        uint64_t *stamp_ms, unsigned *speed, unsigned kmh)
{
    if (goal->distance) {
        const unsigned before = run->distance_mm, added = travelled(state, *stamp_ms, kmh);
        run->distance_mm += added;
        if (run->distance_mm < ACC_QUARTER_MM)
            return 0;
        // the moment and speed at the line, between the last two samples
        if (added) {
            const unsigned left = ACC_QUARTER_MM - before, span_ms = *stamp_ms - state->sample_ms;
            *stamp_ms = state->sample_ms + ((uint64_t)span_ms * left + added / 2) / added;
            *speed = state->speed + (int)((int64_t)((int)*speed - (int)state->speed) * left / added);
        }
        return 1;
    }
    if (state->speed >= goal->upper || *speed < goal->upper)
        return 0;
    *stamp_ms = acceleration_crossing(state, *stamp_ms, *speed, goal->upper);
    *speed = goal->upper;
    return 1;
}
