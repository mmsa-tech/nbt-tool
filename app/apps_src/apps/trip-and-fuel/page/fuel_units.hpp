// SPDX-License-Identifier: GPL-3.0-only
// fuel readings in the units a page shows: consumption, fuel flow, volume and average speed
#ifndef APPS_TRIP_AND_FUEL_PAGE_FUEL_UNITS_HPP
#define APPS_TRIP_AND_FUEL_PAGE_FUEL_UNITS_HPP
#include "platform/sport-page/convert.hpp"
#include "platform/sport-page/units.hpp"

namespace trip {
// iDrive's consumption units: 1 l/100 km, 2 mpg UK, 3 mpg US, 4 km/l
enum { per_100km = 1, mpg_uk, mpg_us, km_per_litre, max_tenths = 9999 };

inline int consumption_unit(const units::Choice& choice) { return choice.consumption + 1; }
inline bool gallons(const units::Choice& choice) {
    return choice.consumption == units::mpg_uk || choice.consumption == units::mpg_us;
}

// litres per 100 km times this is mpg UK, mpg US or km/l, and the other way round
inline double inverse(int unit) { return unit == mpg_uk ? 282.481 : unit == mpg_us ? 235.215 : 100.0; }

// consumption in tenths from one unit to another; the inverse units of no fuel at all show their top value,
// and a distance per fuel of zero (no data yet) stays zero
inline int economy(int tenths, int from, int to) {
    if (tenths < 0) return -1;
    if (from == to || (!tenths && from != per_100km)) return tenths;
    const double value = tenths / 10.0;
    const double litres = from == per_100km ? value : value > 0 ? inverse(from) / value : 0;
    const double shown = to == per_100km ? litres : litres > 0 ? inverse(to) / litres : max_tenths / 10.0;
    const double result = shown * 10 + 0.5;
    return result > max_tenths ? max_tenths : int(result);
}

// litres, or litres an hour, in UK or US gallons where the page shows mpg; tenths stay tenths
inline int volume(int litres, const units::Choice& choice) {
    if (!gallons(choice) || litres < 0) return litres;
    return int(litres / (choice.consumption == units::mpg_uk ? 4.54609 : 3.785411784) + 0.5);
}

// an average speed in tenths from iDrive's unit (1 km/h, 2 mph) to the shown one
// in whole units, rounded once from the tenths the car sends
inline int average_whole(int tenths, int from, bool miles) {
    if (from == (miles ? 2 : 1)) return (tenths + 5) / 10;
    return miles ? units::scaled(tenths, 15625, 251460) : units::scaled(tenths, 25146, 156250);
}

inline int average_speed(int tenths, int from, bool miles) {
    if (from == (miles ? 2 : 1)) return tenths;
    return miles ? units::scaled(tenths, 15625, 25146) : units::scaled(tenths, 25146, 15625);
}
}
#endif
