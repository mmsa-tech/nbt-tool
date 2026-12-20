// SPDX-License-Identifier: GPL-3.0-only
// Health in psi and Fahrenheit: shown values converted, backdrops relabelled, bars left on their metric ranges
#include "apps/tuning-health/page/screen.hpp"
#include <assert.h>

const sport_page::Files sport_page::files = SPORT_PAGE_FILES(".", "health.so", "want", "did", "loaded",
    "health.log", "reader.log", "HEALTH");

using namespace sport_page;

int main() {
    HealthState state = HealthState();
    state.values[HEALTH_OIL].valid = 1;
    state.values[HEALTH_OIL].units = 100;
    Models metric, imperial;
    metric.select(state, units::metric_units());
    const units::Choice all = {true, true, true, true, units::mpg_us};
    imperial.select(state, all);
    assert(metric.at(31) == 55000 && metric.at(90) == 55373);
    assert(imperial.at(31) == 55602 && imperial.at(90) == 55603);
    // 100 C oil is 212 F on the same bar level
    assert(imperial.at(74) == 55081 && imperial.at(75) == 55080 && imperial.at(76) == 55081);
    assert(imperial.at(77) == metric.at(77));
    // 1.00 bar of boost is 14.5 psi, shown as hundredths; rail pressure stays in bar
    assert(imperial.shown(0, 100) == 1450 && imperial.shown(0, -20) == -290 && imperial.shown(1, 100) == 100);
    units::Choice psi = units::metric_units();
    psi.psi = true;
    imperial.select(state, psi);
    assert(imperial.at(31) == 55600 && imperial.at(74) == metric.at(74));
    puts("Health in psi and Fahrenheit passed");
}
