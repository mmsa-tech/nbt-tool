// SPDX-License-Identifier: GPL-3.0-only
// host tests for UDS payloads, response windows and MOST envelopes
#include "apps/fault-codes/reader/most_wire.hpp"
#include "apps/fault-codes/reader/timing.hpp"
#include <assert.h>
#include <string.h>

using namespace faults;

void udsRecords() {
    const Request read(kRead), identify(kIdentify), clear(kClear);
    const uint8_t empty[] = {0x59, 2, 0xFF};
    const uint8_t list[] = {0x59, 2, 0xFF, 0x18, 0, 1, 0xAD, 0x14, 0, 1, 0x2C};
    const uint8_t id[] = {0x62, 0xF1, 0x50, 0x00, 0xAB, 0xCD, 7};
    const uint8_t cleared[] = {0x54, 0};
    const uint8_t wrong[] = {0x59, 3, 0xFF, 0x18, 0, 1, 0xAD};
    assert(decode(read, empty, sizeof empty, true).state == kOk);
    assert(decode(read, empty, sizeof empty, true).faults.empty());
    const uint8_t unsupported[] = {0x59, 2, 0x01};
    const uint8_t pending_only[] = {0x59, 2, 0x04};
    const uint8_t confirmed_only[] = {0x59, 2, 0x08};
    assert(decode(read, unsupported, sizeof unsupported, true).state == kIncomplete);
    assert(decode(read, pending_only, sizeof pending_only, true).state == kOk);
    assert(decode(read, confirmed_only, sizeof confirmed_only, true).state == kOk);
    const Reply good = decode(read, list, sizeof list, true);
    assert(good.state == kOk && good.faults.size() == 2);
    assert(good.faults[0].code == 0x180001 && good.faults[0].status == 0xAD);
    assert(good.faults[1].code == 0x140001 && good.faults[1].status == 0x2C);
    const Reply cut = decode(read, list, sizeof list - 1, false);
    assert(cut.state == kIncomplete && cut.faults.size() == 1);
    const Reply odd = decode(read, list, sizeof list - 2, true);
    assert(odd.state == kIncomplete && odd.faults.size() == 1);
    assert(decode(read, wrong, sizeof wrong, true).faults.empty());
    assert(!strcmp(decode(identify, id, sizeof id, true).variant, "00ABCD"));
    assert(decode(identify, id, 5, true).state == kIncomplete);
    assert(decode(clear, cleared, 1, true).state == kOk);
    assert(decode(clear, cleared, 2, true).state == kIncomplete);

    std::vector<uint8_t> large(empty, empty + sizeof empty);
    large.resize(3 + 4 * 66, 0);
    const Reply limited = decode(read, &large[0], large.size(), true);
    assert(limited.state == kOk && limited.total == 66 && limited.faults.size() == 64);
}

void nrcAndPending() {
    const Request read(kRead);
    const uint8_t negative[] = {0x7F, 0x19, 0x31};
    const uint8_t pending[] = {0x7F, 0x19, 0x78};
    const uint8_t positive[] = {0x59, 0x02, 0xFF};
    const Reply denied = decode(read, negative, sizeof negative, true);
    assert(denied.state == kRefused && denied.nrc == 0x31);
    assert(decode(Request(kClear), negative, sizeof negative, true).state == kIncomplete);
    const Reply wait = decode(read, pending, sizeof pending, true);
    assert(wait.state == kPending);
    ReplyWindow window(1000, 9000);
    assert(window.due() == 3000 && window.advance(wait, 1200) && window.due() == 6200);
    assert(window.advance(wait, 6100) && window.due() == 6200 && !window.advance(wait, 6200));
    ReplyWindow bounded(1000, 4000);
    assert(bounded.advance(wait, 1200) && bounded.due() == 4000);
    assert(!bounded.advance(decode(read, positive, sizeof positive, true), 1300));
}

void envelope() {
    const Request read(kRead);
    const uint8_t expected[] = {0x63, 0xF0, 0x31, 1, 0x0F, 0x0B, 0x12, 0, 3, 0x19, 2, 0x0C};
    const most::Msg message = tunnelRequest(read, 0x1004);
    assert(message.dst == 0x1004 && message.src == 0 && message.fkt == 0x050 && message.opType == 0 &&
           message.fblock == 6 && message.inst == 0xF0 && message.varTag == 1 && message.hdrTag == 0xFFFF);
    assert(message.data.size() == sizeof expected && !memcmp(&message.data[0], expected, sizeof expected));
    const uint8_t rpm[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 5, 0x62, 0x48, 7, 0x2E, 0xE2};
    const uint8_t faults[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 7, 0x59, 2, 0xFF, 0x18, 0, 1, 0x0C};
    const uint8_t outer[] = {0xF0, 0x63, 0x7F, 0x31, 0x22};
    const uint8_t inner[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 3, 0x7F, 0x19, 0x22};
    assert(decodeTunnel(Request(kIdentify), rpm, sizeof rpm, true).state == kIncomplete);
    assert(decodeTunnel(read, faults, sizeof faults, true).state == kOk);
    assert(decodeTunnel(read, faults, sizeof faults - 1, true).state == kIncomplete);
    const Reply cut = decodeTunnel(read, faults, sizeof faults, false);
    assert(cut.state == kIncomplete && cut.faults.size() == 1);
    assert(decodeTunnel(read, outer, sizeof outer, true).state == kRoutineRefused);
    assert(decodeTunnel(read, inner, sizeof inner, true).state == kRefused);
    for (size_t i = 0; i < 11; ++i) {
        uint8_t bad[sizeof faults];
        memcpy(bad, faults, sizeof bad);
        bad[i] ^= 0x80;
        assert(decodeTunnel(read, bad, sizeof bad, true).state == kIncomplete);
    }
}

void routeAndFragments() {
    const uint8_t registry[] = {1, 0, 0, 0, 4, 0x10, 0xF0, 6};
    const uint8_t ambiguous[] = {2, 0, 0, 0, 4, 0x10, 0xF0, 6, 5, 0x10, 0xF0, 6};
    unsigned target = 0;
    assert(!registryTarget(ambiguous, sizeof ambiguous, target));
    assert(!registryTarget(registry, sizeof registry - 1, target));
    assert(registryTarget(registry, sizeof registry, target) && target == 0x1004);
    const uint8_t head[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 11, 0x59, 2, 0xFF, 0x18, 0, 1, 0x0C};
    const uint8_t tail[] = {0x14, 0, 1, 4};
    most::View frame = {1, 2, 19, 0x2063, 0x1004, 6, 0xF0, 0x050, 0xC, 4, head, sizeof head, 0};
    assert(matches(frame, target, 0x2063) && !matches(frame, target + 1, 0x2063));
    assert(!matches(frame, target, 0x2064));
    frame.op = 0;
    assert(!matches(frame, target, 0x2063));
    Fragments fragments;
    assert(fragments.add(frame, most::kSegFirst));
    const Reply cut = fragments.decode(Request(kRead), false);
    assert(cut.state == kIncomplete && cut.faults.size() == 1);
    frame.data = tail;
    frame.len = sizeof tail;
    ++frame.hdrTag;
    assert(!fragments.add(frame, most::kSegLast));
    --frame.hdrTag;
    assert(fragments.add(frame, most::kSegLast));
    const Reply joined = fragments.decode(Request(kRead), true);
    assert(joined.state == kOk && joined.faults.size() == 2);
}

int main() {
    udsRecords();
    nrcAndPending();
    envelope();
    routeAndFragments();
}
