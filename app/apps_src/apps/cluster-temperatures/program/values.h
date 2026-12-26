/* SPDX-License-Identifier: GPL-3.0-only */
/* the page's line for nbt_dials: "beat on test_until route oil oil_at coolant coolant_at", times in ms since start */
#ifndef CLUSTER_TEMPERATURES_VALUES_H
#define CLUSTER_TEMPERATURES_VALUES_H
#include <stdio.h>

struct values {
    unsigned long long beat, test_until, oil_at, coolant_at;
    int on, route, oil, coolant;
};
#define VALUES_FORMAT "%llu %d %llu %d %d %llu %d %llu\n"

static inline int values_print(char *text, unsigned size, const struct values *v)
{
    return snprintf(text, size, VALUES_FORMAT, v->beat, v->on, v->test_until, v->route, v->oil, v->oil_at,
                    v->coolant, v->coolant_at);
}
static inline int values_parse(const char *text, struct values *v)
{
    return sscanf(text, "%llu %d %llu %d %d %llu %d %llu", &v->beat, &v->on, &v->test_until, &v->route, &v->oil,
                  &v->oil_at, &v->coolant, &v->coolant_at) == 8;
}
#endif
