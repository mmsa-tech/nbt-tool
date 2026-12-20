// SPDX-License-Identifier: GPL-3.0-only
// verify the Classic CDS wire shape, DME handoff and expiry independently per field
#include "platform/sport-page/cds.hpp"
#include "platform/sport-page/measurements.hpp"
#include "platform/sport-page/diagnostics.hpp"
#include <assert.h>

using namespace sport_page;

static void recordedStart() {
    Sample v[5] = {}, empty[5] = {};
    assert(cds::accept(rpm, "{\"RPMSpeed\":0}", v, 16000));
    assert(cds::accept(speed, "{\"speedActual\":0}", v, 16251));
    assert(cds::accept(coolant, "{\"temperature\":{\"engine\":41,\"oil\":42}}", v, 16269));
    assert(cds::accept(torque, "{\"torque\":-53}", v, 16294));
    const SportData data = liveValues(v, empty, 16295);
    assert(data.valid == 31 && !data.rpm && !data.kmh && data.nm == -53 && data.coolant == 41 && data.oil == 42);
    assert(!demandMask(v, 16295, 14000, true));
    assert(cds::accept(torque, "{\"torque\":null}", v, 16300));
    assert(!demandMask(v, 16300, 14000, true) && !(liveValues(v, empty, 16300).valid & SPORT_NM));
    assert(cds::accept(speed, "{\"speedActual\":3}", v, 17000));
    assert(cds::accept(coolant, "{\"temperature\":{\"engine\":101,\"oil\":102}}", v, 17000));
    assert(display(v, 17000).kmh == 3 && display(v, 17000).oil == 102);
    assert(demandMask(v, 18200, 14000, true) == 1);
    assert(demandMask(v, 19200, 14000, true) == 3);
    assert(demandMask(v, 22000, 14000, true) == 15);
    assert(!demandMask(v, 22000, 14000));
}

static void rejectedSamples() {
    Sample v[5] = {};
    const char* bad[] = {"{\"torque\":12, \"torque\":4}", "{\"torque\":01}", "{\"torque\":42.2}",
                         "{\"other\":{\"torque\":3}}", "{\"torque\":-}", "{\"torque\":99}x", 0};
    for (unsigned i = 0; i < sizeof bad / sizeof *bad; ++i) {
        assert(cds::accept(torque, "{\"torque\":630}", v, 80));
        assert(!cds::accept(torque, bad[i], v, 81) && !v[torque].stamp);
    }
    assert(cds::accept(speed, "{\"speedActual\":65535}", v, 80) && !v[speed].stamp);
    assert(cds::accept(rpm, "{\"RPMSpeed\":65535}", v, 80) && !v[rpm].stamp);
    assert(cds::accept(coolant, " {\"temperature\": {\"oil\": null, \"engine\":0}}\r", v, 80));
    assert(v[coolant].stamp && !v[oil].stamp);
    assert(cds::accept(coolant, "{\"temperature\":{\"engine\":-48,\"oil\":207}}", v, 80));
    assert(!v[coolant].stamp && !v[oil].stamp);
    assert(!cds::accept(coolant, "{\"temperature\":{\"oil\":109,\"oil\":90}}", v, 81));
    assert(!v[coolant].stamp && !v[oil].stamp);
}

static void fallback() {
    Sample v[5] = {}, d[5] = {};
    assert(!demandMask(v, 100000, 0, true) && !demandMask(v, 3199, 1000, true));
    const char line[] = "S3 0 3300 3800 3300 6400 3300 192 3300 217\n";
    DidRecord record;
    assert(record.parse("S3 0 1 65535 2 0 3 0 4 0\n"));
    assert(!record.parse("S3 0 1 65536 2 0 3 0 4 0\n"));
    assert(record.parse(line));
    assert(scaled(coolant, 0) == -48 && scaled(coolant, 62) == -2 && scaled(coolant, 64) == 0);
    assert(!allowed(speed, 401) && !allowed(rpm, 9001) && !allowed(oil, -41));
    record.fallback(d, 3301, 3301, 15);
    assert(!display(d, 3301).valid);
    record.fallback(d, 3299, 1000, 15);
    assert(!display(d, 3301).valid);
    record.fallback(d, 3301, 1000, 15);
    assert(liveValues(v, d, 3301).valid == 27);
    assert(cds::accept(rpm, "{\"RPMSpeed\":1950}", v, 3270));
    assert(cds::accept(torque, "{\"torque\":630}", v, 3270));
    assert(cds::accept(coolant, "{\"temperature\":{\"oil\":113}}", v, 3270));
    const SportData result = liveValues(v, d, 3301);
    assert(result.valid == 31 && result.nm == 630 && result.rpm == 1950 && result.kmh == 50);
    assert(result.coolant == 96 && result.oil == 113 && demandMask(v, 3301, 1000, true) == 6);
    assert(liveValues(v, d, 5500).valid == SPORT_OIL);
    assert(!liveValues(v, d, 8270).valid);
}

// the MEVD17.2 values written as a channels file convert as the built-in N55 table; another engine's scale applies
static void channelsFallback() {
    Fallback table;
    assert(sport::parseChannels("12 4807 2 0.25 1 0 0\n12 4AB1 2 0.0078125 1 0 0\n12 4300 1 0.75 1 -48 0\n"
                                "12 4402 2 0.75 1 -48 0\n", table.scales, 4));
    table.loaded = true;
    DidRecord record;
    assert(record.parse("S3 0 3300 3801 3300 6463 3300 191 3300 217\n"));
    Sample built[5] = {}, loaded[5] = {};
    record.fallback(built, 3301, 1000, 15);
    record.fallback(loaded, 3301, 1000, 15, &table);
    for (unsigned i = 0; i < 5; ++i) assert(built[i].stamp == loaded[i].stamp && built[i].value == loaded[i].value);
    assert(sport::parseChannels("12 4807 2 1 1 0 0\n-\n12 4300 1 0.75 1 -48 0\n-\n", table.scales, 4));
    assert(table.present() == 5);
    Sample other[5] = {};
    assert(record.parse("S3 0 3300 950 3300 6400 3300 192 3300 217\n"));
    record.fallback(other, 3301, 1000, 15, &table);
    assert(other[rpm].value == 950 && !other[speed].stamp && other[coolant].value == 96 && !other[oil].stamp);
}

int main() {
    channelsFallback();
    recordedStart();
    rejectedSamples();
    fallback();
    puts("Sport CDS, signed torque, DME fallback and stale samples passed");
}
