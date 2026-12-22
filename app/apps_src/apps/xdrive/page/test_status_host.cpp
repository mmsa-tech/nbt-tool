// SPDX-License-Identifier: GPL-3.0-only
// replay diagnostic data through the page, including different validity for target and actual torque
#include "apps/xdrive/page/status.hpp"
#include "platform/sport-page/diagnostics.hpp"
#include <assert.h>

using namespace xdrive;
using sport_page::XDrive;

static unsigned changes;
void sport_page::reportXDrive(const xdrive::Readings&) { ++changes; }

static void identify(XDrive& page, unsigned egs = 0x0F14B0, unsigned dsc = 0x0F1BD0) {
    page.enter();
    page.expire(100);
    assert(page.wantedDids(100) == identities);
    page.didReply(Function, 1, 200);
    page.didReply(Dsc, dsc, 400);
    assert(page.wantedDids(400) == 6);
    page.didReply(Lmv, 0x0F1480, 700);
    page.didReply(Egs, egs, 1000);
}

static void expect(XDrive& page, uint64_t ms, unsigned dsc, unsigned lmv, unsigned source,
                   unsigned quality, const char* number) {
    page.expire(ms);
    unsigned ids[38] = {};
    page.select(SportData(), ids);
    assert(page.count() == 37 && ids[0] == 55000 && ids[1] == 55001 && !ids[37]);
    assert(ids[2] == dsc && ids[3] == lmv && ids[4] == source && ids[5] == quality);
    const char* glyphs = "0123456789- ";
    assert(strlen(number) == 5);
    for (unsigned i = 0; i < 5; ++i) {
        assert(ids[6+i] >= 55041 && ids[6+i] <= 55052);
        assert(glyphs[ids[6+i]-55041] == number[i]);
    }
    for (unsigned i = 11; i < 37; ++i) assert(ids[i] >= 55024 && ids[i] <= 55040);
}

static void independent() {
    XDrive page;
    identify(page);
    assert(page.wantedDids(1000) == 56);
    page.didReply(Function, 1, 1200);
    page.didReply(Target, 0x0D9B200Fu, 1500);
    page.didReply(Actual, 0x0D9E02, 1800);
    expect(page, 1800, 55003, 55008, 55018, 55021, "  986");
    expect(page, 3001, 55002, 55008, 55018, 55021, "  986");
    page.didReply(Function, 0, 3100);
    expect(page, 3301, 55004, 55007, 55016, 55021, "  986");
    page.didReply(Target, 0x09C4E80F, 3400);
    expect(page, 3601, 55004, 55014, 55018, 55020, "  ---");
    page.didReply(Actual, 0x09C402, 3700);
    expect(page, 3800, 55004, 55014, 55018, 55021, "    0");
    page.didReply(Target, 0x09C4E00F, 3900);
    page.didReply(Actual, 0x09C40C, 4000);
    expect(page, 4000, 55004, 55012, 55018, 55023, "  ---");
    page.didRefused(Target);
    assert(page.wantedDids(4000) == 40);
    page.didReply(Actual, 0x09C302, 4050);
    page.didReply(Actual, 0x09C402, 4010);
    expect(page, 4100, 55004, 55007, 55016, 55021, "   -1");
    page.didRefused(Actual);
    expect(page, 4200, 55004, 55007, 55016, 55020, "  ---");
    assert(page.wantedDids(4200) == 8);
}

static void limits() {
    XDrive page;
    identify(page, 0x0F14B1);
    assert(!page.wantedDids(1500));
    expect(page, 15000, 55006, 55007, 55016, 55020, "  ---");
    identify(page);
    page.didReply(Function, 2, 1200);
    page.didReply(Target, 0x09C46001, 1300);
    page.didReply(Actual, 0x000001, 1400);
    expect(page, 1400, 55005, 55011, 55017, 55021, "-2500");
    page.didReply(Actual, 0xFFFF02, 1500);
    expect(page, 1500, 55005, 55011, 55017, 55023, "  ---");
    page.didReply(Actual, 0x09C40A, 1600);
    expect(page, 1600, 55005, 55011, 55017, 55022, "    0");
    page.didReply(Actual, 0x0109C402, 1700);
    assert(page.wantedDids(1700) == 24);
    expect(page, 1700, 55005, 55011, 55017, 55020, "  ---");
    page.enter();
    expect(page, 1800, 55002, 55007, 55016, 55020, "  ---");
    page.didReply(Dsc, 0x010F1BD0u, 1900);
    assert(!page.wantedDids(1900));
}

// every listed car gets live requests; a mix of two listed cars does not
static void cars() {
    const unsigned known[][2] = {{0x0F1620, 0x0F14B0}, {0x0F1BD0, 0x0F14B0}, {0x0F1BD0, 0x0F14B8}, {0x0F1860, 0x0F14B0}};
    for (unsigned i = 0; i < 4; ++i) {
        XDrive page;
        identify(page, known[i][1], known[i][0]);
        assert(page.wantedDids(1000) == signals);
        page.didReply(Function, 1, 1100);
        page.didReply(Target, 0x0D9B2001u, 1200);
        page.didReply(Actual, 0x0D9E02, 1300);
        expect(page, 1300, 55003, 55008, 55017, 55021, "  986");
    }
    const unsigned other[][2] = {{0x0F1620, 0x0F14B8}, {0x0F1860, 0x0F14B8}, {0x0F1060, 0x0F14B0}};
    for (unsigned i = 0; i < 3; ++i) {
        XDrive page;
        identify(page, other[i][1], other[i][0]);
        assert(!page.wantedDids(1000));
        expect(page, 1100, 55006, 55007, 55016, 55020, "  ---");
    }
}

static void record() {
    assert(sport::channelCount == 6 && !sport::files.table);
    const unsigned ecu[] = {0x29, 0x19, 0x18, 0x29, 0x19, 0x19};
    const unsigned did[] = {0xF150, 0xF150, 0xF150, 0xDBE1, 0x4002, 0x4003};
    const unsigned width[] = {0, 0, 0, 1, 4, 3};
    for (unsigned i = 0; i < Count; ++i) {
        assert(sport::channel(i).ecu == ecu[i] && sport::channel(i).did == did[i]);
        assert(sport::channel(i).bytes == width[i]);
    }
    sport_page::DidRecord sample;
    assert(!sample.parse("S3 0 1 1 2 2 3 3 4 4 5 4294967296 6 6\n"));
    assert(!sample.parse("S3 0 1 1 2 2 3 3 4 4 5 5\n"));
    assert(sample.parse("S3 0 1 1 2 2 3 3 4 4 5 4294967295 6 6\n"));
    char line[180];
    snprintf(line, sizeof line, "S3 0 400 990160 700 988288 1000 988336 1300 0 1600 %u 1900 %u\n",
             0x09C4E80Fu, 0x09C402u);
    assert(sample.parse(line));
    XDrive page;
    page.enter();
    sport_page::DidVisit visit = sport_page::DidVisit();
    for (unsigned i = 0; i < 2; ++i) {
        visit.wanted = page.wantedDids(1900);
        visit.collect(page, sample, visit.wanted, 1900, 100);
    }
    changes = 0;
    expect(page, 1900, 55004, 55014, 55018, 55021, "    0");
    unsigned ids[37];
    page.select(SportData(), ids);
    assert(changes == 1 && ids[13] == 55038 && ids[14] == 55032 && ids[16] == 55039 && ids[18] == 55026);
    page.blank(ids);
    for (unsigned i = 11; i < 37; ++i) assert(ids[i] == 55040);
}

// torque alone logs at most every two seconds, a status change at once
static void torqueLog() {
    XDrive page;
    identify(page);
    unsigned ids[37];
    const unsigned torque[] = {0x09C502, 0x09C602, 0x09C702, 0x09C802};
    const uint64_t at[] = {1100, 1600, 3200, 3300};
    changes = 0;
    for (unsigned i = 0; i < 4; ++i) {
        page.didReply(Target, 0x09C4200F, at[i]);
        page.didReply(Actual, torque[i], at[i]);
        page.select(SportData(), ids);
    }
    assert(changes == 2);
    page.didReply(Target, 0x09C4E80F, 3400);
    page.select(SportData(), ids);
    assert(changes == 3);
}

int main() {
    independent();
    torqueLog();
    limits();
    cars();
    record();
    puts("xDrive identity, independent signals, front axle torque and freshness passed");
    return 0;
}
