// SPDX-License-Identifier: GPL-3.0-only
// DME fallback permissions and diagnostic limits
#include "platform/sport-reader/session.hpp"
#include <assert.h>

namespace {
using namespace sport;
enum { kRpm, kSpeed, kCoolant, kOil, kCount, kAll = 15 };

void reply(Session& s, long long now_ms) {
    const unsigned item = s.metric();
    const uint8_t size = item == kCoolant ? 4 : 5;
    const unsigned id = channels[item].did;
    const uint8_t frame[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, size, 0x62, uint8_t(id >> 8),
                             uint8_t(id), uint8_t(item == kCoolant ? 160 : 0), 160};
    s.receive(frame, 9 + size, now_ms);
}

void testMasks() {
    for (unsigned mask = 1; mask <= kAll; ++mask) {
        Session s;
        Samples out;
        unsigned seen = 0;
        for (int i = 0; i < 8; ++i) {
            const long long now_ms = (i + 1) * 1000;
            assert(s.queue(mask, now_ms));
            const unsigned selected = s.metric();
            assert(mask & bit(selected));
            assert(s.begin(mask, now_ms) && !s.queue(kAll, now_ms + 1));
            seen |= bit(selected);
            s.sent(true, now_ms + 5);
            reply(s, now_ms + 10);
            assert(s.take(out, now_ms + 10));
            assert(out.time_ms[selected] == now_ms + 10 && s.event().id == channels[selected].did);
            assert(s.event().bytes == (selected == kCoolant ? 1u : 2u));
            assert(!s.queue(mask, now_ms + 259));
        }
        assert(seen == mask && !out.retain(mask));
        assert(out.retain(0) && !out.retain(0));
        for (unsigned i = 0; i < kCount; ++i) assert(!out.time_ms[i] && !out.raw[i]);
    }
}

void testOilStillRequested() {
    Session reader;
    Samples out;
    assert(reader.queue(8, 1020) && reader.begin(9, 1020));
    reader.sent(true, 1025);
    const Demand parsed = parseWant("1000 250 8\n", 11);
    assert(parsed.at(1040) == 8 && parsed.at(1500) == 0);
    reader.restrictTo(parsed.at(1040));
    const uint8_t frame[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 5, 0x62, 0x44, 2, 0, 192};
    reader.receive(frame, sizeof frame, 1045);
    assert(reader.take(out, 1050));
    char text[64];
    assert(out.format(text, sizeof text) > 0 && !strcmp(text, "S3 0 0 0 0 0 0 0 1045 192\n"));
}

void testRevocation() {
    Session s;
    Samples out;
    assert(!s.queue(0, 900) && s.queue(1, 1000));
    assert(!s.begin(2, 1001) && s.status() == kOk && !s.queued());
    assert(s.queue(2, 1010) && s.metric() == kSpeed);
    assert(!s.begin(Demand(2, 510).at(1010), 1010));
    assert(s.queue(4, 1020) && s.metric() == kCoolant && s.begin(4, 1020));
    s.restrictTo(8);
    assert(!s.queue(8, 1021));
    s.sent(true, 1022);
    reply(s, 1023);
    s.restrictTo(12);
    assert(!s.take(out, 1024) && !out.time_ms[kCoolant]);
    assert(!s.queue(8, 1273) && s.queue(8, 1280) && s.metric() == kOil);
    assert(!s.begin(kInvalid, 1280) && s.status() == kLocal && !s.queue(kAll, 2000));
}

void testLogs() {
    Session s;
    Samples out;
    Diagnostics log;
    FILE* f = fopen("sport-reader-trace.tmp", "w+b");
    assert(f && s.queue(8, 1000) && s.begin(8, 1000));
    s.sent(true, 1005);
    reply(s, 1060);
    assert(s.take(out, 1061));
    log.log(f, s.event(), s.status());
    log.log(f, s.event(), s.status());
    assert(s.queue(1, 1400) && s.begin(1, 1400));
    const uint8_t rejected[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 3, 0x7F, 0x22, 0x31};
    s.sent(true, 1405);
    s.receive(rejected, sizeof rejected, 1410);
    assert(s.take(out, 1411) && s.status() == kOk && !s.queue(1, 4000));
    log.log(f, s.event(), s.status());
    rewind(f);
    char text[160];
    assert(fgets(text, sizeof text, f) && !strncmp(text, "nbt_sport at=", 13) &&
           strstr(text, "diag reply ecu=12 did=4402 bytes=2 raw=160 elapsed_ms=60"));
    assert(fgets(text, sizeof text, f) &&
           strstr(text, "diag refused ecu=12 did=4807 nrc=31 name=request_out_of_range") &&
           strstr(text, "action=disable_channel"));
    assert(!fgets(text, sizeof text, f));
    fclose(f);
    assert(!remove("sport-reader-trace.tmp"));
}

void testRefusal() {
    const uint8_t hu[] = {0xF0, 0x63, 0x7F, 0x31, 0x31};
    uint8_t ecu[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 3, 0x7F, 0x22, 0x31};
    Session first;
    assert(first.queue(3, 1000) && first.begin(3, 1000) && first.event().id == 0x4807);
    first.sent(true, 1001);
    Session ambiguous(first);
    ambiguous.receive(hu, sizeof hu, 1010);
    assert(ambiguous.status() == kExchange);
    first.receive(ecu, sizeof ecu, 1010);
    Samples out;
    char text[recordBytes];
    assert(first.take(out, 1010) && first.status() == kOk && out.refused == 1);
    assert(out.format(text, sizeof text) > 0 && !strcmp(text, "S3 1 0 0 0 0 0 0 0 0\n"));
    assert(!first.queue(3, 1260) && first.queue(3, 1261) && first.begin(3, 1261));
    assert(first.event().id == 0x4AB1);
    first.sent(true, 1262);
    ecu[11] = 0x78;
    first.receive(ecu, sizeof ecu, 1300);
    reply(first, 4000);
    assert(first.take(out, 4001) && out.raw[kSpeed] == 160 && out.refused == 1);
    first.restrictTo(0);
    assert(!first.queue(1, 5000) && first.queue(3, 5100) && first.metric() == kSpeed);
}

void testRanges() {
    Session s;
    assert(s.queue(8, 1000) && s.begin(8, 1000));
    const uint8_t high[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 5, 0x62, 0x44, 2, 255, 255};
    s.receive(high, sizeof high, 1010);
    Samples out;
    s.sent(true, 1011);
    assert(s.take(out, 1012) && out.raw[kOil] == 65535);
}
}

int main() {
    testMasks();
    testOilStillRequested();
    testRevocation();
    testLogs();
    testRanges();
    testRefusal();
    puts("Sport reader mask checks passed");
}
