// SPDX-License-Identifier: GPL-3.0-only
// round comparisons and gate differences by reply age and spacing
#include "apps/tuning-health/health/health.h"

static int rounded(int value, int divisor)
{
    return (value + (value < 0 ? -divisor / 2 : divisor / 2)) / divisor;
}

static int display_units(int units, enum HealthChannel channel)
{
    if (channel == HEALTH_BOOST)
        return rounded(units, 256);
    if (channel == HEALTH_RAIL)
        return rounded(units, 200);
    return rounded(100 * units, 4096);
}

static int outside_tolerance(int delta, enum HealthChannel channel)
{
    enum { boost_centibar = 15, rail_bar = 15, lambda_hundredths = 5 };
    int magnitude = delta < 0 ? -delta : delta;
    if (channel == HEALTH_BOOST)
        return magnitude > boost_centibar * 256;
    if (channel == HEALTH_RAIL)
        return magnitude > rail_bar * 200;
    return magnitude * 100 > lambda_hundredths * 4096;
}

static enum HealthStatus pressure_status(enum HealthStatus pressure, enum HealthStatus ambient)
{
    if (pressure == HEALTH_REFUSED || ambient == HEALTH_REFUSED)
        return HEALTH_REFUSED;
    return pressure == HEALTH_FRESH ? ambient : pressure;
}

HealthComparison health_compare(const HealthState *state, enum HealthChannel actual)
{
    enum HealthChannel target = (enum HealthChannel)(actual + 1);
    const HealthValue *a = &state->values[actual], *t = &state->values[target];
    uint64_t newer_ms = a->stamp_ms > t->stamp_ms ? a->stamp_ms : t->stamp_ms;
    uint64_t older_ms = a->stamp_ms < t->stamp_ms ? a->stamp_ms : t->stamp_ms;
    HealthComparison result = {0, 0, 0, health_status(state, actual), health_status(state, target), 0, 0, 0};
    result.paired = result.actual_status == HEALTH_FRESH && result.target_status == HEALTH_FRESH &&
                    newer_ms - older_ms <= 600;
    if (result.paired) {
        int delta = a->units - t->units;
        result.outside_tolerance = outside_tolerance(delta, actual);
        result.difference = display_units(delta, actual);
    }
    if (actual == HEALTH_BOOST) {
        enum HealthStatus ambient = health_status(state, HEALTH_AMBIENT);
        result.saturated = result.target_status == HEALTH_FRESH && t->units == 65535;
        result.actual_status = pressure_status(result.actual_status, ambient);
        result.target_status = pressure_status(result.target_status, ambient);
    }
    int offset = actual == HEALTH_BOOST ? state->values[HEALTH_AMBIENT].units : 0;
    if (result.actual_status == HEALTH_FRESH)
        result.actual = display_units(a->units - offset, actual);
    if (result.target_status == HEALTH_FRESH)
        result.target = display_units(t->units - offset, actual);
    return result;
}

int health_temperature(const HealthState *state, enum HealthChannel channel)
{
    int units = state->values[channel].units;
    return channel == HEALTH_CHARGE ? rounded(units, 4) : units;
}
