// SPDX-License-Identifier: GPL-3.0-only
// the warm-up clock with one reading too hot and the other still cold
#ifndef APPS_ENGINE_TEMPERATURES_PAGE_TEST_HOT_WATER_HPP
#define APPS_ENGINE_TEMPERATURES_PAGE_TEST_HOT_WATER_HPP

// hot coolant with cold oil is not warm yet: the clock stops when the oil gets there too
static void hotWater() {
    View v;
    SportData d = {0, 0, 0, 70, 70, SPORT_COOLANT | SPORT_OIL};
    v.show(100000, d);
    d.coolant = 118;
    d.oil = 76;
    v.show(160000, d);
    assert(v.ids[20] == 55044 && v.ids[21] == 55209);
    d.oil = 79;
    v.show(161000, d);
    assert(v.ids[21] == 55200);
}

#endif
