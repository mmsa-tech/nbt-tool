// SPDX-License-Identifier: GPL-3.0-only
// the units setting: the car's vehicle.units, the three choices in OPTION > Settings and the file that keeps them
#include "platform/sport-page/test_hmi_host.hpp"
namespace page_runtime {
static uint64_t simulated_ms = 1000;
static uint64_t testTime() { return simulated_ms; }
}
#define now_ms testTime
#include "platform/sport-page/page.cpp"
#include "platform/sport-page/visit.cpp"
#include "platform/sport-page/subscriptions.cpp"
#include "platform/sport-page/reports.cpp"
#include "platform/sport-page/tick.cpp"
#include "platform/sport-page/settings.cpp"
#undef now_ms

TEST_SPORT_FILES("units.so", "test-units");
using namespace sport_page;
using page_runtime::simulated_ms;

const char own_car[] = "{\"units\":{\"airPressure\":1,\"consumption\":1,\"date\":1,\"time\":2,\"temperature\":1,"
                       "\"fuel\":1,\"distance\":1,\"speedometerDigital\":1,\"sportPower\":2,\"sportTorque\":1,"
                       "\"electricConsumption\":1}}";
const char us_car[] = "{\"units\":{\"airPressure\":3,\"consumption\":3,\"date\":2,\"time\":2,\"temperature\":2,"
                      "\"fuel\":1,\"distance\":2,\"speedometerDigital\":3,\"sportPower\":2,\"sportTorque\":2,"
                      "\"electricConsumption\":1}}";

struct Panel : Screen {
    units::Choice shown;
    unsigned changes;
    unsigned readings() const { return 0; }
    unsigned first() const { return 32; }
    unsigned count() const { return 1; }
    void select(const SportData&, unsigned* ids) { ids[0] = shown.miles ? 2 : 1; }
    void blank(unsigned* ids) { ids[0] = 1; }
    void units(const units::Choice& choice) { shown = choice, ++changes; }
};

static void parsing() {
    units::Car car = units::Car();
    assert(units::parse(own_car, car) && car.known && car.distance == 1 && car.torque == 1);
    assert(units::resolve(units::automatic, car) == units::metric_units());
    assert(units::parse(us_car, car) && car.distance == 2 && car.pressure == 3 && car.consumption == 3);
    const units::Choice us = units::resolve(units::automatic, car);
    assert(us.miles && us.fahrenheit && us.pound_feet && us.psi && us.consumption == units::mpg_us);
    assert(units::resolve(units::metric, car) == units::metric_units());
    units::Car broken = units::Car();
    assert(!units::parse("{\"units\":4}", broken) && !broken.known);
    assert(!units::parse("{\"units\":{\"distance\":1.5}}", broken));
    assert(units::resolve(units::automatic, broken) == units::metric_units());
    assert(units::resolve(units::imperial, broken).psi);
}

static void send(const char* text) {
    unsigned short payload[200] = {};
    for (unsigned j = 0; text[j]; ++j) payload[j] = (unsigned char)text[j];
    unsigned i = 0;
    while (strcmp(bmw::properties[i].name, "vehicle.units")) assert(++i < bmw::subscriptions);
    const bmw::CdsDelegate handler = bmw::properties[i].handler;
    assert(handler.function(handler.object, bmw::BasicString<unsigned short>(payload)));
}

static void press(units::Mode mode) {
    const bmw::FocusHandler choose = bmw::actions[units::first_action + mode];
    assert(choose.function(choose.object, bmw::Parcel()));
    for (int i = 0; i < units::modes; ++i) assert(bmw::ticks[units::first_tick + i] == (i == mode));
}

static void saved(const char* word) {
    char text[16] = {};
    FILE* file = fopen(files.units, "r");
    assert(file && fgets(text, sizeof text, file) && !fclose(file) && !strcmp(text, word));
}

int main() {
    parsing();
    char dir[] = "units-XXXXXX";
    assert(mkdtemp(dir) && !chdir(dir));
    library("units");
    bmw::expected = 1;
    bmw::IDispatcher dispatcher;
    bmw::Bundle bundle;
    Panel panel = Panel();
    Page* page = new Page(dispatcher, "test", bundle, bundle, panel);
    assert(panel.changes == 1 && panel.shown == units::metric_units() && units::load(files.units) == units::automatic);
    simulated_ms = 4100;
    bmw::setFocus(true);
    bmw::dispatch();
    send(own_car);
    assert(panel.changes == 1);
    send(us_car);
    assert(panel.changes == 2 && panel.shown.miles && panel.shown.consumption == units::mpg_us);
    press(units::metric);
    assert(panel.changes == 3 && !panel.shown.miles);
    saved("metric\n");
    send(own_car);
    assert(panel.changes == 3);
    press(units::imperial);
    saved("imperial\n");
    assert(panel.changes == 4 && panel.shown.psi);
    press(units::imperial);
    assert(panel.changes == 4);
    bmw::ticks[units::first_tick + 2] = false;
    const bmw::FocusHandler opened = bmw::states[units::settings_state];
    assert(opened.function(opened.object, bmw::Parcel(true)) && bmw::ticks[units::first_tick + 2]);
    page->close();
    Panel again = Panel();
    Page next(dispatcher, "test", bundle, bundle, again);
    assert(again.changes == 1 && again.shown.miles && again.shown.fahrenheit);
    next.close();
    puts("units setting passed");
}
