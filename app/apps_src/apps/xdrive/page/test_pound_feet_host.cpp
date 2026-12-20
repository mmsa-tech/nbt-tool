// SPDX-License-Identifier: GPL-3.0-only
// front axle torque in pound-feet: the panel with the lb-ft unit and rounded, signed digits
#include "apps/xdrive/page/status.hpp"
#include "platform/sport-page/diagnostics.hpp"
#include <assert.h>
#include <string.h>

using namespace xdrive;
using sport_page::XDrive;

void sport_page::reportXDrive(const xdrive::Readings&) {}

static void expect(XDrive& page, uint64_t ms, unsigned panel, const char* number) {
    unsigned ids[38] = {};
    page.expire(ms);
    page.select(SportData(), ids);
    assert(ids[1] == panel);
    const char* glyphs = "0123456789- ";
    for (unsigned i = 0; i < 5; ++i) assert(glyphs[ids[6+i]-55041] == number[i]);
}

int main() {
    XDrive page;
    page.enter();
    // the control units are identified before torque is asked for
    page.didReply(Function, 1, 50);
    page.didReply(Dsc, 0x0F1BD0, 60);
    page.didReply(Lmv, 0x0F1480, 70);
    page.didReply(Egs, 0x0F14B0, 80);
    units::Choice choice = units::metric_units();
    choice.pound_feet = true;
    page.units(choice);
    page.didReply(Actual, 0x0D9E02, 100);
    expect(page, 100, 55053, "  727");
    page.didReply(Actual, 0x096002, 200);
    expect(page, 200, 55053, "  -74");
    page.didReply(Actual, 0x09C302, 300);
    expect(page, 300, 55053, "   -1");
    page.units(units::metric_units());
    page.didReply(Actual, 0x0D9E02, 400);
    expect(page, 400, 55001, "  986");
    puts("xDrive torque in pound-feet passed");
    return 0;
}
