// SPDX-License-Identifier: GPL-3.0-only
// engine pull sampling and transparent power chart rendering
#ifndef APPS_BOOST_SPORT_SCREENS_POWER_POWER_H
#define APPS_BOOST_SPORT_SCREENS_POWER_POWER_H

#include "platform/sport-reader/sport-reader.h"
#include <stdint.h>

enum { POWER_MIN_RPM = 1000, POWER_BIN_RPM = 250, POWER_BINS = 33 };

typedef struct {
    uint16_t rpm;
    int16_t value;
} PowerPoint;

typedef struct {
    PowerPoint nm[POWER_BINS], ps[POWER_BINS];
} PowerCurve;

typedef struct {
    PowerCurve live, last, best;
    uint64_t stamp, rpm_stamp, nm_stamp, pair_stamp, rise_stamp;
    unsigned rpm_limit, nm_limit, ps_limit;
    unsigned valid, pending, seen, live_ps, active, complete, samples, bins;
    int rpm, nm, ps, pair_rpm, high_rpm, start_rpm, rise_rpm;
} PowerState;

#ifdef __cplusplus
extern "C" {
#endif

void power_init(PowerState *state, unsigned rpm_limit, unsigned nm_limit);
void power_sample(PowerState *state, uint64_t stamp, int rpm, int nm, unsigned valid);
int power_png(const PowerState *state, unsigned char *png, unsigned capacity);

#ifdef __cplusplus
}
#endif
#endif
