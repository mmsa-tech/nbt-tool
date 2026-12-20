// SPDX-License-Identifier: GPL-3.0-only
// the DME values that fill CDS gaps, scaled by the channels file an install wrote for the detected engine
#ifndef PLATFORM_SPORT_PAGE_FALLBACK_HPP
#define PLATFORM_SPORT_PAGE_FALLBACK_HPP
#include "platform/sport-channels/sport-channels.hpp"
#include <stdio.h>

namespace sport_page {
struct Fallback {
    sport::ChannelScale scales[4];
    bool loaded;

    Fallback() : loaded(false) {}

    // the reader table of rpm, speed, coolant and oil, from <directory>/channels
    void load(const char* directory) {
        char path[160];
        const int n = snprintf(path, sizeof path, "%s/channels", directory);
        loaded = n > 0 && n < int(sizeof path) && sport::readChannels(path, scales, 4);
    }

    // the channels the engine's table has
    unsigned present() const {
        unsigned mask = 0;
        for (unsigned i = 0; loaded && i < 4; ++i)
            if (scales[i].present) mask |= 1u << i;
        return mask;
    }

    // whole display units, rounded half away from zero; false for a reply wider than the channel
    bool value(unsigned k, unsigned raw, int& out) const {
        const sport::ChannelScale& c = scales[k];
        if (!c.present || (c.bytes < 4 && raw >> (8 * c.bytes))) return false;
        const double v = sport::scaled(c, raw);
        if (v > 1e6 || v < -1e6) return false;
        out = int(v < 0 ? v - 0.5 : v + 0.5);
        return true;
    }
};
}
#endif
