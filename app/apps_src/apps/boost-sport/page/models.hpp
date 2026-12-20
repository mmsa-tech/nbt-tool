// SPDX-License-Identifier: GPL-3.0-only
// select installed glyphs, tracks and labels for the Classic image models
#ifndef APPS_BOOST_SPORT_PAGE_MODELS_HPP
#define APPS_BOOST_SPORT_PAGE_MODELS_HPP
#include "platform/sport-page/convert.hpp"
#include "platform/sport-page/images.hpp"
#include "platform/sport-page/units.hpp"
#include "platform/sport-reader/sport-reader.h"

namespace sport_page {
struct Scales {
    unsigned rpm, nm, rpmLabel, nmLabel;  // labels in the full layout, 313 ids before those in split screen
    unsigned nmIndex;

    bool select(unsigned r, unsigned t) {
        const unsigned limits[] = {500, 600, 640, 700, 750, 800, 900, 1000};
        if (r < 6000 || r > 9000 || r % 1000) return false;
        for (unsigned i = 0; i < 8; ++i) {
            if (limits[i] != t) continue;
            rpm = r;
            nm = t;
            rpmLabel = 55160 + (r - 6000) / 1000;
            nmLabel = 55164 + i;
            nmIndex = i;
            return true;
        }
        return false;
    }
};

// backdrops for each mix of speed and temperature units; the torque unit has its own captions and scales
struct Models : ImageSet<31, 61> {
    static unsigned temperature(int value, bool valid, int red) {
        if (!valid || value <= 40) return 55200;
        const unsigned band = value >= red ? 2 : value >= 80 ? 1 : 0;
        return 55200 + 33 * band + level(value - 40, 120, 32);
    }

    void select(const SportData& d, const Scales& scales, const units::Choice& unit) {
        const unsigned look = unit.miles + 2 * unit.fahrenheit;
        at(31) = look ? 55499 + look : 55000;
        at(61) = look ? 55502 + look : 55400;
        number(32, 55001, 4, d.rpm, d.valid & SPORT_RPM, 49);
        number(36, 55017, 3, unit.miles ? units::mph(d.kmh) : d.kmh, d.valid & SPORT_KMH);
        number(39, 55029, 4, unit.pound_feet ? units::pound_feet(d.nm) : d.nm, d.valid & SPORT_NM, 50);
        if (unit.pound_feet) at(50) += 55506 - 55041;
        const bool f = unit.fahrenheit;
        number(43, 55045, 3, f ? units::fahrenheit(d.coolant) : d.coolant, d.valid & SPORT_COOLANT);
        number(46, 55045, 3, f ? units::fahrenheit(d.oil) : d.oil, d.valid & SPORT_OIL);
        at(51) = 55100 + level(d.valid & SPORT_RPM ? d.rpm : 0, scales.rpm, 40);
        at(52) = 55300 + level(d.valid & SPORT_NM ? d.nm : 0, scales.nm, 30);
        at(53) = temperature(d.coolant, d.valid & SPORT_COOLANT, 117);
        at(54) = temperature(d.oil, d.valid & SPORT_OIL, 150);
        at(55) = scales.rpmLabel;
        at(56) = unit.pound_feet ? 55510 + scales.nmIndex : scales.nmLabel;
        // the shorter tracks and scales beside the split screen
        at(57) = at(51) + 301;
        at(58) = at(52) + 142;
        at(59) = scales.rpmLabel + 313;
        at(60) = unit.pound_feet ? 55518 + scales.nmIndex : scales.nmLabel + 313;
    }
};
}
#endif
