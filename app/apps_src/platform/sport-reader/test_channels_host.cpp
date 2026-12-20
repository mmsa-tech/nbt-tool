// SPDX-License-Identifier: GPL-3.0-only
// full table, mixed ECU replies and raw record limits
#include "platform/sport-reader/once.hpp"
#include "platform/sport-channels/sport-channels.hpp"
#include <assert.h>

const sport::Channel sport::channels[] = {
    {0x12, 0x580F, 1}, {0x12, 0x4205, 2}, {0x12, 0x4AB0, 2}, {0x12, 0x4201, 2},
    {0x12, 0x58EF, 2}, {0x12, 0x4AC4, 2}, {0x12, 0x582C, 2}, {0x12, 0x5816, 2},
    {0x12, 0x4807, 2}, {0x12, 0x4AB1, 2}, {0x12, 0x4300, 1}, {0x12, 0x4402, 2},
    {0x12, 0xF150, 0}, {0x18, 0x4205, 2}, {0x18, 0x4201, 2}, {0x18, 0xDA12, 2}
};
const unsigned sport::channelCount = sizeof channels / sizeof channels[0];

using namespace sport;

static void limits() {
    Channel invalid[] = {{0x12, 1, 2}, {0x12, 1, 1}};
    assert(validTable() && !validTable(invalid, 2));
    assert(!validTable(channels, 0) && !validTable(channels, 17));
    invalid[0].bytes = 5;
    assert(!validTable(invalid, 1));
    invalid[0].bytes = 0;
    assert(validTable(invalid, 1));
    assert(parseWant("1 250 65535\n", 12).at(1) == 65535);
    assert(parseWant("1 250 65536\n", 12).mask == kInvalid);
    Samples out;
    char line[recordBytes];
    for (unsigned i = 0; i < channelCount; ++i) {
        out.time_ms[i] = 9223372036854775807LL;
        out.raw[i] = 65535;
    }
    const int size = out.format(line, sizeof line);
    assert(size == 4 + 16 * 26 + 1 && line[size-1] == '\n');
    assert(out.format(line, size) < 0);
}

static void exchange() {
    const uint8_t expected[] = {0x63, 0xF0, 0x31, 1, 0x0F, 0x0B, 0x18, 0, 3, 0x22, 0xDA, 0x12};
    const std::vector<uint8_t> bytes = request(15);
    assert(bytes.size() == sizeof expected && !memcmp(&bytes[0], expected, sizeof expected));
    const uint8_t air[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 4, 0x62, 0x58, 0x0F, 0xFF};
    uint8_t oil[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x18, 0, 5, 0x62, 0xDA, 0x12, 0xFF, 0xFA};
    uint8_t no[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 3, 0x7F, 0x22, 0x31};
    Session s;
    Samples out;
    const unsigned both = 32769;
    assert(s.queue(both, 1000) && s.begin(both, 1000));
    s.sent(true, 1001);
    s.receive(air, sizeof air, 1010);
    assert(s.take(out, 1010) && out.raw[0] == 255);
    assert(s.queue(both, 1300) && s.begin(both, 1300) && s.metric() == 15);
    s.sent(true, 1301);
    Session wrong(s), negative(s), rejected(s);
    s.receive(oil, sizeof oil, 1302);
    assert(s.take(out, 1303) && out.raw[15] == 65530);
    oil[6] = 0x12;
    wrong.receive(oil, sizeof oil, 1302);
    negative.receive(no, sizeof no, 1302);
    assert(wrong.status() == kExchange && negative.status() == kExchange);
    no[6] = 0x18;
    rejected.receive(no, sizeof no, 1310);
    assert(rejected.take(out, 1310) && out.refused == 32768 && !out.raw[15] && !out.time_ms[15]);
    assert(rejected.queue(both, 1600) && rejected.metric() == 0 && rejected.begin(both, 1600));
    rejected.sent(true, 1601);
    no[6] = 0x12;
    rejected.receive(no, sizeof no, 1610);
    assert(rejected.take(out, 1611) && out.refused == both && !rejected.queue(both, 2000));
    assert(rejected.queue(65535, 2010) && rejected.metric() == 1);
}

static void anyWidth() {
    const uint8_t index[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 6, 0x62, 0xF1, 0x50, 0x00, 0x1F, 0x07};
    const uint8_t wide[] = {0xF0, 0x63, 0x71, 1, 0x0F, 0x0B, 0x12, 0, 8, 0x62, 0xF1, 0x50, 1, 2, 3, 4, 5};
    Reading r;
    assert(decode(12, index, sizeof index, r) == kValue && r.raw == 0x1F07 && r.bytes == 3);
    assert(decode(12, wide, sizeof wide, r) == kBad);
}

static void oneShot() {
    char name[] = "nbt_sport", flag[] = "--once", one[] = "1", all[] = "65535", zero[] = "0", big[] = "65536",
         word[] = "1x", plus[] = "+1";
    char* only[] = {name, flag};
    char* mask[] = {name, flag, one};
    assert(onceMask(2, only) == 65535 && onceMask(3, mask) == 1);
    for (char* bad : {zero, big, word, plus, all}) {
        char* args[] = {name, flag, bad};
        assert(onceMask(3, args) == (bad == all ? 65535u : 0u));
    }
    char* none[] = {name};
    assert(!onceMask(1, none));
    Samples s;
    assert(!complete(s, 5));
    s.time_ms[0] = 1;
    s.refused = 4;
    assert(complete(s, 5) && !complete(s, 7));
}

static void channelFile() {
    ChannelScale s[3];
    assert(parseChannels("12 4205 2 0.078125 1 0 0\n-\r\n18 DA12 2 1 1 -48 1\n", s, 3));
    assert(s[0].present && s[0].ecu == 0x12 && s[0].did == 0x4205 && s[0].bytes == 2 && !s[1].present);
    assert(s[2].sign && scaled(s[2], 0xFFFF) == -49 && scaled(s[2], 120) == 72 && scaled(s[0], 12800) == 1000);
    assert(!parseChannels("12 4205 2 0.078125 1 0 0\n-\n", s, 3));
    assert(!parseChannels("12 4205 2 0.078125 1 0 0\n12 4205 1 1 1 0 0\n-\n", s, 3));
    assert(!parseChannels("12 4205 5 1 1 0 0\n-\n-\n", s, 3));
    assert(!parseChannels("12 4205 2 1 0 0 0\n-\n-\n", s, 3));
    assert(!parseChannels("12 4205 2 1 1 0 2\n-\n-\n", s, 3));
    assert(!parseChannels("0 4205 2 1 1 0 0\n-\n-\n", s, 3));
    const Channel absent[] = {{0x12, 0x4205, 2}, {0, 0, 0}, {0, 0, 0}};
    assert(validTable(absent, 3));
}

int main() {
    limits();
    channelFile();
    exchange();
    anyWidth();
    oneShot();
    puts("Sport mixed ECU channels passed");
}
