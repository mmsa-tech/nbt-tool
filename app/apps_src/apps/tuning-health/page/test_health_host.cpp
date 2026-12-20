// SPDX-License-Identifier: GPL-3.0-only
// verify Health selections from parsed reader records and temperature callbacks
#include "apps/tuning-health/page/screen.hpp"
#include <assert.h>

const sport_page::Files sport_page::files = SPORT_PAGE_FILES(".", "health.so", "want", "did", "loaded",
    "health.log", "reader.log", "HEALTH");

using namespace sport_page;
#include "apps/tuning-health/page/test_saturated.hpp"
static unsigned ids[max_images];
static unsigned model(unsigned n) { return ids[n-31]; }

static void show(Health& screen, unsigned ms) {
    screen.expire(ms);
    screen.select(SportData(), ids);
}

static void visit(Health& screen) {
    unsigned empty[max_images];
    screen.blank(empty);
    screen.enter();
    show(screen, 1);
    assert(screen.count() == 60 && screen.wantedDids(1) == 255);
    assert(!memcmp(ids, empty, screen.count()*sizeof(unsigned)));
    assert(model(32) == 55011 && model(36) == 55037 && model(44) == 55105 && model(45) == 55167);
    assert(model(70) == 55089 && model(82) == 55368);
    DidVisit visit = DidVisit();
    DidRecord record;
    visit.wanted = 255;
    assert(record.parse("S3 0 100 28288 100 57600 100 36200 100 38000 100 3441 100 3400 100 120 100 25600\n"));
    visit.collect(screen, record, 255, 100, 1);
    screen.deliver(0, "{\"temperature\":{\"oil\":108,\"engine\":96}}", 100);
    show(screen, 100);
    assert(model(32) == 55002 && model(33) == 55003 && model(34) == 55018 && model(35) == 55012);
    assert(model(36) == 55032 && model(40) == 55031 && model(43) == 55037);
    assert(model(44) == 55123 && model(45) == 55231 && model(56) == 55132 && model(68) == 55114);
    assert(model(73) == 55320 && model(77) == 55323 && model(81) == 55322);
    assert(model(74) == 55087 && model(78) == 55085 && model(82) == 55369);
    screen.didReply(0, 24960, 200);
    show(screen, 200);
    assert(model(44) == 55150 && model(43) == 55063 && model(82) == 55370);
    assert(record.parse("S3 48 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0\n"));
    visit.collect(screen, record, 255, 210, 1);
    show(screen, 210);
    assert(model(58) == 55016 && model(59) == 55015 && model(60) == 55014 && model(82) == 55368);
    assert(model(61) == 55042 && model(64) == 55042 && !(screen.wantedDids(9000) & 48));
    show(screen, 3101);
    assert(model(74) == 55089 && model(78) == 55089 && model(77) == 55269 && model(81) == 55269);
}

static void limits(Health& screen) {
    const unsigned ages[] = {5000, 7500, 3750, 5000, 3750, 7500, 10000, 30000};
    for (unsigned i = 0; i < HEALTH_OIL; ++i) {
        HealthState state = HealthState();
        // the highest reply, except ambient pressure, whose highest real reading is about 1000 hPa
        const bool ambient = i == HEALTH_AMBIENT;
        const unsigned char bytes[] = {static_cast<unsigned char>(ambient ? 100 : 255),
                                       static_cast<unsigned char>(ambient ? 0 : 255)};
        const HealthChannel channel = HealthChannel(i);
        assert(health_reply(&state, health_did(i), bytes, i == 6 ? 1 : 2, 100));
        state.now_ms = ages[i]+100;
        assert(health_status(&state, channel) == HEALTH_FRESH);
        ++state.now_ms;
        assert(health_status(&state, channel) == HEALTH_STALE);
        screen.enter();
        screen.didReply(i, i == 6 ? 256 : 65536, 100);
        assert(screen.wantedDids(101) == 255);
    }
    screen.deliver(0, "{\"temperature\":{\"engine\":-40,\"oil\":200}}", 100);
    show(screen, 3100);
    assert(model(77) == 55367 && model(80) == 55089 && model(79) == 55083);
    screen.deliver(0, "{\"temperature\":{\"oil\":201,\"engine\":-41}}", 3200);
    show(screen, 3200);
    assert(model(74) == 55089 && model(78) == 55089);
}

static void thresholds() {
    Models m;
    const int target[] = {50000, 30000, 4096};
    const int boundary[] = {1920, 3000, 204};
    const int outside[] = {1921, 3080, 205};
    Health screen;
    screen.didReply(HEALTH_AMBIENT, 25600, 100);
    for (unsigned i = 0; i < 3; ++i) {
        screen.didReply(2*i+1, target[i], 100);
        screen.didReply(2*i, i ? target[i] : target[i]/2, 100);
    }
    for (unsigned i = 0; i < 3; ++i) {
        const int center = i ? target[i] : target[i]/2;
        for (int sign = -1; sign <= 1; sign += 2) {
            screen.didReply(2*i, center + sign*boundary[i], 100);
            show(screen, 100);
            assert(model(82) == 55369);
            screen.didReply(2*i, center + sign*outside[i], 100);
            show(screen, 100);
            assert(model(82) == 55370 && model(i ? 40+12*i : 40) == 55058);
        }
        screen.didReply(2*i, center, 100);
    }
    m.digits(32, 55001, 4, -256, HEALTH_FRESH, true);
    assert(m.at(35) == 55011 && m.at(34) == 55019);
    m.digits(32, 55027, 4, 1600, HEALTH_FRESH, true, true);
    assert(m.at(35) == 55038 && m.at(34) == 55039 && m.at(33) == 55028 && m.at(32) == 55033);
}

static void bars() {
    const int degrees[][5] = {{0, 20, 40, 50, 60}, {40, 65, 90, 120, 150}, {40, 65, 90, 104, 117}};
    const HealthChannel channels[] = {HEALTH_CHARGE, HEALTH_OIL, HEALTH_COOLANT};
    HealthState state = HealthState();
    Models m;
    for (unsigned i = 0; i < 3; ++i) {
        HealthValue& v = state.values[channels[i]];
        v.valid = 1;
        for (unsigned j = 0; j < 5; ++j) {
            v.units = degrees[i][j] * (i ? 1 : 4);
            m.select(state, units::metric_units());
            assert((m.at(73+4*i)-55269) % 33 == 8*j);
        }
    }
}

int main() {
    saturated();
    bars();
    thresholds();
    Health screen;
    visit(screen);
    screen.didReply(0, 30000, 10100);
    FILE* log = fopen(files.page_log, "r");
    assert(log);
    char line[160];
    bool range = false;
    while (fgets(line, sizeof line, log)) {
        if (strstr(line, "raw_min=24960 raw_max=30000")) range = true;
    }
    assert(!fclose(log) && range);
    limits(screen);
    visit(screen);
    puts("Health models, reader, visit and expiry checks passed");
}
