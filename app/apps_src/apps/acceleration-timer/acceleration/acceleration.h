// SPDX-License-Identifier: GPL-3.0-only
// sample-clock acceleration timing and foreground interval
#ifndef APPS_ACCELERATION_TIMER_ACCELERATION_ACCELERATION_H
#define APPS_ACCELERATION_TIMER_ACCELERATION_ACCELERATION_H

#include <stdint.h>

// metric: 0-100, 100-200 and 80-120 km/h; imperial: 0-60 and 60-130 mph and the quarter mile
enum AccelerationInterval { ACC_LAUNCH, ACC_100_200, ACC_80_120, ACC_INTERVALS };
enum { ACC_QUARTER = ACC_80_120, ACC_QUARTER_MM = 402336 };
enum AccelerationPhase { ACC_WAITING, ACC_RUNNING, ACC_DONE, ACC_ABORTED };
enum AccelerationAbort {
    ACC_NO_ABORT, ACC_GAP, ACC_MISSING, ACC_RANGE, ACC_SLOWING, ACC_STALLED, ACC_TIMEOUT, ACC_RESOLUTION
};
enum { ACC_TRACE_POINTS = 96, ACC_MAX_KMH = 350 };

// speeds are tenths of a km/h, or of a mph in imperial units
typedef struct {
    uint32_t elapsed_ms;
    uint16_t speed;
} AccelerationPoint;

// a run from lower to upper, or over the quarter mile from a standstill, with upper as its chart's top
typedef struct {
    uint16_t lower, upper;
    uint8_t distance;
} AccelerationGoal;

typedef struct {
    uint64_t start_ms, gain_ms, end_ms;
    uint32_t last_ms, best_ms, elapsed_ms, distance_mm;
    uint16_t peak, count, stride_ms;
    uint8_t phase, reason, new_best;
    AccelerationPoint trace[ACC_TRACE_POINTS];
} AccelerationRun;

typedef struct {
    AccelerationRun runs[ACC_INTERVALS];
    uint64_t sample_ms, zero_ms;
    uint16_t kmh, speed;
    uint8_t seen, valid, armed, imperial;
} AccelerationState;

#ifdef __cplusplus
extern "C" {
#endif

void acceleration_sample(AccelerationState *state, uint64_t stamp_ms, int kmh, int valid);
void acceleration_expire(AccelerationState *state, uint64_t now_ms);
// other units start every run anew, as results in another unit would not compare
void acceleration_units(AccelerationState *state, int imperial);
const AccelerationGoal *acceleration_goal(const AccelerationState *state, unsigned interval);
// km/h in the state's unit, in tenths
unsigned acceleration_speed(const AccelerationState *state, unsigned kmh);
// the timer's own steps
uint64_t acceleration_crossing(const AccelerationState *state, uint64_t stamp_ms, unsigned speed, unsigned target);
// whether the sample at stamp_ms reaches the goal; if so, moves stamp_ms and speed back to the line
int acceleration_finish(const AccelerationState *state, AccelerationRun *run, const AccelerationGoal *goal,
                        uint64_t *stamp_ms, unsigned *speed, unsigned kmh);

unsigned acceleration_view(const AccelerationState *state, unsigned *lower, unsigned *upper);

#ifdef __cplusplus
}
#endif
#endif
