// SPDX-License-Identifier: GPL-3.0-only
// the cluster's trip distance: its MOST status and the record the page reads
#ifndef APPS_TRIP_AND_FUEL_DISTANCE_RECORD_HPP
#define APPS_TRIP_AND_FUEL_DISTANCE_RECORD_HPP
#include <stddef.h>
#include <stdint.h>
#include <stdio.h>

namespace trip {
enum { cluster = 0x0101, block = 0xE0, instance = 0, travel_data = 0x511, get = 1, status = 0xC };

// a zero word, hours, minutes, whole kilometres, then a word this page does not use; -1 when there is no distance
inline int distance(const uint8_t* data, size_t size) {
    if (!data || size < 7) return -1;
    const int km = data[5] << 8 | data[6];
    return km >= 0xFFFE ? -1 : km;
}

inline int format(char* line, size_t size, uint64_t ms, int km) {
    return snprintf(line, size, "T1 %llu %d\n", (unsigned long long)ms, km);
}

// the kilometres of a record written since the visit began, or -1
inline int parse(const char* line, uint64_t since) {
    unsigned long long ms;
    int km;
    char end;
    if (sscanf(line, "T1 %19llu %5d%c", &ms, &km, &end) != 3 || end != '\n') return -1;
    return ms < since || km < 0 || km >= 0xFFFE ? -1 : km;
}
}
#endif
