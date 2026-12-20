// SPDX-License-Identifier: GPL-3.0-only
// collect and compare one visit's N55 tuning readings
#ifndef APPS_TUNING_HEALTH_HEALTH_H
#define APPS_TUNING_HEALTH_HEALTH_H
#include "platform/sport-reader/sport-reader.h"
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

enum HealthChannel {
    HEALTH_BOOST, HEALTH_BOOST_TARGET, HEALTH_RAIL, HEALTH_RAIL_TARGET,
    HEALTH_LAMBDA, HEALTH_LAMBDA_TARGET, HEALTH_CHARGE, HEALTH_AMBIENT,
    HEALTH_OIL, HEALTH_COOLANT, HEALTH_CHANNELS
};

typedef struct {
    uint64_t stamp_ms;
    int32_t units;
    // implausible: a reply that keeps the schedule but no physical engine can give
    uint8_t valid, misses, implausible, reserved;
} HealthValue;

typedef struct {
    HealthValue values[HEALTH_CHANNELS];
    uint64_t now_ms;
} HealthState;

void health_sample(HealthState *state, const SportData *sample, uint64_t stamp_ms);
int health_reply(HealthState *state, unsigned did, const unsigned char *data, unsigned size, uint64_t stamp_ms);
int health_value(HealthState *state, unsigned index, int32_t units, uint64_t stamp_ms);
void health_missing(HealthState *state, unsigned did, uint64_t stamp_ms);
unsigned health_due(const HealthState *state, uint64_t now_ms);
unsigned health_did(unsigned index);
void health_refuse(HealthState *state, unsigned index);

enum HealthStatus { HEALTH_STALE, HEALTH_FRESH, HEALTH_REFUSED };

typedef struct {
    int actual, target, difference;
    enum HealthStatus actual_status, target_status;
    int paired, saturated, outside_tolerance;
} HealthComparison;

enum HealthStatus health_status(const HealthState *state, enum HealthChannel channel);
HealthComparison health_compare(const HealthState *state, enum HealthChannel actual);
int health_temperature(const HealthState *state, enum HealthChannel channel);

#ifdef __cplusplus
}
#endif
#endif
