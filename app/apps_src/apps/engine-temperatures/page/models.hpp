// SPDX-License-Identifier: GPL-3.0-only
// temperature digits, bar levels and warm-up indicators
#ifndef APPS_ENGINE_TEMPERATURES_MODELS_HPP
#define APPS_ENGINE_TEMPERATURES_MODELS_HPP
#include "platform/sport-page/convert.hpp"
#include "platform/sport-page/images.hpp"

namespace sport_page {
struct ThermalPanel : ImageSet<200, 235> {
    enum State { missing, warming, ready, hot };
    bool fahrenheit;

    explicit ThermalPanel(bool f) : fahrenheit(f) {}

    // whole degrees in the shown unit; the thresholds and bars stay in Celsius
    int shown(int celsius) const { return fahrenheit ? units::fahrenheit(celsius) : celsius; }

    State row(unsigned index, int degrees, bool valid, int red) {
        const unsigned model = 201 + index * 5;
        const State state = !valid ? missing : degrees >= red ? hot : degrees >= 79 ? ready : warming;
        number(model, 55001, 3, shown(degrees), valid);
        at(model+3) = 55037 + state;
        const unsigned lit = valid ? level(degrees-40, 120, 40) : 0;
        at(model+4) = 55045 + 41 * index + lit;
        at(232+index) = 55229 + 41 * index + lit;
        return state;
    }

    void clockDigits(int seconds) {
        number(221, 55199, 5, 0, false);
        if (seconds < 0 || seconds >= 6000) return;
        at(221) = 55199 + seconds % 10;
        at(222) = 55199 + seconds / 10 % 6;
        at(223) = 55211;
        at(224) = 55199 + seconds / 60 % 10;
        if (seconds >= 600) at(225) = 55199 + seconds / 600;
    }

    void trend(int celsius_tenths) {
        const int tenths = fahrenheit && celsius_tenths != 1000 ? units::fahrenheit_change(celsius_tenths)
                                                                : celsius_tenths;
        const bool show = tenths >= -999 && tenths <= 999;
        const unsigned magnitude = tenths < 0 ? -tenths : tenths;
        for (unsigned i = 226; i <= 230; ++i) at(i) = 55223;
        at(231) = !show ? 55227 : fahrenheit ? 55354 : 55226;
        if (!show) return;
        if (magnitude >= 100) at(227) = 55212 + magnitude / 100;
        at(magnitude >= 100 ? 226 : 227) = tenths < 0 ? 55222 : 55224;
        at(228) = 55212 + magnitude / 10 % 10;
        at(229) = 55225;
        at(230) = 55212 + magnitude % 10;
    }

    // warm-up ends when both readings are past warming, even while one of them is too hot
    State engine(const SportData& data, State* warm_up = 0) {
        at(200) = fahrenheit ? 55352 : 55000;
        at(235) = fahrenheit ? 55353 : 55228;
        const State water = row(0, data.coolant, data.valid & SPORT_COOLANT, 118);
        const State oilState = row(1, data.oil, data.valid & SPORT_OIL, 151);
        const State state = water == hot || oilState == hot ? hot : water < oilState ? water : oilState;
        if (warm_up) *warm_up = water < oilState ? water : oilState;
        at(220) = 55041 + state;
        return state;
    }

    void diagnostics(const Sample& air, const Sample& gearbox) {
        row(2, gearbox.value, gearbox.stamp != 0, 121);
        number(216, air.stamp && air.value >= 65 ? 55025 : 55013, 3, shown(air.value), air.stamp != 0);
        at(219) = 55168 + (air.stamp ? level(air.value, 90, 30) : 0);
    }
};
}
#endif
