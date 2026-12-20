// SPDX-License-Identifier: GPL-3.0-only
// metric trip readings and the rolling fuel counter window
#ifndef APPS_TRIP_AND_FUEL_PAGE_VALUES_HPP
#define APPS_TRIP_AND_FUEL_PAGE_VALUES_HPP
#include "apps/trip-and-fuel/page/distance.hpp"
#include "platform/sport-page/value.hpp"

namespace trip {
struct Value {
    uint64_t stamp;
    int value, unit;

    void read(const char* text, uint64_t ms, const char* key, const char* member, int low, int high, int step = 1000) {
        int64_t raw;
        stamp = 0;
        value = 0;
        if (!ms || !sport_page::cds::thousandths(text, key, member, raw)) return;
        if (raw < low * step || raw > high * step || raw % step) return;
        value = int(raw / step);
        stamp = ms;
    }

    // averages come in the unit set in iDrive: speed 1 km/h, 2 mph; consumption 1 l/100 km, 2 mpg UK,
    // 3 mpg US, 4 km/l
    void average(const char* text, uint64_t ms, const char* key, const char* member, int limit, int units) {
        Value given;
        given.read(text, ms, key, "unit", 1, units);
        read(text, given.stamp, key, member, 0, limit, 100);
        unit = stamp ? given.value : 0;
    }
};

struct Counter {
    // the step check allows the callback 300 ms of jitter; a step over max_step is a counter that went back
    enum { max_gap_ms = 1500, max_flow_lph = 150, jitter_ms = 300, max_step = 60000 };
    Value samples[6];
    unsigned count;

    void expire(uint64_t ms) {
        if (count && !recent(ms, samples[count-1].stamp, max_gap_ms + 1)) count = 0;
    }

    void push(const char* text, uint64_t ms) {
        Value sample;
        sample.read(text, ms, "consumption", 0, 0, 65535);
        expire(ms);
        if (!sample.stamp) {
            count = 0;
            return;
        }
        if (count && ms == samples[count-1].stamp) --count;
        if (count) {
            const Value& last = samples[count-1];
            const unsigned delta = (sample.value - last.value) & 0xffff;
            const uint64_t gap_ms = ms - last.stamp;
            if (delta > max_step || delta * 36 > max_flow_lph * (gap_ms + jitter_ms) * 10) count = 0;
        }
        if (count == 6) {
            memmove(samples, samples+1, 5 * sizeof(Value));
            --count;
        }
        samples[count++] = sample;
    }

    int tenths(const SportData& data) const {
        if (!(data.valid & SPORT_KMH) || data.kmh < 0 || data.kmh > 400 || count < 2) return -1;
        const double seconds = (samples[count-1].stamp - samples[0].stamp) / 1000.0;
        if (seconds < 2) return -1;
        unsigned delta = 0;
        for (unsigned i = 1; i < count; ++i)
            delta += (samples[i].value - samples[i-1].value) & 0xffff;
        // the phone overlay assumes one microlitre per count
        const double lph = delta / seconds * 0.0036;
        const double rate = data.kmh >= 5 ? lph / data.kmh * 100 : lph;
        return rate > 999.9 ? -1 : int(rate * 10 + 0.5);
    }
};

enum Route { consumption, fuel, average, speed, odometer, outside, battery, cabin };

struct Values {
    Counter counter;
    Distance distance;
    Value range, tank, reserve, consumption10, kmh10, exterior10, percent, interior10;

    void deliver(unsigned route, const char* text, uint64_t ms) {
        switch (route) {
        case consumption: counter.push(text, ms); break;
        case fuel:
            range.read(text, ms, "fuel", "range", 0, 3000);
            tank.read(text, ms, "fuel", "tanklevel", 0, 99);
            reserve.read(text, ms, "fuel", "reserve", 0, 1);
            break;
        case average: consumption10.average(text, ms, "averageConsumption", "averageConsumption2", 999, 4); break;
        case speed: kmh10.average(text, ms, "averageSpeed", "averageSpeed2", 4000, 2); break;
        case odometer: {
            Value total;
            total.read(text, ms, "odometer", 0, 0, 999999);
            if (total.stamp) distance.odometer(total.value);
            break;
        }
        case outside: exterior10.read(text, ms, "temperatureExterior", 0, -600, 700, 100); break;
        case battery: percent.read(text, ms, "battery", 0, 0, 100); break;
        case cabin: interior10.read(text, ms, "temperatureInterior", 0, -600, 900, 100); break;
        }
    }

    void expire(uint64_t ms) {
        counter.expire(ms);
        Value* fields[] = {&range, &tank, &reserve, &consumption10, &kmh10,
                           &exterior10, &percent, &interior10};
        for (unsigned i = 0; i < sizeof fields / sizeof *fields; ++i)
            if (!recent(ms, fields[i]->stamp, 5000)) *fields[i] = Value();
    }
};
}
#endif
