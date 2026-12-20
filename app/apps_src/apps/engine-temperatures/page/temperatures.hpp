// SPDX-License-Identifier: GPL-3.0-only
// two independent diagnostic channels alongside the shared engine temperature feed
#ifndef APPS_ENGINE_TEMPERATURES_TEMPERATURES_HPP
#define APPS_ENGINE_TEMPERATURES_TEMPERATURES_HPP
#include "platform/sport-page/sport-page.hpp"
#include "apps/engine-temperatures/page/models.hpp"
#include "apps/engine-temperatures/page/channels.hpp"
#include "apps/engine-temperatures/home.h"

namespace sport_page {
class Temperatures : public Screen {
    struct Reply {
        uint64_t stamp, logged_ms;
        int logged_c;
        bool rejected, seen_rejection;

        void record(unsigned did, unsigned raw, uint64_t ms, int degrees, bool valid) {
            const bool first = !stamp || (!valid && !seen_rejection);
            stamp = ms;
            rejected = !valid;
            seen_rejection |= rejected;
            const int change = degrees - logged_c;
            if (!first && (recent(ms, logged_ms, 10000) || (change > -5 && change < 5))) return;
            logged_ms = ms;
            logged_c = degrees;
            char message[128];
            snprintf(message, sizeof message, "%04X ms=%llu raw=%u C=%d %s", did,
                     (unsigned long long)stamp, raw, degrees, valid ? "accepted" : "rejected");
            note(message);
        }
    };
    // a rejected channel is asked again before the reader's ten-second idle exit, which would cost a start
    enum { rejectedRetryMs = 8000 };
    Reply replies[2];
    TempChannels channels;
    Sample samples[2], baseline;
    unsigned refused;
    uint64_t now_ms, cold_ms;
    int warm_seconds, rate;
    bool fahrenheit;

    void gearboxRate(const Sample& current) {
        if (!current.stamp || !baseline.stamp) {
            baseline = current;
            rate = 1000;
            return;
        }
        const uint64_t elapsed_ms = current.stamp - baseline.stamp;
        if (elapsed_ms < 30000) return;
        const int change = (current.value - baseline.value) * 600000;
        const int half = int(elapsed_ms / 2);
        rate = (change + (change < 0 ? -half : half)) / int(elapsed_ms);
        baseline = current;
    }

    void warmUp(ThermalPanel::State state) {
        if (state == ThermalPanel::missing) {
            cold_ms = 0;
            warm_seconds = -1;
        } else if (state == ThermalPanel::warming) {
            if (!cold_ms) cold_ms = now_ms;
            warm_seconds = -1;
        } else if (cold_ms) {
            warm_seconds = int((now_ms - cold_ms) / 1000);
            cold_ms = 0;
        }
    }

public:
    Temperatures() : fahrenheit(false) { enter(); }
    unsigned first() const { return ThermalPanel::start; }
    unsigned count() const { return 36; }
    unsigned readings() const { return SPORT_COOLANT | SPORT_OIL; }

    void enter() {
        channels.load(TEMP_CHANNELS);
        refused = channels.absent();
        replies[0] = replies[1] = Reply();
        samples[0] = samples[1] = Sample();
        gearboxRate(Sample());
        now_ms = cold_ms = 0;
        warm_seconds = -1;
    }

    void units(const units::Choice& choice) { fahrenheit = choice.fahrenheit; }

    // the install's channels file in place of the built-in table; for tests and enter()
    void useChannels(const TempChannels& table) {
        channels = table;
        refused = channels.absent();
    }

    unsigned wantedDids(uint64_t now) const {
        unsigned mask = 0;
        for (unsigned i = 0; i < 2; ++i)
            if (!recent(now, replies[i].stamp, replies[i].rejected ? rejectedRetryMs : 2001)) mask |= 1u << i;
        return mask & ~refused;
    }

    void didRefused(unsigned i) {
        if (i > 1) return;
        refused |= 1u << i;
        samples[i] = Sample();
        if (i) gearboxRate(Sample());
        char message[32];
        snprintf(message, sizeof message, "%04X refused", channels.did(i));
        note(message);
    }

    void didReply(unsigned i, unsigned raw, uint64_t stamp) {
        if (i > 1 || (refused & (1u << i))) return;
        int degrees = 0;
        const bool fits = channels.degrees(i, raw, degrees);
        const bool valid = stamp && fits && degrees >= -40 && degrees <= (i ? 180 : 143);
        replies[i].record(channels.did(i), raw, stamp, degrees, valid);
        Sample value = {stamp, degrees};
        if (i && !recent(stamp, samples[i].stamp, 6001)) gearboxRate(Sample());
        samples[i] = valid ? value : Sample();
        if (i) gearboxRate(samples[i]);
    }

    void expire(uint64_t now) {
        now_ms = now;
        for (unsigned i = 0; i < 2; ++i)
            if (!recent(now, samples[i].stamp, 6001)) samples[i] = Sample();
        if (!samples[1].stamp) gearboxRate(Sample());
    }

    void select(const SportData& data, unsigned* ids) {
        ThermalPanel panel(fahrenheit);
        ThermalPanel::State warm_up = ThermalPanel::missing;
        panel.engine(data, &warm_up);
        warmUp((data.valid & readings()) == readings() ? warm_up : ThermalPanel::missing);
        panel.clockDigits(warm_seconds);
        panel.diagnostics(samples[0], samples[1]);
        panel.trend(samples[1].value < 79 ? rate : 1000);
        copy(panel, ids);
    }

    void blank(unsigned* ids) {
        ThermalPanel panel(fahrenheit);
        panel.engine(SportData());
        panel.clockDigits(-1);
        panel.diagnostics(Sample(), Sample());
        panel.trend(1000);
        copy(panel, ids);
    }
};
}
#endif
