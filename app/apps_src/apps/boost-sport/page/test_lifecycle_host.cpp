// SPDX-License-Identifier: GPL-3.0-only
// Exercise the real page logic without a vehicle, a QNX process or a graphics driver.
#include <stdlib.h>
#include "apps/boost-sport/page/test_boost_host.hpp"
#include "platform/sport-page/page.cpp"
#include "platform/sport-page/visit.cpp"
#include "platform/sport-page/subscriptions.cpp"
#include "platform/sport-page/reports.cpp"
#include "platform/sport-page/tick.cpp"
#include "platform/sport-page/settings.cpp"

using namespace sport_page;

int main() {
    char dir[] = "sport-page-XXXXXX";
    assert(mkdtemp(dir) && !chdir(dir));
    library("first");
    bmw::IDispatcher dispatcher;
    bmw::Bundle bundle;
    Boost screen;
    Page page(dispatcher, "test", bundle, bundle, screen);
    usleep(3100000);
    bmw::setFocus(true);
    bmw::dispatch();
    assert(!bmw::calls && present(files.active));
    bmw::sample(4500);
    bmw::dispatch();
    assert(bmw::calls == 7 && bmw::models[51] == 55123 && bmw::models[57] == 55424);
    bmw::dispatch();
    assert(bmw::calls == 7);
    bmw::blur = true;
    bmw::sample(4501);
    bmw::dispatch();
    assert(bmw::calls == 8 && !present(files.active) && !bmw::queue.load());
    const char settings[] = "rpm=6000\nnm=640\n";
    assert(publish("scales.cfg", "scales.tmp", settings, sizeof settings - 1));
    bmw::blur = false;
    bmw::setFocus(true);
    bmw::dispatch();
    assert(bmw::models[32] == 55011 && bmw::models[51] == 55100);
    assert(bmw::models[55] == 55160 && bmw::models[56] == 55166);
    bmw::sample(800);
    for (unsigned i = 0; i < 100 && !bmw::queue.load(); ++i) usleep(10000);
    bmw::Runnable* stranded = bmw::queue.exchange(0);
    assert(stranded);
    bmw::dispatch();
    assert(bmw::models[32] == 55009 && bmw::models[51] == 55105);
    stranded->run();
    bmw::sample(801);
    bmw::rejected = 3;
    for (int i = 0; i < 2; ++i) bmw::dispatch();
    assert(bmw::models[32] == 55011 && !bmw::rejected);
    page.close();
    usleep(190000);
    assert(!bmw::queue.load());
    puts("Sport changes, re-entry, blur during update and timer shutdown passed");
}
