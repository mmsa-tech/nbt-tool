// SPDX-License-Identifier: GPL-3.0-only
// shared chart geometry and drawing primitives
#ifndef APPS_BOOST_SPORT_SCREENS_POWER_CHART_H
#define APPS_BOOST_SPORT_SCREENS_POWER_CHART_H

#include "apps/boost-sport/screens/power/pull.h"
#include "apps/boost-sport/screens/power/power_art.h"

typedef struct { unsigned char r, g, b, a; } PowerColor;

PowerPoint power_peak(const PowerPoint *curve);
void power_chart(unsigned char *frame, const PowerState *s, const PowerCurve *curve);
void power_ink(unsigned char *frame, int x, int y, PowerColor color, unsigned coverage);
void power_line(unsigned char *frame, int x0, int y0, int x1, int y1, PowerColor color, int dashed);
void power_caption(unsigned char *frame, const char *text, int x, int y);

#endif
