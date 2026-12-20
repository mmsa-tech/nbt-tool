// SPDX-License-Identifier: GPL-3.0-only
// what a page did since the last summary, as one log line
#ifndef PLATFORM_IDRIVE_PAGE_COUNTS_HPP
#define PLATFORM_IDRIVE_PAGE_COUNTS_HPP
#include <stdint.h>
#include <stdio.h>

namespace page_runtime {
inline unsigned since(uint64_t then, uint64_t now) { return then && now > then ? unsigned(now - then) : 0; }

struct Stall {
    const char *call, *missing;  // what does not return, or what the next refresh waits for
    unsigned number, age_ms, data_ms;
    bool data;

    void format(char* text, unsigned size) const {
        char last[40] = "no data yet";
        if (data) snprintf(last, sizeof last, "last data %u ms ago", data_ms);
        if (call) snprintf(text, size, "STUCK in %s %u for %u ms, %s", call, number, age_ms, last);
        else snprintf(text, size, "STUCK without a refresh for %u ms: %s, %s", age_ms, missing, last);
    }
};

struct PageCounts {
    uint64_t since_ms;
    unsigned refreshes, gap_ms, late_ms, queue_ms, lock_ms, run_ms;
    unsigned images, refused, slowest_ms, slowest;
    bool trouble;

    static void most(unsigned& kept, unsigned value) { if (value > kept) kept = value; }

    void refreshed(unsigned gap, unsigned late, unsigned queue) {
        ++refreshes;
        most(gap_ms, gap);
        most(late_ms, late);
        most(queue_ms, queue);
    }

    void updated(unsigned model, unsigned took_ms, bool accepted) {
        ++images;
        refused += !accepted;
        if (took_ms < slowest_ms) return;
        slowest_ms = took_ms;
        slowest = model;
    }

    int format(char* text, unsigned size, unsigned window_ms) const {
        return snprintf(text, size, "%s %u s: %u refreshes, longest gap %u ms (timer late %u, iDrive queue %u, "
                        "lock %u, run %u), %u images, %u refused, slowest %u ms in model %u",
                        trouble ? "TROUBLE in" : "on time for", (window_ms + 500) / 1000, refreshes, gap_ms, late_ms,
                        queue_ms, lock_ms, run_ms, images, refused, slowest_ms, slowest);
    }
};
}
#endif
