// SPDX-License-Identifier: GPL-3.0-only
// select the foreground interval and its driver-facing status
#include "apps/acceleration-timer/acceleration/intervals.h"
#include <string.h>

static unsigned foreground(const AccelerationState *state)
{
    unsigned active = ACC_INTERVALS, ended = ACC_INTERVALS, i;
    for (i = 0; i < ACC_INTERVALS; ++i) {
        const AccelerationRun *run = &state->runs[i];
        if (run->phase == ACC_RUNNING) {
            if (active == ACC_INTERVALS || run->start_ms < state->runs[active].start_ms)
                active = i;
        } else if (run->phase != ACC_WAITING && (ended == ACC_INTERVALS ||
                   run->end_ms > state->runs[ended].end_ms ||
                   (run->end_ms == state->runs[ended].end_ms && run->start_ms < state->runs[ended].start_ms))) {
            ended = i;
        }
    }
    if (active == ACC_INTERVALS)
        return ended == ACC_INTERVALS ? (unsigned)ACC_LAUNCH : ended;
    if (ended != ACC_INTERVALS && state->runs[ended].phase == ACC_DONE &&
        state->runs[active].start_ms <= state->runs[ended].end_ms &&
        state->sample_ms - state->runs[ended].end_ms < 1000)
        return ended;
    return active;
}

unsigned acceleration_view(const AccelerationState *state, unsigned *lower, unsigned *upper)
{
    unsigned i = state->armed ? (unsigned)ACC_LAUNCH : foreground(state);
    *lower = goals[state->imperial][i].lower;
    *upper = goals[state->imperial][i].upper;
    return i;
}

const AccelerationGoal *acceleration_goal(const AccelerationState *state, unsigned interval)
{
    return &goals[state->imperial][interval];
}

void acceleration_units(AccelerationState *state, int imperial)
{
    if (!state->imperial == !imperial)
        return;
    memset(state->runs, 0, sizeof state->runs);
    state->imperial = imperial ? 1 : 0;
    state->speed = acceleration_display(state, state->kmh);
}

unsigned acceleration_speed(const AccelerationState *state, unsigned kmh)
{
    return acceleration_display(state, kmh);
}
