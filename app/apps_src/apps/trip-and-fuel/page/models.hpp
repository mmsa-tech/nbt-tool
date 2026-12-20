// SPDX-License-Identifier: GPL-3.0-only
// select the installed digit, caption and bar images for each reading
#ifndef APPS_TRIP_AND_FUEL_PAGE_MODELS_HPP
#define APPS_TRIP_AND_FUEL_PAGE_MODELS_HPP
#include "apps/trip-and-fuel/page/fuel_units.hpp"
#include "apps/trip-and-fuel/page/values.hpp"
#include "platform/sport-page/images.hpp"

namespace trip {
// bars keep their metric scales; the scale numbers and unit captions are images of their own
struct Models : sport_page::ImageSet<32, 82> {
    enum { size = 82 - start + 1 };

    void decimal(unsigned model, unsigned base, unsigned cells, int value, bool valid) {
        number(model, base, cells, value / 10, valid);
        if (valid && value < 0 && value > -10) at(model+1) = base+10;
        at(model+cells) = base+12 + (valid ? (value < 0 ? -value : value) % 10 : 10);
    }

    void captions(const units::Choice& u) {
        const unsigned unit = consumption_unit(u) - 1, fuel = gallons(u) ? unit : 0;
        at(71) = 56000;
        at(72) = 57000 + gallons(u);
        at(73) = at(76) = 57002 + u.miles;
        at(74) = 57004 + unit;
        at(75) = 57008 + u.miles;
        at(77) = at(78) = 57010 + u.fahrenheit;
        at(79) = 57012 + unit;
        at(81) = 57016 + unit;
        at(80) = 57020 + fuel;
        at(82) = 57023 + fuel;
    }

    void now(const Values& v, const SportData& data, const units::Choice& u) {
        const int rate = v.counter.tenths(data);
        const bool moving = (data.valid & SPORT_KMH) && data.kmh >= 5;
        const int unit = consumption_unit(u);
        const int mean = economy(v.consumption10.value, v.consumption10.unit, per_100km);
        const bool compare = moving && rate >= 0 && v.consumption10.stamp && mean >= 0;
        decimal(32, 55001, 3, moving ? economy(rate, per_100km, unit) : volume(rate, u), rate >= 0);
        at(36) = !moving ? (gallons(u) ? 57028 : 55094) : unit == per_100km ? 55093 : gallons(u) ? 57026 : 57027;
        const unsigned lit = level(rate, 200, 40);
        const unsigned blue = compare ? level(mean, 200, 40) : 0;
        // each fill level has one image for each possible blue prefix, including zero
        at(37) = 55138 + lit * (lit+1) / 2 + (blue < lit ? blue : lit);
        at(69) = 56001 + lit;
    }

    Models(const Values& v, const SportData& data, const units::Choice& u) {
        captions(u);
        now(v, data, u);
        number(38, 55001, 2, volume(v.tank.value, u), v.tank.stamp);
        at(40) = v.reserve.stamp && v.reserve.value ? 55096 : 55095;
        number(41, 55001, 4, u.miles ? miles(v.range.value) : v.range.value, v.range.stamp);
        const unsigned tank = level(v.tank.value, 80, 40);
        at(45) = 55097 + tank;
        at(70) = 56042 + tank;
        const int mean = economy(v.consumption10.value, v.consumption10.unit, consumption_unit(u));
        decimal(46, 55024, 2, mean > 999 ? 999 : mean, v.consumption10.stamp);
        number(49, 55024, 3, average_whole(v.kmh10.value, v.kmh10.unit, u.miles), v.kmh10.stamp);
        const int km = v.distance.km();
        number(52, 55024, 6, u.miles ? miles(km) : km, v.distance.known());
        const bool cold = v.exterior10.stamp && v.exterior10.value <= 30;
        const bool f = u.fahrenheit;
        decimal(58, cold ? 55070 : 55047, 3, f ? fahrenheit10(v.exterior10.value) : v.exterior10.value,
                v.exterior10.stamp);
        number(62, 55047, 3, v.percent.value, v.percent.stamp);
        decimal(65, 55047, 3, f ? fahrenheit10(v.interior10.value) : v.interior10.value, v.interior10.stamp);
    }

    static int fahrenheit10(int tenths) { return units::scaled(tenths, 9, 5) + 320; }
    // whole kilometres in whole miles, in 64 bits for a six-digit trip
    static int miles(int km) { return int((km * 15625LL + 12573) / 25146); }
};
}
#endif
