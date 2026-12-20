// SPDX-License-Identifier: GPL-3.0-only
// Both guards and the CDS handover, with the actual page code in a temporary directory.
#include <stdlib.h>
#include "apps/boost-sport/page/test_boost_host.hpp"
#include "platform/sport-page/page.cpp"
#include "platform/sport-page/visit.cpp"
#include "platform/sport-page/subscriptions.cpp"
#include "platform/sport-page/reports.cpp"
#include "platform/sport-page/tick.cpp"
#include "platform/sport-page/settings.cpp"

static void newBoot() {
    assert(!unlink(RAM3_SPORT_LOADED));
}

// A proven start leaves no attempt, so a drive that ends early cannot disable the app.
static void provenStart() {
    using namespace sport_page;
    const Install first = installed();
    assert(allow() && access("attempt", F_OK) == 0);
    // a proof that could not be written is not reported, and the next try writes it
    assert(!mkdir("proven.tmp", 0755) && !proveStart(first) && access("attempt", F_OK) != 0);
    assert(!rmdir("proven.tmp") && access("proven", F_OK) != 0);
    assert(proveStart(first) && access("proven", F_OK) == 0);
    // a power cut between the proof and the attempt leaves both, and the proof wins
    assert(page_guard::mark(".", "attempt", "attempt.tmp"));
    newBoot();
    assert(allow() && !unlink("attempt"));
    newBoot();
    assert(allow() && access("attempt", F_OK) != 0);
    newBoot();
    assert(allow() && access("attempt", F_OK) != 0);
    // a second load in the same boot still disables
    assert(!allow() && !unlink("disabled"));
    newBoot();
    // a lookup that failed writes no proof, asks for another try and still clears this page's own attempts
    const Install none = Install();
    assert(!unlink("proven") && allow() && !proveStart(none));
    assert(access("proven", F_OK) != 0 && access("attempt", F_OK) != 0);
    assert(beginDrawing() && !endDrawing(none, true));
    assert(access("displayed", F_OK) != 0 && access("active", F_OK) != 0);
    assert(page_guard::mark(".", "proven", "proven.tmp"));
    newBoot();
    // a page left running by a reinstall writes no proof for the new library
    assert(!unlink("proven") && allow());
    library("second build");
    assert(proveStart(first) && access("proven", F_OK) != 0 && access("attempt", F_OK) != 0);
    assert(beginDrawing() && !endDrawing(first, true) && access("displayed", F_OK) != 0 && !unlink("active"));
    newBoot();
}

static void guards() {
    using namespace sport_page;
    assert(!allow());
    assert(page_guard::mark(".", "armed", "armed.tmp"));
    library("first");
    provenStart();
    assert(allow() && page_guard::prove(files.guard));
    // a first display that never ended disables the app at the next start
    assert(beginDrawing() && !unlink(RAM3_SPORT_LOADED));
    assert(!allow() && access("disabled", F_OK) == 0);
    assert(!unlink("disabled") && !unlink("attempt") && !unlink(RAM3_SPORT_LOADED));
    // a proof written right before the power went wins over the attempt next to it
    assert(page_guard::mark(".", "displayed", "displayed.tmp"));
    assert(allow() && page_guard::prove(files.guard));
    assert(!unlink("displayed") && !unlink("active") && !unlink(RAM3_SPORT_LOADED));
    assert(allow());
}

static void cdsHandover() {
    bmw::setFocus(true);
    bmw::dispatch();
    assert(bmw::subscriptions == 5 && bmw::requests == 1 && access("active", F_OK) == 0);
    bmw::sample(900);
    bmw::dispatch();
    assert(bmw::models[32] == 55010 && bmw::requests == 1);
    // a value that stays quiet is asked for again, and a visit that drew for a while proves the display
    for (unsigned i = 0; i < 9; ++i) bmw::dispatch();
    assert(bmw::requests == 2 && access("displayed", F_OK) == 0 && access("active", F_OK) != 0);
    bmw::setFocus(false);
    bmw::dispatch();
    bmw::setFocus(true);
    bmw::dispatch();
    assert(bmw::models[32] == 55011 && bmw::requests == 2 && access("active", F_OK) != 0);
    assert(bmw::refresh.function(bmw::refresh.object, bmw::Parcel()));
    bmw::dispatch();
    assert(bmw::requests == 2);
    bmw::setFocus(false);
    bmw::BasicString<unsigned short> error(0);
    assert(bmw::rpm.function(bmw::rpm.object, error));
    bmw::setFocus(true);
    bmw::dispatch();
    assert(bmw::requests == 3);
    // an unanswered request is repeated on its own
    for (unsigned i = 0; i < 34; ++i) bmw::dispatch();
    assert(bmw::requests == 4);
    bmw::sample(1200);
    assert(bmw::refresh.function(bmw::refresh.object, bmw::Parcel()));
    bmw::dispatch();
    assert(bmw::requests == 5 && bmw::models[32] == 55011);
    bmw::sample(1200);
    bmw::dispatch();
    assert(bmw::requests == 5 && bmw::models[32] == 55002);
    bmw::setFocus(false);
    bmw::dispatch();
}

int main() {
    using namespace sport_page;
    char dir[] = "sport-XXXXXX";
    assert(mkdtemp(dir) && !chdir(dir));
    guards();
    bmw::IDispatcher dispatcher;
    bmw::Bundle bundle;
    Boost screen;
    Page page(dispatcher, "test", bundle, bundle, screen);
    // the proof is asked for on elapsed time and runs on the dispatcher
    page.schedule();
    bmw::dispatch();
    assert(access("attempt", F_OK) != 0 && access("proven", F_OK) == 0);
    usleep(3100000);
    cdsHandover();
    page.close();
    // a value that still arrives after the close is dropped
    bmw::sample(1200);
    // the handlers stay with the framework and the next start needs no attempt
    assert(bmw::subscriptions == 5 && access("disabled", F_OK) != 0);
    newBoot();
    assert(allow() && access("attempt", F_OK) != 0);
    puts("PASS both proofs, CDS subscription and GET timeout across refresh and re-entry");
}
