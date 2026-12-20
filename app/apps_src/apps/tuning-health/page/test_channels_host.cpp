// SPDX-License-Identifier: GPL-3.0-only
// verify Health with an install's channels file in place of the built-in table
#include "apps/tuning-health/page/screen.hpp"
#include <assert.h>

const sport_page::Files sport_page::files = SPORT_PAGE_FILES(".", "health.so", "want", "did", "loaded",
    "health.log", "reader.log", "HEALTH");

using namespace sport_page;
static unsigned ids[max_images];
static unsigned model(unsigned n) { return ids[n-31]; }

// the MEVD17.2 profile written as a channels file must show exactly what the built-in table shows
static void profile() {
    sport::ChannelScale scales[HEALTH_OIL];
    assert(sport::parseChannels("12 4205 2 0.078125 1 0 0\n12 4AB0 2 0.0390625 1 0 0\n12 58EF 2 0.0005 1 0 0\n"
                                "12 4AC4 2 0.0005 1 0 0\n12 582C 2 0.00024414 1 0 0\n12 5816 2 0.00024414 1 0 0\n"
                                "12 580F 1 0.75 1 -48 0\n12 4201 2 0.0390625 1 0 0\n", scales, HEALTH_OIL));
    Health built, loaded;
    built.enter();
    loaded.enter();
    loaded.useChannels(scales);
    const unsigned raws[][HEALTH_OIL] = {
        {28288, 57600, 36200, 38000, 3441, 3400, 120, 25600}, {12800, 65535, 0, 65535, 4096, 4095, 255, 25000},
        {0, 1, 1, 0, 65535, 0, 0, 1}};
    unsigned a[max_images], b[max_images];
    for (unsigned r = 0; r < 3; ++r) {
        for (unsigned i = 0; i < HEALTH_OIL; ++i) {
            built.didReply(i, raws[r][i], 1000 + r);
            loaded.didReply(i, raws[r][i], 1000 + r);
        }
        built.expire(1000 + r);
        loaded.expire(1000 + r);
        built.select(SportData(), a);
        loaded.select(SportData(), b);
        assert(!memcmp(a, b, built.count() * sizeof(unsigned)));
    }
    scales[HEALTH_RAIL] = sport::ChannelScale();
    scales[HEALTH_RAIL_TARGET] = sport::ChannelScale();
    Health partial;
    partial.enter();
    partial.useChannels(scales);
    assert(partial.wantedDids(1) == 255u - 12u);
    partial.expire(1);
    partial.select(SportData(), ids);
    assert(model(46) == 55016 && model(47) == 55015 && model(49) == 55042);
}

// an intake sensor's raw zero on a profile with the Kelvin offset is no reading, not 273 degrees
static void wildCharge() {
    sport::ChannelScale scales[HEALTH_OIL];
    assert(sport::parseChannels("12 4205 2 0.078125 1 0 0\n12 4AB0 2 0.0390625 1 0 0\n12 58EF 2 0.0005 1 0 0\n"
                                "12 4AC4 2 0.0005 1 0 0\n12 582C 2 0.00024414 1 0 0\n12 5816 2 0.00024414 1 0 0\n"
                                "12 4846 2 0.1 1 -273.14 0\n12 4201 2 0.0390625 1 0 0\n", scales, HEALTH_OIL));
    Health health;
    health.enter();
    health.useChannels(scales);
    health.didReply(HEALTH_CHARGE, 0, 1000);
    assert(!health.state().values[HEALTH_CHARGE].valid);
    health.didReply(HEALTH_CHARGE, 65535, 1001);
    assert(!health.state().values[HEALTH_CHARGE].valid);
    health.didReply(HEALTH_CHARGE, 3131, 1002);
    assert(health.state().values[HEALTH_CHARGE].valid && health.state().values[HEALTH_CHARGE].units == 160);
}

int main() {
    profile();
    wildCharge();
    puts("Health channels file checks passed");
}
