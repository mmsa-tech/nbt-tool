// SPDX-License-Identifier: GPL-3.0-only
// Trip and Fuel in other units: metric CDS readings converted, iDrive's averages taken in the unit they come in
#include "apps/trip-and-fuel/page/trip.hpp"
#include <assert.h>

using namespace trip;

static Values readings(const char* consumption, const char* speed) {
    Values v = Values();
    v.deliver(fuel, "{\"fuel\":{\"range\":833,\"tanklevel\":46,\"reserve\":0}}", 100);
    v.deliver(average, consumption, 100);
    v.deliver(trip::speed, speed, 100);
    v.deliver(outside, "{\"temperatureExterior\":2.5}", 100);
    v.deliver(cabin, "{\"temperatureInterior\":21.5}", 100);
    return v;
}

static void american() {
    const units::Choice us = {true, true, true, true, units::mpg_us};
    const Values v = readings("{\"averageConsumption\":{\"averageConsumption2\":10.8,\"unit\":1}}",
                              "{\"averageSpeed\":{\"averageSpeed2\":63.5,\"unit\":1}}");
    Models m(v, SportData(), us);
    assert(m.at(71) == 56000 && m.at(72) == 57001 && m.at(73) == 57003 && m.at(74) == 57006);
    assert(m.at(75) == 57009 && m.at(76) == 57003 && m.at(77) == 57011 && m.at(78) == 57011);
    assert(m.at(79) == 57014 && m.at(81) == 57018 && m.at(80) == 57022 && m.at(82) == 57025);
    // 46 l is 12 US gallons, 833 km 518 miles, 10.8 l/100 km 21.8 mpg, 63.5 km/h 39 mph
    assert(m.at(38) == 55003 && m.at(39) == 55002);
    assert(m.at(41) == 55009 && m.at(42) == 55002 && m.at(43) == 55006 && m.at(44) == 55012);
    assert(m.at(46) == 55025 && m.at(47) == 55026 && m.at(48) == 55044);
    assert(m.at(49) == 55033 && m.at(50) == 55027 && m.at(51) == 55035);
    // 2.5 C is 36.5 F, still shown as cold; 21.5 C is 70.7 F
    assert(m.at(58) == 55076 && m.at(59) == 55073 && m.at(60) == 55081 && m.at(61) == 55087);
    assert(m.at(65) == 55047 && m.at(66) == 55054 && m.at(68) == 55066);
}

static void reportedInOtherUnits() {
    const Values v = readings("{\"averageConsumption\":{\"averageConsumption2\":27.4,\"unit\":3}}",
                              "{\"averageSpeed\":{\"averageSpeed2\":40,\"unit\":2}}");
    Models metric(v, SportData(), units::metric_units());
    // 27.4 mpg US is 8.6 l/100 km and 40 mph is 64 km/h
    assert(metric.at(46) == 55032 && metric.at(48) == 55042 && metric.at(74) == 57004);
    assert(metric.at(49) == 55028 && metric.at(50) == 55030 && metric.at(75) == 57008);
    units::Choice same = units::metric_units();
    same.miles = true;
    same.consumption = units::mpg_us;
    Models shown(v, SportData(), same);
    assert(shown.at(46) == 55031 && shown.at(47) == 55026 && shown.at(48) == 55040);
    assert(shown.at(49) == 55024 && shown.at(50) == 55028);
    // British gallons are larger: 27.4 mpg US is 32.9 mpg UK
    same.consumption = units::mpg_uk;
    Models british(v, SportData(), same);
    assert(british.at(46) == 55026 && british.at(47) == 55027 && british.at(48) == 55045);
    assert(british.at(74) == 57005 && british.at(80) == 57021);
    // 46 l is 10 British gallons
    assert(british.at(38) == 55001 && british.at(39) == 55002);
}

static void conversions() {
    assert(economy(0, per_100km, mpg_us) == max_tenths && economy(0, mpg_us, per_100km) == 0);
    assert(economy(0, mpg_us, mpg_uk) == 0 && economy(0, km_per_litre, mpg_us) == 0);
    assert(economy(100, per_100km, km_per_litre) == 100 && economy(-1, per_100km, mpg_uk) == -1);
    assert(volume(46, units::metric_units()) == 46 && average_speed(1000, 1, true) == 621);
    assert(average_whole(635, 1, true) == 39 && average_whole(395, 2, false) == 64);
    assert(average_whole(635, 1, false) == 64);
}

int main() {
    american();
    reportedInOtherUnits();
    conversions();
    puts("Trip and Fuel units passed");
}
