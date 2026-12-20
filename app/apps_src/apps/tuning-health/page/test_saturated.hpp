// SPDX-License-Identifier: GPL-3.0-only
// the Health verdict against a boost target at the top of the DME's range
#ifndef APPS_TUNING_HEALTH_PAGE_TEST_SATURATED_HPP
#define APPS_TUNING_HEALTH_PAGE_TEST_SATURATED_HPP

// a stage 2 target past the top of the DME's range gives no ON TARGET
static void saturated() {
    HealthState state = HealthState();
    const unsigned dids[] = {0x4201, 0x4205, 0x4ab0, 0x58ef, 0x4ac4, 0x582c, 0x5816};
    const unsigned raws[] = {25600, 30848, 65535, 36000, 36000, 4096, 4096};
    for (unsigned i = 0; i < 7; ++i) {
        const unsigned char bytes[] = {static_cast<unsigned char>(raws[i] >> 8), static_cast<unsigned char>(raws[i])};
        assert(health_reply(&state, dids[i], bytes, 2, 100 + i));
    }
    Models m;
    m.select(state, units::metric_units());
    assert(m.at(83) == 55372 && m.at(82) == 55368);
    const unsigned char under[] = {78, 32};
    assert(health_reply(&state, 0x4205, under, 2, 110));
    m.select(state, units::metric_units());
    assert(m.at(82) == 55370);
}

#endif
