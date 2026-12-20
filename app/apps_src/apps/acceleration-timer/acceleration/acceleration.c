// SPDX-License-Identifier: GPL-3.0-only
// detect upward crossings and keep bounded traces and results
#include "apps/acceleration-timer/acceleration/intervals.h"

enum { STAND_MS = 1000, GAP_MS = 650, STALL_MS = 2000, TIMEOUT_MS = 120000, FALL = 40 };

static void trace(AccelerationRun *run, uint64_t stamp_ms, unsigned speed)
{
    unsigned n = run->count;
    unsigned elapsed_ms = stamp_ms - run->start_ms;
    if (n && elapsed_ms == run->trace[n - 1].elapsed_ms) {
        run->trace[n - 1].speed = speed;
        return;
    }
    if (n == ACC_TRACE_POINTS) {
        unsigned i;
        for (i = 1; i < n / 2; ++i)
            run->trace[i] = run->trace[2 * i];
        n /= 2;
        run->stride_ms *= 2;
    }
    if (n >= 2 && elapsed_ms - run->trace[n - 2].elapsed_ms < run->stride_ms)
        --n;
    run->trace[n].elapsed_ms = elapsed_ms;
    run->trace[n].speed = speed;
    run->count = n + 1;
    run->elapsed_ms = elapsed_ms;
}

static void start(AccelerationRun *run, uint64_t stamp_ms, unsigned speed)
{
    run->phase = ACC_RUNNING;
    run->reason = ACC_NO_ABORT;
    run->new_best = 0;
    run->start_ms = stamp_ms;
    run->gain_ms = stamp_ms;
    run->peak = speed;
    run->distance_mm = 0;
    run->stride_ms = 150;
    run->count = 0;
    trace(run, stamp_ms, speed);
}

static void stop(AccelerationRun *run, uint64_t stamp_ms, unsigned reason)
{
    run->phase = reason ? ACC_ABORTED : ACC_DONE;
    run->reason = reason;
    run->end_ms = stamp_ms;
    if (reason)
        return;
    run->last_ms = run->elapsed_ms;
    run->new_best = !run->best_ms || run->last_ms < run->best_ms;
    if (run->new_best)
        run->best_ms = run->last_ms;
}

static void advance(AccelerationState *state, unsigned interval, uint64_t stamp_ms, unsigned speed, unsigned kmh)
{
    AccelerationRun *run = &state->runs[interval];
    const AccelerationGoal *goal = &goals[state->imperial][interval];
    int finishes;
    if (run->phase != ACC_RUNNING) {
        if (interval == ACC_LAUNCH || goal->distance) {
            if (!state->armed || !kmh)
                return;
        } else if (state->speed >= goal->lower || speed < goal->lower) {
            return;
        }
        start(run, acceleration_crossing(state, stamp_ms, speed, goal->lower), goal->lower);
    }
    finishes = acceleration_finish(state, run, goal, &stamp_ms, &speed, kmh);
    if (stamp_ms - run->gain_ms >= STALL_MS || stamp_ms - run->start_ms > TIMEOUT_MS) {
        stop(run, stamp_ms, stamp_ms - run->gain_ms >= STALL_MS ? ACC_STALLED : ACC_TIMEOUT);
        return;
    }
    if (finishes && stamp_ms == run->start_ms) {
        stop(run, stamp_ms, ACC_RESOLUTION);
        return;
    }
    trace(run, stamp_ms, speed);
    if (finishes)
        stop(run, stamp_ms, ACC_NO_ABORT);
    else if (!kmh || speed + FALL <= run->peak)
        stop(run, stamp_ms, ACC_SLOWING);
    else if (speed > run->peak) {
        run->peak = speed;
        run->gain_ms = stamp_ms;
    }
}

static void interrupt(AccelerationState *state, uint64_t stamp_ms, unsigned reason)
{
    unsigned interval;
    for (interval = 0; interval < ACC_INTERVALS; ++interval)
        if (state->runs[interval].phase == ACC_RUNNING)
            stop(&state->runs[interval], stamp_ms, reason);
    state->valid = state->armed = 0;
}

void acceleration_expire(AccelerationState *state, uint64_t now_ms)
{
    if (state->valid && now_ms > state->sample_ms && now_ms - state->sample_ms > GAP_MS)
        interrupt(state, state->sample_ms + GAP_MS, ACC_GAP);
}

void acceleration_sample(AccelerationState *state, uint64_t stamp_ms, int kmh, int valid)
{
    unsigned interval;
    if (state->seen && stamp_ms < state->sample_ms)
        return;
    acceleration_expire(state, stamp_ms);
    if (!valid || kmh < 0 || kmh > ACC_MAX_KMH) {
        interrupt(state, stamp_ms, valid ? ACC_RANGE : ACC_MISSING);
    } else {
        const unsigned speed = acceleration_display(state, kmh);
        if (state->seen && stamp_ms == state->sample_ms)
            return;
        if (state->valid)
            for (interval = 0; interval < ACC_INTERVALS; ++interval)
                advance(state, interval, stamp_ms, speed, kmh);
        if (kmh == 0 && (!state->valid || state->kmh != 0))
            state->zero_ms = stamp_ms;
        state->armed = kmh == 0 && stamp_ms - state->zero_ms >= STAND_MS;
        state->valid = 1;
        state->kmh = kmh;
        state->speed = speed;
    }
    state->seen = 1;
    state->sample_ms = stamp_ms;
}
