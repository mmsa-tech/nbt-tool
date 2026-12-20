// SPDX-License-Identifier: GPL-3.0-only
// the page logic of engine.hpp: shown texts, stale and refused readings, cylinder marks, what is asked
#include "apps/engine-n20/page/engine.hpp"
#include <string.h>

static unsigned failed;
#define CHECK(x) do { if (!(x)) { printf("FAIL %s:%d %s\n", __FILE__, __LINE__, #x); ++failed; } } while (0)

static bool shows(const engine::State& s, unsigned i, uint64_t now, const char* want) {
    char text[48];
    engine::text(s, i, now, text, sizeof text);
    if (strcmp(text, want)) printf("  text %u: '%s', want '%s'\n", i, text, want);
    return !strcmp(text, want);
}

int main() {
    using namespace engine;
    State s = State();
    CHECK(shows(s, misfire_1, 1000, "--"));
    CHECK(shows(s, status_text, 1000, ""));
    CHECK(wanted(s, 1000) == 0xFFFFu);
    for (unsigned c = 0; c < 4; ++c) accept(s, misfire_1 + c, c == 2 ? 7 : 0, 1000);
    const double angles[] = {12.5, 12.0, 8.4, -1.25};
    for (unsigned c = 0; c < 4; ++c) accept(s, ignition_1 + c, angles[c], 1000);
    CHECK(shows(s, misfire_3, 1500, "7"));
    CHECK(shows(s, ignition_1, 1500, "12.5"));
    CHECK(shows(s, ignition_4, 1500, "-1.3"));
    CHECK(mark(s, 2, 1500) == mark_red);
    CHECK(mark(s, 0, 1500) == mark_none);
    // cylinder 4 is far under the others
    CHECK(mark(s, 3, 1500) == mark_amber);
    CHECK(shows(s, status_text, 1500, "Misfires: cylinder 3"));
    // counters are asked again only after five seconds
    CHECK((wanted(s, 2000) & 0xFu) == 0 && (wanted(s, 2000) & 0xF0u) == 0xF0u);
    CHECK((wanted(s, 6100) & 0xFu) == 0xFu);
    // a reading goes stale after five seconds, a counter after twenty
    CHECK(shows(s, ignition_1, 6500, "--"));
    CHECK(shows(s, misfire_3, 6500, "7"));
    CHECK(shows(s, misfire_3, 21500, "--"));
    accept(s, valve_lift, 3.4567, 7000);
    CHECK(shows(s, valve_lift, 7000, "3.46"));
    accept(s, mixture, 1.0312, 7000);
    CHECK(shows(s, mixture, 7000, "+3.1"));
    accept(s, lambda_controller, 0.97, 7000);
    CHECK(shows(s, lambda_controller, 7000, "-3.0"));
    accept(s, vanos_intake, 85.04, 7000);
    CHECK(shows(s, vanos_intake, 7000, "85.0"));
    refuse(s, vanos_exhaust);
    CHECK(shows(s, vanos_exhaust, 7000, "n/a"));
    CHECK(!(wanted(s, 7000) & (1u << vanos_exhaust)));
    // two cylinders with the same count: neither alone has the most
    State t = State();
    for (unsigned c = 0; c < 4; ++c) accept(t, misfire_1 + c, c < 2 ? 3 : 0, 100);
    CHECK(mark(t, 0, 200) == mark_none && mark(t, 1, 200) == mark_none);
    CHECK(shows(t, status_text, 200, "No cylinder stands out"));
    printf("%u failed\n", failed);
    return failed != 0;
}
