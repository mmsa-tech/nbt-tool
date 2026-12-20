// SPDX-License-Identifier: GPL-3.0-only
// visit-scoped screen demand and reader restarts without CDS fallback
#include "platform/sport-page/test_hmi_host.hpp"
namespace page_runtime {
static uint64_t simulated_ms = 1000;
static uint64_t testTime() { return simulated_ms; }
}
#define now_ms testTime
#include "platform/sport-page/page.cpp"
#include "platform/sport-page/visit.cpp"
#include "platform/sport-page/subscriptions.cpp"
#include "platform/sport-page/reports.cpp"
#include "platform/sport-page/tick.cpp"
#include "platform/sport-page/settings.cpp"
#undef now_ms

TEST_SPORT_FILES("dids.so", "test-dids");
using namespace sport_page;
using page_runtime::simulated_ms;

struct Panel : Screen {
    unsigned mask, replies, refusals;
    uint64_t stamp;
    unsigned first() const { return 32; }
    unsigned count() const { return 1; }
    void select(const SportData& d, unsigned* ids) {
        assert(!(d.valid & ~SPORT_RPM));
        blank(ids);
    }
    void blank(unsigned* ids) { ids[0] = 1; }
    unsigned wantedDids(uint64_t now) const {
        assert(now == simulated_ms);
        return mask;
    }
    void didReply(unsigned channel, unsigned raw, uint64_t ms) {
        assert(channel == 15 && raw == 65535);
        stamp = ms;
        ++replies;
    }
    void didRefused(unsigned channel) {
        assert(channel == 0);
        ++refusals;
    }
};

static void tickAfter(unsigned delay, unsigned mask) {
    simulated_ms += delay;
    bmw::dispatch();
    if (!mask) { assert(!present(files.want)); return; }
    FILE* file = fopen(files.want, "r");
    unsigned stamp, bits;
    assert(file && fscanf(file, "%u 250 %u", &stamp, &bits) == 2 && !fclose(file));
    assert(bits == mask && stamp == simulated_ms);
}

static void record(unsigned stamp) {
    char text[sport::recordBytes];
    int used = snprintf(text, sizeof text, "S3 1 0 0");
    for (unsigned i = 1; i < 15; ++i)
        used += snprintf(text + used, sizeof text - used, " 1000000000000000000 65535");
    used += snprintf(text + used, sizeof text - used, " %u 65535\n", stamp);
    assert(publish(files.did, "reply.tmp", text, used));
}

static void visits(Panel& panel) {
    bmw::setFocus(true);
    tickAfter(3100, 0);
    tickAfter(2300, 0);
    assert(!readers);
    running = true;
    panel.mask = 32769;
    tickAfter(150, panel.mask);
    bmw::sample(1234);
    assert(readers == 1 && present(files.want));
    record(4099);
    tickAfter(150, 32768);
    assert(panel.refusals == 1 && !panel.replies);
    record(6800);
    tickAfter(150, 32768);
    tickAfter(150, 32768);
    assert(panel.replies == 1 && panel.stamp == 6800 && panel.refusals == 1);
    record(7050);
    panel.mask = 0;
    tickAfter(150, 0);
    assert(panel.replies == 2 && panel.stamp == 7050);
    panel.mask = 32769;
    tickAfter(150, 32768);
    bmw::setFocus(false);
    assert(!present(files.want));
    bmw::setFocus(true);
    tickAfter(150, 32769);
    tickAfter(150, 32768);
    assert(panel.replies == 2 && panel.refusals == 2 && readers == 1);
    bmw::setFocus(false);
}

int main() {
    char dir[] = "dids-XXXXXX";
    assert(mkdtemp(dir) && !chdir(dir));
    library("dids");
    bmw::IDispatcher dispatcher;
    bmw::Bundle bundle;
    Panel panel = Panel();
    Page page(dispatcher, "test", bundle, bundle, panel);
    visits(panel);
    running = false;
    bmw::setFocus(true);
    tickAfter(150, panel.mask);
    for (unsigned i = 1; i < 6; ++i) {
        tickAfter(6499, panel.mask);
        assert(readers == i + 1);
        tickAfter(1, panel.mask);
        assert(readers == i + 2);
    }
    tickAfter(6500, 0);
    assert(readers == 7);
    bmw::setFocus(false);
    bmw::setFocus(true);
    tickAfter(150, panel.mask);
    assert(readers == 8);
    page.close();
    assert(!present(files.want));
    puts("Sport screen DID delivery and retries passed");
}
