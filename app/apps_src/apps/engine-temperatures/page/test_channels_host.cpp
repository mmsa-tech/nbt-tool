// SPDX-License-Identifier: GPL-3.0-only
// the Temperatures screen with an install's channels file in place of the built-in table
#include "apps/engine-temperatures/page/temperatures.hpp"
#include <assert.h>

const sport_page::Files sport_page::files = SPORT_PAGE_FILES(".", "lib.so", "want", "did", "loaded",
                                                              "temperatures.log", "reader.log", "TEST");
using namespace sport_page;

struct View : Temperatures {
    unsigned ids[max_images];
    void use(const char* text) {
        TempChannels table;
        assert(sport::parseChannels(text, table.scales, 2));
        table.loaded = true;
        useChannels(table);
    }
};

int main() {
    // the MEVD17.2 and 8HP tables written as a channels file show what the built-in table shows
    View built, loaded;
    loaded.use("12 580F 1 0.75 1 -48 0\n18 DA12 2 1 1 -48 1\n");
    const unsigned raws[][2] = {{120, 120}, {255, 65535}, {0, 228}, {64, 0}, {300, 70000}};
    for (unsigned r = 0; r < 5; ++r) {
        for (unsigned i = 0; i < 2; ++i) {
            built.didReply(i, raws[r][i], 1000 * (r + 1));
            loaded.didReply(i, raws[r][i], 1000 * (r + 1));
        }
        built.expire(1000 * (r + 1));
        loaded.expire(1000 * (r + 1));
        built.select(SportData(), built.ids);
        loaded.select(SportData(), loaded.ids);
        assert(!memcmp(built.ids, loaded.ids, built.count() * sizeof(unsigned)));
        assert(built.wantedDids(1000 * (r + 1)) == loaded.wantedDids(1000 * (r + 1)));
    }
    // a car without a readable gearbox temperature never asks for it
    View partial;
    partial.use("12 580F 1 0.75 1 -48 0\n-\n");
    assert(partial.wantedDids(1) == 1);
    puts("Temperatures channels file checks passed");
}
