// SPDX-License-Identifier: GPL-3.0-only
// interrupted fuel windows and the part of the bar up to the average
#include "apps/trip-and-fuel/page/trip.hpp"
#include <assert.h>
#include <stdio.h>

using namespace trip;

static void boundaries() {
    Counter c = Counter();
    c.push("{\"consumption\":0}", 1);
    c.push("{\"consumption\":60000}", 1501);
    assert(c.count == 2);
    c.push("{\"consumption\":54465}", 3001);
    assert(c.count == 1);
    c.push("{\"consumption\":54466}", 4502);
    assert(c.count == 1);
    c.push("{\"consumption\":34466}", 5302);
    assert(c.count == 2);
    c.push("{\"consumption\":34465}", 6002);
    assert(c.count == 1);
}

static void fullThrottle() {
    // 144 l/h with callbacks alternately 1050 and 950 ms apart keeps its window
    Counter c = Counter();
    unsigned value = 0;
    uint64_t ms = 1;
    for (unsigned i = 0; i < 8; ++i) {
        char text[32];
        snprintf(text, sizeof text, "{\"consumption\":%u}", value & 0xffff);
        c.push(text, ms);
        value += 40000;
        ms += i % 2 ? 950 : 1050;
    }
    assert(c.count == 6);
    c.push("{\"consumption\":0}", ms);
    c.push("{\"consumption\":65535}", ms + 1000);
    assert(c.count == 1);
}

int main() {
    boundaries();
    fullThrottle();
    sport_page::Trip screen;
    unsigned ids[64];
    SportData d = {0, 100, 0, 0, 0, SPORT_KMH};
    screen.deliver(consumption, "{\"consumption\":0}", 1000);
    screen.deliver(consumption, "{\"consumption\":14464}", 3000);
    screen.select(d, ids);
    assert(ids[0] == 55011);
    screen.enter();
    screen.deliver(consumption, "{\"consumption\":4000}", 4000);
    screen.deliver(consumption, "{\"consumption\":3000}", 5000);
    screen.deliver(consumption, "{\"consumption\":6000}", 6000);
    screen.select(d, ids);
    assert(ids[0] == 55011);
    screen.deliver(consumption, "{\"consumption\":9000}", 7000);
    screen.deliver(average, "{\"averageConsumption\":{\"averageConsumption2\":10.8,\"unit\":1}}", 7000);
    screen.select(d, ids);
    assert(ids[5] == 55138+253+22);
    screen.deliver(average, "{\"averageConsumption\":{\"averageConsumption2\":10.1,\"unit\":1}}", 7100);
    screen.select(d, ids);
    assert(ids[5] == 55138+253+20);
}
