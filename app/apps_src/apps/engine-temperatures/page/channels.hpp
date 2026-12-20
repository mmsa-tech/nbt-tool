// SPDX-License-Identifier: GPL-3.0-only
// degrees Celsius of the charge air and gearbox oil channels, from the channels file or the built-in N55 table
#ifndef APPS_ENGINE_TEMPERATURES_PAGE_CHANNELS_HPP
#define APPS_ENGINE_TEMPERATURES_PAGE_CHANNELS_HPP
#include "platform/sport-channels/sport-channels.hpp"
#include "platform/sport-page/samples.hpp"

namespace sport_page {
struct TempChannels {
    sport::ChannelScale scales[2];
    bool loaded;

    TempChannels() : loaded(false) {}
    void load(const char* path) { loaded = sport::readChannels(path, scales, 2); }

    // the channels the car lacks, never asked
    unsigned absent() const {
        unsigned mask = 0;
        for (unsigned i = 0; loaded && i < 2; ++i)
            if (!scales[i].present) mask |= 1u << i;
        return mask;
    }

    unsigned did(unsigned i) const { return loaded ? scales[i].did : i ? 0xDA12 : 0x580F; }

    // false for a reply wider than its channel
    bool degrees(unsigned i, unsigned raw, int& out) const {
        if (loaded) {
            const sport::ChannelScale& c = scales[i];
            const double value = sport::scaled(c, raw);
            out = value > 1e6 || value < -1e6 ? 100000 : int(value < 0 ? value - 0.5 : value + 0.5);
            return c.present && (c.bytes == 4 || !(raw >> (8 * c.bytes)));
        }
        const int word = int(raw & 65535) - ((raw & 32768) ? 65536 : 0);
        out = i ? word - 48 : scaled(coolant, int(raw & 255));
        return raw <= (i ? 65535u : 255u);
    }
};
}
#endif
