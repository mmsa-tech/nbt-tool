// SPDX-License-Identifier: GPL-3.0-only
// speed thresholds shared by the timer and its chart, in tenths of a km/h or of a mph
#ifndef APPS_ACCELERATION_TIMER_ACCELERATION_INTERVALS_H
#define APPS_ACCELERATION_TIMER_ACCELERATION_INTERVALS_H

#include "apps/acceleration-timer/acceleration/acceleration.h"

static const AccelerationGoal goals[2][ACC_INTERVALS] = {
    {{0, 1000, 0}, {1000, 2000, 0}, {800, 1200, 0}},
    {{0, 600, 0}, {600, 1300, 0}, {0, 1600, 1}},
};

// tenths of a km/h, or of a mph: a mile is 1.609344 km
static inline unsigned acceleration_display(const AccelerationState *state, unsigned kmh)
{
    return state->imperial ? (unsigned)(((uint64_t)kmh * 10000000 + 804672) / 1609344) : kmh * 10;
}

#endif
