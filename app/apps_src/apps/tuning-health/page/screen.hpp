// SPDX-License-Identifier: GPL-3.0-only
// route timestamped reader and CDS replies to one visit's Health panel
#ifndef APPS_TUNING_HEALTH_PAGE_SCREEN_HPP
#define APPS_TUNING_HEALTH_PAGE_SCREEN_HPP
#include "apps/tuning-health/page/models.hpp"
#include "platform/sport-page/sport-page.hpp"
#include "platform/sport-page/cds.hpp"
#include "apps/tuning-health/home.h"
#include "platform/sport-channels/sport-channels.hpp"

namespace sport_page {
class Health : public Screen {
public:
    Health() : state_(), ranges_(), loaded_(false), units_(units::metric_units()) {}
    unsigned first() const { return Models::start; }
    unsigned count() const { return sizeof(Models().ids) / sizeof(unsigned); }
    const HealthState& state() const { return state_; }
    void enter() {
        state_ = HealthState();
        loaded_ = sport::readChannels(HEALTH_CHANNELS, scales_, HEALTH_OIL);
        absent();
    }

    // the install's channels file in place of the built-in N55 table; for tests and enter()
    void useChannels(const sport::ChannelScale* scales) {
        for (unsigned i = 0; i < HEALTH_OIL; ++i) scales_[i] = scales[i];
        loaded_ = true;
        absent();
    }
    void expire(uint64_t ms) { health_sample(&state_, 0, ms); }
    void units(const units::Choice& choice) { units_ = choice; }
    void select(const SportData&, unsigned* ids) { render(state_, units_, ids); }
    void blank(unsigned* ids) { render(HealthState(), units_, ids); }

    // the built-in display drops callback timestamps and keeps temperatures for five seconds
    unsigned readings() const { return 0; }
    const Feed* feed(unsigned i) const {
        static const Feed temperatures = {"engine.temperature", 1000, 2500, true};
        return i ? 0 : &temperatures;
    }
    void deliver(unsigned, const char* text, uint64_t ms) {
        Sample samples[5] = {};
        cds::accept(coolant, text, samples, ms);
        const SportData data = display(samples, ms);
        health_sample(&state_, &data, ms);
    }

    unsigned wantedDids(uint64_t ms) const { return health_due(&state_, ms); }
    void didReply(unsigned i, unsigned raw, uint64_t ms) {
        if (i >= HEALTH_OIL || !ms) return;
        if (!accept(i, raw, ms)) return;
        Range& range = ranges_[i];
        if (!range.logged_ms || raw < range.low) range.low = raw;
        if (!range.logged_ms || raw > range.high) range.high = raw;
        if (recent(ms, range.logged_ms, 10000)) return;
        range.logged_ms = ms;
        char line[120];
        snprintf(line, sizeof line, "DID %04X ms=%llu raw=%u units=%d raw_min=%u raw_max=%u", did(i),
                 (unsigned long long)ms, raw, int(state_.values[i].units), range.low, range.high);
        note(line);
    }
    void didRefused(unsigned i) {
        if (i >= HEALTH_OIL) return;
        health_refuse(&state_, i);
        char line[48];
        snprintf(line, sizeof line, "DID %04X refused", did(i));
        note(line);
    }

private:
    // what one unit of each channel is worth in the unit of its value: hPa, MPa, lambda and degrees Celsius
    static double unit(unsigned i) {
        static const double units[HEALTH_OIL] = {0.0390625, 0.0390625, 0.0005, 0.0005, 1.0 / 4096, 1.0 / 4096,
                                                 0.25, 0.0390625};
        return units[i];
    }

    unsigned did(unsigned i) const { return loaded_ ? scales_[i].did : health_did(i); }

    // a value the car lacks shows as unavailable and is never asked
    void absent() {
        for (unsigned i = 0; loaded_ && i < HEALTH_OIL; ++i)
            if (!scales_[i].present) health_refuse(&state_, i);
    }

    bool accept(unsigned i, unsigned raw, uint64_t ms) {
        if (loaded_) {
            const sport::ChannelScale& c = scales_[i];
            const double value = sport::scaled(c, raw);
            // charge air rounds once to whole degrees, kept in the quarter degrees the state stores
            const double units = i == HEALTH_CHARGE ? 4 * double(int32_t(value < 0 ? value - 0.5 : value + 0.5)) :
                                                      value / unit(i);
            // the charge air field has three cells, so a reading outside what an intake can see shows as missing
            const bool wild = i == HEALTH_CHARGE && (value < -50 || value > 250);
            if (!c.present || (c.bytes < 4 && raw >> (8 * c.bytes)) || units > 2e9 || units < -2e9 || wild) {
                state_.values[i].valid = 0;
                return false;
            }
            return health_value(&state_, i, int32_t(units < 0 ? units - 0.5 : units + 0.5), ms);
        }
        const unsigned width = i == HEALTH_CHARGE ? 1 : 2;
        if (raw > (width == 1 ? 255u : 65535u)) {
            state_.values[i].valid = 0;
            return false;
        }
        const unsigned char bytes[] = {static_cast<unsigned char>(raw >> 8), static_cast<unsigned char>(raw)};
        return health_reply(&state_, health_did(i), bytes+2-width, width, ms);
    }

    static void render(const HealthState& state, const units::Choice& shown, unsigned* ids) {
        Models target;
        target.select(state, shown);
        copy(target, ids);
    }
    HealthState state_;
    struct Range {
        uint64_t logged_ms;
        unsigned low, high;
    };
    Range ranges_[HEALTH_OIL];
    sport::ChannelScale scales_[HEALTH_OIL];
    bool loaded_;
    units::Choice units_;
};
}
#endif
