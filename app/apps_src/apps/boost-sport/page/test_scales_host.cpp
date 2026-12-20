// SPDX-License-Identifier: GPL-3.0-only
// verify that a damaged configuration never partially changes a scale
#include "apps/boost-sport/page/scales.hpp"
#include <assert.h>

int main() {
    unsigned rpm = 0, nm = 0;
    const char first[] = "rpm=8000\nnm=600\n";
    assert(sport_config::parse(first, sizeof first - 1, rpm, nm) && rpm == 8000 && nm == 600);
    const char second[] = "rpm=7000\r\nnm=1000\r\n";
    assert(sport_config::parse(second, sizeof second - 1, rpm, nm) && rpm == 7000 && nm == 1000);
    for (size_t i = 0; i < sizeof first - 1; ++i) assert(!sport_config::parse(first, i, rpm, nm));
    assert(!sport_config::parse(first, sizeof first, rpm, nm));
    const char* bad[] = {"rpm=9999999\nnm=600\n", "rpm=08000\nnm=600\n", "rpm=6000\nnm=0\n",
                         "rpm=8000\nnm=600\nx", "rpm=8000\nnm=-9\n", "rpm=9000\nnm=1.5\n"};
    for (unsigned i = 0; i < sizeof bad / sizeof *bad; ++i) {
        assert(!sport_config::parse(bad[i], strlen(bad[i]), rpm, nm));
        assert(rpm == 7000 && nm == 1000);
    }
}
