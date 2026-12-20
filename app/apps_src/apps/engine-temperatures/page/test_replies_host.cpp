// SPDX-License-Identifier: GPL-3.0-only
// per-channel reply logging and rejection backoff
#include "apps/engine-temperatures/page/temperatures.hpp"
#include <assert.h>

const sport_page::Files sport_page::files = SPORT_PAGE_FILES(".", "lib.so", "want", "did", "loaded",
    "replies.log", "reader.log", "TEST");

int main() {
    sport_page::Temperatures screen;
    screen.didReply(1, 100, 1000);
    screen.didReply(1, 105, 10999);
    screen.didReply(1, 104, 11000);
    screen.didReply(1, 105, 13001);
    screen.didReply(0, 120, 13002);
    screen.didReply(1, 65535, 15100);
    assert(screen.wantedDids(23099) == 1 && screen.wantedDids(23100) == 3);
    screen.didReply(1, 65535, 23100);
    screen.didReply(1, 100, 35100);
    assert(screen.wantedDids(37100) == 1 && screen.wantedDids(37101) == 3);
    screen.enter();
    screen.didReply(1, 100, 37200);
    screen.didRefused(1);
    const char* lines[] = {"DA12 ms=1000 ", "DA12 ms=13001 ", "580F ms=13002 ", "DA12 ms=15100 ",
                           "DA12 ms=35100 ", "DA12 ms=37200 ", "DA12 refused"};
    FILE* log = fopen(sport_page::files.page_log, "r");
    assert(log);
    char line[160];
    for (unsigned i = 0; i < sizeof lines / sizeof *lines; ++i)
        assert(fgets(line, sizeof line, log) && strstr(line, lines[i]));
    assert(!fgets(line, sizeof line, log) && !fclose(log));
}
