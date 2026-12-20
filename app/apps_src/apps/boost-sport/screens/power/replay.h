// SPDX-License-Identifier: GPL-3.0-only
// timestamped synthetic pull fixture for preview and replay tests
#ifndef APPS_BOOST_SPORT_SCREENS_POWER_REPLAY_H
#define APPS_BOOST_SPORT_SCREENS_POWER_REPLAY_H

#include "apps/boost-sport/screens/power/power.h"

typedef struct { uint64_t ms; int rpm, nm; unsigned valid; } ReplaySample;

enum { BOTH = SPORT_RPM | SPORT_NM, MID_PULL = 16 };

static const ReplaySample replay[] = {
    {0, 1740, 290, BOTH}, {171, 1880, 410, BOTH}, {385, 2050, 468, BOTH},
    {572, 2270, 493, BOTH}, {807, 2510, 522, BOTH}, {983, 2740, 539, BOTH},
    {1169, 0, 547, SPORT_NM}, {1220, 2950, 0, SPORT_RPM},
    {1412, 3180, 562, BOTH}, {1590, 3400, 557, BOTH}, {1791, 3620, 549, BOTH},
    {2014, 3850, 548, BOTH}, {2188, 4050, 541, BOTH}, {2385, 4290, 535, BOTH},
    {2596, 4540, 532, BOTH}, {2812, 4800, 529, BOTH}, {3015, 5030, 525, BOTH},
    {3229, 5280, 517, BOTH}, {3442, 5530, 513, BOTH}, {3598, 5750, 509, BOTH},
    {3824, 0, 0, 0}, {4001, 6150, 503, BOTH}, {4229, 6380, 484, BOTH},
    {4445, 6610, 456, BOTH}, {4651, 6800, 430, BOTH}, {4865, 6850, 140, BOTH}
};

enum { FULL_PULL = sizeof replay / sizeof replay[0] };

static inline void play(PowerState *s, uint64_t offset, unsigned count, int reduction)
{
    unsigned i;
    for (i = 0; i < count; ++i)
        power_sample(s, offset + replay[i].ms, replay[i].rpm, replay[i].nm - reduction, replay[i].valid);
}

#endif
