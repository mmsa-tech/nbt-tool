// SPDX-License-Identifier: GPL-3.0-only
// MOST dispatch, reply correlation and clear outcomes with a fake client
#include "apps/fault-codes/reader/hsfz.hpp"
#include "apps/fault-codes/reader/most_transport.hpp"
#include "apps/fault-codes/reader/scan.hpp"
#include <assert.h>
#include <atomic>
#include <unistd.h>

namespace {
using namespace faults;
enum Scenario { read_noise, read_refused, clear_late, clear_positive, clear_refused, clear_missing, clear_cut };
std::atomic<Scenario> scenario(read_noise);
std::atomic<Millis> offset_ms(0);
std::atomic<unsigned> sends(0);
}

extern "C" int __real_clock_gettime(clockid_t clock, timespec* time);
extern "C" int __wrap_clock_gettime(clockid_t clock, timespec* time) {
    assert(!__real_clock_gettime(clock, time));
    const Millis offset = offset_ms;
    time->tv_sec += offset / 1000;
    time->tv_nsec += (offset % 1000) * 1000000;
    time->tv_sec += time->tv_nsec / 1000000000;
    time->tv_nsec %= 1000000000;
    return 0;
}

namespace nbt {
DsiClient::DsiClient() {}

namespace most {
Client::Client() {}
bool Client::setTap(TapCb cb, void* user) { tap_ = cb; tapUser_ = user; return true; }
bool Client::setInfoTap(InfoTapCb cb, void* user) { infoTap_ = cb; infoTapUser_ = user; return true; }
bool Client::addLinkListener(LinkCb cb, void* user) { listeners_[0].cb = cb; listeners_[0].user = user; return true; }
bool Client::addDevCtrl(uint16_t key) { return key == kKey; }
unsigned Client::deviceId() const { return 0x2063; }
LinkState Client::state() const {
    if (scenario == clear_late) offset_ms.fetch_add(kClearSendMs + 1);
    return kUp;
}

bool Client::start(const char*) {
    const uint8_t registry[] = {1, 0, 0, 0, 4, 0x10, 0xF0, 6};
    infoTap_(kAttrRegistry, registry, sizeof registry, infoTapUser_);
    listeners_[0].cb(kUp, listeners_[0].user);
    return true;
}

bool Client::send(const Msg& msg) {
    ++sends;
    const auto deliver = [this](const uint8_t* data, size_t size, MsgClass kind = kNormal) {
        const View view = {0, 1, 0, uint16_t(deviceId()), 0x1004, 6, 0xF0, 0x050, 0xC, 0x1234, data, size, 0};
        tap_(view, kind, tapUser_);
    };
    const Scenario current = scenario;
    if (msg.data[9] == kIdentify) {
        const uint8_t malformed[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 1, 0x62};
        deliver(malformed, sizeof malformed);
        return true;
    }
    if (current == read_noise || current == read_refused) {
        assert(msg.data[9] == kRead);
        const uint8_t stray[] = {0xC0, 0xFF};
        const uint8_t late[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 6, 0x62, 0xF1, 0x50, 0, 0, 1};
        const uint8_t outer[] = {0xF0, 0x63, 0x7F, 0x31, 0x22};
        const uint8_t found[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 7, 0x59, 2, 0x0C, 0x18, 0, 1, 4};
        if (current == read_refused) deliver(outer, sizeof outer);
        else {
            deliver(stray, sizeof stray, kSegLast);
            deliver(late, sizeof late);
            deliver(late, 11, kSegFirst);
            deliver(late + 11, sizeof late - 11, kSegLast);
            deliver(found, sizeof found);
        }
        return true;
    }
    assert(msg.data[9] == kClear);
    const uint8_t positive[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 1, 0x54};
    const uint8_t refused[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 3, 0x7F, 0x14, 0x21};
    if (current == clear_positive) deliver(positive, sizeof positive);
    if (current == clear_refused) deliver(refused, sizeof refused);
    if (current == clear_cut) deliver(positive, sizeof positive - 1);
    offset_ms.fetch_add(kReplyMs + 1);
    return false;
}
}
}

void faults::Hsfz::disconnect() {}
Reply faults::Hsfz::ask(const Request& req, Millis, Millis) {
    return Reply(req.service() == kIdentify ? kIncomplete : kNoReply);
}

static void scanCredit() {
    scenario = read_noise;
    const Paths paths = {"scan-result", "scan-progress", "scan-log", "scan-lock"};
    Operation op;
    op.id = "23";
    op.action = "read";
    op.target = "all";
    const Millis started_ms = nowMs();
    const std::string result = scan(paths, op, ".", started_ms, started_ms + 5000);
    assert(result == "fault-codes 1\nop 23 read all\nunit 63 no-reply 0 -\n"
                     "unit 12 ok 1 -\nfault 12 180001 04 \nend done\n");
}

static void readCorrelation() {
    static faults::Tunnel tunnel;
    assert(tunnel.open(nowMs() + 1000));
    const Reply found = tunnel.ask(Request(kRead), nowMs() + 1000);
    assert(found.state == kOk && found.faults.size() == 1 && found.faults[0].code == 0x180001);
    scenario = read_refused;
    assert(tunnel.ask(Request(kRead), nowMs() + 1000).state == kRoutineRefused);
    assert(sends == 2);
}

static void clearCase(faults::Tunnel& tunnel, Scenario input, State expected, unsigned count) {
    scenario = input;
    assert(tunnel.open(nowMs() + 1000));
    const Millis started_ms = nowMs();
    const Reply reply = tunnel.ask(Request(kClear), started_ms + 5000, started_ms);
    assert(reply.state == expected && sends == count);
    assert(tunnel.ask(Request(kRead), nowMs() + 1000).state == kLink && sends == count);
}

int main() {
    alarm(10);
    readCorrelation();
    static faults::Tunnel late, positive, refused, missing, cut;
    clearCase(late, clear_late, kLate, 2);
    clearCase(positive, clear_positive, kOk, 3);
    clearCase(refused, clear_refused, kRefused, 4);
    clearCase(missing, clear_missing, kUnknown, 5);
    clearCase(cut, clear_cut, kUnknown, 6);
    scanCredit();
    _exit(0);
}
