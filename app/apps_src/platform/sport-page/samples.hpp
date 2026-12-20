// SPDX-License-Identifier: GPL-3.0-only
// per-field timestamps for the DME and the local CDS callbacks
#ifndef PLATFORM_SPORT_PAGE_SAMPLES_HPP
#define PLATFORM_SPORT_PAGE_SAMPLES_HPP

#include "platform/sport-page/files.hpp"
#include "platform/sport-reader/sport-reader.h"
#include <string.h>

namespace sport_page {
enum Field { rpm, speed, torque, coolant, oil };
struct Sample {
    uint64_t stamp;
    int value;
};

inline bool allowed(int i, int v) {
    switch (i) {
    case rpm: return v >= 0 && v <= 9000;
    case speed: return v >= 0 && v <= 400;
    case torque: return v >= -999 && v <= 2000;
    default: return v >= -40 && v <= 200;
    }
}

inline int scaled(Field field, int raw) {
    if (field == rpm) return (raw + 2) / 4;
    if (field == speed) return (raw + 64) / 128;
    const int quarters = raw * 3 - 192;
    return quarters < 0 ? -((-quarters + 2) / 4) : (quarters + 2) / 4;
}

inline SportData display(const Sample* fields, uint64_t now) {
    SportData data = SportData();
    int* values[] = {&data.rpm, &data.kmh, &data.nm, &data.coolant, &data.oil};
    for (int i = 0; i < 5; ++i) {
        if (recent(now, fields[i].stamp, i >= coolant ? 5000 : 2200) && allowed(i, fields[i].value)) {
            data.valid |= 1u << i;
            *values[i] = fields[i].value;
        }
    }
    return data;
}

}
#endif
