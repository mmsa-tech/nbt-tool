// SPDX-License-Identifier: GPL-3.0-only
// timing and curve collection shared by the sample and plot code
#ifndef APPS_BOOST_SPORT_SCREENS_POWER_PULL_H
#define APPS_BOOST_SPORT_SCREENS_POWER_PULL_H

#include "apps/boost-sport/screens/power/power.h"

enum { POWER_GAP_MS = 550, POWER_LINK_RPM = 750 };

void power_pull_end(PowerState *state);
void power_pull_point(PowerState *state);

#endif
